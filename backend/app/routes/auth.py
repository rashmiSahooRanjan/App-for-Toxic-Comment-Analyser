import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.config import ENVIRONMENT
from app.db import get_db, serialize_doc, utc_now
from app.security import (
    get_current_user,
    hash_password,
    serialize_user,
    sign_user,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

SELF_RESET_ROLES = {"user", "researcher"}
VALID_ROLES = {"user", "researcher", "admin"}


def _hash_reset_code(code: str) -> str:
    return hashlib.sha256(str(code).encode("utf-8")).hexdigest()


def _codes_match(input_code: str, stored_hash: Optional[str]) -> bool:
    if not stored_hash:
        return False
    return hmac.compare_digest(_hash_reset_code(input_code), stored_hash)


class RegisterBody(BaseModel):
    name: str = ""
    email: str = ""
    password: str = ""


class LoginBody(BaseModel):
    email: str = ""
    password: str = ""


class ForgotPasswordBody(BaseModel):
    email: str = ""


class ResetPasswordBody(BaseModel):
    email: str = ""
    code: str = ""
    newPassword: str = ""


class UpdateProfileBody(BaseModel):
    name: Optional[str] = None
    mobile: Optional[str] = None
    address: Optional[str] = None
    bio: Optional[str] = None
    avatar: Optional[str] = None
    role: Optional[str] = None
    email: Optional[str] = None


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterBody):
    name = body.name.strip()
    email = body.email.strip().lower()
    password = body.password
    if not name or not email or not password or len(password) < 8:
        raise HTTPException(
            status_code=400,
            detail={"message": "Name, email and password (8+ chars) are required"},
        )

    db = get_db()
    if db.users.find_one({"email": email}, {"_id": 1}):
        raise HTTPException(status_code=409, detail={"message": "Email already registered"})

    now = utc_now()
    doc = {
        "name": name,
        "email": email,
        "passwordHash": hash_password(password),
        "role": "user",
        "mobile": "",
        "address": "",
        "bio": "",
        "avatar": "",
        "active": True,
        "resetAttempts": 0,
        "createdAt": now,
        "updatedAt": now,
    }
    res = db.users.insert_one(doc)
    doc["_id"] = res.inserted_id
    return serialize_doc({"token": sign_user(doc), "user": serialize_user(doc)})


@router.post("/login")
def login(body: LoginBody):
    email = body.email.strip().lower()
    db = get_db()
    user = db.users.find_one({"email": email})
    if (
        not user
        or not user.get("active", True)
        or not verify_password(body.password, user.get("passwordHash", ""))
    ):
        raise HTTPException(status_code=401, detail={"message": "Invalid credentials"})

    now = utc_now()
    db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"lastLogin": now, "updatedAt": now}},
    )
    user["lastLogin"] = now
    return serialize_doc({"token": sign_user(user), "user": serialize_user(user)})


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordBody):
    email = body.email.strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail={"message": "Email address is required"})

    db = get_db()
    user = db.users.find_one({"email": email})
    if not user:
        raise HTTPException(
            status_code=404,
            detail={"message": "No account found with that email address"},
        )
    if not user.get("active", True):
        raise HTTPException(status_code=403, detail={"message": "Account is disabled"})
    if user.get("role") not in SELF_RESET_ROLES:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Self-service password reset is only available for User and Researcher accounts."
            },
        )

    code = f"{secrets.randbelow(900000) + 100000}"
    now = utc_now()
    db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "resetCodeHash": _hash_reset_code(code),
                "resetCodeExpiresAt": now + timedelta(minutes=15),
                "resetAttempts": 0,
                "updatedAt": now,
            }
        },
    )
    db.auditlogs.insert_one(
        {
            "actor": user["_id"],
            "action": "PASSWORD_RESET_REQUESTED",
            "target": str(user["_id"]),
            "meta": {"role": user.get("role"), "email": user.get("email")},
            "createdAt": now,
            "updatedAt": now,
        }
    )

    payload = {
        "message": "A 6-digit password reset code has been generated and is valid for 15 minutes.",
        "role": user.get("role"),
        "expiresInMinutes": 15,
    }
    if ENVIRONMENT != "production":
        payload["devResetCode"] = code
    return payload


