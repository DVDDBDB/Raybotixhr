"""Employee loans & advances endpoints.

Data model:
- collection: `loans`
- each loan has: id, company_id, employee_id, principal, tenure_months, monthly_emi,
  start_month (YYYY-MM), status, notes, schedule[], created_at, updated_at
- schedule[] is a per-month record of the planned/actual EMI:
    {month: 'YYYY-MM', emi_amount, override_note?, deducted: bool, deducted_at?, run_id?}

Cash flow:
- When payroll for month M runs, we look up all `active` loans whose start_month <= M
  and whose deducted-so-far < principal, and derive the EMI amount for M (using override
  in schedule[] if present, else monthly_emi). We add this as a `loan_deduction` to the
  payroll entry.
- When the run is FINALIZED (POST /payroll/runs) we mark those schedule rows as
  `deducted=True` with the run_id for audit. Editing the entry updates that schedule too.
"""
from datetime import datetime
import uuid
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends, Query

from auth import get_current_user, require_roles, assert_company_access
from database import db, serialize_doc
from models import LoanCreate, LoanUpdate, LoanEMIOverride

router = APIRouter(prefix="/loans", tags=["loans"])


def _default_emi(principal: float, tenure: int) -> float:
    if tenure <= 0:
        return 0.0
    return round(float(principal) / float(tenure), 2)


def _next_month(month: str) -> str:
    """month = 'YYYY-MM' -> next month. Simple no-timezone helper."""
    y, m = month.split("-")
    y, m = int(y), int(m)
    if m == 12:
        return f"{y + 1}-01"
    return f"{y}-{m + 1:02d}"


def _emi_for_month(loan: dict, month: str) -> float:
    """Return the EMI amount for a specific month, honoring any override in schedule."""
    for row in loan.get("schedule") or []:
        if row.get("month") == month:
            return float(row.get("emi_amount") or 0)
    return float(loan.get("monthly_emi") or 0)


def _totals_for_loan(loan: dict) -> dict:
    """Compute totals from schedule."""
    deducted = 0.0
    scheduled = 0.0
    for row in loan.get("schedule") or []:
        amt = float(row.get("emi_amount") or 0)
        scheduled += amt
        if row.get("deducted"):
            deducted += amt
    principal = float(loan.get("principal") or 0)
    remaining = max(round(principal - deducted, 2), 0.0)
    return {
        "principal": round(principal, 2),
        "deducted": round(deducted, 2),
        "scheduled": round(scheduled, 2),
        "remaining": remaining,
        "is_paid": deducted >= principal and principal > 0,
    }


async def _enrich(docs: List[dict]) -> List[dict]:
    """Attach employee name + totals for the UI."""
    emp_ids = list({d["employee_id"] for d in docs if d.get("employee_id")})
    emps = await db.payroll_employees.find(
        {"id": {"$in": emp_ids}}, {"_id": 0, "id": 1, "name": 1, "employee_code": 1, "email": 1}
    ).to_list(2000)
    emap = {e["id"]: e for e in emps}
    out = []
    for d in docs:
        d = dict(d)
        e = emap.get(d.get("employee_id")) or {}
        d["employee_name"] = e.get("name")
        d["employee_code"] = e.get("employee_code")
        d["employee_email"] = e.get("email")
        d["totals"] = _totals_for_loan(d)
        out.append(serialize_doc(d))
    return out


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
@router.get("")
async def list_loans(
    company_id: Optional[str] = None,
    employee_id: Optional[str] = None,
    status: Optional[str] = None,
    current=Depends(get_current_user),
):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if employee_id:
        q["employee_id"] = employee_id
    if status:
        q["status"] = status
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.loans.find(q, {"_id": 0}).sort("created_at", -1).to_list(2000)
    return await _enrich(docs)


@router.get("/summary")
async def summary(company_id: str = Query(...), current=Depends(get_current_user)):
    """Aggregate totals for a company: active loans, principal, deducted, remaining."""
    assert_company_access(current, company_id)
    docs = await db.loans.find({"company_id": company_id}, {"_id": 0}).to_list(5000)
    active = 0
    total_principal = 0.0
    total_deducted = 0.0
    total_remaining = 0.0
    employees_with_loan = set()
    for d in docs:
        t = _totals_for_loan(d)
        total_principal += t["principal"]
        total_deducted += t["deducted"]
        total_remaining += t["remaining"]
        if d.get("status") == "active":
            active += 1
            employees_with_loan.add(d.get("employee_id"))
    return {
        "active_loans": active,
        "total_loans": len(docs),
        "employees_with_loan": len(employees_with_loan),
        "total_principal": round(total_principal, 2),
        "total_deducted": round(total_deducted, 2),
        "total_remaining": round(total_remaining, 2),
    }


