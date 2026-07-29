"""AI drafting + email sending endpoints."""
from datetime import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends

from auth import get_current_user
from database import db, serialize_doc
from models import (
    DraftEmailRequest, DraftPolicyRequest, DraftTrainingRequest,
    DraftLetterRequest, SendEmailRequest,
)
from ai_service import (
    draft_recruitment_email, draft_policy, draft_training_program, draft_letter,
)
from email_service import send_email, smtp_configured

router = APIRouter(prefix="/ai", tags=["ai"])
email_router = APIRouter(prefix="/emails", tags=["emails"])


@router.post("/draft-email")
async def ai_draft_email(payload: DraftEmailRequest, current=Depends(get_current_user)):
    candidate = {}
    company = {}
    if payload.candidate_id:
        candidate = await db.candidates.find_one({"id": payload.candidate_id}) or {}
        if candidate:
            company = await db.companies.find_one({"id": candidate.get("company_id")}) or {}
    elif payload.onboarding_id:
        ob = await db.onboardings.find_one({"id": payload.onboarding_id}) or {}
        if ob:
            candidate = {"name": ob.get("name"), "email": ob.get("email"), "role_applied": ob.get("role")}
            company = await db.companies.find_one({"id": ob.get("company_id")}) or {}
    if payload.company_id and not company:
        company = await db.companies.find_one({"id": payload.company_id}) or {}

    stage = payload.stage or candidate.get("stage") or "screening"
    result = await draft_recruitment_email(candidate, company, stage, payload.context)
    # Suggest CC list
    cc = list((company or {}).get("default_cc_emails", []))
    return {"subject": result["subject"], "body": result["body"], "suggested_cc": cc, "to": [candidate.get("email")] if candidate.get("email") else []}


@router.post("/draft-policy")
async def ai_draft_policy(payload: DraftPolicyRequest, current=Depends(get_current_user)):
    company = await db.companies.find_one({"id": payload.company_id}) or {}
    name = payload.company_name or company.get("name") or "the company"
    content = await draft_policy(name, payload.category, payload.extra_notes)
    return {"content": content}


@router.post("/draft-training")
async def ai_draft_training(payload: DraftTrainingRequest, current=Depends(get_current_user)):
    company = await db.companies.find_one({"id": payload.company_id}) or {}
    content = await draft_training_program(company.get("name", "the company"), payload.topic, payload.audience, payload.duration_minutes)
    return {"content": content}


@router.post("/draft-letter")
async def ai_draft_letter(payload: DraftLetterRequest, current=Depends(get_current_user)):
    content = await draft_letter(
        kind=payload.kind,
        employee_name=payload.employee_name,
        role=payload.role,
        company_name=payload.company_name,
        start_date=payload.start_date,
        exit_date=payload.exit_date,
        ctc=payload.ctc,
        extra_notes=payload.extra_notes,
    )
    return {"content": content}


# ---------------------------------------------------------------------------
# Send email
# ---------------------------------------------------------------------------
@email_router.post("/send")
async def send_email_endpoint(payload: SendEmailRequest, current=Depends(get_current_user)):
    # Auto-add company default CC
    cc = list(payload.cc or [])
    if payload.company_id:
        company = await db.companies.find_one({"id": payload.company_id}, {"_id": 0})
        if company:
            for e in company.get("default_cc_emails", []):
                if e not in cc:
                    cc.append(e)

    result = await send_email(payload.to, payload.subject, payload.body, cc=cc)
    now = datetime.utcnow().isoformat()

    # Log to activity + attach to entity timeline if applicable
    activity = {
        "id": str(uuid.uuid4()),
        "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": payload.entity_type, "entity_id": payload.entity_id,
        "action": "email_sent",
        "meta": {
            "to": payload.to, "cc": cc, "subject": payload.subject,
            "status": result.get("status"), "reason": result.get("reason"),
        },
        "timestamp": now,
    }
    await db.activity.insert_one(activity)

    if payload.entity_type == "candidate" and payload.entity_id:
        await db.candidates.update_one(
            {"id": payload.entity_id},
            {"$push": {"timeline": {
                "id": str(uuid.uuid4()),
                "kind": "email",
                "title": f"Email {result.get('status', 'sent')}: {payload.subject}",
                "detail": f"To: {', '.join(payload.to)} | CC: {', '.join(cc) if cc else '-'}",
                "actor_id": current["id"], "actor_name": current["name"],
                "timestamp": now,
            }}, "$set": {"updated_at": now}},
        )
    elif payload.entity_type == "onboarding" and payload.entity_id:
        await db.onboardings.update_one(
            {"id": payload.entity_id},
            {"$push": {"timeline": {
                "id": str(uuid.uuid4()),
                "kind": "email",
                "title": f"Email {result.get('status', 'sent')}: {payload.subject}",
                "detail": f"To: {', '.join(payload.to)} | CC: {', '.join(cc) if cc else '-'}",
                "actor_id": current["id"], "actor_name": current["name"],
                "timestamp": now,
            }}, "$set": {"updated_at": now}},
        )

    return {"result": result, "cc": cc}


@email_router.get("/history")
async def email_history(entity_type: Optional[str] = None, entity_id: Optional[str] = None, current=Depends(get_current_user)):
    q = {"action": "email_sent"}
    if entity_type:
        q["entity_type"] = entity_type
    if entity_id:
        q["entity_id"] = entity_id
    docs = await db.activity.find(q, {"_id": 0}).sort("timestamp", -1).to_list(200)
    return [serialize_doc(d) for d in docs]


@email_router.get("/smtp-status")
async def smtp_status(current=Depends(get_current_user)):
    configured = await smtp_configured()
    return {"configured": configured}
