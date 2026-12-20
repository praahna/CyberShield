"""Contextual rule-based Message & Email Scanner v2.

Supports English, Kannada, Hindi, Hinglish, Kanglish, and mixed-language text.
Key improvements over v1:
- Sentence-level negation: defensive/educational wording in one sentence
  NEVER silences a separate suspicious instruction in another sentence.
- Cross-sentence semantic slots & contextual combinations (e.g., internship
  selection in sentence 1 + refundable registration fee in sentence 2).
- Supersession logic prevents duplicate scoring of the same underlying signal.
- 20 distinct scam categories with category-specific preventive recommendations.
- Flexible currency normalization (₹, Rs, Rs., INR, rupees, $, /-).
"""

import re
from app.detection.risk_engine import (
    Indicator,
    RiskAssessment,
    classify_risk,
    compute_risk_score,
    unable_to_assess,
)
from app.detection.url_scanner import analyze_url
from app.rules.patterns import (
    CONTEXT_COMBINATIONS,
    CONTEXT_SLOTS,
    EDUCATIONAL_CONTEXT_PATTERNS,
    FEE_EXEMPTION_PATTERNS,
    HINGLISH_MARKERS,
    KANGLISH_MARKERS,
    MESSAGE_RULES,
    MULTIPLIER_EXPR,
    NEGATION_PATTERNS,
    NO_LOSS_EXPR,
    SHORT_PERIOD_EXPR,
)
from app.utils.validators import normalize_text

# Regex to find embedded URLs without visiting them
URL_REGEX = re.compile(
    r"(?:https?://[^\s<>\"']+|www\.[^\s<>\"']+\.[a-zA-Z]{2,}[^\s<>\"']*)",
    re.IGNORECASE,
)

# Split into sentences cleanly: keep decimals like 35,000.50 and titles like Rs./Dr./Mr. intact,
# while still splitting sentence-ending amounts like "Rs 2000. Our trading experts..."
SENTENCE_SPLIT_RE = re.compile(r"(?<!\bRs)(?<!\bDr)(?<!\bMr)(?<!\bNo)(?<!\bSt)(?:(?<=\d)\.(?!\d)|(?<!\d)[.!?]|[;|\n।]+)(?:\s+|$)")


# Split into clauses around contrasting conjunctions too, so negation applies ONLY to its own clause
CLAUSE_SPLIT_RE = re.compile(r"(?:,\s*(?=(?:but|however|yet|meanwhile|instead|also\s+please|now\s+please)\b)|[—–]\s+(?=(?:but|however|pay|send|transfer|share|install)\b))", re.IGNORECASE)


def _split_sentences(text: str) -> list[str]:
    """Split normalized message text into clean, non-empty sentences and contrasting clauses."""
    parts: list[str] = []
    for raw_sent in SENTENCE_SPLIT_RE.split(text):
        sent = raw_sent.strip()
        if not sent:
            continue
        sub = [c.strip() for c in CLAUSE_SPLIT_RE.split(sent) if c and c.strip()]
        parts.extend(sub if sub else [sent])
    return parts or [text]


def _is_fee_exemption_clause(clause: str) -> bool:
    """Return True if a clause explicitly states NO fee/payment is required."""
    return any(re.search(pat, clause, re.IGNORECASE) for pat in FEE_EXEMPTION_PATTERNS)


SECRECY_GUARD_RE = re.compile(
    r"\b(?:do\s+not|don'?t|never)\s+(?:tell|inform|call|contact|discuss\s+with)\s+(?:anyone|anybody|your\s+family|family|friends|relatives|parents|local\s+police|bank)\b",
    re.IGNORECASE,
)


def _is_defensive_sentence(sentence: str) -> bool:
    """Return True if this specific sentence/clause is warning/advising against scams or exempting fees."""
    # Secrecy/isolation demands ("do not tell family/anyone") are coercion, NEVER defensive warnings
    if SECRECY_GUARD_RE.search(sentence):
        return False
    if any(re.search(pat, sentence, re.IGNORECASE) for pat in NEGATION_PATTERNS):
        return True
    if any(re.search(pat, sentence, re.IGNORECASE) for pat in EDUCATIONAL_CONTEXT_PATTERNS):
        return True
    if _is_fee_exemption_clause(sentence):
        return True
    return False


