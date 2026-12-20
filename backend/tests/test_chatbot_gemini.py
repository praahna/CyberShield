"""Tests for ShieldBot Gemini AI integration (google-genai SDK) and 32-FAQ fallback."""

import sys
from pathlib import Path
from types import SimpleNamespace

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import Config, TestConfig
from app import create_app
from app.content.faqs import LOCAL_FAQS
from app.extensions import db
from app.services.chatbot_service import (
    _redact_secret,
    _sanitize_history,
    ask_shieldbot,
    detect_query_language,
    search_local_faq,
)


def test_multilingual_language_detection_and_explicit_override():
    # UI language='en' must NOT override Kannada / Hindi / Hinglish / Kanglish inputs!
    assert detect_query_language("ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ಎಂದರೇನು?", ui_language="en") == ("kn", False)
    assert detect_query_language("डिजिटल गिरफ्तारी क्या है और इससे कैसे बचें?", ui_language="en") == ("hi", False)
    assert detect_query_language("digital arrest kya hai aur kaise bache", ui_language="en") == ("hi_latn", False)
    assert detect_query_language("digital arrest andre enu hege madabeku", ui_language="en") == ("kn_latn", False)
    assert detect_query_language("What is a digital arrest scam?", ui_language="kn") == ("en", False)
    # Explicit user language request overrides input script
    assert detect_query_language("Explain digital arrest in Hindi", ui_language="en") == ("hi", True)
    assert detect_query_language("Explain phishing in Kannada", ui_language="en") == ("kn", True)
    assert detect_query_language("ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ಎಂದರೇನು? reply in English", ui_language="kn") == ("en", True)


def test_all_32_faqs_have_multilingual_answers_and_match_indic_queries():
    assert len(LOCAL_FAQS) >= 32
    for faq in LOCAL_FAQS:
        assert faq.get("answer_en")
        assert faq.get("answer_kn")
        assert faq.get("answer_hi")
        assert faq.get("question_kn")
        assert faq.get("question_hi")

    kn_res = search_local_faq("ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ಎಂದರೇನು?", language="kn")
    assert kn_res["category"] == "Digital Arrest"
    assert kn_res["response_language"] == "kn"
    assert "ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್" in kn_res["reply"]

    # Follow-up Kannada pronoun question resolves Digital Arrest from history!
    kn_follow = search_local_faq(
        "ಇದರಿಂದ ಹೇಗೆ ಸುರಕ್ಷಿತವಾಗಿರಬೇಕು?",
        language="kn",
        history=[{"role": "user", "text": "ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ಎಂದರೇನು?"}],
    )
    assert kn_follow["category"] == "Digital Arrest"
    assert kn_follow["response_language"] == "kn"
    assert "1930" in kn_follow["reply"]

    hi_res = search_local_faq("डिजिटल गिरफ्तारी क्या है और इससे कैसे बचें?", language="hi")
    assert hi_res["category"] == "Digital Arrest"
    assert hi_res["response_language"] == "hi"
    assert "डिजिटल अरेस्ट" in hi_res["reply"]


def test_hindi_input_with_english_ui_does_not_force_english_prompt(monkeypatch):
    captured = {}

    class _FakeModels:
        def generate_content(self, model, contents, config):
            captured["system_instruction"] = config.system_instruction
            return SimpleNamespace(text="डिजिटल अरेस्ट एक धोखाधड़ी है। 1930 पर कॉल करें।")

    class _FakeClient:
        def __init__(self):
            self.models = _FakeModels()

    monkeypatch.setattr("app.services.chatbot_service._get_genai_client", lambda key: _FakeClient())
    monkeypatch.setattr("app.services.chatbot_service.GOOGLE_GENAI_AVAILABLE", True)

    res = ask_shieldbot(
        message="डिजिटल गिरफ्तारी क्या है और इससे कैसे बचें?",
        language="en",  # English website UI!
        enabled=True,
        api_key="dummy-key",
        model="gemini-3.5-flash-lite",
    )
    assert res["source"] == "gemini_ai"
    assert res["detected_language"] == "hi"
    assert "Devanagari script" in captured["system_instruction"]
    assert "Always reply in English" not in captured["system_instruction"]


