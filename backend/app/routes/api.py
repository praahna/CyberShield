"""CyberShield REST API Blueprint.

PRIVACY GUARANTEE:
Endpoints never store raw messages, URLs, OTPs, screenshots, or audio files.
Media uploads use secure temporary paths deleted immediately upon completion.
"""

import random
from datetime import datetime, timedelta, timezone
from flask import Blueprint, current_app, jsonify, request, send_file, session

from app.content.i18n_loader import (
    attach_article_i18n,
    attach_quiz_i18n,
    attach_scenario_i18n,
)
from app.extensions import db, limiter
from app.models import (
    AwarenessArticles,
    Certificates,
    QuizAttempt,
    QuizQuestions,
    QuizResults,
    ScamScenarios,
    ScanStatistics,
)
from app.services.certificate_service import (
    ASSESSMENT_NAMES,
    build_verification_url,
    generate_attempt_token,
    generate_certificate_id,
    generate_certificate_pdf_with_meta,
    generate_qr_data_url,
    hash_attempt_token,
    is_valid_certificate_id,
    resolve_verification_base_url,
    verify_admin_token,
)
from app.detection.app_checker import check_app_safety
from app.detection.digital_arrest_detector import analyze_digital_arrest
from app.detection.message_scanner import scan_message
from app.detection.risk_engine import RiskAssessment, unable_to_assess
from app.detection.url_scanner import analyze_url
from app.services import cloud_ai
from app.services.audio_service import get_audio_status, transcribe_audio
from app.services.chatbot_service import ask_shieldbot, get_gemini_status
from app.services.ocr_service import extract_text_from_image, get_ocr_status
from app.services.pdf_service import generate_risk_report_pdf, generate_statistics_report_pdf
from app.services.qr_service import decode_qr_from_image
from app.services.translation_service import get_translation_status, translate_text
from app.utils.datetime_ist import (
    format_ist_date,
    format_ist_datetime,
    ist_day_sort_key,
    ist_range_cutoff_utc,
    utc_now,
)
from app.utils.validators import (
    temporary_upload,
    validate_audio_upload,
    validate_image_upload,
    validate_text_input,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")

VALID_INPUT_TYPES = {
    "message", "url", "digital_arrest", "app", "screenshot", "qr", "audio",
}


def _clean_campaign(raw: object) -> str | None:
    if raw is None:
        return None
    clean = str(raw).strip()[:64]
    return clean or None


def _record_scan_stat(assessment: RiskAssessment, campaign: str | None = None) -> None:
    """Persist ONLY anonymous aggregate statistics (never raw user content)."""
    if assessment.risk_level == "Unable to Assess" or assessment.risk_score is None:
        return
    try:
        stat = ScanStatistics(
            input_type=assessment.input_type if assessment.input_type in VALID_INPUT_TYPES else "message",
            scam_category=(assessment.suspected_category or "General")[:64],
            risk_score=int(assessment.risk_score),
            risk_level=assessment.risk_level,
            is_demo=False,
            campaign=_clean_campaign(campaign),
        )
        db.session.add(stat)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        try:
            current_app.logger.warning("Failed to record scan statistic (%s)", type(exc).__name__)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 1. Health & Service Capability Status
# ---------------------------------------------------------------------------
@api_bp.route("/health", methods=["GET"])
def health():
    db_ok = True
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        db_ok = False

    ocr_status = get_ocr_status(current_app.config.get("TESSERACT_CMD", ""))
    audio_status = get_audio_status(
        current_app.config.get("WHISPER_MODEL", "medium"),
        preferred_device=current_app.config.get("WHISPER_DEVICE", "cuda"),
        preferred_compute=current_app.config.get("WHISPER_COMPUTE_TYPE", "int8_float16"),
        beam_size=current_app.config.get("WHISPER_BEAM_SIZE", 5),
    )
    translation_status = get_translation_status(
        current_app.config.get("TRANSLATION_MODEL", "JustFrederik/nllb-200-distilled-600M-ct2-int8")
    )
    gemini_status = get_gemini_status(
        enabled=current_app.config.get("GEMINI_ENABLED", False),
        api_key=current_app.config.get("GEMINI_API_KEY", ""),
        model=current_app.config.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    )

    if cloud_ai.READY:
        audio_status.update(available=bool(audio_status.get("ffmpeg_installed")),
                            configured_model=cloud_ai.VOICE, preferred_device="Cloudflare", reason=None)
        translation_status.update(available=True, repo_id=cloud_ai.MODEL, reason=None,
                                  supported_pairs=[a + "->" + b for a in cloud_ai.LANG for b in cloud_ai.LANG if a != b])
    return jsonify({
        "cloudflare_configured": cloud_ai.READY,
        "status": "ok" if db_ok else "degraded",
        "service": "CyberShield API",
        "version": "1.0.0",
        "database_connected": db_ok,
        "capabilities": {
            "ocr": {
                "available": ocr_status.get("available", False),
                "installed_languages": ocr_status.get("installed_languages", []),
                "missing_cybershield_langs": ocr_status.get("missing_cybershield_langs", ["eng", "kan", "hin"]),
                "reason": ocr_status.get("reason"),
            },
            "audio_transcription": {
                "available": audio_status.get("available", False),
                "ffmpeg_installed": audio_status.get("ffmpeg_installed", False),
                "configured_model": audio_status.get("configured_model", "medium"),
                "preferred_device": audio_status.get("preferred_device", "cuda"),
                "active_device": audio_status.get("active_device"),
                "active_compute_type": audio_status.get("active_compute_type"),
                "beam_size": audio_status.get("beam_size", 5),
                "cuda_available": audio_status.get("cuda_available", False),
                "fallback_reason": audio_status.get("fallback_reason"),
                "multilingual": audio_status.get("multilingual", True),
                "reason": audio_status.get("reason"),
            },
            "translation": {
                "available": translation_status.get("available", False),
                "repo_id": translation_status.get("repo_id"),
                "supported_pairs": translation_status.get("supported_pairs", []),
                "offline": not cloud_ai.READY,
                "reason": translation_status.get("reason"),
            },
            "qr_opencv": {"available": True},
            "gemini_ai_chatbot": gemini_status,
        },
    }), 200 if db_ok else 503


# ---------------------------------------------------------------------------
# 2. Message & Email Scanner (also handles reviewed OCR/audio/QR text)
# ---------------------------------------------------------------------------
@api_bp.route("/scan", methods=["POST"])
@limiter.limit("60 per minute")
def scan_text():
    payload = request.get_json(silent=True) or {}
    text, err = validate_text_input(
        payload.get("text"),
        max_length=current_app.config.get("MAX_TEXT_LENGTH", 10000),
    )
    if err:
        result = unable_to_assess("message", err)
        return jsonify(result.to_dict()), 400

    # Allow callers reviewing OCR/audio/QR output to tag the true source type
    # so the single user action is counted accurately WITHOUT double-counting.
    source_type = str(payload.get("input_type") or "message").strip().lower()
    if source_type not in VALID_INPUT_TYPES:
        source_type = "message"

    result = scan_message(text, input_type=source_type)

    # Optional dual-transcript analysis: merge indicators from translated_text
    # WITHOUT double-counting any rule_id (keeps highest weight per unique rule_id).
    raw_translated = payload.get("translated_text")
    if isinstance(raw_translated, str) and raw_translated.strip():
        clean_tr, tr_err = validate_text_input(
            raw_translated,
            max_length=current_app.config.get("MAX_TEXT_LENGTH", 10000),
        )
        if clean_tr and not tr_err and clean_tr.lower() != text.lower():
            tr_result = scan_message(clean_tr, input_type=source_type)
            from app.detection.risk_engine import classify_risk, compute_risk_score
            merged = list(result.indicators) + list(tr_result.indicators)
            new_score, deduped = compute_risk_score(merged)
            # Keep the higher-evidence assessment's category/recommendations without doubling scores
            if tr_result.risk_score is not None and (result.risk_score is None or tr_result.risk_score > result.risk_score):
                result.suspected_category = tr_result.suspected_category
                # Merge recommendations uniquely
                seen_r = set(result.recommendations)
                for r_item in tr_result.recommendations:
                    if r_item not in seen_r:
                        result.recommendations.append(r_item)
                        seen_r.add(r_item)
            result.risk_score = new_score
            result.risk_level = classify_risk(new_score)
            result.indicators = deduped
            result.metadata["dual_transcript_analyzed"] = True
            result.metadata["original_risk_score"] = scan_message(text, input_type=source_type).risk_score
            result.metadata["translated_risk_score"] = tr_result.risk_score

    _record_scan_stat(result)
    return jsonify(result.to_dict()), 200


# ---------------------------------------------------------------------------
# 3. Static URL Scanner (never fetches submitted URLs)
# ---------------------------------------------------------------------------
@api_bp.route("/url", methods=["POST"])
@limiter.limit("60 per minute")
def scan_url():
    payload = request.get_json(silent=True) or {}
    raw_url = payload.get("url")
    result = analyze_url(raw_url if isinstance(raw_url, str) else None)
    if result.risk_level == "Unable to Assess":
        return jsonify(result.to_dict()), 400

    # Support tagging URL coming from a QR decode without double-counting
    source_type = str(payload.get("input_type") or "url").strip().lower()
    if source_type == "qr":
        result.input_type = "qr"

    _record_scan_stat(result)
    return jsonify(result.to_dict()), 200


# ---------------------------------------------------------------------------
# 4. Digital Arrest Scam Detector
# ---------------------------------------------------------------------------
@api_bp.route("/digital-arrest", methods=["POST"])
@limiter.limit("60 per minute")
def digital_arrest():
    payload = request.get_json(silent=True) or {}
    text, err = validate_text_input(
        payload.get("text"),
        max_length=current_app.config.get("MAX_TEXT_LENGTH", 10000),
    )
    if err:
        return jsonify(unable_to_assess("digital_arrest", err).to_dict()), 400

    result = analyze_digital_arrest(text)
    _record_scan_stat(result)
    return jsonify(result.to_dict()), 200


# ---------------------------------------------------------------------------
# 5. App Safety Checker
# ---------------------------------------------------------------------------
@api_bp.route("/app-check", methods=["POST"])
@limiter.limit("60 per minute")
def app_check():
    payload = request.get_json(silent=True) or {}
    result = check_app_safety(payload)
    if result.risk_level == "Unable to Assess":
        return jsonify(result.to_dict()), 400
    _record_scan_stat(result)
    return jsonify(result.to_dict()), 200


# ---------------------------------------------------------------------------
# 6. Screenshot OCR Scanner (extraction only — no double counting!)
# ---------------------------------------------------------------------------
@api_bp.route("/screenshot", methods=["POST"])
@limiter.limit("20 per minute")
def screenshot_ocr():
    file = request.files.get("file")
    ext, err = validate_image_upload(
        file,
        max_dimension=current_app.config.get("MAX_IMAGE_DIMENSION", 4096),
    )
    if err or not ext or not file:
        return jsonify({
            "ok": False,
            "error": err or "Invalid image upload.",
            "risk_level": "Unable to Assess",
        }), 400

    raw_langs = request.form.get("languages", "eng")
    languages = [l.strip().lower() for l in raw_langs.split(",") if l.strip()]
    auto_analyze = request.form.get("analyze", "false").lower() == "true"

    with temporary_upload(file, suffix=ext) as tmp_path:
        ocr_result = extract_text_from_image(
            tmp_path,
            languages=languages,
            tesseract_cmd=current_app.config.get("TESSERACT_CMD", ""),
        )

    if not ocr_result.get("ok"):
        status_code = 503 if ocr_result.get("unavailable") else 422
        return jsonify({
            **ocr_result,
            "extraction_status": "unable",
            "risk_level": "Unable to Assess",
            "temporary_file_deleted": True,
            "assessment": unable_to_assess(
                "screenshot",
                ocr_result.get("error", "Unable to read this screenshot clearly. Please upload a clearer image or enter the message manually."),
            ).to_dict(),
        }), status_code

    extracted_text = ocr_result.get("text", "").strip()
    if not extracted_text:
        return jsonify({
            "ok": False,
            "extraction_status": "unable",
            "error": "Unable to read this screenshot clearly. Please upload a clearer image or enter the message manually.",
            "risk_level": "Unable to Assess",
            "temporary_file_deleted": True,
            "assessment": unable_to_assess(
                "screenshot",
                "OCR completed but detected no readable text in this image.",
            ).to_dict(),
        }), 422

    response = {
        "ok": True,
        "extraction_status": ocr_result.get("extraction_status", "success"),
        "extracted_text": extracted_text,
        "used_languages": ocr_result.get("used_languages", []),
        "detected_languages": ocr_result.get("detected_languages", []),
        "detected_language_labels": ocr_result.get("detected_language_labels", []),
        "missing_languages": ocr_result.get("missing_languages", []),
        "character_count": ocr_result.get("character_count", len(extracted_text)),
        "ocr_confidence": ocr_result.get("ocr_confidence", 0.0),
        "quality_score": ocr_result.get("quality_score", 0.0),
        "quality_metrics": ocr_result.get("quality_metrics", {}),
        "image_metrics": ocr_result.get("image_metrics", {}),
        "preprocessing_used": ocr_result.get("preprocessing_used"),
        "psm_used": ocr_result.get("psm_used"),
        "auto_detect_used": ocr_result.get("auto_detect_used", False),
        "uncertain_words": ocr_result.get("uncertain_words", []),
        "quality_warnings": ocr_result.get("quality_warnings", []),
        "temporary_file_deleted": True,
    }
    if auto_analyze:
        assessment = scan_message(extracted_text, input_type="screenshot")
        _record_scan_stat(assessment)
        response["assessment"] = assessment.to_dict()

    return jsonify(response), 200


# ---------------------------------------------------------------------------
# 7. QR Code Scanner (OpenCV decoding — never opens links/initiates payments)
# ---------------------------------------------------------------------------
@api_bp.route("/qr", methods=["POST"])
@limiter.limit("30 per minute")
def scan_qr():
    file = request.files.get("file")
    ext, err = validate_image_upload(
        file,
        max_dimension=current_app.config.get("MAX_IMAGE_DIMENSION", 4096),
    )
    if err or not ext or not file:
        return jsonify({
            "ok": False,
            "error": err or "Invalid QR image upload.",
            "risk_level": "Unable to Assess",
        }), 400

    with temporary_upload(file, suffix=ext) as tmp_path:
        decoded = decode_qr_from_image(tmp_path)

    if not decoded.get("ok"):
        return jsonify({
            **decoded,
            "risk_level": "Unable to Assess",
            "temporary_file_deleted": True,
        }), 422

    # Note: Do NOT record ScanStatistics here because the user inspects first
    # and then triggers analysis (/api/url or /api/scan with input_type='qr'),
    # avoiding double-counting!
    decoded["temporary_file_deleted"] = True
    return jsonify(decoded), 200


# ---------------------------------------------------------------------------
# 8. Voice Scam Checker (Faster Whisper local multilingual + offline translation)
# ---------------------------------------------------------------------------
@api_bp.route("/audio", methods=["POST"])
@limiter.limit("15 per minute")
def analyze_audio():
    file = request.files.get("file")
    ext, err = validate_audio_upload(file)
    if err or not ext or not file:
        return jsonify({
            "ok": False,
            "transcription_status": "error",
            "error": err or "Invalid audio upload.",
            "risk_level": "Unable to Assess",
        }), 400

    lang_hint = (request.form.get("language") or "auto").strip().lower()
    target_lang = (request.form.get("target_language") or "").strip().lower()
    auto_analyze = request.form.get("analyze", "false").lower() == "true"

    if cloud_ai.READY and request.headers.get("X-Cloud-Consent") != "yes":
        return jsonify(ok=False, error="Cloud audio processing needs consent."), 400
    with temporary_upload(file, suffix=ext) as tmp_path:
        tx_result = (cloud_ai.transcribe if cloud_ai.READY else transcribe_audio)(
            tmp_path,
            language=lang_hint,
            model_name=current_app.config.get("WHISPER_MODEL", "medium"),
            device=current_app.config.get("WHISPER_DEVICE", "cuda"),
            compute_type=current_app.config.get("WHISPER_COMPUTE_TYPE", "int8_float16"),
            beam_size=current_app.config.get("WHISPER_BEAM_SIZE", 5),
            max_seconds=current_app.config.get("MAX_AUDIO_SECONDS", 60),
        )

    if not tx_result.get("ok"):
        status_code = 503 if tx_result.get("unavailable") else 422
        return jsonify({
            **tx_result,
            "temporary_file_deleted": True,
            "risk_level": "Unable to Assess",
        }), status_code

    transcript = tx_result.get("text", "").strip()
    if not transcript:
        return jsonify({
            "ok": False,
            "no_speech": True,
            "transcription_status": "no_speech",
            "error": "No speech detected in this recording. Please ensure the audio is clear and contains spoken words.",
            "temporary_file_deleted": True,
            "risk_level": "Unable to Assess",
        }), 422

    detected_lang = tx_result.get("detected_language") or "en"
    translation_info = None
    if (
        current_app.config.get("TRANSLATION_ENABLED", True)
        and target_lang in {"en", "kn", "hi"}
        and tx_result.get("transcription_status") != "unreliable"
    ):
        translation_info = (cloud_ai.translate if cloud_ai.READY else translate_text)(
            transcript,
            source_lang=detected_lang if detected_lang in {"en", "kn", "hi"} else (lang_hint if lang_hint in {"en", "kn", "hi"} else "en"),
            target_lang=target_lang,
            repo_id=current_app.config.get("TRANSLATION_MODEL", "JustFrederik/nllb-200-distilled-600M-ct2-int8"),
        )

    response = {
        "ok": True,
        "transcription_status": tx_result.get("transcription_status", "success"),
        "transcript": transcript,
        "selected_language": tx_result.get("selected_language", lang_hint),
        "detected_language": detected_lang,
        "detected_language_label": tx_result.get("detected_language_label", detected_lang),
        "language_probability": tx_result.get("language_probability"),
        "auto_detected": tx_result.get("auto_detected", lang_hint == "auto"),
        "duration_seconds": tx_result.get("duration_seconds"),
        "model_used": tx_result.get("model_used"),
        "active_device": tx_result.get("active_device"),
        "active_compute_type": tx_result.get("active_compute_type"),
        "beam_size_used": tx_result.get("beam_size_used"),
        "fallback_reason": tx_result.get("fallback_reason"),
        "preprocessed_16khz_mono": tx_result.get("preprocessed_16khz_mono", False),
        "reliability": tx_result.get("reliability", {}),
        "unreliable_message": tx_result.get("unreliable_message"),
        "translation": translation_info,
        "temporary_file_deleted": True,
    }
    if auto_analyze and tx_result.get("transcription_status") != "unreliable":
        assessment = scan_message(transcript, input_type="audio")
        _record_scan_stat(assessment)
        response["assessment"] = assessment.to_dict()

    return jsonify(response), 200


# ---------------------------------------------------------------------------
# 8b. Offline Multilingual Translation (en <-> kn <-> hi)
# ---------------------------------------------------------------------------
@api_bp.route("/translate", methods=["POST"])
@limiter.limit("30 per minute")
def translate_endpoint():
    payload = request.get_json(silent=True) or {}
    text, err = validate_text_input(payload.get("text"), max_length=5000)
    if err:
        return jsonify({"ok": False, "error": err}), 400
    src = str(payload.get("source_lang") or "en").strip().lower()
    tgt = str(payload.get("target_lang") or "en").strip().lower()
    if cloud_ai.READY and request.headers.get("X-Cloud-Consent") != "yes":
        return jsonify(ok=False, error="Cloud translation needs consent."), 400
    res = (cloud_ai.translate if cloud_ai.READY else translate_text)(
        text,
        source_lang=src,
        target_lang=tgt,
        repo_id=current_app.config.get("TRANSLATION_MODEL", "JustFrederik/nllb-200-distilled-600M-ct2-int8"),
    )
    status = 200 if res.get("ok") else (503 if res.get("unavailable") else 400)
    return jsonify(res), status


# ---------------------------------------------------------------------------
# 9. ShieldBot AI Chatbot (Gemini API + Local FAQ fallback)
# ---------------------------------------------------------------------------
@api_bp.route("/chatbot", methods=["POST"])
@limiter.limit("30 per minute")
def chatbot():
    payload = request.get_json(silent=True) or {}
    message, err = validate_text_input(payload.get("message"), max_length=1500)
    if err:
        return jsonify({"error": err}), 400

    language = str(payload.get("language") or "en").strip().lower()
    if language not in {"en", "kn", "hi"}:
        language = "en"

    raw_history = payload.get("history")
    history = raw_history if isinstance(raw_history, list) else []

    if cloud_ai.READY:
        if request.headers.get("X-Cloud-Consent") == "yes":
            try:
                return jsonify(cloud_ai.chat(message, language, history)), 200
            except Exception:
                current_app.logger.warning("Cloud chat unavailable. Using local FAQ.")
        return jsonify(ask_shieldbot(message=message, language=language, enabled=False)), 200
    reply = ask_shieldbot(
        message=message,
        language=language,
        enabled=current_app.config.get("GEMINI_ENABLED", False),
        api_key=current_app.config.get("GEMINI_API_KEY", ""),
        model=current_app.config.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        history=history,
    )
    return jsonify(reply), 200


# ---------------------------------------------------------------------------
# 10. Interactive Quiz (3 Separate Banks: 30 Practice, 15 Pre, 15 Post)
# ---------------------------------------------------------------------------
def _shuffle_question_options(q_dict: dict, rng: random.Random) -> dict:
    """Shuffle options identically across EN, KN, and HI while updating `correct_answer`."""
    import copy
    item = copy.deepcopy(q_dict)
    opts = item.get("options") or []
    n = len(opts)
    if n < 2:
        return item
    perm = list(range(n))
    rng.shuffle(perm)
    orig_correct = int(item.get("correct_answer", 0))
    item["options"] = [opts[i] for i in perm]
    if 0 <= orig_correct < n:
        item["correct_answer"] = perm.index(orig_correct)
    tr = item.get("translations") or {}
    for lang_data in tr.values():
        tr_opts = lang_data.get("options") or []
        if len(tr_opts) == n:
            lang_data["options"] = [tr_opts[i] for i in perm]
    return item


def _generate_session_code() -> str:
    """Generate a short, anonymous session code without storing personal identity."""
    import secrets
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "CS-" + "".join(secrets.choice(alphabet) for _ in range(6))


@api_bp.route("/quiz", methods=["GET"])
def get_quiz():
    mode = (request.args.get("mode") or "practice").strip().lower()
    if mode not in {"practice", "pre", "post"}:
        mode = "practice"
    difficulty = (request.args.get("difficulty") or "all").strip().lower()

    query = QuizQuestions.query.filter_by(question_bank=mode)
    if mode == "practice" and difficulty in {"beginner", "intermediate", "advanced"}:
        query = query.filter_by(difficulty=difficulty)

    all_rows = query.all()
    rng = random.SystemRandom()

    if mode == "practice":
        limit = min(30, max(1, request.args.get("limit", default=10, type=int)))
        selected = list(all_rows)
        rng.shuffle(selected)
        selected = selected[:limit]
        session_code = None
    elif mode == "pre":
        # Dedicated 15-question Pre-Awareness bank (all 15 questions, shuffled options)
        selected = sorted(all_rows, key=lambda q: q.question_key)
        rng.shuffle(selected)
        session_code = (request.args.get("session_code") or "").strip().upper()[:24] or _generate_session_code()
    else:
        # Dedicated 15-question Post-Awareness bank (zero overlap with Pre or Practice)
        selected = sorted(all_rows, key=lambda q: q.question_key)
        rng.shuffle(selected)
        session_code = (request.args.get("session_code") or "").strip().upper()[:24] or None

    questions_payload = [
        _shuffle_question_options(attach_quiz_i18n(q.to_dict(include_answer=True)), rng)
        for q in selected
    ]

    # Create a server-side QuizAttempt record storing the exact option permutations
    # so subsequent verified submissions are graded strictly on the backend.
    import json
    perm_map: dict[str, list[int]] = {}
    orig_by_key = {q.question_key: json.loads(q.options) for q in selected}
    for qp in questions_payload:
        qk = qp["question_key"]
        orig_opts = orig_by_key.get(qk) or []
        perm_map[qk] = [orig_opts.index(opt) if opt in orig_opts else i for i, opt in enumerate(qp.get("options") or [])]

    attempt_token = generate_attempt_token()
    attempt = QuizAttempt(
        token_hash=hash_attempt_token(attempt_token),
        assessment_type=mode,
        difficulty="all" if mode in {"pre", "post"} else difficulty,
        question_bank=mode,
        question_keys_json=json.dumps(perm_map, ensure_ascii=False),
        total_questions=len(questions_payload),
    )
    db.session.add(attempt)
    db.session.commit()

    # Store attempt ownership strictly inside HttpOnly signed Flask session cookie
    # so mobile refreshes/app switches recover issuance eligibility securely.
    session["cs_attempt_token"] = attempt_token

    bank_counts = {
        "practice": QuizQuestions.query.filter_by(question_bank="practice").count(),
        "pre": QuizQuestions.query.filter_by(question_bank="pre").count(),
        "post": QuizQuestions.query.filter_by(question_bank="post").count(),
    }

    return jsonify({
        "mode": mode,
        "difficulty": "all" if mode in {"pre", "post"} else difficulty,
        "total": len(questions_payload),
        "session_code": session_code,
        "attempt_token": attempt_token,
        "bank_counts": bank_counts,
        "questions": questions_payload,
    }), 200


def _get_attempt_token(payload: dict | None = None) -> str:
    """Resolve attempt ownership proof from explicit token, header, or HttpOnly server session."""
    if payload:
        explicit = str(payload.get("attempt_token") or "").strip()
        if explicit:
            return explicit
    hdr = request.headers.get("X-Attempt-Token", "").strip()
    if hdr:
        return hdr
    return str(session.get("cs_attempt_token") or "").strip()


@api_bp.route("/quiz/result", methods=["POST"])
@limiter.limit("30 per minute")
def submit_quiz_result():
    import json
    payload = request.get_json(silent=True) or {}
    raw_answers = payload.get("answers")
    # Use session cookie for quiz submission when answers are provided (verified grading path)
    # or when explicit token/header is passed; legacy score-only POSTs remain unverified & never
    # grant certificate issuance eligibility.
    explicit_token = str(payload.get("attempt_token") or request.headers.get("X-Attempt-Token") or "").strip()
    attempt_token = explicit_token or (str(session.get("cs_attempt_token") or "").strip() if isinstance(raw_answers, dict) else "")
    verified_attempt = False
    attempt_obj: QuizAttempt | None = None

    if attempt_token:
        # Secure server-side verification path: NEVER trust frontend score/percentage!
        attempt_obj = QuizAttempt.query.filter_by(token_hash=hash_attempt_token(attempt_token)).first()
        if not attempt_obj:
            return jsonify({"error": "Invalid or unrecognized assessment attempt token."}), 403

        if attempt_obj.completed_at is not None and attempt_obj.quiz_result_id is not None:
            # Idempotent: return existing verified result without double-counting
            existing_rec = db.session.get(QuizResults, attempt_obj.quiz_result_id)
            return jsonify({
                "saved": True,
                "verified_attempt": True,
                "session_code": existing_rec.anonymous_session_code if existing_rec else None,
                "result": existing_rec.to_dict() if existing_rec else None,
                "comparison": None,
            }), 200

        if not isinstance(raw_answers, dict):
            return jsonify({"error": "Complete assessment answers are required for verified submission."}), 400

        perm_map: dict[str, list[int]] = json.loads(attempt_obj.question_keys_json)
        expected_keys = list(perm_map.keys())
        missing = [k for k in expected_keys if k not in raw_answers or raw_answers[k] is None]
        if missing:
            return jsonify({
                "error": f"Assessment is incomplete ({len(expected_keys) - len(missing)}/{len(expected_keys)} answered)."
            }), 400

        q_rows = {
            q.question_key: q
            for q in QuizQuestions.query.filter(QuizQuestions.question_key.in_(expected_keys)).all()
        }
        computed_score = 0
        weak_set: list[str] = []
        for qk in expected_keys:
            q_row = q_rows.get(qk)
            if not q_row:
                continue
            try:
                displayed_idx = int(raw_answers[qk])
            except (TypeError, ValueError):
                return jsonify({"error": "Invalid answer selection submitted."}), 400
            perm = perm_map.get(qk) or []
            if not (0 <= displayed_idx < len(perm)):
                return jsonify({"error": "Answer index out of range."}), 400
            original_idx = perm[displayed_idx]
            if original_idx == q_row.correct_answer:
                computed_score += 1
            elif q_row.category and q_row.category not in weak_set:
                weak_set.append(q_row.category)

        assessment_type = attempt_obj.assessment_type
        difficulty = attempt_obj.difficulty
        score = computed_score
        total_questions = attempt_obj.total_questions
        percentage = round((score / total_questions) * 100.0, 1) if total_questions else 0.0
        weak_topics = weak_set[:15]
        verified_attempt = True
    else:
        # Legacy anonymous statistics path (cannot issue verifiable certificates)
        assessment_type = str(payload.get("assessment_type") or "practice").strip().lower()
        if assessment_type not in {"practice", "pre", "post"}:
            assessment_type = "practice"

        difficulty = str(payload.get("difficulty") or "all").strip().lower()
        if difficulty not in {"beginner", "intermediate", "advanced", "all"}:
            difficulty = "all"

        try:
            score = int(payload.get("score"))
            total_questions = int(payload.get("total_questions"))
        except (TypeError, ValueError):
            return jsonify({"error": "Valid integer score and total_questions are required."}), 400

        if total_questions <= 0 or score < 0 or score > total_questions:
            return jsonify({"error": "Score must be between 0 and total_questions."}), 400

        raw_weak = payload.get("weak_topics")
        weak_topics = []
        if isinstance(raw_weak, list):
            seen = set()
            for t_name in raw_weak:
                clean = str(t_name or "").strip()[:64]
                if clean and clean not in seen:
                    seen.add(clean)
                    weak_topics.append(clean)
            weak_topics = weak_topics[:15]

        percentage = round((score / total_questions) * 100.0, 1)

    session_code = (payload.get("anonymous_session_code") or "").strip().upper()[:24] or None
    if assessment_type == "pre" and not session_code:
        session_code = _generate_session_code()

    campaign = _clean_campaign(payload.get("campaign"))
    record = QuizResults(
        anonymous_session_code=session_code,
        assessment_type=assessment_type,
        difficulty=difficulty,
        score=score,
        total_questions=total_questions,
        percentage=percentage,
        weak_topics=json.dumps(weak_topics, ensure_ascii=False) if weak_topics else None,
        is_demo=False,
        campaign=campaign,
    )
    db.session.add(record)
    db.session.flush()

    if attempt_obj is not None and verified_attempt:
        attempt_obj.verified_score = score
        attempt_obj.percentage = percentage
        attempt_obj.completed_at = utc_now()
        attempt_obj.quiz_result_id = record.id

    db.session.commit()

    comparison = None
    if session_code and assessment_type == "post":
        pre = (
            QuizResults.query
            .filter_by(anonymous_session_code=session_code, assessment_type="pre")
            .order_by(QuizResults.completed_date.desc())
            .first()
        )
        if pre:
            pre_weak = []
            if pre.weak_topics:
                try:
                    pw = json.loads(pre.weak_topics)
                    if isinstance(pw, list):
                        pre_weak = pw
                except Exception:
                    pre_weak = []
            improvement = round(percentage - pre.percentage, 1)
            trend = "positive" if improvement > 0 else ("negative" if improvement < 0 else "zero")
            comparison = {
                "session_code": session_code,
                "pre_score": pre.score,
                "pre_total": pre.total_questions,
                "pre_percentage": round(pre.percentage, 1),
                "post_score": score,
                "post_total": total_questions,
                "post_percentage": percentage,
                "improvement": improvement,
                "trend": trend,
                "pre_weak_topics": pre_weak,
                "post_weak_topics": weak_topics,
            }

    return jsonify({
        "saved": True,
        "verified_attempt": verified_attempt,
        "session_code": session_code,
        "result": record.to_dict(),
        "comparison": comparison,
    }), 201


# ---------------------------------------------------------------------------
# 10B. Secure Verifiable Certificates & QR Verification
# ---------------------------------------------------------------------------
def _resolve_cert_url_and_qr(certificate_id: str) -> tuple[str, bool, str]:
    base_url, is_local = resolve_verification_base_url(
        current_app.config.get("PUBLIC_SITE_URL"),
        request.headers.get("Origin"),
        current_app.config.get("ALLOWED_ORIGINS"),
        is_production=bool(current_app.config.get("IS_PRODUCTION", False)),
    )
    verify_url = build_verification_url(base_url, certificate_id)
    qr_data_url = generate_qr_data_url(verify_url)
    return verify_url, is_local, qr_data_url


@api_bp.route("/certificates/eligibility", methods=["GET"])
@limiter.limit("30 per minute")
def certificate_eligibility():
    """Recover verified certificate issuance eligibility securely from HttpOnly server session.

    Never trusts frontend-provided scores or completion claims.
    """
    attempt_token = _get_attempt_token()
    if not attempt_token:
        return jsonify({"eligible": False, "already_issued": False, "reason": "no_session"}), 200

    attempt = QuizAttempt.query.filter_by(token_hash=hash_attempt_token(attempt_token)).first()
    if not attempt:
        return jsonify({"eligible": False, "already_issued": False, "reason": "no_session"}), 200

    if attempt.completed_at is None or attempt.verified_score is None:
        return jsonify({"eligible": False, "already_issued": False, "reason": "incomplete"}), 200

    existing = Certificates.query.filter_by(attempt_id=attempt.id).first()
    if existing:
        try:
            verify_url, is_local, qr_data_url = _resolve_cert_url_and_qr(existing.certificate_id)
        except ValueError:
            verify_url, is_local, qr_data_url = "", True, ""
        return jsonify({
            "eligible": True,
            "already_issued": True,
            "assessment_type": attempt.assessment_type,
            "score": attempt.verified_score,
            "total_questions": attempt.total_questions,
            "percentage": attempt.percentage or 0.0,
            "certificate": existing.to_public_dict(ASSESSMENT_NAMES.get(existing.certificate_language or "en")),
            "verification_url": verify_url,
            "is_local_verification": is_local,
            "qr_data_url": qr_data_url,
        }), 200

    return jsonify({
        "eligible": True,
        "already_issued": False,
        "assessment_type": attempt.assessment_type,
        "score": attempt.verified_score,
        "total_questions": attempt.total_questions,
        "percentage": attempt.percentage or 0.0,
    }), 200


@api_bp.route("/certificates/issue", methods=["POST"])
@limiter.limit("15 per minute")
def issue_certificate():
    """Issue (or return existing) server-verified completion certificate for a completed attempt."""
    payload = request.get_json(silent=True) or {}
    attempt_token = _get_attempt_token(payload)
    if not attempt_token:
        return jsonify({"error": "No active completed assessment session found. Please complete a new assessment to issue a verifiable certificate."}), 403

    attempt = QuizAttempt.query.filter_by(token_hash=hash_attempt_token(attempt_token)).first()
    if not attempt:
        return jsonify({"error": "Unauthorised or invalid assessment attempt."}), 403

    if attempt.completed_at is None or attempt.verified_score is None:
        return jsonify({"error": "Assessment must be completed before issuing a verifiable certificate."}), 400

    # Explicit consent acknowledgment required before storing a verifiable certificate record
    consent_ack = payload.get("consent_acknowledged")
    consent_public_name = bool(payload.get("consent_public_display", False))
    raw_name = str(payload.get("recipient_name") or "").strip()
    clean_name = " ".join(raw_name.split())[:120] if (consent_public_name and raw_name) else None

    lang = str(payload.get("language") or "en").strip().lower()
    if lang not in {"en", "kn", "hi"}:
        lang = "en"

    # Idempotent: return existing certificate retaining original ID & issue date!
    existing = Certificates.query.filter_by(attempt_id=attempt.id).first()
    if existing:
        try:
            verify_url, is_local, qr_data_url = _resolve_cert_url_and_qr(existing.certificate_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 503
        return jsonify({
            "issued": True,
            "duplicate_prevented": True,
            "certificate": existing.to_public_dict(ASSESSMENT_NAMES.get(existing.certificate_language or "en")),
            "verification_url": verify_url,
            "is_local_verification": is_local,
            "qr_data_url": qr_data_url,
        }), 200

    if not consent_ack:
        return jsonify({"error": "Explicit consent is required to issue and store a verifiable certificate."}), 400

    if consent_public_name and not clean_name:
        return jsonify({"error": "Please enter your full name or disable public name display."}), 400

    # Fail cleanly BEFORE inserting a DB row if production lacks a public HTTPS verification URL
    if current_app.config.get("IS_PRODUCTION", False):
        try:
            resolve_verification_base_url(
                current_app.config.get("PUBLIC_SITE_URL"),
                request.headers.get("Origin"),
                current_app.config.get("ALLOWED_ORIGINS"),
                is_production=True,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 503

    # Generate unique 128-bit random certificate ID (retry on hypothetical collision)
    cert_id = generate_certificate_id()
    for _ in range(5):
        if not Certificates.query.filter_by(certificate_id=cert_id).first():
            break
        cert_id = generate_certificate_id()

    now = utc_now()
    cert = Certificates(
        certificate_id=cert_id,
        attempt_id=attempt.id,
        assessment_type=attempt.assessment_type,
        verified_score=attempt.verified_score,
        total_questions=attempt.total_questions,
        percentage=attempt.percentage or 0.0,
        issued_at=now,
        status="valid",
        recipient_name=clean_name,
        consent_public_display=bool(consent_public_name and clean_name),
        consent_at=now if (consent_public_name and clean_name) else None,
        certificate_language=lang,
    )
    db.session.add(cert)
    db.session.commit()

    verify_url, is_local, qr_data_url = _resolve_cert_url_and_qr(cert.certificate_id)
    return jsonify({
        "issued": True,
        "duplicate_prevented": False,
        "certificate": cert.to_public_dict(ASSESSMENT_NAMES.get(lang)),
        "verification_url": verify_url,
        "is_local_verification": is_local,
        "qr_data_url": qr_data_url,
    }), 201


@api_bp.route("/certificates/<certificate_id>", methods=["GET"])
@limiter.limit("30 per minute")
def verify_certificate(certificate_id: str):
    """Public verification endpoint for a single Certificate ID (noindex, no listing)."""
    cid = (certificate_id or "").strip().upper()
    lang = (request.args.get("lang") or "en").strip().lower()
    if lang not in {"en", "kn", "hi"}:
        lang = "en"

    def _no_index(resp):
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
        return resp

    if not is_valid_certificate_id(cid):
        return _no_index(jsonify({"status": "not_found", "error": "Certificate Not Found"})), 404

    try:
        cert = Certificates.query.filter_by(certificate_id=cid).first()
    except Exception:
        return _no_index(jsonify({"status": "unavailable", "error": "Verification Temporarily Unavailable"})), 503

    if not cert:
        return _no_index(jsonify({"status": "not_found", "error": "Certificate Not Found"})), 404

    data = cert.to_public_dict(ASSESSMENT_NAMES.get(lang))
    if cert.status == "revoked":
        return _no_index(jsonify({
            "status": "revoked",
            "certificate": {
                "certificate_id": data["certificate_id"],
                "status": "revoked",
                "issued_date_ist": data["issued_date_ist"],
                "assessment_name": data["assessment_name"],
            },
            "error": "Certificate Revoked",
        })), 200

    return _no_index(jsonify({"status": "valid", "certificate": data})), 200


@api_bp.route("/certificates/<certificate_id>/pdf", methods=["GET"])
@limiter.limit("20 per minute")
def download_certificate_pdf(certificate_id: str):
    """Download A4 landscape PDF for a valid verifiable certificate."""
    cid = (certificate_id or "").strip().upper()
    if not is_valid_certificate_id(cid):
        return jsonify({"error": "Certificate Not Found"}), 404

    cert = Certificates.query.filter_by(certificate_id=cid).first()
    if not cert or cert.status != "valid":
        return jsonify({"error": "Certificate not found or revoked."}), 404

    lang = (request.args.get("lang") or cert.certificate_language or "en").strip().lower()
    if lang not in {"en", "kn", "hi"}:
        lang = "en"

    try:
        verify_url, _is_local, _qr = _resolve_cert_url_and_qr(cert.certificate_id)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 503

    pdf_buf, shaping_mode = generate_certificate_pdf_with_meta(
        cert.to_public_dict(ASSESSMENT_NAMES.get(lang)),
        verification_url=verify_url,
        lang=lang,
    )
    filename = f"CyberShield_Certificate_{cert.certificate_id}.pdf"
    resp = send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["X-Cert-Shaping"] = shaping_mode
    return resp


@api_bp.route("/certificates/<certificate_id>/revoke", methods=["POST"])
@limiter.limit("10 per minute")
def revoke_certificate(certificate_id: str):
    """Admin-only certificate revocation authorized by CERT_ADMIN_TOKEN."""
    expected = current_app.config.get("CERT_ADMIN_TOKEN", "")
    if not expected:
        return jsonify({"error": "Certificate revocation is not configured on this server."}), 503

    auth_header = request.headers.get("Authorization", "")
    provided = request.headers.get("X-Admin-Token", "").strip()
    if not provided and auth_header.startswith("Bearer "):
        provided = auth_header[7:].strip()

    if not verify_admin_token(provided, expected):
        return jsonify({"error": "Unauthorized."}), 401

    cid = (certificate_id or "").strip().upper()
    if not is_valid_certificate_id(cid):
        return jsonify({"error": "Certificate Not Found"}), 404

    cert = Certificates.query.filter_by(certificate_id=cid).first()
    if not cert:
        return jsonify({"error": "Certificate Not Found"}), 404

    cert.status = "revoked"
    cert.revoked_at = utc_now()
    # Clear publicly displayed recipient name on revocation for privacy
    cert.recipient_name = None
    cert.consent_public_display = False
    db.session.commit()
    return jsonify({"revoked": True, "certificate_id": cert.certificate_id, "status": "revoked"}), 200


@api_bp.route("/certificates/<certificate_id>/consent", methods=["POST"])
@limiter.limit("10 per minute")
def update_certificate_consent(certificate_id: str):
    """Allow the certificate owner (via explicit token or HttpOnly session cookie) to withdraw public display consent."""
    payload = request.get_json(silent=True) or {}
    attempt_token = _get_attempt_token(payload)
    if not attempt_token:
        return jsonify({"error": "Your assessment session is no longer active. Please contact the administrator to update consent."}), 403

    cid = (certificate_id or "").strip().upper()
    if not is_valid_certificate_id(cid):
        return jsonify({"error": "Certificate Not Found"}), 404

    cert = Certificates.query.filter_by(certificate_id=cid).first()
    if not cert or not cert.attempt:
        return jsonify({"error": "Certificate Not Found"}), 404

    if cert.attempt.token_hash != hash_attempt_token(attempt_token):
        return jsonify({"error": "Unauthorized."}), 403

    allow_display = bool(payload.get("consent_public_display", False))
    if not allow_display:
        cert.recipient_name = None
        cert.consent_public_display = False
        cert.consent_at = None
    else:
        raw_name = str(payload.get("recipient_name") or "").strip()
        clean_name = " ".join(raw_name.split())[:120]
        if not clean_name:
            return jsonify({"error": "Recipient name is required when granting display consent."}), 400
        cert.recipient_name = clean_name
        cert.consent_public_display = True
        cert.consent_at = utc_now()

    db.session.commit()
    return jsonify({
        "updated": True,
        "certificate": cert.to_public_dict(ASSESSMENT_NAMES.get(cert.certificate_language or "en")),
    }), 200


# ---------------------------------------------------------------------------
# 11. Interactive Scam Simulator
# ---------------------------------------------------------------------------
@api_bp.route("/simulator", methods=["GET"])
def get_simulator():
    difficulty = (request.args.get("difficulty") or "all").strip().lower()
    category = (request.args.get("category") or "all").strip()

    query = ScamScenarios.query
    if difficulty in {"beginner", "intermediate", "advanced"}:
        query = query.filter_by(difficulty=difficulty)
    if category != "all":
        query = query.filter_by(category=category)

    items = query.all()
    categories = sorted({r[0] for r in db.session.query(ScamScenarios.category).distinct().all()})
    return jsonify({
        "total": len(items),
        "categories": categories,
        "scenarios": [attach_scenario_i18n(s.to_dict()) for s in items],
    }), 200


@api_bp.route("/simulator/result", methods=["POST"])
@limiter.limit("30 per minute")
def submit_simulator_result():
    payload = request.get_json(silent=True) or {}
    try:
        correct_count = int(payload.get("correct_count", 0))
        total_scenarios = int(payload.get("total_scenarios", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid simulator result numbers."}), 400

    if total_scenarios <= 0 or correct_count < 0 or correct_count > total_scenarios:
        return jsonify({"error": "correct_count must be between 0 and total_scenarios."}), 400

    pct = round((correct_count / total_scenarios) * 100.0, 1)
    if pct >= 90:
        badge, badge_key = "Cyber Guardian", "guardian"
    elif pct >= 70:
        badge, badge_key = "Scam Spotter", "spotter"
    elif pct >= 40:
        badge, badge_key = "Alert Learner", "learner"
    else:
        badge, badge_key = "Safety Starter", "starter"

    return jsonify({
        "recorded": True,
        "correct_count": correct_count,
        "total_scenarios": total_scenarios,
        "percentage": pct,
        "badge": badge,
        "badge_key": badge_key,
    }), 200


# ---------------------------------------------------------------------------
# 12. Cybersecurity Awareness Hub Articles
# ---------------------------------------------------------------------------
@api_bp.route("/awareness", methods=["GET"])
def get_awareness():
    category = (request.args.get("category") or "all").strip()
    search = (request.args.get("q") or "").strip().lower()

    query = AwarenessArticles.query
    if category != "all":
        query = query.filter_by(category=category)

    articles = [attach_article_i18n(a.to_dict()) for a in query.order_by(AwarenessArticles.id.asc()).all()]
    if search:
        def _matches_article(a: dict) -> bool:
            haystack = [
                a.get("title", ""),
                a.get("summary", ""),
                a.get("category", ""),
            ]
            tr = a.get("translations") or {}
            for lang_data in tr.values():
                haystack.extend([
                    lang_data.get("title", ""),
                    lang_data.get("summary", ""),
                    lang_data.get("category", ""),
                ])
            return any(search in h.lower() for h in haystack)
        articles = [a for a in articles if _matches_article(a)]

    all_categories = sorted({r[0] for r in db.session.query(AwarenessArticles.category).distinct().all()})
    return jsonify({
        "total": len(articles),
        "categories": all_categories,
        "articles": articles,
    }), 200


# ---------------------------------------------------------------------------
# 13. Live Anonymous Database Statistics Dashboard + PDF/CSV Export
# ---------------------------------------------------------------------------
_NORMAL_CATEGORY_HINTS = (
    "no strong",
    "minimal static",
    "educational",
    "defensive",
    "few app warning",
    "low digital arrest",
    "benign",
    "legitimate",
    "normal",
)


def _is_normal_or_educational(category: str, risk_level: str) -> bool:
    low = (category or "").lower()
    if any(h in low for h in _NORMAL_CATEGORY_HINTS):
        return True
    return risk_level == "Low Risk"


def _compute_statistics(range_key: str, data_scope: str, campaign: str) -> dict:
    """Single source of truth for /api/statistics, CSV export, and PDF export."""
    now = utc_now()
    cutoff = ist_range_cutoff_utc(range_key, now)

    scan_q = ScanStatistics.query
    quiz_q = QuizResults.query

    if data_scope == "real":
        scan_q = scan_q.filter_by(is_demo=False)
        quiz_q = quiz_q.filter_by(is_demo=False)
    elif data_scope == "demo":
        scan_q = scan_q.filter_by(is_demo=True)
        quiz_q = quiz_q.filter_by(is_demo=True)

    if campaign and campaign != "all":
        if campaign == "general":
            scan_q = scan_q.filter(ScanStatistics.campaign.is_(None))
            quiz_q = quiz_q.filter(QuizResults.campaign.is_(None))
        else:
            scan_q = scan_q.filter_by(campaign=campaign)
            quiz_q = quiz_q.filter_by(campaign=campaign)

    if cutoff:
        scan_q = scan_q.filter(ScanStatistics.scan_date >= cutoff)
        quiz_q = quiz_q.filter(QuizResults.completed_date >= cutoff)

    scans = scan_q.all()
    quizzes = quiz_q.all()

    demo_scan_count = ScanStatistics.query.filter_by(is_demo=True).count()
    demo_quiz_count = QuizResults.query.filter_by(is_demo=True).count()

    distinct_campaigns = sorted(
        {
            r[0]
            for r in db.session.query(ScanStatistics.campaign).filter(ScanStatistics.campaign.isnot(None)).distinct().all()
        }
        | {
            r[0]
            for r in db.session.query(QuizResults.campaign).filter(QuizResults.campaign.isnot(None)).distinct().all()
        }
    )

    risk_counts = {"High Risk": 0, "Medium Risk": 0, "Low Risk": 0}
    scam_category_counts: dict[str, int] = {}
    normal_category_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {
        "message": 0,
        "url": 0,
        "digital_arrest": 0,
        "app": 0,
        "screenshot": 0,
        "qr": 0,
        "audio": 0,
    }
    daily_counts: dict[str, int] = {}
    daily_labels: dict[str, str] = {}

    suspected_phishing = 0
    suspected_digital_arrest = 0
    suspicious_apps = 0
    suspected_scam_scans = 0
    normal_or_edu_scans = 0

    for s in scans:
        if s.risk_level in risk_counts:
            risk_counts[s.risk_level] += 1
        if s.input_type in type_counts:
            type_counts[s.input_type] += 1
        if s.scan_date:
            day_key = ist_day_sort_key(s.scan_date)
            daily_counts[day_key] = daily_counts.get(day_key, 0) + 1
            daily_labels[day_key] = format_ist_date(s.scan_date)

        if _is_normal_or_educational(s.scam_category, s.risk_level):
            normal_or_edu_scans += 1
            normal_category_counts[s.scam_category] = normal_category_counts.get(s.scam_category, 0) + 1
        else:
            suspected_scam_scans += 1
            scam_category_counts[s.scam_category] = scam_category_counts.get(s.scam_category, 0) + 1

        cat_lower = (s.scam_category or "").lower()
        if s.risk_score >= 31:
            if "digital arrest" in cat_lower:
                suspected_digital_arrest += 1
            if "phish" in cat_lower or "kyc" in cat_lower or "otp" in cat_lower or "impersonation url" in cat_lower:
                suspected_phishing += 1
            if "app" in cat_lower or "apk" in cat_lower or s.input_type == "app":
                suspicious_apps += 1

    # Guarantee total_scans equals High + Medium + Low Risk strictly
    total_scans = risk_counts["High Risk"] + risk_counts["Medium Risk"] + risk_counts["Low Risk"]

    def _pct(val: int, denom: int) -> float:
        return round((val * 100.0) / denom, 1) if denom > 0 else 0.0

    # Quiz analytics
    avg_quiz_score = (
        round(sum(q.percentage for q in quizzes) / len(quizzes), 1)
        if quizzes
        else None
    )
    pre_list = [q.percentage for q in quizzes if q.assessment_type == "pre"]
    post_list = [q.percentage for q in quizzes if q.assessment_type == "post"]
    avg_pre = round(sum(pre_list) / len(pre_list), 1) if pre_list else None
    avg_post = round(sum(post_list) / len(post_list), 1) if post_list else None

    # Matched Pre/Post awareness improvement strictly by anonymous session code (latest per code)
    pre_sorted = sorted(
        [q for q in quizzes if q.assessment_type == "pre" and q.anonymous_session_code],
        key=lambda r: r.completed_date or datetime.min.replace(tzinfo=timezone.utc),
    )
    post_sorted = sorted(
        [q for q in quizzes if q.assessment_type == "post" and q.anonymous_session_code],
        key=lambda r: r.completed_date or datetime.min.replace(tzinfo=timezone.utc),
    )
    pre_by_code = {q.anonymous_session_code: q.percentage for q in pre_sorted}
    post_by_code = {q.anonymous_session_code: q.percentage for q in post_sorted}
    paired_codes = sorted(set(pre_by_code) & set(post_by_code))
    paired_pre_vals = [pre_by_code[c] for c in paired_codes]
    paired_post_vals = [post_by_code[c] for c in paired_codes]
    paired_improvements = [post_by_code[c] - pre_by_code[c] for c in paired_codes]

    paired_pre_avg = round(sum(paired_pre_vals) / len(paired_pre_vals), 1) if paired_pre_vals else None
    paired_post_avg = round(sum(paired_post_vals) / len(paired_post_vals), 1) if paired_post_vals else None
    avg_improvement = (
        round(sum(paired_improvements) / len(paired_improvements), 1)
        if paired_improvements
        else None
    )

    quiz_by_difficulty: dict[str, list[float]] = {"beginner": [], "intermediate": [], "advanced": [], "all": []}
    for q in quizzes:
        key = q.difficulty if q.difficulty in quiz_by_difficulty else "all"
        quiz_by_difficulty[key].append(q.percentage)

    sorted_scam_cats = [
        {"label": k, "count": v, "percentage": _pct(v, total_scans)}
        for k, v in sorted(scam_category_counts.items(), key=lambda x: x[1], reverse=True)
    ]
    sorted_normal_cats = [
        {"label": k, "count": v, "percentage": _pct(v, total_scans)}
        for k, v in sorted(normal_category_counts.items(), key=lambda x: x[1], reverse=True)
    ]
    sorted_daily = [
        {"date": daily_labels[k], "iso_date": k, "count": c}
        for k, c in sorted(daily_counts.items())
    ]

    return {
        "range": range_key,
        "data_scope": data_scope,
        "campaign": campaign or "all",
        "campaigns": distinct_campaigns,
        "include_demo": data_scope in {"demo", "all"},
        "has_demo_data": (demo_scan_count + demo_quiz_count) > 0,
        "demo_scan_count": demo_scan_count,
        "demo_quiz_count": demo_quiz_count,
        "generated_at": format_ist_datetime(now),
        "totals": {
            "total_scans": total_scans,
            "high_risk": risk_counts["High Risk"],
            "medium_risk": risk_counts["Medium Risk"],
            "low_risk": risk_counts["Low Risk"],
            "suspected_scam_scans": suspected_scam_scans,
            "normal_or_educational_scans": normal_or_edu_scans,
            "suspected_phishing": suspected_phishing,
            "suspected_digital_arrest": suspected_digital_arrest,
            "suspicious_apps": suspicious_apps,
            "message_scans": type_counts["message"],
            "url_scans": type_counts["url"],
            "digital_arrest_scans": type_counts["digital_arrest"],
            "app_scans": type_counts["app"],
            "qr_scans": type_counts["qr"],
            "screenshot_scans": type_counts["screenshot"],
            "audio_scans": type_counts["audio"],
            "completed_quizzes": len(quizzes),
            "average_quiz_score": avg_quiz_score,
            "paired_sessions_count": len(paired_codes),
            "average_awareness_improvement": avg_improvement,
        },
        "charts": {
            "risk_distribution": risk_counts,
            "risk_percentages": {k: _pct(v, total_scans) for k, v in risk_counts.items()},
            "categories": sorted_scam_cats,
            "normal_categories": sorted_normal_cats,
            "daily_scans": sorted_daily,
            "scanner_usage": type_counts,
            "scanner_percentages": {k: _pct(v, total_scans) for k, v in type_counts.items()},
            "quiz_by_difficulty": {
                k: round(sum(v) / len(v), 1) if v else 0
                for k, v in quiz_by_difficulty.items()
            },
            "pre_vs_post": {
                "pre_avg": avg_pre,
                "post_avg": avg_post,
                "pre_count": len(pre_list),
                "post_count": len(post_list),
                "paired_count": len(paired_codes),
                "paired_pre_avg": paired_pre_avg,
                "paired_post_avg": paired_post_avg,
                "improvement_pp": avg_improvement,
            },
        },
        "note": "Statistics reflect anonymous warning-sign assessments only — not confirmed cybercrime cases.",
    }


def _parse_stats_params() -> tuple[str, str, str]:
    range_key = (request.args.get("range") or "all").strip().lower()
    if range_key not in {"today", "7d", "30d", "all"}:
        range_key = "all"
    raw_scope = (request.args.get("data_scope") or "").strip().lower()
    if raw_scope in {"real", "demo", "all"}:
        data_scope = raw_scope
    else:
        include_demo = request.args.get("include_demo", "false").lower() == "true"
        data_scope = "all" if include_demo else "real"
    campaign = (request.args.get("campaign") or "all").strip()[:64] or "all"
    return range_key, data_scope, campaign


@api_bp.route("/statistics", methods=["GET"])
def get_statistics():
    range_key, data_scope, campaign = _parse_stats_params()
    return jsonify(_compute_statistics(range_key, data_scope, campaign)), 200


@api_bp.route("/statistics/export/csv", methods=["GET"])
def export_statistics_csv():
    import csv
    from io import StringIO
    from flask import Response

    range_key, data_scope, campaign = _parse_stats_params()
    stats = _compute_statistics(range_key, data_scope, campaign)
    totals = stats["totals"]
    charts = stats["charts"]
    pp = charts["pre_vs_post"]
    total_scans = totals["total_scans"]

    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["CyberShield Anonymous Statistics Report"])
    writer.writerow(["Generated At", stats["generated_at"]])
    writer.writerow(["Date Range", stats["range"]])
    writer.writerow(["Data Scope", stats["data_scope"]])
    writer.writerow(["Campaign", stats["campaign"]])
    writer.writerow(["Privacy Note", "Excludes personal information and raw submitted content."])
    writer.writerow([])

    writer.writerow(["Summary Metric", "Value"])
    writer.writerow(["Total Scans", total_scans])
    writer.writerow(["Suspected Scam Assessments (Med/High)", totals["suspected_scam_scans"]])
    writer.writerow(["Normal / Educational Assessments (Low)", totals["normal_or_educational_scans"]])
    writer.writerow(["Completed Quizzes", totals["completed_quizzes"]])
    writer.writerow(["Average Quiz Score (%)", totals["average_quiz_score"] if totals["average_quiz_score"] is not None else "N/A"])
    writer.writerow(["Matched Pre/Post Sessions", totals["paired_sessions_count"]])
    writer.writerow(["Average Awareness Improvement (pp)", totals["average_awareness_improvement"] if totals["average_awareness_improvement"] is not None else "N/A"])
    writer.writerow([])

    writer.writerow(["Risk Level", "Count", "Percentage (%)"])
    for lvl in ("High Risk", "Medium Risk", "Low Risk"):
        writer.writerow([lvl, charts["risk_distribution"][lvl], charts["risk_percentages"][lvl]])
    writer.writerow([])

    writer.writerow(["Scanner Type", "Count", "Percentage (%)"])
    for k in ("message", "url", "digital_arrest", "app", "screenshot", "qr", "audio"):
        writer.writerow([k, charts["scanner_usage"][k], charts["scanner_percentages"][k]])
    writer.writerow([])

    writer.writerow(["Suspected Scam Category (Med/High)", "Count", "Percentage (%)"])
    for c in charts["categories"]:
        writer.writerow([c["label"], c["count"], c["percentage"]])
    writer.writerow([])

    writer.writerow(["Normal / Educational Category (Low)", "Count", "Percentage (%)"])
    for c in charts["normal_categories"]:
        writer.writerow([c["label"], c["count"], c["percentage"]])
    writer.writerow([])

    writer.writerow(["Pre/Post Comparison", "Value"])
    writer.writerow(["Pre-Assessment Count", pp["pre_count"]])
    writer.writerow(["Pre-Assessment Average (%)", pp["pre_avg"] if pp["pre_avg"] is not None else "N/A"])
    writer.writerow(["Post-Assessment Count", pp["post_count"]])
    writer.writerow(["Post-Assessment Average (%)", pp["post_avg"] if pp["post_avg"] is not None else "N/A"])
    writer.writerow(["Matched Pairs Pre Avg (%)", pp["paired_pre_avg"] if pp["paired_pre_avg"] is not None else "N/A"])
    writer.writerow(["Matched Pairs Post Avg (%)", pp["paired_post_avg"] if pp["paired_post_avg"] is not None else "N/A"])
    writer.writerow(["Average Improvement (pp)", pp["improvement_pp"] if pp["improvement_pp"] is not None else "N/A"])
    writer.writerow([])

    writer.writerow(["Date (IST)", "Scans"])
    for d in charts["daily_scans"]:
        writer.writerow([d["date"], d["count"]])

    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    return Response(
        csv_bytes,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="cybershield-statistics-{range_key}.csv"'
        },
    )


@api_bp.route("/statistics/export/pdf", methods=["GET"])
def export_statistics_pdf():
    range_key, data_scope, campaign = _parse_stats_params()
    lang = (request.args.get("lang") or "en").strip().lower()
    if lang not in {"en", "kn", "hi"}:
        lang = "en"
    stats = _compute_statistics(range_key, data_scope, campaign)
    pdf_buffer = generate_statistics_report_pdf(stats, lang=lang)
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"cybershield-statistics-{range_key}-{lang}.pdf",
    )


# ---------------------------------------------------------------------------
# 14. On-Demand PDF Report Generator
# ---------------------------------------------------------------------------
@api_bp.route("/report/pdf", methods=["POST"])
@limiter.limit("20 per minute")
def report_pdf():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict) or not payload.get("risk_level"):
        return jsonify({"error": "Valid assessment payload is required to generate PDF report."}), 400

    pdf_buffer = generate_risk_report_pdf(payload)
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="cybershield-risk-report.pdf",
    )
