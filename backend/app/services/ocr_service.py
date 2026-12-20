"""Adaptive Multilingual Screenshot OCR Service v2 (OpenCV + Pillow + Tesseract).

Features:
- Dark-mode auto-inversion, deskewing, blur & blank-image detection
- Multi-candidate preprocessing preserving the original image as a candidate
- Word-level confidence via pytesseract.image_to_data (Output.DICT)
- Optional 'auto' language detection (avoids loading unneeded Indic packs)
- Preserves raw numbers & currency tokens (never invents or guesses digits!)
- Highlights uncertain words & suspicious numeric/currency OCR artifacts
- Strict 3-state outcome: 'success' | 'review_required' | 'unable'
- Zero external AI calls; temp files are deleted by caller context manager
"""

import os
import re
import shutil
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image
import pytesseract
from pytesseract import Output

PROJECT_TESSDATA_DIR = Path(__file__).resolve().parents[2] / "tessdata"

LANG_LABELS = {
    "eng": "English",
    "kan": "Kannada",
    "hin": "Hindi",
}

UNREADABLE_MESSAGE = (
    "Unable to read this screenshot clearly. "
    "Please upload a clearer image or enter the message manually."
)


def _resolve_tessdata_config() -> str:
    """Use local backend/tessdata if present (bundles eng, kan, hin without admin rights)."""
    if PROJECT_TESSDATA_DIR.exists() and any(PROJECT_TESSDATA_DIR.glob("*.traineddata")):
        os.environ["TESSDATA_PREFIX"] = str(PROJECT_TESSDATA_DIR)
        # Do NOT wrap path in quotes — pytesseract forwards quotes literally on Windows
        return f"--tessdata-dir {PROJECT_TESSDATA_DIR.as_posix()}"
    return ""


def get_ocr_status(tesseract_cmd: str = "") -> dict[str, Any]:
    """Check Tesseract binary availability and installed language packs."""
    cmd = tesseract_cmd or shutil.which("tesseract")
    if not cmd:
        for candidate in (
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            "/usr/bin/tesseract",
            "/usr/local/bin/tesseract",
        ):
            if Path(candidate).exists():
                cmd = candidate
                break

    if not cmd:
        return {
            "available": False,
            "reason": (
                "Tesseract OCR is not installed or not on PATH. "
                "Install Tesseract with eng, kan, and hin traineddata files, "
                "or paste the text manually in the Message Scanner."
            ),
            "installed_languages": [],
            "install_instructions": (
                "Windows: Install from UB Mannheim Tesseract releases and check Kannada (kan) & Hindi (hin) data packs, "
                "or set TESSERACT_CMD in backend/.env. "
                "Ubuntu/Debian: sudo apt install tesseract-ocr tesseract-ocr-kan tesseract-ocr-hin"
            ),
        }

    pytesseract.pytesseract.tesseract_cmd = cmd
    tessdata_cfg = _resolve_tessdata_config()
    try:
        langs = pytesseract.get_languages(config=tessdata_cfg)
        return {
            "available": True,
            "command": cmd,
            "tessdata_dir": str(PROJECT_TESSDATA_DIR) if tessdata_cfg else "system",
            "installed_languages": sorted(langs),
            "supported_cybershield_langs": [l for l in ("eng", "kan", "hin") if l in langs],
            "missing_cybershield_langs": [l for l in ("eng", "kan", "hin") if l not in langs],
        }
    except Exception as exc:
        return {
            "available": False,
            "reason": f"Tesseract binary found at '{cmd}' but failed to initialize: {exc}",
            "installed_languages": [],
        }


