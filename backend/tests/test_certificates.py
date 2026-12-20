"""Comprehensive security, privacy, QR decoding & PDF tests for CyberShield Certificates."""

import base64
import re
import sys
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from app.content.seed import seed_educational_content
from app.extensions import db
from app.models import Certificates, QuizQuestions
from app.services.certificate_service import (
    generate_certificate_id,
    generate_certificate_pdf,
    generate_qr_png_bytes,
    is_valid_certificate_id,
)
from config import TestConfig


class CertTestConfig(TestConfig):
    PUBLIC_SITE_URL = "https://verify-test.example.com"
    CERT_ADMIN_TOKEN = "test-super-secret-admin-token"


@pytest.fixture
def cert_client():
    app = create_app(CertTestConfig)
    with app.app_context():
        db.create_all()
        seed_educational_content()
        yield app.test_client(), app
        db.session.remove()
        db.drop_all()


def _solve_quiz(questions, correct_count=None):
    """Build displayed-index answers map with exact desired number of correct answers."""
    answers = {}
    for idx, q in enumerate(questions):
        correct_idx = q["correct_answer"]
        if correct_count is None or idx < correct_count:
            answers[q["question_key"]] = correct_idx
        else:
            answers[q["question_key"]] = (correct_idx + 1) % len(q["options"])
    return answers


def test_certificate_id_entropy_and_format():
    ids = {generate_certificate_id(2026) for _ in range(50)}
    assert len(ids) == 50
    for cid in ids:
        assert is_valid_certificate_id(cid)
        assert re.fullmatch(r"CS-2026-[A-Z2-7]{26}", cid)
    assert not is_valid_certificate_id("CS-2026-1")
    assert not is_valid_certificate_id("../../etc/passwd")
    assert not is_valid_certificate_id("CS-2026-LOWERCASE0000000000000000")


def test_score_manipulation_rejected_and_server_grades_attempt(cert_client):
    client, _app = cert_client
    quiz = client.get("/api/quiz?mode=pre").get_json()
    token = quiz["attempt_token"]
    assert token and len(token) >= 32

    # Send ALL WRONG answers while maliciously claiming 15/15 (100%)
    wrong_answers = _solve_quiz(quiz["questions"], correct_count=0)
    res = client.post(
        "/api/quiz/result",
        json={
            "attempt_token": token,
            "answers": wrong_answers,
            "score": 15,
            "total_questions": 15,
            "anonymous_session_code": quiz["session_code"],
        },
    )
    assert res.status_code == 201
    body = res.get_json()
    assert body["verified_attempt"] is True
    assert body["result"]["score"] == 0
    assert body["result"]["percentage"] == 0.0

    # Issuing certificate records trusted server score 0/15, NOT spoofed 15/15
    issued = client.post(
        "/api/certificates/issue",
        json={
            "attempt_token": token,
            "recipient_name": "Asha Rao",
            "consent_acknowledged": True,
            "consent_public_display": True,
            "language": "en",
        },
    ).get_json()
    assert issued["certificate"]["score"] == 0
    assert issued["certificate"]["percentage"] == 0.0


def test_incomplete_assessment_and_unauthorised_issuance_rejected(cert_client):
    client, _app = cert_client
    quiz = client.get("/api/quiz?mode=practice&limit=5").get_json()
    token = quiz["attempt_token"]

    # Attempting to issue before completing
    r_before = client.post(
        "/api/certificates/issue",
        json={
            "attempt_token": token,
            "consent_acknowledged": True,
            "consent_public_display": False,
        },
    )
    assert r_before.status_code == 400

    # Submitting incomplete answers (4/5)
    partial = _solve_quiz(quiz["questions"][:4])
    r_partial = client.post(
        "/api/quiz/result",
        json={"attempt_token": token, "answers": partial},
    )
    assert r_partial.status_code == 400

    # Bogus attempt token rejected (403)
    r_bad = client.post(
        "/api/certificates/issue",
        json={
            "attempt_token": "forged-token-123",
            "consent_acknowledged": True,
            "consent_public_display": False,
        },
    )
    assert r_bad.status_code == 403


