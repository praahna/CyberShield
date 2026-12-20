"""Multilingual Voice Scam Checker Transcription Service v3 (Faster Whisper Medium + CUDA).

Hardware-aware GPU acceleration:
- Automatically registers official venv `nvidia-cublas-cu12` / `nvidia-cudnn-cu12` DLL paths on Windows
- Preferred config: model_size="medium", device="cuda", compute_type="int8_float16", beam_size=5
- Graceful automatic fallback to device="cpu", compute_type="int8" if CUDA/VRAM unavailable
- Loads only ONE Whisper model at a time and reuses it across requests (thread-safe)

Reliability & Language Detection:
- Explicitly passes `kn`, `hi`, `en` with `task="transcribe"` when manually selected
- Flags uncertain Auto Detect results (especially Kannada vs Hindi) for manual override
- Detects repeated Kannada/Devanagari/Latin characters, single-char dominance, and loops
- Exact failure message:
  "Unable to recognise speech accurately. Please record again or select the correct language."
- Never translates or risk-scores unintelligible speech
"""

import ctypes
import gc
import math
import os
import re
import shutil
import site
import subprocess
import tempfile
import threading
import wave
from pathlib import Path
from typing import Any

import numpy as np

try:
    import ctranslate2
except Exception:
    ctranslate2 = None  # type: ignore


def _register_nvidia_dll_paths() -> list[str]:
    """Add pip-installed nvidia/*/bin dirs to DLL search path on Windows (no driver changes!)."""
    added: list[str] = []
    search_roots: list[Path] = []
    try:
        search_roots.extend(Path(p) for p in site.getsitepackages())
    except Exception:
        pass
    venv_sp = Path(__file__).resolve().parents[2] / ".venv" / "Lib" / "site-packages"
    if venv_sp.exists() and venv_sp not in search_roots:
        search_roots.append(venv_sp)

    for root in search_roots:
        nvidia_dir = root / "nvidia"
        if not nvidia_dir.exists():
            continue
        for bin_dir in nvidia_dir.glob("*/bin"):
            bstr = str(bin_dir)
            if bstr not in os.environ.get("PATH", ""):
                os.environ["PATH"] = bstr + os.pathsep + os.environ.get("PATH", "")
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(bstr)
                except OSError:
                    pass
            added.append(bstr)
    return added


_NVIDIA_DLL_DIRS = _register_nvidia_dll_paths()

try:
    from faster_whisper import WhisperModel  # type: ignore
    FASTER_WHISPER_AVAILABLE = True
except Exception:
    WhisperModel = None  # type: ignore
    FASTER_WHISPER_AVAILABLE = False

_MODEL_LOCK = threading.Lock()
_ACTIVE_MODEL_KEY: str | None = None
_ACTIVE_MODEL: Any = None
_ACTIVE_DEVICE: str | None = None
_ACTIVE_COMPUTE: str | None = None
_LAST_FALLBACK_REASON: str | None = None

LANG_MAP = {
    "auto": None,
    "en": "en",
    "english": "en",
    "kn": "kn",
    "kannada": "kn",
    "hi": "hi",
    "hindi": "hi",
}

LANG_LABELS = {
    "en": "English",
    "kn": "Kannada",
    "hi": "Hindi",
}

# Neutral domain terminology only — never full scam sentences!
TERMINOLOGY_PROMPTS: dict[str, str] = {
    "en": "Terms: OTP, ATM PIN, UPI, Aadhaar, PAN, KYC, bank account, digital arrest, money transfer, ₹, Rs.",
    "kn": "ಕನ್ನಡ ಶಬ್ದಗಳು: OTP, ATM PIN, UPI, ಆಧಾರ್, KYC, ಬ್ಯಾಂಕ್ ಖಾತೆ, ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್, ಹಣ, ₹.",
    "hi": "हिंदी शब्द: OTP, ATM PIN, UPI, आधार, KYC, बैंक खाता, डिजिटल अरेस्ट, पैसे, ₹.",
}

