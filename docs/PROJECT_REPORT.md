# CyberShield — Project Report

**Title:** Cyber Security Awareness Platform for Phishing, Digital Arrest Scams, and Malicious Applications  
**Project Type:** Engineering Community Project — Artificial Intelligence and Data Science

---

## 1. Project Abstract
CyberShield is a privacy-first, multilingual, responsive full-stack web application designed to help students, elderly citizens, working professionals, and beginners identify warning signs of online scams before taking risky actions. The platform provides contextual rule-based scanning for messages/emails (English, Kannada, Hindi), static URL inspection, a dedicated Digital Arrest detector, a context-aware App Safety Checker, Screenshot OCR integration (Tesseract), QR code decoding (OpenCV), optional Voice Scam transcription (Faster Whisper), an interactive Scam Simulator, a 54-question Quiz with pre/post awareness tracking, ShieldBot (Gemini API with 32 local FAQs fallback), a live anonymous Chart.js Dashboard, on-demand PDF reports, Family Safety Mode, and Indian Emergency Help resources (1930 and cybercrime.gov.in).

## 2. Problem Statement
Rapid growth in digital payments, messaging apps, and remote services has coincided with a sharp rise in social engineering crimes — particularly bank KYC phishing, QR/UPI scams, disguised malicious APK files, and "digital arrest" impersonation calls. Existing technical tools are often intimidating, English-only, login-gated, or fail to explain *why* a message is suspicious.

## 3. Objectives
- Provide free, login-free indicative risk assessment tools accessible on desktop and mobile devices.
- Explain detected warning signs in plain language with actionable preventive guidance.
- Support English, Kannada, and Hindi interfaces plus contextual detection rules.
- Protect user privacy by never storing raw submitted messages, URLs, screenshots, or audio recordings.
- Educate the community through interactive simulations, quizzes, awareness articles, and ShieldBot.
- Enable honest pre-awareness vs post-awareness comparison using anonymous session codes.

## 4. Existing System
Traditional approaches rely either on passive PDF advisories (low engagement, poor readability for elderly users) or black-box spam filters / antivirus apps (which often lack plain-language explanations, digital-arrest context, or regional-language support).

## 5. Proposed System
CyberShield combines transparent contextual detection engines, accessible multilingual UI, interactive learning (15 scenarios + 54 quiz questions + 20 articles), voice assistance (Web Speech API), Family Safety Mode, and live anonymous analytics in one unified deployable web application.

## 6. System Architecture

```mermaid
flowchart TD
    User["Community User"] --> UI["React + Vite + TypeScript UI"]
    UI --> API["Flask REST API (/api/*)"]
    API --> Msg["Message / Email Scanner"]
    API --> Url["Static URL Scanner"]
    API --> DA["Digital Arrest Detector"]
    API --> App["App Safety Checker"]
    API --> OCR["Tesseract OCR Service"]
    API --> QR["OpenCV QR Service"]
    API --> Aud["Faster Whisper Service"]
    Msg --> RE["Centralized Risk Scoring Engine"]
    Url --> RE
    DA --> RE
    App --> RE
    API --> Bot["ShieldBot (Gemini / Local FAQs)"]
    API --> PDF["ReportLab PDF Service"]
    API --> DB[("SQLAlchemy: SQLite / PostgreSQL")]
```

## 7. Technology Stack
- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS, React Router v7, Axios, Lucide React, Framer Motion, React i18next, Chart.js (`react-chartjs-2`).
- **Backend:** Python 3.13, Flask 3, Flask-CORS, Flask-SQLAlchemy, Flask-Migrate, Flask-Limiter, python-dotenv, Requests, Pillow, Pytesseract, OpenCV (`opencv-python-headless`), ReportLab, optional Faster Whisper, Gunicorn (production).
- **Database:** SQLite (local development) and PostgreSQL (`psycopg` compatible) for production.
- **Deployment Targets:** Vercel (frontend), Render (backend + managed PostgreSQL).

## 8. Hardware Requirements
- Development/Local Server: Any modern laptop/desktop with 4 GB+ RAM (8 GB+ recommended if running Faster Whisper locally) and 2 GB free disk space.
- End User: Any smartphone, tablet, or computer with a modern web browser (camera/microphone optional for QR/voice features).

