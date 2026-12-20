"""Secure Certificate Issuance, QR Generation & A4 Landscape Vector PDF Service.

DESIGN:
- Ivory-white (#FCFBF7), Navy Blue (#0F1B2D), and Gold (#B88A3B / #D4AF37).
- Double-line ornamental borders with decorative corner flourishes.
- Original CyberShield shield vector emblem at top center + low-opacity watermark.
- Gold completion badge (no fabricated signatures or fake accreditation seals).
- High-contrast black-and-white QR code encoding ONLY {PUBLIC_SITE_URL}/verify/{certificate_id}.

SECURITY:
- Certificate IDs contain 128 bits of CSPRNG entropy (CS-YYYY-<26 Base32 chars>).
- Attempt tokens are 256-bit random values stored strictly as SHA-256 digests.
- Never hardcodes production domains or embeds personal data inside QR payloads.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm, mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from app.utils.datetime_ist import to_ist, utc_now

CERT_ID_REGEX = re.compile(r"^CS-\d{4}-[A-Z2-7]{26}$")

ASSESSMENT_NAMES: dict[str, dict[str, str]] = {
    "en": {
        "practice": "Cybersecurity Awareness Practice Quiz",
        "pre": "Pre-Awareness Cybersecurity Assessment",
        "post": "Post-Awareness Cybersecurity Assessment",
    },
    "kn": {
        "practice": "ಸೈಬರ್ ಸುರಕ್ಷತೆ ಅಭ್ಯಾಸ ಕ್ವಿಜ್",
        "pre": "ಪೂರ್ವ-ಜಾಗೃತಿ ಸೈಬರ್ ಸುರಕ್ಷತೆ ಮೌಲ್ಯಮಾಪನ",
        "post": "ನಂತರದ-ಜಾಗೃತಿ ಸೈಬರ್ ಸುರಕ್ಷತೆ ಮೌಲ್ಯಮಾಪನ",
    },
    "hi": {
        "practice": "साइबर सुरक्षा अभ्यास क्विज़",
        "pre": "पूर्व-जागरूकता साइबर सुरक्षा मूल्यांकन",
        "post": "उत्तर-जागरूकता साइबर सुरक्षा मूल्यांकन",
    },
}

CERT_COPY: dict[str, dict[str, str]] = {
    "en": {
        "brand": "CYBERSHIELD",
        "tagline": "Think Before You Click.",
        "heading": "CERTIFICATE OF COMPLETION",
        "presented_to": "This certificate is proudly presented to",
        "default_name": "CyberShield Participant",
        "body_1": "For completing the Cybersecurity Awareness Assessment",
        "body_2": "covering phishing prevention, digital arrest scams,",
        "body_3": "online fraud awareness and digital safety practices.",
        "assessment_label": "Assessment",
        "score_label": "Score",
        "issued_label": "Issued on",
        "id_label": "Certificate ID",
        "scan_verify": "Scan to Verify",
        "badge_top": "COMPLETED",
        "badge_bottom": "ASSESSMENT",
        "footer_brand": "CyberShield • Digital Safety & Scam Awareness",
    },
    "kn": {
        "brand": "CYBERSHIELD",
        "tagline": "ಕ್ಲಿಕ್ ಮಾಡುವ ಮೊದಲು ಯೋಚಿಸಿ.",
        "heading": "ಪೂರ್ಣಗೊಳಿಸುವಿಕೆ ಪ್ರಮಾಣಪತ್ರ",
        "presented_to": "ಈ ಪ್ರಮಾಣಪತ್ರವನ್ನು ಗೌರವಪೂರ್ವಕವಾಗಿ ನೀಡಲಾಗುತ್ತಿದೆ",
        "default_name": "CyberShield ಭಾಗವಹಿಸುವವರು",
        "body_1": "ಫಿಶಿಂಗ್ ತಡೆಗಟ್ಟುವಿಕೆ, ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ವಂಚನೆಗಳು,",
        "body_2": "ಆನ್‌ಲೈನ್ ವಂಚನೆ ಜಾಗೃತಿ ಮತ್ತು ಡಿಜಿಟಲ್ ಸುರಕ್ಷತೆ ಅಭ್ಯಾಸಗಳನ್ನು",
        "body_3": "ಒಳಗೊಂಡ ಸೈಬರ್ ಸುರಕ್ಷತೆ ಜಾಗೃತಿ ಮೌಲ್ಯಮಾಪನವನ್ನು ಪೂರ್ಣಗೊಳಿಸಿದಕ್ಕಾಗಿ.",
        "assessment_label": "ಮೌಲ್ಯಮಾಪನ",
        "score_label": "ಅಂಕ",
        "issued_label": "ನೀಡಿದ ದಿನಾಂಕ",
        "id_label": "ಪ್ರಮಾಣಪತ್ರ ID",
        "scan_verify": "ಪರಿಶೀಲಿಸಲು ಸ್ಕ್ಯಾನ್ ಮಾಡಿ",
        "badge_top": "ಪೂರ್ಣ",
        "badge_bottom": "ಮೌಲ್ಯಮಾಪನ",
        "footer_brand": "CyberShield • ಡಿಜಿಟಲ್ ಸುರಕ್ಷತೆ ಮತ್ತು ವಂಚನೆ ಜಾಗೃತಿ",
    },
    "hi": {
        "brand": "CYBERSHIELD",
        "tagline": "क्लिक करने से पहले सोचें।",
        "heading": "पूर्णता प्रमाणपत्र",
        "presented_to": "यह प्रमाणपत्र सादर प्रदान किया जाता है",
        "default_name": "CyberShield प्रतिभागी",
        "body_1": "फ़िशिंग रोकथाम, डिजिटल अरेस्ट स्कैम,",
        "body_2": "ऑनलाइन धोखाधड़ी जागरूकता और डिजिटल सुरक्षा अभ्यासों पर आधारित",
        "body_3": "साइबर सुरक्षा जागरूकता मूल्यांकन पूरा करने के लिए।",
        "assessment_label": "मूल्यांकन",
        "score_label": "स्कोर",
        "issued_label": "जारी तिथि",
        "id_label": "प्रमाणपत्र ID",
        "scan_verify": "सत्यापित करने हेतु स्कैन करें",
        "badge_top": "पूर्ण",
        "badge_bottom": "मूल्यांकन",
        "footer_brand": "CyberShield • डिजिटल सुरक्षा और स्कैम जागरूकता",
    },
}

_SERIF_FONT_CHECKED = False
_SERIF_REGULAR = "Times-Roman"
_SERIF_BOLD = "Times-Bold"
_SERIF_ITALIC = "Times-Italic"
_INDIC_FONTS: dict[str, str] = {"kn": "Helvetica", "hi": "Helvetica"}
_INDIC_FONT_FILES: dict[str, Path | None] = {"kn": None, "hi": None}
_SERIF_FONT_FILE: Path | None = None
_SERIF_BOLD_FONT_FILE: Path | None = None


def _ensure_cert_fonts() -> None:
    """Register local Georgia/Noto serif and separate Kannada/Devanagari Indic fonts once."""
    global _SERIF_FONT_CHECKED, _SERIF_REGULAR, _SERIF_BOLD, _SERIF_ITALIC
    global _SERIF_FONT_FILE, _SERIF_BOLD_FONT_FILE
    if _SERIF_FONT_CHECKED:
        return
    _SERIF_FONT_CHECKED = True

    serif_candidates = {
        "regular": [
            Path("C:/Windows/Fonts/georgia.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
        ],
        "bold": [
            Path("C:/Windows/Fonts/georgiab.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"),
        ],
        "italic": [
            Path("C:/Windows/Fonts/georgiai.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSerif-Italic.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"),
        ],
    }
    for kind, paths in serif_candidates.items():
        for path in paths:
            if path.exists():
                reg_name = f"CSSerif_{kind}"
                try:
                    pdfmetrics.registerFont(TTFont(reg_name, str(path)))
                    if kind == "regular":
                        _SERIF_REGULAR = reg_name
                        _SERIF_FONT_FILE = path
                    elif kind == "bold":
                        _SERIF_BOLD = reg_name
                        _SERIF_BOLD_FONT_FILE = path
                    elif kind == "italic":
                        _SERIF_ITALIC = reg_name
                    break
                except Exception:
                    continue

    indic_candidates = {
        "kn": [
            Path("/usr/share/fonts/truetype/noto/NotoSerifKannada-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf"),
            Path("C:/Windows/Fonts/Nirmala.ttc"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ],
        "hi": [
            Path("/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
            Path("C:/Windows/Fonts/Nirmala.ttc"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ],
    }
    for lang_key, paths in indic_candidates.items():
        for path in paths:
            if path.exists():
                reg_name = f"CSIndic_{lang_key}"
                try:
                    if path.suffix.lower() == ".ttc":
                        pdfmetrics.registerFont(TTFont(reg_name, str(path), subfontIndex=0))
                    else:
                        pdfmetrics.registerFont(TTFont(reg_name, str(path)))
                    _INDIC_FONTS[lang_key] = reg_name
                    _INDIC_FONT_FILES[lang_key] = path
                    break
                except Exception:
                    continue


def _has_indic_chars(text: str) -> bool:
    return any(0x0900 <= ord(ch) <= 0x0DFF for ch in (text or ""))


def _pil_raqm_available() -> bool:
    try:
        from PIL import features as pil_features
        return bool(pil_features.check("raqm"))
    except Exception:
        return False


def generate_attempt_token() -> str:
    """Generate a 256-bit cryptographically secure attempt ownership token."""
    return secrets.token_urlsafe(32)


def hash_attempt_token(token: str) -> str:
    """Return SHA-256 hex digest so raw attempt tokens are never stored in DB."""
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


def verify_admin_token(provided: str | None, expected: str | None) -> bool:
    """Constant-time verification of the certificate revocation admin token."""
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def generate_certificate_id(year: int | None = None) -> str:
    """Generate CS-YYYY-<26 Base32 chars> with 128 bits of CSPRNG randomness."""
    yr = year or to_ist(utc_now()).year
    raw = secrets.token_bytes(16)  # 128 bits
    code = base64.b32encode(raw).decode("ascii").rstrip("=")
    return f"CS-{yr}-{code}"


def is_valid_certificate_id(cert_id: str | None) -> bool:
    """Validate strict certificate ID syntax before database lookup."""
    if not cert_id or not isinstance(cert_id, str):
        return False
    return bool(CERT_ID_REGEX.fullmatch(cert_id.strip().upper()))


def resolve_verification_base_url(
    configured_public_url: str | None,
    request_origin: str | None,
    allowed_origins: list[str] | None,
    is_production: bool = False,
) -> tuple[str, bool]:
    """Return `(base_url, is_local_dev)` without hardcoding production domains.

    - In production (`is_production=True`), strictly requires a configured public HTTPS
      `PUBLIC_SITE_URL` and raises `ValueError` instead of falling back to localhost.
    - In local development, falls back to allowlisted origin or `http://localhost:5173`.
    """
    raw = (configured_public_url or "").strip().rstrip("/")

    if is_production:
        if not raw:
            raise ValueError("PUBLIC_SITE_URL must be configured in production to generate verifiable QR codes.")
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"} or host.endswith(".local"):
            raise ValueError("PUBLIC_SITE_URL must be a public HTTPS URL (not localhost) in production.")
        return raw, False

    if not raw and request_origin and allowed_origins:
        cand = request_origin.strip().rstrip("/")
        if cand in {o.strip().rstrip("/") for o in allowed_origins}:
            raw = cand
    if not raw:
        raw = "http://localhost:5173"

    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    is_local = host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"} or host.endswith(".local")
    return raw, is_local


def build_verification_url(base_url: str, certificate_id: str) -> str:
    return f"{base_url.rstrip('/')}/verify/{certificate_id}"


def generate_qr_png_bytes(verification_url: str, box_size: int = 14, border: int = 4) -> bytes:
    """Render a crisp, high-contrast black-and-white QR PNG with generous quiet zone."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=box_size,
        border=border,
    )
    qr.add_data(verification_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_qr_data_url(verification_url: str) -> str:
    encoded = base64.b64encode(generate_qr_png_bytes(verification_url)).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _blend_hex(fg_hex: str, bg_hex: str = "#FCFBF7", alpha: float = 0.045) -> colors.Color:
    """Pre-blend foreground color over ivory background so PDF viewers never ignore ExtGState alpha."""
    fg = fg_hex.lstrip("#")
    bg = bg_hex.lstrip("#")
    fr, fg_c, fb = int(fg[0:2], 16), int(fg[2:4], 16), int(fg[4:6], 16)
    br, bg_c, bb = int(bg[0:2], 16), int(bg[2:4], 16), int(bg[4:6], 16)
    r = round(br * (1.0 - alpha) + fr * alpha)
    g = round(bg_c * (1.0 - alpha) + fg_c * alpha)
    b = round(bb * (1.0 - alpha) + fb * alpha)
    return colors.Color(r / 255.0, g / 255.0, b / 255.0)


def _draw_shield_emblem(c: canvas.Canvas, cx: float, cy: float, scale: float = 1.0, alpha: float = 1.0) -> None:
    """Draw the original CyberShield vector shield emblem centered at (cx, cy).

    For low-opacity watermarks (alpha < 1.0), pre-blends directly against the ivory
    background (#FCFBF7) instead of emitting PDF ExtGState transparency (/ca, /CA),
    guaranteeing subtle 3–5% appearance in Apple PDFKit, iOS Chrome/Safari, and print.
    """
    c.saveState()
    c.translate(cx, cy)
    c.scale(scale, scale)

    is_watermark = alpha < 1.0
    navy = _blend_hex("#0F1B2D", "#FCFBF7", alpha) if is_watermark else colors.HexColor("#0F1B2D")
    inner_navy = _blend_hex("#162844", "#FCFBF7", alpha) if is_watermark else colors.HexColor("#162844")
    gold = _blend_hex("#C59B38", "#FCFBF7", alpha) if is_watermark else colors.HexColor("#C59B38")
    check_color = _blend_hex("#1E8449", "#FCFBF7", alpha) if is_watermark else colors.HexColor("#34D399")

    # Outer shield path
    p = c.beginPath()
    p.moveTo(0, 28)
    p.lineTo(24, 18)
    p.lineTo(21, -5)
    p.curveTo(19, -19, 10, -27, 0, -32)
    p.curveTo(-10, -27, -19, -19, -21, -5)
    p.lineTo(-24, 18)
    p.close()
    c.setFillColor(navy)
    c.setStrokeColor(gold)
    c.setLineWidth(1.6)
    c.drawPath(p, fill=1, stroke=1)

    # Inner shield trim
    p2 = c.beginPath()
    p2.moveTo(0, 22)
    p2.lineTo(18, 14)
    p2.lineTo(15.5, -4)
    p2.curveTo(14, -15, 7, -21, 0, -25)
    p2.curveTo(-7, -21, -14, -15, -15.5, -4)
    p2.lineTo(-18, 14)
    p2.close()
    c.setFillColor(inner_navy)
    c.setStrokeColor(gold)
    c.setLineWidth(0.75)
    c.drawPath(p2, fill=1, stroke=1)

    # Check mark inside shield
    c.setStrokeColor(check_color)
    c.setLineWidth(3.4)
    c.setLineCap(1)
    c.setLineJoin(1)
    c.line(-8, -1, -2, -7.5)
    c.line(-2, -7.5, 9.5, 7)
    c.restoreState()


def _draw_gold_badge(c: canvas.Canvas, cx: float, cy: float, top_text: str, bottom_text: str, font_name: str) -> None:
    """Draw a minimal, authentic gold completion badge (no fake accreditation seals)."""
    c.saveState()
    gold_dark = colors.HexColor("#A97C26")
    gold_mid = colors.HexColor("#C9A23F")
    gold_light = colors.HexColor("#F2DE9B")
    navy = colors.HexColor("#0F1B2D")

    # Subtle twin ribbons beneath seal
    for side in (-1, 1):
        r = c.beginPath()
        r.moveTo(cx + side * 8, cy - 16)
        r.lineTo(cx + side * 19, cy - 42)
        r.lineTo(cx + side * 10, cy - 36)
        r.lineTo(cx + side * 2, cy - 44)
        r.lineTo(cx - side * 2, cy - 18)
        r.close()
        c.setFillColor(navy)
        c.setStrokeColor(gold_mid)
        c.setLineWidth(0.8)
        c.drawPath(r, fill=1, stroke=1)

    c.setFillColor(gold_mid)
    c.setStrokeColor(gold_dark)
    c.setLineWidth(1.5)
    c.circle(cx, cy, 24, fill=1, stroke=1)

    c.setFillColor(navy)
    c.setStrokeColor(gold_light)
    c.setLineWidth(1.2)
    c.circle(cx, cy, 19.5, fill=1, stroke=1)

    c.setFillColor(gold_light)
    c.setFont(font_name, 5.8)
    c.drawCentredString(cx, cy + 2.5, top_text)
    c.setFont(font_name, 5.2)
    c.drawCentredString(cx, cy - 5.5, bottom_text)
    c.restoreState()


def _fit_font_size(c: canvas.Canvas, text: str, font_name: str, max_width: float, start_size: float, min_size: float = 16.0) -> float:
    size = start_size
    while size > min_size and c.stringWidth(text, font_name, size) > max_width:
        size -= 1.0
    return size


def _draw_raqm_centered_text(
    cert_data: dict[str, Any],
    code: str,
    verification_url: str | None,
) -> BytesIO:
    """Render Kannada/Hindi text layers with Pillow HarfBuzz/raqm shaping at 300 DPI.

    Draws the exact same ivory/navy/gold border, emblem, watermark, badge, and QR layout
    via ReportLab vector primitives, and composites a transparent HarfBuzz-shaped RGBA
    text overlay so complex Indic conjuncts (ottaksharas/matras) render accurately on Linux.
    """
    from PIL import Image, ImageDraw, ImageFont

    L = CERT_COPY[code]
    page_w, page_h = landscape(A4)  # 841.89 × 595.28 pt
    scale = 2.5  # crisp ~180 DPI text overlay (2105 × 1488) keeping PDF fast & small
    img_w, img_h = int(round(page_w * scale)), int(round(page_h * scale))
    overlay = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    indic_path = _INDIC_FONT_FILES.get(code) or _INDIC_FONT_FILES.get("kn") or _INDIC_FONT_FILES.get("hi")
    latin_bold = _SERIF_BOLD_FONT_FILE or indic_path

    def load_font(path: Path | None, pt_size: float) -> ImageFont.FreeTypeFont:
        px = max(8, int(round(pt_size * scale)))
        if path and path.exists():
            return ImageFont.truetype(str(path), size=px)
        return ImageFont.load_default()

    def draw_centered_mm_top(text: str, y_from_top_mm: float, font: ImageFont.FreeTypeFont, color_rgb: tuple[int, int, int]) -> None:
        y_px = int(round((y_from_top_mm * mm) * scale))
        draw.text((img_w / 2, y_px), text, font=font, fill=(*color_rgb, 255), anchor="mm", language=code)

    def draw_centered_pt_xy(text: str, cx_pt: float, cy_pt_from_bottom: float, font: ImageFont.FreeTypeFont, color_rgb: tuple[int, int, int]) -> None:
        x_px = cx_pt * scale
        y_px = (page_h - cy_pt_from_bottom) * scale
        draw.text((x_px, y_px), text, font=font, fill=(*color_rgb, 255), anchor="mm", language=code)

    navy_rgb = (15, 27, 45)
    muted_rgb = (51, 65, 85)
    gold_rgb = (184, 138, 59)
    gold_light_rgb = (242, 222, 155)

    draw_centered_mm_top(L["brand"], 48.0, load_font(latin_bold, 14), navy_rgb)
    draw_centered_mm_top(L["tagline"], 53.5, load_font(indic_path, 10), gold_rgb)
    draw_centered_mm_top(L["heading"], 68.0, load_font(indic_path, 22), navy_rgb)
    draw_centered_mm_top(L["presented_to"], 84.5, load_font(indic_path, 12.2), muted_rgb)

    raw_name = (cert_data.get("recipient_name") or "").strip() or L["default_name"]
    name_font_path = indic_path if _has_indic_chars(raw_name) else latin_bold
    name_pt = 32.0
    max_name_px = (page_w - 86 * mm) * scale
    while name_pt > 15.0:
        f_try = load_font(name_font_path, name_pt)
        bbox = draw.textbbox((0, 0), raw_name, font=f_try, language=code)
        if (bbox[2] - bbox[0]) <= max_name_px:
            break
        name_pt -= 1.0
    draw_centered_mm_top(raw_name, 100.0, load_font(name_font_path, name_pt), navy_rgb)

    body_font = load_font(indic_path, 10.6)
    draw_centered_mm_top(L["body_1"], 116.5, body_font, muted_rgb)
    draw_centered_mm_top(L["body_2"], 123.0, body_font, muted_rgb)
    draw_centered_mm_top(L["body_3"], 129.5, body_font, muted_rgb)

    a_type = str(cert_data.get("assessment_type") or "practice")
    a_name = ASSESSMENT_NAMES[code].get(a_type, ASSESSMENT_NAMES["en"]["practice"])
    score_val = cert_data.get("score", 0)
    total_val = cert_data.get("total_questions", 0)
    pct_val = cert_data.get("percentage", 0)
    issued_str = cert_data.get("issued_date_ist", "")
    cert_id = cert_data.get("certificate_id")

    draw_centered_mm_top(f"{L['assessment_label']}: {a_name}", 143.0, load_font(indic_path, 11.2), navy_rgb)
    draw_centered_mm_top(
        f"{L['score_label']}: {score_val} / {total_val} ({pct_val}%)    •    {L['issued_label']}: {issued_str}",
        150.5,
        load_font(indic_path, 10.6),
        muted_rgb,
    )
    if cert_id:
        draw_centered_mm_top(f"{L['id_label']}: {cert_id}", 157.5, load_font(indic_path, 9.5), navy_rgb)

    # Gold badge labels
    badge_font_top = load_font(indic_path, 5.8)
    badge_font_bot = load_font(indic_path, 5.2)
    draw_centered_pt_xy(L["badge_top"], 48 * mm, 41 * mm + 3.2, badge_font_top, gold_light_rgb)
    draw_centered_pt_xy(L["badge_bottom"], 48 * mm, 41 * mm - 4.8, badge_font_bot, gold_light_rgb)

    # QR "Scan to Verify" caption
    m2 = 16.5 * mm
    if verification_url and cert_id:
        qr_size = 27 * mm
        qr_x = page_w - m2 - qr_size - 10 * mm
        qr_y = m2 + 12 * mm
        draw_centered_pt_xy(L["scan_verify"], qr_x + qr_size / 2, qr_y - 4.8 * mm, load_font(indic_path, 7.6), navy_rgb)

    # Bottom footer brand
    draw_centered_pt_xy(L["footer_brand"], page_w / 2, m2 + 9.2 * mm, load_font(indic_path, 8.6), muted_rgb)

    overlay_buf = BytesIO()
    overlay.save(overlay_buf, format="PNG")
    overlay_buf.seek(0)

    # Compose final vector PDF frame + shaped overlay + crisp QR PNG
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=(page_w, page_h))
    c.setTitle(f"CyberShield Certificate {cert_id or ''}")
    c.setAuthor("CyberShield")

    ivory = colors.HexColor("#FCFBF7")
    navy = colors.HexColor("#0F1B2D")
    gold = colors.HexColor("#B88A3B")
    gold_soft = colors.HexColor("#D4AF37")

    c.setFillColor(ivory)
    c.rect(0, 0, page_w, page_h, fill=1, stroke=0)

    m1 = 12 * mm
    c.setStrokeColor(navy)
    c.setLineWidth(2.6)
    c.rect(m1, m1, page_w - 2 * m1, page_h - 2 * m1, fill=0, stroke=1)
    c.setStrokeColor(gold)
    c.setLineWidth(1.0)
    c.rect(m2, m2, page_w - 2 * m2, page_h - 2 * m2, fill=0, stroke=1)

    orn = 14 * mm
    c.setStrokeColor(gold_soft)
    c.setLineWidth(1.6)
    for x, sx in ((m2 + 3, 1), (page_w - m2 - 3, -1)):
        for y, sy in ((m2 + 3, 1), (page_h - m2 - 3, -1)):
            c.line(x, y, x + sx * orn, y)
            c.line(x, y, x, y + sy * orn)
            c.setFillColor(gold)
            c.circle(x + sx * 4.5, y + sy * 4.5, 2.0, fill=1, stroke=0)

    _draw_shield_emblem(c, page_w / 2, page_h / 2 - 8, scale=4.2, alpha=0.045)
    _draw_shield_emblem(c, page_w / 2, page_h - 33 * mm, scale=0.88, alpha=1.0)

    c.setStrokeColor(gold)
    c.setLineWidth(1.0)
    c.line(page_w / 2 - 90 * mm, page_h - 75 * mm, page_w / 2 + 90 * mm, page_h - 75 * mm)
    c.setFillColor(gold)
    c.circle(page_w / 2, page_h - 75 * mm, 2.4, fill=1, stroke=0)

    c.setStrokeColor(gold_soft)
    c.setLineWidth(0.9)
    c.line(page_w / 2 - 105 * mm, page_h - 108 * mm, page_w / 2 + 105 * mm, page_h - 108 * mm)

    _draw_gold_badge(c, 48 * mm, 41 * mm, "", "", _SERIF_BOLD)

    if verification_url and cert_id:
        qr_bytes = generate_qr_png_bytes(verification_url, box_size=12, border=3)
        qr_size = 27 * mm
        qr_x = page_w - m2 - qr_size - 10 * mm
        qr_y = m2 + 12 * mm
        c.setFillColor(colors.white)
        c.rect(qr_x - 2 * mm, qr_y - 2 * mm, qr_size + 4 * mm, qr_size + 4 * mm, fill=1, stroke=0)
        c.drawImage(ImageReader(BytesIO(qr_bytes)), qr_x, qr_y, width=qr_size, height=qr_size)

    # Composite HarfBuzz-shaped text layer cleanly across full A4 page
    c.drawImage(ImageReader(overlay_buf), 0, 0, width=page_w, height=page_h, mask="auto")

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer


