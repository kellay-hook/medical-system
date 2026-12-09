from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TenantCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    contact: str = Field(default="", max_length=300)


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    contact: str
    status: str
    created_at: datetime


class LicenseIssue(BaseModel):
    tenant_id: str
    edition: str = "standard"
    seats: int = Field(default=1, ge=1, le=10000)
    expires_at: datetime
    features: dict[str, bool] = Field(default_factory=lambda: {"track_a": True, "track_b": False})
    hardware_fingerprint: str = Field(default="", max_length=200)


class LicenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    edition: str
    seats: int
    expires_at: datetime
    features: dict
    hardware_fingerprint: str
    revoked: bool
    envelope: dict
    created_at: datetime


class ReleaseCreate(BaseModel):
    version: str
    channel: str = "stable"
    manifest: dict = Field(default_factory=dict)


class ReleaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: str
    channel: str
    manifest: dict
    signature: str
    published_at: datetime | None
    created_at: datetime


class TelemetryIn(BaseModel):
    tenant_id: str
    event_type: str
    payload: dict = Field(default_factory=dict)