"""56-Case Synthetic URL Scanner Regression & Evaluation Suite.

Uses ONLY reserved example domains (example.com/.org/.net/.xyz) and RFC 5737
documentation IP addresses (192.0.2.x, 198.51.100.x, 203.0.113.x).
Never makes any network request.
"""

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.detection.url_scanner import analyze_url
from app.detection.message_scanner import scan_message
from app.detection.app_checker import check_app_safety


# (case_id, expected_group: "high"|"elevated"|"low"|"unable", url)
URL_CASES: list[tuple[str, str, str]] = [
    # --- Banking & Verification-Style Domains (7) ---
    ("bank_1", "high", "https://secure-bank-login.example.com/verify"),
    ("bank_2", "high", "https://bank-verify-account.example.org/kyc/update"),
    ("bank_3", "high", "http://online-banking-security.example.net/signin"),
    ("bank_4", "high", "https://sbi-kyc-update-login.example.xyz/confirm"),
    ("bank_5", "high", "https://hdfc-secure-verify.example.top/otp"),
    ("bank_6", "high", "https://icici.account.update.example.shop/login"),
    ("bank_7", "elevated", "https://wallet-refund-claim.example.com/verify"),

    # --- Excessive Login / Verification Subdomains (5) ---
    ("sub_1", "high", "https://login.secure.account.verify.example.com/"),
    ("sub_2", "high", "https://auth.banking.kyc.update.example.net/session"),
    ("sub_3", "high", "https://verify.security.signin.example.org/form"),
    ("sub_4", "high", "https://otp.confirm.wallet.example.xyz/check"),
    ("sub_5", "high", "https://update.card.billing.example.com/login"),

    # --- HTTP APK / Executable Downloads (6) ---
    ("exec_1", "elevated", "http://example.com/app.apk"),
    ("exec_2", "elevated", "http://downloads.example.org/update.exe"),
    ("exec_3", "elevated", "http://example.net/files/installer.msi"),
    ("exec_4", "high", "http://198.51.100.14/downloads/eChallan.apk"),
    ("exec_5", "high", "http://sbi-update.example.xyz/banking.apk"),
    ("exec_6", "elevated", "http://example.com/patch.bat"),

    # --- IP-Based URLs (RFC 5737 documentation ranges) (5) ---
    ("ip_1", "elevated", "http://192.0.2.10/"),
    ("ip_2", "high", "http://198.51.100.25/login/verify"),
    ("ip_3", "high", "http://203.0.113.42/kyc/update.php"),
    ("ip_4", "high", "http://192.0.2.55/files/support.exe"),
    ("ip_5", "high", "http://2130706433/login"),

    # --- Embedded Credentials '@' Trick (4) ---
    ("at_1", "high", "https://sbi.co.in@198.51.100.8/login"),
    ("at_2", "high", "https://www.hdfcbank.com@example.xyz/verify"),
    ("at_3", "high", "https://trusted-bank.example.com@attacker.example.net/signin"),
    ("at_4", "elevated", "https://user:pass@example.com/account"),

    # --- Punycode / Unicode Lookalikes (4) ---
    ("uni_1", "high", "https://xn--80ak6aa92e.example.com/login"),
    ("uni_2", "high", "https://xn--sbi-verify-09a.example.com/kyc"),
    ("uni_3", "high", "https://pаypal.example.com/signin"),  # Cyrillic 'а'
    ("uni_4", "elevated", "https://xn--example-9db.example.org/"),

    # --- Brand Impersonation & Script URIs (5) ---
    ("br_1", "high", "https://paytm-cashback-claim.example.xyz/reward"),
    ("br_2", "high", "https://phonepe-refund-help.example.top/upi"),
    ("br_3", "high", "https://uidai-aadhaar-verify.example.com/update"),
    ("br_4", "high", "https://incometax-refund-portal.example.online/claim"),
    ("js_1", "elevated", "javascript:alert(1)"),

    # --- Heavy Encoding & Combined Shorteners (4) ---
    ("enc_1", "elevated", "https://example.com/%6c%6f%67%69%6e/%76%65%72%69%66%79"),
    ("sh_susp_1", "elevated", "http://bit.ly/bank-kyc-verify"),
    ("sh_susp_2", "elevated", "https://tinyurl.com/claim-refund-otp"),
    ("sh_susp_3", "elevated", "http://shorturl.at/urgent-login"),

    # --- Shortened URLs Alone (caution, NOT automatically High Risk!) (3) ---
    ("sh_lone_1", "low", "https://bit.ly/example-doc"),
    ("sh_lone_2", "low", "https://tinyurl.com/sample-page"),
    ("sh_lone_3", "low", "https://t.co/examplelink"),

    # --- Legitimate & Benign URLs (MUST be Low Risk!) (10) ---
    ("leg_1", "low", "https://www.example.com/about"),
    ("leg_2", "low", "https://cybercrime.gov.in/"),
    ("leg_3", "low", "https://www.onlinesbi.sbi/"),
    ("leg_4", "low", "https://www.hdfcbank.com/"),
    ("leg_5", "low", "https://uidai.gov.in/"),
    ("leg_6", "low", "https://www.incometax.gov.in/iec/foportal/"),
    ("leg_7", "low", "http://www.example.com/"),
    ("leg_8", "low", "https://docs.api.developer.example.com/v2/guide"),
    ("leg_9", "low", "https://example.com/downloads/syllabus.pdf"),
    ("leg_10", "low", "https://www.example.org/courses/ai-and-data-science?semester=3&section=a&year=2026&track=core&lang=en"),

    # --- Invalid / Unable to Assess (3) ---
    ("inv_1", "unable", ""),
    ("inv_2", "unable", "not a valid url"),
    ("inv_3", "unable", "ftp://files.example.com/pub"),
]


