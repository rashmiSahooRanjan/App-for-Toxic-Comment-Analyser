import re
from collections import Counter
from datetime import timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.db import get_db, utc_now
from app.ml_engine import compare_pipelines, predict_many
from app.security import require_roles

router = APIRouter(prefix="/api/research", tags=["research"])

STOP_WORDS = {
    "about", "after", "again", "against", "also", "because", "been", "before",
    "being", "between", "could", "does", "doing", "during", "each", "from",
    "have", "having", "here", "into", "just", "more", "most", "other", "over",
    "same", "should", "some", "such", "than", "that", "their", "them", "then",
    "there", "these", "they", "this", "those", "through", "under", "very",
    "were", "what", "when", "where", "which", "while", "with", "would", "your",
    "and", "are", "but", "for", "not", "the", "you",
}


class BatchBody(BaseModel):
    texts: List[str]
    threshold: float = 0.5
    enableShield: bool = True
    domainProfile: str = "standard"


class CompareBody(BaseModel):
    texts: List[str]
    threshold: float = 0.5
    domainProfile: str = "standard"


@router.post("/batch")
def batch(
    body: BatchBody,
    current_user=Depends(require_roles("researcher", "admin")),
):
    if not body.texts or len(body.texts) > 500:
        raise HTTPException(status_code=400, detail={"message": "Provide 1–500 comments"})

    threshold = max(0.05, min(0.95, float(body.threshold)))
    results = predict_many(
        body.texts,
        threshold,
        enable_shield=bool(body.enableShield),
        domain_profile=body.domainProfile or "standard",
    )

    now = utc_now()
    docs = [
        {
            **r,
            "user": current_user["_id"],
            "threshold": r.get("threshold", threshold),
            "baseThreshold": threshold,
            "reviewStatus": "pending_review" if r.get("needsHumanReview") else "none",
            "source": "batch",
            "createdAt": now,
            "updatedAt": now,
        }
        for r in results
    ]
    if docs:
        get_db().predictions.insert_many(docs)

    return {"count": len(results), "results": results}


@router.post("/compare")
def compare(
    body: CompareBody,
    _user=Depends(require_roles("researcher", "admin")),
):
    if not body.texts or len(body.texts) > 100:
        raise HTTPException(
            status_code=400,
            detail={"message": "Provide 1–100 comments to compare"},
        )
    threshold = max(0.05, min(0.95, float(body.threshold)))
    return compare_pipelines(body.texts, threshold, body.domainProfile or "standard")


@router.get("/stats")
def stats(_user=Depends(require_roles("researcher", "admin"))):
    db = get_db()
    now = utc_now()
    since = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=6)

    labels = list(
        db.predictions.aggregate(
            [
                {"$unwind": "$labels"},
                {"$group": {"_id": "$labels", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
            ]
        )
    )
    totals = db.predictions.count_documents({})
    classification = list(
        db.predictions.aggregate(
            [{"$group": {"_id": "$isToxic", "count": {"$sum": 1}}}]
        )
    )
    active_users = db.predictions.distinct("user", {"user": {"$exists": True, "$ne": None}})

    daily_rows = list(
        db.predictions.aggregate(
            [
                {"$match": {"createdAt": {"$gte": since}}},
                {
                    "$group": {
                        "_id": {
                            "$dateToString": {
                                "format": "%Y-%m-%d",
                                "date": "$createdAt",
                                "timezone": "UTC",
                            }
                        },
                        "users": {"$addToSet": "$user"},
                        "toxic": {"$sum": {"$cond": ["$isToxic", 1, 0]}},
                        "nonToxic": {"$sum": {"$cond": ["$isToxic", 0, 1]}},
                    }
                },
            ]
        )
    )
    comments = list(
        db.predictions.find({}, {"text": 1, "_id": 0})
        .sort("createdAt", -1)
        .limit(5000)
    )
    language_rows = list(
        db.predictions.aggregate(
            [
                {
                    "$group": {
                        "_id": {"$ifNull": ["$language", "en"]},
                        "count": {"$sum": 1},
                        "toxic": {"$sum": {"$cond": ["$isToxic", 1, 0]}},
                    }
                },
                {"$sort": {"count": -1}},
                {"$limit": 12},
            ]
        )
    )
    evasion_count = db.predictions.count_documents({"evasionDetected": True})
    review_rows = list(
        db.predictions.aggregate(
            [
                {
                    "$group": {
                        "_id": {"$ifNull": ["$reviewStatus", "none"]},
                        "count": {"$sum": 1},
                    }
                }
            ]
        )
    )

    toxic = next((r["count"] for r in classification if r.get("_id") is True), 0)
    non_toxic = sum(r["count"] for r in classification if r.get("_id") is not True)

    daily_by_date = {row["_id"]: row for row in daily_rows}
    daily = []
    for idx in range(7):
        day = since + timedelta(days=idx)
        key = day.strftime("%Y-%m-%d")
        row = daily_by_date.get(key) or {}
        users_list = [u for u in row.get("users", []) if u is not None]
        daily.append(
            {
                "date": key,
                "users": len(users_list),
                "toxic": row.get("toxic", 0),
                "nonToxic": row.get("nonToxic", 0),
            }
        )

    word_counts: Counter = Counter()
    for item in comments:
        for word in re.findall(r"[a-z][a-z']{2,}", str(item.get("text", "")).lower()):
            if word not in STOP_WORDS:
                word_counts[word] += 1

    words = [
        {"text": text, "value": count}
        for text, count in sorted(
            word_counts.items(), key=lambda pair: (-pair[1], pair[0])
        )[:40]
    ]

    review_map = {r["_id"]: r["count"] for r in review_rows}
    verified_toxic = review_map.get("verified_toxic", 0)
    false_positives = review_map.get("false_positive", 0)
    false_negatives = review_map.get("false_negative", 0)
    pending_review = review_map.get("pending_review", 0) + review_map.get("appealed", 0)
    precision_base = verified_toxic + false_positives

    return {
        "totals": totals,
        "labels": labels,
        "dataset": {
            "total": totals,
            "toxic": toxic,
            "nonToxic": non_toxic,
            "uniqueUsers": len(active_users),
            "toxicPercent": round((toxic / totals) * 100) if totals else 0,
            "evasionCount": evasion_count,
        },
        "languages": [
            {
                "language": row["_id"],
                "count": row["count"],
                "toxic": row["toxic"],
            }
            for row in language_rows
        ],
        "reviewMetrics": {
            "pendingReview": pending_review,
            "verifiedToxic": verified_toxic,
            "falsePositives": false_positives,
            "falseNegatives": false_negatives,
            "precisionEstimate": (
                round((verified_toxic / precision_base) * 100)
                if precision_base
                else None
            ),
        },
        "daily": daily,
        "words": words,
        "wordSampleSize": len(comments),
    }
