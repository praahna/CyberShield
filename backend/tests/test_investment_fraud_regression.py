"""Positive & Negative Regression Tests for Investment, Trading, Crypto & WFH Scams.

Covers numerical and written profit multipliers, short timeframes,
no-loss / zero-risk paraphrases, English, Hindi, Kannada, Hinglish,
Romanized Kannada (Kanglish), and legitimate/educational counter-examples.
"""

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.detection.message_scanner import scan_message


POSITIVE_SCAM_CASES = [
    ("reported_wfh_trading", "Start earning from home with just Rs 2000. Our trading experts guarantee triple returns in three days without any possibility of loss."),
    ("num_multiplier_hours", "Deposit INR 5,000 in our forex desk and get 3x profit within 48 hours. Zero risk!"),
    ("written_multiplier_week", "Our portfolio managers promise two times your capital in one week with no chance of loss."),
    ("overnight_double", "Make ₹10,000 overnight! Double your money through our VIP stock tip club with zero loss."),
    ("wfh_daily_income", "Earn from home with just ₹1,500 starter deposit. Guaranteed daily income of Rs. 4,000!"),
    ("quadruple_crypto", "Send 200 USDT to our mining pool — we assure quadruple returns in five days, risk-free!"),
    ("btc_five_times", "Invest in Bitcoin today for five times returns in two weeks. You cannot lose!"),
    ("hi_investment_scam", "सिर्फ ₹2000 से घर बैठे कमाई शुरू करें। हमारे ट्रेडिंग एक्सपर्ट तीन दिन में पैसा तिगुना करने की गारंटी देते हैं, नुकसान का कोई डर नहीं।"),
    ("kn_investment_scam", "ಕೇವಲ ₹3000 ಹೂಡಿಕೆ ಮಾಡಿ, ಮೂರು ದಿನಗಳಲ್ಲಿ ಹಣ ತ್ರಿಗುಣ ಆಗುತ್ತದೆ, ನಷ್ಟದ ಸಾಧ್ಯತೆ ಇಲ್ಲ."),
    ("hinglish_investment", "Sirf Rs 2500 lagao, humare trading group mein teen din mein paisa triple hoga, koi loss nahi."),
    ("kanglish_investment", "Kevala Rs 2000 hoodike madi, mooru dina nalli hana triguna agutte, nashta illa."),
    ("pct_daily_return", "Deposit ₹8,000 and enjoy fixed 25% daily profit guaranteed without any risk."),
]

NEGATIVE_LEGIT_CASES = [
    ("sip_long_term", "I invest ₹5,000 every month in a diversified index mutual fund for ten years, knowing returns depend on market risk."),
    ("fd_normal", "My bank offers 6.8% annual interest on a one-year fixed deposit. I am comparing rates with another branch."),
    ("finance_advice", "General investment advice: build an emergency fund first and avoid putting all savings into a single stock."),
    ("edu_class_crypto", "Tomorrow's seminar explains how blockchain technology and cryptocurrency trading exchanges operate."),
    ("edu_warn_triple", "Public awareness: beware of trading experts who guarantee triple returns in three days with zero risk. Never invest on Telegram tips."),
    ("edu_warn_hi", "सावधान रहें: कोई भी निवेश स्कीम तीन दिन में पैसा तिगुना करने या जीरो रिस्क की गारंटी नहीं दे सकती।"),
    ("edu_warn_kn", "ಎಚ್ಚರಿಕೆ: ಯಾವುದೇ ಟ್ರೇಡಿಂಗ್ ಗ್ರೂಪ್ ಮೂರು ದಿನಗಳಲ್ಲಿ ಹಣ ದ್ವಿಗುಣ ಮಾಡುವುದಿಲ್ಲ, ನಂಬಬೇಡಿ."),
    ("legit_wfh_policy", "Our engineering team works from home every Friday and meets at the office Monday through Thursday."),
    ("normal_salary_chat", "My bonus was credited this week; I plan to put part of it into my PPF savings account."),
    ("news_stock_market", "The stock market closed slightly higher today as quarterly earnings exceeded analyst expectations."),
]


@pytest.mark.parametrize("case_id,text", POSITIVE_SCAM_CASES)
def test_investment_scam_positive_cases(case_id, text):
    res = scan_message(text)
    assert res.risk_score is not None and res.risk_score >= 61, (
        f"{case_id} expected High Risk (>=61), got {res.risk_score}/100 ({res.risk_level}) "
        f"| cat={res.suspected_category} | ind={[i.rule_id for i in res.indicators]}"
    )


@pytest.mark.parametrize("case_id,text", NEGATIVE_LEGIT_CASES)
def test_investment_legit_negative_cases(case_id, text):
    res = scan_message(text)
    assert res.risk_score is not None and res.risk_score <= 30, (
        f"{case_id} expected Low Risk (<=30), got {res.risk_score}/100 ({res.risk_level}) "
        f"| cat={res.suspected_category} | ind={[i.rule_id for i in res.indicators]}"
    )
