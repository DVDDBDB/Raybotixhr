"""Dashboard endpoints: aggregated tasks + KPIs."""
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query

from auth import get_current_user
from database import db, serialize_doc

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _iso_today():
    return datetime.utcnow().date().isoformat()


def _iso_days_ahead(days: int) -> str:
    return (datetime.utcnow().date() + timedelta(days=days)).isoformat()


@router.get("/summary")
async def summary(scope: str = Query("week"), current=Depends(get_current_user)):
    now = datetime.utcnow()
    today = now.date().isoformat()

    if scope == "today":
        end = today
    elif scope == "month":
        end = _iso_days_ahead(30)
    else:
        end = _iso_days_ahead(7)

    # Candidate filters based on role
    q = {}
    if current["role"] != "admin":
        q["company_id"] = {"$in": current.get("assigned_company_ids") or []}

    total_candidates = await db.candidates.count_documents(q)
    in_pipeline = await db.candidates.count_documents({**q, "stage": {"$in": ["sourced", "screening", "interview", "offer"]}})
    interviews_today = await db.activity.count_documents({"action": "interview", "timestamp": {"$gte": today}})
    calls_today = await db.activity.count_documents({"action": "call", "timestamp": {"$gte": today}})

    onboardings_active = await db.onboardings.count_documents({**({"company_id": q["company_id"]} if "company_id" in q else {}), "status": {"$ne": "completed"}})

    # Upcoming follow-ups from candidates
    followup_q = {**q, "next_followup_date": {"$lte": end, "$ne": None}, "stage": {"$nin": ["hired", "rejected"]}}
    followups = await db.candidates.find(followup_q, {"_id": 0}).sort("next_followup_date", 1).to_list(200)

    # Companies map
    company_ids = list({c["company_id"] for c in followups})
    companies = await db.companies.find({"id": {"$in": company_ids}}, {"_id": 0, "id": 1, "name": 1}).to_list(1000)
    cmap = {c["id"]: c["name"] for c in companies}

    tasks = []
    for c in followups:
        due = c.get("next_followup_date")
        overdue = bool(due and due < today)
        tasks.append({
            "id": c["id"],
            "entity_type": "candidate",
            "title": c["name"],
            "subtitle": c["role_applied"],
            "company_id": c["company_id"],
            "company_name": cmap.get(c["company_id"], "Unknown"),
            "next_action": c.get("next_action"),
            "next_followup_date": due,
            "priority": c.get("priority", "p2"),
            "stage": c.get("stage"),
            "overdue": overdue,
        })

    # Onboarding tasks
    ob_q = {**({"company_id": q["company_id"]} if "company_id" in q else {}), "next_followup_date": {"$lte": end, "$ne": None}, "status": {"$ne": "completed"}}
    obs = await db.onboardings.find(ob_q, {"_id": 0}).sort("next_followup_date", 1).to_list(200)
    for o in obs:
        due = o.get("next_followup_date")
        overdue = bool(due and due < today)
        tasks.append({
            "id": o["id"],
            "entity_type": "onboarding",
            "title": o["name"],
            "subtitle": o["role"],
            "company_id": o["company_id"],
            "company_name": cmap.get(o["company_id"], "Unknown"),
            "next_action": "onboarding",
            "next_followup_date": due,
            "priority": "p1",
            "stage": "onboarding",
            "overdue": overdue,
        })

    # Sort tasks by priority then date
    prio_rank = {"p0": 0, "p1": 1, "p2": 2}
    tasks.sort(key=lambda t: (prio_rank.get(t["priority"], 3), t.get("next_followup_date") or "9999"))

    # Stage distribution for chart
    pipeline = {}
    for st in ["sourced", "screening", "interview", "offer", "hired", "rejected"]:
        pipeline[st] = await db.candidates.count_documents({**q, "stage": st})

    return {
        "kpis": {
            "total_candidates": total_candidates,
            "in_pipeline": in_pipeline,
            "interviews_today": interviews_today,
            "calls_today": calls_today,
            "onboardings_active": onboardings_active,
            "tasks_due": len([t for t in tasks if not t["overdue"]]),
            "tasks_overdue": len([t for t in tasks if t["overdue"]]),
        },
        "tasks": tasks[:100],
        "pipeline": pipeline,
    }


@router.get("/candidates")
async def all_candidates_with_actions(current=Depends(get_current_user)):
    """For main dashboard candidate list with company, follow-up, next action, priority."""
    q = {"archived": {"$ne": True}}
    if current["role"] != "admin":
        q["company_id"] = {"$in": current.get("assigned_company_ids") or []}
    docs = await db.candidates.find(q, {"_id": 0}).sort("updated_at", -1).to_list(500)
    company_ids = list({d["company_id"] for d in docs})
    companies = await db.companies.find({"id": {"$in": company_ids}}, {"_id": 0, "id": 1, "name": 1}).to_list(1000)
    cmap = {c["id"]: c["name"] for c in companies}
    out = []
    for d in docs:
        d["company_name"] = cmap.get(d["company_id"], "Unknown")
        out.append(serialize_doc(d))
    return out
