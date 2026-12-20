"""Tests for Voice Scam Checker v2: preprocessing, reliability, dual scan & 6-direction translation."""

import io
import sys
import tempfile
import wave
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import TestConfig
from app import create_app
from app.extensions import db
from app.services.audio_service import (
    UNRELIABLE_MESSAGE,
    _assess_reliability,
    _detect_repetition_and_gibberish,
    _preprocess_audio_to_wav,
    transcribe_audio,
)
from app.services.translation_service import get_translation_status, translate_text


def test_repetition_detector_catches_whisper_loop():
    has_loop, ratio, _ = _detect_repetition_and_gibberish("Jaldi says Jaldi says Jaldi says Jaldi says Jaldi")
    assert has_loop is True
    assert ratio > 0.5

    clean_loop, _, _ = _detect_repetition_and_gibberish(
        "Please share your OTP immediately or your account will be blocked"
    )
    assert clean_loop is False


def test_repetition_detector_catches_indic_gibberish_and_allows_amounts():
    # Repeated Kannada character sequence
    bad_kn_chars, _, _ = _detect_repetition_and_gibberish("ಕಕಕಕಕಕಕಕ")
    assert bad_kn_chars is True

    # Space-separated isolated Kannada token loop
    bad_kn_tokens, _, _ = _detect_repetition_and_gibberish("ಅ ಅ ಅ ಅ ಅ ಅ")
    assert bad_kn_tokens is True

    # Single-character dominance in Devanagari
    bad_hi_dom, _, _ = _detect_repetition_and_gibberish("न न न न न न क")
    assert bad_hi_dom is True

    # Legitimate large amount with many consecutive zeros must NOT be flagged!
    clean_amount, _, _ = _detect_repetition_and_gibberish(
        "They demanded Rs 100000 immediately to avoid account suspension"
    )
    assert clean_amount is False


def test_translation_rejects_unintelligible_text():
    res_kn = translate_text("ಕಕಕಕಕಕಕಕ", "kn", "en")
    assert res_kn["ok"] is False
    assert res_kn.get("rejected_unreliable") is True
    assert res_kn["translated_text"] == ""

    res_loop = translate_text("ಅ ಅ ಅ ಅ ಅ ಅ", "kn", "en")
    assert res_loop["ok"] is False
    assert res_loop.get("rejected_unreliable") is True

    app = create_app(TestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        resp = client.post(
            "/api/translate",
            json={"text": "ಕಕಕಕಕಕಕಕ", "source_lang": "kn", "target_lang": "en"},
        )
    assert resp.status_code == 400
    data = resp.get_json()
    assert data["ok"] is False
    assert data.get("rejected_unreliable") is True


def test_audio_endpoint_blocks_translation_and_risk_on_unreliable(monkeypatch):
    app = create_app(TestConfig)
    client = app.test_client()

    def _fake_unreliable(*args, **kwargs):
        return {
            "ok": False,
            "unavailable": False,
            "unreliable": True,
            "transcription_status": "unreliable",
            "error": UNRELIABLE_MESSAGE,
            "text": "",
            "detected_language": "kn",
            "detected_language_label": "Kannada",
            "reliability": {"status": "unreliable", "reliability_score": 12.0, "warnings": ["Repetition detected"]},
        }

    monkeypatch.setattr("app.routes.api.transcribe_audio", _fake_unreliable)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x10\x00" * 16000)
    buf.seek(0)
    with app.app_context():
        db.create_all()
        resp = client.post(
            "/api/audio",
            data={"file": (buf, "garbled.wav"), "language": "auto", "target_language": "en", "analyze": "true"},
            content_type="multipart/form-data",
        )
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["unreliable"] is True
    assert data["error"] == UNRELIABLE_MESSAGE
    assert data["risk_level"] == "Unable to Assess"
    assert "translation" not in data
    assert "assessment" not in data
    assert "risk_score" not in data


def test_reliability_flags_script_mismatch_and_repetition():
    bad = _assess_reliability(
        "Jaldi says Jaldi says Jaldi says Jaldi says",
        [{"avg_logprob": -1.5, "no_speech_prob": 0.4, "compression_ratio": 2.9}],
        target_lang="hi",
    )
    assert bad["status"] == "unreliable"
    assert bad["repetition_detected"] is True
    assert bad["script_consistent"] is False

    good = _assess_reliability(
        "Share your OTP immediately",
        [{"avg_logprob": -0.22, "no_speech_prob": 0.05, "compression_ratio": 1.1}],
        target_lang="en",
    )
    assert good["status"] == "success"
    assert good["reliability_score"] >= 70.0


def test_english_only_model_rejected_for_indic():
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        p = Path(f.name)
    try:
        with wave.open(str(p), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b"\x01\x00" * 16000)
        res = transcribe_audio(p, language="kn", model_name="small.en")
        assert res["ok"] is False
        assert "English-only" in res["error"]
    finally:
        p.unlink(missing_ok=True)


def test_silent_wav_returns_no_speech_without_risk_score():
    app = create_app(TestConfig)
    client = app.test_client()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 16000 * 2)
    buf.seek(0)
    with app.app_context():
        db.create_all()
        resp = client.post(
            "/api/audio",
            data={"file": (buf, "silent.wav"), "language": "auto"},
            content_type="multipart/form-data",
        )
    assert resp.status_code == 422
    data = resp.get_json()
    assert data["no_speech"] is True
    assert data["transcription_status"] == "no_speech"
    assert data["risk_level"] == "Unable to Assess"
    assert "No speech detected" in data["error"]


