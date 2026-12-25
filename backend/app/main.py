"""iCARE FastAPI app: static frontend at /, JSON API, structured logging,
request-id middleware, metrics, error envelope {"error": {"code", "message"}}."""

from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings
from .routers import admin, beacons, directories, governance, health, impact, live, reference, usa
from .services.live import upstream_stats

logger = logging.getLogger("icare")
logging.basicConfig(level=logging.INFO, format="%(message)s")

# --- metrics counters (process lifetime) ---
metrics = {"requests_total": 0, "errors_total": 0}

app = FastAPI(title="iCARE API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_and_logging(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
    started = time.monotonic()
    metrics["requests_total"] += 1
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
    except Exception:
        status = 500
        metrics["errors_total"] += 1
        _log(request, status, started, request_id)
        raise
    if status >= 500:
        metrics["errors_total"] += 1
    response.headers["X-Request-Id"] = request_id
    _log(request, status, started, request_id)
    return response


def _log(request: Request, status: int, started: float, request_id: str) -> None:
    ms = round((time.monotonic() - started) * 1000, 1)
    level = "ERROR" if status >= 500 else "INFO"
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "level": level,
        "method": request.method,
        "path": request.url.path,
        "status": status,
        "ms": ms,
        "request_id": request_id,
    }
    logger.log(logging.ERROR if status >= 500 else logging.INFO, json.dumps(record))


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    code = "not_found" if exc.status_code == 404 else "http_error"
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": code, "message": str(exc.detail)}},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error", "message": "internal server error"}},
    )


app.include_router(health.router)
app.include_router(beacons.router)
app.include_router(directories.router)
app.include_router(reference.router)
app.include_router(impact.router)
app.include_router(live.router)
app.include_router(admin.router)
app.include_router(usa.router)
app.include_router(governance.router)


@app.get("/metrics")
def get_metrics():
    return {
        "requests_total": metrics["requests_total"],
        "errors_total": metrics["errors_total"],
        "live_upstream": upstream_stats,
    }


# --- static frontend (optional) ---
# Serve ~/workspace/i-care-full-app/frontend/ when present; if missing at
# runtime, root returns a JSON note, never a crash.
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


def _frontend_index() -> Path | None:
    index = FRONTEND_DIR / "index.html"
    return index if index.is_file() else None


if FRONTEND_DIR.is_dir() and _frontend_index() is not None:
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
else:

    @app.get("/")
    def root_note():
        return {
            "service": "icare-api",
            "version": "0.1.0",
            "note": "frontend not present; API is running (see /health, /docs)",
        }
