"""Admin: users CRUD, dangerous actions."""
from datetime import datetime
import uuid

from fastapi import APIRouter, HTTPException, Depends

from auth import hash_password, get_admin, get_current_user
from database import db, serialize_doc
from models import UserCreate, UserUpdate, PasswordChange, PayslipTemplate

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
# Payslip template (admin editable)
# ---------------------------------------------------------------------------
_DEFAULT_PAYSLIP_TEMPLATE = {
    "header_html": "",
    "footer_html": "",
    "show_ytd": False,
    "show_employer_contrib": True,
    "show_bank_details": True,
    "show_pan": True,
    "disclaimer": "This is a system-generated payslip. TDS is a monthly estimate based on the selected regime and is subject to final year-end computation.",
    "signature_label": "Authorised signatory",
    "company_logo_url": "",
    "accent_color": "#0f766e",
}


@router.get("/payslip-template")
async def get_payslip_template(current=Depends(get_current_user)):
    doc = await db.app_settings.find_one({"key": "payslip_template"}, {"_id": 0}) or {}
    # Merge defaults so newly added fields have a value
    merged = {**_DEFAULT_PAYSLIP_TEMPLATE, **{k: v for k, v in doc.items() if k not in ("key", "updated_at")}}
    return merged


@router.post("/payslip-template")
async def save_payslip_template(payload: PayslipTemplate, current=Depends(get_admin)):
    data = {k: v for k, v in payload.model_dump().items() if v is not None}
    data["key"] = "payslip_template"
    data["updated_at"] = datetime.utcnow().isoformat()
    await db.app_settings.update_one({"key": "payslip_template"}, {"$set": data}, upsert=True)
    return {"ok": True}