## 9. Software Requirements
- Node.js 18+ and npm
- Python 3.11–3.13
- Git
- Optional: Tesseract OCR (`eng`, `kan`, `hin` data packs), FFmpeg, Faster Whisper

## 10. Module Descriptions
1. **Message & Email Scanner:** Unicode normalization, zero-width stripping, EN/KN/HI regex rules, negation handling, embedded static URL inspection.
2. **Static URL Scanner:** Parses protocol, host, subdomains, IP literals, Punycode, `@` credentials, shorteners, encoding, extensions, and brand keywords without making network requests.
3. **Digital Arrest Detector:** Evaluates combinations of fake Police/CBI/Customs impersonation, video-call detention, parcel/Aadhaar accusations, secrecy demands, and verification transfers.
4. **App Safety Checker:** Reviews distribution source, download URL, and 10 Android permissions relative to stated app purpose.
5. **Screenshot OCR Scanner:** Preprocesses images (grayscale, upscale, autocontrast, sharpen) via Pillow and calls Pytesseract; fails honestly when Tesseract is absent.
6. **QR Code Scanner:** Multi-pass OpenCV decoding (color, grayscale, Otsu threshold, multi-QR) with UPI payload inspection and camera lifecycle cleanup.
7. **Voice Scam Checker:** Browser `MediaRecorder` (60s cap) + file upload + optional Faster Whisper transcription + manual transcript fallback.
8. **ShieldBot:** Gemini API REST integration (backend-only key) with 32 reviewed local FAQs in EN/KN/HI.
9. **Awareness Hub, Simulator, Quiz, Family Mode, Dashboard, Emergency Help, PDF Reports:** Full educational and analytics lifecycle.

## 11. Database Design
Five normalized SQLAlchemy models: `ScanStatistics`, `QuizResults`, `AwarenessArticles`, `QuizQuestions`, and `ScamScenarios`. See `docs/DATABASE.md` for full schema and ER diagram.

## 12. API Documentation
All 16 REST endpoints are documented in `docs/API.md`.

## 13. Detection Algorithm
1. Normalize input (`NFKC` Unicode normalization, remove zero-width characters, collapse whitespace).
2. Detect present scripts (`en`, `kn`, `hi`).
3. Check whether the entire message matches defensive/educational advisory patterns (e.g., *"Never share your OTP"*).
4. Evaluate each weighted rule's regex patterns; if `respect_negation=True`, inspect a surrounding character window for EN/KN/HI negation markers.
5. For messages containing URLs, run `analyze_url()` statically on up to 5 links without fetching.
6. Compute contextual combination bonuses (e.g., government impersonation + urgent money transfer).

## 14. Risk Scoring Methodology
```text
raw_score = sum(unique_indicator_weights) + context_bonus
if educational_mitigation: raw_score = min(raw_score, 15)
final_score = clamp(round(raw_score), 0, 100)
```
Classification boundaries:
- **0–30:** Low Risk
- **31–60:** Medium Risk
- **61–100:** High Risk
- Invalid / empty / unreadable / unsupported inputs return **Unable to Assess** (`risk_score = null`).

## 15. Data Flow Diagram

```mermaid
flowchart LR
    In["User Input (Text / URL / Image / Audio)"] --> Val["Input Validator"]
    Val -->|"Invalid"| UA["Unable to Assess"]
    Val -->|"Valid Media"| Ext["Extract / Decode (Temp File)"]
    Ext --> Del["Delete Temp File Immediately"]
    Ext --> Rev["User Review / Edit"]
    Rev --> Eng["Detection Engine + Risk Scoring"]
    Val -->|"Valid Text / URL"| Eng
    Eng --> Stat["Save Anonymous Metadata Only"]
    Eng --> Out["Risk Result UI + Audio + PDF"]
```

## 16. Use Case Diagram

```mermaid
flowchart LR
    User(("Community Member"))
    Admin(("Project Team / Faculty"))
    User --> UC1["Scan Message / URL / App"]
    User --> UC2["Scan Screenshot / QR / Voice"]
    User --> UC3["Ask ShieldBot"]
    User --> UC4["Play Scam Simulator & Quiz"]
    User --> UC5["Enable Family Safety Mode"]
    User --> UC6["Download Privacy-Safe PDF"]
    User --> UC7["Access 1930 Emergency Help"]
    Admin --> UC8["View Live Dashboard Stats"]
    Admin --> UC9["Seed / Clear Demo Data (CLI)"]
```

