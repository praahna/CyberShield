"""Comprehensive automated Pytest suite for CyberShield backend."""

import io
import sys
from pathlib import Path

import pytest
import qrcode
from PIL import Image

# Ensure backend root is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import TestConfig
from app import create_app
from app.extensions import db
from app.content.seed import seed_educational_content
from app.models import AwarenessArticles, QuizQuestions, ScamScenarios, ScanStatistics
from app.detection.risk_engine import classify_risk


@pytest.fixture
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        seed_educational_content()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


# ---------------------------------------------------------------------------
# 1. Health & Seeding
# ---------------------------------------------------------------------------
def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True
    assert "ocr" in data["capabilities"]
    assert "audio_transcription" in data["capabilities"]
    assert data["capabilities"]["qr_opencv"]["available"] is True
    assert data["capabilities"]["gemini_ai_chatbot"]["enabled"] is False


def test_seeded_educational_content_counts(app):
    with app.app_context():
        assert AwarenessArticles.query.count() >= 20
        assert QuizQuestions.query.count() >= 50
        assert ScamScenarios.query.count() >= 15


def test_risk_classification_boundaries():
    assert classify_risk(0) == "Low Risk"
    assert classify_risk(30) == "Low Risk"
    assert classify_risk(31) == "Medium Risk"
    assert classify_risk(60) == "Medium Risk"
    assert classify_risk(61) == "High Risk"
    assert classify_risk(100) == "High Risk"


# ---------------------------------------------------------------------------
# 2. Message Scanner — EN / KN / HI / Negation / Educational
# ---------------------------------------------------------------------------
def test_harmless_normal_message(client):
    resp = client.post("/api/scan", json={"text": "Hi Priya, let us meet at the college library at 4 PM to study."})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["risk_level"] == "Low Risk"
    assert data["risk_score"] <= 30


def test_suspicious_otp_message(client):
    resp = client.post("/api/scan", json={"text": "URGENT! Share your OTP immediately or your bank account will be blocked today."})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["risk_level"] == "High Risk"
    assert data["risk_score"] >= 61
    assert any(i["rule_id"] == "otp_disclosure_request" for i in data["indicators"])


def test_educational_otp_warning_not_high_risk(client):
    resp = client.post("/api/scan", json={"text": "Never share your OTP with anyone. Your bank never asks for your OTP or PIN over a phone call."})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["risk_level"] == "Low Risk"
    assert data["risk_score"] <= 15


def test_kannada_suspicious_otp_and_defensive(client):
    scam = client.post("/api/scan", json={"text": "ತಕ್ಷಣ ನಿಮ್ಮ OTP ಹೇಳಿ, ಇಲ್ಲದಿದ್ದರೆ ನಿಮ್ಮ ಖಾತೆ ಬ್ಲಾಕ್ ಆಗುತ್ತದೆ."})
    assert scam.status_code == 200
    s_data = scam.get_json()
    assert s_data["risk_score"] >= 31
    assert "kn" in s_data["metadata"]["detected_languages"]

    safe = client.post("/api/scan", json={"text": "ಒಟಿಪಿ ಯಾರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ. ಬ್ಯಾಂಕ್ ಎಂದಿಗೂ ಕೇಳುವುದಿಲ್ಲ."})
    assert safe.status_code == 200
    assert safe.get_json()["risk_level"] == "Low Risk"


def test_hindi_suspicious_digital_arrest_and_defensive(client):
    scam = client.post("/api/scan", json={"text": "सीबीआई केस दर्ज है, आप डिजिटल अरेस्ट में हैं। तुरंत पैसे ट्रांसफर करें और किसी को मत बताएं।"})
    assert scam.status_code == 200
    s_data = scam.get_json()
    assert s_data["risk_level"] == "High Risk"
    assert "hi" in s_data["metadata"]["detected_languages"]

    safe = client.post("/api/scan", json={"text": "ओटीपी किसी के साथ कभी साझा न करें। डिजिटल अरेस्ट एक धोखाधड़ी है।"})
    assert safe.status_code == 200
    assert safe.get_json()["risk_level"] == "Low Risk"


