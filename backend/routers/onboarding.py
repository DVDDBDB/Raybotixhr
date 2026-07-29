"""Onboarding endpoints."""
from datetime import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends

from auth import get_current_user
from database import db, serialize_doc, prepare_for_mongo
from models import OnboardingCreate, OnboardingUpdate, ChecklistToggle

router = APIRouter(prefix="/onboardings", tags=["onboarding"])


@router.get("")
async def list_onboardings(company_id: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if current["role"] == "staff":
        q["company_id"] = {"$in": current.get("assigned_company_ids") or []}
    docs = await db.onboardings.find(q, {"_id": 0}).sort("created_at", -1).to_list(1000)
    company_ids = list({d["company_id"] for d in docs})
    companies = await db.companies.find({"id": {"$in": company_ids}}, {"_id": 0, "id": 1, "name": 1}).to_list(1000)
    cmap = {c["id"]: c["name"] for c in companies}
    out = []
    for d in docs:
        d["company_name"] = cmap.get(d["company_id"], "Unknown")
        out.append(serialize_doc(d))
    return out


@router.post("")
async def create_onboarding(payload: OnboardingCreate, current=Depends(get_current_user)):
    settings = await db.app_settings.find_one({"key": "default_checklists"})
    labels = settings.get("onboarding", []) if settings else []
    now = datetime.utcnow().isoformat()
    checklist = [{"id": str(uuid.uuid4()), "label": lbl, "completed": False, "note": None, "completed_at": None, "actor_name": None} for lbl in labels]
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "status": "in_progress",
        "checklist": checklist,
        "timeline": [{"id": str(uuid.uuid4()), "kind": "created", "title": "Onboarding started", "detail": "", "actor_id": current["id"], "actor_name": current["name"], "timestamp": now}],
        "created_at": now, "updated_at": now,
    }
    await db.onboardings.insert_one(prepare_for_mongo(doc))
    return serialize_doc(doc)


@router.get("/{oid}")
async def get_onboarding(oid: str, current=Depends(get_current_user)):
    d = await db.onboardings.find_one({"id": oid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Onboarding not found")
    return serialize_doc(d)


@router.patch("/{oid}")
async def update_onboarding(oid: str, payload: OnboardingUpdate, current=Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    now = datetime.utcnow().isoformat()
    updates["updated_at"] = now
    await db.onboardings.update_one({"id": oid}, {"$set": updates, "$push": {"timeline": {"id": str(uuid.uuid4()), "kind": "updated", "title": "Details updated", "detail": ", ".join(f"{k}={v}" for k, v in updates.items() if k != "updated_at"), "actor_id": current["id"], "actor_name": current["name"], "timestamp": now}}})
    d = await db.onboardings.find_one({"id": oid}, {"_id": 0})
    return serialize_doc(d)


@router.post("/{oid}/checklist/toggle")
async def toggle_checklist(oid: str, payload: ChecklistToggle, current=Depends(get_current_user)):
    ob = await db.onboardings.find_one({"id": oid})
    if not ob:
        raise HTTPException(status_code=404, detail="Onboarding not found")
    now = datetime.utcnow().isoformat()
    for item in ob.get("checklist", []):
        if item["id"] == payload.item_id:
            item["completed"] = payload.completed
            item["completed_at"] = now if payload.completed else None
            item["actor_name"] = current["name"] if payload.completed else None
            if payload.note is not None:
                item["note"] = payload.note
            timeline_evt = {
                "id": str(uuid.uuid4()),
                "kind": "checklist",
                "title": f"{'Completed' if payload.completed else 'Reopened'}: {item['label']}",
                "detail": payload.note,
                "actor_id": current["id"], "actor_name": current["name"], "timestamp": now,
            }
            await db.onboardings.update_one({"id": oid}, {"$set": {"checklist": ob["checklist"], "updated_at": now}, "$push": {"timeline": timeline_evt}})
            break
    # Mark completed if all done
    d = await db.onboardings.find_one({"id": oid}, {"_id": 0})
    all_done = all(i.get("completed") for i in d.get("checklist", []))
    if all_done and d.get("status") != "completed":
        await db.onboardings.update_one({"id": oid}, {"$set": {"status": "completed"}})
        d["status"] = "completed"
    return serialize_doc(d)


@router.delete("/{oid}")
async def delete_onboarding(oid: str, current=Depends(get_current_user)):
    await db.onboardings.delete_one({"id": oid})
    return {"ok": True}
