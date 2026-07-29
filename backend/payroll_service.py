"""India payroll calculation engine (PF/ESI/TDS + PT)."""
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional


def _round(n) -> float:
    return float(Decimal(str(n)).quantize(Decimal("1."), rounding=ROUND_HALF_UP))


def _apply_slabs(taxable: float, slabs: list) -> float:
    remaining = taxable
    tax = 0.0
    for width, rate in slabs:
        chunk = min(remaining, width)
        tax += chunk * rate
        remaining -= chunk
        if remaining <= 0:
            break
    return tax


def tds_estimate(annual_ctc: float, regime: str = "new") -> float:
    """Monthly TDS estimator based on FY 2025-26 slabs."""
    if regime == "new":
        std_ded = 75000
        taxable = max(annual_ctc - std_ded, 0)
        if taxable <= 700000:
            annual_tax = 0.0
        else:
            slabs = [
                (300000, 0.0),
                (400000, 0.05),
                (300000, 0.10),
                (200000, 0.15),
                (300000, 0.20),
                (float("inf"), 0.30),
            ]
            annual_tax = _apply_slabs(taxable, slabs)
    else:
        std_ded = 50000
        taxable = max(annual_ctc - std_ded, 0)
        if taxable <= 500000:
            annual_tax = 0.0
        else:
            slabs = [
                (250000, 0.0),
                (250000, 0.05),
                (500000, 0.20),
                (float("inf"), 0.30),
            ]
            annual_tax = _apply_slabs(taxable, slabs)
    annual_tax = annual_tax * 1.04  # 4% cess
    return annual_tax / 12.0


def compute_employee_payroll(employee: dict) -> dict:
    """Given a PayrollEmployee doc, compute month's payroll breakdown."""
    salary = employee.get("salary_structure", {}) or {}
    basic = float(salary.get("basic", 0) or 0)
    hra = float(salary.get("hra", 0) or 0)
    special = float(salary.get("special_allowance", 0) or 0)
    other = float(salary.get("other_allowance", 0) or 0)
    bonus = float(salary.get("bonus", 0) or 0)

    gross = basic + hra + special + other + bonus

    pf_employee = 0.0
    pf_employer = 0.0
    if employee.get("pf_applicable", True):
        pf_base = min(basic, 15000)
        pf_employee = 0.12 * pf_base
        pf_employer = 0.12 * pf_base

    esi_employee = 0.0
    esi_employer = 0.0
    if employee.get("esi_applicable", True) and gross <= 21000:
        esi_employee = 0.0075 * gross
        esi_employer = 0.0325 * gross

    annual_ctc = float(employee.get("annual_ctc", gross * 12) or 0)
    if annual_ctc <= 0:
        annual_ctc = gross * 12
    regime = employee.get("tds_regime", "new")
    tds_monthly = tds_estimate(annual_ctc, regime)

    pt = 200.0 if employee.get("pt_applicable", True) else 0.0

    total_deductions = pf_employee + esi_employee + tds_monthly + pt
    net_pay = gross - total_deductions

    return {
        "gross": _round(gross),
        "earnings": {
            "basic": _round(basic),
            "hra": _round(hra),
            "special_allowance": _round(special),
            "other_allowance": _round(other),
            "bonus": _round(bonus),
        },
        "deductions": {
            "pf_employee": _round(pf_employee),
            "esi_employee": _round(esi_employee),
            "tds": _round(tds_monthly),
            "professional_tax": _round(pt),
            "total": _round(total_deductions),
        },
        "employer_contributions": {
            "pf_employer": _round(pf_employer),
            "esi_employer": _round(esi_employer),
        },
        "net_pay": _round(net_pay),
    }