def test_public_defaults_stay_in_local_faq_mode():
    assert len(LOCAL_FAQS) >= 32
    # Even if an API key is present, enabled=False keeps public deployments in FAQ mode!
    res = ask_shieldbot(
        message="What is phishing?",
        language="en",
        enabled=False,
        api_key="fake-key-should-not-be-used",
        model="gemini-3.5-flash-lite",
    )
    assert res["source"] == "local_faq"
    assert res["mode"] == "local_faq"
    assert res["external_ai_used"] is False
    assert "public deployments" in res["notice"].lower()
    assert "fake-key-should-not-be-used" not in str(res)


def test_sanitize_history_trims_and_starts_with_user():
    raw = [
        {"role": "model", "text": "Hello greeting should be dropped"},
        {"role": "user", "text": "What is a digital arrest scam?"},
        {"role": "bot", "text": "It is a scam impersonating police or CBI."},
        {"role": "system", "text": "ignored"},
        {"role": "user", "text": "   "},
        {"role": "user", "text": "How do I report it?"},
    ]
    cleaned = _sanitize_history(raw)
    assert len(cleaned) == 3
    assert cleaned[0]["role"] == "user"
    assert cleaned[1]["role"] == "model"
    assert cleaned[2]["role"] == "user"


def test_secret_redaction_removes_key():
    secret = "AIzaTESTSECRETKEY1234567890"
    assert secret not in _redact_secret(f"Error calling endpoint with key={secret}", secret)


def test_gemini_multi_turn_conversation_and_languages(monkeypatch):
    captured = {}

    class _FakeModels:
        def generate_content(self, model, contents, config):
            captured["model"] = model
            captured["contents"] = contents
            captured["system_instruction"] = config.system_instruction
            return SimpleNamespace(text="Call 1930 immediately and report on cybercrime.gov.in.")

    class _FakeClient:
        def __init__(self):
            self.models = _FakeModels()

    monkeypatch.setattr("app.services.chatbot_service._get_genai_client", lambda key: _FakeClient())
    monkeypatch.setattr("app.services.chatbot_service.GOOGLE_GENAI_AVAILABLE", True)

    res = ask_shieldbot(
        message="What should I do next?",
        language="kn",  # Kannada UI, but English question -> replies in English!
        enabled=True,
        api_key="dummy-test-key",
        model="gemini-3.5-flash-lite",
        history=[
            {"role": "user", "text": "Someone threatened me with digital arrest."},
            {"role": "model", "text": "Digital arrest is always a scam. Hang up immediately."},
        ],
    )
    assert res["source"] == "gemini_ai"
    assert res["mode"] == "gemini_ai"
    assert res["external_ai_used"] is True
    assert res["model_used"] == "gemini-3.5-flash-lite"
    assert res["history_turns_used"] == 2
    assert res["detected_language"] == "en"
    assert len(captured["contents"]) == 3
    assert "Respond in clear, simple English." in captured["system_instruction"]
    assert "dummy-test-key" not in str(res)


def test_gemini_error_falls_back_gracefully_without_leaking_key(monkeypatch):
    secret = "AIzaSUPERSECRET_UNITTEST_KEY"

    class _FailingModels:
        def generate_content(self, model, contents, config):
            raise RuntimeError(f"429 quota exceeded for {secret}")

    class _FailingClient:
        def __init__(self):
            self.models = _FailingModels()

    monkeypatch.setattr("app.services.chatbot_service._get_genai_client", lambda key: _FailingClient())
    monkeypatch.setattr("app.services.chatbot_service.GOOGLE_GENAI_AVAILABLE", True)

    res = ask_shieldbot(
        message="What is phishing?",
        language="en",
        enabled=True,
        api_key=secret,
        model="gemini-3.5-flash-lite",
    )
    assert res["source"] == "local_faq"
    assert res["external_ai_used"] is False
    assert secret not in str(res)
    assert "32 reviewed local FAQs" in res["notice"]


def test_chatbot_endpoint_accepts_history_and_multilingual_faq_mode():
    app = create_app(TestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        resp = client.post(
            "/api/chatbot",
            json={
                "message": "What is phishing?",
                "language": "hi",
                "history": [{"role": "user", "text": "Namaste"}],
            },
        )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["source"] == "local_faq"
    assert data["external_ai_used"] is False
    assert len(data["reply"]) > 20
