"""FastAPI application entry point for CareDesk India Medical & Wellness Concierge."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import aiofiles
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine, get_db, is_sqlite
from app.models import PartnerHospital, PatientInquiry, ProcedureCost
from app.storage import (
    delete_report_from_supabase,
    download_report_from_supabase,
    is_supabase_storage_enabled,
    upload_report_to_supabase,
)
from app.schemas import (
    SPECIALTY_OPTIONS,
    VALID_STATUSES,
    DashboardStats,
    InquiryCreateResponse,
    InquiryFormData,
    InquiryOut,
    InquiryStatusUpdate,
    InquiryStatusUpdateResponse,
    PartnerHospitalOut,
    ProcedureCostOut,
)
from app.seed import seed_database

# ---------------------------------------------------------------------------
# Configuration & Constants
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"
UPLOAD_DIR = BASE_DIR / "uploads"

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
UPLOAD_CHUNK_SIZE = 1024 * 1024  # 1 MB

ALLOWED_UPLOAD_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}

ALLOWED_CONTENT_TYPES: set[str] = {
    "application/pdf",
    "image/jpeg",
    "image/jpg",
    "image/png",
    "application/octet-stream",  # fallback when browser sends generic type; verified by magic bytes
}

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "carevya-admin-2026")
SESSION_SECRET = os.getenv("SESSION_SECRET", "").strip()
SESSION_COOKIE_NAME = "cdi_admin_session"
SESSION_TTL_SECONDS = 12 * 3600  # 12 hours
WHATSAPP_NUMBER = os.getenv("WHATSAPP_NUMBER", "916361320183")
CONCIERGE_EMAIL = os.getenv("CONCIERGE_EMAIL", "concierge@caredeskindia.example")

SPECIALTY_ORDER: tuple[str, ...] = (
    "Orthopedics",
    "Dental",
    "IVF",
    "Cardiac",
    "Ayurveda",
)

LANGUAGE_OPTIONS: tuple[str, ...] = (
    "English",
    "Arabic",
    "French",
    "Russian",
    "Spanish",
    "Swahili",
    "Bengali",
    "Other",
)

logger = logging.getLogger("caredeskindia")
logging.basicConfig(level=logging.INFO)


# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------


def build_whatsapp_url(phone_number: str, message: str = "") -> str:
    """Create a sanitized wa.me deep link from a phone number string."""
    digits = re.sub(r"\D", "", phone_number or "")
    if not digits:
        return "#"
    if message:
        return f"https://wa.me/{digits}?text={quote(message)}"
    return f"https://wa.me/{digits}"


def format_usd(amount: int) -> str:
    """Format an integer USD amount with thousands separators."""
    return f"${amount:,.0f}"


def format_file_size(size_bytes: int | None) -> str:
    """Format byte size into a compact human-readable label."""
    if not size_bytes or size_bytes <= 0:
        return ""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.1f} MB"


def _sanitize_original_filename(filename: str) -> str:
    """Strip directory paths and unsafe characters from an uploaded filename."""
    basename = Path(filename.replace("\\", "/")).name
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "_", basename).strip(" .")
    if not cleaned:
        cleaned = "medical_report"
    return cleaned[:120]


def _matches_file_signature(ext: str, header: bytes) -> bool:
    """Verify basic magic bytes to prevent disguised non-document uploads."""
    if ext == ".pdf":
        return header.startswith(b"%PDF-")
    if ext in {".jpg", ".jpeg"}:
        return header.startswith(b"\xff\xd8\xff")
    if ext == ".png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    return False


async def _save_uploaded_report(
    upload: UploadFile,
) -> tuple[str, str, str, int]:
    """Validate and safely store an uploaded medical report (Supabase or local disk)."""
    original_raw = upload.filename or ""
    ext = Path(original_raw).suffix.lower()

    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Only PDF, JPG, and PNG medical reports are accepted.",
        )

    declared_type = (upload.content_type or "").lower().strip()
    if declared_type and declared_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file content type. Please upload a PDF, JPG, or PNG file.",
        )

    stored_filename = f"{uuid.uuid4().hex}{ext}"
    sanitized_name = _sanitize_original_filename(original_raw)
    canonical_mime = ALLOWED_UPLOAD_EXTENSIONS[ext]

    if is_supabase_storage_enabled():
        buffer = bytearray()
        total_bytes = 0
        header_checked = False
        try:
            while True:
                chunk = await upload.read(UPLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                if not header_checked:
                    if not _matches_file_signature(ext, chunk[:16]):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=(
                                "The uploaded file content does not match its extension. "
                                "Please upload a valid PDF, JPG, or PNG document."
                            ),
                        )
                    header_checked = True
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="File exceeds the 10 MB maximum size limit.",
                    )
                buffer.extend(chunk)
        finally:
            await upload.close()

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file appears to be empty.",
            )

        try:
            await asyncio.to_thread(
                upload_report_to_supabase, stored_filename, bytes(buffer), canonical_mime
            )
        except Exception as exc:
            logger.exception("Failed to upload medical report to Supabase: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not store the uploaded file in cloud storage. Please try again.",
            ) from exc

        return stored_filename, sanitized_name, canonical_mime, total_bytes

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    destination = (UPLOAD_DIR / stored_filename).resolve()

    if destination.parent != UPLOAD_DIR.resolve():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid upload path.",
        )

    total_bytes = 0
    header_checked = False
    try:
        async with aiofiles.open(destination, "wb") as out_file:
            while True:
                chunk = await upload.read(UPLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                if not header_checked:
                    if not _matches_file_signature(ext, chunk[:16]):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=(
                                "The uploaded file content does not match its extension. "
                                "Please upload a valid PDF, JPG, or PNG document."
                            ),
                        )
                    header_checked = True
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="File exceeds the 10 MB maximum size limit.",
                    )
                await out_file.write(chunk)
    except HTTPException:
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise
    except Exception as exc:
        if destination.exists():
            destination.unlink(missing_ok=True)
        logger.exception("Failed to save uploaded medical report: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not store the uploaded file. Please try again.",
        ) from exc
    finally:
        await upload.close()

    if total_bytes == 0:
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file appears to be empty.",
        )

    return stored_filename, sanitized_name, canonical_mime, total_bytes


def _session_signing_key() -> bytes:
    """Return HMAC key for signing admin session cookies."""
    if SESSION_SECRET:
        return hashlib.sha256(SESSION_SECRET.encode("utf-8")).digest()
    return hashlib.sha256(f"caredeskindia-session:{ADMIN_PASSWORD}".encode("utf-8")).digest()


def _is_https_request(request: Request) -> bool:
    """Detect HTTPS locally or behind a reverse proxy (Render / Nginx)."""
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    if forwarded_proto:
        return forwarded_proto.split(",")[0].strip().lower() == "https"
    return request.url.scheme == "https"


def _credentials_match(username: str, password: str) -> bool:
    """Constant-time check against configured admin credentials."""
    username_ok = secrets.compare_digest(
        username.encode("utf-8"), ADMIN_USERNAME.encode("utf-8")
    )
    password_ok = secrets.compare_digest(
        password.encode("utf-8"), ADMIN_PASSWORD.encode("utf-8")
    )
    return username_ok and password_ok


def create_session_token(username: str) -> str:
    """Create a signed, expiring session token using stdlib HMAC-SHA256."""
    payload = {"u": username, "exp": int(time.time()) + SESSION_TTL_SECONDS}
    encoded_payload = (
        base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        .rstrip(b"=")
        .decode("ascii")
    )
    signature = hmac.new(
        _session_signing_key(), encoded_payload.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return f"{encoded_payload}.{signature}"


def verify_session_token(token: str | None) -> str | None:
    """Validate a signed session cookie token and return the admin username if valid."""
    if not token or "." not in token:
        return None
    encoded_payload, _, provided_sig = token.partition(".")
    if not encoded_payload or not provided_sig:
        return None

    expected_sig = hmac.new(
        _session_signing_key(), encoded_payload.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        return None

    try:
        padding = "=" * (-len(encoded_payload) % 4)
        payload = json.loads(
            base64.urlsafe_b64decode(encoded_payload + padding).decode("utf-8")
        )
    except Exception:
        return None

    username = payload.get("u")
    exp = payload.get("exp")
    if not isinstance(username, str) or not isinstance(exp, int):
        return None
    if exp <= int(time.time()):
        return None
    if not secrets.compare_digest(
        username.encode("utf-8"), ADMIN_USERNAME.encode("utf-8")
    ):
        return None
    return username


def _parse_basic_auth_header(request: Request) -> tuple[str, str] | None:
    """Optional Basic Auth parser for API clients (curl/scripts) without browser popups."""
    auth_header = request.headers.get("authorization", "")
    if not auth_header.lower().startswith("basic "):
        return None
    try:
        decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
    except Exception:
        return None
    if ":" not in decoded:
        return None
    username, _, password = decoded.partition(":")
    return username, password


def get_authenticated_admin_optional(request: Request) -> str | None:
    """Return authenticated admin username from session cookie or Basic Auth header."""
    session_user = verify_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    if session_user:
        return session_user

    basic_creds = _parse_basic_auth_header(request)
    if basic_creds and _credentials_match(basic_creds[0], basic_creds[1]):
        return basic_creds[0]
    return None


def verify_admin(request: Request) -> str:
    """Require an authenticated admin session cookie or Basic Auth header."""
    admin_user = get_authenticated_admin_optional(request)
    if not admin_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in at /admin/login.",
        )
    return admin_user


def compute_dashboard_stats(inquiries: list[PatientInquiry]) -> DashboardStats:
    """Compute top-level KPI counts from the inquiry list."""
    counts = {status_name: 0 for status_name in VALID_STATUSES}
    for row in inquiries:
        if row.status in counts:
            counts[row.status] += 1
    active_patients = (
        counts["Quotes Sent"] + counts["VIL Issued"] + counts["Arrived"]
    )
    return DashboardStats(
        total=len(inquiries),
        new=counts["New"],
        quotes_sent=counts["Quotes Sent"],
        vil_issued=counts["VIL Issued"],
        arrived=counts["Arrived"],
        completed=counts["Completed"],
        active_patients=active_patients,
    )


def _format_validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    """Convert Pydantic ValidationError entries into concise frontend-friendly messages."""
    formatted: list[dict[str, str]] = []
    for err in exc.errors():
        loc = err.get("loc", ("form",))
        field = str(loc[-1]) if loc else "form"
        msg = err.get("msg", "Invalid value.")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        formatted.append({"field": field, "message": msg})
    return formatted


# ---------------------------------------------------------------------------
# App Lifecycle & Setup
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create upload dir, initialize database tables, and seed sample data on startup."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    logger.info("CareDesk India initialized (DB ready, seed checked, uploads dir ready).")
    yield


app = FastAPI(
    title="CareDesk India — Medical & Wellness Tourism Concierge",
    description=(
        "Non-medical international patient coordination platform for accredited "
        "hospitals in Bengaluru, India."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Register template helpers & globals
templates.env.globals["whatsapp_url"] = build_whatsapp_url
templates.env.globals["concierge_whatsapp"] = build_whatsapp_url(
    WHATSAPP_NUMBER,
    "Hello CareDesk India! I would like help comparing hospital quotes in Bengaluru.",
)
templates.env.globals["concierge_email"] = CONCIERGE_EMAIL
templates.env.globals["current_year"] = lambda: datetime.now(timezone.utc).year
templates.env.filters["usd"] = format_usd
templates.env.filters["filesize"] = format_file_size


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attach baseline HTTP security headers to all responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


# ---------------------------------------------------------------------------
# Public HTML Pages
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def landing_page(request: Request, db: Session = Depends(get_db)):
    """Render the public CareDesk India landing page."""
    procedures = list(
        db.scalars(
            select(ProcedureCost).order_by(
                ProcedureCost.display_order, ProcedureCost.id
            )
        ).all()
    )
    hospitals = list(
        db.scalars(
            select(PartnerHospital).order_by(
                PartnerHospital.display_order, PartnerHospital.id
            )
        ).all()
    )

    present_specialties = {proc.specialty for proc in procedures}
    specialties = [s for s in SPECIALTY_ORDER if s in present_specialties] + sorted(
        present_specialties - set(SPECIALTY_ORDER)
    )

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "active_page": "home",
            "procedures": procedures,
            "specialties": specialties,
            "hospitals": hospitals,
            "form_specialties": SPECIALTY_OPTIONS,
            "languages": LANGUAGE_OPTIONS,
        },
    )


@app.get("/visa-guide", response_class=HTMLResponse, include_in_schema=False)
def visa_guide_page(request: Request):
    """Render the India e-Medical & Medical Attendant Visa guide page."""
    return templates.TemplateResponse(
        request=request,
        name="visa_guide.html",
        context={"active_page": "visa_guide"},
    )


# ---------------------------------------------------------------------------
# Admin Auth, HTML Dashboard & Protected File Download
# ---------------------------------------------------------------------------


@app.get("/admin/login", response_class=HTMLResponse, include_in_schema=False)
def admin_login_page(request: Request, logged_out: int = 0):
    """Render the mobile-friendly admin login form."""
    if get_authenticated_admin_optional(request):
        return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(
        request=request,
        name="admin_login.html",
        context={
            "active_page": "admin",
            "error": None,
            "username": "",
            "logged_out": bool(logged_out),
        },
        headers={"Cache-Control": "no-store"},
    )


@app.post("/admin/login", response_class=HTMLResponse, include_in_schema=False)
def admin_login_submit(
    request: Request,
    username: str = Form(default=""),
    password: str = Form(default=""),
):
    """Verify credentials and set an HttpOnly signed session cookie."""
    cleaned_username = username.strip()
    if not _credentials_match(cleaned_username, password):
        return templates.TemplateResponse(
            request=request,
            name="admin_login.html",
            context={
                "active_page": "admin",
                "error": "Invalid username or password. Please try again.",
                "username": cleaned_username,
                "logged_out": False,
            },
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"Cache-Control": "no-store"},
        )

    token = create_session_token(cleaned_username)
    response = RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=_is_https_request(request),
        samesite="lax",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/admin/logout", include_in_schema=False)
def admin_logout(request: Request):
    """Clear the admin session cookie and return to the login page."""
    response = RedirectResponse(
        url="/admin/login?logged_out=1", status_code=status.HTTP_303_SEE_OTHER
    )
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=_is_https_request(request),
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/admin", response_class=HTMLResponse, include_in_schema=False)
def admin_dashboard(
    request: Request,
    db: Session = Depends(get_db),
):
    """Render the session-protected inquiry management dashboard."""
    admin_user = get_authenticated_admin_optional(request)
    if not admin_user:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)

    inquiries = list(
        db.scalars(
            select(PatientInquiry).order_by(
                desc(PatientInquiry.created_at), desc(PatientInquiry.id)
            )
        ).all()
    )
    stats = compute_dashboard_stats(inquiries)
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={
            "active_page": "admin",
            "admin_user": admin_user,
            "inquiries": inquiries,
            "stats": stats,
            "valid_statuses": VALID_STATUSES,
        },
        headers={"Cache-Control": "no-store"},
    )


@app.get(
    "/admin/inquiries/{inquiry_id}/report",
    include_in_schema=False,
)
def download_medical_report(
    inquiry_id: int,
    _admin_user: str = Depends(verify_admin),
    db: Session = Depends(get_db),
):
    """Serve an uploaded medical report securely to authenticated admins."""
    inquiry = db.get(PatientInquiry, inquiry_id)
    if not inquiry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient inquiry not found.",
        )
    if not inquiry.report_filename:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No medical report is attached to this inquiry.",
        )

    safe_name = Path(inquiry.report_filename).name
    download_label = inquiry.report_original_name or f"{inquiry.reference_id}{Path(safe_name).suffix}"

    if is_supabase_storage_enabled():
        try:
            file_bytes = download_report_from_supabase(safe_name)
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Uploaded report file could not be located in cloud storage.",
            ) from exc
        except Exception as exc:
            logger.exception("Failed to download medical report from Supabase: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to retrieve the medical report from storage right now.",
            ) from exc

        ascii_fallback = re.sub(r'[^A-Za-z0-9._\- ]+', "_", download_label) or "medical_report"
        disposition = (
            f'attachment; filename="{ascii_fallback}"; '
            f"filename*=UTF-8''{quote(download_label)}"
        )
        return Response(
            content=file_bytes,
            media_type=inquiry.report_content_type or "application/octet-stream",
            headers={
                "Content-Disposition": disposition,
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
            },
        )

    file_path = (UPLOAD_DIR / safe_name).resolve()
    if file_path.parent != UPLOAD_DIR.resolve() or not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded report file could not be located on the server.",
        )

    return FileResponse(
        path=str(file_path),
        media_type=inquiry.report_content_type or "application/octet-stream",
        filename=download_label,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


# ---------------------------------------------------------------------------
# JSON API Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/health", tags=["System"])
def health_check():
    """Simple liveness endpoint reporting active storage backends (no secrets)."""
    return {
        "status": "ok",
        "service": "caredeskindia",
        "db": "sqlite" if is_sqlite else "postgres",
        "storage": "supabase" if is_supabase_storage_enabled() else "local",
    }


@app.get("/api/procedures", response_model=list[ProcedureCostOut], tags=["Catalog"])
def list_procedures(
    specialty: str | None = Query(default=None, description="Optional specialty filter"),
    db: Session = Depends(get_db),
):
    """Return Bengaluru procedure cost comparisons, optionally filtered by specialty."""
    stmt = select(ProcedureCost).order_by(ProcedureCost.display_order, ProcedureCost.id)
    if specialty and specialty.lower() != "all":
        stmt = stmt.where(ProcedureCost.specialty.ilike(specialty.strip()))
    return list(db.scalars(stmt).all())


@app.get("/api/hospitals", response_model=list[PartnerHospitalOut], tags=["Catalog"])
def list_hospitals(db: Session = Depends(get_db)):
    """Return accredited Bengaluru partner hospital profiles."""
    return list(
        db.scalars(
            select(PartnerHospital).order_by(
                PartnerHospital.display_order, PartnerHospital.id
            )
        ).all()
    )


@app.post(
    "/api/inquiries",
    response_model=InquiryCreateResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Inquiries"],
)
async def create_inquiry(
    full_name: str = Form(...),
    email: str = Form(...),
    whatsapp_number: str = Form(...),
    home_country: str = Form(...),
    preferred_language: str = Form("English"),
    specialty: str = Form(...),
    condition_notes: str | None = Form(default=None),
    consent_accepted: bool = Form(default=False),
    medical_report: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    """Submit a patient quote inquiry with optional medical report upload."""
    try:
        form_data = InquiryFormData(
            full_name=full_name,
            email=email,
            whatsapp_number=whatsapp_number,
            home_country=home_country,
            preferred_language=preferred_language,
            specialty=specialty,
            condition_notes=condition_notes,
            consent_accepted=consent_accepted,
        )
    except ValidationError as exc:
        errors = _format_validation_errors(exc)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": errors[0]["message"] if errors else "Invalid inquiry submission.",
                "errors": errors,
            },
        )

    stored_filename: str | None = None
    original_name: str | None = None
    content_type: str | None = None
    size_bytes: int | None = None

    if medical_report is not None and medical_report.filename:
        (
            stored_filename,
            original_name,
            content_type,
            size_bytes,
        ) = await _save_uploaded_report(medical_report)
    elif medical_report is not None:
        await medical_report.close()

    year = datetime.now(timezone.utc).year
    temp_ref = f"TMP-{uuid.uuid4().hex[:16]}"

    inquiry = PatientInquiry(
        reference_id=temp_ref,
        full_name=form_data.full_name,
        email=form_data.email,
        whatsapp_number=form_data.whatsapp_number,
        home_country=form_data.home_country,
        preferred_language=form_data.preferred_language,
        specialty=form_data.specialty,
        condition_notes=form_data.condition_notes,
        report_filename=stored_filename,
        report_original_name=original_name,
        report_content_type=content_type,
        report_size_bytes=size_bytes,
        consent_accepted=True,
        status="New",
    )

    try:
        db.add(inquiry)
        db.flush()
        inquiry.reference_id = f"CRV-{year}-{inquiry.id:04d}"
        db.commit()
        db.refresh(inquiry)
    except Exception as exc:
        db.rollback()
        if stored_filename:
            if is_supabase_storage_enabled():
                delete_report_from_supabase(stored_filename)
            else:
                orphan = (UPLOAD_DIR / stored_filename).resolve()
                if orphan.parent == UPLOAD_DIR.resolve() and orphan.exists():
                    orphan.unlink(missing_ok=True)
        logger.exception("Failed to save patient inquiry: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save your inquiry right now. Please try again shortly.",
        ) from exc

    return InquiryCreateResponse(
        id=inquiry.id,
        reference_id=inquiry.reference_id,
        full_name=inquiry.full_name,
        specialty=inquiry.specialty,
        status=inquiry.status,
        has_report=bool(inquiry.report_filename),
        report_original_name=inquiry.report_original_name,
        created_at=inquiry.created_at,
        message=(
            "Thank you! Your inquiry has been received. A CareDesk India coordinator will "
            "reach out within 24–48 hours with transparent hospital options."
        ),
    )


@app.get("/api/inquiries", response_model=list[InquiryOut], tags=["Admin"])
def list_inquiries(
    _admin_user: str = Depends(verify_admin),
    db: Session = Depends(get_db),
):
    """Return all patient inquiries sorted newest first (admin auth required)."""
    return list(
        db.scalars(
            select(PatientInquiry).order_by(
                desc(PatientInquiry.created_at), desc(PatientInquiry.id)
            )
        ).all()
    )


@app.patch(
    "/api/inquiries/{inquiry_id}/status",
    response_model=InquiryStatusUpdateResponse,
    tags=["Admin"],
)
def update_inquiry_status(
    inquiry_id: int,
    payload: InquiryStatusUpdate,
    _admin_user: str = Depends(verify_admin),
    db: Session = Depends(get_db),
):
    """Update the coordination status of a patient inquiry (admin auth required)."""
    inquiry = db.get(PatientInquiry, inquiry_id)
    if not inquiry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient inquiry not found.",
        )

    inquiry.status = payload.status
    inquiry.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(inquiry)

    all_inquiries = list(db.scalars(select(PatientInquiry)).all())
    stats = compute_dashboard_stats(all_inquiries)

    return InquiryStatusUpdateResponse(
        inquiry=InquiryOut.model_validate(inquiry),
        stats=stats,
    )
