# CyberShield Deployment Preparation Guide

This document describes how to deploy CyberShield safely without exposing secrets or mixing local development testing data with production statistics. **Do not commit `.env`, `.db`, or cached model files.**

---

## 1. Architecture Variants

| Variant | File | Includes | Recommended Host |
|---|---|---|---|
| **Frontend (Static SPA)** | `frontend/` (`vercel.json`) | React + Vite + lazy-loaded charts, scanners & Canvas certificate PDF/PNG | Vercel (Free/Hobby tier works) |
| **Backend — Lightweight** | `backend/Dockerfile` + `render.yaml` | Flask, Gunicorn, PostgreSQL (`psycopg`), Tesseract OCR (`eng`, `kan`, `hin`), OpenCV, FFmpeg, Noto Indic fonts, `libharfbuzz`/`libraqm` PDF shaping | Render / Railway / Fly.io (`>= 1 GB RAM`, CPU) |
| **Backend — Full ML / GPU** | `backend/Dockerfile.ml` | Everything above + Faster Whisper `medium` (CUDA `int8_float16`, CPU `int8` fallback) + offline NLLB-200 CTranslate2 translation (`en <-> kn <-> hi`) | GPU host (`>= 6 GB VRAM`, `>= 8–16 GB RAM`) |

> **Public AI Policy:** Keep `GEMINI_ENABLED=false` on public deployments so ShieldBot runs in offline 32-FAQ mode by default. Enable `GEMINI_ENABLED=true` with a free-tier `GEMINI_API_KEY` only for eligible adult-only testing.

---

## 2. Production Environment Variables

### Backend (`backend/.env` locally; host dashboard secrets in production)

| Variable | Required in Production | Description |
|---|---|---|
| `CYBERSHIELD_ENV` | Yes (`production`) | Activates strict startup security checks and blocks localhost QR fallbacks. |
| `SECRET_KEY` | Yes | Random string, minimum 24 characters (`python -c "import secrets; print(secrets.token_urlsafe(48))"`). Startup fails if missing, short, or set to a default/placeholder. |
| `DATABASE_URL` | Yes | Clean PostgreSQL connection string (`postgresql+psycopg://...`). |
| `ALLOWED_ORIGINS` | Yes | Exact comma-separated HTTPS frontend origins (wildcard `*` is blocked in production). |
| `PUBLIC_SITE_URL` | Yes (for QR certs) | Deployed HTTPS frontend origin with **no trailing slash**. If unset in production, verifiable certificate issuance returns `503` instead of generating broken localhost QR codes. |
| `CERT_ADMIN_TOKEN` | Yes (for revocation) | Secret bearer/header token authorizing `POST /api/certificates/<id>/revoke` (`python -c "import secrets; print(secrets.token_urlsafe(32))"`). |
| `WEB_CONCURRENCY` | Optional (default `1`) | Gunicorn worker count. Keep `1` when using `RATELIMIT_STORAGE_URI=memory://`. |
| `RATELIMIT_STORAGE_URI` | Required if `WEB_CONCURRENCY > 1` | Use `memory://` for single-worker hosts; set a shared Redis URI (`redis://...`) before scaling to multiple workers. |
| `FLASK_DEBUG` | Must be `false` | Production startup fails if `true`. |
| `GEMINI_ENABLED` | Keep `false` publicly | Set `true` only for eligible adult-only testing. |
| `GEMINI_API_KEY` | Only if Gemini enabled | Backend-only secret; never place in `frontend/`. |
| `WHISPER_MODEL` / `WHISPER_DEVICE` / `WHISPER_COMPUTE_TYPE` / `WHISPER_BEAM_SIZE` | Optional (`Dockerfile.ml`) | Defaults preserve `medium`, `cuda`, `int8_float16`, `beam_size=5` (automatic CPU `int8` fallback when CUDA is unavailable). |
| `TRANSLATION_MODEL` / `TRANSLATION_ENABLED` | Optional (`Dockerfile.ml`) | Defaults preserve `JustFrederik/nllb-200-distilled-600M-ct2-int8`. |

### Frontend (`frontend/.env.example`)

| Variable | Description |
|---|---|
| `VITE_API_BASE_URL` | Deployed HTTPS backend origin (no trailing slash). Leave empty locally for Vite's `/api` proxy. |
| `VITE_TEAM_VARIANT` | `team` (default, active) or `personal` (build-time switch; no public UI toggle). |

---

## 3. Clean Production PostgreSQL Database & Preserving Existing Certificates

1. **Keep `backend/cybershield.db` strictly for local development.** It currently holds development scans (`51`), quiz results (`7`), quiz attempts (`6`), and certificate (`1`). Do **not** upload it to Git or point production to it.
2. **Provision a clean production PostgreSQL database** and set `DATABASE_URL`. On first startup, `create_app()` runs `db.create_all()` and seeds only the static educational content:
   - `20` awareness articles
   - `60` quiz questions (30 Practice + 15 Pre + 15 Post)
   - `15` scam simulator scenarios
   - `0` scan statistics, `0` quiz results, `0` certificates (clean baseline for genuine community metrics!).
3. **Note on Render free PostgreSQL:** Free Render Postgres instances expire after 30 days. Use a persistent PostgreSQL tier for long-term statistics and verifiable certificates.
4. **Optional migration of existing SQLite certificates later:** If you ever choose to preserve a specific issued certificate in PostgreSQL, export **only** the matching rows from `quiz_attempts` and `certificates` using `sqlite3` `.dump` or a one-off parameterized Python copy script (never reset or mutate the source SQLite file), preserving `certificate_id`, `token_hash`, `issued_at`, `verified_score`, `total_questions`, `percentage`, `status`, and consent fields verbatim. Always keep a timestamped backup of `backend/cybershield.db` first.

---

## 4. Certificate Verification & Rendering

- **Browser-side (`Download PDF` / `Download PNG`):** Uses native high-resolution (`3508 × 2480 px`) HTML Canvas shaping. Private certificates never transmit recipient names to any server, and Kannada/Hindi conjuncts match the live preview pixel-for-pixel across all OSes.
- **Server-side (`GET /api/certificates/<id>/pdf?lang=en|kn|hi`):**
  - `en`: Pure vector ReportLab serif PDF (`X-Cert-Shaping: reportlab-vector`).
  - `kn` / `hi`: Inside `backend/Dockerfile` (`fonts-noto-core` + `libharfbuzz0b` + `libfribidi0` + `libraqm0`), Pillow shapes Indic conjuncts via HarfBuzz/raqm (`X-Cert-Shaping: harfbuzz-raqm`). On hosts without `libraqm` (such as default Windows builds), it falls back honestly to ReportLab basic glyph layout (`X-Cert-Shaping: reportlab-basic-fallback`).
- **Admin Revocation (never expose token publicly):**
  ```bash
  curl -X POST "https://YOUR-BACKEND/api/certificates/CS-2026-.../revoke" \
    -H "X-Admin-Token: $CERT_ADMIN_TOKEN"
  ```

---

## 5. TeamShowcase Variant Switch

- Keep `DEFAULT_VARIANT = 'team'` in `frontend/src/data/teamConfig.ts` (active default).
- Build personal variant later if ever desired by setting `VITE_TEAM_VARIANT=personal` at build time (zero public toggle).

---

## 6. Security Headers & Media Permissions (`frontend/vercel.json`)

`vercel.json` sets:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: camera=(self), microphone=(self), geolocation=(), payment=()` (preserves QR camera & Voice mic access strictly on CyberShield's own origin over HTTPS)
- `X-Robots-Tag: noindex, nofollow` on `/verify` and `/verify/*`
