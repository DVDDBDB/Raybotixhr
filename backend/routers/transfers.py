"""Company assignment transfer requests: staff/manager can request to reassign
an assigned company to another team member; admin approves or rejects."""
from datetime import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Query

from auth import get_current_user, get_admin
from database import db, serialize_doc
from models import TransferRequestCreate, TransferRequestDecision

router = APIRouter(prefix="/transfer-requests", tags=["transfers"])


async def _enrich(docs):
    """Attach names for company/from_user/to_user for UI convenience."""
    company_ids = list({d.get("company_id") for d in docs if d.get("company_id")})
    user_ids = list({uid for d in docs for uid in (d.get("from_user_id"), d.get("to_user_id"), d.get("reviewed_by")) if uid})
    companies = await db.companies.find({"id": {"$in": company_ids}}, {"_id": 0, "id": 1, "name": 1}).to_list(1000)
    users = await db.users.find({"id": {"$in": user_ids}}, {"_id": 0, "id": 1, "name": 1, "email": 1}).to_list(1000)
    cmap = {c["id"]: c["name"] for c in companies}
    umap = {u["id"]: u for u in users}
    out = []
    for d in docs:
        d = dict(d)
        d["company_name"] = cmap.get(d.get("company_id"), "Unknown")
        d["from_user_name"] = (umap.get(d.get("from_user_id")) or {}).get("name")
        d["from_user_email"] = (umap.get(d.get("from_user_id")) or {}).get("email")
        d["to_user_name"] = (umap.get(d.get("to_user_id")) or {}).get("name")
        d["to_user_email"] = (umap.get(d.get("to_user_id")) or {}).get("email")
        d["reviewed_by_name"] = (umap.get(d.get("reviewed_by")) or {}).get("name") if d.get("reviewed_by") else None
        out.append(serialize_doc(d))
    return out


@router.get("")
async def list_requests(
    status: Optional[str] = Query(None, description="pending|approved|rejected"),
    current=Depends(get_current_user),
):
    q = {}
    if status:
        q["status"] = status
    if current["role"] != "admin":
        # Staff/managers see requests they created or are being transferred to them
        q["$or"] = [{"from_user_id": current["id"]}, {"to_user_id": current["id"]}]
    docs = await db.transfer_requests.find(q, {"_id": 0}).sort("requested_at", -1).to_list(500)
    return await _enrich(docs)


@router.get("/teammates")
async def list_teammates(current=Depends(get_current_user)):
    """List active teammates (non-admin, not self) that a company can be transferred to.
    Available to any authenticated user so the transfer form can populate."""
    users = await db.users.find(
        {"active": True, "role": {"$ne": "admin"}, "id": {"$ne": current["id"]}},
        {"_id": 0, "id": 1, "name": 1, "email": 1, "role": 1},
    ).sort("name", 1).to_list(500)
    return [serialize_doc(u) for u in users]


@router.post("")
async def create_request(payload: TransferRequestCreate, current=Depends(get_current_user)):
    # Verify company exists and requester has access
    company = await db.companies.find_one({"id": payload.company_id}, {"_id": 0})
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if payload.company_id not in assigned:
            raise HTTPException(status_code=403, detail="You are not assigned to this company")

    # Verify recipient user exists and is not the same as requester
    target = await db.users.find_one({"id": payload.to_user_id}, {"_id": 0})
    if not target:
        raise HTTPException(status_code=404, detail="Target user not found")
    if not target.get("active", True):
        raise HTTPException(status_code=400, detail="Target user is inactive")
    if target["id"] == current["id"]:
        raise HTTPException(status_code=400, detail="Cannot transfer to yourself")
    if target.get("role") == "admin":
        raise HTTPException(status_code=400, detail="Cannot transfer to an admin user")

    # Prevent duplicate pending
    existing = await db.transfer_requests.find_one({
        "company_id": payload.company_id,
        "from_user_id": current["id"],
        "to_user_id": payload.to_user_id,
        "status": "pending",
    })
    if existing:
        raise HTTPException(status_code=400, detail="A pending request already exists for this transfer")

    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        "company_id": payload.company_id,
        "from_user_id": current["id"],
        "to_user_id": payload.to_user_id,
        "reason": payload.reason,
        "status": "pending",
        "requested_at": now,
        "reviewed_at": None,
        "reviewed_by": None,
        "review_note": None,
    }
    await db.transfer_requests.insert_one(doc)
    await db.activity.insert_one({
        "id": str(uuid.uuid4()),
        "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "transfer_request", "entity_id": doc["id"],
        "action": "created",
        "meta": {"company_id": payload.company_id, "to_user_id": payload.to_user_id},
        "timestamp": now,
    })
    return (await _enrich([doc]))[0]