@router.post("")
async def create_loan(payload: LoanCreate, current=Depends(get_current_user)):
    assert_company_access(current, payload.company_id)
    emp = await db.payroll_employees.find_one({"id": payload.employee_id}, {"_id": 0})
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if emp.get("company_id") != payload.company_id:
        raise HTTPException(status_code=400, detail="Employee belongs to a different company")

    # Validate start month format
    try:
        y, m = payload.start_month.split("-")
        int(y); mi = int(m)
        if mi < 1 or mi > 12:
            raise ValueError()
    except Exception:
        raise HTTPException(status_code=400, detail="start_month must be in YYYY-MM format")

    monthly_emi = payload.monthly_emi if payload.monthly_emi else _default_emi(payload.principal, payload.tenure_months)
    # Build schedule: one row per tenure month, starting from start_month
    schedule = []
    cur = payload.start_month
    remaining_principal = float(payload.principal)
    for i in range(payload.tenure_months):
        amt = round(min(monthly_emi, remaining_principal), 2)
        if amt <= 0:
            break
        schedule.append({
            "month": cur,
            "emi_amount": amt,
            "deducted": False,
            "deducted_at": None,
            "run_id": None,
        })
        remaining_principal -= amt
        cur = _next_month(cur)

    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        "company_id": payload.company_id,
        "employee_id": payload.employee_id,
        "principal": float(payload.principal),
        "tenure_months": int(payload.tenure_months),
        "monthly_emi": float(monthly_emi),
        "start_month": payload.start_month,
        "notes": payload.notes,
        "status": "active",
        "schedule": schedule,
        "created_at": now,
        "updated_at": now,
        "created_by": current["id"],
        "created_by_name": current["name"],
    }
    await db.loans.insert_one(doc)
    await db.activity.insert_one({
        "id": str(uuid.uuid4()),
        "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "loan", "entity_id": doc["id"], "action": "created",
        "meta": {"employee_id": payload.employee_id, "principal": payload.principal, "tenure_months": payload.tenure_months},
        "timestamp": now,
    })
    return (await _enrich([doc]))[0]


