from datetime import datetime, timezone
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import certifi
from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, MongoClient

from app.config import MONGODB_DB, MONGODB_URI

_client: Optional[MongoClient] = None
_db = None


def _resolve_db_name() -> str:
    if MONGODB_DB:
        return MONGODB_DB
    parsed = urlparse(MONGODB_URI)
    path = (parsed.path or "").strip("/")
    return path or "toxiccomment"


def connect_db():
    global _client, _db
    if _db is not None:
        return _db
    if not MONGODB_URI:
        raise RuntimeError(
            "MONGODB_URI is not configured. Set it in backend/.env to connect to MongoDB Atlas."
        )

    kwargs: Dict[str, Any] = {
        "serverSelectionTimeoutMS": 10000,
    }
    if MONGODB_URI.startswith("mongodb+srv://") or "tls=true" in MONGODB_URI.lower() or "ssl=true" in MONGODB_URI.lower():
        kwargs["tlsCAFile"] = certifi.where()

    _client = MongoClient(MONGODB_URI, **kwargs)
    _client.admin.command("ping")
    _db = _client[_resolve_db_name()]

    # Ensure indexes match existing schema expectations
    _db.users.create_index([("email", ASCENDING)], unique=True)
    _db.predictions.create_index([("user", ASCENDING), ("createdAt", DESCENDING)])
    _db.predictions.create_index([("reviewStatus", ASCENDING), ("createdAt", DESCENDING)])
    _db.auditlogs.create_index([("createdAt", DESCENDING)])
    return _db


def get_db():
    if _db is None:
        return connect_db()
    return _db


def close_db():
    global _client, _db
    if _client is not None:
        _client.close()
    _client = None
    _db = None


def db_health() -> Dict[str, Any]:
    try:
        db = get_db()
        db.command("ping")
        return {"connected": True, "database": db.name}
    except Exception as exc:
        return {"connected": False, "error": str(exc)}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_object_id(val: str) -> Optional[ObjectId]:
    try:
        return ObjectId(str(val))
    except Exception:
        return None


def serialize_value(val: Any) -> Any:
    if isinstance(val, ObjectId):
        return str(val)
    if isinstance(val, datetime):
        dt = val if val.tzinfo else val.replace(tzinfo=timezone.utc)
        return dt.isoformat().replace("+00:00", "Z")
    if isinstance(val, dict):
        return {k: serialize_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [serialize_value(v) for v in val]
    return val


def serialize_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if doc is None:
        return None
    return serialize_value(doc)