def test_audio_preprocessing_16khz_mono():
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        src = Path(f.name)
    prep = None
    try:
        # 44.1 kHz stereo dummy audio
        with wave.open(str(src), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(44100)
            wf.writeframes(b"\x00\x10\x00\x10" * 44100)
        prep, created, _ = _preprocess_audio_to_wav(src, max_seconds=60)
        if created and prep is not None:
            with wave.open(str(prep), "rb") as wf:
                assert wf.getnchannels() == 1
                assert wf.getframerate() == 16000
    finally:
        src.unlink(missing_ok=True)
        if prep and prep.exists():
            prep.unlink(missing_ok=True)


def test_dual_transcript_scan_no_double_counting():
    app = create_app(TestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        resp = client.post(
            "/api/scan",
            json={
                "text": "Urgent! Share your OTP and ATM PIN immediately.",
                "translated_text": "तुरंत अपना OTP और ATM PIN बताएं।",
                "input_type": "audio",
            },
        )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["metadata"]["dual_transcript_analyzed"] is True
    ids = [i["rule_id"] for i in data["indicators"]]
    # Ensure NO duplicate rule_ids were summed!
    assert len(ids) == len(set(ids))
    assert data["risk_score"] <= 100


def test_translation_all_six_directions_when_cached():
    status = get_translation_status()
    if not status["available"]:
        pytest.skip("Offline NLLB-200 model not yet cached locally.")

    samples = {
        "en": "Urgent: Share your OTP and pay Rs. 999 to avoid bank account blocking.",
        "kn": "ತುರ್ತು: ನಿಮ್ಮ ಬ್ಯಾಂಕ್ ಖಾತೆ ಬ್ಲಾಕ್ ಆಗುತ್ತದೆ. ತಕ್ಷಣ ₹999 ಪಾವತಿಸಿ ಮತ್ತು OTP ಹೇಳಿ.",
        "hi": "तुरंत: आपका बैंक खाता बंद हो जाएगा। अभी ₹999 जमा करें और OTP बताएं।",
    }
    pairs = [("en", "kn"), ("kn", "en"), ("en", "hi"), ("hi", "en"), ("kn", "hi"), ("hi", "kn")]
    for src, tgt in pairs:
        res = translate_text(samples[src], src, tgt)
        assert res["ok"] is True, f"{src}->{tgt} failed: {res}"
        assert len(res["translated_text"].strip()) >= 5
        assert "OTP" in res["translated_text"] or "999" in res["translated_text"]
