# CyberShield Backend — Full ML / GPU Production Dockerfile (Optional)
# Preserves Faster Whisper medium (CUDA int8_float16, CPU int8 fallback) and offline
# NLLB-200 CTranslate2 translation (en <-> kn <-> hi) alongside Tesseract OCR, OpenCV & FFmpeg.
# Requires a GPU host with >= 6 GB VRAM (recommended) or high-RAM CPU host (>= 8 GB RAM).

FROM nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DEBIAN_FRONTEND=noninteractive \
    CYBERSHIELD_ENV=production \
    FLASK_DEBUG=false \
    PORT=5000 \
    WEB_CONCURRENCY=1 \
    WHISPER_MODEL=medium \
    WHISPER_DEVICE=cuda \
    WHISPER_COMPUTE_TYPE=int8_float16 \
    WHISPER_BEAM_SIZE=5 \
    TRANSLATION_MODEL=JustFrederik/nllb-200-distilled-600M-ct2-int8 \
    TRANSLATION_ENABLED=true \
    HF_HOME=/app/.cache/huggingface

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.12 \
    python3-pip \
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
    && rm -rf /var/lib/apt/lists/* \
    && ln -sf /usr/bin/python3.12 /usr/bin/python

WORKDIR /app

COPY requirements.txt requirements-optional.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt \
    && python -m pip install -r requirements-optional.txt

COPY app ./app
COPY app.py config.py ./
COPY migrations ./migrations

RUN useradd --create-home --shell /bin/bash cybershield \
    && mkdir -p /app/.cache/huggingface \
    && chown -R cybershield:cybershield /app
USER cybershield

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=10s --start-period=45s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/api/health" || exit 1

CMD ["sh", "-c", "gunicorn --workers ${WEB_CONCURRENCY:-1} --threads 4 --timeout 180 --bind 0.0.0.0:${PORT:-5000} app:app"]
