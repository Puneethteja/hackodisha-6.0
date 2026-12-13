from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


def ensure_utc(dt: datetime | str | None) -> datetime | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        parsed = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def ttl_expiry(hours: int = 24, from_dt: datetime | None = None) -> datetime:
    base = from_dt or datetime.now(timezone.utc)
    return base + timedelta(hours=hours)


def sanitize_document(doc: dict[str, Any] | None, *, strip_ttl: bool = False) -> dict[str, Any] | None:
    if doc is None:
        return None
    cleaned = copy.deepcopy(doc)
    cleaned.pop("_id", None)
    if strip_ttl:
        cleaned.pop("expiresAt", None)
    return cleaned


class DocumentModel(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)


class UserDoc(DocumentModel):
    id: str
    username: str
    role: Literal["patient", "doctor", "staff", "admin"]
    passwordHash: str
    displayName: str | None = None
    active: bool = True
    createdAt: datetime
    updatedAt: datetime


class SessionDoc(DocumentModel):
    id: str
    patientId: str | None = None
    doctorId: str | None = None
    consent: dict[str, Any]
    status: Literal["created", "intake", "closed", "expired"] = "created"
    synthetic: bool = True
    failedAttempts: int = 0
    interpreterButton: bool = False
    createdAt: datetime
    updatedAt: datetime
    expiresAt: datetime
    lastSeq: int = 0


class PatientConsentDoc(DocumentModel):
    id: str
    sessionId: str
    granted: bool
    scope: str = "clinical-intake"
    grantedAt: datetime
    recordedBy: str | None = None
    expiresAt: datetime


class ClinicalSlotDoc(DocumentModel):
    id: str
    sessionId: str
    name: str
    value: Any
    source: Literal["sign", "tap"]
    confidence: float = Field(ge=0.0, le=1.0)
    confirmed: bool = False
    ts: str
    expiresAt: datetime | None = None


class ClinicalReportDoc(DocumentModel):
    id: str
    sessionId: str
    patientId: str | None = None
    confirmedClinicalSummary: dict[str, Any]
    unconfirmedInformation: list[dict[str, Any]]
    communicationProvenance: list[dict[str, Any]]
    emergencyFlags: dict[str, Any]
    pendingQuestions: list[str]
    reviewStatus: Literal["draft", "reviewed", "closed"] = "draft"
    reviewedBy: str | None = None
    reviewedAt: str | None = None
    timestamp: str
    disclaimer: str
    expiresAt: datetime | None = None


class CommunicationEventDoc(DocumentModel):
    sessionId: str
    seq: int = Field(ge=1)
    ts: str
    type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    expiresAt: datetime | None = None


class InstructionCardDoc(DocumentModel):
    id: str
    sessionId: str
    type: str
    params: dict[str, Any]
    sourceSpan: Any
    validated: bool
    validationReasons: list[str] = Field(default_factory=list)
    verify_manually: bool = True
    provider: str = "rules"
    doctorApproved: bool = False
    approvedBy: str | None = None
    approvedAt: datetime | None = None
    deliveryStatus: str = "draft"
    acknowledgementStatus: Literal["understood", "repeat"] | None = None
    acknowledgedAt: datetime | None = None
    createdAt: datetime
    expiresAt: datetime | None = None


class EmergencyAlertDoc(DocumentModel):
    id: str
    sessionId: str
    ruleId: str
    rulesetVersion: str
    level: Literal["red", "amber", "none"]
    triggerCondition: dict[str, Any] = Field(default_factory=dict)
    matchedInfo: dict[str, Any] = Field(default_factory=dict)
    status: Literal["open", "acknowledged", "resolved"] = "open"
    clinicianReviewed: bool = False
    createdAt: datetime
    acknowledgedAt: datetime | None = None
    acknowledgedBy: str | None = None
    auditHistory: list[dict[str, Any]] = Field(default_factory=list)
    expiresAt: datetime | None = None


class DoctorNoteDoc(DocumentModel):
    id: str
    sessionId: str
    authorId: str | None = None
    authorRole: str = "doctor"
    content: str
    createdAt: datetime
    updatedAt: datetime
    expiresAt: datetime | None = None


class AuditEventDoc(DocumentModel):
    id: str
    sessionId: str | None = None
    actorRole: str
    actorId: str | None = None
    action: str
    resourceType: str
    resourceId: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    ts: datetime
    expiresAt: datetime
