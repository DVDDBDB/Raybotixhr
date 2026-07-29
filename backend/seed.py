"""Idempotent seed: creates default admin user + a demo client company + email templates.

Run automatically at app startup."""
import asyncio
from datetime import datetime
import uuid

from database import db
from auth import hash_password


DEFAULT_ADMIN_EMAIL = "admin@hrcompass.io"
DEFAULT_ADMIN_PASSWORD = "Admin@123"  # NOTE: change after first login


DEFAULT_TEMPLATES = [
    {"category": "recruitment", "stage": "sourced", "name": "Initial Outreach",
     "subject": "Exploring an opportunity at {{company_name}} - {{role}}",
     "body": "Hi {{candidate_name}},\n\nHope you're doing well. We're partnering with {{company_name}} on a {{role}} search and your background looked like a strong fit. Would you be open to a quick 15-minute conversation to explore?\n\nBest,\n{{recruiter_name}}"},
    {"category": "recruitment", "stage": "screening", "name": "HR Screening Invite",
     "subject": "HR screening call for {{role}} at {{company_name}}",
     "body": "Hi {{candidate_name}},\n\nThanks for your interest in the {{role}} role at {{company_name}}. I'd love to set up a 30-minute HR screening call. Could you share 2-3 slots that work for you between 11 AM and 5 PM IST over the next 2 business days?\n\nRegards,\n{{recruiter_name}}"},
    {"category": "recruitment", "stage": "interview", "name": "Interview Confirmation",
     "subject": "Interview confirmation - {{role}} at {{company_name}}",
     "body": "Hi {{candidate_name}},\n\nExcited to confirm your interview for the {{role}} role at {{company_name}}. The session will be 60 minutes with the hiring panel. Please have your resume and portfolio ready.\n\nDetails will follow via calendar invite.\n\nBest,\n{{recruiter_name}}"},
    {"category": "recruitment", "stage": "offer", "name": "Offer Announcement",
     "subject": "Offer of employment - {{role}} at {{company_name}}",
     "body": "Hi {{candidate_name}},\n\nCongratulations! We're delighted to extend an offer for the {{role}} position at {{company_name}}. Please share the requested KYC documents to help us process the offer letter.\n\nWarm regards,\n{{recruiter_name}}"},
    {"category": "recruitment", "stage": "hired", "name": "Welcome Onboard",
     "subject": "Welcome onboard, {{candidate_name}}!",
     "body": "Hi {{candidate_name}},\n\nWelcome to {{company_name}}! Here's what to expect on Day 1: reporting time, workstation setup, and a warm team introduction. Please carry your original documents on the joining date.\n\nCheers,\n{{recruiter_name}}"},
    {"category": "recruitment", "stage": "rejected", "name": "Respectful Rejection",
     "subject": "Update on your application for {{role}}",
     "body": "Hi {{candidate_name}},\n\nThank you for taking the time to interview with us for the {{role}} role at {{company_name}}. After careful consideration, we've decided to move forward with other candidates for now. We deeply appreciate your effort and wish you the very best.\n\nRegards,\n{{recruiter_name}}"},
    {"category": "onboarding", "stage": None, "name": "Document Collection",
     "subject": "Documents required for onboarding at {{company_name}}",
     "body": "Hi {{candidate_name}},\n\nCongratulations on joining {{company_name}} as {{role}}! Please share the following documents by {{deadline}}:\n- PAN card\n- Aadhaar card\n- Latest 3 payslips\n- Relieving letter from previous employer\n- Educational certificates\n\nRegards,\nHR Team"},
]


DEFAULT_ONBOARDING_CHECKLIST = [
    "Send welcome email",
    "Collect KYC documents",
    "Prepare workstation & access",
    "Share offer letter and appointment letter",
    "Setup email & payroll ID",
    "Orientation & policy walkthrough",
    "Assign buddy / manager 1:1",
    "Complete probation review after 90 days",
]


DEFAULT_OFFBOARDING_CHECKLIST = [
    "Acknowledge resignation",
    "Handover plan approved by manager",
    "Knowledge transfer completed",
    "Return company assets",
    "Revoke system access",
    "Final settlement calculation",
    "Issue relieving letter",
    "Issue experience letter",
    "Issue no-dues certificate",
]


async def seed():
    # Admin user
    admin = await db.users.find_one({"email": DEFAULT_ADMIN_EMAIL})
    if not admin:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "name": "System Admin",
            "email": DEFAULT_ADMIN_EMAIL,
            "password_hash": hash_password(DEFAULT_ADMIN_PASSWORD),
            "role": "admin",
            "active": True,
            "assigned_company_ids": [],
            "created_at": datetime.utcnow().isoformat(),
        })

    # Global email templates
    for tpl in DEFAULT_TEMPLATES:
        exists = await db.email_templates.find_one({
            "company_id": None, "category": tpl["category"], "stage": tpl.get("stage"),
            "name": tpl["name"],
        })
        if not exists:
            await db.email_templates.insert_one({
                "id": str(uuid.uuid4()),
                "company_id": None,
                "category": tpl["category"],
                "stage": tpl.get("stage"),
                "name": tpl["name"],
                "subject": tpl["subject"],
                "body": tpl["body"],
                "created_at": datetime.utcnow().isoformat(),
            })

    # App settings
    settings = await db.app_settings.find_one({"key": "default_checklists"})
    if not settings:
        await db.app_settings.insert_one({
            "key": "default_checklists",
            "onboarding": DEFAULT_ONBOARDING_CHECKLIST,
            "offboarding": DEFAULT_OFFBOARDING_CHECKLIST,
            "updated_at": datetime.utcnow().isoformat(),
        })


if __name__ == "__main__":
    asyncio.run(seed())