def test_verifiable_issuance_duplicate_prevention_and_qr_decoding(cert_client):
    client, _app = cert_client
    quiz = client.get("/api/quiz?mode=post").get_json()
    token = quiz["attempt_token"]
    answers = _solve_quiz(quiz["questions"], correct_count=12)

    sub = client.post(
        "/api/quiz/result",
        json={
            "attempt_token": token,
            "answers": answers,
            "anonymous_session_code": "CS-SECRET99",
        },
    )
    assert sub.status_code == 201
    assert sub.get_json()["result"]["score"] == 12

    # Missing explicit consent_acknowledged rejected
    r_no_consent = client.post(
        "/api/certificates/issue",
        json={
            "attempt_token": token,
            "recipient_name": "Kiran Kumar",
            "consent_acknowledged": False,
            "consent_public_display": True,
        },
    )
    assert r_no_consent.status_code == 400

    # First issuance succeeds
    r1 = client.post(
        "/api/certificates/issue",
        json={
            "attempt_token": token,
            "recipient_name": "Kiran Kumar",
            "consent_acknowledged": True,
            "consent_public_display": True,
            "language": "en",
        },
    )
    assert r1.status_code == 201
    b1 = r1.get_json()
    cid = b1["certificate"]["certificate_id"]
    assert b1["duplicate_prevented"] is False
    assert b1["is_local_verification"] is False
    assert b1["verification_url"] == f"https://verify-test.example.com/verify/{cid}"

    # Decode QR code PNG using OpenCV and verify payload contains ONLY the verification URL
    raw_b64 = b1["qr_data_url"].split(",", 1)[1]
    img_bytes = base64.b64decode(raw_b64)
    arr = np.frombuffer(img_bytes, dtype=np.uint8)
    mat = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    detector = cv2.QRCodeDetector()
    decoded_url, _pts, _ = detector.detectAndDecode(mat)
    assert decoded_url == f"https://verify-test.example.com/verify/{cid}"
    assert "Kiran" not in decoded_url
    assert "CS-SECRET99" not in decoded_url

    # Second issuance for same attempt returns ORIGINAL certificate ID & date (no duplicates)
    r2 = client.post(
        "/api/certificates/issue",
        json={
            "attempt_token": token,
            "recipient_name": "Someone Else",
            "consent_acknowledged": True,
            "consent_public_display": True,
        },
    )
    assert r2.status_code == 200
    b2 = r2.get_json()
    assert b2["duplicate_prevented"] is True
    assert b2["certificate"]["certificate_id"] == cid
    assert b2["certificate"]["issued_date_ist"] == b1["certificate"]["issued_date_ist"]
    assert Certificates.query.count() == 1

    # Public verify returns clean data + noindex header + NO internal IDs or session codes
    rv = client.get(f"/api/certificates/{cid}?lang=en")
    assert rv.status_code == 200
    assert "noindex" in rv.headers.get("X-Robots-Tag", "")
    vb = rv.get_json()
    assert vb["status"] == "valid"
    cert_pub = vb["certificate"]
    assert cert_pub["recipient_name"] == "Kiran Kumar"
    assert cert_pub["score"] == 12
    assert cert_pub["total_questions"] == 15
    assert cert_pub["percentage"] == 80.0
    assert re.fullmatch(r"\d{2}/\d{2}/\d{4}", cert_pub["issued_date_ist"])
    assert "id" not in cert_pub
    assert "attempt_id" not in cert_pub
    assert "anonymous_session_code" not in cert_pub

    # PDF downloads work in EN, KN, HI with valid %PDF header & exact attachment headers
    for lang in ("en", "kn", "hi"):
        rpdf = client.get(f"/api/certificates/{cid}/pdf?lang={lang}")
        assert rpdf.status_code == 200
        assert rpdf.data.startswith(b"%PDF")
        assert rpdf.headers.get("Content-Type") == "application/pdf"
        assert rpdf.headers.get("Content-Disposition") == f'attachment; filename="CyberShield_Certificate_{cid}.pdf"'
        assert rpdf.headers.get("X-Content-Type-Options") == "nosniff"
        assert "noindex" in rpdf.headers.get("X-Robots-Tag", "")


def test_consent_withdrawal_and_admin_revocation(cert_client):
    client, _app = cert_client
    quiz = client.get("/api/quiz?mode=practice&limit=3").get_json()
    token = quiz["attempt_token"]
    client.post(
        "/api/quiz/result",
        json={"attempt_token": token, "answers": _solve_quiz(quiz["questions"], 3)},
    )
    cid = client.post(
        "/api/certificates/issue",
        json={
            "attempt_token": token,
            "recipient_name": "Meera Nair",
            "consent_acknowledged": True,
            "consent_public_display": True,
        },
    ).get_json()["certificate"]["certificate_id"]

    # Wrong owner token cannot withdraw consent
    r_bad_owner = client.post(
        f"/api/certificates/{cid}/consent",
        json={"attempt_token": "wrong-token", "consent_public_display": False},
    )
    assert r_bad_owner.status_code == 403

    # Real owner withdraws public display consent -> name cleared immediately
    r_withdraw = client.post(
        f"/api/certificates/{cid}/consent",
        json={"attempt_token": token, "consent_public_display": False},
    )
    assert r_withdraw.status_code == 200
    assert r_withdraw.get_json()["certificate"]["recipient_name"] is None
    assert client.get(f"/api/certificates/{cid}").get_json()["certificate"]["recipient_name"] is None

    # Unauthorized revocation rejected
    assert client.post(f"/api/certificates/{cid}/revoke").status_code == 401
    assert (
        client.post(
            f"/api/certificates/{cid}/revoke",
            headers={"X-Admin-Token": "wrong"},
        ).status_code
        == 401
    )

    # Authorized revocation succeeds & verification returns status="revoked"
    r_rev = client.post(
        f"/api/certificates/{cid}/revoke",
        headers={"X-Admin-Token": "test-super-secret-admin-token"},
    )
    assert r_rev.status_code == 200
    rv = client.get(f"/api/certificates/{cid}")
    assert rv.status_code == 200
    assert rv.get_json()["status"] == "revoked"


