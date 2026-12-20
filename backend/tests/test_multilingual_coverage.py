"""Automated multilingual coverage & integrity tests across EN, KN, and HI."""

import json
import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import TestConfig
from app import create_app
from app.content.articles import ARTICLES
from app.content.faqs import LOCAL_FAQS
from app.content.quiz_questions import QUIZ_QUESTIONS
from app.content.scenarios import SCENARIOS
from app.content.seed import seed_educational_content
from app.extensions import db


def _flatten(d: dict, prefix: str = "") -> set[str]:
    out = set()
    for k, v in d.items():
        p = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(_flatten(v, p))
        else:
            out.add(p)
    return out


def test_ui_locale_files_have_100_percent_key_parity():
    locales_dir = PROJECT_ROOT / "frontend" / "src" / "locales"
    en = json.loads((locales_dir / "en.json").read_text(encoding="utf-8"))
    kn = json.loads((locales_dir / "kn.json").read_text(encoding="utf-8"))
    hi = json.loads((locales_dir / "hi.json").read_text(encoding="utf-8"))
    en_k, kn_k, hi_k = _flatten(en), _flatten(kn), _flatten(hi)
    assert en_k == kn_k, f"KN mismatch: missing={en_k - kn_k} extra={kn_k - en_k}"
    assert en_k == hi_k, f"HI mismatch: missing={en_k - hi_k} extra={hi_k - en_k}"
    assert len(en_k) >= 300


def test_dynamic_content_i18n_complete_and_script_clean():
    i18n_dir = BACKEND_DIR / "app" / "content" / "i18n"
    scenarios_tr = json.loads((i18n_dir / "scenarios_i18n.json").read_text(encoding="utf-8"))
    quiz_tr = json.loads((i18n_dir / "quiz_i18n.json").read_text(encoding="utf-8"))
    articles_tr = json.loads((i18n_dir / "articles_i18n.json").read_text(encoding="utf-8"))

    # 15/15 Scenarios
    assert len(SCENARIOS) == 15
    for s in SCENARIOS:
        tr = scenarios_tr[s["scenario_key"]]
        for lang in ("kn", "hi"):
            item = tr[lang]
            assert len(item["options"]) == len(s["options"]) == 4
            assert len(item["messages"]) == len(s["messages"])
            raw = json.dumps(item, ensure_ascii=False)
            if lang == "kn":
                assert not re.search(r"[\u0900-\u097F]", raw)
            else:
                assert not re.search(r"[\u0C80-\u0CFF]", raw)

    # 60/60 Quiz questions (30 practice + 15 pre + 15 post)
    assert len(QUIZ_QUESTIONS) == 60
    for q in QUIZ_QUESTIONS:
        tr = quiz_tr[q["question_key"]]
        for lang in ("kn", "hi"):
            item = tr[lang]
            assert len(item["options"]) == len(q["options"]) == 4
            assert item["question"] and item["explanation"]
            raw = json.dumps(item, ensure_ascii=False)
            if lang == "kn":
                assert not re.search(r"[\u0900-\u097F]", raw)
            else:
                assert not re.search(r"[\u0C80-\u0CFF]", raw)

    # 20/20 Articles
    assert len(ARTICLES) == 20
    for a in ARTICLES:
        tr = articles_tr[a["slug"]]
        for lang in ("kn", "hi"):
            item = tr[lang]
            for f in ("title", "summary", "example", "warning_signs", "prevention", "if_affected"):
                assert item.get(f)

    # 32/32 FAQs
    assert len(LOCAL_FAQS) == 32
    for faq in LOCAL_FAQS:
        assert faq.get("answer_en") and faq.get("answer_kn") and faq.get("answer_hi")


def test_api_returns_translations_and_multilingual_pdf_and_search():
    app = create_app(TestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        seed_educational_content()

        sim = client.get("/api/simulator").get_json()
        assert sim["total"] == 15
        assert "kn" in sim["scenarios"][0]["translations"]
        assert "hi" in sim["scenarios"][0]["translations"]

        qz = client.get("/api/quiz?limit=10").get_json()
        assert qz["total"] == 10
        assert "kn" in qz["questions"][0]["translations"]
        assert "hi" in qz["questions"][0]["translations"]

        # Kannada search inside Awareness Hub
        aw_kn = client.get("/api/awareness?q=ಡಿಜಿಟಲ್").get_json()
        assert aw_kn["total"] >= 1

        # PDF report in EN, KN, and HI
        for lang in ("en", "kn", "hi"):
            pdf = client.post(
                "/api/report/pdf",
                json={
                    "language": lang,
                    "input_type": "message",
                    "risk_level": "High Risk",
                    "risk_score": 82,
                    "suspected_category": "Digital Arrest Scam",
                    "indicators": [
                        {
                            "rule_id": "da",
                            "title": "Digital arrest threat",
                            "severity": "high",
                            "weight": 35,
                            "explanation": "Claims arrest over video call.",
                        }
                    ],
                    "recommendations": ["Hang up and call 1930."],
                },
            )
            assert pdf.status_code == 200
            assert pdf.data.startswith(b"%PDF")
