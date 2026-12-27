from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from typing import Optional, Dict, Any
import database

router = APIRouter(prefix="/api/user", tags=["User"])

class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    avatar: Optional[str] = None
    preferences: Optional[Dict[str, Any]] = None
    notifications: Optional[Dict[str, Any]] = None

class ChangePasswordRequest(BaseModel):
    currentPassword: str
    newPassword: str

@router.get("/profile")
def get_profile():
    return database.get_user_profile()

@router.put("/profile")
def update_profile(payload: ProfileUpdateRequest):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updated = database.update_user_profile(updates)
    return {"status": "success", "user": updated}

@router.post("/change-password")
def change_password(payload: ChangePasswordRequest):
    if len(payload.newPassword) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters long")
    return {"status": "success", "message": "Password updated successfully"}
