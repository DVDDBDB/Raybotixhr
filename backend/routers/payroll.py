"""Payroll endpoints."""
from datetime import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends

from auth import get_current_user, require_roles
from database import db, serialize_doc, prepare_for_mongo
from models import PayrollEmployeeCreate, PayrollEmployeeUpdate, PayrollRunRequest
from payroll_service import compute_employee_payroll

router = APIRouter(prefix="/payroll", tags=["payroll"])


# --- Employees ---------------------------------------------------------
@router.get("/employees")
async def list_employees(company_id: Optional[str] = None, current=Depends(get_current_user)):
    q = {}
    if company_id:
        q["company_id"] = company_id
    docs = await db.payroll_employees.find(q, {"_id": 0}).sort("name", 1).to_list(2000)
    return [serialize_doc(d) for d in docs]


@router.post("/employees")
async def create_employee(payload: PayrollEmployeeCreate, current=Depends(get_current_user)):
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
    docs = await db.payroll_runs.find(q, {"_id": 0}).sort([("year", -1), ("month", -1)]).to_list(500)
    return [serialize_doc(d) for d in docs]


@router.post("/runs")
async def create_run(payload: PayrollRunRequest, current=Depends(get_current_user)):
    now = datetime.utcnow().isoformat()
    emps = await db.payroll_employees.find({"company_id": payload.company_id, "active": True}, {"_id": 0}).to_list(2000)
    if not emps:
        raise HTTPException(status_code=400, detail="No active employees for this company")

    entries = []
    total_gross = total_net = total_pf = total_esi = total_tds = total_pt = 0.0
    for e in emps:
        b = compute_employee_payroll(e)
        entries.append({
            "employee_id": e["id"],
            "employee_code": e.get("employee_code"),
            "name": e["name"],
            "email": e["email"],
            "bank_account": e.get("bank_account"),
            "bank_ifsc": e.get("bank_ifsc"),
            "gross": b["gross"],
            "net_pay": b["net_pay"],
            "pf_employee": b["deductions"]["pf_employee"],
            "esi_employee": b["deductions"]["esi_employee"],
            "tds": b["deductions"]["tds"],
            "professional_tax": b["deductions"]["professional_tax"],
            "pf_employer": b["employer_contributions"]["pf_employer"],
            "esi_employer": b["employer_contributions"]["esi_employer"],
            "breakdown": b,
        })
        total_gross += b["gross"]
        total_net += b["net_pay"]
        total_pf += b["deductions"]["pf_employee"]
        total_esi += b["deductions"]["esi_employee"]
        total_tds += b["deductions"]["tds"]
        total_pt += b["deductions"]["professional_tax"]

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
        },
        "generated_at": now,
        "generated_by": current["id"],
        "generated_by_name": current["name"],
    }
    await db.payroll_runs.insert_one(prepare_for_mongo(doc))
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
