# CyberShield — Think Before You Click.

CyberShield is a multilingual, privacy-conscious cybersecurity awareness and scam risk-assessment web platform designed to help students, families, working professionals, and everyday internet users recognise phishing, digital arrest scams, fraudulent payment requests, and risky mobile applications — **without requiring login or registration**.

---

## Key Features

- **Seven Specialised Scanners (Scan Centre)**
  1. **Message Scanner** — Contextual risk analysis for SMS, email, and WhatsApp messages (supports negation handling, Indian currency formats, and multilingual scam indicators).
  2. **URL Scanner** — Strictly static link inspection (domain structure, lookalikes/Punycode, subdomains, embedded credentials, HTTP + executable downloads, shortener warnings). Submitted URLs are never visited or resolved.
  3. **Digital Arrest Detector** — Detects authority impersonation, intimidation, video-call arrest threats, and coerced transfers.
  4. **App Safety Checker** — Reviews user-declared app metadata, download source, and risky permission combinations.
  5. **Screenshot Scanner (OCR)** — Local Tesseract OCR extraction (English, Kannada, Hindi + Auto Detect) with OpenCV preprocessing, blur/blank rejection, and confidence reporting.
  6. **QR Code Scanner** — Camera or image upload decoding via OpenCV. Payment QR codes display an explicit *Payment Request — Verify Recipient* warning and never auto-open URLs.
  7. **Voice Scam Checker** — Local audio transcription (Faster Whisper) and optional offline translation (NLLB-200) across English, Kannada, and Hindi with reliability checks separating speech confidence from risk score.
- **ShieldBot Assistant** — Cybersecurity-focused assistant supporting English, Kannada, and Hindi with 32 offline FAQs by default and optional backend-only Google Gemini API integration for eligible adult-only testing.
- **Awareness Hub (Learn)** — 20 translated educational guides with search, category filters, estimated reading time, and audio narration.
- **Scam Simulator** — 15 realistic fictional chat scenarios across difficulty levels with feedback and scoring.
- **Cybersecurity Quiz & Certificates** — 3 separate question banks (**60 unique questions**: 30 Practice, 15 Pre-Awareness, 15 Post-Awareness), anonymous session-code comparison, session recovery, and downloadable **A4 landscape PDF/PNG completion certificates** (Private local-only or server-verified QR certificates with explicit consent and revocation support).
- **Statistics Dashboard** — Anonymous aggregate scan counts, risk distribution, IST (`Asia/Kolkata`) date/time standardisation (`DD/MM/YYYY`), matched pre/post awareness improvement, campaign/demo data separation, and PDF/CSV exports.
- **Emergency Help** — India's cybercrime helpline **1930**, emergency helpline **112**, official portal (`cybercrime.gov.in`), and step-by-step response checklists.
- **Accessibility** — Full **English, Kannada, and Hindi** UI parity, **Dark & Light themes**, **Family Safety Mode** (larger text & high contrast), reduced-motion support, and language-aware number-to-words text-to-speech.

---

## Technology Stack

- **Frontend:** React 18, Vite 6, TypeScript, Tailwind CSS 3, React Router 7, Axios, Framer Motion, React i18next, Chart.js / react-chartjs-2, Lucide React.
- **Backend:** Python 3.12/3.13, Flask, Flask-CORS, Flask-SQLAlchemy, Flask-Limiter, Flask-Migrate, Gunicorn, Pillow, OpenCV, Pytesseract, ReportLab, qrcode.
- **Optional Local ML / AI:** Faster Whisper (`medium`, CUDA `int8_float16` with CPU `int8` fallback), NLLB-200 CTranslate2 (`JustFrederik/nllb-200-distilled-600M-ct2-int8`), optional `google-genai` SDK (backend-only, disabled by default on public deployments).
- **Database:** SQLite (local development) and PostgreSQL (`psycopg`, production).
- **Deployment Targets:** Vercel (`frontend/vercel.json`) and Docker / Render (`backend/Dockerfile`, `backend/Dockerfile.ml`, `render.yaml`).

---

## Architecture Overview

```text
CyberShield-Personal/
├── backend/
│   ├── app/
│   │   ├── content/        # Seeded articles (20), simulator scenarios (15), quiz banks (60), FAQs (32) + EN/KN/HI i18n
│   │   ├── detection/      # Message, URL, Digital Arrest, App Safety & shared risk engine
│   │   ├── models/         # SQLAlchemy ORM models (aggregate stats, quizzes, attempts, certificates)
│   │   ├── routes/         # REST API blueprint (/api/*) + HttpOnly session recovery
│   │   ├── rules/          # Multilingual contextual patterns & weights
│   │   ├── services/       # OCR, QR, Whisper audio, NLLB translation, ShieldBot, PDF & QR certificates
│   │   └── utils/          # IST datetime formatting & upload validators (auto-deleted temp files)
│   ├── tests/              # Automated pytest suite (scanners, OCR, URL, voice, quiz, certs, prod config)
│   ├── Dockerfile          # Lightweight production image (OCR + QR + FFmpeg + Indic PDF shaping)
│   ├── Dockerfile.ml       # Optional GPU/ML image (Whisper medium + NLLB-200)
│   ├── config.py           # Environment-driven configuration & production startup guardrails
│   └── .env.example        # Sanitised backend environment template
├── frontend/
│   ├── src/
│   │   ├── components/     # Navbar, Footer, ShieldBot, RiskResultCard, CertificateSection, scanners, etc.
│   │   ├── data/           # Profile showcase configuration (personal edition)
│   │   ├── hooks/          # Centralised speech hook
│   │   ├── locales/        # EN, KN, HI translation bundles (100% key parity)
│   │   ├── pages/          # Lazy-loaded routes (Home, Scan, Learn, Simulator, Quiz, Dashboard, Emergency, About, Verify)
│   │   ├── services/       # Relative /api client & centralised TTS service
│   │   └── utils/          # Canvas certificate renderer, EN/KN/HI number-to-words, IST datetime
│   ├── vercel.json         # SPA rewrites & security headers (camera/mic self, noindex on /verify)
│   └── .env.example        # Sanitised frontend environment template
├── docs/                   # Additional API, database, installation & architecture docs
├── DEPLOYMENT.md           # Production deployment & PostgreSQL preparation guide
├── LOCAL_HTTPS_SETUP.md    # Optional mkcert local HTTPS guide for mobile testing
└── render.yaml             # Render Docker blueprint (no hardcoded secrets or domains)
```

