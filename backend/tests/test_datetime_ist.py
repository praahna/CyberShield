"""Automated tests for standardised IST (Asia/Kolkata, UTC+05:30) date/time formatting."""

import re
from datetime import datetime, timezone

import pytest

from app import create_app
from app.extensions import db
from app.models import QuizResults, ScanStatistics
from app.utils.datetime_ist import (
    format_ist_date,
    format_ist_datetime,
    ist_day_sort_key,
    ist_range_cutoff_utc,
)
from config import TestConfig


@pytest.fixture
def ist_client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


class TestIstHelpers:
    def test_format_ist_date_rolls_over_midnight(self):
        # 2026-12-19 19:00 UTC == 2026-12-20 00:30 AM IST
        dt = datetime(2026, 12, 19, 19, 0, tzinfo=timezone.utc)
        assert format_ist_date(dt) == "20/12/2026"
        assert ist_day_sort_key(dt) == "2026-12-20"

    def test_format_ist_date_same_day_before_cutoff(self):
        # 2026-12-19 18:29 UTC == 2026-12-19 23:59 PM IST
        dt = datetime(2026, 12, 19, 18, 29, tzinfo=timezone.utc)
        assert format_ist_date(dt) == "19/12/2026"
        assert format_ist_datetime(dt) == "19/12/2026, 11:59 PM IST"

    def test_format_ist_datetime_am_pm_noon_midnight(self):
        # 17:02 UTC -> 22:32 IST (example from specification)
        assert (
            format_ist_datetime(datetime(2026, 12, 19, 17, 2, tzinfo=timezone.utc))
            == "19/12/2026, 10:32 PM IST"
        )
        # 18:30 UTC -> 12:00 AM IST next day
        assert (
            format_ist_datetime(datetime(2026, 12, 19, 18, 30, tzinfo=timezone.utc))
            == "20/12/2026, 12:00 AM IST"
        )
        # 06:30 UTC -> 12:00 PM IST same day
        assert (
            format_ist_datetime(datetime(2026, 12, 19, 6, 30, tzinfo=timezone.utc))
            == "19/12/2026, 12:00 PM IST"
        )
        # 03:35 UTC -> 9:05 AM IST same day
        assert (
            format_ist_datetime(datetime(2026, 12, 19, 3, 35, tzinfo=timezone.utc))
            == "19/12/2026, 9:05 AM IST"
        )

    def test_naive_datetime_treated_as_utc(self):
        naive = datetime(2026, 12, 19, 17, 2)
        assert format_ist_datetime(naive) == "19/12/2026, 10:32 PM IST"

    def test_ist_range_cutoff_today_boundary(self):
        # Now is 2026-12-20 02:00 AM IST == 2026-12-19 20:30 UTC
        now_utc = datetime(2026, 12, 19, 20, 30, tzinfo=timezone.utc)
        cutoff = ist_range_cutoff_utc("today", now_utc)
        # Start of 20/12/2026 IST is 2026-12-19 18:30 UTC
        assert cutoff == datetime(2026, 12, 19, 18, 30, tzinfo=timezone.utc)

        # 7d cutoff = 00:00 IST on 14/12/2026 = 2026-12-13 18:30 UTC
        assert ist_range_cutoff_utc("7d", now_utc) == datetime(2026, 12, 13, 18, 30, tzinfo=timezone.utc)
        # all -> None
        assert ist_range_cutoff_utc("all", now_utc) is None


