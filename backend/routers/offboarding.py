"""Offboarding endpoints."""
from datetime import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from auth import get_current_user, assert_company_access
from database import db, serialize_doc, prepare_for_mongo
from models import OffboardingCreate, OffboardingUpdate, ChecklistToggle

router = APIRouter(prefix="/offboardings", tags=["offboarding"])


@router.get("")
async def list_offboardings(company_id: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.offboardings.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)
    return [serialize_doc(d) for d in docs]


@router.post("")
async def create_offboarding(payload: OffboardingCreate, current=Depends(get_current_user)):
    assert_company_access(current, payload.company_id)
    settings = await db.app_settings.find_one({"key": "default_checklists"})
    labels = settings.get("offboarding", []) if settings else []
    now = datetime.utcnow().isoformat()
    checklist = [{"id": str(uuid.uuid4()), "label": lbl, "completed": False, "note": None, "completed_at": None, "actor_name": None} for lbl in labels]
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "status": "in_progress",
        "letters": {},
        "checklist": checklist,
        "timeline": [{"id": str(uuid.uuid4()), "kind": "created", "title": "Offboarding initiated", "detail": payload.reason, "actor_id": current["id"], "actor_name": current["name"], "timestamp": now}],
        "created_at": now, "updated_at": now,
    }
    await db.offboardings.insert_one(prepare_for_mongo(doc))
    return serialize_doc(doc)


@router.get("/{oid}")
async def get_offboarding(oid: str, current=Depends(get_current_user)):
    d = await db.offboardings.find_one({"id": oid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Offboarding not found")
    return serialize_doc(d)


@router.patch("/{oid}")
async def update_offboarding(oid: str, payload: OffboardingUpdate, current=Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    updates["updated_at"] = datetime.utcnow().isoformat()
    await db.offboardings.update_one({"id": oid}, {"$set": updates})
    d = await db.offboardings.find_one({"id": oid}, {"_id": 0})
    return serialize_doc(d)


@router.post("/{oid}/checklist/toggle")
async def toggle_checklist(oid: str, payload: ChecklistToggle, current=Depends(get_current_user)):
    ob = await db.offboardings.find_one({"id": oid})
    if not ob:
        raise HTTPException(status_code=404, detail="Offboarding not found")
    now = datetime.utcnow().isoformat()
    for item in ob.get("checklist", []):
        if item["id"] == payload.item_id:
            item["completed"] = payload.completed
            item["completed_at"] = now if payload.completed else None
            item["actor_name"] = current["name"] if payload.completed else None
            if payload.note is not None:
                item["note"] = payload.note
            event = {"id": str(uuid.uuid4()), "kind": "checklist", "title": f"{'Completed' if payload.completed else 'Reopened'}: {item['label']}", "detail": payload.note, "actor_id": current["id"], "actor_name": current["name"], "timestamp": now}
            await db.offboardings.update_one({"id": oid}, {"$set": {"checklist": ob["checklist"], "updated_at": now}, "$push": {"timeline": event}})
            break
    d = await db.offboardings.find_one({"id": oid}, {"_id": 0})
    return serialize_doc(d)


class OffboardingLetterSave(BaseModel):
    kind: str
    content: str


@router.post("/{oid}/letter")
async def save_letter(oid: str, payload: OffboardingLetterSave, current=Depends(get_current_user)):
    kind = payload.kind
    content = payload.content
    now = datetime.utcnow().isoformat()
    letter = {"kind": kind, "content": content, "saved_at": now, "actor_name": current["name"]}
    await db.offboardings.update_one({"id": oid}, {"$set": {f"letters.{kind}": letter, "updated_at": now}, "$push": {"timeline": {"id": str(uuid.uuid4()), "kind": "letter", "title": f"Letter saved: {kind}", "detail": "", "actor_id": current["id"], "actor_name": current["name"], "timestamp": now}}})
    return {"ok": True}


@router.delete("/{oid}")
async def delete_offboarding(oid: str, current=Depends(get_current_user)):
    await db.offboardings.delete_one({"id": oid})
    return {"ok": True}