@router.post("/reset-password")
def reset_password(body: ResetPasswordBody):
    email = body.email.strip().lower()
    code = body.code.strip()
    new_password = body.newPassword

    if not email or not code or len(new_password) < 8:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Email, 6-digit reset code, and a new password (8+ chars) are required"
            },
        )

    db = get_db()
    user = db.users.find_one({"email": email})
    if (
        not user
        or not user.get("active", True)
        or user.get("role") not in SELF_RESET_ROLES
    ):
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Password reset is only valid for active User and Researcher accounts"
            },
        )

    expires_at = user.get("resetCodeExpiresAt")
    now = utc_now()
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=now.tzinfo)

    if not user.get("resetCodeHash") or not expires_at or expires_at < now:
        raise HTTPException(
            status_code=400,
            detail={"message": "Reset code is missing or expired. Please request a new code."},
        )

    if not _codes_match(code, user.get("resetCodeHash")):
        attempts = int(user.get("resetAttempts", 0)) + 1
        if attempts >= 5:
            db.users.update_one(
                {"_id": user["_id"]},
                {
                    "$unset": {"resetCodeHash": "", "resetCodeExpiresAt": ""},
                    "$set": {"resetAttempts": 0, "updatedAt": now},
                },
            )
            raise HTTPException(
                status_code=429,
                detail={"message": "Too many invalid attempts. Please request a new reset code."},
            )
        db.users.update_one(
            {"_id": user["_id"]},
            {"$set": {"resetAttempts": attempts, "updatedAt": now}},
        )
        raise HTTPException(status_code=400, detail={"message": "Invalid reset code"})

    db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "passwordHash": hash_password(new_password),
                "resetAttempts": 0,
                "updatedAt": now,
            },
            "$unset": {"resetCodeHash": "", "resetCodeExpiresAt": ""},
        },
    )
    db.auditlogs.insert_one(
        {
            "actor": user["_id"],
            "action": "PASSWORD_RESET_COMPLETED",
            "target": str(user["_id"]),
            "meta": {"role": user.get("role"), "email": user.get("email")},
            "createdAt": now,
            "updatedAt": now,
        }
    )
    return {
        "message": "Password reset successful. You can now sign in with your new password."
    }


@router.get("/me")
def me(current_user=Depends(get_current_user)):
    return serialize_doc({"user": serialize_user(current_user)})


@router.patch("/profile")
def update_profile(body: UpdateProfileBody, current_user=Depends(get_current_user)):
    if body.email is not None and body.email.strip().lower() != current_user.get("email"):
        raise HTTPException(status_code=400, detail={"message": "Email address cannot be modified"})

    db = get_db()
    user = db.users.find_one({"_id": current_user["_id"]})
    if not user or not user.get("active", True):
        raise HTTPException(status_code=404, detail={"message": "Account not found"})

    updates = {}
    if body.name is not None:
        trimmed = body.name.strip()
        if not trimmed or len(trimmed) > 120:
            raise HTTPException(
                status_code=400,
                detail={"message": "Name must be between 1 and 120 characters"},
            )
        updates["name"] = trimmed

    if body.mobile is not None:
        updates["mobile"] = body.mobile.strip()[:30]
    if body.address is not None:
        updates["address"] = body.address.strip()[:300]
    if body.bio is not None:
        updates["bio"] = body.bio.strip()[:500]
    if body.avatar is not None:
        avatar_str = body.avatar.strip()
        if len(avatar_str) > 400000:
            raise HTTPException(
                status_code=400,
                detail={"message": "Profile image is too large (max ~300 KB)"},
            )
        updates["avatar"] = avatar_str

    if body.role is not None and body.role != user.get("role"):
        if body.role not in VALID_ROLES:
            raise HTTPException(status_code=400, detail={"message": "Invalid role"})
        updates["role"] = body.role

    now = utc_now()
    updates["updatedAt"] = now
    db.users.update_one({"_id": user["_id"]}, {"$set": updates})
    updated_user = db.users.find_one({"_id": user["_id"]})

    db.auditlogs.insert_one(
        {
            "actor": user["_id"],
            "action": "PROFILE_UPDATED",
            "target": str(user["_id"]),
            "meta": {"role": updated_user.get("role"), "name": updated_user.get("name")},
            "createdAt": now,
            "updatedAt": now,
        }
    )

    return serialize_doc(
        {
            "message": "Profile updated successfully",
            "token": sign_user(updated_user),
            "user": serialize_user(updated_user),
        }
    )
