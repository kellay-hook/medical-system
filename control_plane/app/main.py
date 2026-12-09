from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db, init_db
from .models import License, Release, TelemetryEvent, Tenant
from .schemas import LicenseIssue, LicenseOut, ReleaseCreate, ReleaseOut, TelemetryIn, TenantCreate, TenantOut
from .security import get_public_key_b64, require_admin, sign_payload

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="MedAgent Control Plane", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/control/v1/health")
def health() -> dict:
    return {"status": "ok", "service": "control-plane", "public_key_b64": get_public_key_b64()}


@app.get("/control/v1/public-key")
def public_key() -> dict:
    return {"public_key_b64": get_public_key_b64(), "format": "raw-ed25519-base64"}


@app.post("/control/v1/tenants", response_model=TenantOut, status_code=status.HTTP_201_CREATED)
def create_tenant(payload: TenantCreate, _: None = Depends(require_admin), db: Session = Depends(get_db)) -> Tenant:
    tenant = Tenant(name=payload.name, contact=payload.contact)
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return tenant


@app.get("/control/v1/tenants", response_model=list[TenantOut])
def list_tenants(_: None = Depends(require_admin), db: Session = Depends(get_db)) -> list[Tenant]:
    return list(db.execute(select(Tenant).order_by(Tenant.created_at.desc())).scalars())


@app.post("/control/v1/licenses/issue", response_model=LicenseOut, status_code=status.HTTP_201_CREATED)
def issue_license(payload: LicenseIssue, _: None = Depends(require_admin), db: Session = Depends(get_db)) -> License:
    tenant = db.get(Tenant, payload.tenant_id)
    if tenant is None or tenant.status != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="tenant not found or inactive")
    expires_at = payload.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="expires_at must be in the future")
    license_id = __import__("uuid").uuid4().hex
    license_payload = {
        "license_id": license_id,
        "tenant_id": tenant.id,
        "tenant_name": tenant.name,
        "edition": payload.edition,
        "seats": payload.seats,
        "expires_at": expires_at.isoformat().replace("+00:00", "Z"),
        "features": payload.features,
        "hardware_fingerprint": payload.hardware_fingerprint,
        "issued_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "product": "MedAgent",
    }
    envelope = sign_payload(license_payload)
    license_row = License(
        id=license_id,
        tenant_id=tenant.id,
        edition=payload.edition,
        seats=payload.seats,
        expires_at=payload.expires_at,
        features=payload.features,
        hardware_fingerprint=payload.hardware_fingerprint,
        envelope=envelope,
    )
    db.add(license_row)
    db.commit()
    db.refresh(license_row)
    return license_row


@app.get("/control/v1/licenses/{license_id}", response_model=LicenseOut)
def get_license(license_id: str, _: None = Depends(require_admin), db: Session = Depends(get_db)) -> License:
    license_row = db.get(License, license_id)
    if license_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="license not found")
    return license_row


@app.post("/control/v1/licenses/{license_id}/revoke", response_model=LicenseOut)
def revoke_license(license_id: str, _: None = Depends(require_admin), db: Session = Depends(get_db)) -> License:
    license_row = db.get(License, license_id)
    if license_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="license not found")
    license_row.revoked = True
    db.commit()
    db.refresh(license_row)
    return license_row


@app.post("/control/v1/releases", response_model=ReleaseOut, status_code=status.HTTP_201_CREATED)
def create_release(payload: ReleaseCreate, _: None = Depends(require_admin), db: Session = Depends(get_db)) -> Release:
    manifest = {
        **payload.manifest,
        "version": payload.version,
        "channel": payload.channel,
        "published_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    envelope = sign_payload(manifest)
    release = Release(
        version=payload.version,
        channel=payload.channel,
        manifest=envelope["payload"],
        signature=envelope["signature"],
        published_at=datetime.utcnow(),
    )
    db.add(release)
    db.commit()
    db.refresh(release)
    return release


@app.get("/control/v1/releases", response_model=list[ReleaseOut])
def list_releases(_: None = Depends(require_admin), db: Session = Depends(get_db)) -> list[Release]:
    return list(db.execute(select(Release).order_by(Release.created_at.desc())).scalars())


@app.post("/control/v1/telemetry", status_code=status.HTTP_202_ACCEPTED)
def ingest_telemetry(payload: TelemetryIn, db: Session = Depends(get_db)) -> dict:
    # Contract: callers must not send PHI. Keep a compact operational record only.
    event = TelemetryEvent(tenant_id=payload.tenant_id, event_type=payload.event_type, payload=payload.payload)
    db.add(event)
    db.commit()
    return {"accepted": True, "event_id": event.id}