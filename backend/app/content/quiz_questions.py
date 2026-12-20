"""60 Unique Cybersecurity Awareness Quiz Questions across 3 separate banks:

- Practice Quiz (`practice`): 30 unique questions (10 Beginner, 10 Intermediate, 10 Advanced)
- Pre-Awareness Assessment (`pre`): 15 dedicated questions (5 Beginner, 6 Intermediate, 4 Advanced)
- Post-Awareness Assessment (`post`): 15 different questions covering the same 15 learning objectives

All 60 questions include reviewed English, Kannada, and Hindi translations stored inside
`backend/app/content/quiz_banks/*.json` (and mirrored into `i18n/quiz_i18n.json`).
"""

import json
from pathlib import Path

_BANKS_DIR = Path(__file__).resolve().parent / "quiz_banks"


def _load_bank(filename: str) -> list[dict]:
    items = json.loads((_BANKS_DIR / filename).read_text(encoding="utf-8"))
    normalized: list[dict] = []
    for raw in items:
        en = raw["en"]
        normalized.append({
            "question_key": raw["question_key"],
            "question_bank": raw["question_bank"],
            "objective": raw.get("objective"),
            "difficulty": raw["difficulty"],
            "category": raw["category"],
            "language": "en",
            "question": en["question"],
            "options": en["options"],
            "correct_answer": raw["correct_answer"],
            "explanation": en["explanation"],
        })
    return normalized


PRACTICE_QUESTIONS: list[dict] = _load_bank("practice_bank.json")
PRE_QUESTIONS: list[dict] = _load_bank("pre_bank.json")
POST_QUESTIONS: list[dict] = _load_bank("post_bank.json")
QUIZ_QUESTIONS: list[dict] = PRACTICE_QUESTIONS + PRE_QUESTIONS + POST_QUESTIONS
