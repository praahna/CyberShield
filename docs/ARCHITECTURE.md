# CyberShield Architecture

## High-Level System Architecture

```mermaid
flowchart LR
    U["Community User (Desktop / Mobile)"] --> FE["React + Vite + TypeScript Frontend"]
    FE -->|"REST JSON / Multipart (/api/*)"| BE["Flask Backend API"]
    BE --> DET["Detection Engines (Message, URL, Digital Arrest, App)"]
    BE --> MED["Media Services (Tesseract OCR, OpenCV QR, Faster Whisper)"]
    BE --> RE["Centralized Risk Scoring Engine (0-100)"]
    BE --> PDF["ReportLab PDF Generator"]
    BE --> BOT["ShieldBot Service"]
    BOT -->|"Optional API Key"| GEM["Google Gemini API"]
    BOT -->|"Fallback (32 FAQs)"| FAQ["Local Knowledge Base"]
    BE --> DB[("SQLAlchemy ORM (SQLite / PostgreSQL)")]
```

## How Frontend and Backend Communicate

1. During local development, `vite.config.ts` proxies `/api/*` requests from `http://localhost:5173` to `http://localhost:5000`.
2. In production, the frontend reads `VITE_API_BASE_URL` (e.g., your Render backend URL) via Axios (`frontend/src/services/api.ts`). No localhost URLs are hardcoded in production code.
3. Scanners return structured JSON assessments (`risk_score`, `risk_level`, `suspected_category`, `indicators[]`, `recommendations[]`, `limitations`, `metadata`).
4. Media extraction endpoints (`/api/screenshot`, `/api/qr`, `/api/audio`) return extracted/decoded content **without** recording a scan statistic, allowing the user to inspect/edit before calling `/api/scan` or `/api/url` with `input_type` tagged appropriately — guaranteeing zero double-counting.

## Security & Privacy Layers

- **Zero raw-content persistence**: `ScanStatistics` stores only `input_type`, `scam_category`, `risk_score`, `risk_level`, `scan_date`, and `is_demo`.
- **Automatic temp file cleanup**: `temporary_upload()` context manager in `backend/app/utils/validators.py` unlinks uploaded images/audio immediately in `finally`.
- **Static URL inspection**: `url_scanner.py` uses Python `urllib.parse` and `ipaddress` only — never opens sockets or fetches URLs.
- **Rate limiting & upload limits**: Flask-Limiter + `MAX_CONTENT_LENGTH` (default 10 MB) + Pillow dimension validation (max 4096×4096).
- **Security headers**: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store`.
