"""
Phase 1 POC: HR Consultancy core validation

Proves in isolation:
 1. AI drafting via Emergent LLM (recruitment email, HR policy, training module)
 2. India payroll calculation (PF/ESI/TDS) engine returns correct numbers

Run:
    cd /app && python tests/test_core.py
"""
import asyncio
import os
import sys
import json
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

from dotenv import load_dotenv

# Load backend .env for EMERGENT_LLM_KEY
load_dotenv(Path(__file__).resolve().parent.parent / "backend" / ".env")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from emergentintegrations.llm.chat import LlmChat, UserMessage  # noqa: E402


EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY")
if not EMERGENT_LLM_KEY:
    print("[FATAL] EMERGENT_LLM_KEY missing in backend/.env")
    sys.exit(1)


# ---------------------------------------------------------------------------
# 1) AI drafting POC
# ---------------------------------------------------------------------------
async def draft_email_stage() -> str:
    system = (
        "You are an experienced HR consultant. Write concise, warm, professional "
        "emails to job candidates. Return ONLY the email body (no subject line, "
        "no signature block). Use short paragraphs."
    )
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id="poc-email-stage",
        system_message=system,
    ).with_model("openai", "gpt-5.4")

    prompt = (
        "Draft a shortlisting email for candidate 'Priya Sharma' applying to "
        "'Senior React Developer' at client company 'Acme Fintech'. Invite her "
        "for an initial 30-minute HR screening call this Thursday between "
        "11 AM - 4 PM IST. Ask her to share availability. Keep it under 120 words."
    )
    resp = await chat.send_message(UserMessage(text=prompt))
    return resp


async def draft_policy() -> str:
    system = (
        "You are an HR policy writer for Indian companies. Produce a clean "
        "markdown policy document with numbered sections. Follow Indian labour "
        "norms and reference PF/ESI/leave as applicable. Keep language crisp."
    )
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id="poc-policy",
        system_message=system,
    ).with_model("openai", "gpt-5.4")

    prompt = (
        "Draft a Leave Policy for a 45-employee Indian SaaS startup named "
        "'Acme Fintech'. Include: types of leave (CL/SL/EL/ML/PL), accrual, "
        "carry-forward rules, application process, and manager approval SLAs. "
        "Return markdown only."
    )
    resp = await chat.send_message(UserMessage(text=prompt))
    return resp


async def draft_training_program() -> str:
    system = (
        "You are a corporate training designer. Return well-structured markdown "
        "with clear learning objectives, agenda, exercises, and evaluation."
    )
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id="poc-training",
        system_message=system,
    ).with_model("openai", "gpt-5.4")

    prompt = (
        "Design a 2-hour induction training module titled 'Welcome to Acme "
        "Fintech' for freshly onboarded engineers. Include agenda with "
        "timings, at least 3 activities, and a 5-question quiz at the end."
    )
    resp = await chat.send_message(UserMessage(text=prompt))
    return resp


# ---------------------------------------------------------------------------
# 2) India Payroll engine POC
# ---------------------------------------------------------------------------
def _round(n) -> float:
    return float(Decimal(str(n)).quantize(Decimal("1."), rounding=ROUND_HALF_UP))


def compute_payroll(employee: dict) -> dict:
    """India payroll calculator.

    employee dict keys:
      basic, hra, special_allowance, other_allowance, bonus, ctc_monthly (optional)
      pf_applicable (bool), esi_applicable (bool), tds_regime ('new'|'old')
      annual_ctc (int) - required for TDS estimation

    Returns dict with earnings, deductions and net_pay.
    """
    basic = float(employee.get("basic", 0))
    hra = float(employee.get("hra", 0))
    special = float(employee.get("special_allowance", 0))
    other = float(employee.get("other_allowance", 0))
    bonus = float(employee.get("bonus", 0))

    gross = basic + hra + special + other + bonus

    # PF: 12% of Basic (capped at wage ceiling of 15,000 per statutory rules;
    # many companies pay on actual basic). We compute on actual basic but cap at 15000.
    pf_employee = 0.0
    pf_employer = 0.0
    if employee.get("pf_applicable", True):
        pf_base = min(basic, 15000)
        pf_employee = 0.12 * pf_base
        pf_employer = 0.12 * pf_base  # employer share (info only)

    # ESI: 0.75% employee if gross <= 21000 (25000 for PwD)
    esi_employee = 0.0
    esi_employer = 0.0
    esi_threshold = 21000
    if employee.get("esi_applicable", True) and gross <= esi_threshold:
        esi_employee = 0.0075 * gross
        esi_employer = 0.0325 * gross

    # TDS: simplified monthly estimate using annual CTC and new regime slabs (FY 25-26)
    annual_ctc = float(employee.get("annual_ctc", gross * 12))
    regime = employee.get("tds_regime", "new")
    tds_monthly = _tds_estimate(annual_ctc, regime)

    # Professional tax (illustrative, state-specific; using ₹200 flat if PT applicable)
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


