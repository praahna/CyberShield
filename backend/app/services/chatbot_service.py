"""ShieldBot Chatbot Service — Multilingual Gemini AI (google-genai) + 32-FAQ fallback.

Key guarantees:
- Automatically detects the user's input language (English, Kannada, Hindi, Hinglish,
  Romanized Kannada) AND respects explicit requests to answer in another language.
- Never forces English-only responses when the user writes in Kannada or Hindi.
- Preserves multi-turn session context for follow-up questions across languages.
- Uses the official `google-genai` SDK with backend-only `GEMINI_API_KEY` (never printed).
- Public deployments stay in offline 32-FAQ mode by default (`GEMINI_ENABLED=false`).
- Gemini AI Mode is strictly opt-in for eligible adult-only testing.
- Offline fallback searches English, Kannada, Hindi, Hinglish & Kanglish keywords across
  all 32 reviewed FAQs and returns fallback replies in the user's language.
"""

import hashlib
import re
import threading
import time
from typing import Any

from app.content.faqs import LOCAL_FAQS

try:
    from google import genai
    from google.genai import types
    GOOGLE_GENAI_AVAILABLE = True
except Exception:
    genai = None  # type: ignore
    types = None  # type: ignore
    GOOGLE_GENAI_AVAILABLE = False

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
MAX_HISTORY_TURNS = 12
MAX_TURN_CHARS = 1500
PROBE_CACHE_TTL_SECONDS = 300

_CLIENT_LOCK = threading.Lock()
_CLIENT_CACHE: dict[str, Any] = {}
_PROBE_CACHE: dict[str, Any] = {"key_fp": None, "model": None, "ts": 0.0, "connected": False}

# Common Hinglish & Romanized Kannada (Kanglish) function/question words
_HINGLISH_MARKERS = {
    "kya", "hai", "hain", "kaise", "batao", "bataiye", "mera", "meri", "mere",
    "nahi", "nahin", "kare", "karein", "karo", "karna", "paise", "paisa",
    "bacho", "bache", "bachein", "bacche", "bachne", "giraftari", "dhokha",
    "dhokhadhadi", "mujhe", "aap", "tum", "hum", "mein", "isse", "isko",
    "agar", "bhej", "bheja", "diya", "gaya", "gayi", "kyu", "kyun", "kyon",
    "madad", "shikayat", "suraksha", "surakshit", "khatra", "farzi", "nakli",
    "hota", "hoti", "chahiye", "milega", "milta", "wala", "wali", "lekin",
    "ya", "aur", "nahi", "kisi", "apna", "apni", "apne", "samjhao", "likho",
}

_KANGLISH_MARKERS = {
    "enu", "yenu", "andre", "yake", "yaake", "hege", "madabeku", "madodu",
    "madbeku", "madide", "madidre", "nanna", "nimma", "namma", "illa", "beda",
    "hana", "kodu", "kodabeku", "kodabardu", "helu", "heli", "heliri",
    "surakshite", "surakshitavagi", "vanchane", "khate", "bandide", "bandre",
    "aytu", "aaytu", "idu", "idanna", "idarinda", "yavudu", "kalla", "tappu",
    "madi", "banni", "hogu", "beku", "agide", "aagide", "matte", "ella",
    "nalli", "alli", "inda", "bittu", "yaru", "yaaru", "yaarigu", "yarigu",
    "kottu", "gottu", "tiliyisi", "tilisi", "avara", "ivara", "nivu", "neevu",
}

