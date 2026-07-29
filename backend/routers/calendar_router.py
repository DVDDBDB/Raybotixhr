"""Calendar endpoints - upcoming follow-ups as calendar events."""
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query

from auth import get_current_user
from database import db, serialize_doc

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("/events")
async def events(
    start: Optional[str] = None,
    end: Optional[str] = None,
    company_id: Optional[str] = None,
    current=Depends(get_current_user),
):
    # default 60-day window centered on today
    today = datetime.utcnow().date()
    s = start or (today - timedelta(days=15)).isoformat()
    e = end or (today + timedelta(days=45)).isoformat()

    q_common = {}
    if company_id:
        q_common["company_id"] = company_id
    if current["role"] == "staff":
        q_common["company_id"] = {"$in": current.get("assigned_company_ids") or []}

    # Candidates in pipeline (not hired/rejected)
    cands = await db.candidates.find({
        **q_common,
        "next_followup_date": {"$gte": s, "$lte": e, "$ne": None},
        "stage": {"$nin": ["hired", "rejected"]},
    }, {"_id": 0}).to_list(1000)

    obs = await db.onboardings.find({
        **q_common,
        "next_followup_date": {"$gte": s, "$lte": e, "$ne": None},
        "status": {"$ne": "completed"},
    }, {"_id": 0}).to_list(1000)

    # Companies for names
    all_cids = list({d["company_id"] for d in cands + obs})
    companies = await db.companies.find({"id": {"$in": all_cids}}, {"_id": 0, "id": 1, "name": 1}).to_list(1000)
    cmap = {c["id"]: c["name"] for c in companies}

    events_list = []
    today_iso = today.isoformat()
    for c in cands:
        events_list.append({
            "id": f"cand-{c['id']}", "entity_type": "candidate", "entity_id": c["id"],
            "title": c["name"], "subtitle": c["role_applied"],
            "date": c["next_followup_date"], "stage": c.get("stage"),
            "priority": c.get("priority", "p2"),
            "next_action": c.get("next_action"),
            "company_id": c["company_id"], "company_name": cmap.get(c["company_id"], ""),
            "overdue": c["next_followup_date"] < today_iso,
        })
    for o in obs:
        events_list.append({
            "id": f"ob-{o['id']}", "entity_type": "onboarding", "entity_id": o["id"],
            "title": o["name"], "subtitle": f"Onboarding · {o['role']}",
            "date": o["next_followup_date"], "stage": "onboarding",
            "priority": "p1", "next_action": "onboarding",
            "company_id": o["company_id"], "company_name": cmap.get(o["company_id"], ""),
            "overdue": o["next_followup_date"] < today_iso,
        })

    events_list.sort(key=lambda x: x["date"])
    return {"start": s, "end": e, "events": events_list}