## 17. ER Diagram
```mermaid
erDiagram
    SCAN_STATISTICS {
        int id PK
        string input_type
        string scam_category
        int risk_score
        string risk_level
        datetime scan_date
        bool is_demo
    }
    QUIZ_RESULTS {
        int id PK
        string anonymous_session_code
        string assessment_type
        string difficulty
        int score
        int total_questions
        float percentage
        datetime completed_date
        bool is_demo
    }
```

## 18. Implementation Procedure
Development followed 8 modular phases tracked in `TASKS.md`: (1) Project setup, design system, homepage; (2) Backend, DB, core scanners & risk engine; (3) OCR, QR & audio scanners; (4) Multilingual UI, Web Speech & Family Safety Mode; (5) ShieldBot, Hub, Simulator, Quiz & Emergency Help; (6) Dashboard & PDF Reports; (7) Automated testing & integration build; (8) Deployment configs & documentation.

## 19. Testing and Results
- **Automated Backend Tests (`pytest backend/tests -v`):** **24 passed / 0 failed** covering health endpoint, DB educational seed counts, risk boundaries, harmless vs phishing messages, educational OTP negation, Kannada & Hindi rules, Digital Arrest detector, static URL scanner (IP, `@` trick, brand impersonation, invalid URL), App Safety checker, real OpenCV QR decoding (UPI & URL), no-double-count verification, invalid QR/audio/image rejections, ShieldBot offline fallback, quiz pre/post improvement, PDF generation, and privacy check ensuring raw messages are not stored.
- **Frontend Production Build (`npm --prefix frontend run build`):** TypeScript check (`tsc -b`) and Vite production bundle succeeded cleanly (`dist/` generated with 0 errors).
- **Note:** No real-world community survey statistics, detection accuracy percentages, or field-study results are claimed because no human community study has been conducted yet.

## 20. Limitations
- Rule-based detection produces **indicative warning signs**, not verified fraud probabilities.
- Static URL analysis cannot confirm whether a website is genuinely safe or compromised.
- App Safety Checker does not perform binary APK reverse-engineering or antivirus scanning.
- Voice Scam Checker analyses transcribed words only; it does not detect AI deepfake audio waveforms.
- Screenshot OCR requires local Tesseract installation (`eng`, `kan`, `hin`); Faster Whisper requires optional installation + FFmpeg.
- Browser Web Speech voices depend on the user's device OS.

## 21. Future Enhancements
- Verified lightweight ML/NLP classifier trained on curated anonymized scam datasets alongside transparent rules.
- Full Kannada and Hindi translations of every article body, quiz question, and simulator scenario.
- Threat-intelligence API integration (with privacy hashing) for URL reputation checks.
- Progressive Web App (PWA) offline support and prerecorded regional audio guidance.
- Real community workshop evaluation measuring actual pre/post awareness improvements.

## 22. Community Impact Assessment
CyberShield is structured to measure community impact **honestly** during future outreach sessions via anonymous pre-awareness and post-awareness quiz session codes (e.g., `CS-CAMP-101`). No fabricated impact numbers are included in this report.

## 23. Conclusion
CyberShield delivers a cohesive, trustworthy, privacy-preserving, and accessible full-stack cybersecurity awareness platform suitable for community outreach and engineering project demonstration — backed by working code, automated tests, and honest documentation of capabilities and limitations.

## 24. References
- National Cyber Crime Reporting Portal (India): https://cybercrime.gov.in/
- National Cyber Financial Fraud Helpline (India): **1930**
- Indian Computer Emergency Response Team (CERT-In): https://www.cert-in.org.in/
- Cyber Swachhta Kendra: https://www.csk.gov.in/
- UIDAI Official Portal: https://uidai.gov.in/
- Flask Documentation: https://flask.palletsprojects.com/
- React & Vite Documentation: https://react.dev/ | https://vite.dev/
- OpenCV QRCodeDetector & Tesseract OCR Documentation