_STOP_WORDS = {
    "what", "is", "are", "how", "do", "i", "to", "a", "an", "the", "my",
    "in", "on", "of", "for", "and", "or", "if", "can", "should", "me",
    "it", "this", "that", "about", "please", "tell", "from", "with", "be",
    "stay", "safe", "save", "protect", "avoid", "from",
    # Common Kannada/Hindi generic question words so topic words dominate matching
    "ಎಂದರೇನು", "ಏನು", "ಹೇಗೆ", "ಇದರಿಂದ", "ಇದನ್ನು", "ಏಕೆ", "ಯಾಕೆ", "ಮಾಡಬೇಕು",
    "ಸುರಕ್ಷಿತವಾಗಿರಬೇಕು", "ಇದರ", "ನಾನು", "ನನ್ನ", "ನಿಮ್ಮ", "ಯಾವುದು", "ಬಗ್ಗೆ",
    "क्या", "है", "हैं", "कैसे", "और", "इससे", "इसके", "बचें", "बचे", "करें",
    "करूं", "क्यों", "मुझे", "मेरा", "मेरी", "आप", "बताएं", "बताओ", "को", "में",
    "से", "का", "की", "के", "पर", "एक", "यह", "वह",
}

_LANG_LABELS = {
    "en": "English",
    "kn": "Kannada",
    "hi": "Hindi",
    "hi_latn": "Hinglish",
    "kn_latn": "Romanized Kannada",
}


def _fingerprint_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]


def _redact_secret(text: str, api_key: str) -> str:
    if not api_key or not text:
        return text
    return text.replace(api_key, "[REDACTED]")


def _get_genai_client(api_key: str):
    fp = _fingerprint_key(api_key)
    with _CLIENT_LOCK:
        if fp not in _CLIENT_CACHE:
            _CLIENT_CACHE.clear()
            _CLIENT_CACHE[fp] = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=25000),
            )
        return _CLIENT_CACHE[fp]


def _detect_explicit_language_request(text: str) -> str | None:
    """Detect when the user explicitly asks ShieldBot to reply in a specific language."""
    low = text.lower()
    if re.search(
        r"\b(?:in|reply in|answer in|explain in|speak in|translate to|write in)\s+english\b|"
        r"english\s+(?:mein|me|nalli|alli)\b|ಇಂಗ್ಲಿಷ್\s*ನಲ್ಲಿ|अंग्रेजी\s*में|इंग्लिश\s*में",
        low,
    ):
        return "en"
    if re.search(
        r"\b(?:in|reply in|answer in|explain in|speak in|translate to|write in)\s+kannada\b|"
        r"kannada\s+(?:nalli|alli|dalli|mein|me)\b|ಕನ್ನಡದಲ್ಲಿ|ಕನ್ನಡ\s*ನಲ್ಲಿ|कन्नड़\s*में",
        low,
    ):
        return "kn"
    if re.search(
        r"\b(?:in|reply in|answer in|explain in|speak in|translate to|write in)\s+hindi\b|"
        r"hindi\s+(?:mein|me|nalli|alli)\b|हिंदी\s*में|हिन्दी\s*में|ಹಿಂದಿಯಲ್ಲಿ",
        low,
    ):
        return "hi"
    return None


def _detect_script_or_romanized(text: str) -> str | None:
    """Detect language from script first, then clear Hinglish/Kanglish markers."""
    kn_count = len(re.findall(r"[\u0C80-\u0CFF]", text))
    hi_count = len(re.findall(r"[\u0900-\u097F]", text))
    if kn_count > 0 or hi_count > 0:
        if kn_count >= hi_count:
            return "kn"
        return "hi"

    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    if not tokens:
        return None
    hi_hits = sum(1 for t in tokens if t in _HINGLISH_MARKERS)
    kn_hits = sum(1 for t in tokens if t in _KANGLISH_MARKERS)
    if kn_hits >= 2 or (kn_hits == 1 and len(tokens) <= 5 and kn_hits > hi_hits):
        return "kn_latn"
    if hi_hits >= 2 or (hi_hits == 1 and len(tokens) <= 5 and hi_hits > kn_hits):
        return "hi_latn"
    if len(tokens) >= 1:
        return "en"
    return None


