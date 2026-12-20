# Installation Guide

## Core Requirements (Already Installed in This Workspace)

- **Node.js** 18+ (tested on v24.24.0) & npm
- **Python** 3.11+ (tested on 3.13.17)
- **Git**

## Setup From Scratch

### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe app.py
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```

## Optional System Dependencies

### 1. Tesseract OCR (for automatic Screenshot text extraction)
- **Windows**: Download the installer from UB Mannheim Tesseract OCR (`https://github.com/UB-Mannheim/tesseract/wiki`). During setup, check **Additional script/language data** for **Kannada (`kan`)** and **Hindi (`hin`)**. Add `C:\Program Files\Tesseract-OCR` to `PATH` or set `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `backend/.env`.
- **Ubuntu / Debian**:
  ```bash
  sudo apt update
  sudo apt install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-kan tesseract-ocr-hin
  ```
- **Fallback**: When Tesseract is not installed, CyberShield honestly shows an unavailable notice and lets users paste/edit text directly in the Screenshot Scanner or Message Scanner.

### 2. FFmpeg & Faster Whisper (for local Voice Scam transcription)
- Install **FFmpeg** on PATH (Windows: `winget install Gyan.FFmpeg`, Ubuntu: `sudo apt install ffmpeg`).
- Install the optional Python package (note: check wheel support for your Python version; Python 3.11/3.12 recommended for `ctranslate2`):
  ```powershell
  backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-optional.txt
  ```
- **Fallback**: When unconfigured, users can still record/preview audio locally or paste the call transcript for risk assessment.

### 3. Gemini API Key (for ShieldBot external AI)
- Create a free API key in Google AI Studio.
- Add `GEMINI_API_KEY=your_key_here` inside `backend/.env` (**never** in `frontend/.env`).
- **Fallback**: Without an API key, ShieldBot answers using 32 reviewed local FAQs in English, Kannada, and Hindi.
