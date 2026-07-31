"""Job Positions / Requirements endpoints."""
from datetime import datetime
import uuid
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, EmailStr

from auth import get_current_user, require_roles, assert_company_access
from database import db, serialize_doc, prepare_for_mongo
from ai_service import _one_shot
from email_service import send_email

router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobCreate(BaseModel):
    company_id: str
    title: str
    positions_count: int = 1
    department: Optional[str] = None
    location: Optional[str] = None
    employment_type: Optional[str] = "Full-time"
    experience_min: Optional[float] = None
    experience_max: Optional[float] = None
    ctc_min: Optional[float] = None
    ctc_max: Optional[float] = None
    skills: List[str] = []
    description: str = ""
    priority: str = "p1"


class JobUpdate(BaseModel):
    title: Optional[str] = None
    positions_count: Optional[int] = None
    department: Optional[str] = None
    location: Optional[str] = None
    employment_type: Optional[str] = None
    experience_min: Optional[float] = None
    experience_max: Optional[float] = None
    ctc_min: Optional[float] = None
    ctc_max: Optional[float] = None
    skills: Optional[List[str]] = None
    description: Optional[str] = None
    priority: Optional[str] = None


class JobDraftRequest(BaseModel):
    company_id: str
    title: str
    department: Optional[str] = None
    skills: List[str] = []
    experience_min: Optional[float] = None
    experience_max: Optional[float] = None
    extra_notes: Optional[str] = None


class JobApprovalRequest(BaseModel):
    to: List[EmailStr] = []
    cc: List[EmailStr] = []
    subject: Optional[str] = None
    message: Optional[str] = None


@router.get("")
async def list_jobs(company_id: Optional[str] = None, status: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if status:
        q["status"] = status
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.jobs.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)
    # Attach applicant counts
    for d in docs:
        d["applicants_count"] = await db.candidates.count_documents({"job_position_id": d["id"]})
        d["hired_count"] = await db.candidates.count_documents({"job_position_id": d["id"], "stage": "hired"})
    return [serialize_doc(d) for d in docs]


@router.post("")
async def create_job(payload: JobCreate, current=Depends(get_current_user)):
    assert_company_access(current, payload.company_id)
    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "status": "draft",  # draft|pending_approval|approved|closed
        "positions_filled": 0,
        "approval_history": [],
        "created_at": now, "updated_at": now,
        "created_by": current["id"], "created_by_name": current["name"],
    }
    await db.jobs.insert_one(prepare_for_mongo(doc))
    await db.activity.insert_one({
        "id": str(uuid.uuid4()), "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "job", "entity_id": doc["id"], "action": "created",
        "meta": {"title": payload.title, "positions_count": payload.positions_count},
        "timestamp": now,
    })
    return serialize_doc(doc)