def _detect_languages(text: str) -> list[str]:
    langs: list[str] = []
    if re.search(r"[a-zA-Z]", text):
        langs.append("en")
    if re.search(r"[\u0C80-\u0CFF]", text):
        langs.append("kn")
    if re.search(r"[\u0900-\u097F]", text):
        langs.append("hi")
    if any(re.search(pat, text, re.IGNORECASE) for pat in HINGLISH_MARKERS):
        langs.append("hinglish")
    if any(re.search(pat, text, re.IGNORECASE) for pat in KANGLISH_MARKERS):
        langs.append("kanglish")
    return langs or ["en"]


def _is_in_defensive_span(sentence: str, match_start: int, match_end: int) -> bool:
    """Check negation locally around the match inside the same sentence."""
    if _is_defensive_sentence(sentence):
        # Guard against compound sentences joining a tip and an actual request with "but/however/also"
        joined = re.search(r"\b(?:but|however|meanwhile|anyway|also\s+please|now\s+please)\b", sentence, re.IGNORECASE)
        if joined and match_start > joined.end():
            tail = sentence[joined.end():]
            return _is_defensive_sentence(tail)
        return True
    local = sentence[max(0, match_start - 55):min(len(sentence), match_end + 35)]
    return any(re.search(pat, local, re.IGNORECASE) for pat in NEGATION_PATTERNS)


def _extract_context_slots(active_sentences: list[str]) -> dict[str, str]:
    """Extract semantic signal slots ONLY from non-defensive sentences."""
    hits: dict[str, str] = {}
    for slot_name, patterns in CONTEXT_SLOTS.items():
        for sent in active_sentences:
            found = False
            for pat in patterns:
                m = re.search(pat, sent, re.IGNORECASE)
                if m:
                    snippet = m.group(0).strip()
                    hits[slot_name] = snippet[:70]
                    found = True
                    break
            if found:
                break
    return hits


def _choose_category(indicators: list[Indicator], score: int, all_defensive: bool) -> str:
    if all_defensive and score <= 15:
        return "Educational / Defensive Safety Message"
    if not indicators or score <= 15:
        return "No Strong Scam Indicators Detected"

    rule_ids = {ind.rule_id for ind in indicators}
    # Priority mapping to the 20 specific CyberShield categories
    priority_rules: list[tuple[tuple[str, ...], str]] = [
        (("digital_arrest_threat", "ctx_authority_threat"), "Digital Arrest Scam"),
        (("unknown_apk_install",), "Malicious Application"),
        (("remote_access_request", "screen_sharing_request"), "Remote Access Scam"),
        (("ctx_customer_care_remote", "fake_customer_care"), "Fake Customer Care Scam"),
        (("ctx_refund_payment", "upi_refund_scam"), "UPI Payment & Refund Scam"),
        (("otp_disclosure_request", "banking_credential_request", "ctx_account_verify", "fake_kyc_request"), "Banking & KYC Phishing"),
        (("ctx_utility_threat", "electricity_disconnection_scam"), "Electricity Bill Disconnection Scam"),
        (("ctx_challan_pressure", "ctx_challan_threat", "traffic_challan_scam"), "Fake Traffic Challan Scam"),
        (("ctx_social_money_ask", "social_media_impersonation"), "Social Media Impersonation"),
        (("ctx_crypto_deposit", "crypto_investment_scam"), "Cryptocurrency Investment Scam"),
        (("ctx_investment_deposit", "investment_guarantee"), "Fake Investment & Trading Scam"),
        (("ctx_task_deposit", "ctx_task_telegram", "task_based_earning_scam"), "Task-Based Earning Scam"),
        (("ctx_job_upfront_fee", "fake_internship_recruitment", "fake_job_offer"), "Fake Internship & Recruitment Scam"),
        (("work_from_home_scam",), "Work-From-Home Scam"),
        (("ctx_scholarship_fee", "fake_scholarship_scam"), "Fake Scholarship Scam"),
        (("ctx_prize_fee", "lottery_reward_claim"), "Lottery & Prize Scam"),
        (("ctx_loan_advance_fee", "loan_app_scam"), "Loan Application Scam"),
        (("ctx_govt_benefit_fee", "govt_benefit_scam"), "Fake Government Benefit Scheme"),
        (("ctx_courier_fee", "fake_courier_customs"), "Courier & Parcel Scam"),
        (("ctx_shopping_prepaid", "fake_shopping_offer"), "Fake Online Shopping Scam"),
        (("account_blocking_threat",), "Banking & KYC Phishing"),
        (("urgent_money_transfer", "upfront_fee_demand"), "Advance-Fee / Payment Scam"),
        (("embedded_suspicious_url",), "Suspicious Link / Phishing"),
    ]
    for keys, label in priority_rules:
        if any(k in rule_ids for k in keys):
            return label

    return max(indicators, key=lambda x: x.weight).title