UNRELIABLE_MESSAGE = (
    "Unable to recognise speech accurately. "
    "Please record again or select the correct language."
)

NO_SPEECH_MESSAGE = (
    "No speech detected in this recording. "
    "Please ensure the audio is clear and contains spoken words."
)


def _check_cuda_runtime() -> dict[str, Any]:
    """Verify CTranslate2 CUDA visibility + cuBLAS / cuDNN DLL availability."""
    if ctranslate2 is None:
        return {"cuda_available": False, "reason": "ctranslate2 not installed"}
    try:
        count = ctranslate2.get_cuda_device_count()
    except Exception as exc:
        return {"cuda_available": False, "reason": f"CUDA probe failed: {exc}"}
    if count <= 0:
        return {"cuda_available": False, "reason": "No CUDA device detected"}

    _register_nvidia_dll_paths()
    dll_status: dict[str, bool] = {}
    for dll in ("cublas64_12.dll", "cublasLt64_12.dll", "cudnn64_9.dll"):
        try:
            ctypes.CDLL(dll)
            dll_status[dll] = True
        except OSError:
            dll_status[dll] = False

    missing = [k for k, ok in dll_status.items() if not ok]
    supported = []
    try:
        supported = sorted(ctranslate2.get_supported_compute_types("cuda"))
    except Exception:
        pass

    ready = len(missing) == 0 and ("int8_float16" in supported or "float16" in supported)
    return {
        "cuda_available": ready,
        "cuda_device_count": count,
        "supported_compute_types": supported,
        "dll_status": dll_status,
        "missing_dlls": missing,
        "nvidia_dll_dirs_registered": len(_NVIDIA_DLL_DIRS),
        "reason": None if ready else f"Missing CUDA runtime DLL(s): {', '.join(missing)}",
    }


def _find_ffmpeg() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        winget_pkgs = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
        if winget_pkgs.exists():
            matches = list(winget_pkgs.rglob("ffmpeg.exe"))
            if matches:
                ffmpeg_bin = str(matches[0])
                bin_dir = str(matches[0].parent)
                if bin_dir not in os.environ.get("PATH", ""):
                    os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")
                return ffmpeg_bin
    for candidate in (
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        "/usr/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def get_audio_status(
    model_name: str = "medium",
    preferred_device: str = "cuda",
    preferred_compute: str = "int8_float16",
    beam_size: int = 5,
) -> dict[str, Any]:
    """Return honest capability & GPU/CUDA runtime status."""
    ffmpeg_path = _find_ffmpeg()
    cuda_info = _check_cuda_runtime()
    is_english_only = model_name.lower().endswith(".en")

    if not FASTER_WHISPER_AVAILABLE:
        return {
            "available": False,
            "faster_whisper_installed": False,
            "ffmpeg_installed": bool(ffmpeg_path),
            "configured_model": model_name,
            "preferred_device": preferred_device,
            "active_device": None,
            "cuda": cuda_info,
            "multilingual": not is_english_only,
            "reason": "Faster Whisper is not installed in this Python environment.",
        }

    will_use_cuda = preferred_device.lower() == "cuda" and cuda_info.get("cuda_available", False)
    return {
        "available": True,
        "faster_whisper_installed": True,
        "ffmpeg_installed": bool(ffmpeg_path),
        "ffmpeg_path": ffmpeg_path,
        "configured_model": model_name,
        "preferred_device": preferred_device,
        "preferred_compute_type": preferred_compute,
        "beam_size": beam_size,
        "active_device": _ACTIVE_DEVICE or ("cuda" if will_use_cuda else "cpu"),
        "active_compute_type": _ACTIVE_COMPUTE or (preferred_compute if will_use_cuda else "int8"),
        "fallback_reason": _LAST_FALLBACK_REASON or (None if will_use_cuda or preferred_device != "cuda" else cuda_info.get("reason")),
        "cuda_available": cuda_info.get("cuda_available", False),
        "cuda": cuda_info,
        "multilingual": not is_english_only,
        "note": (
            "Audio is processed locally (16 kHz mono) and deleted immediately afterward. "
            "Supports Auto Detect, English (en), Kannada (kn), and Hindi (hi)."
        ),
    }