@router.get("/{jid}")
async def get_job(jid: str, current=Depends(get_current_user)):
    d = await db.jobs.find_one({"id": jid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Job not found")
    d["applicants_count"] = await db.candidates.count_documents({"job_position_id": jid})
    d["hired_count"] = await db.candidates.count_documents({"job_position_id": jid, "stage": "hired"})
    return serialize_doc(d)


@router.patch("/{jid}")
async def update_job(jid: str, payload: JobUpdate, current=Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    updates["updated_at"] = datetime.utcnow().isoformat()
    await db.jobs.update_one({"id": jid}, {"$set": updates})
    d = await db.jobs.find_one({"id": jid}, {"_id": 0})
    return serialize_doc(d)


@router.delete("/{jid}")
async def delete_job(jid: str, current=Depends(require_roles("admin", "manager"))):
    await db.jobs.delete_one({"id": jid})
    return {"ok": True}


@router.post("/draft-description")
async def ai_draft_description(payload: JobDraftRequest, current=Depends(get_current_user)):
    company = await db.companies.find_one({"id": payload.company_id}, {"_id": 0}) or {}
    system = (
        "You write compelling, structured job descriptions for Indian hiring. "
        "Return markdown with these sections: About the Role, Key Responsibilities, "
        "Required Qualifications, Nice to Have, Interview Process, Compensation. "
        "Be specific and concise."
    )
    prompt = (
        f"Draft a job description for role '{payload.title}' at company '{company.get('name','the client')}' "
        f"({company.get('industry','')}). Department: {payload.department or 'N/A'}. "
        f"Experience: {payload.experience_min or 0}-{payload.experience_max or 5} years. "
        f"Skills: {', '.join(payload.skills or []) or 'not specified'}. "
        f"Additional notes: {payload.extra_notes or 'none'}. Return markdown only."
    )
    content = await _one_shot(system, prompt)
    return {"description": content}


@router.post("/{jid}/send-for-approval")
async def send_for_approval(jid: str, payload: JobApprovalRequest, current=Depends(get_current_user)):
    job = await db.jobs.find_one({"id": jid})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    company = await db.companies.find_one({"id": job["company_id"]}, {"_id": 0}) or {}

    # Auto-fill recipients from directors if not provided
    to = list(payload.to or [])
    cc = list(payload.cc or [])
    if not to:
        to = [d["email"] for d in (company.get("directors") or []) if d.get("email")]
    # Always include company default CC
    for e in company.get("default_cc_emails", []) or []:
        if e not in cc and e not in to:
            cc.append(e)

    subject = payload.subject or f"Job requisition approval needed: {job['title']} at {company.get('name','')}"
    approve_link = f"(Log into HR Compass → {company.get('name','')} → Job Requirements → Approve)"
    body = (
        f"Hi,\n\nPlease review and approve the following job requirement:\n\n"
        f"Role: {job['title']}\n"
        f"Positions: {job.get('positions_count', 1)}\n"
        f"Department: {job.get('department','—')}\n"
        f"Location: {job.get('location','—')}\n"
        f"Employment: {job.get('employment_type','—')}\n"
        f"Experience: {job.get('experience_min','?')}-{job.get('experience_max','?')} yrs\n"
        f"CTC range: {job.get('ctc_min','—')} - {job.get('ctc_max','—')}\n"
        f"Skills: {', '.join(job.get('skills') or []) or '—'}\n\n"
        f"---\nJOB DESCRIPTION\n---\n{job.get('description','')}\n\n"
        f"{payload.message or ''}\n\nTo approve: {approve_link}\n\nThanks,\nHR Compass"
    )

    result = await send_email(to, subject, body, cc=cc)
    now = datetime.utcnow().isoformat()
    entry = {
        "id": str(uuid.uuid4()),
        "action": "sent_for_approval",
        "to": to, "cc": cc, "subject": subject,
        "status": result.get("status"), "reason": result.get("reason"),
        "actor_name": current["name"], "timestamp": now,
    }
    await db.jobs.update_one({"id": jid}, {"$set": {"status": "pending_approval", "updated_at": now}, "$push": {"approval_history": entry}})
    await db.activity.insert_one({
        "id": str(uuid.uuid4()), "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "job", "entity_id": jid, "action": "email_sent",
        "meta": {"purpose": "approval", "to": to, "cc": cc, "status": result.get("status")}, "timestamp": now,
    })
    return {"ok": True, "result": result, "to": to, "cc": cc}


class ApproveRequest(BaseModel):
    note: Optional[str] = None


@router.post("/{jid}/approve")
async def approve_job(jid: str, payload: ApproveRequest, current=Depends(get_current_user)):
    job = await db.jobs.find_one({"id": jid})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    now = datetime.utcnow().isoformat()
    entry = {
        "id": str(uuid.uuid4()), "action": "approved",
        "note": payload.note, "actor_name": current["name"], "timestamp": now,
    }
    updates = {"status": "approved", "updated_at": now}
    # opened_at is set only the first time job moves to approved (position becomes "open")
    if not job.get("opened_at"):
        updates["opened_at"] = now
    updates["approved_at"] = now
    updates["approved_by"] = current["id"]
    updates["approved_by_name"] = current["name"]
    await db.jobs.update_one({"id": jid}, {"$set": updates, "$push": {"approval_history": entry}})
    await db.activity.insert_one({
        "id": str(uuid.uuid4()), "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "job", "entity_id": jid, "action": "job_approved",
        "meta": {"title": job.get("title")}, "timestamp": now,
    })
    return {"ok": True}


@router.post("/{jid}/close")
async def close_job(jid: str, current=Depends(get_current_user)):
    job = await db.jobs.find_one({"id": jid})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    now = datetime.utcnow().isoformat()
    # Compute days_to_close if opened_at present
    days_to_close = None
    if job.get("opened_at"):
        try:
            opened = datetime.fromisoformat(job["opened_at"])
            days_to_close = round((datetime.utcnow() - opened).total_seconds() / 86400.0, 2)
        except Exception:
            pass
    updates = {"status": "closed", "closed_at": now, "updated_at": now}
    if days_to_close is not None:
        updates["days_to_close"] = days_to_close
    await db.jobs.update_one({"id": jid}, {"$set": updates})
    # Auto-archive all candidates linked to this job (keeps them in DB but out of active recruitment)
    archive_res = await db.candidates.update_many(
        {"job_position_id": jid, "archived": {"$ne": True}},
        {"$set": {
            "archived": True,
            "archived_at": now,
            "archived_reason": "job_closed",
        }},
    )
    await db.activity.insert_one({
        "id": str(uuid.uuid4()), "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "job", "entity_id": jid, "action": "job_closed",
        "meta": {
            "title": job.get("title"),
            "days_to_close": days_to_close,
            "candidates_archived": archive_res.modified_count if archive_res else 0,
        }, "timestamp": now,
    })
    return {"ok": True, "days_to_close": days_to_close, "candidates_archived": archive_res.modified_count if archive_res else 0}


@router.post("/{jid}/reopen")
async def reopen_job(jid: str, current=Depends(get_current_user)):
    job = await db.jobs.find_one({"id": jid})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    now = datetime.utcnow().isoformat()
    updates = {"status": "approved", "updated_at": now}
    # reset opened_at to now (new open window)
    updates["opened_at"] = now
    await db.jobs.update_one({"id": jid}, {"$set": updates, "$unset": {"closed_at": ""}})
    # Un-archive candidates that were archived when this job was closed
    unarchive_res = await db.candidates.update_many(
        {"job_position_id": jid, "archived": True, "archived_reason": "job_closed"},
        {"$set": {"archived": False, "unarchived_at": now}},
    )
    await db.activity.insert_one({
        "id": str(uuid.uuid4()), "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "job", "entity_id": jid, "action": "job_reopened",
        "meta": {
            "title": job.get("title"),
            "candidates_restored": unarchive_res.modified_count if unarchive_res else 0,
        }, "timestamp": now,
    })
    return {"ok": True, "candidates_restored": unarchive_res.modified_count if unarchive_res else 0}


@router.get("/{jid}/candidates")
async def job_candidates(jid: str, current=Depends(get_current_user)):
    job = await db.jobs.find_one({"id": jid}, {"_id": 0})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    cands = await db.candidates.find({"job_position_id": jid}, {"_id": 0}).to_list(500)
    # Compute simple keyword score (AI score is on-demand)
    skills = [s.lower() for s in (job.get("skills") or [])]
    for c in cands:
        blob = " ".join([c.get("resume_text") or "", c.get("notes") or "", c.get("role_applied") or ""]).lower()
        matched = [s for s in skills if s and s in blob]
        c["keyword_score"] = round(100 * len(matched) / max(len(skills), 1), 1) if skills else None
        c["matched_keywords"] = matched
    # Sort by combined rating if present, else keyword score
    def _sortkey(c):
        return (- (c.get("ai_rating") or 0), - (c.get("keyword_score") or 0))
    cands.sort(key=_sortkey)
    return [serialize_doc(c) for c in cands]
