import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import FRONTEND_DIST_DIR
from app.db import close_db, connect_db, db_health
from app.ml_engine import get_health, load_artifacts
from app.routes.admin import router as admin_router
from app.routes.auth import router as auth_router
from app.routes.model_routes import router as model_router
from app.routes.predictions import router as predictions_router
from app.routes.research import router as research_router
from app.routes.review import router as review_router

_rate_buckets = defaultdict(deque)
RATE_LIMIT_MAX = 120
RATE_LIMIT_WINDOW = 60.0


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        connect_db()
        print("[LinguaShield] Connected to MongoDB Atlas")
    except Exception as exc:
        print(f"[LinguaShield] MongoDB Atlas connection warning: {exc}")
    load_artifacts()
    yield
    close_db()


app = FastAPI(
    title="LinguaShield AI Platform API",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = _rate_buckets[ip]
        while bucket and now - bucket[0] > RATE_LIMIT_WINDOW:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_MAX:
            return JSONResponse(
                status_code=429,
                content={"message": "Too many requests. Please slow down."},
            )
        bucket.append(now)
    return await call_next(request)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict):
        content = exc.detail
    else:
        content = {"message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content=content)


@app.get("/api/health")
def api_health():
    db = db_health()
    ml = get_health()
    return {
        "status": "ok" if db.get("connected") and ml.get("status") == "ok" else "degraded",
        "service": "python-fastapi",
        "database": db,
        "ml": ml,
    }


app.include_router(auth_router)
app.include_router(predictions_router)
app.include_router(research_router)
app.include_router(review_router)
app.include_router(model_router)
app.include_router(admin_router)


if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail={"message": "Endpoint not found"})
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        dist_root = FRONTEND_DIST_DIR.resolve()
        if full_path and str(candidate).startswith(str(dist_root)) and candidate.is_file():
            return FileResponse(str(candidate))
        index_file = FRONTEND_DIST_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail={"message": "Frontend build not found"})
