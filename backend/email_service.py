"""Email delivery service. Reads SMTP config from Mongo (app_settings.smtp) so
Admins can update credentials from the UI without restart."""
import smtplib
import ssl
from email.message import EmailMessage
from typing import List, Optional
from datetime import datetime

from database import db


async def get_smtp_config() -> dict:
    doc = await db.app_settings.find_one({"key": "smtp"}, {"_id": 0})
    return doc or {"enabled": False}


async def smtp_configured() -> bool:
    cfg = await get_smtp_config()
    return bool(cfg.get("enabled") and cfg.get("host") and cfg.get("user") and cfg.get("password"))


async def send_email(to: List[str], subject: str, body: str, cc: Optional[List[str]] = None) -> dict:
    cfg = await get_smtp_config()
    if not cfg.get("enabled") or not (cfg.get("host") and cfg.get("user") and cfg.get("password")):
        return {
            "sent": False, "status": "queued",
            "reason": "SMTP not configured or disabled. Configure it under Admin → Settings → Email delivery.",
            "timestamp": datetime.utcnow().isoformat(),
        }
    host = cfg["host"]
    port = int(cfg.get("port", 587))
    user = cfg["user"]
    password = cfg["password"]
    from_addr = cfg.get("from_addr") or user
    use_tls = cfg.get("use_tls", True)

    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = ", ".join(to)
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        recipients = list(to) + (list(cc) if cc else [])
        if use_tls:
            context = ssl.create_default_context()
            with smtplib.SMTP(host, port, timeout=30) as server:
                server.starttls(context=context)
                server.login(user, password)
                server.send_message(msg, from_addr=from_addr, to_addrs=recipients)
        else:
            with smtplib.SMTP(host, port, timeout=30) as server:
                server.login(user, password)
                server.send_message(msg, from_addr=from_addr, to_addrs=recipients)
        return {"sent": True, "status": "sent", "timestamp": datetime.utcnow().isoformat()}
    except Exception as e:
        return {"sent": False, "status": "failed", "reason": str(e), "timestamp": datetime.utcnow().isoformat()}
