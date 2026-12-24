"""SQLAlchemy ORM models for CareDesk India."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class PatientInquiry(Base):
    """Stores international patient quote inquiries and optional report metadata."""

    __tablename__ = "patient_inquiries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference_id: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    whatsapp_number: Mapped[str] = mapped_column(String(32), nullable=False)
    home_country: Mapped[str] = mapped_column(String(100), nullable=False)
    preferred_language: Mapped[str] = mapped_column(
        String(60), nullable=False, default="English"
    )
    specialty: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    condition_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Medical report metadata (actual file stored in uploads/ under UUID filename)
    report_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    report_original_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    report_content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    report_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    consent_accepted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="New", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )


class ProcedureCost(Base):
    """Indicative procedure cost comparison entries (Bengaluru vs. US/UK/UAE)."""

    __tablename__ = "procedure_costs"
    __table_args__ = (
        UniqueConstraint("specialty", "procedure_name", name="uq_specialty_procedure"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    specialty: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    procedure_name: Mapped[str] = mapped_column(String(180), nullable=False)
    bengaluru_cost_min_usd: Mapped[int] = mapped_column(Integer, nullable=False)
    bengaluru_cost_max_usd: Mapped[int] = mapped_column(Integer, nullable=False)
    us_cost_usd: Mapped[int] = mapped_column(Integer, nullable=False)
    uk_cost_usd: Mapped[int] = mapped_column(Integer, nullable=False)
    uae_cost_usd: Mapped[int] = mapped_column(Integer, nullable=False)
    hospital_stay_days: Mapped[str] = mapped_column(String(50), nullable=False)
    inclusions_note: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    @property
    def estimated_savings_pct(self) -> int:
        """Estimate typical percentage savings versus approximate US cost."""
        if self.us_cost_usd <= 0:
            return 0
        midpoint = (self.bengaluru_cost_min_usd + self.bengaluru_cost_max_usd) / 2
        savings = round(((self.us_cost_usd - midpoint) / self.us_cost_usd) * 100)
        return max(0, min(savings, 95))


class PartnerHospital(Base):
    """Accredited Bengaluru partner hospital profiles."""

    __tablename__ = "partner_hospitals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    area: Mapped[str] = mapped_column(String(120), nullable=False)
    accreditations: Mapped[str] = mapped_column(String(160), nullable=False)
    bed_capacity: Mapped[str] = mapped_column(String(50), nullable=False)
    specialties: Mapped[str] = mapped_column(String(350), nullable=False)
    international_desk: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    tagline: Mapped[str] = mapped_column(String(180), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    @property
    def accreditation_list(self) -> list[str]:
        """Return accreditations as a clean list of strings."""
        return [item.strip() for item in self.accreditations.split(",") if item.strip()]

    @property
    def specialty_list(self) -> list[str]:
        """Return specialties as a clean list of strings."""
        return [item.strip() for item in self.specialties.split(",") if item.strip()]
