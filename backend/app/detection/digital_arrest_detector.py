"""Dedicated Digital Arrest Scam Detector v2 (EN / KN / HI / Hinglish / Kanglish)."""

import re
from app.detection.risk_engine import (
    Indicator,
    RiskAssessment,
    classify_risk,
    compute_risk_score,
    unable_to_assess,
)
from app.detection.message_scanner import _is_defensive_sentence, _split_sentences
from app.utils.validators import normalize_text

DIGITAL_ARREST_RULES = (
    (
        "digital_arrest_threat",
        "Explicit Digital Arrest / Virtual Detention Claim",
        35,
        "high",
        "Law enforcement in India does NOT place citizens under 'digital arrest' or virtual custody.",
        (
            r"\bdigital\s*arrest\b",
            r"\bvirtual\s*arrest\b",
            r"\bunder\s+(?:house|online|video)\s+arrest\b",
            r"ಡಿಜಿಟಲ್\s*ಅರೆಸ್ಟ್",
            r"डिजिटल\s*अरेस्ट",
            r"\bdigital\s+arrest\s+(?:mein|me|nalli)\b",
        ),
    ),
    (
        "govt_impersonation_threat",
        "Police / CBI / Customs / ED Impersonation",
        25,
        "high",
        "Scammers pretend to be CBI, Police, Customs, ED, NCB, or TRAI officers to intimidate victims.",
        (
            r"\b(?:cbi|police|crime\s+branch|cyber\s+crime|customs|enforcement\s+directorate|narcotics|ncb|supreme\s+court|trai|rbi|ips\s+officer)\b",
            r"(?:ಸಿಬಿಐ|ಪೊಲೀಸ್|ಕಸ್ಟಮ್ಸ್|ಸೈಬರ್\s*ಸೆಲ್|ಟ್ರಾಯ್)",
            r"(?:सीबीआई|पुलिस|कस्टम|ईडी|नारकोटिक्स|ट्राई)",
        ),
    ),
    (
        "video_call_detention",
        "Demand to Stay on Video Call / Continuous Surveillance",
        25,
        "high",
        "Forcing a victim to remain on Skype, WhatsApp, or Zoom video calls prevents them from seeking help.",
        (
            r"\b(?:stay|remain|keep\s+yourself)\s+on\s+(?:the\s+)?(?:video\s+)?(?:call|skype|zoom|whatsapp)\b",
            r"\bdo\s+not\s+(?:disconnect|cut|leave|hang\s+up)\b.{0,30}\b(?:call|video|skype|zoom|camera)\b",
            r"\bvideo\s+(?:call|interrogation|statement|verification|appearance)\b",
            r"ವಿಡಿಯೋ\s*ಕಾಲ್.{0,25}(?:ಇರಿ|ಕಟ್\s*ಮಾಡಬೇಡಿ)",
            r"वीडियो\s*कॉल.{0,25}(?:बने\s*रहें|मत\s*काटें|न\s*काटें)",
            r"\bvideo\s*call\s+(?:par\s+raho|cut\s+mat|nalli\s+iri)\b",
        ),
    ),
    (
        "fake_courier_customs",
        "Fake Courier / Illegal Parcel / Customs Investigation",
        20,
        "high",
        "Many digital arrest scams begin by claiming a parcel in your name contains drugs, fake passports, or contraband.",
        (
            r"\b(?:fedex|dhl|parcel|courier|package|shipment)\b.{0,50}\b(?:drugs|mdma|passport|illegal|seized|customs|contraband|narcotics|mumbai|taiwan|iran)\b",
            r"\b(?:illegal\s+parcel|seized\s+package|customs\s+clearance)\b",
            r"(?:ಪಾರ್ಸೆಲ್|ಕೊರಿಯರ್).{0,25}(?:ಡ್ರಗ್ಸ್|ಅಕ್ರಮ|ವಶ|ಕಸ್ಟಮ್ಸ್)",
            r"(?:पार्सल|कूरियर).{0,25}(?:ड्रग्स|अवैध|जब्त|कस्टम)",
        ),
    ),
    (
        "aadhaar_laundering_accusation",
        "Aadhaar Misuse / Money Laundering Accusation",
        25,
        "high",
        "Victims are falsely accused of Aadhaar-linked bank fraud or money laundering to trigger fear and compliance.",
        (
            r"\b(?:aadhaar|pan\s+card|identity|bank\s+account)\b.{0,45}\b(?:misuse|money\s+laundering|hawala|terror|fraud\s+case|illegal\s+account|linked\s+to)\b",
            r"\bmoney\s+laundering\b",
            r"(?:ಆಧಾರ್|ಮನಿ\s*ಲಾಂಡರಿಂಗ್|ಅಕ್ರಮ\s*ಖಾತೆ)",
            r"(?:आधार|मनी\s*लॉन्ड्रिंग|अवैध\s*खाता)",
        ),
    ),
    (
        "security_deposit_demand",
        "Security Deposit / Verification Transfer Demand",
        30,
        "high",
        "Official agencies never ask you to transfer savings to an 'RBI' or 'Supreme Court verification' account to prove innocence.",
        (
            r"\b(?:security\s+deposit|bail|clearance\s+fee|verification\s+(?:transfer|deposit|account)|safe\s+account|rbi\s+verification|freeze\s+your\s+assets)\b",
            r"\btransfer\b.{0,35}\b(?:verify|prove\s+innocence|clear\s+your\s+name|investigation|refundable)\b",
            r"(?:ಭದ್ರತಾ\s*ಠೇವಣಿ|ಪರಿಶೀಲನಾ\s*ಖಾತೆ|ಹಣ\s*ವರ್ಗಾಯಿಸಿ)",
            r"(?:जमानत|सत्यापन\s*खाते|सुरक्षित\s*खाते|पैसे\s*ट्रांसफर)",
            r"\b(?:safe\s+account|verification\s+account)\b.{0,25}\b(?:transfer|bhejo|kalisi)\b",
        ),
    ),
    (
        "secrecy_demand",
        "Secrecy / Isolation Instruction",
        15,
        "medium",
        "Warning you not to inform family or local police isolates you from people who would recognize the scam.",
        (
            r"\b(?:do\s+not|don'?t)\s+(?:tell|inform|call|contact)\s+(?:anyone|family|friends|relatives|local\s+police)\b",
            r"\bkeep\s+(?:it|this)\s+(?:secret|confidential)\b",
            r"(?:ಯಾರಿಗೂ\s*ಹೇಳಬೇಡಿ|ರಹಸ್ಯ)",
            r"(?:किसी\s*को\s*(?:मत|न)\s*बताएं|गोपनीय)",
            r"\b(?:kisi\s+ko\s+mat\s+bata(?:o|na)|yarigu\s+helabedi)\b",
        ),
    ),
    (
        "immediate_arrest_threat",
        "Threat of Immediate Arrest / Warrant",
        20,
        "high",
        "Urgent arrest threats are crafted to cause panic and bypass rational verification.",
        (
            r"\b(?:immediate(?:ly)?\s+arrest|arrest\s+warrant|will\s+be\s+arrested|non[\s-]*bailable|fir\s+registered|giraftar\s+kar)\b",
            r"(?:ತಕ್ಷಣ\s*ಬಂಧನ|ಬಂಧನ\s*ವಾರಂಟ್)",
            r"(?:तुरंत\s*गिरफ्तार|गिरफ्तारी\s*वारंट|एफआईआर)",
        ),
    ),
)


