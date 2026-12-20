"""Local Offline Multilingual Translation Service (NLLB-200 CTranslate2 int8).

Supports all 6 translation directions across English, Kannada, and Hindi:
  en <-> kn, en <-> hi, kn <-> hi

Runs 100% locally via CTranslate2 + Hugging Face `tokenizers` (no PyTorch,
no external API calls, zero privacy leakage).
"""

import re
import threading
from pathlib import Path
from typing import Any

try:
    import ctranslate2
    from tokenizers import Tokenizer
    from huggingface_hub import snapshot_download
    CT2_TRANSLATION_AVAILABLE = True
except Exception:
    ctranslate2 = None  # type: ignore
    Tokenizer = None  # type: ignore
    snapshot_download = None  # type: ignore
    CT2_TRANSLATION_AVAILABLE = False

NLLB_LANG_CODES: dict[str, str] = {
    "en": "eng_Latn",
    "kn": "kan_Knda",
    "hi": "hin_Deva",
}

DEFAULT_TRANSLATION_REPO = "JustFrederik/nllb-200-distilled-600M-ct2-int8"

_LOCK = threading.Lock()
_CACHE: dict[str, Any] = {}


def _find_cached_model(repo_id: str) -> Path | None:
    """Locate locally cached model directory without triggering a download."""
    if not CT2_TRANSLATION_AVAILABLE:
        return None
    try:
        local = snapshot_download(
            repo_id=repo_id,
            local_files_only=True,
            allow_patterns=["config.json", "model.bin", "tokenizer.json", "shared_vocabulary.txt"],
        )
        p = Path(local)
        if (p / "model.bin").exists() and (p / "tokenizer.json").exists():
            return p
    except Exception:
        pass
    return None


def get_translation_status(repo_id: str = DEFAULT_TRANSLATION_REPO) -> dict[str, Any]:
    """Check whether the offline NLLB-200 CTranslate2 model is ready locally."""
    if not CT2_TRANSLATION_AVAILABLE:
        return {
            "available": False,
            "repo_id": repo_id,
            "supported_pairs": [],
            "reason": "CTranslate2 / tokenizers not installed.",
        }
    cached = _find_cached_model(repo_id)
    if not cached:
        return {
            "available": False,
            "repo_id": repo_id,
            "supported_pairs": [],
            "reason": (
                f"Local translation model '{repo_id}' is not downloaded yet. "
                "Original transcript scanning still works offline."
            ),
        }
    return {
        "available": True,
        "repo_id": repo_id,
        "model_path": str(cached),
        "supported_pairs": ["en->kn", "kn->en", "en->hi", "hi->en", "kn->hi", "hi->kn"],
        "offline": True,
    }


def _load_translator(repo_id: str):
    with _LOCK:
        if repo_id in _CACHE:
            return _CACHE[repo_id]
        cached = _find_cached_model(repo_id)
        if cached is None:
            raise FileNotFoundError(f"Translation model '{repo_id}' not found in local cache.")
        translator = ctranslate2.Translator(
            str(cached),
            device="cpu",
            compute_type="int8",
            inter_threads=1,
            intra_threads=4,
        )
        tokenizer = Tokenizer.from_file(str(cached / "tokenizer.json"))
        _CACHE[repo_id] = (translator, tokenizer)
        return translator, tokenizer


def _protect_tokens(text: str) -> tuple[str, dict[str, str]]:
    """Temporarily preserve key amounts, acronyms & codes so translation doesn't corrupt them."""
    placeholders: dict[str, str] = {}

    def _repl(match: re.Match) -> str:
        key = f"ZXQ{len(placeholders)}QXZ"
        placeholders[key] = match.group(0)
        return key

    # Preserve currency amounts (₹999, Rs. 35,000, INR 2500), URLs, and sensitive acronyms
    protected = re.sub(
        r"(?:https?://\S+|₹\s*[\d,]+(?:\.\d+)?|(?:Rs\.?|INR)\s*[\d,]+(?:\.\d+)?|\b(?:OTP|UPI|ATM\s*PIN|PIN|CVV|KYC|CBI|RBI|TRAI|APK|AnyDesk|TeamViewer)\b)",
        _repl,
        text,
    )
    return protected, placeholders


def _restore_tokens(text: str, placeholders: dict[str, str]) -> str:
    result = text
    for key, orig in placeholders.items():
        result = re.sub(re.escape(key), orig, result, flags=re.IGNORECASE)
    return result


