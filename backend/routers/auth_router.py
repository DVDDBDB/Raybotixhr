"""Auth endpoints: login, me, change password."""
from datetime import datetime
import uuid

from fastapi import APIRouter, HTTPException, Depends

from auth import verify_password, create_access_token, hash_password, get_current_user
from database import db, serialize_doc
from models import LoginRequest, PasswordChange, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(payload: LoginRequest):
    user = await db.users.find_one({"email": payload.email.lower()})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.get("active", True):
        raise HTTPException(status_code=403, detail="Account disabled by admin")
    if not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user["id"], user["role"])
    return {"access_token": token, "token_type": "bearer", "user": serialize_doc({k: v for k, v in user.items() if k != "password_hash"})}


@router.get("/me")
async def me(current=Depends(get_current_user)):
    return {k: v for k, v in current.items() if k != "password_hash"}


@router.post("/change-password")
async def change_own_password(payload: PasswordChange, current=Depends(get_current_user)):
    if len(payload.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    await db.users.update_one({"id": current["id"]}, {"$set": {"password_hash": hash_password(payload.new_password)}})
    return {"ok": True}
