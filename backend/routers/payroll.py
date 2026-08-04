"""Payroll endpoints."""
from datetime import datetime
import uuid
import io
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from pydantic import BaseModel, EmailStr

from auth import get_current_user, require_roles, assert_company_access
from database import db, serialize_doc, prepare_for_mongo
from models import PayrollEmployeeCreate, PayrollEmployeeUpdate, PayrollRunRequest
from payroll_service import compute_employee_payroll
from email_service import send_email
from routers.loans import get_emi_map_for_month, mark_emi_deducted

import openpyxl

router = APIRouter(prefix="/payroll", tags=["payroll"])


# --- Employees ---------------------------------------------------------
@router.get("/employees")
async def list_employees(company_id: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.payroll_employees.find(q, {"_id": 0}).sort("name", 1).to_list(2000)
    return [serialize_doc(d) for d in docs]


@router.post("/employees")
async def create_employee(payload: PayrollEmployeeCreate, current=Depends(get_current_user)):
    assert_company_access(current, payload.company_id)
    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        **payload.model_dump(mode="json"),
        "created_at": now, "updated_at": now,
    }
    await db.payroll_employees.insert_one(prepare_for_mongo(doc))
    return serialize_doc(doc)


@router.patch("/employees/{eid}")
async def update_employee(eid: str, payload: PayrollEmployeeUpdate, current=Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump(mode="json", exclude_none=True).items()}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    updates["updated_at"] = datetime.utcnow().isoformat()
    await db.payroll_employees.update_one({"id": eid}, {"$set": updates})
    d = await db.payroll_employees.find_one({"id": eid}, {"_id": 0})
    return serialize_doc(d)


@router.delete("/employees/{eid}")
async def delete_employee(eid: str, current=Depends(require_roles("admin", "manager"))):
    await db.payroll_employees.delete_one({"id": eid})
    return {"ok": True}


@router.get("/employees/{eid}/payslip")
async def compute_payslip(eid: str, current=Depends(get_current_user)):
    emp = await db.payroll_employees.find_one({"id": eid}, {"_id": 0})
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    breakdown = compute_employee_payroll(emp)
    return {"employee": serialize_doc(emp), "breakdown": breakdown}


