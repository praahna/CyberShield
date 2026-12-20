"""Static URL Scanner v2 for CyberShield.

SAFETY GUARANTEE:
This module ONLY parses and inspects the submitted URL string statically.
It NEVER visits, fetches, pings, redirects to, resolves DNS for, or opens
any submitted URL.
"""

import ipaddress
import re
from urllib.parse import urlparse, unquote
from app.detection.risk_engine import (
    Indicator,
    RiskAssessment,
    classify_risk,
    compute_risk_score,
    unable_to_assess,
)
from app.utils.validators import normalize_text

URL_SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly",
    "shorturl.at", "rb.gy", "cutt.ly", "tiny.cc", "rebrand.ly", "s.id",
    "shorte.st", "bc.vc", "bit.do", "v.gd", "lnkd.in", "db.tt", "qr.ae",
    "ity.im", "q.gs", "po.st", "cli.re", "soo.gd", "tiny.pl",
}

EXECUTABLE_EXTENSIONS = {
    ".apk", ".exe", ".msi", ".bat", ".cmd", ".scr", ".ps1", ".vbs",
    ".js", ".jar", ".dmg", ".pkg", ".deb", ".sh", ".hta",
}

ARCHIVE_SUSPICIOUS_EXTENSIONS = {
    ".zip", ".rar", ".7z", ".iso", ".img", ".tar", ".gz",
}

# Common multi-part public suffixes for accurate registered-domain extraction (no external PSL fetch)
MULTI_PART_TLDS = {
    "co.in", "gov.in", "nic.in", "ac.in", "edu.in", "org.in", "net.in", "res.in",
    "co.uk", "org.uk", "gov.uk", "ac.uk", "me.uk",
    "com.au", "net.au", "org.au", "gov.au", "edu.au",
    "co.nz", "co.za", "co.jp", "com.br", "com.sg", "com.my", "com.cn",
}

RISKY_TLDS = {
    ".xyz", ".top", ".buzz", ".click", ".gq", ".tk", ".ml", ".cf", ".ga",
    ".icu", ".club", ".online", ".site", ".shop", ".vip", ".loan", ".win",
    ".work", ".support", ".info", ".cc", ".rest", ".zip", ".mov", ".cfd",
    ".sbs", ".cam", ".beauty", ".quest",
}

BRAND_KEYWORDS = (
    "sbi", "hdfc", "icici", "axisbank", "kotak", "pnb", "canara", "bob",
    "paytm", "phonepe", "gpay", "googlepay", "bhim", "upi",
    "amazon", "flipkart", "meesho", "netflix", "whatsapp", "telegram",
    "instagram", "facebook", "google", "microsoft", "apple", "paypal",
    "incometax", "epfo", "uidai", "aadhaar", "digilocker", "irctc",
    "indiapost", "fedex", "dhl", "bluedart", "cybercrime", "parivahan",
    "bescom", "msedcl",
)

OFFICIAL_DOMAINS: dict[str, tuple[str, ...]] = {
    "sbi": ("sbi.co.in", "onlinesbi.sbi"),
    "hdfc": ("hdfcbank.com",),
    "icici": ("icicibank.com",),
    "axisbank": ("axisbank.com",),
    "kotak": ("kotak.com",),
    "pnb": ("pnbindia.in",),
    "canara": ("canarabank.com",),
    "paytm": ("paytm.com",),
    "phonepe": ("phonepe.com",),
    "amazon": ("amazon.in", "amazon.com"),
    "flipkart": ("flipkart.com",),
    "google": ("google.com", "google.co.in"),
    "microsoft": ("microsoft.com", "live.com", "office.com"),
    "apple": ("apple.com", "icloud.com"),
    "whatsapp": ("whatsapp.com", "wa.me"),
    "incometax": ("incometax.gov.in",),
    "uidai": ("uidai.gov.in",),
    "aadhaar": ("uidai.gov.in",),
    "digilocker": ("digilocker.gov.in",),
    "epfo": ("epfindia.gov.in",),
    "irctc": ("irctc.co.in",),
    "indiapost": ("indiapost.gov.in",),
    "cybercrime": ("cybercrime.gov.in",),
    "parivahan": ("parivahan.gov.in",),
    "fedex": ("fedex.com",),
    "dhl": ("dhl.com",),
}

