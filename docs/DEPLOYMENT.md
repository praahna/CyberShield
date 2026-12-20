# Deployment Guide

Target Stack: **Vercel (Frontend)** + **Render (Backend)** + **PostgreSQL (Persistent Database)**.

> Do not deploy publicly or attach paid services without project owner approval.

## 1. Deploy Backend + PostgreSQL on Render

1. Push the repository to GitHub (`.env` and `*.db` are ignored via `.gitignore`).
2. In Render, choose **New → Blueprint** and select this repository. Render reads `render.yaml` to provision:
   - `cybershield-backend` (Python web service using `gunicorn`)
   - `cybershield-db` (managed PostgreSQL database)
3. Set environment variables on the Render service:
   - `ALLOWED_ORIGINS` = `https://<your-frontend>.vercel.app`
   - `SECRET_KEY` = auto-generated
   - `DATABASE_URL` = linked automatically from `cybershield-db`
   - `GEMINI_API_KEY` = optional
4. Gunicorn startup command:
   ```bash
   gunicorn --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT app:app
   ```
5. Verify health check at `https://<your-backend>.onrender.com/api/health`.

## 2. Deploy Frontend on Vercel

1. In Vercel, import the GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Build command: `npm run build` | Output directory: `dist`.
4. Add environment variable:
   - `VITE_API_BASE_URL` = `https://<your-backend>.onrender.com`
5. `frontend/vercel.json` automatically configures SPA fallback rewrites so routes like `/scan`, `/dashboard`, and `/emergency` work on refresh.
6. Update `ALLOWED_ORIGINS` on Render to match your live Vercel URL so CORS succeeds for desktop and mobile browsers.

## 3. Database Migrations in Production

Tables and initial educational content are initialized safely on startup. To run explicit Flask-Migrate workflows:
```bash
cd backend
export FLASK_APP=app:app
flask init-db
```