# --- Runs --------------------------------------------------------------
@router.get("/runs")
async def list_runs(company_id: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id:
        q["company_id"] = company_id
    if current["role"] != "admin":
        assigned = current.get("assigned_company_ids") or []
        if company_id and company_id not in assigned:
            return []
        q["company_id"] = {"$in": assigned} if not company_id else company_id
    docs = await db.payroll_runs.find(q, {"_id": 0}).sort([("year", -1), ("month", -1)]).to_list(500)
    return [serialize_doc(d) for d in docs]


@router.post("/runs")
async def create_run(payload: PayrollRunRequest, current=Depends(get_current_user)):
    assert_company_access(current, payload.company_id)
    now = datetime.utcnow().isoformat()
    emps = await db.payroll_employees.find({"company_id": payload.company_id, "active": True}, {"_id": 0}).to_list(2000)
    if not emps:
        raise HTTPException(status_code=400, detail="No active employees for this company")

    # Load overrides & leaves for this month
    overrides = await db.payroll_overrides.find({"company_id": payload.company_id, "month": payload.month, "year": payload.year}, {"_id": 0}).to_list(2000)
    leaves = await db.payroll_leaves.find({"company_id": payload.company_id, "month": payload.month, "year": payload.year}, {"_id": 0}).to_list(2000)
    ovr_map = {o["employee_id"]: o for o in overrides}
    lv_map = {l["employee_id"]: l for l in leaves}
    # Loans: {employee_id: {amount, loans: [...]}}
    loan_map = await get_emi_map_for_month(payload.company_id, payload.month, payload.year)

    entries = []
    total_gross = total_net = total_pf = total_esi = total_tds = total_pt = 0.0
    total_loan = 0.0
    for e in emps:
        b = compute_employee_payroll(e)
        ov = ovr_map.get(e["id"], {})
        lv = lv_map.get(e["id"], {})
        overtime = float(ov.get("overtime_amount", 0) or 0)
        extra_all = float(ov.get("extra_allowance", 0) or 0)
        extra_ded = float(ov.get("extra_deduction", 0) or 0)
        lop_days = float(lv.get("lop_days", 0) or 0)
        base = (e.get("salary_structure", {}).get("basic", 0) or 0) + (e.get("salary_structure", {}).get("hra", 0) or 0)
        lop_deduction = round((base / 30.0) * lop_days, 2) if lop_days else 0.0
        loan_info = loan_map.get(e["id"]) or {"amount": 0.0, "loans": []}
        loan_deduction = float(loan_info.get("amount") or 0)
        adjusted_gross = b["gross"] + overtime + extra_all - lop_deduction
        adjusted_net = adjusted_gross - (b["deductions"]["total"] + extra_ded + loan_deduction)
        entries.append({
            "employee_id": e["id"],
            "employee_code": e.get("employee_code"),
            "name": e["name"],
            "email": e["email"],
            "bank_account": e.get("bank_account"),
            "bank_ifsc": e.get("bank_ifsc"),
            "bank_name": e.get("bank_name"),
            "gross": b["gross"],
            "overtime_amount": overtime,
            "extra_allowance": extra_all,
            "extra_deduction": extra_ded,
            "lop_days": lop_days,
            "lop_deduction": lop_deduction,
            "loan_deduction": loan_deduction,
            "loan_refs": loan_info.get("loans") or [],
            "adjusted_gross": round(adjusted_gross, 2),
            "net_pay": round(adjusted_net, 2),
            "pf_employee": b["deductions"]["pf_employee"],
            "esi_employee": b["deductions"]["esi_employee"],
            "tds": b["deductions"]["tds"],
            "professional_tax": b["deductions"]["professional_tax"],
            "pf_employer": b["employer_contributions"]["pf_employer"],
            "esi_employer": b["employer_contributions"]["esi_employer"],
            "breakdown": b,
        })
        total_gross += adjusted_gross
        total_net += adjusted_net
        total_pf += b["deductions"]["pf_employee"]
        total_esi += b["deductions"]["esi_employee"]
        total_tds += b["deductions"]["tds"]
        total_pt += b["deductions"]["professional_tax"]
        total_loan += loan_deduction

    doc = {
        "id": str(uuid.uuid4()),
        "company_id": payload.company_id,
        "month": payload.month,
        "year": payload.year,
        "status": "finalized",
        "entries": entries,
        "totals": {
            "gross": round(total_gross, 2),
            "net_pay": round(total_net, 2),
            "pf_employee": round(total_pf, 2),
            "esi_employee": round(total_esi, 2),
            "tds": round(total_tds, 2),
            "professional_tax": round(total_pt, 2),
            "loan_deduction": round(total_loan, 2),
        },
        "generated_at": now,
        "generated_by": current["id"],
        "generated_by_name": current["name"],
    }
    await db.payroll_runs.insert_one(prepare_for_mongo(doc))
    # Mark loan EMI rows as deducted (using the actual amounts recorded in this run)
    emp_loan_map = {e["employee_id"]: {"emi_amount": e.get("loan_deduction") or 0} for e in entries if (e.get("loan_deduction") or 0) > 0}
    if emp_loan_map:
        await mark_emi_deducted(payload.company_id, payload.month, payload.year, doc["id"], employee_map=emp_loan_map)
    await db.activity.insert_one({
        "id": str(uuid.uuid4()),
        "actor_id": current["id"], "actor_name": current["name"],
        "entity_type": "payroll_run", "entity_id": doc["id"],
        "action": "payroll_run_generated",
        "meta": {"employees": len(entries), "total_net": doc["totals"]["net_pay"]},
        "timestamp": now,
    })
    return serialize_doc(doc)


@router.get("/runs/{rid}")
async def get_run(rid: str, current=Depends(get_current_user)):
    d = await db.payroll_runs.find_one({"id": rid}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Payroll run not found")
    return serialize_doc(d)


@router.delete("/runs/{rid}")
async def delete_run(rid: str, current=Depends(require_roles("admin"))):
    await db.payroll_runs.delete_one({"id": rid})
    return {"ok": True}


# --- Excel import ------------------------------------------------------
@router.post("/employees/import")
async def import_employees(company_id: str, file: UploadFile = File(...), current=Depends(get_current_user)):
    """Bulk import employees from an Excel (xlsx) file.
    Expected headers (case-insensitive): name, email, employee_code, role, pan,
    bank_name, bank_account, bank_ifsc, basic, hra, special_allowance,
    other_allowance, bonus, annual_ctc, pf_applicable, esi_applicable,
    tds_regime, pt_applicable, active.
    """
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        ws = wb.active
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Not a valid xlsx: {e}")

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise HTTPException(status_code=400, detail="Sheet is empty")

    headers_row = rows[0]
    headers = [(h or "").strip().lower().replace(" ", "_") for h in headers_row]

    def get(r, name):
        try:
            i = headers.index(name)
            return r[i]
        except ValueError:
            return None

    created, skipped, errors = 0, 0, []
    now = datetime.utcnow().isoformat()
    for idx, r in enumerate(rows[1:], start=2):
        if all(v is None or str(v).strip() == "" for v in r):
            continue
        try:
            name = get(r, "name")
            email = get(r, "email")
            if not name or not email:
                skipped += 1
                errors.append({"row": idx, "reason": "missing name/email"})
                continue
            doc = {
                "id": str(uuid.uuid4()),
                "company_id": company_id,
                "name": str(name).strip(),
                "email": str(email).strip(),
                "employee_code": str(get(r, "employee_code") or "").strip() or None,
                "role": str(get(r, "role") or "").strip() or None,
                "pan": str(get(r, "pan") or "").strip() or None,
                "bank_name": str(get(r, "bank_name") or "").strip() or None,
                "bank_account": str(get(r, "bank_account") or "").strip() or None,
                "bank_ifsc": str(get(r, "bank_ifsc") or "").strip() or None,
                "salary_structure": {
                    "basic": float(get(r, "basic") or 0),
                    "hra": float(get(r, "hra") or 0),
                    "special_allowance": float(get(r, "special_allowance") or 0),
                    "other_allowance": float(get(r, "other_allowance") or 0),
                    "bonus": float(get(r, "bonus") or 0),
                },
                "annual_ctc": float(get(r, "annual_ctc") or 0),
                "pf_applicable": str(get(r, "pf_applicable") or "true").lower() not in ("false", "0", "no"),
                "esi_applicable": str(get(r, "esi_applicable") or "false").lower() in ("true", "1", "yes"),
                "tds_regime": (str(get(r, "tds_regime") or "new").strip().lower() or "new"),
                "pt_applicable": str(get(r, "pt_applicable") or "true").lower() not in ("false", "0", "no"),
                "active": str(get(r, "active") or "true").lower() not in ("false", "0", "no"),
                "created_at": now, "updated_at": now,
            }
            await db.payroll_employees.insert_one(doc)
            created += 1
        except Exception as e:
            errors.append({"row": idx, "reason": str(e)[:120]})
            skipped += 1
    return {"created": created, "skipped": skipped, "errors": errors}


@router.get("/employees/import/template")
async def import_template(current=Depends(get_current_user)):
    """Return a suggested list of column headers for the Excel template."""
    return {
        "columns": [
            "name", "email", "employee_code", "role", "pan",
            "bank_name", "bank_account", "bank_ifsc",
            "basic", "hra", "special_allowance", "other_allowance", "bonus",
            "annual_ctc", "pf_applicable", "esi_applicable", "tds_regime", "pt_applicable", "active",
        ]
    }


# --- Leave records ------------------------------------------------------
class LeaveRecord(BaseModel):
    company_id: str
    employee_id: str
    month: int
    year: int
    leaves_taken: float = 0
    lop_days: float = 0  # loss of pay days
    note: Optional[str] = None


@router.get("/leaves")
async def list_leaves(company_id: str, month: int, year: int, current=Depends(get_current_user)):
    q = {"company_id": company_id, "month": month, "year": year}
    docs = await db.payroll_leaves.find(q, {"_id": 0}).to_list(1000)
    return [serialize_doc(d) for d in docs]


@router.post("/leaves")
async def upsert_leave(payload: LeaveRecord, current=Depends(get_current_user)):
    now = datetime.utcnow().isoformat()
    q = {"company_id": payload.company_id, "employee_id": payload.employee_id, "month": payload.month, "year": payload.year}
    doc = {**payload.model_dump(), "updated_at": now}
    await db.payroll_leaves.update_one(q, {"$set": doc, "$setOnInsert": {"id": str(uuid.uuid4()), "created_at": now}}, upsert=True)
    return {"ok": True}


# --- Monthly overrides + finalize ---------------------------------------
class MonthlyOverride(BaseModel):
    employee_id: str
    company_id: str
    month: int
    year: int
    overtime_amount: float = 0
    extra_allowance: float = 0
    extra_deduction: float = 0
    override_note: Optional[str] = None


@router.get("/overrides")
async def list_overrides(company_id: str, month: int, year: int, current=Depends(get_current_user)):
    docs = await db.payroll_overrides.find({"company_id": company_id, "month": month, "year": year}, {"_id": 0}).to_list(1000)
    return [serialize_doc(d) for d in docs]


@router.post("/overrides")
async def upsert_override(payload: MonthlyOverride, current=Depends(get_current_user)):
    now = datetime.utcnow().isoformat()
    q = {"company_id": payload.company_id, "employee_id": payload.employee_id, "month": payload.month, "year": payload.year}
    await db.payroll_overrides.update_one(q, {"$set": {**payload.model_dump(), "updated_at": now}, "$setOnInsert": {"id": str(uuid.uuid4()), "created_at": now}}, upsert=True)
    return {"ok": True}


class PayrollPreviewRequest(BaseModel):
    company_id: str
    month: int
    year: int


@router.post("/preview")
async def payroll_preview(payload: PayrollPreviewRequest, current=Depends(get_current_user)):
    """Compute a preview run (not saved) - applies overrides + leaves + active loans."""
    emps = await db.payroll_employees.find({"company_id": payload.company_id, "active": True}, {"_id": 0}).to_list(2000)
    if not emps:
        raise HTTPException(status_code=400, detail="No active employees")
    overrides = await db.payroll_overrides.find({"company_id": payload.company_id, "month": payload.month, "year": payload.year}, {"_id": 0}).to_list(2000)
    leaves = await db.payroll_leaves.find({"company_id": payload.company_id, "month": payload.month, "year": payload.year}, {"_id": 0}).to_list(2000)
    ovr_map = {o["employee_id"]: o for o in overrides}
    lv_map = {l["employee_id"]: l for l in leaves}
    loan_map = await get_emi_map_for_month(payload.company_id, payload.month, payload.year)

    entries = []
    total_gross = total_net = total_pf = total_esi = total_tds = total_pt = 0.0
    total_loan = 0.0
    for e in emps:
        b = compute_employee_payroll(e)
        ov = ovr_map.get(e["id"], {})
        lv = lv_map.get(e["id"], {})
        overtime = float(ov.get("overtime_amount", 0) or 0)
        extra_all = float(ov.get("extra_allowance", 0) or 0)
        extra_ded = float(ov.get("extra_deduction", 0) or 0)
        lop_days = float(lv.get("lop_days", 0) or 0)
        base = (e.get("salary_structure", {}).get("basic", 0) or 0) + (e.get("salary_structure", {}).get("hra", 0) or 0)
        lop_deduction = round((base / 30.0) * lop_days, 2) if lop_days else 0.0
        loan_info = loan_map.get(e["id"]) or {"amount": 0.0, "loans": []}
        loan_deduction = float(loan_info.get("amount") or 0)

        adjusted_gross = b["gross"] + overtime + extra_all - lop_deduction
        adjusted_net = adjusted_gross - (b["deductions"]["total"] + extra_ded + loan_deduction)

        entry = {
            "employee_id": e["id"], "employee_code": e.get("employee_code"), "name": e["name"], "email": e["email"],
            "bank_account": e.get("bank_account"), "bank_ifsc": e.get("bank_ifsc"), "bank_name": e.get("bank_name"),
            "gross": b["gross"], "overtime_amount": overtime, "extra_allowance": extra_all, "extra_deduction": extra_ded,
            "lop_days": lop_days, "lop_deduction": lop_deduction,
            "loan_deduction": loan_deduction, "loan_refs": loan_info.get("loans") or [],
            "adjusted_gross": round(adjusted_gross, 2),
            "pf_employee": b["deductions"]["pf_employee"], "esi_employee": b["deductions"]["esi_employee"],
            "tds": b["deductions"]["tds"], "professional_tax": b["deductions"]["professional_tax"],
            "pf_employer": b["employer_contributions"]["pf_employer"], "esi_employer": b["employer_contributions"]["esi_employer"],
            "net_pay": round(adjusted_net, 2), "breakdown": b,
        }
        entries.append(entry)
        total_gross += entry["adjusted_gross"]
        total_net += entry["net_pay"]
        total_pf += b["deductions"]["pf_employee"]
        total_esi += b["deductions"]["esi_employee"]
        total_tds += b["deductions"]["tds"]
        total_pt += b["deductions"]["professional_tax"]
        total_loan += loan_deduction

    return {
        "entries": entries,
        "totals": {
            "gross": round(total_gross, 2), "net_pay": round(total_net, 2),
            "pf_employee": round(total_pf, 2), "esi_employee": round(total_esi, 2),
            "tds": round(total_tds, 2), "professional_tax": round(total_pt, 2),
            "loan_deduction": round(total_loan, 2),
        },
    }


# --- Email payroll ------------------------------------------------------
class PayrollEmailRequest(BaseModel):
    to: List[EmailStr] = []
    cc: List[EmailStr] = []
    subject: Optional[str] = None
    message: Optional[str] = None
    include_bank_only: bool = False  # for bank emails


@router.post("/runs/{rid}/email")
async def email_payroll(rid: str, payload: PayrollEmailRequest, current=Depends(get_current_user)):
    run = await db.payroll_runs.find_one({"id": rid}, {"_id": 0})
    if not run:
        raise HTTPException(status_code=404, detail="Payroll run not found")
    company = await db.companies.find_one({"id": run["company_id"]}, {"_id": 0}) or {}

    to = list(payload.to or [])
    if not to:
        to = [d["email"] for d in (company.get("directors") or []) if d.get("email")]
    cc = list(payload.cc or [])
    for e in (company.get("default_cc_emails") or []):
        if e not in cc and e not in to:
            cc.append(e)

    month = run["month"]
    year = run["year"]
    if payload.include_bank_only:
        # Bank format
        lines = [f"Name | Bank Account | IFSC | Amount"]
        for e in run["entries"]:
            lines.append(f"{e['name']} | {e.get('bank_account') or '-'} | {e.get('bank_ifsc') or '-'} | INR {e['net_pay']:.2f}")
        lines.append(f"\nTOTAL: INR {run['totals']['net_pay']:.2f}")
        subject = payload.subject or f"Bank payment advice - {company.get('name')} - {month}/{year}"
        body = "Bank payment advice - please initiate the following transfers:\n\n" + "\n".join(lines) + f"\n\n{payload.message or ''}\n\nHR Compass"
    else:
        # Full report
        lines = [f"Name | Emp Code | Gross | PF | ESI | TDS | PT | Net"]
        for e in run["entries"]:
            lines.append(f"{e['name']} | {e.get('employee_code') or '-'} | {e['gross']:.2f} | {e['pf_employee']:.2f} | {e['esi_employee']:.2f} | {e['tds']:.2f} | {e['professional_tax']:.2f} | {e['net_pay']:.2f}")
        subject = payload.subject or f"Payroll report - {company.get('name')} - {month}/{year}"
        body = f"Payroll for {month}/{year}\n\n" + "\n".join(lines) + f"\n\nTOTAL NET PAYOUT: INR {run['totals']['net_pay']:.2f}\n\n{payload.message or ''}\n\nHR Compass"

    result = await send_email(to, subject, body, cc=cc)
    now = datetime.utcnow().isoformat()
    await db.payroll_runs.update_one({"id": rid}, {"$push": {"emails_sent": {"id": str(uuid.uuid4()), "to": to, "cc": cc, "subject": subject, "purpose": "bank" if payload.include_bank_only else "report", "status": result.get("status"), "reason": result.get("reason"), "actor_name": current["name"], "timestamp": now}}})
    return {"ok": True, "result": result, "to": to, "cc": cc}


# --- Deductions editor (edit-in-place on run entries) -------------------
class EditRunEntryRequest(BaseModel):
    run_id: str
    employee_id: str
    field: str  # gross|pf_employee|esi_employee|tds|professional_tax|net_pay|overtime_amount|extra_allowance|extra_deduction
    value: float


@router.patch("/runs/{rid}/entry")
async def edit_run_entry(rid: str, payload: EditRunEntryRequest, current=Depends(get_current_user)):
    run = await db.payroll_runs.find_one({"id": rid})
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    entries = run.get("entries", [])
    changed = False
    for e in entries:
        if e["employee_id"] == payload.employee_id:
            e[payload.field] = payload.value
            # Recompute net if a component changed
            gross = float(e.get("gross") or 0) + float(e.get("overtime_amount") or 0) + float(e.get("extra_allowance") or 0) - float(e.get("lop_deduction") or 0)
            ded = float(e.get("pf_employee") or 0) + float(e.get("esi_employee") or 0) + float(e.get("tds") or 0) + float(e.get("professional_tax") or 0) + float(e.get("extra_deduction") or 0) + float(e.get("loan_deduction") or 0)
            if payload.field != "net_pay":
                e["net_pay"] = round(gross - ded, 2)
            e["adjusted_gross"] = round(gross, 2)
            changed = True
            break
    if not changed:
        raise HTTPException(status_code=404, detail="Employee not in run")
    # Recompute totals
    totals = {
        "gross": round(sum(x.get("adjusted_gross", x.get("gross", 0)) for x in entries), 2),
        "net_pay": round(sum(x.get("net_pay", 0) for x in entries), 2),
        "pf_employee": round(sum(x.get("pf_employee", 0) for x in entries), 2),
        "esi_employee": round(sum(x.get("esi_employee", 0) for x in entries), 2),
        "tds": round(sum(x.get("tds", 0) for x in entries), 2),
        "professional_tax": round(sum(x.get("professional_tax", 0) for x in entries), 2),
        "loan_deduction": round(sum(x.get("loan_deduction", 0) for x in entries), 2),
    }
    await db.payroll_runs.update_one({"id": rid}, {"$set": {"entries": entries, "totals": totals, "updated_at": datetime.utcnow().isoformat()}})
    # If loan_deduction was edited, update the loan schedule accordingly
    if payload.field == "loan_deduction":
        for e in entries:
            if e["employee_id"] == payload.employee_id:
                new_amt = float(payload.value or 0)
                mkey = f"{run.get('year'):04d}-{run.get('month'):02d}"
                for ref in (e.get("loan_refs") or [])[:1]:  # apply to the (first) loan referenced
                    await db.loans.update_one(
                        {"id": ref["loan_id"], "schedule.month": mkey},
                        {"$set": {"schedule.$.emi_amount": new_amt, "schedule.$.deducted": True, "schedule.$.run_id": rid, "schedule.$.deducted_at": datetime.utcnow().isoformat()}},
                    )
                break
    d = await db.payroll_runs.find_one({"id": rid}, {"_id": 0})
    return serialize_doc(d)