# Generic sensitive / impersonation terms frequently used inside fake hostnames & subdomains
HOST_SECURITY_TERMS = (
    "login", "signin", "sign-in", "verify", "verification", "verified",
    "secure", "security", "kyc", "ekyc", "update", "account", "banking",
    "netbanking", "ebanking", "bank", "auth", "authenticate", "wallet",
    "password", "passwd", "otp", "pin", "unlock", "suspend", "suspended",
    "blocked", "reactivate", "confirm", "refund", "claim", "reward",
    "challan", "customs", "parcel", "billing", "support-desk", "helpline",
    "recovery", "alert",
)

# Terms used inside URL paths / query strings
SUSPICIOUS_PATH_WORDS = (
    "login", "signin", "sign-in", "verify", "verification", "kyc", "ekyc",
    "update", "secure", "security", "password", "otp", "refund", "claim",
    "reward", "wallet", "unlock", "suspend", "suspended", "blocked",
    "challan", "customs", "parcel", "confirm", "reactivate", "auth",
    "banking", "netbanking", "card", "cvv", "pin", "bonus", "prize",
    "lottery", "invoice", "payment",
)

SHORTENER_WARNING_MSG = (
    "The final destination behind this shortened URL is unknown and cannot be "
    "verified through static analysis. Do not open unexpected shortened links."
)


def _is_official(hostname: str, brand: str) -> bool:
    officials = OFFICIAL_DOMAINS.get(brand, ())
    return any(hostname == d or hostname.endswith("." + d) for d in officials)


def _is_ip_host(hostname: str) -> bool:
    cleaned = hostname.strip("[]")
    try:
        ipaddress.ip_address(cleaned)
        return True
    except ValueError:
        # Also detect obfuscated decimal/hex IPs (e.g., http://2130706433 or 0x7f000001)
        if re.fullmatch(r"0x[0-9a-fA-F]+", cleaned) or re.fullmatch(r"\d{8,10}", cleaned):
            return True
        return False


def _extract_registered_domain_and_subdomains(hostname: str) -> tuple[str | None, list[str]]:
    """Identify the registered domain and subdomain labels using common public suffixes."""
    if _is_ip_host(hostname):
        return None, []
    labels = [l for l in hostname.split(".") if l]
    if len(labels) < 2:
        return hostname, []
    last_two = ".".join(labels[-2:])
    if last_two in MULTI_PART_TLDS and len(labels) >= 3:
        reg_domain = ".".join(labels[-3:])
        subdomains = labels[:-3]
    else:
        reg_domain = last_two
        subdomains = labels[:-2]
    return reg_domain, subdomains


def _extract_file_extension(path: str) -> str | None:
    """Extract trailing file extension from URL path if present."""
    clean_path = (path or "").split(";", 1)[0].strip()
    if not clean_path or clean_path.endswith("/"):
        return None
    last_seg = clean_path.rsplit("/", 1)[-1]
    if "." not in last_seg or last_seg.startswith("."):
        return None
    ext = "." + last_seg.rsplit(".", 1)[-1].lower()
    if re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
        return ext
    return None


def _tokenize_host_terms(text: str) -> list[str]:
    """Find distinct security/banking terms inside hostname/subdomain labels."""
    # Split on dots, hyphens, underscores, and word boundaries
    parts = [p for p in re.split(r"[\.\-_]+", text.lower()) if p]
    hits: list[str] = []
    seen: set[str] = set()
    for term in HOST_SECURITY_TERMS:
        if term in seen:
            continue
        if "-" in term:
            if term in text.lower():
                hits.append(term)
                seen.add(term)
        elif any(p == term or (len(term) >= 4 and term in p) for p in parts):
            hits.append(term)
            seen.add(term)
    return hits