# ---------------------------------------------------------------------------
# Image Analysis & Adaptive Preprocessing Helpers
# ---------------------------------------------------------------------------
def _load_cv_image(image_path: Path) -> np.ndarray | None:
    """Safely load Unicode Windows paths with OpenCV."""
    try:
        raw = np.fromfile(str(image_path), dtype=np.uint8)
        img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
        if img is not None:
            return img
    except Exception:
        pass
    try:
        with Image.open(image_path) as pim:
            return cv2.cvtColor(np.array(pim.convert("RGB")), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def _measure_sharpness(gray: np.ndarray) -> float:
    """Measure focus sharpness using Laplacian variance normalized to <=1000px width."""
    h, w = gray.shape[:2]
    if w > 1000:
        scale = 1000.0 / w
        gray = cv2.resize(gray, (int(w * scale), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def _is_blank_or_uniform(gray: np.ndarray) -> bool:
    """Detect blank, solid-color, or nearly empty screenshots."""
    std = float(np.std(gray))
    if std < 5.0:
        return True
    edges = cv2.Canny(gray, 50, 150)
    edge_ratio = float(np.count_nonzero(edges)) / max(1, edges.size)
    return edge_ratio < 0.0015 and std < 14.0


def _estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate minor text skew angle in degrees using foreground minAreaRect."""
    try:
        _, bin_inv = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        coords = np.column_stack(np.where(bin_inv > 0))
        if len(coords) < 80:
            return 0.0
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
        if 0.6 <= abs(angle) <= 12.0:
            return float(angle)
    except Exception:
        pass
    return 0.0


def _rotate_image(gray: np.ndarray, angle: float) -> np.ndarray:
    h, w = gray.shape[:2]
    center = (w // 2, h // 2)
    mat = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(
        gray, mat, (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _add_border(img: np.ndarray, pad: int = 18) -> np.ndarray:
    """White quiet border helps Tesseract detect edge characters cleanly."""
    return cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)


def _build_candidates(bgr: np.ndarray) -> tuple[list[tuple[str, np.ndarray]], dict[str, Any]]:
    """Build OCR image candidates while preserving the original (or polarity-fixed) image."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    mean_lum = float(np.mean(gray))
    is_dark = mean_lum < 120.0
    sharpness = _measure_sharpness(gray)
    is_blank = _is_blank_or_uniform(gray)

    # Check both raw and dark-mode inverted polarity (Tesseract strongly prefers dark text on light bg)
    work = cv2.bitwise_not(gray) if is_dark else gray.copy()

    # Check minor skew and deskew only when meaningful
    skew = _estimate_skew_angle(work)
    if abs(skew) >= 0.6:
        work = _rotate_image(work, skew)

    candidates: list[tuple[str, np.ndarray]] = []

    # Candidate 1: Original normalized (best for thin Rupee symbols and Indic matras)
    candidates.append(("original", _add_border(work)))

    # Candidate 2: Upscaled + gentle CLAHE + mild sharpen (helps low-res screenshots)
    if w < 1400 or h < 400:
        scale = min(3.0, max(1.8, 1600.0 / max(1, w)))
        up = cv2.resize(work, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    else:
        up = work.copy()
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    enhanced = clahe.apply(up)
    # Mild unsharp mask
    blur_ref = cv2.GaussianBlur(enhanced, (0, 0), 1.0)
    sharpened = cv2.addWeighted(enhanced, 1.35, blur_ref, -0.35, 0)
    candidates.append(("enhanced", _add_border(sharpened)))

    # Candidate 3: Denoised + adaptive Gaussian threshold (helps noisy/uneven lighting)
    denoised = cv2.bilateralFilter(up, d=7, sigmaColor=40, sigmaSpace=40)
    block = 31 if min(denoised.shape[:2]) >= 120 else 15
    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block, 11
    )
    candidates.append(("adaptive_thresh", _add_border(thresh)))

    metrics = {
        "width": w,
        "height": h,
        "mean_luminance": round(mean_lum, 1),
        "dark_mode_detected": is_dark,
        "sharpness_score": round(sharpness, 1),
        "skew_corrected_deg": round(skew, 2),
        "is_blank": is_blank,
        "low_resolution": w < 420 or h < 80,
    }
    return candidates, metrics


# ---------------------------------------------------------------------------
# Text Quality, Script Detection & Uncertain Word Analysis
# ---------------------------------------------------------------------------
def _detect_scripts(text: str) -> list[str]:
    scripts: list[str] = []
    if re.search(r"[a-zA-Z]", text):
        scripts.append("eng")
    if re.search(r"[\u0C80-\u0CFF]", text):
        scripts.append("kan")
    if re.search(r"[\u0900-\u097F]", text):
        scripts.append("hin")
    return scripts


def _is_meaningful_char(ch: str) -> bool:
    if ch.isspace():
        return True
    cp = ord(ch)
    if ch.isalnum():
        return True
    if 0x0C80 <= cp <= 0x0CFF or 0x0900 <= cp <= 0x097F:
        return True
    if ch in "₹$€£.,:;!?@#%&()[]{}-+*/='\"’‘“”–—|":
        return True
    return False


def _assess_text_quality(
    text: str,
    words: list[dict[str, Any]],
    expected_langs: list[str],
    sharpness: float,
) -> dict[str, Any]:
    """Evaluate OCR extraction reliability using confidence, readability & noise signals."""
    stripped = text.strip()
    if not stripped or not words:
        return {
            "quality_score": 0.0,
            "avg_confidence": 0.0,
            "low_conf_ratio": 1.0,
            "meaningful_char_ratio": 0.0,
            "recognized_word_coverage": 0.0,
            "repeated_noise_found": False,
            "uncertain_words": [],
            "detected_scripts": [],
        }

    confs = [w["confidence"] for w in words if w["confidence"] >= 0]
    avg_conf = sum(confs) / len(confs) if confs else 0.0
    low_conf_ratio = (
        sum(1 for c in confs if c < 60) / len(confs) if confs else 1.0
    )

    non_space = [c for c in stripped if not c.isspace()]
    meaningful_ratio = (
        sum(1 for c in non_space if _is_meaningful_char(c)) / max(1, len(non_space))
    )

    # Weird symbol/control ratio (excluding standard punctuation & Indic/Latin/digits)
    junk_chars = sum(
        1 for c in non_space
        if not (c.isalnum() or 0x0C80 <= ord(c) <= 0x0CFF or 0x0900 <= ord(c) <= 0x097F or c in "₹$€£.,:;!?-'\"()%/&@")
    )
    junk_ratio = junk_chars / max(1, len(non_space))

    # Repeated meaningless characters (e.g., "-----", "||||", "xxxxx", ".....")
    repeated_noise = bool(re.search(r"([^\w\u0C80-\u0CFF\u0900-\u097F])\1{3,}|([a-zA-Z])\2{4,}", stripped))

    # Valid readable word coverage
    valid_words = 0
    uncertain_words: list[dict[str, Any]] = []
    seen_uncertain: set[str] = set()

    # Predecessor tokens where Tesseract often collapses '₹' into '8', '08', 'Z', '£', or '€'
    currency_context_prev = {
        "of", "pay", "fee", "fees", "deposit", "stipend", "salary", "bonus",
        "charge", "charges", "amount", "for", "just", "only", "worth", "rs",
        "rs.", "inr", "send", "transfer", "loan", "fine", "bill", "refund",
    }

    for idx, w in enumerate(words):
        tok = w["text"].strip()
        conf = w["confidence"]
        prev_tok = words[idx - 1]["text"].strip().lower() if idx > 0 else ""
        has_word_char = any(
            ch.isalnum() or 0x0C80 <= ord(ch) <= 0x0CFF or 0x0900 <= ord(ch) <= 0x097F
            for ch in tok
        )
        if has_word_char and len(tok) >= 1:
            valid_words += 1

        reason = None
        # Highlight suspicious OCR currency/number confusions (e.g. "08999", "8999" after "of/fee", "₹?99", "l999")
        # WITHOUT silently replacing or guessing any digit!
        if re.fullmatch(r"0[839][0-9]{3,}", tok) or re.search(r"[₹Rs]\s*[^\d\s,\.]+\d|\b[Il|O]\d{2,}\b|\d+[₹?§|]\d*", tok):
            reason = "Possible currency/digit OCR confusion — verify original amount"
        elif prev_tok in currency_context_prev and re.fullmatch(r"[8Z£€¢§][0-9,]{2,}(?:\.\d+)?", tok):
            reason = "Possible '₹' misread as a digit/symbol — verify original amount"
        elif re.search(r"[₹$€£]", tok):
            if conf < 80:
                reason = "Currency symbol/amount — verify exact digits"
        elif conf < 68 and tok:
            reason = f"Low OCR confidence ({round(conf)}%)"

        if reason and tok not in seen_uncertain and len(uncertain_words) < 25:
            seen_uncertain.add(tok)
            uncertain_words.append({
                "text": tok,
                "confidence": round(conf, 1),
                "reason": reason,
            })

    word_coverage = valid_words / max(1, len(words))

    # Script consistency bonus/penalty
    scripts = _detect_scripts(stripped)
    script_bonus = 0.0
    if expected_langs and len(expected_langs) > 0:
        matched_scripts = sum(1 for s in scripts if s in expected_langs)
        if matched_scripts > 0:
            script_bonus = 4.0 * matched_scripts
        if "kan" in expected_langs and "kan" not in scripts and len(expected_langs) == 1:
            script_bonus -= 12.0
        if "hin" in expected_langs and "hin" not in scripts and len(expected_langs) == 1:
            script_bonus -= 12.0

    # Mild sharpness penalty (never overrides crisp text reading on clean low-res renders)
    blur_penalty = 0.0
    if sharpness < 18.0:
        blur_penalty = 35.0
    elif sharpness < 38.0:
        blur_penalty = 14.0

    quality = (
        0.58 * avg_conf
        + 18.0 * meaningful_ratio
        + 14.0 * word_coverage
        + 10.0 * (1.0 - min(1.0, junk_ratio * 2.5))
        + script_bonus
        - (10.0 if repeated_noise else 0.0)
        - blur_penalty
    )
    quality = max(0.0, min(100.0, quality))

    return {
        "quality_score": round(quality, 1),
        "avg_confidence": round(avg_conf, 1),
        "low_conf_ratio": round(low_conf_ratio, 3),
        "meaningful_char_ratio": round(meaningful_ratio, 3),
        "junk_ratio": round(junk_ratio, 3),
        "recognized_word_coverage": round(word_coverage, 3),
        "repeated_noise_found": repeated_noise,
        "uncertain_words": uncertain_words,
        "detected_scripts": scripts,
    }


def _run_tesseract_data(
    img: np.ndarray,
    lang_arg: str,
    psm: int,
    tessdata_cfg: str,
) -> tuple[str, list[dict[str, Any]]]:
    """Run Tesseract image_to_data and reconstruct clean line-ordered text + word records."""
    cfg = f"--oem 3 --psm {psm} {tessdata_cfg}".strip()
    data = pytesseract.image_to_data(img, lang=lang_arg, config=cfg, output_type=Output.DICT)
    n = len(data.get("text", []))
    words: list[dict[str, Any]] = []
    lines: dict[tuple[int, int, int], list[str]] = {}

    for i in range(n):
        tok = (data["text"][i] or "").strip()
        if not tok:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1.0
        key = (
            int(data.get("block_num", [0])[i]),
            int(data.get("par_num", [0])[i]),
            int(data.get("line_num", [0])[i]),
        )
        lines.setdefault(key, []).append(tok)
        words.append({"text": tok, "confidence": conf})

    reconstructed = "\n".join(" ".join(tokens) for tokens in lines.values()).strip()
    return reconstructed, words


def _candidate_lang_combos(requested: list[str], installed: set[str]) -> tuple[list[str], bool, list[str]]:
    """Return (lang_combo_strings, is_auto, missing_langs)."""
    is_auto = any(l == "auto" for l in requested)
    clean_req = [l for l in requested if l in LANG_LABELS]
    missing = [l for l in clean_req if l not in installed]
    valid = [l for l in clean_req if l in installed]

    if is_auto:
        combos: list[str] = []
        if "eng" in installed:
            combos.append("eng")
        if "kan" in installed and "eng" in installed:
            combos.append("eng+kan")
        if "hin" in installed and "eng" in installed:
            combos.append("eng+hin")
        if "kan" in installed:
            combos.append("kan")
        if "hin" in installed:
            combos.append("hin")
        return combos or (["eng"] if "eng" in installed else sorted(installed)[:1]), True, missing

    if not valid:
        if "eng" in installed:
            return ["eng"], False, missing
        return [], False, missing

    return ["+".join(valid)], False, missing


def extract_text_from_image(
    image_path: Path,
    languages: list[str] | None = None,
    tesseract_cmd: str = "",
) -> dict[str, Any]:
    """Run adaptive OCR pipeline returning structured confidence & quality assessment."""
    status = get_ocr_status(tesseract_cmd)
    if not status.get("available"):
        return {
            "ok": False,
            "unavailable": True,
            "extraction_status": "unable",
            "error": status.get("reason", "Tesseract OCR is unavailable."),
            "install_instructions": status.get("install_instructions", ""),
            "text": "",
        }

    installed = set(status.get("installed_languages", []))
    requested = [l.strip().lower() for l in (languages or ["eng"]) if l.strip()]
    combos, is_auto, missing_langs = _candidate_lang_combos(requested, installed)
    if not combos:
        return {
            "ok": False,
            "unavailable": True,
            "extraction_status": "unable",
            "error": "No requested OCR language packs are installed in Tesseract.",
            "installed_languages": sorted(installed),
            "text": "",
        }

    bgr = _load_cv_image(image_path)
    if bgr is None:
        return {
            "ok": False,
            "unavailable": False,
            "extraction_status": "unable",
            "error": UNREADABLE_MESSAGE,
            "text": "",
        }

    candidates, img_metrics = _build_candidates(bgr)

    # Immediately reject blank/uniform images (never run OCR to produce garbage)
    if img_metrics["is_blank"]:
        return {
            "ok": False,
            "unavailable": False,
            "extraction_status": "unable",
            "error": UNREADABLE_MESSAGE,
            "quality_warning": "This image appears blank or contains almost no visible text.",
            "image_metrics": img_metrics,
            "ocr_confidence": 0.0,
            "quality_score": 0.0,
            "text": "",
        }

    # Immediately reject severely blurred images (sharpness < 14 Laplacian var on 1000px scale)
    if img_metrics["sharpness_score"] < 14.0:
        return {
            "ok": False,
            "unavailable": False,
            "extraction_status": "unable",
            "error": UNREADABLE_MESSAGE,
            "quality_warning": "This screenshot is too blurry for reliable text extraction.",
            "image_metrics": img_metrics,
            "ocr_confidence": 0.0,
            "quality_score": 0.0,
            "text": "",
        }

    tessdata_cfg = _resolve_tessdata_config()
    best: dict[str, Any] | None = None

    try:
        for combo_idx, lang_arg in enumerate(combos):
            expected_list = lang_arg.split("+")
            # For auto mode, avoid running unnecessary Indic packs when clean English already succeeded!
            if is_auto and combo_idx > 0 and best is not None:
                bq = best["quality"]
                if (
                    bq["avg_confidence"] >= 86.0
                    and bq["quality_score"] >= 84.0
                    and bq["meaningful_char_ratio"] >= 0.94
                    and bq["low_conf_ratio"] <= 0.12
                ):
                    break

            for cand_name, cand_img in candidates:
                # Primary PSM 6 (uniform text block); try PSM 3 fallback if result is weak
                psms = (6,) if (best and best["quality"]["avg_confidence"] >= 88.0) else (6, 3)
                for psm in psms:
                    txt, words = _run_tesseract_data(cand_img, lang_arg, psm, tessdata_cfg)
                    q = _assess_text_quality(txt, words, expected_list, img_metrics["sharpness_score"])
                    score = q["quality_score"]
                    # Prefer higher meaningful text length slightly when scores tie
                    rank = score + min(3.0, len(txt) / 200.0)
                    if best is None or rank > best["rank"]:
                        best = {
                            "rank": rank,
                            "text": txt,
                            "quality": q,
                            "lang_arg": lang_arg,
                            "candidate": cand_name,
                            "psm": psm,
                        }
                    # Early exit for crisp, high-confidence single-language extraction
                    if q["avg_confidence"] >= 90.0 and q["quality_score"] >= 88.0 and not q["uncertain_words"] and not is_auto:
                        break
                if best and best["quality"]["avg_confidence"] >= 90.0 and best["quality"]["quality_score"] >= 88.0 and not is_auto:
                    break
    except pytesseract.TesseractNotFoundError:
        return {
            "ok": False,
            "unavailable": True,
            "extraction_status": "unable",
            "error": "Tesseract OCR executable could not be found.",
            "text": "",
        }
    except Exception as exc:
        return {
            "ok": False,
            "unavailable": False,
            "extraction_status": "unable",
            "error": f"OCR failed to read this image: {exc}",
            "text": "",
        }

    if not best or not best["text"].strip():
        return {
            "ok": False,
            "unavailable": False,
            "extraction_status": "unable",
            "error": UNREADABLE_MESSAGE,
            "quality_warning": "No readable text could be detected in this screenshot.",
            "image_metrics": img_metrics,
            "ocr_confidence": 0.0,
            "quality_score": 0.0,
            "text": "",
        }

    q = best["quality"]
    text = best["text"]
    detected_scripts = q["detected_scripts"]

    # Determine unreadable vs manual review vs clean success
    is_unreadable = (
        q["avg_confidence"] < 42.0
        or q["quality_score"] < 40.0
        or q["meaningful_char_ratio"] < 0.72
        or q["junk_ratio"] > 0.25
        or (img_metrics["sharpness_score"] < 28.0 and q["avg_confidence"] < 62.0)
        or len(re.sub(r"\s+", "", text)) < 3
    )

    if is_unreadable:
        return {
            "ok": False,
            "unavailable": False,
            "extraction_status": "unable",
            "error": UNREADABLE_MESSAGE,
            "quality_warning": (
                f"Low readability detected (OCR confidence {q['avg_confidence']}%, "
                f"sharpness {img_metrics['sharpness_score']})."
            ),
            "ocr_confidence": q["avg_confidence"],
            "quality_score": q["quality_score"],
            "image_metrics": img_metrics,
            "detected_languages": detected_scripts,
            "used_languages": best["lang_arg"].split("+"),
            "missing_languages": missing_langs,
            "text": "",
        }

    warnings: list[str] = []
    if img_metrics["sharpness_score"] < 55.0:
        warnings.append("Image appears slightly blurred — double-check extracted words and amounts.")
    if img_metrics["low_resolution"]:
        warnings.append("Low-resolution screenshot detected — small symbols like ₹ may need manual confirmation.")
    if q["avg_confidence"] < 75.0:
        warnings.append(f"Moderate OCR confidence ({q['avg_confidence']}%) — please review text carefully.")
    if q["uncertain_words"]:
        warnings.append(f"{len(q['uncertain_words'])} word(s) or currency token(s) flagged for manual review.")
    if q["repeated_noise_found"]:
        warnings.append("Repeated symbol noise detected — please edit out stray characters before scanning.")
    if missing_langs:
        warnings.append(f"Missing Tesseract language pack(s): {', '.join(missing_langs)}.")

    needs_review = (
        q["avg_confidence"] < 78.0
        or q["quality_score"] < 74.0
        or len(q["uncertain_words"]) > 0
        or img_metrics["sharpness_score"] < 55.0
        or img_metrics["low_resolution"]
        or q["repeated_noise_found"]
    )
    extraction_status = "review_required" if needs_review else "success"

    return {
        "ok": True,
        "unavailable": False,
        "extraction_status": extraction_status,
        "text": text,
        "extracted_text": text,
        "character_count": len(text),
        "ocr_confidence": q["avg_confidence"],
        "quality_score": q["quality_score"],
        "quality_metrics": {
            "avg_confidence": q["avg_confidence"],
            "low_conf_ratio": q["low_conf_ratio"],
            "meaningful_char_ratio": q["meaningful_char_ratio"],
            "recognized_word_coverage": q["recognized_word_coverage"],
            "repeated_noise_found": q["repeated_noise_found"],
        },
        "image_metrics": img_metrics,
        "preprocessing_used": best["candidate"],
        "psm_used": best["psm"],
        "auto_detect_used": is_auto,
        "used_languages": best["lang_arg"].split("+"),
        "detected_languages": detected_scripts,
        "detected_language_labels": [LANG_LABELS.get(s, s) for s in detected_scripts],
        "missing_languages": missing_langs,
        "uncertain_words": q["uncertain_words"],
        "quality_warnings": warnings,
    }
