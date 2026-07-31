"""HR Policies endpoints."""
from datetime import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends

from auth import get_current_user, assert_company_access
from database import db, serialize_doc, prepare_for_mongo
from models import PolicyCreate, PolicyUpdate

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("")
async def list_policies(company_id: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.policies.find(q, {"_id": 0}).sort("updated_at", -1).to_list(500)
    return [serialize_doc(d) for d in docs]


@router.post("")
async def create_policy(payload: PolicyCreate, current=Depends(get_current_user)):
    assert_company_access(current, payload.company_id)
    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "version": 1,
        "history": [],
        "created_at": now, "updated_at": now,
        "created_by": current["id"], "created_by_name": current["name"],
    }
    await db.policies.insert_one(prepare_for_mongo(doc))
    return serialize_doc(doc)


@router.get("/{pid}")
async def get_policy(pid: str, current=Depends(get_current_user)):
    d = await db.policies.find_one({"id": pid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Policy not found")
    return serialize_doc(d)


@router.patch("/{pid}")
async def update_policy(pid: str, payload: PolicyUpdate, current=Depends(get_current_user)):
    existing = await db.policies.find_one({"id": pid})
    if not existing:
        raise HTTPException(status_code=404, detail="Policy not found")
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    now = datetime.utcnow().isoformat()
    # If content changed, snapshot old version to history
    if "content" in updates and updates["content"] != existing.get("content"):
        history_entry = {
            "version": existing.get("version", 1),
            "content": existing.get("content", ""),
            "saved_at": existing.get("updated_at", now),
            "actor_name": current["name"],
        }
        updates["version"] = existing.get("version", 1) + 1
        updates["updated_at"] = now
        await db.policies.update_one({"id": pid}, {"$set": updates, "$push": {"history": history_entry}})
    else:
        updates["updated_at"] = now
        await db.policies.update_one({"id": pid}, {"$set": updates})
    d = await db.policies.find_one({"id": pid}, {"_id": 0})
    return serialize_doc(d)


@router.delete("/{pid}")
async def delete_policy(pid: str, current=Depends(get_current_user)):
    await db.policies.delete_one({"id": pid})
    return {"ok": True}
