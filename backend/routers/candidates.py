"""Candidates + Recruitment endpoints."""
from datetime import datetime
import uuid
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends, Query

from auth import get_current_user, require_roles
from database import db, serialize_doc, prepare_for_mongo
from models import CandidateCreate, CandidateUpdate, TimelineEventCreate

router = APIRouter(prefix="/candidates", tags=["candidates"])


def _add_activity(current, entity_type, entity_id, action, meta=None):
    return {
        "id": str(uuid.uuid4()),
        "actor_id": current["id"],
        "actor_name": current["name"],
        "entity_type": entity_type,
        "entity_id": entity_id,
        "action": action,
        "meta": meta or {},
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("")
async def list_candidates(
    company_id: Optional[str] = None,
    stage: Optional[str] = None,
    priority: Optional[str] = None,
    assigned_to: Optional[str] = None,
    search: Optional[str] = None,
    current=Depends(get_current_user),
):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if stage:
        q["stage"] = stage
    if priority:
        q["priority"] = priority
    if assigned_to:
        q["assigned_to"] = assigned_to
    if search:
        q["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"email": {"$regex": search, "$options": "i"}},
            {"role_applied": {"$regex": search, "$options": "i"}},
        ]
    if current["role"] == "staff":
        q["company_id"] = {"$in": current.get("assigned_company_ids") or []}
    docs = await db.candidates.find(q, {"_id": 0}).sort("created_at", -1).to_list(2000)
    # Attach company name
    company_ids = list({d["company_id"] for d in docs})
    companies = await db.companies.find({"id": {"$in": company_ids}}, {"_id": 0, "id": 1, "name": 1}).to_list(2000)
    cmap = {c["id"]: c["name"] for c in companies}
    out = []
    for d in docs:
        d["company_name"] = cmap.get(d["company_id"], "Unknown")
        out.append(serialize_doc(d))
    return out


@router.post("")
async def create_candidate(payload: CandidateCreate, current=Depends(get_current_user)):
    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "timeline": [
            {
                "id": str(uuid.uuid4()),
                "kind": "created",
                "title": "Candidate added",
                "detail": f"Added at {payload.stage} stage",
                "actor_id": current["id"],
                "actor_name": current["name"],
                "timestamp": now,
            }
        ],
        "created_at": now,
        "updated_at": now,
        "created_by": current["id"],
    }
    await db.candidates.insert_one(prepare_for_mongo(doc))
    await db.activity.insert_one(_add_activity(current, "candidate", doc["id"], "created"))
    return serialize_doc(doc)


