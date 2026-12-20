# CyberShield REST API Documentation

Base URL (local): `http://localhost:5000/api`

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Service status, DB connectivity, OCR/Audio/QR/Gemini capability flags |
| `POST` | `/scan` | Contextual analysis of messages/emails/reviewed OCR or audio text (`{ text, input_type? }`) |
| `POST` | `/url` | Static URL analysis without fetching (`{ url, input_type? }`) |
| `POST` | `/digital-arrest` | Dedicated Digital Arrest scam detector (`{ text }`) |
| `POST` | `/app-check` | Context-aware mobile app safety checker (`{ app_name, download_url, source, permissions[], description }`) |
| `POST` | `/screenshot` | Multipart image upload for Tesseract OCR (`file`, `languages`, `analyze?`) |
| `POST` | `/qr` | Multipart image upload for OpenCV QR decode (`file`) |
| `POST` | `/audio` | Multipart audio upload for Faster Whisper transcription (`file`, `language?`, `analyze?`) |
| `POST` | `/chatbot` | ShieldBot Q&A via Gemini API or 32-item local FAQ fallback (`{ message, language }`) |
| `GET` | `/quiz` | Fetch quiz questions (`?difficulty=all|beginner|intermediate|advanced&mode=practice|pre|post&limit=10`) |
| `POST` | `/quiz/result` | Save anonymous quiz score & return pre/post comparison if session code matches |
| `GET` | `/simulator` | Fetch fictional Scam Simulator scenarios (`?difficulty=...&category=...`) |
| `POST` | `/simulator/result` | Compute simulator percentage & badge |
| `GET` | `/awareness` | Search/filter 20 original educational articles (`?category=...&q=...`) |
| `GET` | `/statistics` | Anonymous aggregate stats (`?range=today|7d|30d|all&include_demo=false`) |
| `POST` | `/report/pdf` | Generate downloadable ReportLab PDF from assessment object |

## Standard Risk Assessment Response

```json
{
  "risk_score": 85,
  "risk_level": "High Risk",
  "suspected_category": "OTP / Credential Phishing",
  "indicators": [
    {
      "rule_id": "otp_disclosure_request",
      "title": "Request to Disclose OTP / Verification Code",
      "weight": 30,
      "severity": "high",
      "explanation": "Asking you to share an OTP...",
      "evidence": "Share your OTP"
    }
  ],
  "recommendations": ["Never share OTPs..."],
  "limitations": "This score is an indicative rule-based assessment...",
  "input_type": "message",
  "metadata": {}
}
```

## HTTP Status Codes

- `200 OK` / `201 Created`: Success
- `400 Bad Request`: Invalid/empty input (`risk_level: "Unable to Assess"`)
- `413 Payload Too Large`: Upload exceeds `MAX_UPLOAD_MB`
- `422 Unprocessable Entity`: Valid file uploaded, but unreadable OCR / no QR found / empty transcript
- `429 Too Many Requests`: Rate limit exceeded
- `503 Service Unavailable`: Optional dependency missing (`Tesseract` or `Faster Whisper`) or DB disconnected