class TestIstApiAndExports:
    def test_statistics_uses_ist_day_boundaries_and_formats(self, ist_client, monkeypatch):
        from app.routes import api as api_module

        # Freeze "now" at 2026-12-20 02:00 AM IST (2026-12-19 20:30 UTC)
        fixed_now = datetime(2026, 12, 19, 20, 30, tzinfo=timezone.utc)
        monkeypatch.setattr(api_module, "utc_now", lambda: fixed_now)

        # Scan A: 19/12/2026 23:59 PM IST (18:29 UTC) -> PREVIOUS IST day!
        s_prev = ScanStatistics(
            input_type="message",
            scam_category="OTP Theft",
            risk_score=80,
            risk_level="High Risk",
            scan_date=datetime(2026, 12, 19, 18, 29, tzinfo=timezone.utc),
            is_demo=False,
        )
        # Scan B: 20/12/2026 12:01 AM IST (18:31 UTC) -> TODAY in IST!
        s_today = ScanStatistics(
            input_type="url",
            scam_category="Safe / Informational",
            risk_score=10,
            risk_level="Low Risk",
            scan_date=datetime(2026, 12, 19, 18, 31, tzinfo=timezone.utc),
            is_demo=False,
        )
        db.session.add_all([s_prev, s_today])
        db.session.commit()

        # Model keeps UTC ISO and exposes IST string
        d_prev = s_prev.to_dict()
        assert "18:29" in d_prev["scan_date"]
        assert d_prev["scan_date_ist"] == "19/12/2026, 11:59 PM IST"

        # range=today must include ONLY Scan B (IST today), excluding Scan A
        res_today = ist_client.get("/api/statistics?range=today&data_scope=real")
        assert res_today.status_code == 200
        body_today = res_today.get_json()
        assert body_today["generated_at"] == "20/12/2026, 2:00 AM IST"
        assert body_today["totals"]["total_scans"] == 1
        assert body_today["totals"]["low_risk"] == 1
        assert body_today["totals"]["high_risk"] == 0
        assert body_today["charts"]["daily_scans"] == [
            {"date": "20/12/2026", "iso_date": "2026-12-20", "count": 1}
        ]

        # range=all must group into TWO distinct IST days (19/12/2026 and 20/12/2026)
        res_all = ist_client.get("/api/statistics?range=all&data_scope=real")
        body_all = res_all.get_json()
        assert body_all["totals"]["total_scans"] == 2
        assert body_all["charts"]["daily_scans"] == [
            {"date": "19/12/2026", "iso_date": "2026-12-19", "count": 1},
            {"date": "20/12/2026", "iso_date": "2026-12-20", "count": 1},
        ]

    def test_quiz_result_keeps_utc_and_returns_ist(self, ist_client):
        res = ist_client.post(
            "/api/quiz/result",
            json={
                "assessment_type": "practice",
                "difficulty": "beginner",
                "score": 8,
                "total_questions": 10,
            },
        )
        assert res.status_code == 201
        record = res.get_json()["result"]
        assert record["completed_date"] is not None
        assert re.fullmatch(
            r"\d{2}/\d{2}/\d{4}, (?:1[0-2]|[1-9]):\d{2} (?:AM|PM) IST",
            record["completed_date_ist"],
        )

    def test_csv_export_uses_ist_datetime_and_daily_dates(self, ist_client):
        db.session.add(
            ScanStatistics(
                input_type="message",
                scam_category="Phishing",
                risk_score=75,
                risk_level="High Risk",
                scan_date=datetime(2026, 12, 19, 17, 2, tzinfo=timezone.utc),
                is_demo=False,
            )
        )
        db.session.commit()

        res = ist_client.get("/api/statistics/export/csv?range=all&data_scope=real")
        assert res.status_code == 200
        text = res.data.decode("utf-8-sig")
        assert re.search(
            r"Generated At,\d{2}/\d{2}/\d{4}, (?:1[0-2]|[1-9]):\d{2} (?:AM|PM) IST",
            text,
        ) or re.search(
            r'Generated At,"\d{2}/\d{2}/\d{4}, (?:1[0-2]|[1-9]):\d{2} (?:AM|PM) IST"',
            text,
        )
        assert "Date (IST),Scans" in text
        assert "19/12/2026,1" in text

    def test_pdf_reports_render_valid_bytes_with_ist(self, ist_client):
        # Risk PDF report
        r1 = ist_client.post(
            "/api/report/pdf",
            json={
                "input_type": "message",
                "risk_level": "High Risk",
                "risk_score": 82,
                "suspected_category": "Digital Arrest Scam",
                "indicators": [],
                "recommendations": ["Disconnect immediately."],
            },
        )
        assert r1.status_code == 200
        assert r1.data.startswith(b"%PDF")

        # Statistics PDF report in EN, KN, HI
        for lang in ("en", "kn", "hi"):
            r2 = ist_client.get(f"/api/statistics/export/pdf?range=all&data_scope=real&lang={lang}")
            assert r2.status_code == 200
            assert r2.data.startswith(b"%PDF")