def generate_certificate_pdf_with_meta(
    cert_data: dict[str, Any],
    verification_url: str | None = None,
    lang: str = "en",
) -> tuple[BytesIO, str]:
    """Generate A4 landscape PDF and return `(pdf_buffer, shaping_mode)`.

    Shaping modes:
      - `harfbuzz-raqm`: Linux/Docker server with Pillow libraqm + Noto Indic fonts
      - `reportlab-vector`: Pure vector serif rendering for English/Latin certificates
      - `reportlab-basic-fallback`: Server lacks libraqm for Indic conjunct shaping
    """
    _ensure_cert_fonts()
    code = lang if lang in CERT_COPY else "en"
    raw_name = (cert_data.get("recipient_name") or "").strip()
    needs_indic = code in {"kn", "hi"} or _has_indic_chars(raw_name)

    if needs_indic and _pil_raqm_available() and (_INDIC_FONT_FILES.get(code) or _INDIC_FONT_FILES.get("kn") or _INDIC_FONT_FILES.get("hi")):
        return _draw_raqm_centered_text(cert_data, code, verification_url), "harfbuzz-raqm"

    buf = _generate_certificate_pdf_reportlab(cert_data, verification_url=verification_url, lang=code)
    return buf, ("reportlab-basic-fallback" if needs_indic else "reportlab-vector")


