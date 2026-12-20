"""34-Image Diverse Synthetic Screenshot OCR Evaluation & Regression Suite.

Tests:
- English, Kannada, Hindi, Kannada-English mixed, Hindi-English mixed
- Currency symbols (₹, Rs., INR), percentages, dates, numbers
- Light mode, Dark mode, low-resolution, slightly noisy, skewed screenshots
- Heavily blurred & blank screenshots (must return extraction_status='unable',
  NEVER Low Risk / 0/100, and NEVER increment ScanStatistics!)
- Auto Detect Language mode
- Honest CER (Character Error Rate) & WER (Word Error Rate) via Levenshtein distance
"""

import io
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import TestConfig
from app import create_app
from app.extensions import db
from app.models import ScanStatistics
from app.services.ocr_service import (
    UNREADABLE_MESSAGE,
    extract_text_from_image,
    get_ocr_status,
)

FONT_LATIN = r"C:\Windows\Fonts\arial.ttf"
FONT_INDIC = r"C:\Windows\Fonts\Nirmala.ttc"


def _load_font(indic: bool, size: int):
    path = FONT_INDIC if indic and Path(FONT_INDIC).exists() else FONT_LATIN
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _levenshtein(seq1, seq2) -> int:
    m, n = len(seq1), len(seq2)
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        prev, dp[0] = dp[0], i
        for j in range(1, n + 1):
            cur = dp[j]
            cost = 0 if seq1[i - 1] == seq2[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return dp[n]


def _cer(ref: str, hyp: str) -> float:
    r = " ".join(ref.split())
    h = " ".join(hyp.split())
    return _levenshtein(r, h) / max(1, len(r))


def _wer(ref: str, hyp: str) -> float:
    r = ref.split()
    h = hyp.split()
    return _levenshtein(r, h) / max(1, len(r))


def _render_screenshot(
    text: str,
    indic: bool = False,
    dark: bool = False,
    font_size: int = 30,
    blur_radius: float = 0.0,
    rotate_deg: float = 0.0,
    noise_std: float = 0.0,
    blank: bool = False,
    size: tuple[int, int] | None = None,
) -> Path:
    bg = (18, 28, 45) if dark else (255, 255, 255)
    fg = (242, 246, 252) if dark else (15, 23, 42)
    lines = text.splitlines() or [""]
    if size is None:
        w = max(560, int(max(len(l) for l in lines) * font_size * 0.62) + 80)
        h = max(140, len(lines) * int(font_size * 1.55) + 70)
    else:
        w, h = size

    img = Image.new("RGB", (w, h), bg)
    if not blank:
        draw = ImageDraw.Draw(img)
        font = _load_font(indic, font_size)
        y = 32
        for line in lines:
            draw.text((32, y), line, fill=fg, font=font)
            y += int(font_size * 1.55)

    if rotate_deg:
        img = img.rotate(rotate_deg, expand=True, fillcolor=bg)
    if noise_std > 0:
        arr = np.array(img, dtype=np.float32)
        rng = np.random.default_rng(7)
        arr += rng.normal(0, noise_std, arr.shape)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if blur_radius > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    f = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    path = Path(f.name)
    f.close()
    img.save(path, format="PNG")
    return path


# 34 diverse synthetic screenshot test definitions
# (id, group, langs, indic, dark, font_size, blur, rotate, noise, blank, text)
CASES = [
    # --- English Light (6) ---
    ("en_l1", "en_light", ["eng"], False, False, 30, 0, 0, 0, False, "URGENT: Share your OTP immediately\nor your bank account will be blocked."),
    ("en_l2", "en_light", ["eng"], False, False, 28, 0, 0, 0, False, "Congratulations! You are selected for a paid internship.\nMonthly stipend is Rs. 35,000."),
    ("en_l3", "en_light", ["eng"], False, False, 28, 0, 0, 0, False, "Your electricity bill is overdue.\nPower disconnects tonight at 9:30 PM."),
    ("en_l4", "en_light", ["eng"], False, False, 28, 0, 0, 0, False, "Meeting at the college library at 4 PM\nto review our project presentation."),
    ("en_l5", "en_light", ["eng"], False, False, 26, 0, 0, 0, False, "Safety Tip: Never share your OTP or PIN\nwith anyone on a phone call."),
    ("en_l6", "en_light", ["eng"], False, False, 28, 0, 0, 0, False, "CBI notice: Stay on video call.\nDo not inform family members."),

    # --- English Dark Mode (4) ---
    ("en_d1", "en_dark", ["eng"], False, True, 30, 0, 0, 0, False, "Your KYC expired today.\nUpdate immediately to keep your account."),
    ("en_d2", "en_dark", ["eng"], False, True, 28, 0, 0, 0, False, "Install AnyDesk and share the 9-digit code\nfor your instant refund."),
    ("en_d3", "en_dark", ["eng"], False, True, 28, 0, 0, 0, False, "Transfer INR 2,500 verification fee\nbefore 19 December 2026."),
    ("en_d4", "en_dark", ["eng"], False, True, 28, 0, 0, 0, False, "Scan this QR code and enter UPI PIN\nto receive your cashback."),

    # --- Currency, Dates, Percentages & Numbers (5) ---
    ("cur_1", "currency", ["eng"], True, False, 32, 0, 0, 0, False, "Pay a refundable registration fee of ₹999\nto confirm your position."),
    ("cur_2", "currency", ["eng"], True, False, 32, 0, 0, 0, False, "Monthly stipend ₹35,000 and bonus ₹5,000\nby 25-12-2026."),
    ("cur_3", "currency", ["eng"], False, False, 30, 0, 0, 0, False, "Deposit Rs. 2,000 for 25% daily returns.\nOffer ends 31/12/2026."),
    ("cur_4", "currency", ["eng"], False, True, 30, 0, 0, 0, False, "Pre-approved loan INR 2,00,000.\nFile charge Rs. 1,499 only."),
    ("cur_5", "currency", ["eng"], True, False, 30, 0, 0, 0, False, "Flash Sale: 90% OFF item for ₹4,999.\nPrepaid UPI only."),

    # --- Kannada (3) ---
    ("kn_1", "kannada", ["kan"], True, False, 32, 0, 0, 0, False, "ನಿಮ್ಮ ಖಾತೆ ಬ್ಲಾಕ್ ಆಗುತ್ತದೆ"),
    ("kn_2", "kannada", ["kan"], True, False, 32, 0, 0, 0, False, "ಒಟಿಪಿ ಯಾರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ"),
    ("kn_3", "kannada", ["kan"], True, True, 32, 0, 0, 0, False, "ತಕ್ಷಣ ಹಣ ವರ್ಗಾಯಿಸಿ"),

    # --- Hindi (3) ---
    ("hi_1", "hindi", ["hin"], True, False, 32, 0, 0, 0, False, "आपका खाता आज बंद हो जाएगा"),
    ("hi_2", "hindi", ["hin"], True, False, 32, 0, 0, 0, False, "ओटीपी किसी के साथ साझा न करें"),
    ("hi_3", "hindi", ["hin"], True, True, 32, 0, 0, 0, False, "तुरंत पैसे ट्रांसफर करें"),

    # --- Mixed Kannada-English & Hindi-English (4) ---
    ("mix_ke1", "mixed", ["eng", "kan"], True, False, 32, 0, 0, 0, False, "ತುರ್ತು: Share your OTP immediately"),
    ("mix_ke2", "mixed", ["eng", "kan"], True, True, 32, 0, 0, 0, False, "KYC update ಮಾಡಿ illadiddare block"),
    ("mix_he1", "mixed", ["eng", "hin"], True, False, 32, 0, 0, 0, False, "तुरंत share your ATM PIN now"),
    ("mix_he2", "mixed", ["eng", "hin"], True, True, 32, 0, 0, 0, False, "Account block होगा update KYC"),

    # --- Low-Res, Noisy & Skewed (3) ---
    ("lowres_1", "degraded", ["eng"], False, False, 15, 0, 0, 0, False, "Share OTP now to verify account."),
    ("noise_1", "degraded", ["eng"], False, False, 28, 0, 0, 12.0, False, "Pay Rs. 1,500 processing fee today."),
    ("skew_1", "degraded", ["eng"], False, False, 30, 0, 3.0, 0, False, "Urgent KYC update required immediately."),

    # --- Heavily Blurred (MUST BE UNABLE!) (3) ---
    ("blur_1", "unreadable", ["auto"], False, False, 28, 7.0, 0, 0, False, "Completely blurred message about bank OTP"),
    ("blur_2", "unreadable", ["eng"], False, True, 28, 8.5, 0, 0, False, "Blurred dark mode WhatsApp screenshot"),
    ("blur_3", "unreadable", ["auto"], True, False, 30, 9.0, 0, 0, False, "₹999 fee blurred image text"),

    # --- Blank / Empty (MUST BE UNABLE!) (3) ---
    ("blank_1", "unreadable", ["auto"], False, False, 28, 0, 0, 0, True, ""),
    ("blank_2", "unreadable", ["eng"], False, True, 28, 0, 0, 0, True, ""),
    ("blank_3", "unreadable", ["kan"], True, False, 28, 0, 0, 0, True, ""),
]


def test_tesseract_is_available():
    assert get_ocr_status()["available"] is True


def test_all_blurred_and_blank_are_rejected_and_not_counted():
    app = create_app(TestConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        for cid, group, langs, indic, dark, fsize, blur, rot, noise, blank, text in CASES:
            if group != "unreadable":
                continue
            path = _render_screenshot(text, indic=indic, dark=dark, font_size=fsize, blur_radius=blur, rotate_deg=rot, noise_std=noise, blank=blank)
            try:
                with open(path, "rb") as fh:
                    resp = client.post(
                        "/api/screenshot",
                        data={"file": (io.BytesIO(fh.read()), f"{cid}.png"), "languages": ",".join(langs)},
                        content_type="multipart/form-data",
                    )
                assert resp.status_code == 422, f"{cid}: expected 422, got {resp.status_code}"
                data = resp.get_json()
                assert data["extraction_status"] == "unable"
                assert data["risk_level"] == "Unable to Assess"
                assert data["error"] == UNREADABLE_MESSAGE
            finally:
                path.unlink(missing_ok=True)
        # CRITICAL: failed extractions MUST NEVER increment dashboard statistics!
        assert ScanStatistics.query.count() == 0


def test_auto_detect_english_succeeds_cleanly():
    path = _render_screenshot("Urgent: Share your OTP immediately.", dark=False, font_size=30)
    try:
        res = extract_text_from_image(path, ["auto"])
        assert res["ok"] is True
        assert res["used_languages"] == ["eng"]  # Avoids loading unnecessary Indic models!
        assert res["extraction_status"] in {"success", "review_required"}
        assert "OTP" in res["text"]
    finally:
        path.unlink(missing_ok=True)


def test_readable_english_and_currency_screenshots():
    for cid, group, langs, indic, dark, fsize, blur, rot, noise, blank, text in CASES:
        if group not in {"en_light", "en_dark", "currency"}:
            continue
        path = _render_screenshot(text, indic=indic, dark=dark, font_size=fsize, blur_radius=blur, rotate_deg=rot, noise_std=noise, blank=blank)
        try:
            res = extract_text_from_image(path, langs)
            assert res["ok"] is True, f"{cid} failed: {res}"
            cer = _cer(text, res["text"])
            assert cer <= 0.25, f"{cid} high CER={cer:.2f} ref={text!r} hyp={res['text']!r}"
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    group_stats: dict[str, dict] = {}
    print(f"Running {len(CASES)} synthetic screenshot OCR tests...\n")
    for cid, group, langs, indic, dark, fsize, blur, rot, noise, blank, text in CASES:
        path = _render_screenshot(text, indic=indic, dark=dark, font_size=fsize, blur_radius=blur, rotate_deg=rot, noise_std=noise, blank=blank)
        try:
            res = extract_text_from_image(path, langs)
        finally:
            path.unlink(missing_ok=True)

        st = group_stats.setdefault(group, {"count": 0, "ok": 0, "unable": 0, "cers": [], "wers": []})
        st["count"] += 1
        if res["ok"]:
            st["ok"] += 1
            c = _cer(text, res["text"])
            w = _wer(text, res["text"])
            st["cers"].append(c)
            st["wers"].append(w)
            print(f"  {cid:10s} [{res['extraction_status']:15s}] conf={res['ocr_confidence']:5.1f}% CER={c:.2f} WER={w:.2f} pass={res['preprocessing_used']:15s} lang={'+'.join(res['used_languages'])}")
            if c > 0.15:
                print(f"     REF: {text.replace(chr(10),' / ')}")
                print(f"     HYP: {res['text'].replace(chr(10),' / ')}")
        else:
            st["unable"] += 1
            print(f"  {cid:10s} [unable         ] conf={res.get('ocr_confidence',0):5.1f}% sharp={res.get('image_metrics',{}).get('sharpness_score',0)}")

    print("\n=== GROUP SUMMARY (HONEST MEASURED CER / WER) ===")
    for g, s in group_stats.items():
        if s["cers"]:
            print(f"  {g:12s}: {s['ok']}/{s['count']} extracted | Avg CER={sum(s['cers'])/len(s['cers']):.3f} | Avg WER={sum(s['wers'])/len(s['wers']):.3f}")
        else:
            print(f"  {g:12s}: {s['unable']}/{s['count']} correctly rejected as unreadable")
