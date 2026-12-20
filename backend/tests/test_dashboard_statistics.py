"""Tests for CyberShield Statistics Dashboard v2 using an isolated in-memory test DB."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import TestConfig
from app import create_app
from app.extensions import db
from app.models import QuizResults, ScanStatistics


def test_all_seven_scanners_record_once_and_sum_matches():
    app = create_app(TestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()

        # 1. Message (scam)
        r1 = client.post("/api/scan", json={"text": "URGENT! Share your OTP immediately or account blocked.", "input_type": "message"})
        assert r1.status_code == 200
        # 1b. Message (educational — must go into normal_categories, NOT suspected scam!)
        r1b = client.post("/api/scan", json={"text": "Safety tip: Never share your OTP with anyone.", "input_type": "message"})
        assert r1b.status_code == 200
        # 2. URL
        r2 = client.post("/api/url", json={"url": "http://198.51.100.12/login.apk"})
        assert r2.status_code == 200
        # 3. Digital Arrest
        r3 = client.post("/api/digital-arrest", json={"text": "CBI officer says digital arrest, stay on video call, transfer money to safe account."})
        assert r3.status_code == 200
        # 4. App Safety
        r4 = client.post("/api/app-check", json={
            "app_name": "FakeInvite", "download_url": "http://example.xyz/invite.apk",
            "source": "whatsapp", "permissions": ["sms", "accessibility"], "description": "Disable Play Protect",
        })
        assert r4.status_code == 200
        # 5. Screenshot OCR (analysis step tagged 'screenshot')
        r5 = client.post("/api/scan", json={"text": "Pay refundable fee Rs 999 to confirm internship.", "input_type": "screenshot"})
        assert r5.status_code == 200
        # 6. QR Code (URL tagged 'qr')
        r6 = client.post("/api/url", json={"url": "https://www.example.com/menu", "input_type": "qr"})
        assert r6.status_code == 200
        # 7. Voice Scanner (dual transcript analysis tagged 'audio' -> counted ONCE!)
        r7 = client.post("/api/scan", json={
            "text": "Urgent share your OTP now", "translated_text": "तुरंत OTP बताएं", "input_type": "audio",
        })
        assert r7.status_code == 200

        # Invalid/empty input must NOT record any scan row
        r_bad = client.post("/api/scan", json={"text": "   "})
        assert r_bad.status_code == 400

        stats = client.get("/api/statistics?range=all&data_scope=real").get_json()
        totals = stats["totals"]
        charts = stats["charts"]

        # Exactly 8 valid scans recorded once each
        assert totals["total_scans"] == 8
        assert totals["total_scans"] == totals["high_risk"] + totals["medium_risk"] + totals["low_risk"]

        usage = charts["scanner_usage"]
        assert usage == {
            "message": 2,
            "url": 1,
            "digital_arrest": 1,
            "app": 1,
            "screenshot": 1,
            "qr": 1,
            "audio": 1,
        }

        # Suspected scam & normal/educational separated cleanly
        assert totals["suspected_scam_scans"] + totals["normal_or_educational_scans"] == totals["total_scans"]
        assert totals["normal_or_educational_scans"] >= 2
        for item in charts["categories"]:
            assert "no strong" not in item["label"].lower()
            assert "minimal static" not in item["label"].lower()
            assert "educational" not in item["label"].lower()


def test_campaign_and_demo_scope_separation_and_exports():
    app = create_app(TestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        db.session.add_all([
            ScanStatistics(input_type="message", scam_category="OTP / Credential Phishing", risk_score=80, risk_level="High Risk", is_demo=False, campaign="CAMP-A"),
            ScanStatistics(input_type="url", scam_category="Minimal Static Warning Signs", risk_score=5, risk_level="Low Risk", is_demo=False, campaign="CAMP-B"),
            ScanStatistics(input_type="app", scam_category="High-Risk Malicious App Indicators", risk_score=90, risk_level="High Risk", is_demo=True, campaign=None),
            QuizResults(anonymous_session_code="CS-1", assessment_type="pre", difficulty="all", score=12, total_questions=15, percentage=80.0, is_demo=False, campaign="CAMP-A"),
            QuizResults(anonymous_session_code="CS-1", assessment_type="post", difficulty="all", score=9, total_questions=15, percentage=60.0, is_demo=False, campaign="CAMP-A"),
            QuizResults(anonymous_session_code="CS-2", assessment_type="pre", difficulty="all", score=6, total_questions=15, percentage=40.0, is_demo=False, campaign="CAMP-A"),
            QuizResults(anonymous_session_code="CS-2", assessment_type="post", difficulty="all", score=12, total_questions=15, percentage=80.0, is_demo=False, campaign="CAMP-A"),
        ])
        db.session.commit()

        # Real excludes demo
        real = client.get("/api/statistics?data_scope=real").get_json()
        assert real["totals"]["total_scans"] == 2
        assert real["has_demo_data"] is True
        # Matched pairs: (-20.0 + +40.0) / 2 = +10.0 pp
        assert real["totals"]["paired_sessions_count"] == 2
        assert real["totals"]["average_awareness_improvement"] == 10.0
        assert real["campaigns"] == ["CAMP-A", "CAMP-B"]

        # Campaign filter
        camp_a = client.get("/api/statistics?data_scope=real&campaign=CAMP-A").get_json()
        assert camp_a["totals"]["total_scans"] == 1
        assert camp_a["totals"]["completed_quizzes"] == 4

        # Demo-only
        demo = client.get("/api/statistics?data_scope=demo").get_json()
        assert demo["totals"]["total_scans"] == 1

        # CSV Export
        csv_resp = client.get("/api/statistics/export/csv?range=all&data_scope=real")
        assert csv_resp.status_code == 200
        csv_text = csv_resp.data.decode("utf-8-sig")
        assert "CyberShield Anonymous Statistics Report" in csv_text
        assert "Total Scans,2" in csv_text
        assert "Average Awareness Improvement (pp),10.0" in csv_text

        # PDF Export (EN, KN, HI)
        for lang in ("en", "kn", "hi"):
            pdf_resp = client.get(f"/api/statistics/export/pdf?range=all&data_scope=real&lang={lang}")
            assert pdf_resp.status_code == 200
            assert pdf_resp.data.startswith(b"%PDF")
