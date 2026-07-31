"""Candidates + Recruitment endpoints."""
from datetime import datetime
import uuid
import asyncio
import logging
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends, Query, BackgroundTasks

from auth import get_current_user, require_roles, assert_company_access
from database import db, serialize_doc, prepare_for_mongo
from models import CandidateCreate, CandidateUpdate, TimelineEventCreate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/candidates", tags=["candidates"])


async def _auto_rate_candidate(candidate_id: str, job_id: str):
    """Fire-and-forget AI rating of a candidate against a job."""
    try:
        # Import here to avoid circular
        from routers.ai_extra import rate_candidate, RatingRequest  # noqa

        # We call the internal helper directly to avoid needing HTTP + auth
        candidate = await db.candidates.find_one({"id": candidate_id})
        job = await db.jobs.find_one({"id": job_id})
        if not candidate or not job:
            return
        # Reuse the rating logic (light copy so we don't require request context)
        from ai_service import _one_shot
        import re, json
        resume_blob = " \n".join([
            candidate.get("resume_text") or "",
            candidate.get("notes") or "",
            f"Applied for: {candidate.get('role_applied','')}",
            f"Experience years: {candidate.get('experience_years') or ''}",
            f"Expected CTC: {candidate.get('expected_ctc') or ''}",
        ])
        skills = job.get("skills") or []
        blob_lower = resume_blob.lower()
        matched = [s for s in skills if s.lower() in blob_lower]
        kw_score = round(100 * len(matched) / max(len(skills), 1), 1) if skills else 0.0
        system = (
            "You are a senior HR analyst. Rate how well the candidate matches the job requirement "
            "on a 0-100 scale. Return STRICT JSON with keys: score, reasoning, strengths (list), gaps (list)."
        )
        prompt = (
            f"JOB: {job.get('title')} exp {job.get('experience_min')}-{job.get('experience_max')} yrs, "
            f"skills: {', '.join(skills)}. Description: {(job.get('description') or '')[:1000]}\n\n"
            f"CANDIDATE: {candidate.get('name')} for {candidate.get('role_applied')}, "
            f"experience {candidate.get('experience_years')} yrs, expected CTC {candidate.get('expected_ctc')}, "
            f"notes: {(candidate.get('notes') or '')[:600]}, resume: {(candidate.get('resume_text') or '')[:1000]}"
        )
        text = await _one_shot(system, prompt)
        ai = {"score": None, "reasoning": text, "strengths": [], "gaps": []}
        try:
            clean = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
            parsed = json.loads(clean)
            ai = {
                "score": int(parsed.get("score", 0)),
                "reasoning": str(parsed.get("reasoning", ""))[:1200],
                "strengths": list(parsed.get("strengths") or [])[:6],
                "gaps": list(parsed.get("gaps") or [])[:6],
            }
        except Exception:
            m = re.search(r"(?:score|rating)[:\s]+(\d{1,3})", text, re.I)
            if m:
                try: ai["score"] = int(m.group(1))
                except Exception: pass
        combined = None
        if ai.get("score") is not None:
            combined = round(0.85 * ai["score"] + 0.15 * kw_score, 1)
        detail = {
            "ai_score": ai.get("score"),
            "ai_reasoning": ai.get("reasoning"),
            "strengths": ai.get("strengths"),
            "gaps": ai.get("gaps"),
            "keyword_score": kw_score,
            "matched_keywords": matched,
            "combined_score": combined,
            "auto": True,
            "rated_at": datetime.utcnow().isoformat(),
        }
        await db.candidates.update_one(
            {"id": candidate_id},
            {"$set": {"ai_rating": combined or ai.get("score"), "rating_detail": detail}},
        )
    except Exception as e:
        logger.exception("Auto-rate failed for candidate %s: %s", candidate_id, e)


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
    view: str = Query("active", description="active|archived|all"),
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
    # Archive filter
    if view == "active":
        q["archived"] = {"$ne": True}
    elif view == "archived":
        q["archived"] = True
    # view == "all" -> no filter
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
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
async def create_candidate(payload: CandidateCreate, background_tasks: BackgroundTasks, current=Depends(get_current_user)):
    assert_company_access(current, payload.company_id)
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
    # Fire-and-forget auto-rate if linked to job
    if payload.job_position_id:
        background_tasks.add_task(_auto_rate_candidate, doc["id"], payload.job_position_id)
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
                close_updates = {"status": "closed", "closed_at": now}
                if job.get("opened_at"):
                    try:
                        opened = datetime.fromisoformat(job["opened_at"])
                        close_updates["days_to_close"] = round((datetime.utcnow() - opened).total_seconds() / 86400.0, 2)
                    except Exception:
                        pass
                await db.jobs.update_one({"id": existing["job_position_id"]}, {"$set": close_updates})
                # Auto-archive all remaining non-hired candidates linked to this job
                archive_res = await db.candidates.update_many(
                    {
                        "job_position_id": existing["job_position_id"],
                        "id": {"$ne": cid},
                        "stage": {"$ne": "hired"},
                        "archived": {"$ne": True},
                    },
                    {"$set": {
                        "archived": True,
                        "archived_at": now,
                        "archived_reason": "job_closed",
                    }},
                )
                await db.activity.insert_one({
                    "id": str(uuid.uuid4()), "actor_id": current["id"], "actor_name": current["name"],
                    "entity_type": "job", "entity_id": existing["job_position_id"], "action": "job_closed",
                    "meta": {
                        "title": job.get("title"), "auto": True, "reason": "positions_filled",
                        "days_to_close": close_updates.get("days_to_close"),
                        "candidates_archived": archive_res.modified_count if archive_res else 0,
                    },
                    "timestamp": now,
                })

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
