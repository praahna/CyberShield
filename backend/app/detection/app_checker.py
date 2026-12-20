"""Malicious Application Awareness Checker v2.

Analyzes warning signs from user-described app details, installation source,
download URL, and requested permissions — considering the app's stated purpose
AND integrating contextual message signals from the upgraded detection engine.
Does NOT download, install, execute, or antivirus-scan APK binaries.
"""

import re
from app.detection.message_scanner import scan_message
from app.detection.risk_engine import (
    Indicator,
    RiskAssessment,
    classify_risk,
    compute_risk_score,
    unable_to_assess,
)
from app.detection.url_scanner import analyze_url
from app.utils.validators import normalize_text

PERMISSION_INFO: dict[str, tuple[str, int, set[str]]] = {
    "accessibility": ("Accessibility Services", 28, {"screen reader", "assistive", "accessibility"}),
    "device_admin": ("Device Administrator Access", 28, {"mdm", "enterprise", "device management", "find my"}),
    "screen_recording": ("Screen Recording / Capture", 22, {"screen recorder", "video call", "meeting", "streaming", "conference"}),
    "sms": ("SMS Read / Send Access", 24, {"sms", "messaging", "otp autofill", "telecom"}),
    "notification_access": ("Notification Access", 20, {"smartwatch", "wearable", "notification"}),
    "contacts": ("Contacts Access", 12, {"messaging", "social", "dialer", "calling", "contacts", "upi", "payment"}),
    "microphone": ("Microphone Access", 10, {"call", "voice", "recorder", "meeting", "social", "video", "camera"}),
    "camera": ("Camera Access", 8, {"camera", "scanner", "qr", "video", "upi", "payment", "banking", "social", "photo"}),
    "location": ("Location Access", 10, {"map", "navigation", "delivery", "ride", "cab", "weather", "travel", "food"}),
    "storage": ("Storage / All Files Access", 8, {"gallery", "photo", "file manager", "document", "pdf", "editor", "music", "video"}),
}

UNSAFE_SOURCES = {
    "whatsapp": ("Received via WhatsApp", 26),
    "telegram": ("Received via Telegram", 26),
    "sms": ("Link Received via SMS", 24),
    "email": ("Attachment/Link via Email", 18),
    "browser_apk": ("Direct APK Download from Website", 22),
    "third_party_store": ("Third-Party / Unofficial App Store", 16),
    "unknown": ("Unknown Installation Source", 18),
}

RISKY_ACTION_PATTERNS = (
    (
        "disable_security_warning",
        "Asks to Disable Play Protect / Security Settings",
        25,
        "high",
        "Legitimate apps do not instruct users to disable Google Play Protect or device security warnings.",
        r"\b(?:disable|turn\s+off|bypass)\b.{0,30}\b(?:play\s+protect|antivirus|security|warning|firewall|defender)\b",
    ),
    (
        "remote_access_request",
        "Requests Remote Control of Device",
        30,
        "high",
        "Remote-control functionality allows attackers to operate banking apps and approve payments on your behalf.",
        r"\b(?:remote\s+control|control\s+my\s+phone|anydesk|teamviewer|quicksupport|support\s+access)\b",
    ),
    (
        "banking_credential_request",
        "Requests Financial / Card / OTP Details",
        28,
        "high",
        "Apps asking for ATM PIN, CVV, OTP, or net-banking passwords outside verified bank apps are high-risk.",
        r"\b(?:otp|cvv|atm\s*pin|upi\s*pin|net\s*banking|card\s+number|bank\s+password|kyc\s+update)\b",
    ),
    (
        "unknown_apk_install",
        "Sideloading / Unknown Sources Prompt",
        22,
        "high",
        "Allowing 'Install unknown apps' bypasses official store screening.",
        r"\b(?:unknown\s+sources|install\s+from\s+this\s+source|sideload|\.apk)\b",
    ),
)

BENIGN_SIMPLE_PURPOSES = (
    "flashlight", "torch", "calculator", "wallpaper", "ringtone", "compass",
    "unit converter", "clock", "alarm", "notepad", "notes", "qr scanner",
    "pdf viewer", "game", "puzzle", "theme", "sticker", "emi calculator",
)


