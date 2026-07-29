"""Analytics endpoints: activity aggregations with date filters."""
from datetime import datetime, timedelta, date
from typing import Optional

from fastapi import APIRouter, Depends, Query

from auth import get_current_user
from database import db, serialize_doc

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _range(scope: str, start: Optional[str], end: Optional[str]):
    today = date.today()
    if start and end:
        return start, end
    if scope == "today":
        return today.isoformat(), (today + timedelta(days=1)).isoformat()
    if scope == "week":
        return (today - timedelta(days=7)).isoformat(), (today + timedelta(days=1)).isoformat()
    if scope == "month":
        return (today - timedelta(days=30)).isoformat(), (today + timedelta(days=1)).isoformat()
    return (today - timedelta(days=365)).isoformat(), (today + timedelta(days=1)).isoformat()


@router.get("/summary")
async def summary(
    scope: str = Query("week"),
    start: Optional[str] = None,
    end: Optional[str] = None,
    company_id: Optional[str] = None,
    user_id: Optional[str] = None,
    current=Depends(get_current_user),
):
    s, e = _range(scope, start, end)
    q = {"timestamp": {"$gte": s, "$lt": e}}
    if user_id:
        q["actor_id"] = user_id

    activities = await db.activity.find(q, {"_id": 0}).to_list(5000)

    if company_id:
        # filter activities that belong to entities of this company (best effort)
        cand_ids = {c["id"] async for c in db.candidates.find({"company_id": company_id}, {"_id": 0, "id": 1})}
        ob_ids = {c["id"] async for c in db.onboardings.find({"company_id": company_id}, {"_id": 0, "id": 1})}
        allowed = cand_ids | ob_ids
        activities = [a for a in activities if a.get("entity_id") in allowed or a.get("entity_type") in ("payroll_run",)]

    # Count by action
    calls = sum(1 for a in activities if a.get("action") == "call")
    interviews = sum(1 for a in activities if a.get("action") == "interview")
    emails = sum(1 for a in activities if a.get("action") == "email_sent" or a.get("action") == "training_email_sent")
    stage_changes = sum(1 for a in activities if a.get("action") == "updated" and (a.get("meta") or {}).get("stage"))
    onboardings = sum(1 for a in activities if a.get("entity_type") == "onboarding")
    payroll_runs = sum(1 for a in activities if a.get("entity_type") == "payroll_run")
    jobs_created = sum(1 for a in activities if a.get("entity_type") == "job" and a.get("action") == "created")
    jobs_approved = sum(1 for a in activities if a.get("action") == "job_approved")
    jobs_closed = sum(1 for a in activities if a.get("action") == "job_closed")

    # Job close times (efficiency proxy)
    close_days = [(a.get("meta") or {}).get("days_to_close") for a in activities if a.get("action") == "job_closed" and (a.get("meta") or {}).get("days_to_close") is not None]
    avg_days_to_close = round(sum(close_days) / len(close_days), 2) if close_days else None

    # By staff (efficiency)
    per_staff = {}
    for a in activities:
        uid = a.get("actor_id")
        if not uid:
            continue
        per_staff.setdefault(uid, {"actor_id": uid, "actor_name": a.get("actor_name"), "total": 0, "calls": 0, "interviews": 0, "emails": 0, "stage_changes": 0, "jobs_created": 0, "jobs_closed": 0})
        per_staff[uid]["total"] += 1
        act = a.get("action")
        if act == "call":
            per_staff[uid]["calls"] += 1
        elif act == "interview":
            per_staff[uid]["interviews"] += 1
        elif act == "email_sent" or act == "training_email_sent":
            per_staff[uid]["emails"] += 1
        elif act == "updated" and (a.get("meta") or {}).get("stage"):
            per_staff[uid]["stage_changes"] += 1
        elif a.get("entity_type") == "job" and act == "created":
            per_staff[uid]["jobs_created"] += 1
        elif act == "job_closed":
            per_staff[uid]["jobs_closed"] += 1

    # By day (line chart)
    per_day = {}
    for a in activities:
        day = (a.get("timestamp") or "")[:10]
        if not day:
            continue
        per_day.setdefault(day, {"date": day, "total": 0, "calls": 0, "interviews": 0, "emails": 0})
        per_day[day]["total"] += 1
        act = a.get("action")
        if act == "call":
            per_day[day]["calls"] += 1
        elif act == "interview":
            per_day[day]["interviews"] += 1
        elif act in ("email_sent", "training_email_sent"):
            per_day[day]["emails"] += 1

    return {
        "range": {"start": s, "end": e},
        "kpis": {
            "calls": calls,
            "interviews": interviews,
            "emails": emails,
            "stage_changes": stage_changes,
            "onboardings": onboardings,
            "payroll_runs": payroll_runs,
            "jobs_created": jobs_created,
            "jobs_approved": jobs_approved,
            "jobs_closed": jobs_closed,
            "avg_days_to_close": avg_days_to_close,
            "total_activities": len(activities),
        },
        "per_staff": list(per_staff.values()),
        "per_day": sorted(per_day.values(), key=lambda d: d["date"]),
    }


@router.get("/activity")
async def recent_activity(limit: int = Query(50, le=200), current=Depends(get_current_user)):
    docs = await db.activity.find({}, {"_id": 0}).sort("timestamp", -1).to_list(limit)
    return [serialize_doc(d) for d in docs]
