from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.models import HealthResponse
from backend.config import load_config, package_root
from backend.db import connect, db_path
from backend.grants.service import grant_report, list_grants
from backend.metrics.compute import dashboard_metrics, filter_options, geography_rows
from backend.narrative.summary import monthly_review_summary
from backend.risk.engine import load_thresholds
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="PBL Program Intelligence & Grant Reporting Assistant")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _db_ready() -> bool:
    path = db_path()
    if not path.exists():
        return False
    conn = connect()
    try:
        row = conn.execute("SELECT COUNT(*) AS n FROM school_response").fetchone()
        return bool(row and row["n"])
    except Exception:
        return False
    finally:
        conn.close()


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    cfg = load_config()
    return HealthResponse(
        status="ok",
        db_ready=_db_ready(),
        ai_enabled=bool(cfg["ai"]["enabled"]),
        thresholds_version=load_thresholds()["version"],
    )


@app.get("/api/filters")
def filters(district: str | None = None):
    _require_db()
    return filter_options(district)


@app.get("/api/dashboard")
def dashboard(
    month: str = Query(...),
    district: str | None = None,
    block: str | None = None,
    grade: str | None = None,
    subject: str | None = None,
):
    _require_db()
    return dashboard_metrics(month, district, block, grade, subject)


@app.get("/api/rankings")
def rankings(
    month: str = Query(...),
    district: str | None = None,
    grade: str | None = None,
    subject: str | None = None,
):
    _require_db()
    return geography_rows(month, district, grade, subject)


@app.get("/api/grants")
def grants():
    _require_db()
    return {"grants": list_grants(), "months": ["2025-07", "2025-08", "2025-09"]}


@app.get("/api/grants/{grant_id}/report")
def grant_report_endpoint(grant_id: str, month: str = Query(...)):
    _require_db()
    try:
        return grant_report(grant_id, month)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/monthly-summary")
def monthly_summary(
    month: str = Query(...),
    district: str | None = None,
    block: str | None = None,
    grade: str | None = None,
    subject: str | None = None,
    ai: bool | None = None,
):
    _require_db()
    return monthly_review_summary(month, district, block, grade, subject, ai_enabled=ai)


@app.get("/api/evidence/{record_id}/image")
def evidence_image(record_id: str):
    _require_db()
    conn = connect()
    try:
        row = conn.execute(
            "SELECT relative_path, file_name FROM evidence_media WHERE record_id = ?",
            (record_id,),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Evidence record not found")
    path = package_root() / load_config()["data"]["evidence_root"] / row["relative_path"]
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Image file missing: {row['file_name']}")
    return FileResponse(path)


def _require_db() -> None:
    if not _db_ready():
        raise HTTPException(status_code=503, detail="Database is empty. Run scripts/import_data.py first.")


frontend_dist = package_root() / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

if _FRONTEND_DIST.is_dir():
    assets_dir = _FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        if full_path.startswith("api") or full_path.startswith("api/"):
            from fastapi import HTTPException
            raise HTTPException(status_code=404)
        candidate = _FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html")