CATEGORY_RECOMMENDATIONS: dict[str, list[str]] = {
    "Digital Arrest Scam": [
        "Stop the call immediately — Indian Police, CBI, ED, and Customs NEVER conduct 'digital arrests' over video calls.",
        "Never transfer money to any 'RBI', 'court', or 'verification safe account'.",
        "Inform a trusted family member right away and call 1930 to report.",
    ],
    "Fake Internship & Recruitment Scam": [
        "Legitimate employers and internships NEVER charge refundable registration, confirmation, or training fees.",
        "Verify the company domain, official LinkedIn page, and college placement cell before responding.",
        "Do NOT share Aadhaar/PAN copies or pay money over personal UPI IDs or Telegram links.",
    ],
    "Work-From-Home Scam": [
        "Be wary of high-pay work-from-home roles offering instant selection without a formal interview.",
        "Never pay kit charges, software activation fees, or security deposits for freelance/typing jobs.",
    ],
    "Task-Based Earning Scam": [
        "Stop engaging with Telegram/WhatsApp groups offering daily pay for liking videos or rating hotels.",
        "Never deposit money to 'unlock VIP prepaid tasks' — initial tiny payouts are bait to build false trust.",
    ],
    "Fake Investment & Trading Scam": [
        "No legitimate investment guarantees fixed high returns or doubled money.",
        "Verify brokers and advisors on the official SEBI portal before transferring any funds.",
        "Avoid unofficial VIP trading groups or APK-based trading apps.",
    ],
    "Cryptocurrency Investment Scam": [
        "Never send USDT, Bitcoin, or crypto to wallets promising doubled returns or guaranteed mining profits.",
        "Do not connect your wallet to unknown airdrop or bonus links.",
    ],
    "Lottery & Prize Scam": [
        "You cannot win a lottery, jackpot, or lucky draw you never entered.",
        "Never pay GST, processing fees, or customs charges to claim an unexpected prize.",
    ],
    "Fake Scholarship Scam": [
        "Apply for scholarships ONLY through official university portals or the National Scholarship Portal (scholarships.gov.in).",
        "Genuine scholarships never charge registration or refundable confirmation fees via UPI.",
    ],
    "Fake Online Shopping Scam": [
        "Be skeptical of 80–95% discounts on unfamiliar links requiring prepaid UPI-only checkout.",
        "Check return policies, GST details, and verified reviews before ordering.",
    ],
    "Courier & Parcel Scam": [
        "Track packages ONLY on the official courier app/website — do not pay redelivery fees from SMS links.",
        "If someone claims a parcel contains contraband and transfers you to 'police', hang up immediately.",
    ],
    "Electricity Bill Disconnection Scam": [
        "Electricity boards do NOT threaten same-night power cuts from personal mobile numbers.",
        "Verify your actual bill directly on your official utility provider app or portal.",
    ],
    "Fake Traffic Challan Scam": [
        "Check pending challans exclusively on the official Parivahan portal (echallan.parivahan.gov.in).",
        "Never install '.apk' files sent via SMS/WhatsApp claiming to show violation photos.",
    ],
    "Fake Customer Care Scam": [
        "Never call personal mobile numbers received in SMS messages or top search-engine ads.",
        "Always find support numbers inside the official app or on the back of your bank card.",
    ],
    "Loan Application Scam": [
        "Legitimate lenders do NOT promise zero-CIBIL guaranteed loans requiring upfront 'file charges' via UPI.",
        "Verify the lender is RBI-registered and avoid installing loan APKs from messaging apps.",
    ],
    "Fake Government Benefit Scheme": [
        "Official Indian government schemes use '.gov.in' or '.nic.in' portals and never ask for WhatsApp forwarding or personal fees.",
    ],
    "UPI Payment & Refund Scam": [
        "Remember: You NEVER scan a QR code, approve a collect request, or enter your UPI PIN to RECEIVE money or a refund.",
        "Always decline unexpected collect requests immediately.",
    ],
    "Social Media Impersonation": [
        "Verify urgent money requests from friends or relatives by calling their saved phone number directly.",
        "Do NOT rely on chat excuses like 'can't take calls right now'.",
    ],
    "Banking & KYC Phishing": [
        "Never share OTPs, UPI PINs, ATM PINs, CVVs, or passwords with anyone.",
        "Verify KYC or account-block notices through your bank's official app or local branch.",
    ],
    "Malicious Application": [
        "Do NOT download or install APK files sent over WhatsApp, Telegram, or SMS.",
        "Keep Google Play Protect enabled and install apps only from official stores.",
    ],
    "Remote Access Scam": [
        "Do NOT install remote access apps (AnyDesk, TeamViewer, QuickSupport) or share your screen with strangers.",
    ],
}


