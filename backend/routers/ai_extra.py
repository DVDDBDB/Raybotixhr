"""AI-powered candidate rating + save-as-template."""
import re
from datetime import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import get_current_user
from database import db, serialize_doc
from ai_service import _one_shot

router = APIRouter(prefix="/ai", tags=["ai-extra"])


class RatingRequest(BaseModel):
    candidate_id: str
    job_id: Optional[str] = None


def _keyword_score(resume_blob: str, skills: list) -> tuple[float, list]:
    if not skills:
        return 0.0, []
    blob = resume_blob.lower()
    matched = [s for s in skills if s.lower() in blob]
    return round(100 * len(matched) / len(skills), 1), matched


@router.post("/rate-candidate")
async def rate_candidate(payload: RatingRequest, current=Depends(get_current_user)):
    candidate = await db.candidates.find_one({"id": payload.candidate_id})
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    job = None
    if payload.job_id:
        job = await db.jobs.find_one({"id": payload.job_id})
    elif candidate.get("job_position_id"):
        job = await db.jobs.find_one({"id": candidate["job_position_id"]})
    if not job:
        raise HTTPException(status_code=400, detail="No job position linked to this candidate")

    resume_blob = " \n".join([
        candidate.get("resume_text") or "",
        candidate.get("notes") or "",
        f"Applied for: {candidate.get('role_applied','')}",
        f"Experience years: {candidate.get('experience_years') or ''}",
        f"Expected CTC: {candidate.get('expected_ctc') or ''}",
    ])
    skills = job.get("skills") or []
    kw_score, matched = _keyword_score(resume_blob, skills)

    system = (
        "You are a senior HR analyst. Rate how well the candidate matches the job requirement "
        "on a 0-100 scale. Consider role fit, experience, skills, expected CTC vs range, and "
        "any red flags. Return STRICT JSON with keys: score (0-100 integer), reasoning (2-3 short sentences), strengths (list of strings, max 4), gaps (list of strings, max 4). No other text."
    )
    prompt = (
        f"JOB\n----\nTitle: {job.get('title')}\nDepartment: {job.get('department')}\n"
        f"Experience: {job.get('experience_min')}-{job.get('experience_max')} yrs\n"
        f"CTC range: {job.get('ctc_min')}-{job.get('ctc_max')}\n"
        f"Skills required: {', '.join(skills)}\n"
        f"Description: {(job.get('description') or '')[:1500]}\n\n"
        f"CANDIDATE\n----\nName: {candidate.get('name')}\nRole applied: {candidate.get('role_applied')}\n"
        f"Experience yrs: {candidate.get('experience_years')}\n"
        f"Expected CTC: {candidate.get('expected_ctc')}\nCurrent CTC: {candidate.get('current_ctc')}\n"
        f"Notes: {(candidate.get('notes') or '')[:800]}\n"
        f"Resume text: {(candidate.get('resume_text') or '')[:1500]}\n"
    )
    text = await _one_shot(system, prompt)
    ai = {"score": None, "reasoning": text, "strengths": [], "gaps": []}
    try:
        import json
        # Strip fences if any
        clean = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
        parsed = json.loads(clean)
        ai = {
            "score": int(parsed.get("score", 0)),
            "reasoning": str(parsed.get("reasoning", ""))[:1200],
            "strengths": list(parsed.get("strengths") or [])[:6],
            "gaps": list(parsed.get("gaps") or [])[:6],
        }
    except Exception:
        # Fallback: try to extract score with regex
        m = re.search(r"(?:score|rating)[:\s]+(\d{1,3})", text, re.I)
        if m:
            try: ai["score"] = int(m.group(1))
            except Exception: pass

    # Combined rating: AI score (main) + keyword coverage as tiebreaker
    combined = None
    if ai.get("score") is not None:
        combined = round(0.85 * ai["score"] + 0.15 * kw_score, 1)

    result = {
        "ai_score": ai.get("score"),
        "ai_reasoning": ai.get("reasoning"),
        "strengths": ai.get("strengths"),
        "gaps": ai.get("gaps"),
        "keyword_score": kw_score,
        "matched_keywords": matched,
        "combined_score": combined,
        "rated_at": datetime.utcnow().isoformat(),
    }
    await db.candidates.update_one(
        {"id": candidate["id"]},
        {"$set": {"ai_rating": combined or ai.get("score"), "rating_detail": result}},
    )
    return result


class SaveTemplateFromDraftRequest(BaseModel):
    company_id: Optional[str] = None
    name: str
    category: str  # recruitment|policy|training|offboarding|letter
    stage: Optional[str] = None
    subject: str = ""
    body: str


@router.post("/save-as-template")
async def save_as_template(payload: SaveTemplateFromDraftRequest, current=Depends(get_current_user)):
    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        "company_id": payload.company_id,
        "name": payload.name,
        "category": payload.category,
        "stage": payload.stage,
        "subject": payload.subject,
        "body": payload.body,
        "created_at": now,
        "created_by": current["id"],
        "created_by_name": current["name"],
    }
    await db.email_templates.insert_one(doc)
    return serialize_doc(doc)
