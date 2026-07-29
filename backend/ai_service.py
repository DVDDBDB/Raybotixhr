"""AI drafting via Emergent LLM (Emergent Universal Key)."""
import os
import asyncio
import uuid
from typing import Optional

from emergentintegrations.llm.chat import LlmChat, UserMessage

EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")
DEFAULT_MODEL = ("openai", "gpt-5.4")


def _new_chat(system: str, session_id: Optional[str] = None) -> LlmChat:
    return LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=session_id or f"hr-{uuid.uuid4()}",
        system_message=system,
    ).with_model(*DEFAULT_MODEL)


async def _one_shot(system: str, prompt: str) -> str:
    chat = _new_chat(system)
    try:
        resp = await chat.send_message(UserMessage(text=prompt))
        return (resp or "").strip()
    except Exception as e:
        return f"[AI generation error: {e}]"


# ---------------------------------------------------------------------------
# Prompt library
# ---------------------------------------------------------------------------
STAGE_PROMPTS = {
    "sourced": (
        "You are drafting an initial outreach to a passive candidate we have "
        "sourced. Keep it under 120 words, warm, ask if they are open to "
        "explore the role. Return ONLY the email body."
    ),
    "screening": (
        "You are drafting an email inviting the candidate for a 30-minute HR "
        "screening call. Ask for availability across the next 2 business days "
        "in IST. Keep under 130 words. Return ONLY the email body."
    ),
    "interview": (
        "You are drafting an email confirming the technical/manager interview. "
        "Include: interview panel, format, duration, and preparation tips. "
        "Return ONLY the email body, under 160 words."
    ),
    "offer": (
        "You are drafting a warm congratulatory email announcing the offer. "
        "Mention role, base compensation placeholder, joining timeline, and "
        "ask for documents. Return ONLY the email body, under 160 words."
    ),
    "hired": (
        "You are drafting a welcome-onboard email. Include: joining date, "
        "documents needed, first-day schedule placeholder, and contact person. "
        "Return ONLY the email body, under 160 words."
    ),
    "rejected": (
        "You are drafting a respectful rejection email. Thank them, encourage "
        "future applications, and keep it short (<80 words). Return ONLY the "
        "email body."
    ),
}


async def draft_recruitment_email(candidate: dict, company: dict, stage: str, context: Optional[str] = None) -> dict:
    tpl_system = STAGE_PROMPTS.get(stage, STAGE_PROMPTS["screening"])
    system = (
        f"You are an HR consultant writing on behalf of the recruiter for "
        f"client company '{company.get('name','the client')}'. {tpl_system}"
    )
    role = candidate.get("role_applied", "the role")
    name = candidate.get("name", "there")
    prompt = (
        f"Candidate name: {name}\nRole applied: {role}\nCompany: {company.get('name','the client')}\n"
        f"Stage: {stage}\nAdditional context: {context or 'none'}\n"
        f"Draft the email body now."
    )
    body = await _one_shot(system, prompt)
    subject_map = {
        "sourced": f"Exploring an opportunity at {company.get('name','our client')} - {role}",
        "screening": f"HR screening call for {role} at {company.get('name','our client')}",
        "interview": f"Interview confirmation - {role} at {company.get('name','our client')}",
        "offer": f"Offer of employment - {role} at {company.get('name','our client')}",
        "hired": f"Welcome onboard, {name}!",
        "rejected": f"Update on your application for {role}",
    }
    return {"subject": subject_map.get(stage, f"Update on your application - {role}"), "body": body}


async def draft_policy(company_name: str, category: str, extra_notes: Optional[str] = None) -> str:
    system = (
        "You are an HR policy writer for Indian companies. Produce a clear, "
        "well-structured markdown policy with numbered sections, following "
        "Indian labour norms (PF/ESI/PoSH/leave) where relevant. Keep language "
        "crisp and enforceable."
    )
    prompt = (
        f"Draft a {category.replace('_',' ').title()} Policy for '{company_name}'. "
        f"Include: purpose, scope, definitions, provisions, process, non-compliance, "
        f"and review cadence. Additional notes: {extra_notes or 'none'}. Return markdown only."
    )
    return await _one_shot(system, prompt)


async def draft_training_program(company_name: str, topic: str, audience: str, duration_minutes: int) -> str:
    system = (
        "You are a corporate training designer. Return well-structured markdown "
        "with: 1) Learning objectives 2) Agenda with timings 3) Activities "
        "4) Assessment (5 questions) 5) Resources. Keep it practical."
    )
    prompt = (
        f"Design a {duration_minutes}-minute training program on '{topic}' for "
        f"'{audience}' at company '{company_name}'. Return markdown only."
    )
    return await _one_shot(system, prompt)


async def draft_letter(kind: str, employee_name: str, role: str, company_name: str,
                      start_date: Optional[str] = None, exit_date: Optional[str] = None,
                      ctc: Optional[float] = None, extra_notes: Optional[str] = None) -> str:
    templates = {
        "offer": "Draft a formal Offer Letter",
        "relieving": "Draft a formal Relieving Letter",
        "experience": "Draft a formal Experience Letter",
        "no_dues": "Draft a No-Dues Certificate",
    }
    action = templates.get(kind, "Draft a formal HR letter")
    system = (
        "You are an HR letter writer for Indian companies. Return a formatted "
        "letter in markdown with sender block, date, recipient block, subject, "
        "body paragraphs, and a signature block. Keep tone formal."
    )
    prompt = (
        f"{action} from '{company_name}' to '{employee_name}' (role: {role}). "
        f"Start date: {start_date or 'N/A'}. Exit date: {exit_date or 'N/A'}. "
        f"Annual CTC: {ctc if ctc else 'N/A'}. Extra notes: {extra_notes or 'none'}. "
        f"Return markdown only."
    )
    return await _one_shot(system, prompt)


async def draft_generic(kind: str, context: str) -> str:
    system = f"You are an HR expert. Draft {kind}. Be concise, professional, and clear."
    return await _one_shot(system, context)