def _build_recommendations(category: str, score: int, rule_ids: set[str]) -> list[str]:
    recs: list[str] = []
    recs.extend(CATEGORY_RECOMMENDATIONS.get(category, []))

    # Add supplemental cross-cutting advice
    if ("otp_disclosure_request" in rule_ids or "banking_credential_request" in rule_ids) and category != "Banking & KYC Phishing":
        recs.append("Never share OTPs, UPI PINs, ATM PINs, CVVs, or passwords with anyone.")
    if "unknown_apk_install" in rule_ids and category != "Malicious Application":
        recs.append("Do NOT download or install APK files sent over WhatsApp, Telegram, or SMS.")
    if ("remote_access_request" in rule_ids or "screen_sharing_request" in rule_ids) and category != "Remote Access Scam":
        recs.append("Do NOT install remote access apps or share your screen with unknown callers.")
    if "embedded_suspicious_url" in rule_ids:
        recs.append("Avoid clicking embedded links. Open the official app or type the verified address manually.")

    if score >= 61:
        recs.append("If you transferred money or shared credentials, call 1930 immediately and report at https://cybercrime.gov.in/.")
    elif not recs:
        recs.extend([
            "Even when few warning signs are found, stay cautious with unexpected messages asking for action.",
            "Independently verify sender identity before sharing personal data or making payments.",
        ])

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_recs: list[str] = []
    for r in recs:
        if r not in seen:
            seen.add(r)
            unique_recs.append(r)
    return unique_recs