def _looks_unintelligible(text: str) -> bool:
    """Block translating repeated/gibberish characters into unrelated hallucinated sentences."""
    non_space = [c for c in text if not c.isspace()]
    if len(non_space) < 2:
        return True
    # Single character dominating >45% of text (e.g., "ಕಕಕಕಕ", "ಅ ಅ ಅ ಅ")
    freq: dict[str, int] = {}
    for c in non_space:
        freq[c] = freq.get(c, 0) + 1
    if max(freq.values()) / len(non_space) > 0.45 and len(non_space) >= 6:
        return True
    # Consecutive identical letter/Indic character runs (exclude digits like "100000"!)
    if re.search(r"([a-zA-Z\u0C80-\u0CFF\u0900-\u097F])\1{4,}", text):
        return True
    # Same token repeated >= 4 times when text has few unique tokens
    toks = text.split()
    if len(toks) >= 6 and (len(set(toks)) / len(toks)) < 0.35:
        return True
    return False


def translate_text(
    text: str,
    source_lang: str,
    target_lang: str,
    repo_id: str = DEFAULT_TRANSLATION_REPO,
) -> dict[str, Any]:
    """Translate text locally between en, kn, and hi using NLLB-200 CTranslate2."""
    src = (source_lang or "").strip().lower()
    tgt = (target_lang or "").strip().lower()
    cleaned = (text or "").strip()

    if not cleaned:
        return {"ok": False, "error": "No text provided to translate.", "translated_text": ""}
    if _looks_unintelligible(cleaned):
        return {
            "ok": False,
            "rejected_unreliable": True,
            "error": "Unable to recognise speech accurately. Translation skipped for unintelligible or repetitive text.",
            "translated_text": "",
        }
    if src not in NLLB_LANG_CODES or tgt not in NLLB_LANG_CODES:
        return {
            "ok": False,
            "error": f"Unsupported translation language pair: '{src}' -> '{tgt}'.",
            "translated_text": "",
        }
    if src == tgt:
        return {
            "ok": True,
            "translated_text": cleaned,
            "source_lang": src,
            "target_lang": tgt,
            "skipped_same_language": True,
            "offline": True,
        }

    try:
        translator, tokenizer = _load_translator(repo_id)
    except Exception as exc:
        return {
            "ok": False,
            "unavailable": True,
            "error": f"Local translation unavailable: {exc}",
            "translated_text": "",
        }

    src_nllb = NLLB_LANG_CODES[src]
    tgt_nllb = NLLB_LANG_CODES[tgt]

    try:
        # Split by lines/sentences cleanly (never split after Rs. / Dr. / Mr.!)
        chunks = [c.strip() for c in re.split(r"(?<!\bRs)(?<!\bDr)(?<!\bMr)(?<=[.!?।])\s+|\n+", cleaned) if c.strip()]
        if not chunks:
            chunks = [cleaned]

        out_chunks: list[str] = []
        for chunk in chunks:
            protected, placeholders = _protect_tokens(chunk)
            # NLLB-200 format: [src_lang_token] + subword tokens + ["</s>"]
            encoded = tokenizer.encode(protected, add_special_tokens=False)
            source_tokens = [src_nllb] + encoded.tokens + ["</s>"]

            results = translator.translate_batch(
                [source_tokens],
                target_prefix=[[tgt_nllb]],
                beam_size=2,
                max_decoding_length=256,
            )
            hyp_tokens = results[0].hypotheses[0]
            # Remove leading target language token
            if hyp_tokens and hyp_tokens[0] == tgt_nllb:
                hyp_tokens = hyp_tokens[1:]
            # Convert subword tokens back via SentencePiece-style joining / tokenizer decode
            ids = [tokenizer.token_to_id(tok) for tok in hyp_tokens]
            ids = [i for i in ids if i is not None]
            decoded = tokenizer.decode(ids, skip_special_tokens=True).strip()
            restored = _restore_tokens(decoded, placeholders)
            out_chunks.append(restored)

        final_text = " ".join(out_chunks).strip()
        final_text = re.sub(r"\s+", " ", final_text)
        return {
            "ok": True,
            "translated_text": final_text,
            "source_lang": src,
            "target_lang": tgt,
            "model_used": repo_id,
            "skipped_same_language": False,
            "offline": True,
        }
    except Exception as exc:
        return {
            "ok": False,
            "unavailable": False,
            "error": f"Translation failed: {exc}",
            "translated_text": "",
        }