---

## Local Installation & Running

### 1. Backend (Flask API)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Optional Voice & offline translation dependencies:
# pip install -r requirements-optional.txt
cp .env.example .env
python app.py
```
The backend binds strictly to `http://127.0.0.1:5000` by default in local development.

**System Dependencies (Optional Features):**
- **Tesseract OCR** with `eng`, `kan`, and `hin` language data (Screenshot Scanner).
- **FFmpeg** on `PATH` (non-WAV audio formats in Voice Scanner).

### 2. Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Leave `VITE_API_BASE_URL` unset locally so Vite proxies `/api` to `http://127.0.0.1:5000`.

### 3. Running Tests & Production Build
```bash
# Backend tests (isolated in-memory SQLite)
backend/.venv/Scripts/python.exe -m pytest backend/tests -q

# Frontend type-check & production build
npm --prefix frontend run lint
npm --prefix frontend run build
```

---

## Configuration

Copy `backend/.env.example` to `backend/.env` and never commit real credentials. Key variables:

- **Core:** `CYBERSHIELD_ENV` (`development` | `production`), `SECRET_KEY` (random >= 24 chars enforced in production), `DATABASE_URL` (PostgreSQL in production; SQLite when blank locally), `ALLOWED_ORIGINS` (exact HTTPS origins; wildcard `*` blocked in production).
- **Rate Limiting:** `WEB_CONCURRENCY` (`1` default with `memory://`), `RATELIMIT_STORAGE_URI` (use Redis when scaling `WEB_CONCURRENCY > 1`).
- **Certificates:** `PUBLIC_SITE_URL` (HTTPS frontend origin for QR verification; production refuses localhost fallbacks), `CERT_ADMIN_TOKEN` (authorises admin revocation).
- **AI Chatbot (Public Default):** `GEMINI_ENABLED=false` (32 offline FAQs). Optional `GEMINI_API_KEY` stays strictly backend-only.
- **Voice / Translation (Optional):** `WHISPER_MODEL`, `WHISPER_DEVICE`, `WHISPER_COMPUTE_TYPE`, `WHISPER_BEAM_SIZE`, `TRANSLATION_MODEL`, `TRANSLATION_ENABLED`.

See `DEPLOYMENT.md` for Render/Vercel/PostgreSQL notes and `LOCAL_HTTPS_SETUP.md` for optional local `mkcert` HTTPS mobile testing.

---

## Known Limitations

- **Educational risk assessment:** Highlighted warning signs cannot guarantee fraud detection, complete safety, or financial recovery. CyberShield is not affiliated with any government agency.
- **Static URL analysis:** Submitted links are never visited, resolved, or fetched, so shortened URLs cannot reveal their final destination statically.
- **App Safety Checker:** Evaluates user-provided metadata and permissions rather than performing binary APK antivirus scanning.
- **Voice & translation:** High-accuracy Whisper `medium` + NLLB-200 inference requires significant GPU VRAM (`>= 6 GB`) or RAM. Live noisy Kannada/Hindi transcription quality varies with audio clarity and accent.
- **Indic server-side PDF shaping:** Requires Linux `libraqm` / HarfBuzz + Noto Indic fonts (included in `backend/Dockerfile`). Browser-side Canvas PDF/PNG exports shape Kannada & Hindi natively on all operating systems.
- **Mobile Web Speech & Web Share:** Browser TTS quality depends on OS-installed voices (no unrelated-language substitution is performed). Native file sharing (`navigator.share({ files })`), live camera QR scanning, and live microphone recording require HTTPS (or `localhost`).

---

## Privacy Highlights

- Raw messages, URLs, screenshots, and audio recordings are not permanently stored. Uploaded media is handled in temporary files deleted immediately after processing.
- Dashboard metrics use anonymous aggregate counts only.
- Private certificates are generated entirely client-side without uploading recipient names.
- Verifiable certificates store only assessment metadata, score, issue date, status, and (only with explicit opt-in consent) the recipient's self-declared name. Public display consent can be withdrawn while the attempt session is active.

---

## Credits & Design

**Design & Development:** Praahna V
- GitHub: https://github.com/praahna
- LinkedIn: https://www.linkedin.com/in/v-praahna-505212444/

Built with open-source libraries and datasets including React, Vite, Tailwind CSS, Flask, SQLAlchemy, Chart.js, Framer Motion, Tesseract OCR, OpenCV, ReportLab, Faster Whisper, CTranslate2, and NLLB-200. All third-party packages remain subject to their respective open-source licences.
