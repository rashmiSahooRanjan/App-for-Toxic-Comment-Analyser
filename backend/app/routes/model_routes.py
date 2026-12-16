from fastapi import APIRouter, Depends

from app.intelligence import DOMAIN_PROFILES
from app.ml_engine import get_health, get_model_info
from app.security import get_current_user

router = APIRouter(prefix="/api/model", tags=["model"])


@router.get("/health")
def model_health():
    return get_health()


@router.get("/info")
def model_info(_user=Depends(get_current_user)):
    return get_model_info()


@router.get("/profiles")
def domain_profiles(_user=Depends(get_current_user)):
    return DOMAIN_PROFILES
