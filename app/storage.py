"""Private Supabase Storage REST helper for uploaded medical reports.

When SUPABASE_URL and SUPABASE_SECRET_KEY are set in the environment, medical
reports are stored in a private Supabase Storage bucket instead of local disk.
No extra SDK dependency is required (uses Python's standard library).
"""

from __future__ import annotations

import logging
import os
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger("caredeskindia")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY", "").strip()
SUPABASE_STORAGE_BUCKET = (
    os.getenv("SUPABASE_STORAGE_BUCKET", "medical-reports").strip() or "medical-reports"
)
REQUEST_TIMEOUT_SECONDS = 30


def is_supabase_storage_enabled() -> bool:
    """Return True when Supabase Storage credentials are configured."""
    return bool(SUPABASE_URL and SUPABASE_SECRET_KEY)


def _object_url(object_name: str, *, authenticated: bool = False) -> str:
    safe_bucket = urllib.parse.quote(SUPABASE_STORAGE_BUCKET, safe="")
    safe_key = urllib.parse.quote(object_name.lstrip("/"), safe="")
    prefix = "authenticated/" if authenticated else ""
    return f"{SUPABASE_URL}/storage/v1/object/{prefix}{safe_bucket}/{safe_key}"


def _auth_headers(content_type: str | None = None) -> dict[str, str]:
    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
    }
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def upload_report_to_supabase(
    object_name: str,
    data: bytes,
    content_type: str,
) -> None:
    """Upload validated medical report bytes to the private Supabase bucket."""
    url = _object_url(object_name)
    req = urllib.request.Request(
        url=url,
        data=data,
        headers=_auth_headers(content_type),
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            if resp.status not in (200, 201):
                raise RuntimeError(f"Unexpected storage upload status: {resp.status}")
    except urllib.error.HTTPError as exc:
        body = exc.read(300).decode("utf-8", errors="ignore")
        logger.error("Supabase upload failed (HTTP %s): %s", exc.code, body)
        raise RuntimeError(f"Storage upload failed (HTTP {exc.code}).") from exc
    except urllib.error.URLError as exc:
        logger.error("Supabase upload connection error: %s", exc.reason)
        raise RuntimeError("Could not connect to storage service.") from exc


def download_report_from_supabase(object_name: str) -> bytes:
    """Download medical report bytes from the private Supabase bucket."""
    url = _object_url(object_name, authenticated=True)
    req = urllib.request.Request(
        url=url,
        headers=_auth_headers(),
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read(300).decode("utf-8", errors="ignore")
        if exc.code == 404 or (exc.code == 400 and "not found" in body.lower()):
            raise FileNotFoundError("Medical report not found in storage.") from exc
        logger.error("Supabase download failed (HTTP %s): %s", exc.code, body)
        raise RuntimeError(f"Storage download failed (HTTP {exc.code}).") from exc
    except urllib.error.URLError as exc:
        logger.error("Supabase download connection error: %s", exc.reason)
        raise RuntimeError("Could not connect to storage service.") from exc


def delete_report_from_supabase(object_name: str) -> None:
    """Best-effort delete of an orphaned object after a failed DB transaction."""
    url = _object_url(object_name)
    req = urllib.request.Request(
        url=url,
        headers=_auth_headers(),
        method="DELETE",
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS):
            return
    except Exception as exc:
        logger.warning("Failed to clean up orphaned storage object %s: %s", object_name, exc)