def analyze_url(raw_url: str | None) -> RiskAssessment:
    """Perform static security inspection on a URL string without fetching it."""
    if not raw_url or not isinstance(raw_url, str):
        return unable_to_assess("url", "Please provide a URL to analyze.")

    cleaned = normalize_text(raw_url)
    if not cleaned:
        return unable_to_assess("url", "URL input is empty.")

    if len(cleaned) > 2048:
        return unable_to_assess("url", "URL exceeds maximum supported length (2048 characters).")

    lower_raw = cleaned.lower()
    if lower_raw.startswith(("javascript:", "data:", "vbscript:")):
        indicators = [
            Indicator(
                rule_id="embedded_suspicious_url",
                title="Executable / Data URI Scheme",
                weight=50,
                severity="high",
                explanation="This link uses a script or data scheme rather than a normal web address and can execute malicious code if opened.",
                evidence=lower_raw.split(":", 1)[0] + ":",
            )
        ]
        score, deduped = compute_risk_score(indicators)
        return RiskAssessment(
            risk_score=score,
            risk_level=classify_risk(score),
            suspected_category="Suspicious Link / Script URI",
            indicators=deduped,
            recommendations=[
                "Do not click or paste this URI into your browser address bar.",
                "Delete the message containing this link.",
            ],
            input_type="url",
            metadata={
                "protocol": lower_raw.split(":", 1)[0],
                "hostname": "(none)",
                "registered_domain": None,
                "subdomain_count": 0,
                "file_extension": None,
                "is_shortener": False,
                "shortener_warning": None,
                "uses_https": False,
                "has_query": False,
                "url_length": len(cleaned),
                "fetched_remotely": False,
            },
        )

    if " " in cleaned:
        return unable_to_assess("url", "The input contains spaces and does not look like a valid URL.")

    has_explicit_scheme = bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", cleaned))
    candidate = cleaned if has_explicit_scheme else f"http://{cleaned}"

    try:
        parsed = urlparse(candidate)
    except ValueError:
        return unable_to_assess("url", "The submitted text could not be parsed as a valid URL.")

    protocol = parsed.scheme.lower() if has_explicit_scheme else "not specified"
    hostname = (parsed.hostname or "").lower().rstrip(".")

    if not hostname or ("." not in hostname and not _is_ip_host(hostname)):
        return unable_to_assess(
            "url",
            "Could not extract a valid domain name or IP address from this input.",
        )

    if protocol not in {"http", "https", "not specified"}:
        return unable_to_assess(
            "url",
            f"Unsupported URL scheme '{protocol}'. CyberShield statically inspects http/https links.",
        )

    is_ip = _is_ip_host(hostname)
    reg_domain, subdomains = _extract_registered_domain_and_subdomains(hostname)
    subdomain_count = len(subdomains)
    subdomain_str = ".".join(subdomains)
    file_ext = _extract_file_extension(parsed.path)
    is_shortener = hostname in URL_SHORTENERS or (reg_domain in URL_SHORTENERS if reg_domain else False)

    indicators: list[Indicator] = []
    path_and_query = f"{parsed.path or ''}?{parsed.query or ''}".strip("?")
    decoded_full = unquote(cleaned)
    decoded_pq = (
        decoded_full.split(hostname, 1)[-1].lower()
        if hostname in decoded_full.lower()
        else unquote(path_and_query).lower()
    )

    # 1. Embedded credentials (@ trick)
    if parsed.username or parsed.password or "@" in (parsed.netloc or ""):
        indicators.append(
            Indicator(
                rule_id="embedded_credentials_url",
                title="Embedded Credentials / '@' Trick",
                weight=32,
                severity="high",
                explanation=(
                    "URLs containing '@' can disguise the true destination after the '@' symbol "
                    "to make a malicious site appear like a trusted brand."
                ),
                evidence=f"Authority contains '@' (real host: {hostname})",
            )
        )

    # 2. IP address used as hostname
    if is_ip:
        indicators.append(
            Indicator(
                rule_id="ip_hostname",
                title="IP Address Used as Hostname",
                weight=30,
                severity="high",
                explanation=(
                    "Legitimate banks, shopping sites, and government portals rarely send public "
                    "links using raw IP addresses instead of verified domain names."
                ),
                evidence=hostname,
            )
        )

    # 3. Punycode / Unicode lookalikes
    has_non_ascii = any(ord(ch) > 127 for ch in hostname)
    if "xn--" in hostname or has_non_ascii:
        indicators.append(
            Indicator(
                rule_id="punycode_lookalike",
                title="Punycode or Unicode Lookalike Domain",
                weight=32,
                severity="high",
                explanation=(
                    "Internationalized lookalike characters (homographs) visually imitate trusted "
                    "websites while actually pointing to a completely different domain."
                ),
                evidence=hostname,
            )
        )

    # 4. URL Shortener (informational/caution — NOT automatically marked High Risk!)
    if is_shortener:
        indicators.append(
            Indicator(
                rule_id="url_shortener",
                title="Shortened URL (Final Destination Unknown)",
                weight=18,
                severity="medium",
                explanation=SHORTENER_WARNING_MSG,
                evidence=hostname,
            )
        )

    # 5. Excessive subdomains
    if subdomain_count >= 2 and not is_ip:
        # e.g., a.b.example.com has 2 subdomains; a.b.c.example.com has 3
        weight = 20 if subdomain_count >= 3 else 12
        indicators.append(
            Indicator(
                rule_id="excessive_subdomains",
                title=f"Excessive Subdomains ({subdomain_count})",
                weight=weight,
                severity="high" if subdomain_count >= 3 else "medium",
                explanation=(
                    "Attackers chain multiple subdomains (such as 'login.secure.bank.example.com') "
                    "to push misleading words to the front and distract users from the real registered domain."
                ),
                evidence=f"{subdomain_count} subdomains before '{reg_domain}'",
            )
        )

    # 6. Unusually long URL (supporting indicator only)
    if len(cleaned) >= 100:
        indicators.append(
            Indicator(
                rule_id="unusually_long_url",
                title="Unusually Long URL",
                weight=10,
                severity="low",
                explanation="Very long URLs can conceal suspicious parameters or redirect tokens past the visible address bar edge.",
                evidence=f"{len(cleaned)} characters",
            )
        )

    # 7. Suspicious encoded characters
    pct_count = len(re.findall(r"%[0-9a-fA-F]{2}", cleaned))
    if pct_count >= 3 or "%00" in cleaned.lower():
        indicators.append(
            Indicator(
                rule_id="suspicious_encoded_chars",
                title="Heavy URL Encoding / Obfuscation",
                weight=14,
                severity="medium",
                explanation="Repeated percent-encoded characters can be used to obscure phishing keywords or evade basic filters.",
                evidence=f"{pct_count} encoded sequences",
            )
        )

    # 8. Direct file download extensions (APK / executable / archive)
    is_executable = bool(file_ext and file_ext in EXECUTABLE_EXTENSIONS)
    is_archive = bool(file_ext and file_ext in ARCHIVE_SUSPICIOUS_EXTENSIONS)
    if is_executable:
        indicators.append(
            Indicator(
                rule_id="suspicious_download_ext",
                title=f"Direct Download of Executable File ({file_ext})",
                weight=26,
                severity="high",
                explanation=(
                    f"Links pointing directly to '{file_ext}' files can install malicious software, "
                    "spyware, or banking trojans if opened."
                ),
                evidence=file_ext,
            )
        )
    elif is_archive:
        indicators.append(
            Indicator(
                rule_id="suspicious_download_ext",
                title=f"Direct Download of Archive File ({file_ext})",
                weight=14,
                severity="medium",
                explanation=f"Unexpected '{file_ext}' downloads can conceal executable malware inside compressed files.",
                evidence=file_ext,
            )
        )

    # 9. Missing HTTPS (supporting indicator only — never high risk alone!)
    if protocol == "http":
        indicators.append(
            Indicator(
                rule_id="missing_https",
                title="Missing HTTPS Encryption",
                weight=8,
                severity="low",
                explanation=(
                    "HTTP connections are unencrypted. Note that HTTPS alone does NOT prove a site "
                    "is trustworthy — many phishing websites also use HTTPS."
                ),
                evidence="http://",
            )
        )

    # 10. Risky / frequently abused TLD
    matched_tld = None
    for tld in RISKY_TLDS:
        if hostname.endswith(tld):
            matched_tld = tld
            indicators.append(
                Indicator(
                    rule_id="suspicious_domain_structure",
                    title=f"High-Risk Top-Level Domain ({tld})",
                    weight=16,
                    severity="medium",
                    explanation=(
                        f"Domains ending in '{tld}' are inexpensive and frequently abused in temporary "
                        "phishing campaigns. Official Indian government sites use .gov.in or .nic.in."
                    ),
                    evidence=tld,
                )
            )
            break

    # 11. Brand / Government Impersonation
    matched_brands = []
    compact_host = re.sub(r"[-_.]", "", hostname)
    for brand in BRAND_KEYWORDS:
        if brand in hostname or brand in compact_host:
            if not _is_official(hostname, brand):
                matched_brands.append(brand)
    if matched_brands:
        indicators.append(
            Indicator(
                rule_id="brand_impersonation",
                title="Possible Brand or Government Impersonation",
                weight=26,
                severity="high",
                explanation=(
                    f"The domain references well-known name(s) ({', '.join(matched_brands[:3])}) "
                    "but does not match their recognized official domain."
                ),
                evidence=f"host '{hostname}' (official domain mismatch)",
            )
        )

    # 12. Misleading hostname / subdomain security & banking terminology
    host_terms = _tokenize_host_terms(hostname) if not is_ip else []
    subdomain_terms = _tokenize_host_terms(subdomain_str) if subdomain_str else []
    if len(host_terms) >= 2:
        indicators.append(
            Indicator(
                rule_id="misleading_domain_terms",
                title="Misleading Banking / Verification Terminology in Domain",
                weight=26 if len(host_terms) >= 3 else 20,
                severity="high" if len(host_terms) >= 3 else "medium",
                explanation=(
                    f"The domain name/subdomains combine multiple sensitive terms ({', '.join(host_terms[:4])}) "
                    f"on '{reg_domain}'. Phishing sites embed words like 'bank', 'secure', 'login', or 'verify' "
                    "to look official."
                ),
                evidence=", ".join(host_terms[:4]),
            )
        )
    elif len(host_terms) == 1 and (reg_domain and host_terms[0] in subdomain_str):
        # Single sensitive word inside subdomain (e.g. login.example.com is normal alone unless combined!)
        indicators.append(
            Indicator(
                rule_id="host_sensitive_term",
                title="Sensitive Account Term in Subdomain",
                weight=10,
                severity="low",
                explanation=(
                    f"The subdomain includes '{host_terms[0]}'. Alone this can be legitimate, "
                    "so verify the registered domain carefully before signing in."
                ),
                evidence=f"subdomain '{subdomain_str}'",
            )
        )

    # 13. Hyphenated misleading domain structure
    if not is_ip and hostname.count("-") >= 2:
        indicators.append(
            Indicator(
                rule_id="hyphenated_domain_structure",
                title="Heavily Hyphenated Domain Structure",
                weight=14 if hostname.count("-") >= 3 else 8,
                severity="medium" if hostname.count("-") >= 3 else "low",
                explanation="Legitimate banks and services rarely rely on multiple hyphens inside their primary domain name.",
                evidence=hostname,
            )
        )

    # 14. Suspicious login / verification path & query keywords
    path_hits = [
        w for w in SUSPICIOUS_PATH_WORDS
        if re.search(rf"(?:^|[/\-_?&=]){re.escape(w)}(?:$|[/\-_?&=])", decoded_pq)
    ]
    if path_hits:
        indicators.append(
            Indicator(
                rule_id="suspicious_path_keywords",
                title="Sensitive Action Keywords in Link Path",
                weight=14 if len(path_hits) >= 2 else 10,
                severity="medium" if len(path_hits) >= 2 else "low",
                explanation=(
                    f"The link path/query contains account-action words ({', '.join(path_hits[:4])}). "
                    "Always open official apps or bookmarked sites instead of clicking received links."
                ),
                evidence=", ".join(path_hits[:4]),
            )
        )

    # ------------------------------------------------------------------
    # Contextual Multi-Indicator Risk Combinations (no duplicate IDs!)
    # ------------------------------------------------------------------
    rule_ids = {ind.rule_id for ind in indicators}
    combo_notes: list[str] = []

    def _add_combo(rule_id: str, title: str, weight: int, severity: str, explanation: str, evidence: str):
        indicators.append(
            Indicator(
                rule_id=rule_id,
                title=title,
                weight=weight,
                severity=severity,
                explanation=explanation,
                evidence=evidence,
            )
        )
        rule_ids.add(rule_id)
        combo_notes.append(rule_id)

    # Combination A: Unencrypted HTTP + Direct executable/APK download
    if protocol == "http" and is_executable:
        _add_combo(
            "ctx_url_http_exec",
            "Insecure HTTP Combined with Executable Download",
            16,
            "high",
            (
                f"Downloading an executable file ({file_ext}) over unencrypted HTTP exposes users "
                "to tampered malware and unauthorized sideloading."
            ),
            f"http:// + {file_ext}",
        )

    # Combination B: Brand impersonation + login/verification path or misleading terms
    if "brand_impersonation" in rule_ids and (
        "suspicious_path_keywords" in rule_ids
        or "misleading_domain_terms" in rule_ids
        or "suspicious_domain_structure" in rule_ids
    ):
        _add_combo(
            "ctx_url_brand_phish",
            "Brand Impersonation Combined with Verification / Domain Red Flags",
            18,
            "high",
            "Pairing a fake brand reference with verification/login keywords or a risky TLD strongly indicates credential phishing.",
            f"brand mismatch on '{reg_domain}' + phishing indicators",
        )

    # Combination C: Misleading banking/verification domain terms + login/verify path
    if "misleading_domain_terms" in rule_ids and "suspicious_path_keywords" in rule_ids:
        _add_combo(
            "ctx_url_verify_domain_path",
            "Deceptive Verification Domain Combined with Sensitive Path",
            18,
            "high",
            "Combining banking/security terminology in the domain name with login/verify terms in the path is a classic phishing URL pattern.",
            f"domain terms ({', '.join(host_terms[:3])}) + path ({', '.join(path_hits[:3])})",
        )

    # Combination D: Excessive subdomains + login/security terms inside subdomains
    if subdomain_count >= 2 and subdomain_terms and (len(subdomain_terms) >= 2 or "suspicious_path_keywords" in rule_ids):
        _add_combo(
            "ctx_url_subdomain_spoof",
            "Excessive Subdomains Used for Login / Verification Spoofing",
            18,
            "high",
            (
                "Chaining multiple login/security/verification subdomains ahead of an unrelated "
                f"registered domain ('{reg_domain}') is commonly used to mimic trusted portals."
            ),
            f"subdomains: {subdomain_str}",
        )

    # Combination E: IP host + executable download OR sensitive path
    if is_ip and (is_executable or "suspicious_path_keywords" in rule_ids):
        _add_combo(
            "ctx_url_ip_danger",
            "Raw IP Address Combined with Executable Download or Login Path",
            18,
            "high",
            "Serving login pages or executable files directly from a numeric IP address bypasses normal domain trust checks.",
            f"IP '{hostname}' + {'download ' + str(file_ext) if is_executable else 'sensitive path'}",
        )

    # Combination F: Embedded '@' credentials + brand or security keywords (either host or spoofed username!)
    username_lower = (parsed.username or "").lower()
    spoofed_user_terms = _tokenize_host_terms(username_lower) if username_lower else []
    if "embedded_credentials_url" in rule_ids and (
        "brand_impersonation" in rule_ids
        or "suspicious_path_keywords" in rule_ids
        or "misleading_domain_terms" in rule_ids
        or spoofed_user_terms
        or is_ip
    ):
        _add_combo(
            "ctx_url_at_spoof",
            "Credential '@' Trick Combined with Spoofed Destination",
            20,
            "high",
            "Embedding fake trusted text before '@' alongside phishing keywords or an IP host is a deliberate deception technique.",
            f"actual destination host: {hostname}",
        )

    # Combination G: Punycode/Unicode lookalike + sensitive path or domain terms
    if "punycode_lookalike" in rule_ids and (
        "suspicious_path_keywords" in rule_ids
        or "misleading_domain_terms" in rule_ids
        or "brand_impersonation" in rule_ids
    ):
        _add_combo(
            "ctx_url_homograph_phish",
            "Lookalike Domain Combined with Credential / Verification Terms",
            20,
            "high",
            "Homograph/Punycode domains paired with verification or login paths are strongly indicative of impersonation phishing.",
            hostname,
        )

    # Combination H: Heavy percent-encoding hiding sensitive phishing keywords
    if "suspicious_encoded_chars" in rule_ids and "suspicious_path_keywords" in rule_ids:
        _add_combo(
            "ctx_url_encoded_phish",
            "Obfuscated Encoding Hiding Sensitive Action Keywords",
            14,
            "medium",
            "Using repeated percent-encoding to hide words like 'login', 'verify', or 'kyc' is a common evasion technique.",
            ", ".join(path_hits[:4]),
        )

    # Combination I: Shortened URL + suspicious slug keywords or HTTP
    if is_shortener and ("suspicious_path_keywords" in rule_ids or protocol == "http"):
        _add_combo(
            "ctx_url_shortener_suspicious",
            "Shortened URL Combined with Suspicious Path / Unencrypted Protocol",
            12,
            "medium",
            "The hidden destination of a shortened URL combined with insecure HTTP or action words (login/verify/kyc) warrants extra caution.",
            hostname,
        )

    score, deduped = compute_risk_score(indicators)
    level = classify_risk(score)

    if "brand_impersonation" in rule_ids or "ctx_url_brand_phish" in rule_ids:
        category = "Possible Brand Impersonation URL"
    elif "ctx_url_http_exec" in rule_ids or is_executable:
        category = "Suspicious File Download Link"
    elif "punycode_lookalike" in rule_ids:
        category = "Lookalike / Homograph Domain"
    elif "embedded_credentials_url" in rule_ids:
        category = "Misleading Credential-Trick URL"
    elif "ctx_url_subdomain_spoof" in rule_ids or "ctx_url_verify_domain_path" in rule_ids:
        category = "Deceptive Login / Verification URL"
    elif is_shortener:
        category = "Shortened URL (Destination Unknown)"
    elif score >= 61:
        category = "High-Risk Phishing URL Indicators"
    elif score >= 31:
        category = "Suspicious URL Structure"
    else:
        category = "Minimal Static Warning Signs"

    recommendations = [
        "Do NOT open unexpected links received via SMS, WhatsApp, email, or social media.",
        "Open your bank's or service provider's official app or type the verified domain directly.",
        "Remember: HTTPS (the padlock icon) only encrypts traffic — it does NOT guarantee a website is genuine.",
    ]
    if is_shortener:
        recommendations.insert(
            0,
            "The final destination of this shortened URL is unknown and cannot be verified statically. Avoid clicking unless you completely trust the sender.",
        )
    if is_executable:
        recommendations.insert(
            0,
            f"Do NOT download or install '{file_ext}' files from untrusted links. Use official app stores only.",
        )
    if score >= 31:
        recommendations.append(
            "Do not enter OTPs, passwords, UPI PINs, or card details on pages reached via unfamiliar links."
        )
    if score >= 61:
        recommendations.append(
            "Report suspected cyber fraud at https://cybercrime.gov.in/ or call 1930 in India."
        )

    return RiskAssessment(
        risk_score=score,
        risk_level=level,
        suspected_category=category,
        indicators=deduped,
        recommendations=recommendations,
        limitations=(
            "This is a STATIC URL analysis only. CyberShield did NOT visit, fetch, resolve DNS for, "
            "redirect to, or execute this link. Static analysis cannot confirm whether a website is "
            "malicious or safe, because legitimate sites can be compromised and phishing pages can use "
            "clean-looking URLs or HTTPS."
        ),
        input_type="url",
        metadata={
            "protocol": protocol,
            "hostname": hostname,
            "registered_domain": reg_domain,
            "subdomain_count": subdomain_count,
            "subdomains": subdomains,
            "file_extension": file_ext,
            "is_shortener": is_shortener,
            "shortener_warning": SHORTENER_WARNING_MSG if is_shortener else None,
            "path_length": len(parsed.path or ""),
            "uses_https": protocol == "https",
            "has_query": bool(parsed.query),
            "url_length": len(cleaned),
            "risky_tld": matched_tld,
            "context_combinations_triggered": combo_notes,
            "fetched_remotely": False,
        },
    )
