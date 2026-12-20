"""Idempotent educational content seeding & optional dev-only demo statistics."""

import json
import random
from datetime import datetime, timedelta, timezone
from app.extensions import db
from app.models import (
    AwarenessArticles,
    QuizQuestions,
    QuizResults,
    ScamScenarios,
    ScanStatistics,
)
from app.content.articles import ARTICLES
from app.content.quiz_questions import QUIZ_QUESTIONS
from app.content.scenarios import SCENARIOS


def _ensure_quiz_schema_columns() -> None:
    """Safely migrate existing SQLite/PostgreSQL tables WITHOUT losing any records."""
    from sqlalchemy import inspect, text
    inspector = inspect(db.engine)
    tables = set(inspector.get_table_names())
    if "quiz_questions" in tables:
        cols = {c["name"] for c in inspector.get_columns("quiz_questions")}
        if "question_bank" not in cols:
            db.session.execute(
                text("ALTER TABLE quiz_questions ADD COLUMN question_bank VARCHAR(24) NOT NULL DEFAULT 'practice'")
            )
            db.session.commit()
    if "quiz_results" in tables:
        cols = {c["name"] for c in inspector.get_columns("quiz_results")}
        if "weak_topics" not in cols:
            db.session.execute(text("ALTER TABLE quiz_results ADD COLUMN weak_topics TEXT"))
            db.session.commit()
        if "campaign" not in cols:
            db.session.execute(text("ALTER TABLE quiz_results ADD COLUMN campaign VARCHAR(64)"))
            db.session.commit()
    if "scan_statistics" in tables:
        cols = {c["name"] for c in inspector.get_columns("scan_statistics")}
        if "campaign" not in cols:
            db.session.execute(text("ALTER TABLE scan_statistics ADD COLUMN campaign VARCHAR(64)"))
            db.session.commit()


def seed_educational_content() -> dict[str, int]:
    """Insert/sync educational articles, 3 separate quiz banks (60 questions), and scenarios."""
    _ensure_quiz_schema_columns()

    added_articles = 0
    for art in ARTICLES:
        if not AwarenessArticles.query.filter_by(slug=art["slug"]).first():
            payload = {
                "summary": art["summary"],
                "example": art["example"],
                "warning_signs": art["warning_signs"],
                "prevention": art["prevention"],
                "if_affected": art["if_affected"],
            }
            db.session.add(
                AwarenessArticles(
                    slug=art["slug"],
                    title=art["title"],
                    category=art["category"],
                    language=art.get("language", "en"),
                    source_url=art.get("source_url"),
                    content=json.dumps(payload, ensure_ascii=False),
                )
            )
            added_articles += 1

    # Sync the 3 dedicated quiz banks (30 practice + 15 pre + 15 post = 60 unique questions).
    # Remove ONLY obsolete legacy quiz_questions rows; NEVER touch QuizResults records!
    valid_keys = {q["question_key"] for q in QUIZ_QUESTIONS}
    QuizQuestions.query.filter(~QuizQuestions.question_key.in_(valid_keys)).delete(synchronize_session=False)

    added_questions = 0
    for q in QUIZ_QUESTIONS:
        existing_q = QuizQuestions.query.filter_by(question_key=q["question_key"]).first()
        if not existing_q:
            db.session.add(
                QuizQuestions(
                    question_key=q["question_key"],
                    question_bank=q.get("question_bank", "practice"),
                    question=q["question"],
                    options=json.dumps(q["options"], ensure_ascii=False),
                    correct_answer=q["correct_answer"],
                    explanation=q["explanation"],
                    difficulty=q["difficulty"],
                    language=q.get("language", "en"),
                    category=q.get("category", "General Safety"),
                )
            )
            added_questions += 1
        else:
            # Ensure bank/category/text stay in sync with JSON banks
            existing_q.question_bank = q.get("question_bank", "practice")
            existing_q.question = q["question"]
            existing_q.options = json.dumps(q["options"], ensure_ascii=False)
            existing_q.correct_answer = q["correct_answer"]
            existing_q.explanation = q["explanation"]
            existing_q.difficulty = q["difficulty"]
            existing_q.category = q.get("category", "General Safety")

    added_scenarios = 0
    for s in SCENARIOS:
        if not ScamScenarios.query.filter_by(scenario_key=s["scenario_key"]).first():
            meta = {
                "title": s["title"],
                "channel": s["channel"],
                "sender": s["sender"],
                "situation": s["situation"],
                "messages": s["messages"],
            }
            db.session.add(
                ScamScenarios(
                    scenario_key=s["scenario_key"],
                    category=s["category"],
                    difficulty=s["difficulty"],
                    language=s.get("language", "en"),
                    scenario=json.dumps(meta, ensure_ascii=False),
                    options=json.dumps(s["options"], ensure_ascii=False),
                    correct_answer=s["correct_answer"],
                    explanation=s["explanation"],
                )
            )
            added_scenarios += 1

    db.session.commit()
    return {
        "articles_added": added_articles,
        "questions_added": added_questions,
        "scenarios_added": added_scenarios,
    }