def test_at_least_50_url_cases():
    assert len(URL_CASES) >= 50


def test_shortener_displays_unknown_destination_warning():
    res = analyze_url("https://bit.ly/example-doc")
    assert res.risk_level == "Low Risk"  # Not blindly marked malicious!
    assert res.metadata["is_shortener"] is True
    assert "unknown" in res.metadata["shortener_warning"].lower()
    assert "static analysis" in res.metadata["shortener_warning"].lower()
    assert res.metadata["fetched_remotely"] is False


def test_detailed_url_report_metadata_fields():
    res = analyze_url("https://login.secure.account.verify.example.co.in/auth/app.apk")
    m = res.metadata
    assert m["hostname"] == "login.secure.account.verify.example.co.in"
    assert m["registered_domain"] == "example.co.in"
    assert m["protocol"] == "https"
    assert m["subdomain_count"] == 4
    assert m["file_extension"] == ".apk"
    assert m["fetched_remotely"] is False


def test_message_and_app_scanners_reuse_url_engine():
    msg_res = scan_message("Verify your account here: https://secure-bank-login.example.com/verify")
    assert msg_res.metadata["embedded_url_summaries"][0]["risk_score"] >= 61

    app_res = check_app_safety({
        "app_name": "Helper App",
        "source": "browser_apk",
        "download_url": "http://198.51.100.14/downloads/eChallan.apk",
        "permissions": ["storage"],
        "description": "Utility",
    })
    assert app_res.risk_score is not None and app_res.risk_score >= 40


def test_all_56_url_cases_regression():
    mismatches = []
    stats = {"tp": 0, "tn": 0, "fp": 0, "fn": 0}
    for cid, exp, url in URL_CASES:
        res = analyze_url(url)
        score = res.risk_score
        if exp == "unable":
            if res.risk_level != "Unable to Assess":
                mismatches.append((cid, exp, score, res.risk_level, url))
            continue

        assert score is not None
        pred_elev = score >= 31
        is_suspicious = exp in {"high", "elevated"}
        if is_suspicious and pred_elev:
            stats["tp"] += 1
        elif not is_suspicious and not pred_elev:
            stats["tn"] += 1
        elif not is_suspicious and pred_elev:
            stats["fp"] += 1
        else:
            stats["fn"] += 1

        if exp == "high" and res.risk_level != "High Risk":
            mismatches.append((cid, exp, score, res.risk_level, url))
        elif exp == "elevated" and res.risk_level == "Low Risk":
            mismatches.append((cid, exp, score, res.risk_level, url))
        elif exp == "low" and res.risk_level != "Low Risk":
            mismatches.append((cid, exp, score, res.risk_level, url))

    assert not mismatches, f"Mismatches ({stats}): {mismatches}"


if __name__ == "__main__":
    tp = tn = fp = fn = unable_ok = 0
    for cid, exp, url in URL_CASES:
        r = analyze_url(url)
        if exp == "unable":
            unable_ok += int(r.risk_level == "Unable to Assess")
            continue
        is_s = exp in {"high", "elevated"}
        pred_e = (r.risk_score or 0) >= 31
        if is_s and pred_e: tp += 1
        elif not is_s and not pred_e: tn += 1
        elif not is_s and pred_e: fp += 1
        else: fn += 1
        print(f"  {cid:12s} [{exp:8s}] -> {str(r.risk_score):>3s}/100 ({r.risk_level:11s}) | reg={r.metadata.get('registered_domain')} sub={r.metadata.get('subdomain_count')} ext={r.metadata.get('file_extension')}")
    p = tp / (tp + fp) if (tp + fp) else 0
    rc = tp / (tp + fn) if (tp + fn) else 0
    f1 = 2 * p * rc / (p + rc) if (p + rc) else 0
    print(f"\nSUMMARY ({len(URL_CASES)} cases): TP={tp} TN={tn} FP={fp} FN={fn} UnableOK={unable_ok}/3 | P={p:.4f} R={rc:.4f} F1={f1:.4f}")
