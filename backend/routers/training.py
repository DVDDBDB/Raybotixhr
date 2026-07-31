"""Training endpoints."""
from datetime import datetime
import uuid
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends
from pydantic import EmailStr

from auth import get_current_user, assert_company_access
from database import db, serialize_doc, prepare_for_mongo
from models import TrainingCreate, TrainingUpdate, TrainingSendRequest
from email_service import send_email

router = APIRouter(prefix="/trainings", tags=["trainings"])


@router.get("")
async def list_trainings(company_id: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.trainings.find(q, {"_id": 0}).sort("updated_at", -1).to_list(500)
    return [serialize_doc(d) for d in docs]


@router.post("")
async def create_training(payload: TrainingCreate, current=Depends(get_current_user)):
    assert_company_access(current, payload.company_id)
    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "send_history": [],
        "created_at": now, "updated_at": now,
        "created_by": current["id"], "created_by_name": current["name"],
    }
    await db.trainings.insert_one(prepare_for_mongo(doc))
    return serialize_doc(doc)


@router.get("/{tid}")
async def get_training(tid: str, current=Depends(get_current_user)):
    d = await db.trainings.find_one({"id": tid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Training not found")
    return serialize_doc(d)


@router.patch("/{tid}")
async def update_training(tid: str, payload: TrainingUpdate, current=Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    updates["updated_at"] = datetime.utcnow().isoformat()
    await db.trainings.update_one({"id": tid}, {"$set": updates})
    d = await db.trainings.find_one({"id": tid}, {"_id": 0})
    return serialize_doc(d)


@router.delete("/{tid}")
async def delete_training(tid: str, current=Depends(get_current_user)):
    await db.trainings.delete_one({"id": tid})
    return {"ok": True}


@router.post("/{tid}/send")
async def send_training(tid: str, payload: TrainingSendRequest, current=Depends(get_current_user)):
    training = await db.trainings.find_one({"id": tid})
    if not training:
        raise HTTPException(status_code=404, detail="Training not found")

    recipients = set(payload.recipients or [])
    if payload.include_all_staff or payload.include_new_hires:
        emp_q = {"company_id": training["company_id"], "active": True}
        emps = await db.payroll_employees.find(emp_q, {"_id": 0, "email": 1}).to_list(2000)
        for e in emps:
            recipients.add(e["email"])
        if payload.include_new_hires:
            obs = await db.onboardings.find({"company_id": training["company_id"]}, {"_id": 0, "email": 1}).to_list(500)
            for o in obs:
                recipients.add(o["email"])

    company = await db.companies.find_one({"id": training["company_id"]}, {"_id": 0})
    cc = list(payload.cc or []) + list((company or {}).get("default_cc_emails", []))
    subject = payload.subject or f"Training: {training['title']}"
    body = (payload.body_prefix or "") + "\n\n" + training.get("content", "")

    result = await send_email(list(recipients), subject, body, cc=cc)
    now = datetime.utcnow().isoformat()
    entry = {
        "id": str(uuid.uuid4()),
        "to": list(recipients),
        "cc": cc,
        "subject": subject,
        "status": result.get("status"),
        "reason": result.get("reason"),
        "actor_name": current["name"],
        "timestamp": now,
    }
    await db.trainings.update_one({"id": tid}, {"$push": {"send_history": entry}, "$set": {"updated_at": now}})
    await db.activity.insert_one({
        "id": str(uuid.uuid4()),
        "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "training", "entity_id": tid,
        "action": "training_email_sent",
        "meta": {"recipients_count": len(recipients), "status": result.get("status")},
        "timestamp": now,
    })
    return {"ok": True, "result": result, "recipients_count": len(recipients), "cc": cc}