def seed_demo_statistics() -> dict[str, int]:
    """Development-only fictional demonstration data (explicitly marked is_demo=True).

    Never invoked automatically in production or on normal server startup.
    """
    existing = ScanStatistics.query.filter_by(is_demo=True).count()
    if existing > 0:
        return {"scans_added": 0, "quizzes_added": 0, "note": "Demo data already present."}

    rng = random.Random(42)
    now = datetime.now(timezone.utc)
    samples = [
        ("message", "OTP / Credential Phishing", 78, "High Risk"),
        ("message", "Fake KYC Phishing", 55, "Medium Risk"),
        ("message", "No Strong Scam Indicators Detected", 8, "Low Risk"),
        ("digital_arrest", "Digital Arrest Scam (High Warning Signs)", 92, "High Risk"),
        ("url", "Possible Brand Impersonation URL", 68, "High Risk"),
        ("url", "Minimal Static Warning Signs", 12, "Low Risk"),
        ("app", "High-Risk Malicious App Indicators", 84, "High Risk"),
        ("screenshot", "Fake KYC Phishing", 48, "Medium Risk"),
        ("qr", "UPI Payment Request", 40, "Medium Risk"),
        ("audio", "Digital Arrest Scam", 74, "High Risk"),
    ]
    scans_added = 0
    for i in range(42):
        inp, cat, score, level = rng.choice(samples)
        dt = now - timedelta(days=rng.randint(0, 20), hours=rng.randint(0, 23))
        db.session.add(
            ScanStatistics(
                input_type=inp,
                scam_category=cat,
                risk_score=score,
                risk_level=level,
                scan_date=dt,
                is_demo=True,
            )
        )
        scans_added += 1

    quizzes_added = 0
    for idx in range(1, 7):
        code = f"DEMO-{idx:03d}"
        pre_pct = round(rng.uniform(35.0, 58.0), 1)
        post_pct = round(min(100.0, pre_pct + rng.uniform(22.0, 40.0)), 1)
        pre_score = max(1, int(round(pre_pct / 10)))
        post_score = max(pre_score, int(round(post_pct / 10)))
        dt_pre = now - timedelta(days=rng.randint(6, 18))
        dt_post = dt_pre + timedelta(days=rng.randint(1, 5))
        db.session.add(
            QuizResults(
                anonymous_session_code=code,
                assessment_type="pre",
                difficulty="beginner",
                score=pre_score,
                total_questions=10,
                percentage=pre_score * 10.0,
                completed_date=dt_pre,
                is_demo=True,
            )
        )
        db.session.add(
            QuizResults(
                anonymous_session_code=code,
                assessment_type="post",
                difficulty="beginner",
                score=post_score,
                total_questions=10,
                percentage=post_score * 10.0,
                completed_date=dt_post,
                is_demo=True,
            )
        )
        quizzes_added += 2

    db.session.commit()
    return {"scans_added": scans_added, "quizzes_added": quizzes_added}