def analyze_digital_arrest(raw_text: str | None) -> RiskAssessment:
    """Detect Digital Arrest scam combinations using sentence-level negation."""
    if not raw_text or not isinstance(raw_text, str):
        return unable_to_assess("digital_arrest", "Please describe the call/message or paste the suspicious text.")

    text = normalize_text(raw_text)
    if len(text) < 5:
        return unable_to_assess("digital_arrest", "Input is too short to evaluate digital arrest indicators.")

    sentences = _split_sentences(text)
    active_sentences = [s for s in sentences if not _is_defensive_sentence(s)]
    all_defensive = len(active_sentences) == 0

    indicators: list[Indicator] = []
    if not all_defensive:
        active_blob = " . ".join(active_sentences)
        for rule_id, title, weight, severity, explanation, patterns in DIGITAL_ARREST_RULES:
            for pat in patterns:
                m = re.search(pat, active_blob, re.IGNORECASE)
                if m:
                    indicators.append(
                        Indicator(
                            rule_id=rule_id,
                            title=title,
                            weight=weight,
                            severity=severity,
                            explanation=explanation,
                            evidence=m.group(0)[:85],
                        )
                    )
                    break

    rule_ids = {ind.rule_id for ind in indicators}
    # Isolated mention of "police" or agency without threats shouldn't be high risk
    if rule_ids == {"govt_impersonation_threat"}:
        indicators[0].weight = 12
        indicators[0].severity = "low"

    context_bonus = 0
    if "govt_impersonation_threat" in rule_ids and "video_call_detention" in rule_ids:
        context_bonus += 15
    if "govt_impersonation_threat" in rule_ids and "security_deposit_demand" in rule_ids:
        context_bonus += 15
    if "aadhaar_laundering_accusation" in rule_ids and "secrecy_demand" in rule_ids:
        context_bonus += 10

    score, deduped = compute_risk_score(
        indicators,
        context_bonus=context_bonus,
        educational_mitigation=all_defensive,
    )
    level = classify_risk(score)

    if all_defensive and score <= 15:
        category = "Educational / Defensive Safety Message"
    elif score >= 61:
        category = "Digital Arrest Scam (High Warning Signs)"
    elif score >= 31:
        category = "Suspected Impersonation / Coercion"
    else:
        category = "Low Digital Arrest Indicators"

    recommendations = [
        "DISCONNECT the call or stop replying immediately if someone claims you are under 'digital arrest'.",
        "Indian Police, CBI, ED, Customs, RBI, and Courts NEVER conduct arrests or ask for verification deposits over video calls.",
        "Speak with a trusted family member or visit your nearest local police station directly to verify.",
        "Never send money to any 'safe account', 'RBI account', or 'verification deposit'.",
        "Report immediately on the National Cyber Crime Helpline: 1930 or at https://cybercrime.gov.in/.",
    ]

    return RiskAssessment(
        risk_score=score,
        risk_level=level,
        suspected_category=category,
        indicators=deduped,
        recommendations=recommendations,
        limitations=(
            "This detector evaluates combinations of digital arrest warning signs across English, "
            "Kannada, Hindi, Hinglish, and Kanglish. If you feel threatened, always verify directly "
            "at a local police station or via official government portals."
        ),
        input_type="digital_arrest",
        metadata={
            "indicator_count": len(deduped),
            "strong_combination": context_bonus > 0,
            "educational_context_detected": all_defensive,
        },
    )
