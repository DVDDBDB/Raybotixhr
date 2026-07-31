"""Companies endpoints."""
from datetime import datetime
import uuid
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends, Query

from auth import get_current_user, require_roles, assert_company_access
from database import db, serialize_doc, prepare_for_mongo
from models import CompanyCreate, CompanyUpdate

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("")
async def list_companies(current=Depends(get_current_user)):
    q = {}
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        q = {"id": {"$in": assigned}}
    docs = await db.companies.find(q, {"_id": 0}).sort("name", 1).to_list(1000)
    for d in docs:
        # Add counts to help sidebar
        d["candidate_count"] = await db.candidates.count_documents({"company_id": d["id"]})
        d["onboarding_count"] = await db.onboardings.count_documents({"company_id": d["id"], "status": {"$ne": "completed"}})
    return [serialize_doc(d) for d in docs]


@router.post("")
async def create_company(payload: CompanyCreate, current=Depends(require_roles("admin", "manager"))):
    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "created_at": now,
        "updated_at": now,
        "created_by": current["id"],
    }
    await db.companies.insert_one(prepare_for_mongo(doc))
    return serialize_doc({k: v for k, v in doc.items() if k != "_id"})


@router.get("/{company_id}")
async def get_company(company_id: str, current=Depends(get_current_user)):
    assert_company_access(current, company_id)
    c = await db.companies.find_one({"id": company_id}, {"_id": 0})
    if not c:
        raise HTTPException(status_code=404, detail="Company not found")
    return serialize_doc(c)


@router.patch("/{company_id}")
async def update_company(company_id: str, payload: CompanyUpdate, current=Depends(require_roles("admin", "manager"))):
    assert_company_access(current, company_id)
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    updates["updated_at"] = datetime.utcnow().isoformat()
    await db.companies.update_one({"id": company_id}, {"$set": updates})
    c = await db.companies.find_one({"id": company_id}, {"_id": 0})
    return serialize_doc(c)


@router.delete("/{company_id}")
async def delete_company(company_id: str, cascade: bool = Query(False), current=Depends(require_roles("admin"))):
    c = await db.companies.find_one({"id": company_id})
    if not c:
        raise HTTPException(status_code=404, detail="Company not found")
    await db.companies.delete_one({"id": company_id})
    if cascade:
        await db.candidates.delete_many({"company_id": company_id})
        await db.onboardings.delete_many({"company_id": company_id})
        await db.policies.delete_many({"company_id": company_id})
        await db.trainings.delete_many({"company_id": company_id})
        await db.offboardings.delete_many({"company_id": company_id})
        await db.payroll_employees.delete_many({"company_id": company_id})
        await db.payroll_runs.delete_many({"company_id": company_id})
        await db.email_templates.delete_many({"company_id": company_id})
    return {"ok": True, "cascade": cascade}