def check_app_safety(payload: dict) -> RiskAssessment:
    """Assess warning signs for an application installation request."""
    if not isinstance(payload, dict):
        return unable_to_assess("app", "Invalid app check request payload.")

    app_name = normalize_text(str(payload.get("app_name") or ""))
    download_url = normalize_text(str(payload.get("download_url") or ""))
    source = normalize_text(str(payload.get("source") or "")).lower()
    description = normalize_text(str(payload.get("description") or ""))
    raw_perms = payload.get("permissions") or []
    if not isinstance(raw_perms, list):
        raw_perms = []
    permissions = [str(p).strip().lower() for p in raw_perms if str(p).strip().lower() in PERMISSION_INFO]

    if not app_name and not download_url and not description and not permissions and not source:
        return unable_to_assess(
            "app",
            "Please enter at least the app name, source, download URL, permissions, or a short description.",
        )

    indicators: list[Indicator] = []
    purpose_text = f"{app_name} {description}".lower()
    is_simple_utility = any(p in purpose_text for p in BENIGN_SIMPLE_PURPOSES)

    # 1. Source risk
    if source in UNSAFE_SOURCES:
        label, weight = UNSAFE_SOURCES[source]
        indicators.append(
            Indicator(
                rule_id="messaging_app_apk_source" if source in {"whatsapp", "telegram", "sms"} else "unknown_apk_install",
                title=f"High-Risk Distribution Source: {label}",
                weight=weight,
                severity="high" if weight >= 22 else "medium",
                explanation=(
                    "Applications distributed via messaging apps, SMS links, or unofficial APK sites bypass "
                    "Google Play / App Store security checks and are a primary vector for banking trojans."
                ),
                evidence=label,
            )
        )

    # 2. Download URL static check (never downloads or visits)
    url_score = 0
    if download_url:
        u_res = analyze_url(download_url)
        if u_res.risk_score is not None:
            url_score = u_res.risk_score
            if url_score >= 31 or download_url.lower().endswith(".apk"):
                indicators.append(
                    Indicator(
                        rule_id="embedded_suspicious_url",
                        title="Suspicious App Download URL",
                        weight=22 if url_score >= 61 else 16,
                        severity="high" if url_score >= 61 else "medium",
                        explanation="The download URL shows static warning signs (such as direct APK download, impersonation, or risky domain). CyberShield did not visit or download it.",
                        evidence=f"Static URL score: {url_score}/100",
                    )
                )

    # 3. Context-aware permission analysis
    unjustified_high: list[str] = []
    permission_notes: list[dict] = []
    perm_weight_total = 0

    for perm in permissions:
        label, base_weight, expected_purposes = PERMISSION_INFO[perm]
        justified = any(kw in purpose_text for kw in expected_purposes)
        if justified:
            note = "May be expected for the stated purpose, but grant only while using the app."
            perm_risk = "low"
        else:
            note = f"Sensitive permission that may be unnecessary for '{app_name or 'this app'}'."
            if perm in {"accessibility", "device_admin", "sms", "screen_recording", "notification_access"}:
                unjustified_high.append(label)
                perm_weight_total += base_weight
                perm_risk = "high"
            else:
                perm_weight_total += base_weight if is_simple_utility else max(4, base_weight // 2)
                perm_risk = "medium"

        permission_notes.append({
            "permission": perm,
            "label": label,
            "justified_by_purpose": justified,
            "risk": perm_risk,
            "note": note,
        })

    if unjustified_high:
        indicators.append(
            Indicator(
                rule_id="excessive_sensitive_permissions",
                title="High-Risk Permissions Unrelated to Stated Purpose",
                weight=min(35, perm_weight_total),
                severity="high",
                explanation=(
                    f"Sensitive permission(s) ({', '.join(unjustified_high)}) can be abused to read OTPs, "
                    "record your screen, lock your phone, or operate banking apps without consent."
                ),
                evidence=", ".join(unjustified_high),
            )
        )
    elif perm_weight_total >= 16:
        indicators.append(
            Indicator(
                rule_id="excessive_sensitive_permissions",
                title="Unusual Permissions for Stated App Purpose",
                weight=min(22, perm_weight_total),
                severity="medium",
                explanation="The requested permissions appear broader than needed for the app's described function.",
                evidence=f"{len(permissions)} permission(s) checked",
            )
        )

    # 4. Suspicious installation instructions / descriptions
    for rule_id, title, weight, severity, explanation, pat in RISKY_ACTION_PATTERNS:
        m = re.search(pat, purpose_text, re.IGNORECASE)
        if m:
            indicators.append(
                Indicator(
                    rule_id=rule_id,
                    title=title,
                    weight=weight,
                    severity=severity,
                    explanation=explanation,
                    evidence=m.group(0)[:80],
                )
            )

    # 5. Reuse upgraded contextual message engine for description lure patterns
    # (catches fake challan APKs, fake loan apps, VIP trading apps, Hinglish/Kanglish lures!)
    if description and len(description) >= 6:
        desc_res = scan_message(description, input_type="app")
        existing_ids = {ind.rule_id for ind in indicators}
        for ind in desc_res.indicators:
            if ind.rule_id not in existing_ids and ind.weight >= 15:
                indicators.append(ind)
                existing_ids.add(ind.rule_id)

    # 6. Combination bonus (unofficial source + Accessibility/SMS/Device Admin)
    context_bonus = 0
    if source in {"whatsapp", "telegram", "sms", "browser_apk"} and unjustified_high:
        context_bonus += 15

    score, deduped = compute_risk_score(indicators, context_bonus=context_bonus)
    level = classify_risk(score)

    if score >= 61:
        category = "High-Risk Malicious App Indicators"
    elif score >= 31:
        category = "Suspicious App Installation Request"
    else:
        category = "Few App Warning Signs Detected"

    recommendations = [
        "Download apps only from official stores (Google Play Store or Apple App Store).",
        "Never install APK files received over WhatsApp, Telegram, SMS, or unfamiliar websites.",
        "Be especially cautious if an app asks for Accessibility, SMS, Device Admin, or Screen Recording access.",
        "Keep Google Play Protect enabled on Android devices.",
    ]
    if score >= 61:
        recommendations.append(
            "If you already installed this app, turn off internet/Wi-Fi, uninstall it (or seek trusted technical help if Device Admin prevents removal), and contact your bank + 1930."
        )

    return RiskAssessment(
        risk_score=score,
        risk_level=level,
        suspected_category=category,
        indicators=deduped,
        recommendations=recommendations,
        limitations=(
            "This App Safety Checker evaluates behavioral, textual, and permission warning signs based on what you provide. "
            "It does NOT download, inspect, or perform antivirus/binary malware scanning on APK files."
        ),
        input_type="app",
        metadata={
            "app_name": app_name or "Unnamed app",
            "source": source or "not specified",
            "permission_notes": permission_notes,
            "url_static_score": url_score if download_url else None,
            "binary_scan_performed": False,
        },
    )