@router.get("/{cid}")
async def get_candidate(cid: str, current=Depends(get_current_user)):
    d = await db.candidates.find_one({"id": cid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return serialize_doc(d)


@router.patch("/{cid}")
async def update_candidate(cid: str, payload: CandidateUpdate, current=Depends(get_current_user)):
    existing = await db.candidates.find_one({"id": cid})
    if not existing:
        raise HTTPException(status_code=404, detail="Candidate not found")
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    now = datetime.utcnow().isoformat()
    updates["updated_at"] = now

    # Timeline for stage change
    events = []
    if "stage" in updates and updates["stage"] != existing.get("stage"):
        events.append({
            "id": str(uuid.uuid4()),
            "kind": "stage_change",
            "title": f"Moved to {updates['stage']}",
            "detail": f"From {existing.get('stage')} to {updates['stage']}",
            "actor_id": current["id"],
            "actor_name": current["name"],
            "timestamp": now,
        })
    if "next_action" in updates or "next_followup_date" in updates:
        events.append({
            "id": str(uuid.uuid4()),
            "kind": "followup_update",
            "title": "Follow-up updated",
            "detail": f"Next action: {updates.get('next_action', existing.get('next_action'))} on {updates.get('next_followup_date', existing.get('next_followup_date'))}",
            "actor_id": current["id"],
            "actor_name": current["name"],
            "timestamp": now,
        })

    ops = {"$set": updates}
    if events:
        ops["$push"] = {"timeline": {"$each": events}}
    await db.candidates.update_one({"id": cid}, ops)

    # When moved to "hired", clear follow-up (candidate goes to onboarding now)
    if "stage" in updates and updates["stage"] == "hired":
        await db.candidates.update_one({"id": cid}, {"$set": {"next_followup_date": None, "next_action": None}})
        # Increment job positions_filled
        if existing.get("job_position_id"):
            await db.jobs.update_one({"id": existing["job_position_id"]}, {"$inc": {"positions_filled": 1}})
            # Auto-close if positions filled
            job = await db.jobs.find_one({"id": existing["job_position_id"]}, {"_id": 0})
            if job and job.get("positions_filled", 0) >= job.get("positions_count", 1):
                await db.jobs.update_one({"id": existing["job_position_id"]}, {"$set": {"status": "closed", "closed_at": now}})

    # Auto-create onboarding when moved to "hired"
    if "stage" in updates and updates["stage"] == "hired":
        existing_ob = await db.onboardings.find_one({"candidate_id": cid})
        if not existing_ob:
            settings = await db.app_settings.find_one({"key": "default_checklists"})
            checklist_labels = settings.get("onboarding", []) if settings else []
            checklist = [{"id": str(uuid.uuid4()), "label": lbl, "completed": False, "note": None, "completed_at": None, "actor_name": None} for lbl in checklist_labels]
            ob = {
                "id": str(uuid.uuid4()),
                "candidate_id": cid,
                "company_id": existing["company_id"],
                "name": existing["name"],
                "email": existing["email"],
                "role": existing["role_applied"],
                "start_date": None,
                "next_followup_date": None,
                "status": "in_progress",
                "checklist": checklist,
                "timeline": [{"id": str(uuid.uuid4()), "kind": "created", "title": "Onboarding started", "detail": "Auto-created after hire", "actor_id": current["id"], "actor_name": current["name"], "timestamp": now}],
                "created_at": now,
                "updated_at": now,
            }
            await db.onboardings.insert_one(ob)

    await db.activity.insert_one(_add_activity(current, "candidate", cid, "updated", updates))
    d = await db.candidates.find_one({"id": cid}, {"_id": 0})
    return serialize_doc(d)


@router.delete("/{cid}")
async def delete_candidate(cid: str, current=Depends(require_roles("admin", "manager"))):
    await db.candidates.delete_one({"id": cid})
    await db.activity.insert_one(_add_activity(current, "candidate", cid, "deleted"))
    return {"ok": True}


@router.post("/{cid}/timeline")
async def add_timeline_event(cid: str, payload: TimelineEventCreate, current=Depends(get_current_user)):
    now = datetime.utcnow().isoformat()
    event = {
        "id": str(uuid.uuid4()),
        "kind": payload.kind,
        "title": payload.title,
        "detail": payload.detail,
        "actor_id": current["id"],
        "actor_name": current["name"],
        "timestamp": now,
    }
    await db.candidates.update_one({"id": cid}, {"$push": {"timeline": event}, "$set": {"updated_at": now}})
    await db.activity.insert_one(_add_activity(current, "candidate", cid, payload.kind, {"title": payload.title}))
    return event


@router.post("/{cid}/reset-timeline")
async def reset_timeline(cid: str, current=Depends(require_roles("admin"))):
    now = datetime.utcnow().isoformat()
    reset_event = {
        "id": str(uuid.uuid4()),
        "kind": "reset",
        "title": "Timeline reset",
        "detail": f"Reset by admin {current['name']}",
        "actor_id": current["id"],
        "actor_name": current["name"],
        "timestamp": now,
    }
    await db.candidates.update_one({"id": cid}, {"$set": {"timeline": [reset_event], "updated_at": now}})
    return {"ok": True}