def scan_message(raw_text: str | None, input_type: str = "message") -> RiskAssessment:
    """Analyze text messages, emails, OCR extracts, QR text, or voice transcripts."""
    if not raw_text or not isinstance(raw_text, str):
        return unable_to_assess(input_type, "No message text was provided to analyze.")

    text = normalize_text(raw_text)
    if len(text) < 3:
        return unable_to_assess(
            input_type,
            "The text is too short to assess meaningfully. Please provide a complete message or sentence.",
        )

    detected_langs = _detect_languages(text)
    sentences = _split_sentences(text)

    # Identify non-defensive sentences so educational wording in sentence A
    # CANNOT hide a real scam demand in sentence B.
    active_sentences: list[str] = []
    defensive_sentence_count = 0
    for s in sentences:
        if _is_defensive_sentence(s):
            # Keep tail clause if sentence pivots ("Never share OTP, but pay ₹999 fee...")
            pivot = re.search(r"\b(?:but|however|meanwhile|anyway)\b", s, re.IGNORECASE)
            if pivot and not _is_defensive_sentence(s[pivot.end():]):
                active_sentences.append(s[pivot.end():].strip())
            else:
                defensive_sentence_count += 1
        else:
            active_sentences.append(s)

    all_defensive = defensive_sentence_count > 0 and len(active_sentences) == 0
    has_edu_phrase = any(re.search(pat, text, re.IGNORECASE) for pat in EDUCATIONAL_CONTEXT_PATTERNS)

    indicators: list[Indicator] = []
    # 1. Direct phrase/regex rules evaluated sentence-by-sentence
    for rule in MESSAGE_RULES:
        matched = False
        for sent in (active_sentences if rule.respect_negation else sentences):
            if not rule.respect_negation and _is_defensive_sentence(sent) and rule.rule_id == "urgency_pressure":
                continue
            for pat in rule.patterns:
                m = re.search(pat, sent, re.IGNORECASE)
                if not m:
                    continue
                if rule.respect_negation and _is_in_defensive_span(sent, m.start(), m.end()):
                    continue
                snippet = m.group(0).strip()
                if len(snippet) > 95:
                    snippet = snippet[:92] + "..."
                indicators.append(
                    Indicator(
                        rule_id=rule.rule_id,
                        title=rule.title,
                        weight=rule.weight,
                        severity=rule.severity,
                        explanation=rule.explanation,
                        evidence=snippet,
                    )
                )
                matched = True
                break
            if matched:
                break

    # 2. Cross-sentence contextual relationship analysis (non-defensive text only!)
    # Also evaluate joined active sentences for rules spanning across sentence boundaries
    active_text = " . ".join(active_sentences)
    for rule in MESSAGE_RULES:
        if any(ind.rule_id == rule.rule_id for ind in indicators):
            continue
        if rule.rule_id not in {"fake_internship_recruitment", "fake_scholarship_scam", "upfront_fee_demand", "loan_app_scam", "social_media_impersonation"}:
            continue
        for pat in rule.patterns:
            m = re.search(pat, active_text, re.IGNORECASE)
            if m:
                snippet = m.group(0).strip()
                if len(snippet) > 95:
                    snippet = snippet[:92] + "..."
                indicators.append(
                    Indicator(
                        rule_id=rule.rule_id,
                        title=rule.title,
                        weight=rule.weight,
                        severity=rule.severity,
                        explanation=rule.explanation,
                        evidence=snippet,
                    )
                )
                break

    slots = _extract_context_slots(active_sentences)
    superseded_ids: set[str] = set()
    combo_hits: list[str] = []

    for combo in CONTEXT_COMBINATIONS:
        if all(slot in slots for slot in combo.required_slots):
            evidence_parts = [f"{s}: '{slots[s]}'" for s in combo.required_slots]
            indicators.append(
                Indicator(
                    rule_id=combo.rule_id,
                    title=combo.title,
                    weight=combo.weight,
                    severity=combo.severity,
                    explanation=combo.explanation,
                    evidence=" + ".join(evidence_parts)[:140],
                )
            )
            superseded_ids.update(combo.supersedes)
            combo_hits.append(combo.rule_id)

    # Remove superseded component indicators so the exact same signal isn't double-counted
    if superseded_ids:
        indicators = [ind for ind in indicators if ind.rule_id not in superseded_ids]

    # 3. Static embedded URL inspection (never fetches or opens URLs)
    embedded_urls = URL_REGEX.findall(active_text if active_sentences else "")
    url_summaries: list[dict] = []
    worst_url_score = 0
    for url in embedded_urls[:5]:
        cleaned_url = url.rstrip(".,;:)!?]")
        u_res = analyze_url(cleaned_url)
        if u_res.risk_score is not None:
            url_summaries.append({
                "hostname": u_res.metadata.get("hostname", ""),
                "risk_score": u_res.risk_score,
                "risk_level": u_res.risk_level,
            })
            if u_res.risk_score > worst_url_score:
                worst_url_score = u_res.risk_score

    if embedded_urls and not all_defensive:
        if worst_url_score >= 31:
            indicators.append(
                Indicator(
                    rule_id="embedded_suspicious_url",
                    title="Embedded Suspicious Link Detected",
                    weight=22 if worst_url_score >= 61 else 15,
                    severity="high" if worst_url_score >= 61 else "medium",
                    explanation="The message contains a link showing phishing or suspicious structural warning signs. CyberShield did not visit the link.",
                    evidence=f"{len(embedded_urls)} URL(s) found (highest static score: {worst_url_score})",
                )
            )
        elif indicators or any(s in slots for s in ("urgency_context", "account_or_kyc", "govt_benefit_claim", "courier_context", "traffic_challan_context", "scholarship_offer", "prize_or_reward")):
            indicators.append(
                Indicator(
                    rule_id="embedded_suspicious_url",
                    title="Unexpected Action Link in Message",
                    weight=12,
                    severity="medium",
                    explanation="Combining an urgent, financial, or reward-based claim with an embedded link is a classic phishing pattern.",
                    evidence=f"{len(embedded_urls)} link(s) detected",
                )
            )

    # 4. Contextual risk synergy & supporting escalation indicators (no duplicate rule IDs!)
    rule_ids = {ind.rule_id for ind in indicators}
    if any(k in rule_ids for k in ("ctx_job_upfront_fee", "ctx_scholarship_fee", "ctx_loan_advance_fee", "ctx_prize_fee")):
        if re.search(
            r"\b(?:refundable|security\s+deposit|confirm\s+(?:your\s+)?(?:position|seat|slot|joining|offer|selection|disbursal)|lock\s+your\s+seat|reserve\s+your\s+slot|mandatory\s+(?:fee|deposit|payment)|to\s+release\s+your)\b|(?:ದೃಢೀಕರಿಸಲು|ರಿಫಂಡೆಬಲ್|ಠೇವಣಿ)|(?:रिफंडेबल|कन्फर्मेशन|पक्का\s+करने|सीट\s+बुक)",
            active_text,
            re.IGNORECASE,
        ):
            indicators.append(
                Indicator(
                    rule_id="refundable_confirmation_lure",
                    title="Refundable / Seat-Confirmation Fee Pressure",
                    weight=18,
                    severity="high",
                    explanation=(
                        "Calling an upfront payment 'refundable' or demanding it to 'confirm your position/seat' "
                        "is a classic psychological tactic to lower suspicion in fake internship and recruitment scams."
                    ),
                    evidence="Upfront fee framed as refundable or mandatory for confirmation",
                )
            )
            rule_ids.add("refundable_confirmation_lure")

    if "ctx_investment_deposit" in rule_ids or "ctx_crypto_deposit" in rule_ids:
        no_loss_pat = (
            rf"\b(?:{NO_LOSS_EXPR}|{MULTIPLIER_EXPR})\b|"
            r"(?:ಶೂನ್ಯ\s*ರಿಸ್ಕ್|ರಿಸ್ಕ್\s*ಇಲ್ಲ|ನಷ್ಟ(?:ದ\s*ಸಾಧ್ಯತೆ)?\s*ಇಲ್ಲ|ದ್ವಿಗುಣ|ತ್ರಿಗುಣ|ಎರಡು\s*ಪಟ್ಟು|ಮೂರು\s*ಪಟ್ಟು)|"
            r"(?:जीरो\s*रिस्क|बिना\s*रिस्क|नुकसान.{0,15}नहीं|कोई\s*लॉस\s*नहीं|पैसा\s*(?:डबल|ट्रिपल|दोगुना|तिगुना))|"
            r"\b(?:nuksa?n\s+(?:nahi|nahin|zero)|koi\s+loss\s+nahi|nashta\s+(?:illa|aguvudilla)|dviguna|triguna|doguna|tiguna)\b"
        )
        m_nl = re.search(no_loss_pat, active_text, re.IGNORECASE)
        if m_nl:
            indicators.append(
                Indicator(
                    rule_id="zero_risk_doubling_claim",
                    title="Unrealistic 'Zero-Risk / No-Loss' or Profit-Multiplier Claim",
                    weight=22,
                    severity="high",
                    explanation=(
                        "Every legitimate investment carries market risk. Promises of zero possibility of loss, "
                        "guaranteed double/triple returns, or fixed high multipliers are strong indicators of investment fraud."
                    ),
                    evidence=m_nl.group(0).strip()[:80],
                )
            )
            rule_ids.add("zero_risk_doubling_claim")

        short_pat = (
            rf"\b{SHORT_PERIOD_EXPR}\b|"
            r"(?:ಪ್ರತಿದಿನ|ದೈನಂದಿನ|(?:ಒಂದು|ಎರಡು|ಮೂರು|ಐದು|ಏಳು|\d+)\s*(?:ದಿನ|ಗಂಟೆ|ವಾರ))|"
            r"(?:प्रतिदिन|रोजाना|दैनिक|(?:एक|दो|तीन|चार|पांच|सात|\d+)\s*(?:दिन|घंटे|हफ्ते|सप्ताह))|"
            r"\b(?:pratidina|rojana|ek|do|teen|chaar|paanch|saat|ondu|eradu|mooru|aidu|elu|\d+)\s*(?:din|dino|ghante|hafta|hafte|dina|gante|vara|days?|hours?|weeks?)\b"
        )
        m_sp = re.search(short_pat, active_text, re.IGNORECASE)
        if m_sp:
            indicators.append(
                Indicator(
                    rule_id="short_term_unrealistic_period",
                    title="Unusually Short Timeframe for Promised Returns",
                    weight=18,
                    severity="high",
                    explanation=(
                        "Promising high, doubled, or tripled returns within hours, days, or a couple of weeks "
                        "is financially unrealistic and strongly indicates a fraudulent trading or crypto scheme."
                    ),
                    evidence=m_sp.group(0).strip()[:80],
                )
            )
            rule_ids.add("short_term_unrealistic_period")

    context_bonus = 0
    if ("govt_impersonation_threat" in rule_ids or "ctx_authority_threat" in rule_ids) and (
        "urgent_money_transfer" in rule_ids or "upfront_fee_demand" in rule_ids or "digital_arrest_threat" in rule_ids
    ):
        context_bonus += 15
    if "digital_arrest_threat" in rule_ids and "secrecy_demand" in rule_ids:
        context_bonus += 10
    if "urgency_pressure" in rule_ids and (
        "otp_disclosure_request" in rule_ids or "banking_credential_request" in rule_ids
    ):
        # Consistent high-risk escalation across EN, KN, HI, Hinglish & Kanglish
        context_bonus += 18
    if "fake_kyc_request" in rule_ids and "account_blocking_threat" in rule_ids:
        context_bonus += 10
    if "ctx_job_upfront_fee" in rule_ids and "urgency_pressure" in rule_ids:
        context_bonus += 8
    if ("ctx_investment_deposit" in rule_ids or "ctx_crypto_deposit" in rule_ids) and "urgency_pressure" in rule_ids:
        context_bonus += 8
    if "ctx_utility_threat" in rule_ids and (
        "urgency_pressure" in rule_ids or "upfront_fee_or_payment" in rule_ids or "fake_customer_care" in rule_ids
    ):
        if re.search(r"\b(?:tonight|call\s+(?:our\s+)?(?:officer|number|executive)|within\s+\d+|immediately|pay\s+(?:rs|₹|inr)?|disconnect(?:ed)?\s+today)\b|(?:ಇಂದು\s*ರಾತ್ರಿ|ತಕ್ಷಣ)|(?:आज\s*रात|तुरंत)", active_text, re.IGNORECASE):
            context_bonus += 12

    # Mitigate ONLY when the entire message is genuinely defensive/educational
    educational_mitigation = all_defensive or (has_edu_phrase and len(active_sentences) == 0)

    score, deduped = compute_risk_score(
        indicators,
        context_bonus=context_bonus,
        educational_mitigation=educational_mitigation,
    )
    level = classify_risk(score)
    category = _choose_category(deduped, score, all_defensive)
    recommendations = _build_recommendations(category, score, rule_ids)

    limitations = (
        "This assessment uses contextual rule-based analysis and cross-sentence relationship checks "
        "across English, Kannada, Hindi, Hinglish, and Kanglish. It cannot detect every novel scam "
        "or guarantee that any message is genuine."
    )
    if all_defensive and score <= 15:
        limitations = (
            "This message appears to be defensive/educational advice warning against scams. "
            "Scam-related words in protective warnings are intentionally not flagged as high risk."
        )

    return RiskAssessment(
        risk_score=score,
        risk_level=level,
        suspected_category=category,
        indicators=deduped,
        recommendations=recommendations,
        limitations=limitations,
        input_type=input_type,
        metadata={
            "detected_languages": detected_langs,
            "character_count": len(text),
            "sentence_count": len(sentences),
            "embedded_url_count": len(embedded_urls),
            "embedded_url_summaries": url_summaries,
            "context_combinations_triggered": combo_hits,
            "educational_context_detected": all_defensive,
            "mixed_defensive_and_suspicious": defensive_sentence_count > 0 and len(active_sentences) > 0,
        },
    )
