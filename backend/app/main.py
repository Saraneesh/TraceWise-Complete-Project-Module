"""FastAPI application entrypoint for TraceWise."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import (
    routes_auth,
    routes_demo,
    routes_events,
    routes_incidents,
    routes_otel,
    routes_uploads,
    routes_workspaces,
)
from .config import settings
from .database import SessionLocal, init_db
from .watcher_manager import background_watch_loop


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        routes_uploads._ensure_default_workspace(db, 1)
    finally:
        db.close()
    stop_event = asyncio.Event()
    watcher_task = asyncio.create_task(background_watch_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        await watcher_task


app = FastAPI(
    title="TraceWise — AI Software Bug Root-Cause Assistant",
    version="7.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}


app.include_router(routes_auth.router, prefix=settings.api_prefix)
app.include_router(routes_uploads.router, prefix=settings.api_prefix)
app.include_router(routes_incidents.router, prefix=settings.api_prefix)
app.include_router(routes_events.router, prefix=settings.api_prefix)
app.include_router(routes_otel.router, prefix=settings.api_prefix)
app.include_router(routes_workspaces.router, prefix=settings.api_prefix)
app.include_router(routes_demo.router, prefix=settings.api_prefix)