def _check_wav_duration(path: Path, max_seconds: int) -> tuple[bool, float | None]:
    if path.suffix.lower() != ".wav":
        return True, None
    try:
        with wave.open(str(path), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return (frames / float(rate)) <= max_seconds, round(frames / float(rate), 1)
    except Exception:
        pass
    return True, None


def _preprocess_audio_to_wav(src_path: Path, max_seconds: int) -> tuple[Path | None, bool, dict[str, float] | None]:
    """Convert audio to 16 kHz mono PCM WAV and normalize ONLY when non-silent speech exists.

    Critical fix: FFmpeg `loudnorm` can turn pure silence into full-scale (rms=1.0) clipping!
    So we always decode to plain 16 kHz mono first, measure RMS/peak, and only apply
    highpass/lowpass/loudnorm when there is genuine acoustic energy.
    """
    ffmpeg_bin = _find_ffmpeg()
    if not ffmpeg_bin:
        return None, False, _measure_wav_energy(src_path)

    fd_raw, raw_name = tempfile.mkstemp(prefix="cs_raw_", suffix=".wav")
    os.close(fd_raw)
    raw_path = Path(raw_name)

    cmd_plain = [
        ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src_path),
        "-t", str(max_seconds + 3),
        "-ac", "1",
        "-ar", "16000",
        "-c:a", "pcm_s16le",
        str(raw_path),
    ]
    try:
        proc = subprocess.run(cmd_plain, capture_output=True, timeout=20)
        if proc.returncode != 0 or not raw_path.exists() or raw_path.stat().st_size <= 100:
            raw_path.unlink(missing_ok=True)
            return None, False, _measure_wav_energy(src_path)
    except Exception:
        raw_path.unlink(missing_ok=True)
        return None, False, _measure_wav_energy(src_path)

    raw_energy = _measure_wav_energy(raw_path)
    # If silent or near-silent, DO NOT run loudnorm — return immediately so caller marks no_speech
    if raw_energy is not None and raw_energy["rms"] < 0.002 and raw_energy["peak"] < 0.01:
        return raw_path, True, raw_energy

    # Audio has real signal — apply gentle speech bandpass + loudness normalization
    fd_norm, norm_name = tempfile.mkstemp(prefix="cs_prep_", suffix=".wav")
    os.close(fd_norm)
    norm_path = Path(norm_name)

    cmd_norm = [
        ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(raw_path),
        "-af", "highpass=f=80,lowpass=f=7600,loudnorm=I=-16:TP=-1.5:LRA=11",
        "-ac", "1",
        "-ar", "16000",
        "-c:a", "pcm_s16le",
        str(norm_path),
    ]
    try:
        proc = subprocess.run(cmd_norm, capture_output=True, timeout=30)
        if proc.returncode == 0 and norm_path.exists() and norm_path.stat().st_size > 100:
            norm_energy = _measure_wav_energy(norm_path)
            # Guard against loudnorm clipping/NaN explosion
            if norm_energy is not None and 0.001 < norm_energy["rms"] < 0.85:
                raw_path.unlink(missing_ok=True)
                return norm_path, True, norm_energy
    except Exception:
        pass

    norm_path.unlink(missing_ok=True)
    return raw_path, True, raw_energy


