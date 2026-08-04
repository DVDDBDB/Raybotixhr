"""Admin: users CRUD, dangerous actions."""
from datetime import datetime
import logging
import uuid

from fastapi import APIRouter, HTTPException, Depends, Header, Query
from fastapi.responses import StreamingResponse
from typing import Optional

from auth import hash_password, get_admin, get_current_user, decode_token
from database import db, serialize_doc
from models import UserCreate, UserUpdate, PasswordChange

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users")
async def list_users(current=Depends(get_admin)):
    docs = await db.users.find({}, {"_id": 0, "password_hash": 0}).sort("created_at", -1).to_list(500)
    return [serialize_doc(d) for d in docs]


@router.post("/users")
async def create_user(payload: UserCreate, current=Depends(get_admin)):
    exists = await db.users.find_one({"email": payload.email.lower()})
    if exists:
        raise HTTPException(status_code=400, detail="User with this email already exists")
    if payload.role not in ("admin", "manager", "staff"):
        raise HTTPException(status_code=400, detail="Invalid role")
    now = datetime.utcnow().isoformat()
    user = {
        "id": str(uuid.uuid4()),
        "name": payload.name,
        "email": payload.email.lower(),
        "password_hash": hash_password(payload.password),
        "role": payload.role,
        "active": True,
        "assigned_company_ids": payload.assigned_company_ids or [],
        "monthly_salary": float(payload.monthly_salary or 0),
        "working_days_per_month": int(payload.working_days_per_month or 26),
        "created_at": now,
    }
    await db.users.insert_one(user)
    return serialize_doc({k: v for k, v in user.items() if k != "password_hash"})


@router.patch("/users/{uid}")
async def update_user(uid: str, payload: UserUpdate, current=Depends(get_admin)):
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    await db.users.update_one({"id": uid}, {"$set": updates})
    u = await db.users.find_one({"id": uid}, {"_id": 0, "password_hash": 0})
    return serialize_doc(u)


