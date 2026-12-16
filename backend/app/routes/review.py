import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from app.db import get_db, serialize_doc, to_object_id, utc_now
from app.security import require_roles

router = APIRouter(prefix="/api/review", tags=["review"])

VALID_LABELS = {
    "toxic",
    "severe_toxic",
    "obscene",
    "threat",
    "insult",
    "identity_hate",
}
VALID_DECISIONS = {"verified_toxic", "false_positive", "false_negative"}


class ResolveReviewBody(BaseModel):
    decision: str
    correctedLabels: List[str] = []
    note: str = ""


@router.get("/queue")
def get_review_queue(
    status: str = "open",
    limit: int = 50,
    _user=Depends(require_roles("researcher", "admin")),
):
    max_rows = min(max(int(limit or 50), 1), 200)
    db = get_db()

    filt = {}
    if status == "open":
        filt = {
            "$or": [
                {"reviewStatus": {"$in": ["pending_review", "appealed"]}},
                {"needsHumanReview": True, "reviewStatus": "none"},
            ]
        }
    elif status == "appealed":
        filt = {"reviewStatus": "appealed"}
    elif status == "resolved":
        filt = {
            "reviewStatus": {
                "$in": ["verified_toxic", "false_positive", "false_negative"]
            }
        }

    items = list(
        db.predictions.find(filt)
        .sort([("appealedAt", -1), ("createdAt", -1)])
        .limit(max_rows)
    )

    user_ids = set()
    for item in items:
        if item.get("user"):
            user_ids.add(item["user"])
        if item.get("reviewedBy"):
            user_ids.add(item["reviewedBy"])

    users_by_id = {}
    if user_ids:
        for u in db.users.find(
            {"_id": {"$in": list(user_ids)}}, {"name": 1, "email": 1, "role": 1}
        ):
            users_by_id[u["_id"]] = serialize_doc(u)

    for item in items:
        if item.get("user") in users_by_id:
            item["user"] = users_by_id[item["user"]]
        if item.get("reviewedBy") in users_by_id:
            item["reviewedBy"] = users_by_id[item["reviewedBy"]]

    pending_count = db.predictions.count_documents(
        {
            "$or": [
                {"reviewStatus": "pending_review"},
                {"needsHumanReview": True, "reviewStatus": "none"},
            ]
        }
    )
    appealed_count = db.predictions.count_documents({"reviewStatus": "appealed"})
    verified_count = db.predictions.count_documents({"reviewStatus": "verified_toxic"})
    fp_count = db.predictions.count_documents({"reviewStatus": "false_positive"})
    fn_count = db.predictions.count_documents({"reviewStatus": "false_negative"})

    total_verified = verified_count + fp_count
    precision_estimate = (
        round((verified_count / total_verified) * 100) if total_verified else None
    )

    return {
        "items": [serialize_doc(item) for item in items],
        "summary": {
            "pendingCount": pending_count,
            "appealedCount": appealed_count,
            "verifiedCount": verified_count,
            "falsePositiveCount": fp_count,
            "falseNegativeCount": fn_count,
            "precisionEstimate": precision_estimate,
        },
    }


@router.patch("/{prediction_id}")
def resolve_review(
    prediction_id: str,
    body: ResolveReviewBody,
    current_user=Depends(require_roles("researcher", "admin")),
):
    if body.decision not in VALID_DECISIONS:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Decision must be verified_toxic, false_positive, or false_negative"
            },
        )

    oid = to_object_id(prediction_id)
    if oid is None:
        raise HTTPException(status_code=404, detail={"message": "Prediction record not found"})

    db = get_db()
    prediction = db.predictions.find_one({"_id": oid})
    if not prediction:
        raise HTTPException(status_code=404, detail={"message": "Prediction record not found"})

    clean_labels = (
        []
        if body.decision == "false_positive"
        else [lbl for lbl in (body.correctedLabels or []) if lbl in VALID_LABELS]
    )
    now = utc_now()
    db.predictions.update_one(
        {"_id": oid},
        {
            "$set": {
                "reviewStatus": body.decision,
                "needsHumanReview": False,
                "correctedLabels": clean_labels,
                "reviewedBy": current_user["_id"],
                "reviewedAt": now,
                "reviewNote": (body.note or "")[:500],
                "updatedAt": now,
            }
        },
    )
    db.auditlogs.insert_one(
        {
            "actor": current_user["_id"],
            "action": "PREDICTION_REVIEWED",
            "target": str(oid),
            "meta": {
                "decision": body.decision,
                "correctedLabels": clean_labels,
                "language": prediction.get("language", "en"),
            },
            "createdAt": now,
            "updatedAt": now,
        }
    )
    updated = db.predictions.find_one({"_id": oid})
    return serialize_doc(updated)


@router.get("/export")
def export_training_dataset(
    format: str = "jsonl",
    _user=Depends(require_roles("researcher", "admin")),
):
    fmt = "csv" if format == "csv" else "jsonl"
    db = get_db()
    rows = list(
        db.predictions.find(
            {
                "reviewStatus": {
                    "$in": ["verified_toxic", "false_positive", "false_negative"]
                }
            }
        )
        .sort("reviewedAt", -1)
        .limit(5000)
    )

    records = []
    for row in rows:
        status_val = row.get("reviewStatus")
        final_labels = (
            []
            if status_val == "false_positive"
            else (row.get("correctedLabels") or row.get("labels") or [])
        )
        records.append(
            serialize_doc(
                {
                    "id": str(row["_id"]),
                    "text": row.get("text", ""),
                    "cleanedText": row.get("cleanedText", "") or "",
                    "language": row.get("language", "en") or "en",
                    "reviewStatus": status_val,
                    "isToxicGroundTruth": status_val != "false_positive",
                    "labels": final_labels,
                    "modelMaxScore": row.get("maxScore", 0) or 0,
                    "evasionDetected": bool(row.get("evasionDetected")),
                    "reviewedAt": row.get("reviewedAt"),
                }
            )
        )

    if fmt == "csv":
        def esc(val):
            return '"' + str(val if val is not None else "").replace('"', '""') + '"'

        header = ",".join(
            [
                "id",
                "text",
                "language",
                "reviewStatus",
                "isToxicGroundTruth",
                "labels",
                "modelMaxScore",
                "evasionDetected",
            ]
        )
        lines = [
            ",".join(
                [
                    esc(r["id"]),
                    esc(r["text"]),
                    esc(r["language"]),
                    esc(r["reviewStatus"]),
                    str(r["isToxicGroundTruth"]).lower(),
                    esc("|".join(r["labels"])),
                    str(r["modelMaxScore"]),
                    str(r["evasionDetected"]).lower(),
                ]
            )
            for r in records
        ]
        return Response(
            content="\n".join([header, *lines]),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": "attachment; filename=linguashield_active_learning_dataset.csv"
            },
        )

    return Response(
        content="\n".join(json.dumps(r) for r in records),
        media_type="application/x-ndjson; charset=utf-8",
        headers={
            "Content-Disposition": "attachment; filename=linguashield_active_learning_dataset.jsonl"
        },
    )