def _measure_wav_energy(wav_path: Path) -> dict[str, float] | None:
    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_frames = wf.getnframes()
            rate = wf.getframerate()
            sampwidth = wf.getsampwidth()
            if n_frames == 0 or rate == 0 or sampwidth != 2:
                return None
            raw = wf.readframes(n_frames)
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        return {
            "duration": round(n_frames / float(rate), 2),
            "rms": round(float(np.sqrt(np.mean(samples ** 2))), 5),
            "peak": round(float(np.max(np.abs(samples))), 5),
        }
    except Exception:
        return None


def _detect_repetition_and_gibberish(text: str) -> tuple[bool, float, str | None]:
    """Detect repetitive Indic/Latin characters, syllable loops & gibberish hallucinations."""
    stripped = text.strip()
    non_space = [c for c in stripped if not c.isspace()]
    if not non_space:
        return True, 1.0, "Empty output"

    # 1. Consecutive identical letter/Indic characters (e.g., "ಕಕಕಕಕ", "ನನನನನ", "aaaaa").
    #    Exclude digits & punctuation so amounts like "100000" are NEVER flagged as gibberish!
    if re.search(r"([a-zA-Z\u0C80-\u0CFF\u0900-\u097F])\1{4,}", stripped):
        return True, 0.9, "Repeated identical character sequence detected."

    # 2. Space-separated single-character repetition (e.g., "ಅ ಅ ಅ ಅ", "ಕ ಕ ಕ ಕ")
    tokens = stripped.split()
    if len(tokens) >= 5:
        single_char_tokens = sum(1 for t in tokens if len(t) <= 2)
        if single_char_tokens / len(tokens) >= 0.72:
            return True, 0.85, "Repeated isolated character/syllable tokens detected."

    # 3. Single character dominating > 40% of the entire transcript
    freq: dict[str, int] = {}
    for c in non_space:
        freq[c] = freq.get(c, 0) + 1
    dom_ratio = max(freq.values()) / len(non_space)
    if len(non_space) >= 8 and dom_ratio > 0.42:
        return True, round(dom_ratio, 3), "Single character dominates the transcript."

    # 4. Repeated words / phrases across Latin, Kannada, and Devanagari
    words = re.findall(r"[a-zA-Z0-9\u0C80-\u0CFF\u0900-\u097F]+", stripped.lower())
    if len(words) < 4:
        return False, 0.0, None
    unique_ratio = len(set(words)) / float(len(words))
    # Phrase loop: same 1-3 word sequence repeated 3+ times in a row (works for Indic too!)
    if re.search(r"(\S+(?:\s+\S+){0,2})(?:\s+\1){2,}", stripped.lower()):
        return True, round(1.0 - unique_ratio, 3), "Repeated phrase loop detected."
    if len(words) >= 7 and unique_ratio < 0.40:
        return True, round(1.0 - unique_ratio, 3), "Too many repeated words detected."

    return False, round(1.0 - unique_ratio, 3), None


def _check_script_consistency(text: str, lang_code: str) -> tuple[bool, list[str]]:
    scripts: list[str] = []
    if re.search(r"[a-zA-Z]", text):
        scripts.append("en")
    if re.search(r"[\u0C80-\u0CFF]", text):
        scripts.append("kn")
    if re.search(r"[\u0900-\u097F]", text):
        scripts.append("hi")

    if lang_code == "kn":
        return ("kn" in scripts), scripts
    if lang_code == "hi":
        return ("hi" in scripts), scripts
    return ("en" in scripts or len(scripts) > 0), scripts


