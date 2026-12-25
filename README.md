# CareSuggest — Medical & Wellness Tourism Concierge (Bengaluru, India)

A lightweight, mobile-responsive full-stack web application built with **FastAPI**, **Jinja2 + Tailwind CSS (CDN)**, and **SQLite + SQLAlchemy**. It runs locally with zero external database setup — tables and sample Bengaluru procedure costs / partner hospitals are automatically created and seeded on first startup.

> **Disclaimer:** CareSuggest is a non-medical coordination platform placeholder. Partner hospital profiles and procedure costs are illustrative estimates for demonstration. Patients always pay hospitals directly.

---

## Project Structure

```text
carevya/
├── app/
│   ├── __init__.py
│   ├── main.py            # FastAPI app, lifespan seeding, routes & Basic Auth
│   ├── database.py        # SQLite engine & SQLAlchemy session setup
│   ├── models.py          # PatientInquiry, ProcedureCost, PartnerHospital models
│   ├── schemas.py         # Pydantic validation & response schemas
│   ├── seed.py            # Idempotent sample Bengaluru costs & hospitals
│   ├── static/
│   │   └── styles.css     # Minimal custom CSS complementing Tailwind CDN
│   └── templates/
│       ├── base.html      # Shared layout, navbar, footer & floating WhatsApp FAB
│       ├── index.html     # Public landing page, cost table & quote form
│       ├── visa_guide.html# India e-Medical / Regular / Attendant (MX) visa guide
│       └── admin.html     # Protected inquiry dashboard with status updates
├── uploads/               # Stored medical reports (UUID filenames, max 10 MB)
├── deploy/hostinger/      # systemd, Nginx & Hostinger VPS deployment guide
├── requirements.txt
├── .env.example
└── README.md
```

---

## Quick Start (Zero External Setup)

### Option A: Using `uv` (Recommended)

```bash
cd carevya
uv venv
# Activate virtual environment:
#   Windows PowerShell: .venv\Scripts\Activate.ps1
#   macOS / Linux:      source .venv/bin/activate
uv pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Option B: Using Standard Python `venv`

```bash
cd carevya
python -m venv .venv
# Activate virtual environment:
#   Windows PowerShell: .venv\Scripts\Activate.ps1
#   macOS / Linux:      source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open your browser at:
- **Public Landing Page:** http://127.0.0.1:8000/
- **Medical Visa Guide:** http://127.0.0.1:8000/visa-guide
- **Admin Dashboard:** http://127.0.0.1:8000/admin
- **Interactive API Docs (Swagger):** http://127.0.0.1:8000/docs

---

## Environment Configuration

The app works immediately with default values. To customize credentials or contact links, set environment variables in your shell before running `uvicorn` (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `ADMIN_USERNAME` | `admin` | Admin login username for `/admin` & admin APIs |
| `ADMIN_PASSWORD` | `carevya-admin-2026` | Admin login password (**change before deployment!**) |
| `SESSION_SECRET` | *(derived from `ADMIN_PASSWORD`)* | Optional secret key for signing `HttpOnly` admin session cookies |
| `WHATSAPP_NUMBER` | `916361320183` | Concierge WhatsApp number for `wa.me` button |
| `CONCIERGE_EMAIL` | `concierge@caresuggest.example` | Footer contact email placeholder |
| `DATABASE_URL` | `sqlite:///.../carevya.db` | Optional SQLAlchemy database URL override |

Example (Windows PowerShell):
```powershell
$env:ADMIN_USERNAME="coordinator"
$env:ADMIN_PASSWORD="YourStrongPasswordHere"
$env:WHATSAPP_NUMBER="919876543210"
uvicorn app.main:app --reload
```

Example (macOS / Linux):
```bash
export ADMIN_USERNAME=coordinator
export ADMIN_PASSWORD="YourStrongPasswordHere"
export WHATSAPP_NUMBER="919876543210"
uvicorn app.main:app --reload
```

---

## Key Features

- **Public Landing Page (`/`):** Hero with trust badges, interactive filterable & searchable Bengaluru procedure cost comparison table (Orthopedics, Dental, IVF, Cardiac, Ayurveda), 4-step workflow, accredited hospital showcase, floating WhatsApp placeholder button, and quote inquiry form with optional medical report upload and mandatory non-medical consent checkbox.
- **Medical Visa Guide (`/visa-guide`):** Clear comparison of e-Medical Visa (`e-MED`), Regular Medical Visa (`MED`), and Medical Attendant Visa (`MX` — up to 2 attendants), VIL timeline, interactive checklist persisted in browser `localStorage`, FAQ accordion, and reminders to verify rules on `https://indianvisaonline.gov.in/`.
- **Admin Dashboard (`/admin`):** Protected by a mobile-friendly `/admin/login` page using signed `HttpOnly` session cookies (plus optional Basic Auth fallback for `curl`/API scripts) and a Log out button. Lists inquiries newest-first with Reference ID (`CRV-YYYY-0001`), clickable `wa.me` WhatsApp links, protected report download endpoint (`/admin/inquiries/{id}/report`), live status dropdown (`PATCH /api/inquiries/{id}/status`), status filters, search, and auto-updating summary counters.

---

## API Endpoints

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Health check |
| `GET` | `/api/procedures` | Public | List procedure costs (`?specialty=Cardiac`) |
| `GET` | `/api/hospitals` | Public | List partner hospitals |
| `POST` | `/api/inquiries` | Public | Submit inquiry (`multipart/form-data`, optional PDF/JPG/PNG ≤ 10 MB) |
| `GET` | `/api/inquiries` | Admin cookie / Basic Auth | List all patient inquiries |
| `PATCH` | `/api/inquiries/{id}/status` | Admin cookie / Basic Auth | Update status (`New`, `Quotes Sent`, `VIL Issued`, `Arrived`, `Completed`) |
| `GET` | `/admin/inquiries/{id}/report` | Admin cookie / Basic Auth | Download uploaded medical report securely |

---

## Security Notes for Production

- Change `ADMIN_PASSWORD` immediately and serve behind HTTPS.
- Consider adding virus scanning, encrypted object storage, rate limiting, and CSRF/session authentication if deploying publicly.
- Uploaded files are strictly validated by extension (`.pdf`, `.jpg`, `.jpeg`, `.png`), MIME type, magic-byte file signature, and 10 MB max size, stored with UUID filenames, and served only to authenticated admins with `X-Content-Type-Options: nosniff`.

---

## Deploying to Hostinger VPS

Ready-to-use `systemd`, Nginx, environment template, and step-by-step Ubuntu deployment instructions for **CareSuggest** (using legacy `caredeskindia` filenames) are included in [`deploy/hostinger/`](deploy/hostinger/DEPLOY_HOSTINGER.md).
