"""Tests for production configuration guardrails and certificate shaping metadata."""

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from app.content.seed import seed_educational_content
from app.extensions import db
from app.services.certificate_service import (
    generate_certificate_id,
    generate_certificate_pdf_with_meta,
    resolve_verification_base_url,
)
from config import TestConfig, validate_production_config


def test_prod_rejects_missing_or_default_secret_key():
    for bad_key in ("", "dev-only-change-in-production-cybershield", "short-key"):
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            validate_production_config(
                {
                    "TESTING": False,
                    "IS_PRODUCTION": True,
                    "SECRET_KEY": bad_key,
                    "DEBUG": False,
                    "ALLOWED_ORIGINS": ["https://cybershield.example.com"],
                    "PUBLIC_SITE_URL": "https://cybershield.example.com",
                }
            )


def test_prod_rejects_debug_wildcard_cors_and_localhost_public_url():
    good_secret = "a" * 36
    with pytest.raises(RuntimeError, match="FLASK_DEBUG"):
        validate_production_config(
            {
                "TESTING": False,
                "IS_PRODUCTION": True,
                "SECRET_KEY": good_secret,
                "DEBUG": True,
                "ALLOWED_ORIGINS": ["https://cybershield.example.com"],
            }
        )

    with pytest.raises(RuntimeError, match="ALLOWED_ORIGINS"):
        validate_production_config(
            {
                "TESTING": False,
                "IS_PRODUCTION": True,
                "SECRET_KEY": good_secret,
                "DEBUG": False,
                "ALLOWED_ORIGINS": ["*"],
            }
        )

    for bad_url in ("http://cybershield.example.com", "https://localhost:5173", "https://127.0.0.1"):
        with pytest.raises(RuntimeError, match="PUBLIC_SITE_URL"):
            validate_production_config(
                {
                    "TESTING": False,
                    "IS_PRODUCTION": True,
                    "SECRET_KEY": good_secret,
                    "DEBUG": False,
                    "ALLOWED_ORIGINS": ["https://cybershield.example.com"],
                    "PUBLIC_SITE_URL": bad_url,
                }
            )


def test_prod_warns_on_multi_worker_memory_ratelimit_and_unset_optional_secrets():
    warnings = validate_production_config(
        {
            "TESTING": False,
            "IS_PRODUCTION": True,
            "SECRET_KEY": "x" * 40,
            "DEBUG": False,
            "ALLOWED_ORIGINS": ["https://cybershield.example.com"],
            "PUBLIC_SITE_URL": "",
            "CERT_ADMIN_TOKEN": "",
            "WEB_CONCURRENCY": 2,
            "RATELIMIT_STORAGE_URI": "memory://",
        }
    )
    assert any("PUBLIC_SITE_URL" in w for w in warnings)
    assert any("CERT_ADMIN_TOKEN" in w for w in warnings)
    assert any("WEB_CONCURRENCY=2" in w for w in warnings)


def test_prod_passes_cleanly_with_complete_config():
    warnings = validate_production_config(
        {
            "TESTING": False,
            "IS_PRODUCTION": True,
            "SECRET_KEY": "s" * 48,
            "DEBUG": False,
            "ALLOWED_ORIGINS": ["https://cybershield.example.com"],
            "PUBLIC_SITE_URL": "https://cybershield.example.com",
            "CERT_ADMIN_TOKEN": "t" * 32,
            "WEB_CONCURRENCY": 2,
            "RATELIMIT_STORAGE_URI": "redis://cache:6379/0",
        }
    )
    assert warnings == []


def test_prod_never_falls_back_to_localhost_for_certificate_qr():
    # Local dev still falls back gracefully
    dev_url, is_local = resolve_verification_base_url("", None, None, is_production=False)
    assert dev_url == "http://localhost:5173"
    assert is_local is True

    # Production strictly refuses empty or localhost URLs
    with pytest.raises(ValueError, match="PUBLIC_SITE_URL"):
        resolve_verification_base_url("", "http://localhost:5173", ["http://localhost:5173"], is_production=True)
    with pytest.raises(ValueError, match="PUBLIC_SITE_URL"):
        resolve_verification_base_url("http://localhost:5173", None, None, is_production=True)

    # Production succeeds with public HTTPS URL
    prod_url, is_local_p = resolve_verification_base_url(
        "https://cybershield.example.com/",
        None,
        None,
        is_production=True,
    )
    assert prod_url == "https://cybershield.example.com"
    assert is_local_p is False


def test_prod_certificate_issue_returns_503_without_orphan_row_when_public_url_missing():
    class ProdNoUrlConfig(TestConfig):
        IS_PRODUCTION = True
        SECRET_KEY = "z" * 48
        PUBLIC_SITE_URL = ""
        CERT_ADMIN_TOKEN = "admin-" + ("a" * 32)
        ALLOWED_ORIGINS = ["https://cybershield.example.com"]

    app = create_app(ProdNoUrlConfig)
    with app.app_context():
        db.create_all()
        seed_educational_content()
        client = app.test_client()
        quiz = client.get("/api/quiz?mode=practice&limit=3").get_json()
        token = quiz["attempt_token"]
        answers = {q["question_key"]: q["correct_answer"] for q in quiz["questions"]}
        sub = client.post("/api/quiz/result", json={"attempt_token": token, "answers": answers})
        assert sub.status_code == 201

        res = client.post(
            "/api/certificates/issue",
            json={
                "attempt_token": token,
                "consent_acknowledged": True,
                "consent_public_display": False,
            },
        )
        assert res.status_code == 503
        assert "PUBLIC_SITE_URL" in res.get_json()["error"]
        from app.models import Certificates
        assert Certificates.query.count() == 0
        db.session.remove()
        db.drop_all()


def test_certificate_pdf_reports_honest_shaping_mode():
    cid = generate_certificate_id(2026)
    base = {
        "certificate_id": cid,
        "recipient_name": "Asha Rao",
        "assessment_type": "practice",
        "score": 8,
        "total_questions": 10,
        "percentage": 80.0,
        "issued_date_ist": "20/12/2026",
    }
    en_buf, en_mode = generate_certificate_pdf_with_meta(base, f"https://cybershield.example.com/verify/{cid}", "en")
    assert en_buf.getvalue().startswith(b"%PDF")
    assert en_mode == "reportlab-vector"

    for lang, name in (("kn", "ರಮೇಶ್ ಕುಮಾರ್"), ("hi", "प्रिया शर्मा")):
        data = {**base, "recipient_name": name}
        buf, mode = generate_certificate_pdf_with_meta(data, f"https://cybershield.example.com/verify/{cid}", lang)
        assert buf.getvalue().startswith(b"%PDF")
        assert mode in {"harfbuzz-raqm", "reportlab-basic-fallback"}