def _assess_reliability(
    text: str,
    seg_meta: list[dict[str, float]],
    target_lang: str,
    is_auto: bool = False,
    lang_prob_pct: float = 100.0,
) -> dict[str, Any]:
    """Evaluate speech recognition reliability (strictly separate from scam risk score!)."""
    if not text.strip():
        return {
            "status": "no_speech",
            "reliability_score": 0.0,
            "avg_logprob": None,
            "no_speech_prob": 1.0,
            "repetition_detected": False,
            "script_consistent": False,
            "detected_scripts": [],
            "language_uncertain": False,
            "warnings": ["No spoken words detected."],
        }

    avg_lp = sum(s["avg_logprob"] for s in seg_meta) / len(seg_meta) if seg_meta else -1.0
    max_ns = sum(s["no_speech_prob"] for s in seg_meta) / len(seg_meta) if seg_meta else 0.0
    max_comp = max((s["compression_ratio"] for s in seg_meta), default=1.0)

    conf_pct = max(0.0, min(100.0, 100.0 * math.exp(max(-3.0, min(0.0, avg_lp)))))
    rep_detected, rep_ratio, rep_reason = _detect_repetition_and_gibberish(text)
    script_ok, scripts = _check_script_consistency(text, target_lang)

    # Kannada & Hindi are frequently confused by auto-detect on short clips or loanwords
    lang_uncertain = bool(is_auto and lang_prob_pct < 82.0)

    warnings: list[str] = []
    score = conf_pct

    if max_ns > 0.65:
        score -= 22.0
        warnings.append("High background noise or silence probability detected.")
    if rep_detected or max_comp > 2.3:
        score -= 40.0
        warnings.append(rep_reason or "High text repetition detected — speech may be unintelligible.")
    if target_lang in {"kn", "hi"} and not script_ok:
        score -= 30.0
        expected_name = LANG_LABELS.get(target_lang, target_lang)
        warnings.append(
            f"Expected {expected_name} native script, but transcription produced a different script."
        )
    if lang_uncertain:
        warnings.append(
            f"Auto-detected language confidence is moderate ({lang_prob_pct:.0f}%). "
            "If this looks wrong (e.g., Kannada detected as Hindi), select the language manually and retry."
        )
    if avg_lp < -0.95:
        warnings.append("Low speech recognition confidence — please record more clearly or select the language manually.")

    score = round(max(0.0, min(100.0, score)), 1)

    if (
        rep_detected
        or avg_lp < -1.25
        or max_comp > 2.4
        or (target_lang in {"kn", "hi"} and not script_ok and score < 50.0)
        or (is_auto and target_lang in {"kn", "hi"} and lang_prob_pct < 60.0 and score < 55.0)
        or score < 38.0
    ):
        status = "unreliable"
    elif score < 68.0 or warnings:
        status = "review_required"
    else:
        status = "success"

    return {
        "status": status,
        "reliability_score": score,
        "avg_logprob": round(avg_lp, 3),
        "no_speech_prob": round(max_ns, 3),
        "compression_ratio": round(max_comp, 2),
        "repetition_detected": rep_detected,
        "repetition_ratio": rep_ratio,
        "script_consistent": script_ok,
        "detected_scripts": scripts,
        "language_uncertain": lang_uncertain,
        "warnings": warnings,
    }


def _get_model(model_name: str, preferred_device: str = "cuda", preferred_compute: str = "int8_float16"):
    """Load ONE Whisper model at a time (reused across calls) with automatic CPU INT8 fallback."""
    global _ACTIVE_MODEL_KEY, _ACTIVE_MODEL, _ACTIVE_DEVICE, _ACTIVE_COMPUTE, _LAST_FALLBACK_REASON

    desired_key = f"{model_name}:{preferred_device}:{preferred_compute}"
    with _MODEL_LOCK:
        if _ACTIVE_MODEL is not None and _ACTIVE_MODEL_KEY == desired_key:
            return _ACTIVE_MODEL, _ACTIVE_DEVICE, _ACTIVE_COMPUTE

        # Evict any previous model so we NEVER hold two large models in VRAM/RAM simultaneously
        if _ACTIVE_MODEL is not None:
            _ACTIVE_MODEL = None
            _ACTIVE_MODEL_KEY = None
            gc.collect()

        cuda_info = _check_cuda_runtime()
        if preferred_device.lower() == "cuda" and cuda_info.get("cuda_available"):
            try:
                _register_nvidia_dll_paths()
                mdl = WhisperModel(model_name, device="cuda", compute_type=preferred_compute)
                _ACTIVE_MODEL = mdl
                _ACTIVE_MODEL_KEY = desired_key
                _ACTIVE_DEVICE = "cuda"
                _ACTIVE_COMPUTE = preferred_compute
                _LAST_FALLBACK_REASON = None
                return _ACTIVE_MODEL, _ACTIVE_DEVICE, _ACTIVE_COMPUTE
            except Exception as exc:
                _LAST_FALLBACK_REASON = f"CUDA load failed ({exc}); fell back to CPU int8."
        elif preferred_device.lower() == "cuda":
            _LAST_FALLBACK_REASON = cuda_info.get("reason") or "CUDA unavailable; using CPU int8."
        else:
            _LAST_FALLBACK_REASON = None

        # Graceful CPU INT8 fallback
        mdl = WhisperModel(model_name, device="cpu", compute_type="int8")
        _ACTIVE_MODEL = mdl
        _ACTIVE_MODEL_KEY = desired_key
        _ACTIVE_DEVICE = "cpu"
        _ACTIVE_COMPUTE = "int8"
        return _ACTIVE_MODEL, _ACTIVE_DEVICE, _ACTIVE_COMPUTE


