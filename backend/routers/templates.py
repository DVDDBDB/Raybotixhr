"""Email Templates endpoints."""
from datetime import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends

from auth import get_current_user
from database import db, serialize_doc, prepare_for_mongo
from models import EmailTemplateCreate, EmailTemplateUpdate

router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("")
async def list_templates(company_id: Optional[str] = None, category: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id is not None:
        # Include global (company_id null) + company-specific
        q = {"$or": [{"company_id": company_id}, {"company_id": None}]}
    if category:
        q = {**q, "category": category} if not q.get("$or") else {"$and": [q, {"category": category}]}
    docs = await db.email_templates.find(q, {"_id": 0}).sort([("category", 1), ("stage", 1)]).to_list(500)
    return [serialize_doc(d) for d in docs]


@router.post("")
async def create_template(payload: EmailTemplateCreate, current=Depends(get_current_user)):
    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "created_at": now, "updated_at": now,
    }
    await db.email_templates.insert_one(prepare_for_mongo(doc))
    return serialize_doc(doc)


@router.patch("/{tid}")
async def update_template(tid: str, payload: EmailTemplateUpdate, current=Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    updates["updated_at"] = datetime.utcnow().isoformat()
    await db.email_templates.update_one({"id": tid}, {"$set": updates})
    d = await db.email_templates.find_one({"id": tid}, {"_id": 0})
    return serialize_doc(d)


@router.delete("/{tid}")
async def delete_template(tid: str, current=Depends(get_current_user)):
    await db.email_templates.delete_one({"id": tid})
    return {"ok": True}