def test_invalid_certificate_id_and_long_indic_pdf():
    app = create_app(CertTestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        # Unknown well-formed ID returns 404 Not Found
        fake = generate_certificate_id(2026)
        r = client.get(f"/api/certificates/{fake}")
        assert r.status_code == 404
        assert r.get_json()["status"] == "not_found"

        # Malformed ID returns 404
        r_bad = client.get("/api/certificates/INVALID-ID")
        assert r_bad.status_code == 404

    # Long English, Kannada & Hindi names render cleanly into A4 landscape PDF
    for lang, name in (
        ("en", "Dr.Venkataraman Subramanian Krishnan Iyer Memorial Recipient"),
        ("kn", "ರಮೇಶ್ ಕುಮಾರ್ ವೆಂಕಟೇಶ್ ಗೌಡ"),
        ("hi", "प्रिया शर्मा और सुरेश कुमार गुप्ता"),
    ):
        buf = generate_certificate_pdf(
            {
                "certificate_id": generate_certificate_id(2026),
                "recipient_name": name,
                "assessment_type": "post",
                "score": 14,
                "total_questions": 15,
                "percentage": 93.3,
                "issued_date_ist": "20/12/2026",
            },
            verification_url=f"https://verify-test.example.com/verify/{generate_certificate_id(2026)}",
            lang=lang,
        )
        assert buf.getvalue().startswith(b"%PDF")


def test_httponly_session_cookie_recovers_eligibility_and_issuance(cert_client):
    client, app = cert_client
    quiz_resp = client.get("/api/quiz?mode=pre")
    assert quiz_resp.status_code == 200
    set_cookie = quiz_resp.headers.get("Set-Cookie", "")
    assert "cs_session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie

    quiz = quiz_resp.get_json()
    # Before completion -> eligibility must report incomplete
    el_before = client.get("/api/certificates/eligibility").get_json()
    assert el_before["eligible"] is False
    assert el_before["reason"] == "incomplete"

    # Submit WITHOUT attempt_token in body (authenticated purely via HttpOnly cookie!)
    answers = _solve_quiz(quiz["questions"], correct_count=11)
    sub = client.post(
        "/api/quiz/result",
        json={"answers": answers, "score": 999},  # spoofed score ignored!
    )
    assert sub.status_code == 201
    assert sub.get_json()["verified_attempt"] is True
    assert sub.get_json()["result"]["score"] == 11

    # Simulate page refresh: client queries eligibility via cookie ONLY
    el_ready = client.get("/api/certificates/eligibility").get_json()
    assert el_ready["eligible"] is True
    assert el_ready["already_issued"] is False
    assert el_ready["score"] == 11
    assert el_ready["total_questions"] == 15

    # Another browser/client with NO cookie is denied eligibility & issuance
    other_client = app.test_client()
    assert other_client.get("/api/certificates/eligibility").get_json()["eligible"] is False
    assert (
        other_client.post(
            "/api/certificates/issue",
            json={"consent_acknowledged": True, "consent_public_display": False},
        ).status_code
        == 403
    )

    # Issue verifiable certificate WITHOUT attempt_token in body (cookie only!)
    r_issue = client.post(
        "/api/certificates/issue",
        json={
            "recipient_name": "Divya Shetty",
            "consent_acknowledged": True,
            "consent_public_display": True,
            "language": "en",
        },
    )
    assert r_issue.status_code == 201
    cid = r_issue.get_json()["certificate"]["certificate_id"]

    # Second refresh recovers already_issued certificate with EXACT same ID
    el_issued = client.get("/api/certificates/eligibility").get_json()
    assert el_issued["eligible"] is True
    assert el_issued["already_issued"] is True
    assert el_issued["certificate"]["certificate_id"] == cid

    # Consent withdrawal works cleanly via cookie only too
    rw = client.post(
        f"/api/certificates/{cid}/consent",
        json={"consent_public_display": False},
    )
    assert rw.status_code == 200
    assert rw.get_json()["certificate"]["recipient_name"] is None