def transcribe_audio(
    audio_path: Path,
    language: str | None = None,
    model_name: str = "medium",
    device: str = "cuda",
    compute_type: str = "int8_float16",
    beam_size: int = 5,
    max_seconds: int = 60,
) -> dict[str, Any]:
    """Preprocess and transcribe audio locally with Faster Whisper (task='transcribe')."""
    ok_dur, duration = _check_wav_duration(audio_path, max_seconds)
    if not ok_dur:
        return {
            "ok": False,
            "unavailable": False,
            "transcription_status": "error",
            "error": f"Audio duration ({duration}s) exceeds the maximum allowed limit of {max_seconds} seconds.",
            "text": "",
        }

    if not FASTER_WHISPER_AVAILABLE:
        status = get_audio_status(model_name, device, compute_type, beam_size)
        return {
            "ok": False,
            "unavailable": True,
            "transcription_status": "unavailable",
            "error": status["reason"],
            "text": "",
        }

    req_raw = (language or "auto").strip().lower()
    lang_hint = LANG_MAP.get(req_raw, None)
    is_auto = lang_hint is None

    if model_name.lower().endswith(".en") and lang_hint != "en":
        return {
            "ok": False,
            "unavailable": False,
            "transcription_status": "error",
            "error": (
                f"Configured model '{model_name}' is English-only and cannot transcribe Kannada/Hindi "
                "or Auto Detect speech. Set WHISPER_MODEL=medium in backend/.env."
            ),
            "text": "",
        }

    prep_path, created_prep, energy = _preprocess_audio_to_wav(audio_path, max_seconds)
    work_path = prep_path if prep_path is not None else audio_path

    try:
        if energy is not None:
            if energy["duration"] > max_seconds + 2:
                return {
                    "ok": False,
                    "unavailable": False,
                    "transcription_status": "error",
                    "error": f"Audio length ({energy['duration']}s) exceeds the {max_seconds}s limit.",
                    "text": "",
                }
            if energy["rms"] < 0.002 and energy["peak"] < 0.01:
                return {
                    "ok": False,
                    "unavailable": False,
                    "no_speech": True,
                    "transcription_status": "no_speech",
                    "error": NO_SPEECH_MESSAGE,
                    "duration_seconds": energy["duration"],
                    "text": "",
                }

        model, active_dev, active_comp = _get_model(model_name, device, compute_type)
        prompt = TERMINOLOGY_PROMPTS.get(lang_hint) if lang_hint else None

        segments_iter, info = model.transcribe(
            str(work_path),
            language=lang_hint,
            task="transcribe",
            beam_size=max(1, int(beam_size)),
            best_of=max(1, int(beam_size)),
            temperature=0.0,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
            condition_on_previous_text=False,
            no_speech_threshold=0.6,
            initial_prompt=prompt,
        )

        detected_lang = getattr(info, "language", lang_hint or "unknown") or "unknown"
        detected_prob = round(float(getattr(info, "language_probability", 0.0) or 0.0) * 100.0, 1)
        detected_duration = getattr(info, "duration", None)

        if detected_duration and detected_duration > max_seconds + 2:
            return {
                "ok": False,
                "unavailable": False,
                "transcription_status": "error",
                "error": f"Audio length ({round(detected_duration, 1)}s) exceeds the {max_seconds}s limit.",
                "text": "",
            }

        seg_texts: list[str] = []
        seg_meta: list[dict[str, float]] = []
        for seg in segments_iter:
            txt = seg.text.strip()
            if txt:
                seg_texts.append(txt)
                seg_meta.append({
                    "avg_logprob": float(getattr(seg, "avg_logprob", -1.0)),
                    "no_speech_prob": float(getattr(seg, "no_speech_prob", 0.0)),
                    "compression_ratio": float(getattr(seg, "compression_ratio", 1.0)),
                })

        transcript = " ".join(seg_texts).strip()
        if not transcript:
            return {
                "ok": False,
                "unavailable": False,
                "no_speech": True,
                "transcription_status": "no_speech",
                "error": NO_SPEECH_MESSAGE,
                "detected_language": detected_lang,
                "detected_language_label": LANG_LABELS.get(detected_lang, detected_lang),
                "duration_seconds": round(detected_duration, 1) if detected_duration else duration,
                "model_used": model_name,
                "active_device": active_dev,
                "active_compute_type": active_comp,
                "text": "",
            }

        effective_lang = lang_hint or detected_lang
        reliability = _assess_reliability(
            transcript, seg_meta, effective_lang, is_auto=is_auto, lang_prob_pct=detected_prob
        )

        # STRICT GATE: NEVER generate translation or risk score for unintelligible/repetitive speech!
        if reliability["status"] == "unreliable":
            return {
                "ok": False,
                "unavailable": False,
                "unreliable": True,
                "transcription_status": "unreliable",
                "error": UNRELIABLE_MESSAGE,
                "text": "",
                "selected_language": req_raw,
                "detected_language": detected_lang,
                "detected_language_label": LANG_LABELS.get(detected_lang, detected_lang),
                "language_probability": detected_prob,
                "auto_detected": is_auto,
                "duration_seconds": round(detected_duration, 1) if detected_duration else (energy["duration"] if energy else duration),
                "model_used": model_name,
                "active_device": active_dev,
                "active_compute_type": active_comp,
                "beam_size_used": beam_size,
                "preprocessed_16khz_mono": created_prep,
                "reliability": reliability,
            }

        return {
            "ok": True,
            "unavailable": False,
            "transcription_status": reliability["status"],
            "text": transcript,
            "selected_language": req_raw,
            "detected_language": detected_lang,
            "detected_language_label": LANG_LABELS.get(detected_lang, detected_lang),
            "language_probability": detected_prob,
            "auto_detected": is_auto,
            "duration_seconds": round(detected_duration, 1) if detected_duration else (energy["duration"] if energy else duration),
            "model_used": model_name,
            "active_device": active_dev,
            "active_compute_type": active_comp,
            "beam_size_used": beam_size,
            "fallback_reason": _LAST_FALLBACK_REASON,
            "preprocessed_16khz_mono": created_prep,
            "reliability": reliability,
        }
    except Exception as exc:
        return {
            "ok": False,
            "unavailable": False,
            "transcription_status": "error",
            "error": f"Audio transcription failed: {exc}",
            "text": "",
        }
    finally:
        if created_prep and prep_path is not None and prep_path.exists():
            try:
                prep_path.unlink()
            except OSError:
                pass
