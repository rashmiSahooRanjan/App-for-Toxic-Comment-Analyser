from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.db import get_db, serialize_doc, to_object_id, utc_now
from app.ml_engine import predict_single_advanced
from app.security import get_current_user

router = APIRouter(prefix="/api/predictions", tags=["predictions"])


class PredictionBody(BaseModel):
    text: str = ""
    threshold: float = 0.5
    enableShield: bool = True
    domainProfile: str = "standard"
    parentText: Optional[str] = None
    includeExplainability: bool = True
    includeRewrite: bool = True


class AppealBody(BaseModel):
    reason: str = "Suspected misclassification"


@router.post("", status_code=status.HTTP_201_CREATED)
@router.post("/", status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_prediction(body: PredictionBody, current_user=Depends(get_current_user)):
    if not body.text or not body.text.strip():
        raise HTTPException(status_code=400, detail={"message": "Comment text is required"})

    if len(body.text) > 10000:
        raise HTTPException(
            status_code=400,
            detail={"message": "Comment text must be at most 10,000 characters"},
        )

    threshold = max(0.05, min(0.95, float(body.threshold)))
    result = predict_single_advanced(
        text=body.text,
        threshold=threshold,
        enable_shield=bool(body.enableShield),
        domain_profile=body.domainProfile or "standard",
        parent_text=body.parentText,
        include_explainability=bool(body.includeExplainability),
        include_rewrite=bool(body.includeRewrite),
    )

    review_status = "pending_review" if result.get("needsHumanReview") else "none"
    now = utc_now()
    doc = {
        **result,
        "user": current_user["_id"],
        "threshold": result.get("threshold", threshold),
        "baseThreshold": threshold,
        "reviewStatus": review_status,
        "source": "single",
        "createdAt": now,
        "updatedAt": now,
    }
    db = get_db()
    inserted = db.predictions.insert_one(doc)
    return {
        "id": str(inserted.inserted_id),
        "reviewStatus": review_status,
        **result,
    }


@router.get("/history")
def history(current_user=Depends(get_current_user)):
    db = get_db()
    rows = list(
        db.predictions.find({"user": current_user["_id"]})
        .sort("createdAt", -1)
        .limit(100)
    )
    return [serialize_doc(r) for r in rows]


@router.post("/{prediction_id}/appeal")
def appeal_prediction(
    prediction_id: str,
    body: Optional[AppealBody] = None,
    current_user=Depends(get_current_user),
):
    oid = to_object_id(prediction_id)
    if oid is None:
        raise HTTPException(status_code=404, detail={"message": "Prediction record not found"})

    db = get_db()
    prediction = db.predictions.find_one({"_id": oid, "user": current_user["_id"]})
    if not prediction:
        raise HTTPException(status_code=404, detail={"message": "Prediction record not found"})

    reason = ((body.reason if body else None) or "Suspected misclassification")[:500]
    now = utc_now()
    db.predictions.update_one(
        {"_id": oid},
        {
            "$set": {
                "reviewStatus": "appealed",
                "needsHumanReview": True,
                "appealReason": reason,
                "appealedAt": now,
                "updatedAt": now,
            }
        },
    )
    return serialize_doc(
        {
            "id": str(oid),
            "reviewStatus": "appealed",
            "appealReason": reason,
            "appealedAt": now,
        }
    )
