from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.config import ADMIN_EMAIL, ADMIN_PASSWORD
from app.db import get_db, serialize_doc, to_object_id, utc_now
from app.ml_engine import get_health, get_model_info
from app.security import hash_password, require_roles

router = APIRouter(prefix="/api/admin", tags=["admin"])

VALID_ROLES = {"user", "researcher", "admin"}


class RoleBody(BaseModel):
    role: str


class StatusBody(BaseModel):
    active: bool


@router.get("/users")
def list_users(_admin=Depends(require_roles("admin"))):
    db = get_db()
    rows = list(db.users.find({}, {"passwordHash": 0}).sort("createdAt", -1))
    return [serialize_doc(r) for r in rows]


@router.patch("/users/{user_id}/role")
def update_role(
    user_id: str,
    body: RoleBody,
    admin=Depends(require_roles("admin")),
):
    if body.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail={"message": "Invalid role"})
    oid = to_object_id(user_id)
    if oid is None:
        raise HTTPException(status_code=404, detail={"message": "User not found"})

    db = get_db()
    now = utc_now()
    user = db.users.find_one_and_update(
        {"_id": oid},
        {"$set": {"role": body.role, "updatedAt": now}},
        projection={"passwordHash": 0},
        return_document=True,
    )
    if not user:
        raise HTTPException(status_code=404, detail={"message": "User not found"})

    db.auditlogs.insert_one(
        {
            "actor": admin["_id"],
            "action": "ROLE_CHANGED",
            "target": user_id,
            "meta": {"role": body.role},
            "createdAt": now,
            "updatedAt": now,
        }
    )
    return serialize_doc(user)


@router.patch("/users/{user_id}/status")
def update_status(
    user_id: str,
    body: StatusBody,
    admin=Depends(require_roles("admin")),
):
    oid = to_object_id(user_id)
    if oid is None:
        raise HTTPException(status_code=404, detail={"message": "User not found"})

    db = get_db()
    now = utc_now()
    user = db.users.find_one_and_update(
        {"_id": oid},
        {"$set": {"active": bool(body.active), "updatedAt": now}},
        projection={"passwordHash": 0},
        return_document=True,
    )
    if not user:
        raise HTTPException(status_code=404, detail={"message": "User not found"})

    db.auditlogs.insert_one(
        {
            "actor": admin["_id"],
            "action": "STATUS_CHANGED",
            "target": user_id,
            "meta": {"active": bool(body.active)},
            "createdAt": now,
            "updatedAt": now,
        }
    )
    return serialize_doc(user)


@router.get("/audit")
def list_audit(_admin=Depends(require_roles("admin"))):
    db = get_db()
    rows = list(db.auditlogs.find().sort("createdAt", -1).limit(200))
    actor_ids = {r["actor"] for r in rows if r.get("actor")}
    actors = {}
    if actor_ids:
        for u in db.users.find(
            {"_id": {"$in": list(actor_ids)}}, {"name": 1, "email": 1, "role": 1}
        ):
            actors[u["_id"]] = serialize_doc(u)
    for row in rows:
        if row.get("actor") in actors:
            row["actor"] = actors[row["actor"]]
    return [serialize_doc(r) for r in rows]


@router.get("/dashboard")
def dashboard(_admin=Depends(require_roles("admin"))):
    db = get_db()
    users_count = db.users.count_documents({})
    predictions_count = db.predictions.count_documents({})
    health = get_health()
    try:
        info = get_model_info()
    except Exception as exc:
        info = {"error": str(exc)}
    return {
        "usersCount": users_count,
        "predictionsCount": predictions_count,
        "status": health.get("status", "ok"),
        "ml": health,
        "model": info,
    }


@router.post("/seed", status_code=status.HTTP_201_CREATED)
def seed_admin(_admin=Depends(require_roles("admin"))):
    email = ADMIN_EMAIL.strip().lower()
    password = ADMIN_PASSWORD
    if not email or not password:
        raise HTTPException(
            status_code=400,
            detail={"message": "Set ADMIN_EMAIL and ADMIN_PASSWORD"},
        )
    db = get_db()
    if db.users.find_one({"email": email}, {"_id": 1}):
        raise HTTPException(status_code=409, detail={"message": "Admin exists"})
    now = utc_now()
    doc = {
        "name": "System Admin",
        "email": email,
        "passwordHash": hash_password(password),
        "role": "admin",
        "active": True,
        "createdAt": now,
        "updatedAt": now,
    }
    res = db.users.insert_one(doc)
    return {"id": str(res.inserted_id), "email": email, "role": "admin"}
