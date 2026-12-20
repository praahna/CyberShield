"""QR Code Scanner Service using OpenCV (cv2.QRCodeDetector).

Decodes QR codes from uploaded images or live camera frame snapshots,
classifies payloads (URL, UPI payment request, vCard/contact, plain text, etc.),
and NEVER opens links or initiates payments.
"""

import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
import cv2
import numpy as np


def _classify_qr_payload(payload: str) -> dict[str, Any]:
    """Classify decoded QR text and extract safe preview fields."""
    stripped = payload.strip()
    lower = stripped.lower()

    # 1. UPI Payment Request (upi://pay?pa=...&pn=...&am=...)
    if lower.startswith("upi://"):
        parsed = urlparse(stripped)
        params = parse_qs(parsed.query)
        upi_info = {
            "payee_address": params.get("pa", [""])[0],
            "payee_name": params.get("pn", [""])[0],
            "amount": params.get("am", [""])[0],
            "currency": params.get("cu", ["INR"])[0],
            "transaction_note": params.get("tn", [""])[0],
            "merchant_code": params.get("mc", [""])[0],
        }
        return {
            "qr_type": "upi",
            "qr_type_label": "UPI Payment Request",
            "upi_details": upi_info,
            "warning": (
                "Scanning a QR code to RECEIVE money is a common scam. "
                "Entering your UPI PIN always SENDS money from your account — verify the recipient and amount carefully."
            ),
        }

    # 2. Website URL
    if re.match(r"^https?://", lower) or re.match(r"^www\.[a-z0-9\-]+\.[a-z]{2,}", lower):
        return {
            "qr_type": "url",
            "qr_type_label": "Website URL",
            "warning": "CyberShield did NOT open this URL. Review the destination before choosing to analyze it.",
        }

    # 3. Contact information (vCard / MECARD)
    if lower.startswith(("begin:vcard", "mecard:")):
        return {
            "qr_type": "contact",
            "qr_type_label": "Contact Information",
        }

    # 4. Phone / SMS / Email
    if lower.startswith(("tel:", "smsto:", "sms:", "mailto:")):
        return {
            "qr_type": "contact_action",
            "qr_type_label": "Phone / SMS / Email Action",
        }

    # 5. Wi-Fi config
    if lower.startswith("wifi:"):
        return {
            "qr_type": "wifi",
            "qr_type_label": "Wi-Fi Network Configuration",
            "warning": "Connecting to unknown public Wi-Fi networks via QR codes can expose unencrypted traffic.",
        }

    # 6. Plain Text
    return {
        "qr_type": "text",
        "qr_type_label": "Plain Text",
    }


def decode_qr_from_image(image_path: Path) -> dict[str, Any]:
    """Decode a QR code from an image path using OpenCV with contrast fallback."""
    data = np.fromfile(str(image_path), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        return {"ok": False, "error": "Unable to read the uploaded image with OpenCV."}

    detector = cv2.QRCodeDetector()

    # Pass 1: original color image
    decoded, _, _ = detector.detectAndDecode(img)
    if decoded:
        return {"ok": True, "payload": decoded, **_classify_qr_payload(decoded)}

    # Pass 2: grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    decoded, _, _ = detector.detectAndDecode(gray)
    if decoded:
        return {"ok": True, "payload": decoded, **_classify_qr_payload(decoded)}

    # Pass 3: adaptive threshold / Otsu binary (helps photographed screens)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    decoded, _, _ = detector.detectAndDecode(thresh)
    if decoded:
        return {"ok": True, "payload": decoded, **_classify_qr_payload(decoded)}

    # Pass 4: multi-QR detector (some versions handle skewed codes better)
    try:
        retval, decoded_list, _, _ = detector.detectAndDecodeMulti(gray)
        if retval and decoded_list:
            for item in decoded_list:
                if item:
                    return {"ok": True, "payload": item, **_classify_qr_payload(item)}
    except Exception:
        pass

    return {
        "ok": False,
        "no_qr_found": True,
        "error": (
            "No readable QR code was found in this image. Ensure the QR code is clear, "
            "well-lit, uncropped, and has a white margin around it."
        ),
    }
