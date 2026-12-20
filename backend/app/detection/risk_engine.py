"""Centralized Weighted Risk Scoring Engine for CyberShield.

All scanners (Message, URL, Digital Arrest, App Safety, Screenshot OCR,
QR Code, Voice Transcript) convert detected warning signs into a consistent,
normalized 0-100 indicative risk score using configurable weights.

IMPORTANT:
- A risk score is an *indicative rule-based assessment*, NOT a verified
  probability of fraud.
- Never return "100% Safe" or guarantee legitimacy.
- Invalid, empty, unsupported, or unreadable inputs MUST return the
  separate "Unable to Assess" state.
"""

from dataclasses import dataclass, field
from typing import Any


# Configurable baseline rule weights (avoiding duplicate rule IDs)
RULE_WEIGHTS: dict[str, int] = {
    # Core coercive & credential threats
    "digital_arrest_threat": 35,
    "otp_disclosure_request": 30,
    "urgent_money_transfer": 30,
    "unknown_apk_install": 35,
    "remote_access_request": 30,
    "banking_credential_request": 30,
    "screen_sharing_request": 25,
    "govt_impersonation_threat": 25,
    "video_call_detention": 25,
    "security_deposit_demand": 25,
    # Phishing & account threats
    "account_blocking_threat": 20,
    "fake_kyc_request": 20,
    "fake_courier_customs": 20,
    "electricity_disconnection_scam": 24,
    "traffic_challan_scam": 22,
    "fake_customer_care": 22,
    "upi_refund_scam": 26,
    # Offers, fees & financial lures
    "fake_internship_recruitment": 22,
    "fake_job_offer": 20,
    "work_from_home_scam": 18,
    "task_based_earning_scam": 22,
    "investment_guarantee": 24,
    "crypto_investment_scam": 24,
    "lottery_reward_claim": 20,
    "fake_scholarship_scam": 22,
    "fake_shopping_offer": 18,
    "loan_app_scam": 22,
    "govt_benefit_scam": 20,
    "social_media_impersonation": 24,
    "upfront_fee_demand": 24,
    # Contextual relationship combinations
    "ctx_job_upfront_fee": 48,
    "refundable_confirmation_lure": 18,
    "ctx_scholarship_fee": 46,
    "ctx_prize_fee": 46,
    "ctx_investment_deposit": 46,
    "ctx_crypto_deposit": 48,
    "zero_risk_doubling_claim": 22,
    "short_term_unrealistic_period": 18,
    "ctx_credential_pair": 18,
    "ctx_loan_advance_fee": 44,
    "ctx_govt_benefit_fee": 42,
    "ctx_courier_fee": 36,
    "ctx_utility_threat": 42,
    "ctx_challan_pressure": 36,
    "ctx_challan_threat": 36,
    "ctx_refund_payment": 44,
    "ctx_social_money_ask": 42,
    "ctx_account_verify": 38,
    "ctx_authority_threat": 38,
    "ctx_shopping_prepaid": 36,
    "ctx_task_deposit": 44,
    "ctx_task_telegram": 36,
    "ctx_customer_care_remote": 44,
    # Supporting signals
    "secrecy_demand": 15,
    "embedded_suspicious_url": 15,
    "urgency_pressure": 10,
    "suspicious_domain_structure": 15,
    "disable_security_warning": 25,
    "messaging_app_apk_source": 20,
    "excessive_sensitive_permissions": 20,
    "missing_https": 8,
    "url_shortener": 18,
    "ip_hostname": 30,
    "punycode_lookalike": 32,
    "embedded_credentials_url": 32,
    "excessive_subdomains": 20,
    "suspicious_download_ext": 26,
    "brand_impersonation": 26,
    "misleading_domain_terms": 26,
    "host_sensitive_term": 10,
    "hyphenated_domain_structure": 14,
    "suspicious_encoded_chars": 14,
    "unusually_long_url": 10,
    "suspicious_path_keywords": 14,
    "ctx_url_http_exec": 16,
    "ctx_url_brand_phish": 18,
    "ctx_url_verify_domain_path": 16,
    "ctx_url_subdomain_spoof": 18,
    "ctx_url_ip_danger": 18,
    "ctx_url_at_spoof": 16,
    "ctx_url_homograph_phish": 20,
    "ctx_url_encoded_phish": 14,
    "ctx_url_shortener_suspicious": 12,
    "upi_collect_warning": 15,
}


# Risk classification boundaries (unchanged)
def classify_risk(score: int) -> str:
    if score <= 30:
        return "Low Risk"
    if score <= 60:
        return "Medium Risk"
    return "High Risk"


@dataclass
class Indicator:
    rule_id: str
    title: str
    weight: int
    severity: str  # low, medium, high
    explanation: str
    evidence: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "weight": self.weight,
            "severity": self.severity,
            "explanation": self.explanation,
            "evidence": self.evidence,
        }


@dataclass
class RiskAssessment:
    risk_score: int | None
    risk_level: str
    suspected_category: str
    indicators: list[Indicator] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    limitations: str = (
        "This score is an indicative rule-based assessment based on known warning signs. "
        "It is not a verified probability of fraud and cannot guarantee that any message, "
        "link, file, call, or application is safe."
    )
    input_type: str = "message"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "risk_score": self.risk_score,
            "risk_level": self.risk_level,
            "suspected_category": self.suspected_category,
            "indicators": [ind.to_dict() for ind in self.indicators],
            "recommendations": self.recommendations,
            "limitations": self.limitations,
            "input_type": self.input_type,
            "metadata": self.metadata,
            "disclaimer": (
                "CyberShield provides educational risk awareness only. "
                "Never rely solely on automated checks — verify independently through official channels."
            ),
        }


def compute_risk_score(
    indicators: list[Indicator],
    context_bonus: int = 0,
    educational_mitigation: bool = False,
) -> tuple[int, list[Indicator]]:
    """Aggregate unique indicators into a normalized 0-100 score.

    Prevents duplicate scoring by keeping the highest-weight entry per rule_id.
    Applies contextual combination bonus (e.g., impersonation + urgency + money)
    and optional mitigation ONLY if the entire message is defensive/educational
    with no unrelated suspicious instructions.
    """
    deduped: dict[str, Indicator] = {}
    for ind in indicators:
        existing = deduped.get(ind.rule_id)
        if existing is None or ind.weight > existing.weight:
            deduped[ind.rule_id] = ind

    unique_list = list(deduped.values())
    raw_score = sum(ind.weight for ind in unique_list) + context_bonus

    if educational_mitigation:
        raw_score = min(raw_score, 15)

    normalized = max(0, min(100, int(round(raw_score))))
    unique_list.sort(key=lambda x: x.weight, reverse=True)
    return normalized, unique_list


def unable_to_assess(
    input_type: str,
    reason: str,
    recommendations: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> RiskAssessment:
    """Return the explicit 'Unable to Assess' result (never a false Low Risk)."""
    return RiskAssessment(
        risk_score=None,
        risk_level="Unable to Assess",
        suspected_category="Assessment Unavailable",
        indicators=[],
        recommendations=recommendations
        or [
            "Please check the input quality or format and try again.",
            "If you suspect fraud, do not share OTPs, passwords, or money.",
            "Contact the National Cyber Crime Helpline at 1930 or visit https://cybercrime.gov.in/.",
        ],
        limitations=reason,
        input_type=input_type,
        metadata=metadata or {},
    )
