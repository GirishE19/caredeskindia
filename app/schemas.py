"""Pydantic validation schemas for CareDesk India API requests and responses."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

VALID_STATUSES: tuple[str, ...] = (
    "New",
    "Quotes Sent",
    "VIL Issued",
    "Arrived",
    "Completed",
)

InquiryStatusLiteral = Literal[
    "New",
    "Quotes Sent",
    "VIL Issued",
    "Arrived",
    "Completed",
]

SPECIALTY_OPTIONS: tuple[str, ...] = (
    "Orthopedics",
    "Dental",
    "IVF",
    "Cardiac",
    "Ayurveda",
    "Other / Multi-Specialty",
)

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^\+?[0-9][0-9\s\-().]{2,22}$")


class InquiryFormData(BaseModel):
    """Validates multipart form fields submitted on the public inquiry form."""

    full_name: str = Field(..., min_length=1, max_length=150)
    email: str = Field(..., min_length=3, max_length=255)
    whatsapp_number: str = Field(..., min_length=3, max_length=32)
    home_country: str = Field(..., min_length=2, max_length=100)
    preferred_language: str = Field(default="English", min_length=2, max_length=60)
    specialty: str = Field(..., min_length=2, max_length=100)
    condition_notes: str | None = Field(default=None, max_length=3000)
    consent_accepted: bool

    @field_validator(
        "full_name",
        "email",
        "whatsapp_number",
        "home_country",
        "preferred_language",
        "specialty",
        mode="before",
    )
    @classmethod
    def _strip_whitespace(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("condition_notes", mode="before")
    @classmethod
    def _normalize_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        normalized = value.lower()
        if not EMAIL_REGEX.match(normalized):
            raise ValueError("Please enter a valid email address.")
        return normalized

    @field_validator("whatsapp_number")
    @classmethod
    def _validate_whatsapp(cls, value: str) -> str:
        digits = re.sub(r"\D", "", value)
        if not PHONE_REGEX.match(value) or len(digits) < 3 or len(digits) > 15:
            raise ValueError(
                "Please enter a valid WhatsApp number (3 to 15 digits, including country code if available)."
            )
        return value

    @field_validator("consent_accepted")
    @classmethod
    def _validate_consent(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError(
                "You must accept the non-medical facilitator disclaimer before submitting."
            )
        return value


class InquiryCreateResponse(BaseModel):
    """Response payload returned after creating a new patient inquiry."""

    id: int
    reference_id: str
    full_name: str
    specialty: str
    status: str
    has_report: bool
    report_original_name: str | None = None
    created_at: datetime
    message: str


class InquiryStatusUpdate(BaseModel):
    """Request payload for PATCH /api/inquiries/{id}/status."""

    status: InquiryStatusLiteral


class DashboardStats(BaseModel):
    """Summary counters displayed at the top of the admin dashboard."""

    total: int
    new: int
    quotes_sent: int
    vil_issued: int
    arrived: int
    completed: int
    active_patients: int


class InquiryOut(BaseModel):
    """Serialized patient inquiry record for the admin dashboard and API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_id: str
    full_name: str
    email: str
    whatsapp_number: str
    home_country: str
    preferred_language: str
    specialty: str
    condition_notes: str | None
    report_original_name: str | None
    report_size_bytes: int | None
    status: str
    created_at: datetime
    updated_at: datetime


class InquiryStatusUpdateResponse(BaseModel):
    """Response payload returned after updating an inquiry status."""

    inquiry: InquiryOut
    stats: DashboardStats


class ProcedureCostOut(BaseModel):
    """Serialized procedure cost comparison row."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    specialty: str
    procedure_name: str
    bengaluru_cost_min_usd: int
    bengaluru_cost_max_usd: int
    us_cost_usd: int
    uk_cost_usd: int
    uae_cost_usd: int
    estimated_savings_pct: int
    hospital_stay_days: str
    inclusions_note: str


class PartnerHospitalOut(BaseModel):
    """Serialized partner hospital profile."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    area: str
    accreditations: str
    accreditation_list: list[str]
    bed_capacity: str
    specialties: str
    specialty_list: list[str]
    international_desk: bool
    tagline: str
    summary: str