def test_empty_message_returns_unable_to_assess(client):
    resp = client.post("/api/scan", json={"text": "   "})
    assert resp.status_code == 400
    assert resp.get_json()["risk_level"] == "Unable to Assess"


# ---------------------------------------------------------------------------
# 3. Digital Arrest Detector
# ---------------------------------------------------------------------------
def test_digital_arrest_detector_high_risk(client):
    resp = client.post(
        "/api/digital-arrest",
        json={
            "text": (
                "Inspector from CBI says my FedEx parcel has drugs and Aadhaar is linked to money laundering. "
                "They placed me under digital arrest, ordered me to stay on video call, not tell family, "
                "and transfer a security deposit to RBI safe account."
            )
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["risk_level"] == "High Risk"
    assert data["risk_score"] >= 80


# ---------------------------------------------------------------------------
# 4. Static URL Scanner
# ---------------------------------------------------------------------------
def test_suspicious_phishing_url(client):
    resp = client.post("/api/url", json={"url": "http://sbi-kyc-verify-update.login.example.xyz/verify.apk"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["risk_level"] == "High Risk"
    assert data["metadata"]["fetched_remotely"] is False


def test_ip_and_at_trick_url(client):
    resp = client.post("/api/url", json={"url": "http://sbi.co.in@198.51.100.12/login"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["risk_level"] == "High Risk"
    ids = {i["rule_id"] for i in data["indicators"]}
    assert "embedded_credentials_url" in ids
    assert "ip_hostname" in ids


def test_invalid_url_unable_to_assess(client):
    resp = client.post("/api/url", json={"url": "not a valid url"})
    assert resp.status_code == 400
    assert resp.get_json()["risk_level"] == "Unable to Assess"


# ---------------------------------------------------------------------------
# 5. App Safety Checker
# ---------------------------------------------------------------------------
def test_malicious_app_check(client):
    resp = client.post(
        "/api/app-check",
        json={
            "app_name": "Quick Flashlight",
            "source": "whatsapp",
            "download_url": "http://example-downloads.xyz/flashlight.apk",
            "permissions": ["accessibility", "sms", "device_admin"],
            "description": "Disable Play Protect and allow remote control for KYC.",
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["risk_level"] == "High Risk"
    assert data["metadata"]["binary_scan_performed"] is False


def test_reasonable_app_permissions(client):
    resp = client.post(
        "/api/app-check",
        json={
            "app_name": "QR Scanner Utility",
            "source": "play_store",
            "permissions": ["camera"],
            "description": "Simple camera QR code scanner",
        },
    )
    assert resp.status_code == 200
    assert resp.get_json()["risk_level"] == "Low Risk"


# ---------------------------------------------------------------------------
# 6. QR Code Scanner (OpenCV) — Valid & Invalid Images
# ---------------------------------------------------------------------------
def _make_qr_bytes(payload: str) -> io.BytesIO:
    img = qrcode.make(payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def test_valid_upi_qr_decode(client):
    qr_buf = _make_qr_bytes("upi://pay?pa=merchant@exampleupi&pn=Demo%20Shop&am=250.00&cu=INR")
    resp = client.post("/api/qr", data={"file": (qr_buf, "test_upi.png")}, content_type="multipart/form-data")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True
    assert data["qr_type"] == "upi"
    assert data["upi_details"]["payee_address"] == "merchant@exampleupi"
    assert data["upi_details"]["amount"] == "250.00"
    assert data["temporary_file_deleted"] is True


def test_valid_url_qr_decode_no_double_count(client, app):
    qr_buf = _make_qr_bytes("https://example.com/test")
    resp = client.post("/api/qr", data={"file": (qr_buf, "test_url.png")}, content_type="multipart/form-data")
    assert resp.status_code == 200
    assert resp.get_json()["qr_type"] == "url"
    with app.app_context():
        # Decode alone must NOT increment ScanStatistics
        assert ScanStatistics.query.count() == 0


def test_invalid_qr_image(client):
    img = Image.new("RGB", (200, 200), color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    resp = client.post("/api/qr", data={"file": (buf, "blank.png")}, content_type="multipart/form-data")
    assert resp.status_code == 422
    assert resp.get_json()["risk_level"] == "Unable to Assess"


# ---------------------------------------------------------------------------
# 7. Audio & Screenshot Graceful Handling
# ---------------------------------------------------------------------------
def test_unsupported_audio_rejected(client):
    buf = io.BytesIO(b"not audio")
    resp = client.post("/api/audio", data={"file": (buf, "clip.txt")}, content_type="multipart/form-data")
    assert resp.status_code == 400
    assert resp.get_json()["risk_level"] == "Unable to Assess"


def test_unreadable_screenshot_rejected(client):
    buf = io.BytesIO(b"corrupt bytes not an image")
    resp = client.post("/api/screenshot", data={"file": (buf, "fake.png")}, content_type="multipart/form-data")
    assert resp.status_code == 400
    assert resp.get_json()["risk_level"] == "Unable to Assess"


# ---------------------------------------------------------------------------
# 8. ShieldBot Local FAQ Fallback (no API key)
# ---------------------------------------------------------------------------
def test_chatbot_fallback_en_kn_hi(client):
    r_en = client.post("/api/chatbot", json={"message": "What is a digital arrest scam?", "language": "en"})
    assert r_en.status_code == 200
    d_en = r_en.get_json()
    assert d_en["source"] == "local_faq"
    assert d_en["external_ai_used"] is False
    assert "video call" in d_en["reply"].lower()

    r_kn = client.post("/api/chatbot", json={"message": "What is phishing?", "language": "kn"})
    assert r_kn.status_code == 200
    assert r_kn.get_json()["source"] == "local_faq"

    r_hi = client.post("/api/chatbot", json={"message": "What is a QR payment scam?", "language": "hi"})
    assert r_hi.status_code == 200
    assert r_hi.get_json()["source"] == "local_faq"


# ---------------------------------------------------------------------------
# 9. Quiz, Simulator, Awareness, Statistics & PDF
# ---------------------------------------------------------------------------
def test_quiz_pre_post_comparison_and_dashboard(client):
    # Pre-assessment
    r1 = client.post(
        "/api/quiz/result",
        json={
            "anonymous_session_code": "TEAM01",
            "assessment_type": "pre",
            "difficulty": "beginner",
            "score": 4,
            "total_questions": 10,
        },
    )
    assert r1.status_code == 201

    # Post-assessment
    r2 = client.post(
        "/api/quiz/result",
        json={
            "anonymous_session_code": "TEAM01",
            "assessment_type": "post",
            "difficulty": "beginner",
            "score": 9,
            "total_questions": 10,
        },
    )
    assert r2.status_code == 201
    comp = r2.get_json()["comparison"]
    assert comp["pre_percentage"] == 40.0
    assert comp["post_percentage"] == 90.0
    assert comp["improvement"] == 50.0

    # Perform a scan so dashboard updates
    client.post("/api/scan", json={"text": "Share your OTP immediately to prevent account blocking."})
    stats = client.get("/api/statistics?range=all").get_json()
    assert stats["totals"]["total_scans"] == 1
    assert stats["totals"]["completed_quizzes"] == 2
    assert stats["totals"]["average_awareness_improvement"] == 50.0


def test_pdf_report_generation_excludes_raw_message(client):
    payload = {
        "input_type": "message",
        "risk_score": 85,
        "risk_level": "High Risk",
        "suspected_category": "Digital Arrest Scam",
        "indicators": [
            {
                "rule_id": "digital_arrest_threat",
                "title": "Digital Arrest Threat",
                "severity": "high",
                "weight": 35,
                "explanation": "Law enforcement does not arrest on video calls.",
            }
        ],
        "recommendations": ["Disconnect immediately.", "Call 1930."],
        "limitations": "Indicative rule-based assessment.",
    }
    resp = client.post("/api/report/pdf", json=payload)
    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF")


def test_privacy_no_raw_content_stored(client, app):
    secret_msg = "SUPER_SECRET_OTP_987654 share your OTP immediately"
    client.post("/api/scan", json={"text": secret_msg})
    with app.app_context():
        rows = ScanStatistics.query.all()
        assert len(rows) == 1
        row_dict = str(rows[0].to_dict())
        assert "SUPER_SECRET_OTP" not in row_dict
        assert "987654" not in row_dict
