# CyberShield Backend — Lightweight Production Dockerfile
# Includes: Flask + Gunicorn, PostgreSQL (psycopg), Tesseract OCR (eng/kan/hin),
# OpenCV, FFmpeg, Noto Indic fonts, and HarfBuzz/libraqm for Indic PDF shaping.
# Does NOT bundle multi-GB Whisper medium / NLLB-200 models (see Dockerfile.ml for full ML/GPU).

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CYBERSHIELD_ENV=production \
    FLASK_DEBUG=false \
    PORT=5000 \
    WEB_CONCURRENCY=1 \
    GUNICORN_THREADS=2 \
    OMP_THREAD_LIMIT=1 \
    OPENBLAS_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2

# System dependencies: Tesseract (EN/KN/HI), FFmpeg, OpenCV runtime, Indic fonts & HarfBuzz/raqm
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-kan \
    tesseract-ocr-hin \
    ffmpeg \
    libglib2.0-0 \
    libgl1 \
    libgomp1 \
    libharfbuzz0b \
    libfribidi0 \
    libraqm0 \
    fonts-noto-core \
    fonts-noto-ui-core \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY app ./app
COPY app.py config.py ./

# Run as unprivileged user
RUN useradd --create-home --shell /bin/bash cybershield && chown -R cybershield:cybershield /app
USER cybershield

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=10s --start-period=25s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/api/health" || exit 1

# Single worker with 2 threads fits Render Free (512 MB RAM / 0.1 CPU) and keeps
# memory:// rate limiting accurate. Set WEB_CONCURRENCY>=2 ONLY with shared Redis.
# Uses app:create_app() because Python resolves package app/ ahead of module app.py.
CMD ["sh", "-c", "exec gunicorn --workers ${WEB_CONCURRENCY:-1} --threads ${GUNICORN_THREADS:-2} --timeout 120 --graceful-timeout 30 --max-requests 300 --max-requests-jitter 30 --bind 0.0.0.0:${PORT:-5000} 'app:create_app()'"]