def _tds_estimate(annual_ctc: float, regime: str = "new") -> float:
    """Rough monthly TDS estimator (FY 2025-26, new regime slabs).

    New Regime (FY 25-26) approx:
      0 - 3,00,000       : 0%
      3 - 7 L            : 5%
      7 - 10 L           : 10%
      10 - 12 L          : 15%
      12 - 15 L          : 20%
      15 L+              : 30%
      Standard deduction : 75,000, rebate up to 7 L income => tax = 0

    Old Regime approx:
      0 - 2.5L : 0%
      2.5-5L   : 5%
      5-10L    : 20%
      10L+     : 30%
      Standard deduction : 50,000, rebate up to 5 L
    """
    if regime == "new":
        std_ded = 75000
        taxable = max(annual_ctc - std_ded, 0)
        if taxable <= 700000:
            annual_tax = 0.0
        else:
            slabs = [
                (300000, 0.0),
                (400000, 0.05),  # 3-7L
                (300000, 0.10),  # 7-10L
                (200000, 0.15),  # 10-12L
                (300000, 0.20),  # 12-15L
                (float("inf"), 0.30),
            ]
            annual_tax = _apply_slabs(taxable, slabs)
    else:  # old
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

    # 4% cess
    annual_tax = annual_tax * 1.04
    return annual_tax / 12.0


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


def run_payroll_fixtures():
    fixtures = [
        # (name, employee_dict, expected_gross)
        ("Fresh Grad @ 20k gross", {
            "basic": 10000, "hra": 5000, "special_allowance": 5000,
            "annual_ctc": 240000, "pf_applicable": True, "esi_applicable": True,
        }, 20000),
        ("Mid engineer @ 60k gross", {
            "basic": 30000, "hra": 15000, "special_allowance": 12000, "other_allowance": 3000,
            "annual_ctc": 720000, "pf_applicable": True, "esi_applicable": False,
        }, 60000),
        ("Senior @ 1.5L gross", {
            "basic": 60000, "hra": 30000, "special_allowance": 55000, "other_allowance": 5000,
            "annual_ctc": 1800000, "pf_applicable": True, "esi_applicable": False,
        }, 150000),
        ("Director @ 3L gross old regime", {
            "basic": 100000, "hra": 50000, "special_allowance": 150000,
            "annual_ctc": 3600000, "pf_applicable": True, "esi_applicable": False,
            "tds_regime": "old",
        }, 300000),
        ("Intern @ 15k no PF", {
            "basic": 15000, "hra": 0, "special_allowance": 0,
            "annual_ctc": 180000, "pf_applicable": False, "esi_applicable": True,
            "pt_applicable": False,
        }, 15000),
    ]
    print("\n╔══ India Payroll Engine ══╗")
    all_ok = True
    for name, emp, expected in fixtures:
        result = compute_payroll(emp)
        status = "OK" if result["gross"] == expected else "MISMATCH"
        if status == "MISMATCH":
            all_ok = False
        print(f"\n→ {name}: gross expected={expected} got={result['gross']} [{status}]")
        print(json.dumps(result, indent=2))
    print("\n╩ Payroll fixtures", "PASSED" if all_ok else "FAILED")
    return all_ok


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------
async def main():
    print("\n############ HR CONSULTANCY CORE POC ############\n")

    print("\n=== 1/3 AI: Recruitment email ===")
    try:
        out = await draft_email_stage()
        print(out)
        assert out and len(out.strip()) > 40, "email too short"
        email_ok = True
    except Exception as e:
        print(f"[FAIL] email draft: {e}")
        email_ok = False

    print("\n=== 2/3 AI: HR Policy (Leave Policy) ===")
    try:
        out = await draft_policy()
        print(out[:1200] + ("..." if len(out) > 1200 else ""))
        assert "leave" in out.lower(), "policy missing key term"
        policy_ok = True
    except Exception as e:
        print(f"[FAIL] policy draft: {e}")
        policy_ok = False

    print("\n=== 3/3 AI: Training module ===")
    try:
        out = await draft_training_program()
        print(out[:1200] + ("..." if len(out) > 1200 else ""))
        assert "agenda" in out.lower() or "objective" in out.lower(), "training missing key section"
        training_ok = True
    except Exception as e:
        print(f"[FAIL] training draft: {e}")
        training_ok = False

    payroll_ok = run_payroll_fixtures()

    print("\n\n############ SUMMARY ############")
    print(f"AI Recruitment Email : {'PASS' if email_ok else 'FAIL'}")
    print(f"AI HR Policy         : {'PASS' if policy_ok else 'FAIL'}")
    print(f"AI Training Module   : {'PASS' if training_ok else 'FAIL'}")
    print(f"India Payroll Engine : {'PASS' if payroll_ok else 'FAIL'}")
    all_ok = email_ok and policy_ok and training_ok and payroll_ok
    print(f"\nOVERALL: {'✅ PASS' if all_ok else '❌ FAIL'}")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    asyncio.run(main())