@router.get("/{lid}")
async def get_loan(lid: str, current=Depends(get_current_user)):
    d = await db.loans.find_one({"id": lid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Loan not found")
    assert_company_access(current, d["company_id"])
    return (await _enrich([d]))[0]


@router.patch("/{lid}")
async def update_loan(lid: str, payload: LoanUpdate, current=Depends(get_current_user)):
    d = await db.loans.find_one({"id": lid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Loan not found")
    assert_company_access(current, d["company_id"])
    updates = {k: v for k, v in payload.model_dump(exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    # If principal, tenure, monthly_emi or start_month changes, rebuild the schedule
    # for FUTURE rows only (preserve rows that are already deducted).
    if any(k in updates for k in ("principal", "tenure_months", "monthly_emi", "start_month")):
        principal = float(updates.get("principal", d["principal"]))
        tenure = int(updates.get("tenure_months", d["tenure_months"]))
        m_emi = float(updates.get("monthly_emi") or _default_emi(principal, tenure))
        start_m = updates.get("start_month", d["start_month"])

        deducted_rows = [r for r in (d.get("schedule") or []) if r.get("deducted")]
        deducted_total = sum(float(r.get("emi_amount") or 0) for r in deducted_rows)

        # Determine month to start rebuilding from
        if deducted_rows:
            last_deducted_month = max(r["month"] for r in deducted_rows)
            future_start = _next_month(last_deducted_month)
        else:
            future_start = start_m

        remaining = max(principal - deducted_total, 0.0)
        new_schedule = list(deducted_rows)
        cur = future_start
        while remaining > 0:
            amt = round(min(m_emi, remaining), 2)
            if amt <= 0:
                break
            new_schedule.append({
                "month": cur, "emi_amount": amt, "deducted": False, "deducted_at": None, "run_id": None,
            })
            remaining -= amt
            cur = _next_month(cur)

        updates["schedule"] = new_schedule
        updates["monthly_emi"] = m_emi

    updates["updated_at"] = datetime.utcnow().isoformat()
    await db.loans.update_one({"id": lid}, {"$set": updates})
    d2 = await db.loans.find_one({"id": lid}, {"_id": 0})
    return (await _enrich([d2]))[0]


@router.delete("/{lid}")
async def delete_loan(lid: str, current=Depends(require_roles("admin", "manager"))):
    d = await db.loans.find_one({"id": lid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Loan not found")
    assert_company_access(current, d["company_id"])
    await db.loans.delete_one({"id": lid})
    return {"ok": True}


@router.post("/{lid}/schedule-override")
async def override_month(lid: str, payload: LoanEMIOverride, current=Depends(get_current_user)):
    """Override EMI for a single month. If the month is not yet in the schedule,
    it will be inserted (useful for adding an extra deduction). Extends schedule if needed."""
    d = await db.loans.find_one({"id": lid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Loan not found")
    assert_company_access(current, d["company_id"])
    schedule = list(d.get("schedule") or [])
    found = False
    for row in schedule:
        if row.get("month") == payload.month:
            if row.get("deducted"):
                raise HTTPException(status_code=400, detail="This month is already deducted; cannot override retrospectively.")
            row["emi_amount"] = round(float(payload.emi_amount), 2)
            if payload.note is not None:
                row["override_note"] = payload.note
            found = True
            break
    if not found:
        schedule.append({
            "month": payload.month,
            "emi_amount": round(float(payload.emi_amount), 2),
            "override_note": payload.note,
            "deducted": False,
            "deducted_at": None,
            "run_id": None,
        })
    # Rebuild the remaining schedule after this month so the total still matches the principal
    deducted_total = sum(float(r.get("emi_amount") or 0) for r in schedule if r.get("deducted"))
    non_deducted_rows_sorted = sorted([r for r in schedule if not r.get("deducted")], key=lambda r: r["month"])
    covered = 0.0
    kept = [r for r in schedule if r.get("deducted")]
    principal = float(d["principal"])
    for r in non_deducted_rows_sorted:
        # only keep rows up to (deducted_total + covered) <= principal
        if deducted_total + covered + float(r["emi_amount"]) > principal:
            # trim this row's amount
            r["emi_amount"] = round(principal - deducted_total - covered, 2)
            if r["emi_amount"] <= 0:
                continue
            kept.append(r)
            covered += r["emi_amount"]
            break
        kept.append(r)
        covered += float(r["emi_amount"])

    # If, after override, the total is still less than principal, extend schedule
    remaining = round(principal - deducted_total - covered, 2)
    if remaining > 0:
        # last month
        last_m = max([r["month"] for r in kept], default=payload.month)
        cur = _next_month(last_m)
        m_emi = float(d.get("monthly_emi") or _default_emi(principal, d.get("tenure_months") or 1))
        while remaining > 0:
            amt = round(min(m_emi, remaining), 2)
            if amt <= 0:
                break
            kept.append({"month": cur, "emi_amount": amt, "deducted": False, "deducted_at": None, "run_id": None})
            remaining -= amt
            cur = _next_month(cur)

    kept.sort(key=lambda r: r["month"])
    await db.loans.update_one({"id": lid}, {"$set": {"schedule": kept, "updated_at": datetime.utcnow().isoformat()}})
    d2 = await db.loans.find_one({"id": lid}, {"_id": 0})
    return (await _enrich([d2]))[0]


# ---------------------------------------------------------------------------
# Helpers used by payroll router
# ---------------------------------------------------------------------------
async def get_emi_map_for_month(company_id: str, month: int, year: int) -> dict:
    """Return {employee_id: {loan_id, emi_amount, override_note?, month_key}}
    aggregated across all active loans applicable to this month for this company.
    """
    mkey = f"{year:04d}-{month:02d}"
    docs = await db.loans.find({"company_id": company_id, "status": "active"}, {"_id": 0}).to_list(5000)
    out = {}
    for d in docs:
        totals = _totals_for_loan(d)
        if totals["remaining"] <= 0:
            continue
        emi = 0.0
        note = None
        matched = False
        for row in d.get("schedule") or []:
            if row.get("month") == mkey and not row.get("deducted"):
                emi = float(row.get("emi_amount") or 0)
                note = row.get("override_note")
                matched = True
                break
        if not matched:
            # Skip loans whose schedule doesn't include this month (start month later, or already fully paid)
            continue
        agg = out.setdefault(d["employee_id"], {"amount": 0.0, "loans": []})
        agg["amount"] += emi
        agg["loans"].append({"loan_id": d["id"], "month": mkey, "emi_amount": emi, "override_note": note})
    for e, agg in out.items():
        agg["amount"] = round(agg["amount"], 2)
    return out


async def mark_emi_deducted(company_id: str, month: int, year: int, run_id: str, employee_map: dict = None):
    """Mark the schedule rows as deducted for the given run. `employee_map` is optional -
    if provided, only these employees' loans will be marked (used when entries were edited).
    """
    mkey = f"{year:04d}-{month:02d}"
    docs = await db.loans.find({"company_id": company_id, "status": "active"}, {"_id": 0}).to_list(5000)
    now = datetime.utcnow().isoformat()
    for d in docs:
        if employee_map is not None and d["employee_id"] not in employee_map:
            continue
        changed = False
        for row in d.get("schedule") or []:
            if row.get("month") == mkey and not row.get("deducted"):
                # If employee_map provided, override the amount to match what was actually
                # taken in the run entry (may have been edited)
                if employee_map and d["employee_id"] in employee_map:
                    row["emi_amount"] = float(employee_map[d["employee_id"]].get("emi_amount") or row["emi_amount"])
                row["deducted"] = True
                row["deducted_at"] = now
                row["run_id"] = run_id
                changed = True
                break
        if changed:
            totals = _totals_for_loan(d)
            new_status = "paid" if totals["is_paid"] else d.get("status", "active")
            await db.loans.update_one({"id": d["id"]}, {"$set": {"schedule": d["schedule"], "status": new_status, "updated_at": now}})
