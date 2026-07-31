"""Authentication: JWT + bcrypt password hashing + role-based dependencies."""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional, List

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from database import db, serialize_doc

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret")
JWT_ALG = "HS256"
JWT_TTL_HOURS = 24 * 14  # 14 days

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, role: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=JWT_TTL_HOURS)
    payload = {"sub": user_id, "role": role, "exp": exp}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(credentials.credentials)
    user_id = payload.get("sub")
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.get("active", True):
        raise HTTPException(status_code=403, detail="Account disabled")
    return serialize_doc(user)


def require_roles(*roles: str):
    async def dep(user: dict = Depends(get_current_user)):
        if user.get("role") not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return dep


async def get_admin(user: dict = Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def can_access_company(user: dict, company_id: str) -> bool:
    """Return True if user is admin or has this company in assigned_company_ids."""
    if not user or not company_id:
        return False
    if user.get("role") == "admin":
        return True
    assigned = user.get("assigned_company_ids") or []
    return company_id in assigned


def assert_company_access(user: dict, company_id: str) -> None:
    """Raise 403 if user cannot access the given company."""
    if not can_access_company(user, company_id):
        raise HTTPException(status_code=403, detail="You are not assigned to this company")


def scope_company_query(user: dict, base: dict | None = None, company_field: str = "company_id") -> dict:
    """Return a Mongo query dict that limits to companies the user can access.

    Admins get the base query unchanged. Non-admins get an $in filter on
    assigned_company_ids. If a specific company_id is present in `base`, we
    still enforce the check by requiring intersection.
    """
    q = dict(base or {})
    if user.get("role") == "admin":
        return q
    assigned = user.get("assigned_company_ids") or []
    if company_field in q:
        # If explicit company set, ensure it's in assigned; else force empty result
        if q[company_field] not in assigned:
            # emit an impossible constraint to yield empty results
            q[company_field] = "__no_access__"
        return q
    q[company_field] = {"$in": assigned}
    return q
