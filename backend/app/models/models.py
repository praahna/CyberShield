"""SQLAlchemy ORM database models for CyberShield.

PRIVACY BY DESIGN:
We intentionally NEVER store submitted messages, banking info, OTPs,
passwords, screenshots, audio recordings, raw URLs, or personal chats.
ScanStatistics holds only anonymous aggregate metadata. Optional verifiable
certificates store minimal verification metadata, with recipient names saved
only when explicit consent is provided.
"""

from datetime import datetime, timezone
from app.extensions import db
from app.utils.datetime_ist import format_ist_datetime


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ScanStatistics(db.Model):
    __tablename__ = "scan_statistics"

    id = db.Column(db.Integer, primary_key=True)
    input_type = db.Column(db.String(32), nullable=False, index=True)  # message, url, digital_arrest, app, screenshot, qr, audio
    scam_category = db.Column(db.String(64), nullable=False, index=True)
    risk_score = db.Column(db.Integer, nullable=False)
    risk_level = db.Column(db.String(32), nullable=False, index=True)  # Low Risk, Medium Risk, High Risk, Unable to Assess
    scan_date = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False, index=True)
    campaign = db.Column(db.String(64), nullable=True, index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "input_type": self.input_type,
            "scam_category": self.scam_category,
            "risk_score": self.risk_score,
            "risk_level": self.risk_level,
            "scan_date": self.scan_date.isoformat() if self.scan_date else None,
            "scan_date_ist": format_ist_datetime(self.scan_date) if self.scan_date else None,
            "is_demo": self.is_demo,
            "campaign": self.campaign,
        }


class QuizResults(db.Model):
    __tablename__ = "quiz_results"

    id = db.Column(db.Integer, primary_key=True)
    anonymous_session_code = db.Column(db.String(32), nullable=True, index=True)
    assessment_type = db.Column(db.String(24), nullable=False, default="practice", index=True)  # practice, pre, post
    difficulty = db.Column(db.String(24), nullable=False, default="beginner")  # beginner, intermediate, advanced
    score = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    completed_date = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False, index=True)
    weak_topics = db.Column(db.Text, nullable=True)  # JSON list of missed topic names (anonymous)
    campaign = db.Column(db.String(64), nullable=True, index=True)

    def to_dict(self) -> dict:
        import json
        topics: list[str] = []
        if self.weak_topics:
            try:
                parsed = json.loads(self.weak_topics)
                if isinstance(parsed, list):
                    topics = parsed
            except Exception:
                topics = []
        return {
            "id": self.id,
            "anonymous_session_code": self.anonymous_session_code,
            "assessment_type": self.assessment_type,
            "difficulty": self.difficulty,
            "score": self.score,
            "total_questions": self.total_questions,
            "percentage": round(self.percentage, 1),
            "completed_date": self.completed_date.isoformat() if self.completed_date else None,
            "completed_date_ist": format_ist_datetime(self.completed_date) if self.completed_date else None,
            "is_demo": self.is_demo,
            "weak_topics": topics,
            "campaign": self.campaign,
        }


class AwarenessArticles(db.Model):
    __tablename__ = "awareness_articles"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(64), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)  # JSON string holding structured sections
    language = db.Column(db.String(8), nullable=False, default="en", index=True)
    source_url = db.Column(db.String(500), nullable=True)

    def to_dict(self) -> dict:
        import json
        parsed = {}
        try:
            parsed = json.loads(self.content)
        except Exception:
            parsed = {"summary": self.content}
        return {
            "id": self.id,
            "slug": self.slug,
            "title": self.title,
            "category": self.category,
            "language": self.language,
            "source_url": self.source_url,
            **parsed,
        }


class QuizQuestions(db.Model):
    __tablename__ = "quiz_questions"

    id = db.Column(db.Integer, primary_key=True)
    question_key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    question = db.Column(db.Text, nullable=False)
    options = db.Column(db.Text, nullable=False)  # JSON list of 4 strings
    correct_answer = db.Column(db.Integer, nullable=False)  # 0-3 index
    explanation = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(24), nullable=False, index=True)  # beginner, intermediate, advanced
    language = db.Column(db.String(8), nullable=False, default="en", index=True)
    category = db.Column(db.String(64), nullable=True, index=True)
    question_bank = db.Column(db.String(24), nullable=False, default="practice", index=True)  # practice, pre, post

    def to_dict(self, include_answer: bool = True) -> dict:
        import json
        data = {
            "id": self.id,
            "question_key": self.question_key,
            "question_bank": self.question_bank or "practice",
            "question": self.question,
            "options": json.loads(self.options),
            "difficulty": self.difficulty,
            "language": self.language,
            "category": self.category or "General Safety",
        }
        if include_answer:
            data["correct_answer"] = self.correct_answer
            data["explanation"] = self.explanation
        return data