@router.post("/users/{uid}/password")
async def admin_change_password(uid: str, payload: PasswordChange, current=Depends(get_admin)):
    if len(payload.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    await db.users.update_one({"id": uid}, {"$set": {"password_hash": hash_password(payload.new_password)}})
    return {"ok": True}


@router.post("/users/{uid}/revoke")
async def revoke_user(uid: str, current=Depends(get_admin)):
    await db.users.update_one({"id": uid}, {"$set": {"active": False}})
    return {"ok": True}


@router.post("/users/{uid}/activate")
async def activate_user(uid: str, current=Depends(get_admin)):
    await db.users.update_one({"id": uid}, {"$set": {"active": True}})
    return {"ok": True}


@router.delete("/users/{uid}")
async def delete_user(uid: str, current=Depends(get_admin)):
    if uid == current["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    await db.users.delete_one({"id": uid})
    return {"ok": True}


@router.get("/settings")
async def get_settings(current=Depends(get_current_user)):
    checklists = await db.app_settings.find_one({"key": "default_checklists"}, {"_id": 0})
    return {"default_checklists": checklists or {}}


@router.patch("/settings/checklists")
async def update_checklists(payload: dict, current=Depends(get_admin)):
    now = datetime.utcnow().isoformat()
    await db.app_settings.update_one(
        {"key": "default_checklists"},
        {"$set": {
            "onboarding": payload.get("onboarding", []),
            "offboarding": payload.get("offboarding", []),
            "updated_at": now,
        }},
        upsert=True,
    )
    return {"ok": True}


@router.post("/reset-timeline/{entity_type}/{entity_id}")
async def reset_entity_timeline(entity_type: str, entity_id: str, current=Depends(get_admin)):
    coll_map = {"candidate": db.candidates, "onboarding": db.onboardings, "offboarding": db.offboardings}
    coll = coll_map.get(entity_type)
    if coll is None:
        raise HTTPException(status_code=400, detail="Invalid entity_type")
    now = datetime.utcnow().isoformat()
    await coll.update_one({"id": entity_id}, {"$set": {"timeline": [{"id": str(uuid.uuid4()), "kind": "reset", "title": "Timeline reset by admin", "detail": f"Reset by {current['name']}", "actor_id": current["id"], "actor_name": current["name"], "timestamp": now}], "updated_at": now}})
    return {"ok": True}


# ---------------------------------------------------------------------------
# SMTP configuration (stored in Mongo; admins can update anytime)
# ---------------------------------------------------------------------------
from pydantic import BaseModel


class SMTPConfig(BaseModel):
    enabled: bool = True
    host: str
    port: int = 587
    user: str
    password: str
    from_addr: str | None = None
    use_tls: bool = True


@router.get("/smtp")
async def get_smtp(current=Depends(get_admin)):
    doc = await db.app_settings.find_one({"key": "smtp"}, {"_id": 0}) or {"enabled": False, "host": "", "port": 587, "user": "", "password": "", "from_addr": "", "use_tls": True}
    # Do not expose password in GET, return masked
    if doc.get("password"):
        doc["password_set"] = True
        doc["password"] = ""
    return doc


@router.post("/smtp")
async def save_smtp(payload: SMTPConfig, current=Depends(get_admin)):
    now = datetime.utcnow().isoformat()
    data = payload.model_dump()
    # If password blank in payload, keep the existing one
    if not data.get("password"):
        existing = await db.app_settings.find_one({"key": "smtp"}, {"_id": 0}) or {}
        if existing.get("password"):
            data["password"] = existing["password"]
    data["key"] = "smtp"
    data["updated_at"] = now
    await db.app_settings.update_one({"key": "smtp"}, {"$set": data}, upsert=True)
    return {"ok": True}


class SMTPTestRequest(BaseModel):
    to: str


@router.post("/smtp/test")
async def test_smtp(payload: SMTPTestRequest, current=Depends(get_admin)):
    from email_service import send_email as _send
    result = await _send([payload.to], "HR Compass SMTP test", "This is a test message from HR Compass. If you received this, your SMTP is working \u2705")
    return result


# ---------------------------------------------------------------------------
# Database backup / export (Super Admin only)
# ---------------------------------------------------------------------------
# One-time migration export. Streams a ZIP containing:
#   - collections/<name>.json  (Canonical Extended JSON per collection)
#   - manifest.json            (db name, timestamp, per-collection counts)
#   - README.txt               (restore hint)
#
# Isolated in `backup_service` — does NOT touch serialize_doc or normal
# API responses. Read-only against Mongo.


@router.get("/backup/summary")
async def backup_summary(current=Depends(get_admin)):
    """Preview counts before downloading. Cheap peek used by the UI."""
    from backup_service import _get_sync_db, _SKIP_COLLECTIONS

    client, sdb, db_name = _get_sync_db()
    try:
        collections = []
        total = 0
        for name in sorted(sdb.list_collection_names()):
            if name in _SKIP_COLLECTIONS:
                continue
            count = sdb[name].count_documents({})
            collections.append({"name": name, "document_count": count})
            total += count
        return {
            "database": db_name,
            "collections": collections,
            "total_documents": total,
        }
    finally:
        client.close()


@router.get("/backup/download")
async def backup_download(
    authorization: Optional[str] = Header(None),
    auth: Optional[str] = Query(None),
):
    """Stream the full database as a ZIP of Extended JSON files.

    Auth: Admin only. Accepts either `Authorization: Bearer <t>` header or
    `?auth=<token>` query param so a plain browser <a download> works.
    """
    from backup_service import build_backup_zipstream, BACKUP_ZIP_NAME

    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
    elif auth:
        token = auth
    if not token:
        raise HTTPException(status_code=401, detail="Missing auth token")

    payload = decode_token(token)
    user_id = payload.get("sub")
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")

    try:
        zs, manifest = build_backup_zipstream()
    except Exception as e:
        logger.exception("Backup build failed")
        raise HTTPException(status_code=500, detail=f"Backup failed: {e}")

    logger.info(
        "Database backup requested by %s: %d collections, %d docs",
        user.get("email"), len(manifest["collections"]), manifest["total_documents"],
    )

    def _iter():
        try:
            for chunk in zs:
                yield chunk
        finally:
            client = getattr(zs, "_backup_mongo_client", None)
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass

    return StreamingResponse(
        _iter(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{BACKUP_ZIP_NAME}"',
            "X-Backup-Database": manifest["database"],
            "X-Backup-Total-Documents": str(manifest["total_documents"]),
            "X-Backup-Collections": str(len(manifest["collections"])),
        },
    )
