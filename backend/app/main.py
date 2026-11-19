import logging
import time

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.redis_client import get_redis
from app.db.session import get_db
from app.routers import analytics, auth, bookings, catalog, payments, public, ws

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
)
logger = logging.getLogger("bookit.http")

app = FastAPI(title="BookIt API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - started) * 1000
    logger.info("%s %s -> %s in %.1fms", request.method, request.url.path, response.status_code, ms)
    return response


api = APIRouter(prefix="/api/v1")
for module in (auth, catalog, public, bookings, payments, analytics, ws):
    api.include_router(module.router)
app.include_router(api)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"database": "connected"}


@app.get("/health/redis")
def health_redis():
    try:
        get_redis().ping()
        return {"redis": "connected"}
    except Exception:
        return {"redis": "unavailable"}
