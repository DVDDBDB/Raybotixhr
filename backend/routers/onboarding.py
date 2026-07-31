"""Onboarding endpoints."""
from datetime import datetime, timedelta
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Query

from auth import get_current_user, assert_company_access
from database import db, serialize_doc, prepare_for_mongo
from models import OnboardingCreate, OnboardingUpdate, ChecklistToggle

router = APIRouter(prefix="/onboardings", tags=["onboarding"])


def _onboarded_at(doc: dict) -> Optional[str]:
    """Return the timestamp when this person became 'onboarded' - either the
    joining date (start_date) if in the past, or the completed_at, or created_at."""
    today = datetime.utcnow().date().isoformat()
    sd = doc.get("start_date")
    if sd and sd <= today:
        return sd
    # completed timeline event
    for ev in reversed(doc.get("timeline", [])):
        if ev.get("kind") == "completed":
            return ev.get("timestamp")
    if doc.get("status") == "completed":
        return doc.get("updated_at") or doc.get("created_at")
    return doc.get("created_at")


@router.get("")
async def list_onboardings(
    company_id: Optional[str] = None,
    view: str = Query("all", description="all|recent|active"),
    current=Depends(get_current_user),
):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.onboardings.find(q, {"_id": 0}).sort("created_at", -1).to_list(1000)
    company_ids = list({d["company_id"] for d in docs})
    companies = await db.companies.find({"id": {"$in": company_ids}}, {"_id": 0, "id": 1, "name": 1}).to_list(1000)
    cmap = {c["id"]: c["name"] for c in companies}

    # Compute effective "onboarded_at" for each and enrich
    today = datetime.utcnow().date()
    cutoff = (today - timedelta(days=30)).isoformat()
    out = []
    for d in docs:
        d["company_name"] = cmap.get(d["company_id"], "Unknown")
        d["onboarded_at"] = _onboarded_at(d)
        # Bucket: recent (onboarded within last 30 days) vs active (older than 30 days)
        oa = d.get("onboarded_at") or d.get("created_at") or ""
        oa_date = (oa[:10]) if oa else ""
        d["employee_status"] = "recent" if (oa_date and oa_date >= cutoff) else "active"
        if view == "recent" and d["employee_status"] != "recent":
            continue
        if view == "active" and d["employee_status"] != "active":
            continue
        out.append(serialize_doc(d))
    return out


@router.get("/recent-recipients")
async def recent_recipients(company_id: Optional[str] = None, current=Depends(get_current_user)):
    """Return list of recently onboarded people (last 30 days) suitable for the training picker."""
    q = {}
    if company_id:
        q["company_id"] = company_id
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.onboardings.find(q, {"_id": 0}).to_list(1000)
    today = datetime.utcnow().date()
    cutoff = (today - timedelta(days=30)).isoformat()
    out = []
    for d in docs:
        oa = _onboarded_at(d) or d.get("created_at") or ""
        oa_date = (oa[:10]) if oa else ""
        if oa_date >= cutoff:
            out.append({
                "id": d["id"],
                "name": d.get("name"),
                "email": d.get("email"),
                "role": d.get("role"),
                "company_id": d.get("company_id"),
                "onboarded_at": oa,
            })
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
    assert_company_access(current, d["company_id"])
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
