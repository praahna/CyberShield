"""Offline multilingual content loader for CyberShield dynamic modules.

Attaches reviewed Kannada (kn) and Hindi (hi) translations to Scenarios (15),
Quiz Questions (54), and Awareness Articles (20) without altering database
schemas or `correct_answer` indices. Enables instant zero-refetch language
switching in the frontend while preserving user progress and selections.
"""

import json
from pathlib import Path
from typing import Any

_I18N_DIR = Path(__file__).resolve().parent / "i18n"

_CACHE: dict[str, dict[str, Any]] = {}


def _load(filename: str) -> dict[str, Any]:
    if filename not in _CACHE:
        path = _I18N_DIR / filename
        if path.exists():
            _CACHE[filename] = json.loads(path.read_text(encoding="utf-8"))
        else:
            _CACHE[filename] = {}
    return _CACHE[filename]


def attach_scenario_i18n(scenario_dict: dict[str, Any]) -> dict[str, Any]:
    bundle = _load("scenarios_i18n.json")
    key = scenario_dict.get("scenario_key", "")
    tr = bundle.get(key)
    if tr:
        scenario_dict["translations"] = tr
    return scenario_dict


def attach_quiz_i18n(question_dict: dict[str, Any]) -> dict[str, Any]:
    bundle = _load("quiz_i18n.json")
    key = question_dict.get("question_key", "")
    tr = bundle.get(key)
    if tr:
        question_dict["translations"] = tr
    return question_dict


def attach_article_i18n(article_dict: dict[str, Any]) -> dict[str, Any]:
    bundle = _load("articles_i18n.json")
    key = article_dict.get("slug", "")
    tr = bundle.get(key)
    if tr:
        article_dict["translations"] = tr
    return article_dict