class ScamScenarios(db.Model):
    __tablename__ = "scam_scenarios"

    id = db.Column(db.Integer, primary_key=True)
    scenario_key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    category = db.Column(db.String(64), nullable=False, index=True)
    scenario = db.Column(db.Text, nullable=False)  # JSON string (title, channel, sender, messages, etc.)
    options = db.Column(db.Text, nullable=False)  # JSON list of response choices
    correct_answer = db.Column(db.Integer, nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(24), nullable=False, default="beginner", index=True)
    language = db.Column(db.String(8), nullable=False, default="en", index=True)

    def to_dict(self) -> dict:
        import json
        meta = json.loads(self.scenario)
        return {
            "id": self.id,
            "scenario_key": self.scenario_key,
            "category": self.category,
            "difficulty": self.difficulty,
            "language": self.language,
            **meta,
            "options": json.loads(self.options),
            "correct_answer": self.correct_answer,
            "explanation": self.explanation,
        }


class QuizAttempt(db.Model):
    """Server-side assessment attempt for tamper-proof quiz grading & certificate ownership.

    Only stores a SHA-256 hash of the cryptographically secure `attempt_token`.
    Never stores personal information, names, emails, or passwords.
    """
    __tablename__ = "quiz_attempts"

    id = db.Column(db.Integer, primary_key=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    assessment_type = db.Column(db.String(24), nullable=False, index=True)  # practice, pre, post
    difficulty = db.Column(db.String(24), nullable=False, default="all")
    question_bank = db.Column(db.String(24), nullable=False, default="practice")
    question_keys_json = db.Column(db.Text, nullable=False)  # JSON map { question_key: [perm indices] }
    total_questions = db.Column(db.Integer, nullable=False)
    verified_score = db.Column(db.Integer, nullable=True)
    percentage = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    quiz_result_id = db.Column(db.Integer, db.ForeignKey("quiz_results.id"), nullable=True)


class Certificates(db.Model):
    """Optional server-verified completion certificates with QR verification.

    PRIVACY & SECURITY:
    - Never exposes internal integer `id` or `attempt_id`.
    - `certificate_id` uses >=128 bits of CSPRNG randomness (Base32).
    - `attempt_id` is UNIQUE to prevent duplicate certificate issuance per attempt.
    - `recipient_name` is stored ONLY when explicit public-display consent is given.
    """
    __tablename__ = "certificates"

    id = db.Column(db.Integer, primary_key=True)
    certificate_id = db.Column(db.String(48), unique=True, nullable=False, index=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.id"), unique=True, nullable=False)
    assessment_type = db.Column(db.String(24), nullable=False)
    verified_score = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    issued_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    status = db.Column(db.String(16), nullable=False, default="valid", index=True)  # valid, revoked
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    recipient_name = db.Column(db.String(120), nullable=True)
    consent_public_display = db.Column(db.Boolean, nullable=False, default=False)
    consent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    certificate_language = db.Column(db.String(8), nullable=False, default="en")

    attempt = db.relationship("QuizAttempt", backref=db.backref("certificate", uselist=False))

    def to_public_dict(self, assessment_names: dict[str, str] | None = None) -> dict:
        """Public-safe representation (never exposes internal IDs or session codes)."""
        from app.utils.datetime_ist import format_ist_date
        names = assessment_names or {
            "practice": "Cybersecurity Awareness Practice Quiz",
            "pre": "Pre-Awareness Cybersecurity Assessment",
            "post": "Post-Awareness Cybersecurity Assessment",
        }
        is_valid = self.status == "valid"
        show_name = bool(is_valid and self.consent_public_display and self.recipient_name)
        return {
            "certificate_id": self.certificate_id,
            "status": self.status,
            "assessment_type": self.assessment_type,
            "assessment_name": names.get(self.assessment_type, "Cybersecurity Awareness Assessment"),
            "score": self.verified_score,
            "total_questions": self.total_questions,
            "percentage": round(self.percentage, 1),
            "issued_date_ist": format_ist_date(self.issued_at) if self.issued_at else None,
            "recipient_name": self.recipient_name if show_name else None,
            "consent_public_display": bool(self.consent_public_display),
            "certificate_language": self.certificate_language or "en",
            "identity_note": (
                "Completion certificate issued by CyberShield. "
                "Recipient names are self-declared and not identity-verified."
            ),
        }
