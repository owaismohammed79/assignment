from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    db_ready: bool
    ai_enabled: bool
    thresholds_version: str


class ErrorResponse(BaseModel):
    detail: str


JsonDict = dict[str, Any]