@router.post("/{rid}/approve")
async def approve_request(rid: str, payload: TransferRequestDecision, current=Depends(get_admin)):
    req = await db.transfer_requests.find_one({"id": rid}, {"_id": 0})
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    if req["status"] != "pending":
        raise HTTPException(status_code=400, detail=f"Request already {req['status']}")

    company_id = req["company_id"]
    from_uid = req["from_user_id"]
    to_uid = req["to_user_id"]

    # Remove from source user (if present)
    await db.users.update_one({"id": from_uid}, {"$pull": {"assigned_company_ids": company_id}})
    # Add to target user
    await db.users.update_one({"id": to_uid}, {"$addToSet": {"assigned_company_ids": company_id}})

    now = datetime.utcnow().isoformat()
    await db.transfer_requests.update_one({"id": rid}, {"$set": {
        "status": "approved",
        "reviewed_at": now,
        "reviewed_by": current["id"],
        "review_note": payload.note,
    }})
    await db.activity.insert_one({
        "id": str(uuid.uuid4()),
        "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "transfer_request", "entity_id": rid,
        "action": "approved",
        "meta": {"company_id": company_id, "from_user_id": from_uid, "to_user_id": to_uid},
        "timestamp": now,
    })
    d = await db.transfer_requests.find_one({"id": rid}, {"_id": 0})
    return (await _enrich([d]))[0]


@router.post("/{rid}/reject")
async def reject_request(rid: str, payload: TransferRequestDecision, current=Depends(get_admin)):
    req = await db.transfer_requests.find_one({"id": rid}, {"_id": 0})
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    if req["status"] != "pending":
        raise HTTPException(status_code=400, detail=f"Request already {req['status']}")
    now = datetime.utcnow().isoformat()
    await db.transfer_requests.update_one({"id": rid}, {"$set": {
        "status": "rejected",
        "reviewed_at": now,
        "reviewed_by": current["id"],
        "review_note": payload.note,
    }})
    await db.activity.insert_one({
        "id": str(uuid.uuid4()),
        "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "transfer_request", "entity_id": rid,
        "action": "rejected",
        "meta": {"note": payload.note},
        "timestamp": now,
    })
    d = await db.transfer_requests.find_one({"id": rid}, {"_id": 0})
    return (await _enrich([d]))[0]


@router.delete("/{rid}")
async def cancel_request(rid: str, current=Depends(get_current_user)):
    req = await db.transfer_requests.find_one({"id": rid}, {"_id": 0})
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    if current["role"] != "admin" and req.get("from_user_id") != current["id"]:
        raise HTTPException(status_code=403, detail="Only requester or admin can cancel")
    if req["status"] != "pending":
        raise HTTPException(status_code=400, detail="Only pending requests can be cancelled")
    await db.transfer_requests.delete_one({"id": rid})
    return {"ok": True}


# ---------------------------------------------------------------------------
# Convenience: admin assigns/unassigns a company to a user directly (no approval)
# ---------------------------------------------------------------------------
@router.post("/assign")
async def admin_assign(company_id: str, user_id: str, current=Depends(get_admin)):
    await db.users.update_one({"id": user_id}, {"$addToSet": {"assigned_company_ids": company_id}})
    return {"ok": True}


@router.post("/unassign")
async def admin_unassign(company_id: str, user_id: str, current=Depends(get_admin)):
    await db.users.update_one({"id": user_id}, {"$pull": {"assigned_company_ids": company_id}})
    return {"ok": True}