def detect_query_language(
    message: str,
    ui_language: str = "en",
    history: list[dict[str, Any]] | None = None,
) -> tuple[str, bool]:
    """Return (language_code, was_explicit_request) based primarily on the user's message."""
    explicit = _detect_explicit_language_request(message)
    if explicit:
        return explicit, True

    detected = _detect_script_or_romanized(message)
    if detected:
        return detected, False

    # Short punctuation/number-only follow-up: inherit last user turn's language
    if history:
        for turn in reversed(history):
            if str(turn.get("role") or turn.get("sender") or "").lower() in {"user", "human"}:
                prev_det = _detect_script_or_romanized(str(turn.get("text") or turn.get("content") or ""))
                if prev_det:
                    return prev_det, False

    fallback = ui_language if ui_language in {"en", "kn", "hi"} else "en"
    return fallback, False


def _faq_lang_code(detected_lang: str) -> str:
    if detected_lang in {"kn", "kn_latn"}:
        return "kn"
    if detected_lang in {"hi", "hi_latn"}:
        return "hi"
    return "en"


def _sanitize_history(history: list[dict[str, Any]] | None) -> list[dict[str, str]]:
    """Keep up to MAX_HISTORY_TURNS clean user/model turns from the current session."""
    if not isinstance(history, list):
        return []
    cleaned: list[dict[str, str]] = []
    for item in history[-MAX_HISTORY_TURNS:]:
        if not isinstance(item, dict):
            continue
        raw_role = str(item.get("role") or item.get("sender") or "").strip().lower()
        if raw_role in {"user", "human"}:
            role = "user"
        elif raw_role in {"model", "bot", "assistant"}:
            role = "model"
        else:
            continue
        text = str(item.get("text") or item.get("content") or "").strip()
        if not text:
            continue
        cleaned.append({"role": role, "text": text[:MAX_TURN_CHARS]})
    while cleaned and cleaned[0]["role"] != "user":
        cleaned.pop(0)
    return cleaned


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9\u0C80-\u0CFF\u0900-\u097F]+", text.lower())
    return {w for w in words if w not in _STOP_WORDS and len(w) > 1}


def _score_faq(query_text: str, faq: dict[str, Any]) -> float:
    q_lower = query_text.lower().strip()
    q_tokens = _tokenize(query_text)
    score = 0.0
    kw_list = [k.lower() for k in faq.get("keywords", [])]
    for kw in kw_list:
        if kw in q_lower:
            score += 3.2 if " " in kw else 2.0

    searchable = " ".join([
        faq.get("question", ""),
        faq.get("question_kn", ""),
        faq.get("question_hi", ""),
        " ".join(kw_list),
    ])
    faq_tokens = _tokenize(searchable)
    overlap = len(q_tokens & faq_tokens)
    score += overlap * 1.2
    return score