def generate_certificate_pdf(
    cert_data: dict[str, Any],
    verification_url: str | None = None,
    lang: str = "en",
) -> BytesIO:
    """Generate a print-ready A4 landscape ivory/navy/gold PDF certificate."""
    buf, _mode = generate_certificate_pdf_with_meta(cert_data, verification_url=verification_url, lang=lang)
    return buf


def _generate_certificate_pdf_reportlab(
    cert_data: dict[str, Any],
    verification_url: str | None = None,
    lang: str = "en",
) -> BytesIO:
    """Vector ReportLab renderer (exact English design + fallback when libraqm is absent)."""
    _ensure_cert_fonts()
    code = lang if lang in CERT_COPY else "en"
    L = CERT_COPY[code]
    use_indic = code in {"kn", "hi"}
    indic_font = _INDIC_FONTS.get(code, _INDIC_FONTS.get("kn", "Helvetica"))
    body_font = indic_font if use_indic else _SERIF_REGULAR
    head_font = indic_font if use_indic else _SERIF_BOLD
    italic_font = indic_font if use_indic else _SERIF_ITALIC

    page_w, page_h = landscape(A4)  # 841.89 × 595.28 pt
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=(page_w, page_h))
    c.setTitle(f"CyberShield Certificate {cert_data.get('certificate_id', '')}")
    c.setAuthor("CyberShield")

    ivory = colors.HexColor("#FCFBF7")
    navy = colors.HexColor("#0F1B2D")
    navy_muted = colors.HexColor("#334155")
    gold = colors.HexColor("#B88A3B")
    gold_soft = colors.HexColor("#D4AF37")

    # Ivory-white background
    c.setFillColor(ivory)
    c.rect(0, 0, page_w, page_h, fill=1, stroke=0)

    # Double-line navy & gold borders
    m1 = 12 * mm
    m2 = 16.5 * mm
    c.setStrokeColor(navy)
    c.setLineWidth(2.6)
    c.rect(m1, m1, page_w - 2 * m1, page_h - 2 * m1, fill=0, stroke=1)
    c.setStrokeColor(gold)
    c.setLineWidth(1.0)
    c.rect(m2, m2, page_w - 2 * m2, page_h - 2 * m2, fill=0, stroke=1)

    # Decorative corner ornaments
    orn = 14 * mm
    c.setStrokeColor(gold_soft)
    c.setLineWidth(1.6)
    for x, sx in ((m2 + 3, 1), (page_w - m2 - 3, -1)):
        for y, sy in ((m2 + 3, 1), (page_h - m2 - 3, -1)):
            c.line(x, y, x + sx * orn, y)
            c.line(x, y, x, y + sy * orn)
            c.setFillColor(gold)
            c.circle(x + sx * 4.5, y + sy * 4.5, 2.0, fill=1, stroke=0)

    # Subtle low-opacity CyberShield watermark behind central content
    _draw_shield_emblem(c, page_w / 2, page_h / 2 - 8, scale=4.2, alpha=0.045)

    # Top-center CyberShield emblem & brand
    _draw_shield_emblem(c, page_w / 2, page_h - 33 * mm, scale=0.88, alpha=1.0)
    c.setFillColor(navy)
    c.setFont(_SERIF_BOLD, 14)
    c.drawCentredString(page_w / 2, page_h - 49 * mm, L["brand"])
    c.setFillColor(gold)
    c.setFont(italic_font, 10)
    c.drawCentredString(page_w / 2, page_h - 54.5 * mm, L["tagline"])

    # Main Title
    c.setFillColor(navy)
    title_size = 24 if use_indic else 30
    c.setFont(head_font, title_size)
    c.drawCentredString(page_w / 2, page_h - 70 * mm, L["heading"])

    # Ornamental gold divider line beneath title
    c.setStrokeColor(gold)
    c.setLineWidth(1.0)
    c.line(page_w / 2 - 90 * mm, page_h - 75 * mm, page_w / 2 + 90 * mm, page_h - 75 * mm)
    c.setFillColor(gold)
    c.circle(page_w / 2, page_h - 75 * mm, 2.4, fill=1, stroke=0)

    # Subtitle
    c.setFillColor(navy_muted)
    c.setFont(body_font, 12.5)
    c.drawCentredString(page_w / 2, page_h - 86 * mm, L["presented_to"])

    # Prominent Recipient Name (auto-scaled so long names never overflow)
    raw_name = (cert_data.get("recipient_name") or "").strip() or L["default_name"]
    name_font = indic_font if _has_indic_chars(raw_name) else _SERIF_BOLD
    name_size = _fit_font_size(c, raw_name, name_font, page_w - 86 * mm, 34.0, 16.0)
    c.setFillColor(navy)
    c.setFont(name_font, name_size)
    c.drawCentredString(page_w / 2, page_h - 103 * mm, raw_name)

    # Subtle gold rule under recipient name
    c.setStrokeColor(gold_soft)
    c.setLineWidth(0.9)
    c.line(page_w / 2 - 105 * mm, page_h - 108 * mm, page_w / 2 + 105 * mm, page_h - 108 * mm)

    # Body description
    c.setFillColor(navy_muted)
    c.setFont(body_font, 11.2)
    c.drawCentredString(page_w / 2, page_h - 118 * mm, L["body_1"])
    c.drawCentredString(page_w / 2, page_h - 124.5 * mm, L["body_2"])
    c.drawCentredString(page_w / 2, page_h - 131 * mm, L["body_3"])

    # Structured Details Box (Assessment, Score, Issue Date, Certificate ID)
    a_type = str(cert_data.get("assessment_type") or "practice")
    a_name = ASSESSMENT_NAMES[code].get(a_type, ASSESSMENT_NAMES["en"]["practice"])
    score_val = cert_data.get("score", 0)
    total_val = cert_data.get("total_questions", 0)
    pct_val = cert_data.get("percentage", 0)
    issued_str = cert_data.get("issued_date_ist", "")
    cert_id = cert_data.get("certificate_id")

    detail_y = page_h - 144 * mm
    c.setFillColor(navy)
    c.setFont(head_font, 11.5)
    c.drawCentredString(page_w / 2, detail_y, f"{L['assessment_label']}: {a_name}")
    c.setFont(body_font, 11)
    c.setFillColor(navy_muted)
    c.drawCentredString(
        page_w / 2,
        detail_y - 7 * mm,
        f"{L['score_label']}: {score_val} / {total_val} ({pct_val}%)    •    {L['issued_label']}: {issued_str}",
    )
    if cert_id:
        c.setFont("Helvetica", 9.5)
        c.setFillColor(navy)
        c.drawCentredString(page_w / 2, detail_y - 14 * mm, f"{L['id_label']}: {cert_id}")

    # Bottom Left: Gold Completion Badge
    _draw_gold_badge(c, 48 * mm, 41 * mm, L["badge_top"], L["badge_bottom"], _SERIF_BOLD if not use_indic else indic_font)

    # Bottom Right: Crisp B&W QR Code + "Scan to Verify" (Verifiable certificates ONLY)
    if verification_url and cert_id:
        qr_bytes = generate_qr_png_bytes(verification_url, box_size=12, border=3)
        qr_size = 27 * mm
        qr_x = page_w - m2 - qr_size - 10 * mm
        qr_y = m2 + 12 * mm
        # Pure white quiet backing behind QR
        c.setFillColor(colors.white)
        c.rect(qr_x - 2 * mm, qr_y - 2 * mm, qr_size + 4 * mm, qr_size + 4 * mm, fill=1, stroke=0)
        c.drawImage(ImageReader(BytesIO(qr_bytes)), qr_x, qr_y, width=qr_size, height=qr_size)
        c.setFillColor(navy)
        c.setFont(body_font, 7.6)
        c.drawCentredString(qr_x + qr_size / 2, qr_y - 6.2 * mm, L["scan_verify"])

    # Bottom Center Branding
    c.setFillColor(navy_muted)
    c.setFont(body_font, 8.8)
    c.drawCentredString(page_w / 2, m2 + 8 * mm, L["footer_brand"])

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer
