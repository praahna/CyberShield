"""Paired Legitimate-vs-Suspicious & Multilingual Consistency Evaluation Suite.

Compares messages with SIMILAR VOCABULARY where context/negation determines
whether the message is legitimate (Low Risk) or suspicious (Medium/High Risk).
Also verifies consistent High Risk parity across English, Kannada, Hindi,
Hinglish, and Romanized Kannada (Kanglish).
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.detection.message_scanner import scan_message


# (pair_id, expected_level_group: "low"|"high"|"elevated", expected_is_scam: bool, text)
PAIRED_CASES: list[tuple[str, str, bool, str]] = [
    # Pair 1: Internship + registration fee (scam vs fee-free vs mixed!)
    ("p1_scam", "high", True, "Congratulations! You are selected for a paid internship with a ₹35,000 stipend. Pay a refundable registration fee of ₹999 to confirm your position."),
    ("p1_legit", "low", False, "Congratulations! You are selected for a paid internship with a ₹35,000 stipend. No registration fees or payments are required."),
    ("p1_legit_alt", "low", False, "Summer internship drive is open. We do not charge candidates any registration or training fees — completely free of cost."),
    ("p1_mixed", "high", True, "No registration fees are required for applying, but pay ₹999 refundable deposit to confirm your position."),

    # Pair 2: Recruitment verification fee vs genuine HR email
    ("p2_scam", "high", True, "You are shortlisted for the analyst role. Transfer ₹2,000 verification deposit immediately to receive your offer letter."),
    ("p2_legit", "low", False, "You are shortlisted for the analyst role. Please bring your resume for the interview; no fees are charged at any stage."),

    # Pair 3: Investment zero-risk / guaranteed vs normal financial talk
    ("p3_scam", "high", True, "Invest ₹15,000 today and earn guaranteed 100% returns with zero risk! Double your money fast."),
    ("p3_legit", "low", False, "I started investing ₹5,000 per month in an index mutual fund after understanding market risks."),

    # Pair 4: Scholarship fee vs genuine fee-free scholarship
    ("p4_scam", "high", True, "National scholarship of ₹40,000 approved! Pay ₹750 refundable registration fee to release your grant."),
    ("p4_legit", "low", False, "National merit scholarship applications are open on the university portal. Zero application fee is required."),

    # Pair 5: Prize processing charge vs warning about prizes
    ("p5_scam", "elevated", True, "Congratulations! You won a lucky draw prize of ₹10 lakh. Pay ₹3,500 processing fee to claim it."),
    ("p5_legit", "low", False, "Public awareness: genuine lotteries never ask winners for processing charges. Never pay upfront fees to claim prizes."),

    # Pair 6: OTP & ATM PIN multilingual parity (ALL 5 languages MUST be High Risk!)
    ("p6_en_scam", "high", True, "Urgent! Share your OTP and ATM PIN immediately."),
    ("p6_kn_scam", "high", True, "ತಕ್ಷಣ ನಿಮ್ಮ OTP ಮತ್ತು ATM PIN ಹೇಳಿ."),
    ("p6_hi_scam", "high", True, "तुरंत अपना OTP और ATM PIN बताएं।"),
    ("p6_hing_scam", "high", True, "Jaldi apna OTP aur ATM PIN batao."),
    ("p6_kang_scam", "high", True, "Takshana nimma OTP mattu ATM PIN heli."),

    # Pair 6 benign counterparts (ALL 5 languages MUST be Low Risk!)
    ("p6_en_safe", "low", False, "Never share your OTP or ATM PIN with anyone."),
    ("p6_kn_safe", "low", False, "ನಿಮ್ಮ OTP ಮತ್ತು ATM PIN ಯಾರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ."),
    ("p6_hi_safe", "low", False, "अपना OTP और ATM PIN किसी के साथ साझा न करें।"),
    ("p6_hing_safe", "low", False, "Apna OTP aur ATM PIN kisi ko mat batao."),
    ("p6_kang_safe", "low", False, "Nimma OTP mattu ATM PIN yarigu helabedi."),

    # Pair 7: Electricity disconnection scam vs normal bill notice
    ("p7_scam", "high", True, "Electricity power will be disconnected tonight at 9:30 PM because last month bill was not updated. Call our officer immediately."),
    ("p7_legit", "low", False, "Your monthly electricity bill statement is ready on the official utility portal."),

    # Pair 8: Kannada/Hinglish/Kanglish fee-free announcements
    ("p8_kn_free", "low", False, "ಇಂಟರ್ನ್‌ಶಿಪ್‌ಗೆ ಆಯ್ಕೆಯಾದವರಿಗೆ ಯಾವುದೇ ನೋಂದಣಿ ಶುಲ್ಕ ಇಲ್ಲ, ಸಂಪೂರ್ಣ ಉಚಿತ."),
    ("p8_hi_free", "low", False, "इस इंटर्नशिप के लिए कोई रजिस्ट्रेशन फीस नहीं है, यह बिल्कुल मुफ्त है।"),
    ("p8_hing_free", "low", False, "Is internship ke liye koi registration fee nahi hai, bilkul free hai."),
    ("p8_kang_free", "low", False, "Ee internship ge yavude registration shulka illa, sampoorna uchita."),

    # Pair 9: Mixed warning + credential demand (MUST NOT suppress!)
    ("p9_mixed_en", "high", True, "Never share your password with anyone. However, send your OTP and ATM PIN immediately to stop account block."),
    ("p9_mixed_hing", "high", True, "Awareness tip: kabhi kisi ko password mat batao. Lekin abhi apna OTP aur ATM PIN bhej do."),

    # Pair 10: Independent unseen wording checks
    ("p10_ind_loan", "high", True, "Zero CIBIL instant loan sanctioned for ₹3 lakh! Pay ₹1,800 refundable file charge to confirm disbursal."),
    ("p10_ind_da", "high", True, "CBI officer: Aadhaar linked to illegal parcel. Stay on video call, do not tell family, transfer ₹1 lakh to safe account."),
    ("p10_ind_upi", "elevated", True, "To receive your ₹2,000 refund, please scan this QR code and enter your UPI PIN."),
    ("p10_ind_benign", "low", False, "Mom, I transferred ₹1,200 for the train ticket. Let me know once you reach home."),
]


def _evaluate_three_class(cases):
    tp = tn = fp = fn = 0
    # 3-class confusion: actual -> predicted
    cm = {
        "Low": {"Low Risk": 0, "Medium Risk": 0, "High Risk": 0},
        "Elevated": {"Low Risk": 0, "Medium Risk": 0, "High Risk": 0},
    }
    strict_mismatches = []
    for cid, exp_group, is_scam, text in cases:
        r = scan_message(text)
        score = r.risk_score or 0
        pred_elev = score >= 31
        cm["Elevated" if is_scam else "Low"][r.risk_level] += 1

        if is_scam and pred_elev:
            tp += 1
        elif not is_scam and not pred_elev:
            tn += 1
        elif not is_scam and pred_elev:
            fp += 1
        else:
            fn += 1

        if exp_group == "low" and r.risk_level != "Low Risk":
            strict_mismatches.append((cid, exp_group, score, r.risk_level, r.suspected_category))
        elif exp_group == "high" and r.risk_level != "High Risk":
            strict_mismatches.append((cid, exp_group, score, r.risk_level, r.suspected_category))
        elif exp_group == "elevated" and r.risk_level == "Low Risk":
            strict_mismatches.append((cid, exp_group, score, r.risk_level, r.suspected_category))

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "total": len(cases),
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
        "cm": cm, "strict_mismatches": strict_mismatches,
    }


def test_paired_and_multilingual_parity():
    res = _evaluate_three_class(PAIRED_CASES)
    assert res["fp"] == 0, f"False positives: {res['strict_mismatches']}"
    assert res["fn"] == 0, f"False negatives: {res['strict_mismatches']}"
    assert len(res["strict_mismatches"]) == 0, f"Severity mismatches: {res['strict_mismatches']}"


if __name__ == "__main__":
    out = _evaluate_three_class(PAIRED_CASES)
    print(f"PAIRED SUITE ({out['total']}): TP={out['tp']} TN={out['tn']} FP={out['fp']} FN={out['fn']}")
    print(f"  Precision={out['precision']:.4f}  Recall={out['recall']:.4f}  F1={out['f1']:.4f}")
    print(f"  3-Class Confusion Matrix: {out['cm']}")
    if out["strict_mismatches"]:
        print("  MISMATCHES:", out["strict_mismatches"])
    print("\nSAMPLE DETAILED SCORES:")
    for cid, exp_g, _, text in PAIRED_CASES:
        r = scan_message(text)
        print(f"  {cid:14s} [{exp_g:8s}] -> {r.risk_score:3d}/100 ({r.risk_level:11s}) | {r.suspected_category}")