def search_local_faq(
    query: str,
    language: str = "en",
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Match the user's question (EN/KN/HI/Hinglish/Kanglish) against all 32 reviewed FAQs."""
    faq_lang = _faq_lang_code(language)
    best_faq = None
    best_score = 0.0

    for faq in LOCAL_FAQS:
        score = _score_faq(query, faq)
        if score > best_score:
            best_score = score
            best_faq = faq

    # If the current message is a follow-up (e.g. "ಇದರಿಂದ ಹೇಗೆ ಸುರಕ್ಷಿತವಾಗಿರಬೇಕು?"),
    # consult the most recent user turn in the session to resolve the topic.
    if (not best_faq or best_score < 1.8) and history:
        recent_users = [
            str(t.get("text") or "").strip()
            for t in history
            if str(t.get("role") or "").lower() == "user"
        ]
        if recent_users:
            ctx_query = recent_users[-1]
            ctx_best = None
            ctx_score = 0.0
            for faq in LOCAL_FAQS:
                sc = _score_faq(ctx_query, faq)
                if sc > ctx_score:
                    ctx_score = sc
                    ctx_best = faq
            if ctx_best and ctx_score >= 1.8:
                best_faq = ctx_best
                best_score = ctx_score

    if best_faq and best_score >= 1.8:
        lang_key = f"answer_{faq_lang}"
        answer = best_faq.get(lang_key) or best_faq["answer_en"]
        matched_q = (
            best_faq.get(f"question_{faq_lang}")
            if faq_lang in {"kn", "hi"}
            else best_faq["question"]
        ) or best_faq["question"]
        return {
            "reply": answer,
            "matched_question": matched_q,
            "category": best_faq["category"],
            "source": "local_faq",
            "mode": "local_faq",
            "detected_language": language,
            "response_language": faq_lang,
            "external_ai_used": False,
            "model_used": None,
            "adult_testing_only": True,
        }

    fallback_by_lang = {
        "en": (
            "I couldn't find an exact FAQ match for that question. Here are core safety reminders:\n"
            "• Never share OTPs, UPI PINs, CVVs, or passwords.\n"
            "• 'Digital arrest' calls demanding video-call detention or money are always scams.\n"
            "• Do not install APK files from WhatsApp, Telegram, or SMS.\n"
            "• For suspected cyber fraud in India, call **1930** or visit https://cybercrime.gov.in/."
        ),
        "kn": (
            "ಆ ಪ್ರಶ್ನೆಗೆ ನಿಖರವಾದ FAQ ಉತ್ತರ ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಈ ಮೂಲ ಸುರಕ್ಷತಾ ನಿಯಮಗಳನ್ನು ನೆನಪಿಡಿ:\n"
            "• **OTP, UPI ಪಿನ್, CVV ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್‌ಗಳನ್ನು** ಯಾರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ.\n"
            "• ವಿಡಿಯೋ ಕಾಲ್‌ನಲ್ಲಿ **'ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್'** ಎಂದು ಬೆದರಿಸಿ ಹಣ ಕೇಳುವ ಕರೆಗಳು ಯಾವಾಗಲೂ ವಂಚನೆ.\n"
            "• WhatsApp, Telegram ಅಥವಾ SMS ಮೂಲಕ ಬಂದ **APK ಫೈಲ್‌ಗಳನ್ನು** ಇನ್‌ಸ್ಟಾಲ್ ಮಾಡಬೇಡಿ.\n"
            "• ಸೈಬರ್ ವಂಚನೆಗೆ **1930** ಗೆ ಕರೆ ಮಾಡಿ ಅಥವಾ https://cybercrime.gov.in/ ಗೆ ಭೇಟಿ ನೀಡಿ."
        ),
        "hi": (
            "उस प्रश्न का सटीक FAQ उत्तर नहीं मिला। कृपया ये मुख्य सुरक्षा नियम याद रखें:\n"
            "• **OTP, UPI पिन, CVV या पासवर्ड** कभी किसी से साझा न करें।\n"
            "• वीडियो कॉल पर **'डिजिटल अरेस्ट'** की धमकी और पैसे की मांग हमेशा धोखाधड़ी होती है।\n"
            "• WhatsApp, Telegram या SMS से मिली **APK फ़ाइलें** कभी इंस्टॉल न करें।\n"
            "• भारत में साइबर धोखाधड़ी की रिपोर्ट के लिए **1930** पर कॉल करें या https://cybercrime.gov.in/ पर जाएं।"
        ),
    }
    return {
        "reply": fallback_by_lang.get(faq_lang, fallback_by_lang["en"]),
        "matched_question": None,
        "category": "General Guidance",
        "source": "local_faq",
        "mode": "local_faq",
        "detected_language": language,
        "response_language": faq_lang,
        "external_ai_used": False,
        "model_used": None,
        "adult_testing_only": True,
    }


def _record_probe_result(api_key: str, model: str, connected: bool) -> None:
    _PROBE_CACHE["key_fp"] = _fingerprint_key(api_key)
    _PROBE_CACHE["model"] = model
    _PROBE_CACHE["ts"] = time.time()
    _PROBE_CACHE["connected"] = connected


def get_gemini_status(
    enabled: bool = False,
    api_key: str = "",
    model: str = DEFAULT_GEMINI_MODEL,
) -> dict[str, Any]:
    """Return honest ShieldBot AI connection status (never exposes API keys)."""
    configured = bool(api_key.strip())
    active = bool(enabled and configured and GOOGLE_GENAI_AVAILABLE)
    connected = False
    if active:
        fp = _fingerprint_key(api_key)
        age = time.time() - float(_PROBE_CACHE.get("ts") or 0.0)
        if (
            _PROBE_CACHE.get("key_fp") == fp
            and _PROBE_CACHE.get("model") == model
            and age < PROBE_CACHE_TTL_SECONDS
        ):
            connected = bool(_PROBE_CACHE.get("connected"))
        else:
            try:
                client = _get_genai_client(api_key)
                m = client.models.get(model=model)
                connected = bool(m and getattr(m, "name", None))
            except Exception:
                connected = False
            _record_probe_result(api_key, model, connected)

    return {
        "enabled": active,
        "configured": configured,
        "sdk_installed": GOOGLE_GENAI_AVAILABLE,
        "connected": connected,
        "mode": "gemini_ai" if (active and connected) else "local_faq",
        "model": model if active else None,
        "adult_testing_only": True,
        "faq_count": len(LOCAL_FAQS),
        "fallback": "local_faq",
    }


def _build_system_prompt(target_lang: str, explicit_request: bool) -> str:
    lang_label = _LANG_LABELS.get(target_lang, "English")
    if target_lang == "kn":
        lang_rule = (
            "Respond in natural, clear Kannada (ಕನ್ನಡ script). "
            "Do NOT reply in English unless keeping technical acronyms like OTP, UPI, KYC, URL, APK, CBI, or 1930."
        )
    elif target_lang == "hi":
        lang_rule = (
            "Respond in natural, clear Hindi (Devanagari script). "
            "Do NOT reply in English unless keeping technical acronyms like OTP, UPI, KYC, URL, APK, CBI, or 1930."
        )
    elif target_lang == "hi_latn":
        lang_rule = (
            "The user wrote in Hinglish (Hindi in Latin letters). Respond clearly in natural Hinglish "
            "(matching the user's style) so it is easy to read."
        )
    elif target_lang == "kn_latn":
        lang_rule = (
            "The user wrote in Romanized Kannada (Kannada in Latin letters). Respond clearly in natural "
            "Romanized Kannada matching the user's style."
        )
    else:
        lang_rule = "Respond in clear, simple English."

    override_note = (
        f"The user explicitly requested a response in {lang_label}. Honor this request."
        if explicit_request
        else "Automatically match the language and script of the user's message. NEVER say that ShieldBot only replies in English."
    )

    return (
        "You are ShieldBot, a warm, trustworthy defensive cybersecurity awareness assistant for CyberShield.\n"
        f"LANGUAGE RULE: {lang_rule} {override_note}\n"
        "AUDIENCE: Students, elderly users, working professionals, and beginners.\n"
        "CONVERSATION: Use the full conversation history to resolve follow-up questions seamlessly "
        "(including pronouns like 'this', 'ಇದರಿಂದ', 'इससे', 'idanna', etc.).\n"
        "SCOPE: Understand cybersecurity, fraud, phishing, digital arrest scams, UPI/QR safety, OTP/KYC fraud, "
        "malicious apps/APKs, fake jobs/internships/investments, password hygiene, privacy, and Indian reporting "
        "channels (helpline 1930 and https://cybercrime.gov.in/) in ANY language. Never rely only on English keywords. "
        "If asked something completely unrelated to online safety, politely steer back to cybersecurity in the user's language.\n"
        "SAFETY: Never provide hacking, exploitation, malware creation, or attack instructions.\n"
        "FORMAT: Be natural, empathetic, and concise (under 180 words). Use short paragraphs or bullet points and **bold** only for key takeaways."
    )


def _friendly_error_reason(exc: Exception, api_key: str) -> str:
    msg = str(exc).lower()
    if "429" in msg or "resource_exhausted" in msg or "quota" in msg or "rate" in msg:
        return "Gemini free-tier rate limit reached (429)."
    if "timeout" in msg or "timed out" in msg or "deadline" in msg:
        return "Gemini request timed out."
    if "404" in msg or "not_found" in msg:
        return "Configured Gemini model is unavailable."
    if "401" in msg or "403" in msg or "api_key" in msg or "permission" in msg:
        return "Gemini API authentication or eligibility check failed."
    if "503" in msg or "unavailable" in msg:
        return "Gemini service temporarily unavailable (503)."
    return _redact_secret(f"Gemini unavailable ({type(exc).__name__}).", api_key)


def _fallback_notice(detected_lang: str, reason: str) -> str:
    faq_lang = _faq_lang_code(detected_lang)
    if faq_lang == "kn":
        return f"Gemini AI ಲಭ್ಯವಿಲ್ಲ ({reason}) — 32 ಪರಿಶೀಲಿಸಿದ ಸ್ಥಳೀಯ ಕನ್ನಡ FAQ ಆಧಾರದ ಮೇಲೆ ಉತ್ತರಿಸಲಾಗಿದೆ."
    if faq_lang == "hi":
        return f"Gemini AI उपलब्ध नहीं है ({reason}) — 32 समीक्षा किए गए स्थानीय हिंदी FAQ से उत्तर दिया गया।"
    return f"Gemini AI unavailable ({reason}) — answered using the 32 reviewed local FAQs."


def ask_shieldbot(
    message: str,
    language: str = "en",
    enabled: bool = False,
    api_key: str = "",
    model: str = DEFAULT_GEMINI_MODEL,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Answer defensive cybersecurity questions in the user's own language."""
    safe_history = _sanitize_history(history)
    target_lang, explicit_req = detect_query_language(message, ui_language=language, history=safe_history)
    active = bool(enabled and api_key.strip() and GOOGLE_GENAI_AVAILABLE)

    if active:
        system_prompt = _build_system_prompt(target_lang, explicit_req)
        contents = [
            types.Content(role=turn["role"], parts=[types.Part.from_text(text=turn["text"])])
            for turn in safe_history
        ]
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=message)]))

        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                client = _get_genai_client(api_key)
                resp = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0.35,
                        max_output_tokens=512,
                    ),
                )
                reply_text = (getattr(resp, "text", None) or "").strip()
                reply_text = _redact_secret(reply_text, api_key)
                if reply_text:
                    _record_probe_result(api_key, model, True)
                    return {
                        "reply": reply_text,
                        "source": "gemini_ai",
                        "mode": "gemini_ai",
                        "external_ai_used": True,
                        "model_used": model,
                        "detected_language": target_lang,
                        "response_language": target_lang,
                        "adult_testing_only": True,
                        "history_turns_used": len(safe_history),
                        "notice": (
                            "Gemini AI Mode (eligible adult-only testing). "
                            "Do not share OTPs, passwords, or banking details."
                        ),
                    }
                last_exc = RuntimeError("Empty response from Gemini")
                break
            except Exception as exc:
                last_exc = exc
                err_low = str(exc).lower()
                transient = any(tok in err_low for tok in ("timeout", "timed out", "503", "500", "unavailable", "connection"))
                if attempt == 0 and transient:
                    time.sleep(0.8)
                    continue
                break

        _record_probe_result(api_key, model, False)
        reason = _friendly_error_reason(last_exc or RuntimeError("Unknown error"), api_key)
        faq_result = search_local_faq(message, target_lang, history=safe_history)
        faq_result["fallback_reason"] = reason
        faq_result["gemini_unavailable"] = True
        faq_result["notice"] = _fallback_notice(target_lang, reason)
        return faq_result

    faq_result = search_local_faq(message, target_lang, history=safe_history)
    if not enabled:
        faq_result["notice"] = (
            "Local FAQ Mode (default for public deployments). "
            "Responses come from the 32 reviewed local cybersecurity FAQs."
        )
    elif not GOOGLE_GENAI_AVAILABLE:
        faq_result["notice"] = (
            "Local FAQ Mode — google-genai SDK is not installed. "
            "Responses come from the 32 reviewed local cybersecurity FAQs."
        )
    else:
        faq_result["notice"] = (
            "Local FAQ Mode — Gemini API key is not configured. "
            "Responses come from the 32 reviewed local cybersecurity FAQs."
        )
    return faq_result
