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


# ---------------------------------------------------------------------------
# Recruitment cost analytics
# ---------------------------------------------------------------------------
# Time weights (minutes) per activity kind. MVP defaults - tuneable.
_ACTIVITY_WEIGHTS_MIN = {
    "call": 10,
    "interview": 45,
    "email_sent": 8,
    "training_email_sent": 5,
    "updated": 3,   # generic stage/candidate update
    "created": 5,
    "job_approved": 10,
    "job_closed": 5,
    "job_reopened": 3,
    "payroll_run_generated": 30,
}
_DEFAULT_WEIGHT_MIN = 4  # unknown actions

# Working day hours - default 8h
_HOURS_PER_WORKING_DAY = 8


def _activity_minutes(action: str) -> int:
    return _ACTIVITY_WEIGHTS_MIN.get(action, _DEFAULT_WEIGHT_MIN)


@router.get("/recruitment-cost")
async def recruitment_cost(
    scope: str = Query("month"),
    start: Optional[str] = None,
    end: Optional[str] = None,
    company_id: Optional[str] = None,
    user_id: Optional[str] = None,
    current=Depends(get_current_user),
):
    """Compute recruitment cost = (monthly_salary / working_days_per_month) * days_spent per staff.
    Days_spent is estimated from activity logs using per-action time weights.
    """
    s, e = _range(scope, start, end)
    q = {"timestamp": {"$gte": s, "$lt": e}}
    if user_id:
        q["actor_id"] = user_id

    activities = await db.activity.find(q, {"_id": 0}).to_list(20000)

    # If company filter, keep only activities on entities belonging to that company
    if company_id:
        cand_ids = {c["id"] async for c in db.candidates.find({"company_id": company_id}, {"_id": 0, "id": 1})}
        ob_ids = {c["id"] async for c in db.onboardings.find({"company_id": company_id}, {"_id": 0, "id": 1})}
        job_ids = {c["id"] async for c in db.jobs.find({"company_id": company_id}, {"_id": 0, "id": 1})}
        allowed = cand_ids | ob_ids | job_ids
        activities = [a for a in activities if a.get("entity_id") in allowed]

    # Non-admins can only see cost analytics scoped to their assigned companies
    if current.get("role") != "admin":
        assigned = current.get("assigned_company_ids") or []
        cand_ids = {c["id"] async for c in db.candidates.find({"company_id": {"$in": assigned}}, {"_id": 0, "id": 1})}
        ob_ids = {c["id"] async for c in db.onboardings.find({"company_id": {"$in": assigned}}, {"_id": 0, "id": 1})}
        job_ids = {c["id"] async for c in db.jobs.find({"company_id": {"$in": assigned}}, {"_id": 0, "id": 1})}
        allowed = cand_ids | ob_ids | job_ids
        activities = [a for a in activities if a.get("entity_id") in allowed]

    # Count hires: candidates that moved to "hired" in the range
    hires_q = {"stage": "hired"}
    hires_docs = await db.candidates.find(hires_q, {"_id": 0}).to_list(5000)
    hires_in_range = []
    for h in hires_docs:
        # Look for timeline event kind=stage_change with detail containing "to hired" within range
        moved_at = None
        for ev in h.get("timeline") or []:
            if ev.get("kind") == "stage_change" and "hired" in (ev.get("title") or "").lower():
                moved_at = ev.get("timestamp")
        if not moved_at:
            moved_at = h.get("updated_at")
        if moved_at and s <= moved_at < e:
            if company_id and h.get("company_id") != company_id:
                continue
            if current.get("role") != "admin":
                if h.get("company_id") not in (current.get("assigned_company_ids") or []):
                    continue
            hires_in_range.append({**h, "hired_at": moved_at})

    # Users map with salary+working_days
    users_map = {u["id"]: u async for u in db.users.find({}, {"_id": 0, "password_hash": 0})}

    # Per-staff aggregation
    per_staff = {}
    for a in activities:
        uid = a.get("actor_id")
        if not uid:
            continue
        act = a.get("action") or "other"
        mins = _activity_minutes(act)
        per_staff.setdefault(uid, {
            "actor_id": uid,
            "actor_name": a.get("actor_name") or (users_map.get(uid) or {}).get("name"),
            "activities": 0,
            "minutes": 0,
        })
        per_staff[uid]["activities"] += 1
        per_staff[uid]["minutes"] += mins

    # Compute costs per staff
    staff_rows = []
    total_cost = 0.0
    total_minutes = 0
    for uid, agg in per_staff.items():
        u = users_map.get(uid) or {}
        salary = float(u.get("monthly_salary") or 0)
        wdays = int(u.get("working_days_per_month") or 26) or 26
        daily = (salary / wdays) if wdays else 0
        hourly = (daily / _HOURS_PER_WORKING_DAY) if daily else 0
        cost = round((agg["minutes"] / 60.0) * hourly, 2)
        days_spent = round(agg["minutes"] / (_HOURS_PER_WORKING_DAY * 60.0), 3)
        staff_rows.append({
            "actor_id": uid,
            "actor_name": agg["actor_name"] or u.get("name"),
            "email": u.get("email"),
            "monthly_salary": salary,
            "working_days_per_month": wdays,
            "activities": agg["activities"],
            "minutes": agg["minutes"],
            "days_spent": days_spent,
            "cost": cost,
        })
        total_cost += cost
        total_minutes += agg["minutes"]

    hires_count = len(hires_in_range)
    cost_per_hire = round(total_cost / hires_count, 2) if hires_count else None

    # Per company aggregation (hires only, for quick view)
    per_company = {}
    for h in hires_in_range:
        cid = h.get("company_id")
        per_company.setdefault(cid, {"company_id": cid, "hires": 0})
        per_company[cid]["hires"] += 1

    # Attach company names
    if per_company:
        cids = list(per_company.keys())
        comps = await db.companies.find({"id": {"$in": cids}}, {"_id": 0, "id": 1, "name": 1}).to_list(1000)
        cmap = {c["id"]: c["name"] for c in comps}
        for cid, row in per_company.items():
            row["company_name"] = cmap.get(cid, "Unknown")

    return {
        "range": {"start": s, "end": e},
        "totals": {
            "total_cost": round(total_cost, 2),
            "total_minutes": total_minutes,
            "total_days_spent": round(total_minutes / (_HOURS_PER_WORKING_DAY * 60.0), 2),
            "hires_count": hires_count,
            "cost_per_hire": cost_per_hire,
            "activities_count": sum(r["activities"] for r in staff_rows),
        },
        "per_staff": sorted(staff_rows, key=lambda r: -r["cost"]),
        "per_company": list(per_company.values()),
        "weights_used": _ACTIVITY_WEIGHTS_MIN,
    }
