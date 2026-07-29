"""Email sending service. Supports SMTP; captures every send as an activity log.

SMTP configuration comes from environment variables. If SMTP is not configured,
email sends are logged to Mongo as 'drafts' (status='queued') so the UI still
shows what would have been sent."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import List, Optional
from datetime import datetime

SMTP_HOST = os.environ.get("SMTP_HOST")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER")
SMTP_PASS = os.environ.get("SMTP_PASS")
SMTP_FROM = os.environ.get("SMTP_FROM") or SMTP_USER
SMTP_TLS = os.environ.get("SMTP_TLS", "true").lower() == "true"


def smtp_configured() -> bool:
    return bool(SMTP_HOST and SMTP_USER and SMTP_PASS)


def send_email_sync(to: List[str], subject: str, body: str, cc: Optional[List[str]] = None) -> dict:
    if not smtp_configured():
        return {
            "sent": False,
            "status": "queued",
            "reason": "SMTP not configured (SMTP_HOST/SMTP_USER/SMTP_PASS). Email captured as draft.",
            "timestamp": datetime.utcnow().isoformat(),
        }
    msg = EmailMessage()
    msg["From"] = SMTP_FROM
    msg["To"] = ", ".join(to)
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        recipients = list(to) + (list(cc) if cc else [])
        if SMTP_TLS:
            context = ssl.create_default_context()
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
                server.starttls(context=context)
                server.login(SMTP_USER, SMTP_PASS)
                server.send_message(msg, from_addr=SMTP_FROM, to_addrs=recipients)
        else:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
                server.login(SMTP_USER, SMTP_PASS)
                server.send_message(msg, from_addr=SMTP_FROM, to_addrs=recipients)
        return {"sent": True, "status": "sent", "timestamp": datetime.utcnow().isoformat()}
    except Exception as e:
        return {
            "sent": False,
            "status": "failed",
            "reason": str(e),
            "timestamp": datetime.utcnow().isoformat(),
        }
