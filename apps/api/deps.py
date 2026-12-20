from __future__ import annotations

from typing import cast

try:
    from fastapi import Request
except ModuleNotFoundError as exc:  # pragma: no cover
    raise ModuleNotFoundError(
        "FastAPI is not installed. Install Python deps (see pyproject.toml) to run the API."
    ) from exc

from lib.config import AppConfig
from lib.jobs import JobStore


def get_config(request: Request) -> AppConfig:
    cfg = getattr(request.app.state, "config", None)
    if cfg is None:
        raise RuntimeError("AppConfig is not initialized")
    return cast(AppConfig, cfg)


def get_job_store(request: Request) -> JobStore:
    store = getattr(request.app.state, "job_store", None)
    if store is None:
        raise RuntimeError("JobStore is not initialized")
    return cast(JobStore, store)
