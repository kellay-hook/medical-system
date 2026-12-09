from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__
from .config import get_settings
from .database import SessionLocal, init_db
from .license_service import effective_track_b
from .routers import (
    admin,
    auth,
    cases,
    data_platform,
    doctor_tools,
    followups,
    invitations,
    knowledge,
    ops,
    patient,
    patient_services,
)
from .runtime import get_runtime
from .schemas import HealthOut
from .seed import seed_all

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if settings.seed_on_startup:
        seed_all()
    yield
    runtime = get_runtime()
    close = getattr(runtime.store, "close", None)
    if callable(close):
        close()


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description="AI multi-agent clinical assistant with RBAC, audit, Qdrant RAG and controlled agent workflow.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_prefix = "/api/v1"
app.include_router(auth.router, prefix=api_prefix)
app.include_router(invitations.router, prefix=api_prefix)
app.include_router(patient.router, prefix=api_prefix)
app.include_router(cases.router, prefix=api_prefix)
app.include_router(knowledge.router, prefix=api_prefix)
app.include_router(admin.router, prefix=api_prefix)
app.include_router(patient_services.router, prefix=api_prefix)
app.include_router(doctor_tools.router, prefix=api_prefix)
app.include_router(followups.router, prefix=api_prefix)
app.include_router(followups.patient_router, prefix=api_prefix)
app.include_router(ops.router, prefix=api_prefix)
app.include_router(data_platform.router, prefix=api_prefix)


@app.get(f"{api_prefix}/health", response_model=HealthOut)
def health() -> HealthOut:
    db_status = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover
        db_status = f"error: {exc}"
    runtime = get_runtime()
    return HealthOut(
        status="ok" if db_status == "ok" else "degraded",
        version=__version__,
        database=db_status,
        qdrant=runtime.store.health(),
        llm_provider=runtime.llm.name,
        track_b_enabled=effective_track_b(),
    )


class SPAStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope):
        try:
            return await super().get_response(path, scope)
        except (StarletteHTTPException, HTTPException) as exc:
            if getattr(exc, "status_code", None) == 404:
                return await super().get_response("index.html", scope)
            raise


doctor_dist = Path(__file__).resolve().parents[2] / "web-doctor" / "dist"
patient_dist = Path(__file__).resolve().parents[2] / "web-patient" / "dist"
console_dist = Path(__file__).resolve().parents[2] / "web-console" / "dist"
if doctor_dist.exists():
    app.mount("/doctor", SPAStaticFiles(directory=str(doctor_dist), html=True), name="doctor")
if patient_dist.exists():
    app.mount("/patient", SPAStaticFiles(directory=str(patient_dist), html=True), name="patient")
if console_dist.exists():
    app.mount("/console", SPAStaticFiles(directory=str(console_dist), html=True), name="console")


@app.get("/")
def root():
    if doctor_dist.exists():
        return RedirectResponse(url="/doctor/")
    return RedirectResponse(url="/docs")