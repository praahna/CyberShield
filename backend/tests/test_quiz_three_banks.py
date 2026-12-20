"""Tests for the 3-bank Quiz module (30 Practice, 15 Pre, 15 Post) & comparison."""

import json
import random
import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import TestConfig
from app import create_app
from app.content.quiz_questions import POST_QUESTIONS, PRACTICE_QUESTIONS, PRE_QUESTIONS, QUIZ_QUESTIONS
from app.content.seed import seed_educational_content
from app.extensions import db
from app.models import QuizResults
from app.routes.api import _shuffle_question_options


def test_three_separate_banks_zero_duplicates_all_12_topics():
    assert len(PRACTICE_QUESTIONS) == 30
    assert len(PRE_QUESTIONS) == 15
    assert len(POST_QUESTIONS) == 15
    assert len(QUIZ_QUESTIONS) == 60

    all_keys = [q["question_key"] for q in QUIZ_QUESTIONS]
    assert len(set(all_keys)) == 60

    norm_texts = [re.sub(r"\W+", " ", q["question"].lower()).strip() for q in QUIZ_QUESTIONS]
    assert len(set(norm_texts)) == 60

    prac_keys = {q["question_key"] for q in PRACTICE_QUESTIONS}
    pre_keys = {q["question_key"] for q in PRE_QUESTIONS}
    post_keys = {q["question_key"] for q in POST_QUESTIONS}
    assert prac_keys.isdisjoint(pre_keys)
    assert prac_keys.isdisjoint(post_keys)
    assert pre_keys.isdisjoint(post_keys)

    # Pre and Post match identical 15 learning objectives & difficulty distribution
    assert {q["objective"] for q in PRE_QUESTIONS} == {q["objective"] for q in POST_QUESTIONS}
    assert len({q["category"] for q in QUIZ_QUESTIONS}) == 12


def test_option_shuffling_preserves_correct_answer_across_languages():
    q = {
        "question_key": "test_01",
        "options": ["Wrong A", "Right B", "Wrong C", "Wrong D"],
        "correct_answer": 1,
        "translations": {
            "kn": {"options": ["ತಪ್ಪು A", "ಸರಿ B", "ತಪ್ಪು C", "ತಪ್ಪು D"]},
            "hi": {"options": ["गलत A", "सही B", "गलत C", "गलत D"]},
        },
    }
    rng = random.Random(99)
    for _ in range(10):
        shuf = _shuffle_question_options(q, rng)
        idx = shuf["correct_answer"]
        assert shuf["options"][idx] == "Right B"
        assert shuf["translations"]["kn"]["options"][idx] == "ಸರಿ B"
        assert shuf["translations"]["hi"]["options"][idx] == "सही B"
    # Original input dict must never be mutated!
    assert q["correct_answer"] == 1
    assert q["options"][1] == "Right B"


def test_quiz_api_serves_disjoint_banks_and_compares_pos_zero_neg():
    app = create_app(TestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        seed_educational_content()

        prac = client.get("/api/quiz?mode=practice&limit=10").get_json()
        pre = client.get("/api/quiz?mode=pre").get_json()
        post = client.get("/api/quiz?mode=post").get_json()

        assert prac["total"] == 10
        assert pre["total"] == 15
        assert post["total"] == 15
        assert pre["session_code"] and pre["session_code"].startswith("CS-")
        assert prac["bank_counts"] == {"practice": 30, "pre": 15, "post": 15}

        pre_set = {q["question_key"] for q in pre["questions"]}
        post_set = {q["question_key"] for q in post["questions"]}
        prac_set = {q["question_key"] for q in prac["questions"]}
        assert pre_set.isdisjoint(post_set)
        assert prac_set.isdisjoint(pre_set)
        assert prac_set.isdisjoint(post_set)

        # Positive improvement
        code_pos = "CS-POS001"
        client.post("/api/quiz/result", json={
            "anonymous_session_code": code_pos, "assessment_type": "pre",
            "difficulty": "all", "score": 6, "total_questions": 15,
            "weak_topics": ["Phishing", "OTP Fraud"],
        })
        res_pos = client.post("/api/quiz/result", json={
            "anonymous_session_code": code_pos, "assessment_type": "post",
            "difficulty": "all", "score": 12, "total_questions": 15,
            "weak_topics": ["OTP Fraud"],
        }).get_json()
        assert res_pos["comparison"]["improvement"] == 40.0
        assert res_pos["comparison"]["trend"] == "positive"
        assert res_pos["comparison"]["pre_weak_topics"] == ["Phishing", "OTP Fraud"]

        # Zero improvement
        code_zero = "CS-ZER001"
        client.post("/api/quiz/result", json={
            "anonymous_session_code": code_zero, "assessment_type": "pre",
            "difficulty": "all", "score": 9, "total_questions": 15,
        })
        res_zero = client.post("/api/quiz/result", json={
            "anonymous_session_code": code_zero, "assessment_type": "post",
            "difficulty": "all", "score": 9, "total_questions": 15,
        }).get_json()
        assert res_zero["comparison"]["improvement"] == 0.0
        assert res_zero["comparison"]["trend"] == "zero"

        # Negative improvement
        code_neg = "CS-NEG001"
        client.post("/api/quiz/result", json={
            "anonymous_session_code": code_neg, "assessment_type": "pre",
            "difficulty": "all", "score": 12, "total_questions": 15,
        })
        res_neg = client.post("/api/quiz/result", json={
            "anonymous_session_code": code_neg, "assessment_type": "post",
            "difficulty": "all", "score": 9, "total_questions": 15,
        }).get_json()
        assert res_neg["comparison"]["improvement"] == -20.0
        assert res_neg["comparison"]["trend"] == "negative"

        # Dashboard statistics reflect saved quiz records cleanly
        stats = client.get("/api/statistics?range=all").get_json()
        assert stats["totals"]["completed_quizzes"] == 6
        assert stats["charts"]["pre_vs_post"]["pre_count"] == 3
        assert stats["charts"]["pre_vs_post"]["post_count"] == 3


def test_migration_preserves_existing_quiz_results():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        old = QuizResults(
            anonymous_session_code="CS-LEGACY",
            assessment_type="pre",
            difficulty="beginner",
            score=7,
            total_questions=10,
            percentage=70.0,
            is_demo=False,
        )
        db.session.add(old)
        db.session.commit()
        old_id = old.id

        # Re-running seed syncs 60 quiz bank rows WITHOUT removing existing QuizResults!
        seed_educational_content()
        kept = db.session.get(QuizResults, old_id)
        assert kept is not None
        assert kept.anonymous_session_code == "CS-LEGACY"
        assert kept.percentage == 70.0
