"""Multilingual detection rules & contextual semantic slots for CyberShield v2.

Covers 20 scam categories across:
- English (en)
- Kannada (kn - Kannada script)
- Hindi (hi - Devanagari script)
- Hinglish (Hindi written in Latin letters)
- Kanglish (Kannada written in Latin letters)
- Mixed-language conversations

Kept completely separate from frontend i18n UI translations and free of
hardcoded test messages.
"""

from dataclasses import dataclass

# Flexible currency amount pattern: ₹999, Rs. 1,500, INR 5000, 35,000/-, $100, etc.
CURRENCY_SYM = r"(?:₹|rs\.?|inr|rupees?|usd|\$|eur|€|gbp|£)"
AMOUNT = rf"(?:{CURRENCY_SYM}\s*[\d,]+(?:\.\d+)?(?:\s*(?:k|lakh|lakhs|lac|crore|cr|/-))?|[\d,]+(?:\.\d+)?\s*(?:{CURRENCY_SYM}|/-|rupees?|lakh|lakhs|crore|rs\.?))"

# Shared written + numerical expressions for multipliers & unusually short investment durations
NUM_WORD = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty|forty|fifty|hundred)"
MULTIPLIER_EXPR = rf"(?:double[sd]?|triple[sd]?|quadruple[sd]?|2x|3x|4x|5x|10x|\d+x|{NUM_WORD}\s+times\b|100%\s*(?:profit|return|roi|gains?)|[2-9]\d{{1,2}}%\s*(?:daily|weekly|monthly|per\s+day|profit|return|roi))"
SHORT_PERIOD_EXPR = rf"(?:overnight|same\s+day|within\s+{NUM_WORD}\s*(?:minutes?|mins?|hours?|hrs?|days?|weeks?)|in\s+(?:just\s+|only\s+)?{NUM_WORD}\s*(?:hours?|hrs?|days?|weeks?)|per\s+day|every\s+day|daily\s+(?:income|profit|payout|returns?|earnings?))"
NO_LOSS_EXPR = r"(?:zero[\s-]*risk|no[\s-]*risk|risk[\s-]*free|zero[\s-]*loss|no[\s-]*loss|without\s+(?:any\s+)?(?:risk|loss|possibility\s+of\s+loss|chance\s+of\s+loss)|no\s+(?:possibility|chance|risk)\s+of\s+(?:losing|loss)|cannot\s+lose|can'?t\s+lose|100%\s*(?:safe|risk[\s-]*free|loss[\s-]*free|guaranteed|assured)|never\s+lose|guaranteed\s+not\s+to\s+lose)"


@dataclass(frozen=True)
class DetectionRule:
    rule_id: str
    title: str
    weight: int
    severity: str
    category: str
    explanation: str
    patterns: tuple[str, ...]
    respect_negation: bool = False


@dataclass(frozen=True)
class ContextCombination:
    rule_id: str
    title: str
    weight: int
    severity: str
    category: str
    required_slots: tuple[str, ...]
    explanation: str
    supersedes: tuple[str, ...] = ()  # Lower-signal component rule_ids absorbed to prevent double scoring


# ---------------------------------------------------------------------------
# 1. Defensive / Negation Indicators (evaluated PER SENTENCE!)
# ---------------------------------------------------------------------------
NEGATION_PATTERNS: tuple[str, ...] = (
    # English
    r"\b(?:never|do\s+not|don'?t)\s+(?:share|give|tell|disclose|send|reveal|forward|pay|transfer|click|install|trust|download|scan|enter)\b",
    r"\b(?:banks?|police|cbi|ed|customs|court|rbi)\s+(?:never|do\s+not|don'?t)\s+(?:ask|call|send|demand|request|arrest|conduct|transfer)\b",
    r"\b(?:no\s+such\s+thing\s+as|does\s+not\s+exist|is\s+a\s+scam|are\s+(?:scams?|frauds?))\b",
    r"\b(?:genuine|legitimate|real)\s+(?:companies|employers|internships?|banks?|schemes?|organisations?|organizations?|lotteries)\s+(?:never|do\s+not|don'?t)\s+(?:charge|ask|demand)\b",
    r"\bbeware\s+of\b",
    r"\bstay\s+(?:safe|alert|cautious)\s+from\b",
    r"\bavoid\s+(?:paying|clicking|sharing|installing|scanning)\b",
    r"\b(?:should\s+not|shouldn'?t|must\s+not|mustn'?t)\s+(?:share|pay|transfer|click|install|scan|give)\b",
    r"\b(?:safety\s+tip|public\s+awareness|cyber\s+awareness|awareness\s+(?:tip|alert|message|guide|poster|session|workshop)|cyber\s+safety\s+alert)\b",
    r"\bremember\s*:\s*.*(?:never|do\s+not|don'?t)\b",
    r"\bif\s+(?:someone|anyone|a\s+caller|a\s+stranger)\s+(?:asks?|tells?|claims?)\b.*(?:scam|fraud|hang\s+up|report|never|don'?t|do\s+not)\b",
    r"\breport\s+(?:it|them|fraud|scams?)\s+(?:to|at)\s+(?:1930|cybercrime\.gov\.in)\b",
    # Kannada script
    r"ಹಂಚಿಕೊಳ್ಳಬೇಡಿ",
    r"ಹಂಚಬೇಡಿ",
    r"ನೀಡಬೇಡಿ",
    r"ತಿಳಿಸಬೇಡಿ",
    r"ಕಳುಹಿಸಬೇಡಿ",
    r"ಪಾವತಿಸಬೇಡಿ",
    r"ಕ್ಲಿಕ್\s*ಮಾಡಬೇಡಿ",
    r"ಇನ್\s*ಸ್ಟಾಲ್\s*ಮಾಡಬೇಡಿ",
    r"ನಂಬಬೇಡಿ",
    r"ಎಂದಿಗೂ\s*ಕೇಳುವುದಿಲ್ಲ",
    r"ಒಂದು\s*ವಂಚನೆ",
    r"ಎಚ್ಚರಿಕೆ\s*:",
    # Hindi script
    r"कभी\s*(?:साझा|शेयर|न\s*बताएं|मत\s*बताएं|न\s*दें|भुगतान\s*न\s*करें)",
    r"(?:साझा|शेयर|प्रदान|भेजना|इंस्टॉल|क्लिक|भुगतान|ट्रांसफर)\s*(?:न\s*करें|मत\s*करें|नहीं\s*करें)",
    r"(?:किसी\s*को|किसी\s*के\s*साथ)\s*(?:भी\s*)?(?:न\s*बताएं|मत\s*बताएं|साझा\s*न\s*करें|शेयर\s*न\s*करें)",
    r"(?:बैंक|पुलिस|सीबीआई)\s*कभी\s*(?:नहीं\s*)?(?:मांगता|मांगती|करती)",
    r"एक\s*धोखाधड़ी\s*है",
    r"सावधान\s*रहें",
    # Hinglish (Hindi in Latin)
    r"\bkabhi\s+(?:share|mat|na|bhejo|batao|dena)\b",
    r"\bmat\s+(?:bhejo|batao|karo|click|install|share|dena|pay)\b",
    r"\b(?:share|send|pay|click|install)\s+mat\s+karna\b",
    r"\b(?:ek\s+scam|dhokha(?:dhadi)?)\s+hai\b",
    r"\bsavdhan\s+rahen?\b",
    # Kanglish (Kannada in Latin)
    r"\b(?:share|click|install|pay|send)\s+madabedi\b",
    r"\byarigu\s+(?:helabedi|kodabedi|kalusabedi)\b",
    r"\b(?:kodabedi|helabedi|kalusabedi|madabedi|nambabedi)\b",
    r"\bendigu\s+keluvudilla\b",
    r"\bondu\s+vanchan(?:e|a)\b",
)

# Explicit fee-exemption / "no payment required" clauses (clause-level only!)
FEE_EXEMPTION_PATTERNS: tuple[str, ...] = (
    # English
    r"\bno\s+(?:registration|application|joining|training|confirmation|processing|onboarding|hidden|upfront|security|exam|placement)?\s*(?:fee|fees|charge|charges|payment|payments|deposit|deposits|cost|money|amount)\s*(?:(?:or|and)\s+(?:payment|payments|fee|fees|charge|charges|deposit|deposits))?\s*(?:is|are|will\s+be)?\s*(?:required|needed|charged|applicable|involved|necessary|to\s+be\s+paid|collected)?\b",
    r"\bwithout\s+(?:any\s+|paying\s+(?:any\s+)?)?(?:registration|hidden|upfront|application|joining)?\s*(?:fee|fees|charge|charges|payment|deposit|cost)\b",
    r"\bzero\s+(?:registration|joining|hidden|upfront|application)?\s*(?:fee|fees|charge|charges|deposit|cost)\b",
    r"\b(?:completely|totally|entirely|100%)?\s*free\s+of\s+(?:cost|charge)\b",
    r"\b(?:we|this\s+(?:company|program|internship|college|university|organisation|organization)|employers?|recruiters?)\s+(?:do\s+not|don'?t|never)\s+charge\s+(?:any\s+)?(?:candidates?|students?|applicants?|interns?|fees?|money|payments?)\b",
    r"\b(?:does|do)\s+not\s+require\s+(?:any\s+)?(?:payment|fee|fees|deposit|registration\s+fee)\b",
    r"\bno\s+money\s+(?:is\s+)?(?:required|needed|asked|charged)\b",
    # Kannada script
    r"(?:ಯಾವುದೇ|ಯಾವ)\s*(?:ನೋಂದಣಿ\s*)?(?:ಶುಲ್ಕ|ಠೇವಣಿ|ಹಣ|ಪಾವತಿ)\s*(?:ಇಲ್ಲ|ಅಗತ್ಯವಿಲ್ಲ|ಬೇಡ|ಕಟ್ಟಬೇಕಾಗಿಲ್ಲ|ಪಡೆಯುವುದಿಲ್ಲ)",
    r"(?:ಉಚಿತವಾಗಿ|ಸಂಪೂರ್ಣ\s*ಉಚಿತ)",
    # Hindi script
    r"(?:कोई|किसी\s*भी)\s*(?:रजिस्ट्रेशन\s*|पंजीकरण\s*)?(?:फीस|शुल्क|भुगतान|पैसा|पैसे|जमा)\s*(?:नहीं\s*है|नहीं|आवश्यक\s*नहीं|ज़रूरी\s*नहीं|जरूरी\s*नहीं|देने\s*की\s*जरूरत\s*नहीं|नहीं\s*लिया\s*जाता)",
    r"(?:निःशुल्क|बिल्कुल\s*मुफ्त|पूरी\s*तरह\s*मुफ्त)",
    # Hinglish
    r"\b(?:koi|kisi\s+bhi)\s+(?:registration\s+)?(?:fee|fees|charge|charges|paisa|paise|deposit|payment)\s+(?:nahi|nahin|nahi\s+hai|nahin\s+hai|zaroori\s+nahi|jaruri\s+nahi|dene\s+ki\s+jarurat\s+nahi|liya\s+jata\s+nahi)\b",
    r"\b(?:bilkul|poori\s+tarah)\s+free\b",
    # Kanglish (Romanized Kannada)
    r"\b(?:yavude|yava)\s+(?:registration\s+)?(?:shulka|fee|fees|charge|hana|deposit|payment)\s+(?:illa|agatyavilla|beda|kattabekagilla|kattbekagilla|bekagilla)\b",
    r"\b(?:sampoorna|poorthi)\s+(?:uchita|free)\b",
)

# Phrases that denote educational/awareness warning headers ONLY (not full-message bypass!)
EDUCATIONAL_CONTEXT_PATTERNS: tuple[str, ...] = (
    r"\b(?:never|do\s+not|don'?t)\s+share\s+(?:your\s+)?(?:otp|pin|password|cvv|upi\s*pin|kyc)\b",
    r"\b(?:no\s+digital\s+arrest|digital\s+arrest\s+(?:is\s+a\s+scam|does\s+not\s+exist))\b",
    r"\b(?:cyber\s+safety\s+tip|safety\s+tip|public\s+awareness|awareness\s+alert|beware\s+of\s+(?:fake|scam|fraud|phishing))\b",
    r"ಒಟಿಪಿ\s*ಯಾರೊಂದಿಗೂ\s*ಹಂಚಿಕೊಳ್ಳಬೇಡಿ",
    r"ಡಿಜಿಟಲ್\s*ಅರೆಸ್ಟ್\s*ಒಂದು\s*ವಂಚನೆ",
    r"ओटीपी\s*(?:किसी\s*को|किसी\s*के\s*साथ)\s*(?:कभी\s*)?(?:न\s*बताएं|साझा\s*न\s*करें|शेयर\s*न\s*करें)",
    r"डिजिटल\s*अरेस्ट\s*एक\s*धोखाधड़ी\s*है",
    r"\botp\s+(?:kisi\s+ko|yarigu)\s+(?:mat\s+batao|helabedi|share\s+madabedi|share\s+mat)\b",
)

# Hinglish & Kanglish vocabulary indicators for language tagging
HINGLISH_MARKERS = re_list = (
    r"\b(?:aapka|aapki|apna|turant|jaldi|paise|bhejo|batao|khat(?:a|e)|band\s*ho\s*jayega|giraftar|farzi|naukri|kamai|munafa|yojana|kisi\s+ko\s+mat|bataiye|karein|karo|bhai|paise\s+chahiye|laga\s*do|milenge|jeeta|inaam)\b",
)
KANGLISH_MARKERS = (
    r"\b(?:nimma|nimage|takshana|egale|hana|kalisi|katti|kattu|heli|kodi|kodi|khate|bandh\s*agutte|block\s*agutte|kelasa|sampadisi|bahumana|geddiddiri|yarigu|helabedi|madabedi|kodabedi|kalusabedi|vidyarthi|yojane|vidyut|katte)\b",
)


# ---------------------------------------------------------------------------
# 2. Direct Weighted Phrase / Regex Rules (Sentence-Aware)
# ---------------------------------------------------------------------------
MESSAGE_RULES: tuple[DetectionRule, ...] = (
    DetectionRule(
        rule_id="digital_arrest_threat",
        title="Digital Arrest / Online Detention Threat",
        weight=35,
        severity="high",
        category="Digital Arrest Scam",
        explanation=(
            "Indian law enforcement agencies NEVER place citizens under 'digital arrest' "
            "or conduct video-call interrogations demanding money."
        ),
        patterns=(
            r"\bdigital\s*arrest\b",
            r"\b(?:under|in)\s+(?:digital|virtual|online|video)\s+arrest\b",
            r"\bplaced\s+under\s+arrest\b.{0,40}\b(?:video|skype|whatsapp|zoom|call)\b",
            r"\barrest\s+warrant\b.{0,45}\b(?:issued|pending|immediate|aadhaar|parcel|money\s+laundering|avoid)\b",
            r"\b(?:stay|remain)\s+on\s+(?:the\s+)?(?:video\s+)?(?:call|skype|zoom|camera)\b.{0,35}\b(?:police|cbi|investigation|arrest|ed|customs)\b",
            r"\bdo\s+not\s+disconnect\b.{0,35}\b(?:call|video|skype|police|cbi)\b",
            r"ಡಿಜಿಟಲ್\s*ಅರೆಸ್ಟ್",
            r"ಬಂಧನ\s*ವಾರಂಟ್",
            r"डिजिटल\s*अरेस्ट",
            r"गिरफ्तारी\s*वारंट",
            r"ऑनलाइन\s*गिरफ्तार",
            r"\bdigital\s+arrest\s+(?:mein|me|nalli)\b",
            r"\bgiraftar\s+kar\s+liya\s+jayega\b",
            r"\bbandhana\s+warrant\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="otp_disclosure_request",
        title="Request to Disclose OTP / Verification Code",
        weight=34,
        severity="high",
        category="Banking & KYC Phishing",
        explanation=(
            "Sharing an OTP or verification code lets attackers authorize unauthorized "
            "transactions or hijack your banking/messaging accounts."
        ),
        patterns=(
            r"\b(?:share|send|give|tell|provide|forward|read|enter|disclose|confirm|submit|drop|reply\s+with)\b.{0,36}\b(?:otp|one[\s-]*time[\s-]*password|verification\s*code|security\s*code|[46][\s-]*digit\s*code|sms\s*code)\b",
            r"\b(?:otp|one[\s-]*time[\s-]*password|verification\s*code)\b.{0,36}\b(?:share|send|give|tell|provide|forward|required|immediately|now|here|fast|asap|bata(?:o|iye|do|na)?|btao|bhej(?:o|do|de|iye)?|dedo|de\s*do|heli|helri|kodi|kodri|kalisi|kalsi|kalisri|tilisi|haki)\b",
            r"(?:ಒಟಿಪಿ|OTP).{0,35}(?:ಹೇಳಿ|ಹೇಳ್ರಿ|ಕಳುಹಿಸಿ|ಕಳಿಸಿ|ನೀಡಿ|ಕೊಡಿ|ತಿಳಿಸಿ|ಹಂಚಿಕೊಳ್ಳಿ|ಶೇರ್|ಹಾಕಿ)",
            r"(?:ಹೇಳಿ|ಹೇಳ್ರಿ|ಕಳುಹಿಸಿ|ಕಳಿಸಿ|ನೀಡಿ|ಕೊಡಿ|ತಿಳಿಸಿ).{0,25}(?:ಒಟಿಪಿ|OTP)",
            r"(?:ओटीपी|OTP|कोड).{0,35}(?:बताएं|बताओ|बता\s*दो|भेजें|भेजो|भेज\s*दो|दें|दे\s*दो|साझा\s*करें|शेयर\s*करें|तुरंत)",
            r"(?:बताएं|बताओ|भेजें|भेजो|शेयर\s*करें).{0,25}(?:ओटीपी|OTP)",
            r"\b(?:bata(?:o|iye|do)?|btao|bhej(?:o|do|de|iye)?|send|share|tell|give|heli|helri|kalisi|kalsi|kodi|kodri|tilisi)\b.{0,32}\b(?:nimma\s+|apna\s+|aapka\s+|your\s+)?(?:otp|one[\s-]*time[\s-]*password|code)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="banking_credential_request",
        title="Request for Banking / Card / PIN Credentials",
        weight=34,
        severity="high",
        category="Banking & KYC Phishing",
        explanation=(
            "Legitimate banks never ask for passwords, ATM PINs, CVVs, UPI PINs, or "
            "net-banking credentials via SMS, WhatsApp, email, or phone calls."
        ),
        patterns=(
            r"\b(?:share|send|enter|provide|give|confirm|verify|update|tell|type|submit|bata(?:o|iye|do)?|btao|bhej(?:o|do|de)?|dedo|heli|helri|kodi|kodri|kalisi|kalsi|tilisi|haki)\b.{0,40}\b(?:cvv|atm\s*pin|upi\s*pin|mpin|net\s*banking\s*password|card\s*number|account\s*password|banking\s*pin|debit\s*card\s*pin|credit\s*card\s*pin|card\s*expiry|pin\s*number)\b",
            r"\b(?:cvv|atm\s*pin|upi\s*pin|mpin|net\s*banking\s*password|card\s*password|banking\s*pin|account\s*password|password|pin\s*number)\b.{0,35}\b(?:share|send|give|tell|provide|enter|type|submit|bata(?:o|iye|do|na)?|btao|bhej(?:o|do|de|iye)?|daalo|dalo|dedo|de\s*do|heli|helri|kodi|kodri|kalisi|kalsi|kalisri|tilisi|haki|share\s*madi|send\s*madi|to\s+receive|to\s+claim|for\s+refund|for\s+kyc)\b",
            r"(?:ಪಿನ್|ಪಾಸ್\s*ವರ್ಡ್|ಸಿವಿವಿ|CVV|ATM\s*PIN|UPI\s*PIN|PIN).{0,32}(?:ಹೇಳಿ|ಹೇಳ್ರಿ|ಕಳುಹಿಸಿ|ಕಳಿಸಿ|ನಮೂದಿಸಿ|ನೀಡಿ|ಕೊಡಿ|ತಿಳಿಸಿ|ಹಾಕಿ|ಶೇರ್)",
            r"(?:ಹೇಳಿ|ಹೇಳ್ರಿ|ಕಳುಹಿಸಿ|ಕಳಿಸಿ|ನೀಡಿ|ಕೊಡಿ|ತಿಳಿಸಿ).{0,25}(?:ಪಿನ್|ಪಾಸ್\s*ವರ್ಡ್|CVV|ATM\s*PIN|UPI\s*PIN|PIN)",
            r"(?:पिन|पासवर्ड|सीवीवी|CVV|ATM\s*PIN|UPI\s*PIN|PIN).{0,32}(?:बताएं|बताओ|बता\s*दो|भेजें|भेजो|दर्ज\s*करें|दें|दे\s*दो|साझा\s*करें|शेयर\s*करें|डालो)",
            r"(?:बताएं|बताओ|भेजें|भेजो|साझा\s*करें|शेयर\s*करें).{0,25}(?:पिन|पासवर्ड|CVV|ATM\s*PIN|UPI\s*PIN|PIN)",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="upi_refund_scam",
        title="UPI Payment / Fake Refund / QR Approval Trap",
        weight=26,
        severity="high",
        category="UPI Payment & Refund Scam",
        explanation=(
            "You NEVER need to scan a QR code, approve a collect request, or enter your UPI PIN "
            "to receive money or a refund. Entering your PIN always debits your account."
        ),
        patterns=(
            r"\b(?:scan\s+(?:this\s+|the\s+)?qr|enter\s+(?:your\s+)?upi\s*pin|approve\s+(?:the\s+)?(?:upi|collect|payment)\s+request)\b.{0,45}\b(?:to\s+receive|to\s+get|for\s+refund|cashback|prize|advance|reverse|credit)\b",
            r"\b(?:to\s+receive|to\s+get|claim)\b.{0,30}\b(?:money|refund|payment|advance|cashback)\b.{0,35}\b(?:scan\s+qr|upi\s*pin|collect\s+request|pay\s+rs|send\s+₹)\b",
            r"\b(?:accidentally|wrongly|mistakenly)\s+(?:sent|transferred)\b.{0,35}\b(?:return|refund|send\s+back|upi)\b",
            r"\b(?:pay|send)\b.{0,20}\b(?:₹|rs\.?|inr)?\s*(?:1|2|5|10)\b.{0,30}\b(?:to\s+activate|for\s+refund|to\s+verify\s+upi|to\s+receive)\b",
            r"(?:ಹಣ|ರೀಫಂಡ್|ಕ್ಯಾಶ್\s*ಬ್ಯಾಕ್).{0,30}(?:ಸ್ಕ್ಯಾನ್|QR|UPI\s*ಪಿನ್)",
            r"(?:पैसे|रिफंड|कैशबैक).{0,30}(?:स्कैन|QR|यूपीआई\s*पिन|UPI\s*PIN)",
            r"\b(?:paisa|paise|refund)\s+(?:laine|lene|pane|p receive|receive)\b.{0,30}\b(?:qr\s+scan|upi\s*pin)\b",
            r"\b(?:hana\s+padeyalu|refund\s+padeyalu)\b.{0,30}\b(?:qr|pin)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="upfront_fee_demand",
        title="Upfront Fee / Refundable Deposit / Processing Charge Demand",
        weight=24,
        severity="medium",
        category="Advance-Fee Scam",
        explanation=(
            "Demands for 'refundable' registration fees, confirmation charges, processing fees, "
            "or security deposits before delivering a job, internship, loan, prize, or refund are a major scam indicator."
        ),
        patterns=(
            rf"\b(?:pay|send|transfer|deposit|submit|remit|clear)\b.{{0,35}}\b(?:refundable|registration|confirmation|processing|training|onboarding|verification|clearance|security|gst|tax|release|joining|documentation|activation|unlock|insurance|file|courier|redelivery|customs|delivery)\s*(?:fee|fees|charge|charges|deposit|amount|cost|duty|payment)\b",
            rf"\b(?:refundable|registration|confirmation|processing|training|onboarding|joining|file|clearance|release|activation)\s*(?:fee|fees|charge|charges|deposit)\b.{{0,35}}\b(?:of\s+)?{AMOUNT}\b",
            rf"\b(?:pay|deposit|transfer|send)\s+(?:a\s+|an\s+|just\s+|only\s+)?{AMOUNT}\b.{{0,35}}\b(?:to\s+confirm|to\s+reserve|to\s+book|to\s+claim|to\s+unlock|to\s+release|to\s+activate|to\s+receive|to\s+join|registration|deposit|fee|seat|slot|position|offer|prize|loan|parcel)\b",
            r"\b(?:registration|confirmation|processing|refundable|security)\s+(?:fee|deposit|charge)\b.{0,30}\b(?:confirm|seat|slot|position|offer|internship|job|prize|loan|scholarship|release)\b",
            r"(?:ನೋಂದಣಿ|ದೃಢೀಕರಣ|ಪ್ರೊಸೆಸಿಂಗ್|ಭದ್ರತಾ)\s*(?:ಶುಲ್ಕ|ಠೇವಣಿ)",
            r"(?:रजिस्ट्रेशन|पंजीकरण|प्रोसेसिंग|सुरक्षा|कन्फर्मेशन)\s*(?:फीस|शुल्क|जमा|डिपॉजिट)",
            r"\b(?:registration|processing|refundable|joining|confirmation)\s+(?:fee|fees|charge|deposit)\s+(?:bharo|bhej(?:o|iye)|pay\s*karo|jama\s*karo|katti|kattu|kalisi|pavati)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="urgent_money_transfer",
        title="Urgent Money Transfer / Deposit Demand",
        weight=30,
        severity="high",
        category="Financial Extortion / Scam",
        explanation=(
            "Pressuring you to urgently transfer funds or move savings into a 'safe' or "
            "'verification' account is a hallmark of extortion and cyber fraud."
        ),
        patterns=(
            rf"\b(?:transfer|send|deposit|pay|remit)\b.{{0,35}}\b(?:{AMOUNT}|money|amount|fund|funds|cash|savings)\b.{{0,30}}\b(?:immediately|urgently|right\s+now|now|today|within\s+\d+|safe\s+account|verification|rbi|court|clearance|fine|penalty|asap)\b",
            r"\b(?:transfer|move|send)\b.{0,25}\b(?:to|into)\b.{0,25}\b(?:safe|government|rbi|verification|supreme\s+court|escrow|treasury|police)\s+account\b",
            r"\b(?:security\s+deposit|refundable\s+verification\s+fee|bail\s+amount|release\s+fee)\b",
            r"(?:ಹಣ|ರೂ\.?|₹).{0,30}(?:ತಕ್ಷಣ|ಈಗಲೇ|ಕಳುಹಿಸಿ|ಪಾವತಿಸಿ|ವರ್ಗಾಯಿಸಿ)",
            r"(?:पैसे|रुपये|₹|राशि).{0,30}(?:तुरंत|अभी|ट्रांसफर|भेजें|जमा\s*करें|भुगतान)",
            r"(?:सुरक्षित|सत्यापन)\s*खाते\s*में\s*(?:भेजें|ट्रांसफर)",
            r"\b(?:turant|jaldi|abhi)\s+(?:paise|rs\.?|rupaye|₹).{0,20}(?:bhejo|transfer|jama|pay)\b",
            r"\b(?:paise|rs\.?|rupaye)\s+(?:turant|jaldi|abhi)\s+(?:bhejo|transfer|jama|pay)\b",
            r"\b(?:takshana|egale)\s+(?:hana|rs\.?|₹).{0,20}(?:kalisi|katti|pavati|transfer)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="govt_impersonation_threat",
        title="Police / Government Agency Impersonation with Threat",
        weight=25,
        severity="high",
        category="Digital Arrest Scam",
        explanation=(
            "Fraudsters impersonate Police, CBI, ED, Customs, NCB, TRAI, RBI, or Income Tax "
            "officers to intimidate victims with legal threats or Aadhaar misuse claims."
        ),
        patterns=(
            r"\b(?:cbi|ed|enforcement\s+directorate|crime\s+branch|cyber\s+cell|narcotics|ncb|customs(?:\s+department)?|income\s+tax|supreme\s+court|high\s+court|trai|rbi|sebi|police|ips\s+officer)\b.{0,60}\b(?:arrest|warrant|case\s+registered|fir|money\s+laundering|illegal|drugs|seized|aadhaar\s+misuse|suspend|block|investigat|summon|legal\s+action|penalty|freeze)\b",
            r"\b(?:aadhaar|pan\s+card|sim\s+card|mobile\s+number|passport)\b.{0,45}\b(?:linked\s+to|used\s+in|misused|involved\s+in)\b.{0,35}\b(?:money\s+laundering|fraud|crime|illegal|scam|drugs|case|hawala|terror)\b",
            r"(?:ಸಿಬಿಐ|ಪೊಲೀಸ್|ಕಸ್ಟಮ್ಸ್|ಸೈಬರ್\s*ಸೆಲ್|ಆಧಾರ್|ಟ್ರಾಯ್).{0,40}(?:ಕೇಸ್|ಪ್ರಕರಣ|ಬಂಧನ|ಅಕ್ರಮ|ತನಿಖೆ|ವಂಚನೆ)",
            r"(?:सीबीआई|पुलिस|कस्टम|ईडी|ट्राई|आधार).{0,40}(?:केस|गिरफ्तार|अवैध|मनी\s*लॉन्ड्रिंग|जांच|वारंट|मुकदमा)",
            r"\b(?:cbi|police|customs|trai|aadhaar)\b.{0,40}\b(?:case\s+darj|giraftar|money\s+laundering|illegal|prakarana|bandhana|tanikhe)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="remote_access_request",
        title="Request to Install Remote Access App",
        weight=30,
        severity="high",
        category="Remote Access Scam",
        explanation=(
            "Remote-access tools (AnyDesk, TeamViewer, QuickSupport, RustDesk) let strangers "
            "view OTPs, control your device, and operate banking apps."
        ),
        patterns=(
            r"\b(?:install|download|open|use|connect)\b.{0,30}\b(?:anydesk|teamviewer|quicksupport|rustdesk|ammyy|remote\s*desktop|supremo|alpemix|aweray|splashtop)\b",
            r"\b(?:anydesk|teamviewer|quicksupport|rustdesk)\b.{0,30}\b(?:id|code|number|access|support|verification|9[\s-]*digit)\b",
            r"\bgive\s+(?:me\s+|us\s+)?remote\s+access\b",
            r"(?:ಎನಿಡೆಸ್ಕ್|AnyDesk|ಟೀಮ್\s*ವ್ಯೂವರ್|TeamViewer).{0,25}(?:ಇನ್\s*ಸ್ಟಾಲ್|ಡೌನ್\s*ಲೋಡ್|ಕೋಡ್|ತೆರೆಯಿರಿ)",
            r"(?:एनीडेस्क|AnyDesk|टीमव्यूअर|TeamViewer).{0,25}(?:इंस्टॉल|डाउनलोड|कोड|खोलें)",
            r"\b(?:anydesk|teamviewer|quicksupport)\s+(?:install|download|code|number)\s+(?:karo|karlo|batao|bhejo|madi|heli|kodi)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="unknown_apk_install",
        title="Request to Install Unknown APK / App",
        weight=35,
        severity="high",
        category="Malicious Application",
        explanation=(
            "APK files shared over WhatsApp, SMS, Telegram, or unofficial links bypass app-store "
            "checks and frequently steal SMS OTPs or hijack banking apps."
        ),
        patterns=(
            r"\b(?:install|download|open|update|run|tap)\b.{0,40}\b(?:\.apk\b|apk\s+file|unknown\s+app|official\s+apk|kyc\s+apk|challan\s+apk|support\s+apk|trading\s+apk|loan\s+apk|invite\s+apk)\b",
            r"\b(?:enable|allow|turn\s+on|disable)\b.{0,30}\b(?:unknown\s+sources|install\s+from\s+this\s+source|accessibility\s+service|play\s+protect)\b",
            r"https?://\S+\.apk\b",
            r"\b\w[\w\-]*\.apk\b",
            r"(?:ಎಪಿಕೆ|\.apk|APK).{0,25}(?:ಇನ್\s*ಸ್ಟಾಲ್|ಡೌನ್\s*ಲೋಡ್|ತೆರೆಯಿರಿ)",
            r"(?:एपीके|\.apk|APK).{0,25}(?:इंस्टॉल|डाउनलोड|खोलें|अपडेट\s*करें)",
            r"\b(?:\.apk|apk)\s+(?:install|download|open)\s+(?:karo|karlo|madi|madiri)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="screen_sharing_request",
        title="Request to Share Screen",
        weight=25,
        severity="high",
        category="Remote Access Scam",
        explanation=(
            "Screen sharing lets fraudsters secretly read incoming OTP pop-ups, passwords, "
            "and sensitive banking screens during a call."
        ),
        patterns=(
            r"\b(?:share|turn\s+on|start|enable)\b.{0,22}\b(?:your\s+|mobile\s+|phone\s+)?screen\b",
            r"\bscreen\s*shar(?:e|ing)\b.{0,30}\b(?:verify|check|refund|support|kyc|help|now|cancel|call|whatsapp|zoom|meet)\b",
            r"ಸ್ಕ್ರೀನ್\s*ಶೇರ್",
            r"स्क्रीन\s*शेयर",
            r"\bscreen\s+share\s+(?:karo|karein|madi|madiri)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="electricity_disconnection_scam",
        title="Electricity / Utility Disconnection Threat",
        weight=24,
        severity="high",
        category="Electricity Bill Disconnection Scam",
        explanation=(
            "Utility boards do not threaten same-night electricity disconnection from personal "
            "mobile numbers or demand urgent payment through unknown links or support APKs."
        ),
        patterns=(
            r"\b(?:electricity|power|eb|bescom|msedcl|tata\s+power|bijli|vidyut|gas\s+connection|water\s+supply)\b.{0,45}\b(?:disconnect|cut\s+off|cut\s+tonight|blocked|suspended|last\s+month\s+bill|bill\s+(?:not\s+updated|unpaid|pending|overdue))\b",
            r"\b(?:bill\s+(?:not\s+updated|pending|overdue))\b.{0,40}\b(?:disconnect|tonight|9\s*[:.]?\s*30\s*pm|call\s+(?:our\s+)?officer|pay\s+now)\b",
            r"(?:ವಿದ್ಯುತ್|ಕರೆಂಟ್|ಬಿಲ್).{0,35}(?:ಕಡಿತ|ಬಂದ್|ತುಂಡರಿಸಲಾಗುವುದು|ಇಂದು\s*ರಾತ್ರಿ)",
            r"(?:बिजली|पावर|बिल).{0,35}(?:काट\s*दी|काट\s*दिया|कनेक्शन\s*बंद|आज\s*रात)",
            r"\b(?:bijli|electricity|power|vidyut)\b.{0,35}\b(?:kat\s+jayeg(?:i|a)|cut\s+agutte|disconnect\s+agutte|bill\s+pending)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="traffic_challan_scam",
        title="Fake Traffic Challan / e-Challan Notification",
        weight=22,
        severity="medium",
        category="Fake Traffic Challan Scam",
        explanation=(
            "Fake e-Challan messages often lure victims into paying fines on lookalike domains "
            "or installing malicious '.apk' files to 'view violation photos'."
        ),
        patterns=(
            r"\b(?:e[\s-]*challan|traffic\s+challan|traffic\s+fine|challan\s+pending|pending\s+challan|parivahan\s+challan|violation\s+notice)\b.{0,50}\b(?:pay|click|link|download|apk|view\s+photo|court|overdue|suspend|license|rc|immediately|urgent|rs|₹|inr)\b",
            r"\b(?:challan|traffic\s+violation)\b.{0,35}\b(?:vehicle|rc|driving\s+licen[cs]e|fine\s+amount)\b.{0,35}\b(?:pay|click|apk|link|immediately|court)\b",
            r"(?:ಚಲನ್|ಟ್ರಾಫಿಕ್\s*ದಂಡ).{0,35}(?:ಪಾವತಿಸಿ|ಲಿಂಕ್|APK|ಬಾಕಿ|ಕ್ಲಿಕ್)",
            r"(?:चालान|ई[\s-]*चालान|ट्रैफिक\s*जुर्माना).{0,35}(?:भुगतान|लिंक|APK|जमा|लंबित)",
            r"\b(?:e-?challan|challan)\b.{0,35}\b(?:bharo|pay\s*karo|katti|pending\s+ide|link|apk)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="account_blocking_threat",
        title="Account / SIM / Card Suspension Threat",
        weight=20,
        severity="medium",
        category="Banking & KYC Phishing",
        explanation=(
            "Threatening immediate account, SIM, card, or wallet deactivation creates panic "
            "so victims act hastily without checking official apps."
        ),
        patterns=(
            r"\b(?:account|sim|card|pan|upi|net\s*banking|wallet|debit|credit|bank\s+service)\b.{0,40}\b(?:will\s+be\s+|has\s+been\s+|is\s+getting\s+|going\s+to\s+be\s+)?(?:blocked|suspended|deactivated|frozen|terminated|closed|expired|on\s+hold|restricted)\b",
            r"\b(?:avoid|prevent)\s+(?:your\s+)?(?:account|sim|card)?\s*(?:blocking|suspension|deactivation|freeze)\b",
            r"(?:ಖಾತೆ|ಸಿಮ್|ಕಾರ್ಡ್|ಪ್ಯಾನ್).{0,30}(?:ಬ್ಲಾಕ್|ಸ್ಥಗಿತ|ಬಂದ್|ನಿಷ್ಕ್ರಿಯ)",
            r"(?:खाता|सिम|कार्ड|अकाउंट|पैन).{0,30}(?:ब्लॉक|बंद|सस्पेंड|निष्क्रिय|फ्रीज)",
            r"\b(?:account|khata|khate|sim|card)\b.{0,28}\b(?:block\s*ho\s*jayega|band\s*ho\s*jayega|block\s*agutte|bandh\s*agutte|suspend\s*agutte)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="fake_kyc_request",
        title="Suspicious KYC Update Request",
        weight=20,
        severity="medium",
        category="Banking & KYC Phishing",
        explanation=(
            "Unexpected SMS/WhatsApp notices asking you to update KYC via a link, phone number, "
            "or document upload are common banking phishing attacks."
        ),
        patterns=(
            r"\b(?:kyc|e-?kyc|re-?kyc|video[\s-]*kyc)\b.{0,40}\b(?:update|expired|pending|suspended|verify|click|link|incomplete|blocked|today|immediately|urgent|complete|mandatory)\b",
            r"\b(?:update|complete|verify)\b.{0,25}\b(?:your\s+)?(?:kyc|e-?kyc|pan\s+details|aadhaar\s+kyc)\b",
            r"(?:ಕೆವೈಸಿ|KYC).{0,25}(?:ಅಪ್\s*ಡೇಟ್|ನವೀಕರಣ|ಬಾಕಿ|ಬ್ಲಾಕ್|ಕ್ಲಿಕ್)",
            r"(?:केवाईसी|KYC).{0,25}(?:अपडेट|लंबित|सस्पेंड|सत्यापित|लिंक|तुरंत)",
            r"\b(?:kyc)\s+(?:update|verify|complete)\s+(?:karo|karein|madi|madiri|pending\s+hai|pending\s+ide)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="fake_courier_customs",
        title="Fake Courier / Parcel / Customs Alert",
        weight=20,
        severity="medium",
        category="Courier & Parcel Scam",
        explanation=(
            "Scammers claim a parcel is held at customs, contains illegal items, or requires "
            "a tiny redelivery fee to steal card details or escalate into digital arrest extortion."
        ),
        patterns=(
            r"\b(?:fedex|dhl|bluedart|india\s+post|courier|parcel|package|shipment|consignment)\b.{0,50}\b(?:seized|held|customs|illegal|drugs|narcotics|passport|address\s+incomplete|redelivery|clearance\s+fee|customs\s+duty|delivery\s+failed|on\s+hold|pay)\b",
            r"\bdelivery\s+(?:failed|suspended|on\s+hold|attempted)\b.{0,40}\b(?:pay|click|update|fee|link|address|reschedule)\b",
            r"(?:ಪಾರ್ಸೆಲ್|ಕೊರಿಯರ್).{0,35}(?:ವಶಪಡಿಸಿ|ಕಸ್ಟಮ್ಸ್|ಅಕ್ರಮ|ಶುಲ್ಕ|ಪಾವತಿಸಿ|ವಿಳಾಸ)",
            r"(?:पार्सल|कूरियर).{0,35}(?:जब्त|कस्टम|अवैध|ड्रग्स|शुल्क|रोका\s*गया|असफल)",
            r"\b(?:parcel|courier)\b.{0,35}\b(?:customs|seized|rakh\s*liya|delivery\s+fail|fee\s+bharo|shulka\s+katti)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="fake_customer_care",
        title="Suspicious Customer Care / Helpline Callback Lure",
        weight=22,
        severity="medium",
        category="Fake Customer Care Scam",
        explanation=(
            "Unsolicited messages directing you to call a personal mobile number or fake "
            "executive for refunds, KYC, or bill issues are common customer-care scams."
        ),
        patterns=(
            r"\b(?:call|contact|whatsapp)\s+(?:our\s+)?(?:customer\s+(?:care|support)|helpline|helpdesk|toll[\s-]*free|officer|executive|manager)\b.{0,35}\b(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b",
            r"\b(?:customer\s+care|refund\s+helpline|bank\s+officer)\b.{0,35}\b(?:anydesk|teamviewer|quicksupport|otp|upi\s*pin|share\s+screen|10\s*min)\b",
            r"(?:ಕಸ್ಟಮರ್\s*ಕೇರ್|ಅಧಿಕಾರಿ).{0,30}(?:ಕರೆ\s*ಮಾಡಿ|ಸಂಪರ್ಕಿಸಿ|OTP|AnyDesk)",
            r"(?:कस्टमर\s*केयर|अधिकारी|हेल्पलाइन).{0,30}(?:कॉल\s*करें|संपर्क\s*करें|OTP|AnyDesk)",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="fake_internship_recruitment",
        title="Suspicious Internship / Recruitment Offer Asking for Money",
        weight=22,
        severity="medium",
        category="Fake Internship & Recruitment Scam",
        explanation=(
            "Legitimate internships, campus drives, and employers pay stipends or salaries — "
            "they do NOT demand registration fees, refundable deposits, or confirmation charges to join."
        ),
        patterns=(
            r"\b(?:internship|placement|recruitment|offer\s+letter|campus\s+select(?:ion)?|selected\s+for\s+(?:a\s+)?(?:paid\s+)?(?:internship|job|role|position|training))\b.{0,80}\b(?:registration\s+fee|refundable\s+(?:fee|deposit|charge)|security\s+deposit|confirmation\s+(?:fee|charge)|training\s+fee|laptop\s+fee|joining\s+fee|pay|deposit|charge)\b",
            r"\b(?:stipend|paid\s+internship|direct\s+joining|guaranteed\s+placement|no\s+interview)\b.{0,70}\b(?:pay|fee|deposit|refundable|registration|confirm\s+your\s+(?:slot|seat|position)|whatsapp|telegram)\b",
            r"(?:ಇಂಟರ್ನ್\s*ಶಿಪ್|ನೌಕರಿ|ಆಯ್ಕೆ|ನೇಮಕಾತಿ).{0,55}(?:ನೋಂದಣಿ\s*ಶುಲ್ಕ|ಠೇವಣಿ|ಶುಲ್ಕ\s*ಪಾವತಿಸಿ|ಹಣ\s*ಕಟ್ಟಿ)",
            r"(?:इंटर्नशिप|नौकरी|चयनित|सिलेक्शन|प्लेसमेंट).{0,55}(?:रजिस्ट्रेशन\s*फीस|रिफंडेबल|शुल्क|जमा\s*करें|भुगतान|डिपॉजिट)",
            r"\b(?:internship|placement|job\s+select)\b.{0,55}\b(?:fee\s+bharo|paisa\s+jama|registration\s+fee|refundable|katti|kalisi)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="fake_job_offer",
        title="Too-Good-To-Be-True Job / Recruitment Offer",
        weight=20,
        severity="medium",
        category="Fake Internship & Recruitment Scam",
        explanation=(
            "Offers promising unusually high pay with no interview, instant selection, or hiring "
            "strictly over WhatsApp/Telegram are frequent recruitment scams."
        ),
        patterns=(
            r"\b(?:earn|make|salary|stipend)\s+(?:up\s*to\s+)?(?:₹|rs\.?|inr)\s*[\d,]+(?:\s*(?:k|lakh))?\s*(?:daily|per\s+day|a\s+day|weekly|per\s+week)\b.{0,45}\b(?:work\s+from\s+home|wfh|part[\s-]*time|no\s+experience|whatsapp|telegram|simple|typing|liking|review)\b",
            r"\b(?:direct\s+selection|without\s+interview|no\s+interview|guaranteed\s+job|instant\s+offer)\b.{0,45}\b(?:salary|stipend|earn|whatsapp|telegram|pay|fee|register|slot)\b",
            r"(?:ಮನೆಯಿಂದಲೇ\s*ಕೆಲಸ|ಪಾರ್ಟ್\s*ಟೈಮ್\s*ಕೆಲಸ|ಸಂದರ್ಶನವಿಲ್ಲದೆ).{0,35}(?:ಪ್ರತಿದಿನ|ಸಂಪಾದಿಸಿ|ಟೆಲಿಗ್ರಾಮ್|ಶುಲ್ಕ)",
            r"(?:घर\s*बैठे\s*कमाएं|पार्ट\s*टाइम\s*जॉब|बिना\s*इंटरव्यू).{0,35}(?:रोजाना|प्रतिदिन|टेलीग्राम|फीस)",
            r"\b(?:ghar\s+baithe|part\s*time\s+job|naukri)\b.{0,35}\b(?:daily\s+kamao|kamao|telegram|registration\s+fee|bina\s+interview)\b",
            r"\b(?:maneyindale\s+kelasa|kelasa\s+offer)\b.{0,35}\b(?:pratidina|sampadisi|telegram|shulka|fee)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="work_from_home_scam",
        title="Suspicious Work-From-Home / Earning Scheme",
        weight=18,
        severity="medium",
        category="Work-From-Home Scam",
        explanation=(
            "Work-from-home offers requiring upfront deposits, kit charges, starter investments, "
            "or contact via messaging apps instead of official hiring portals are often fraudulent."
        ),
        patterns=(
            rf"\b(?:start\s+earning|earn(?:ing)?|make\s+money|guaranteed\s+(?:daily\s+)?income)\s+(?:from\s+home|sitting\s+at\s+home)\b.{{0,55}}\b(?:with\s+(?:just|only)\s+{AMOUNT}|invest|deposit|{AMOUNT}|daily|guarantee|no\s+experience|telegram|whatsapp)\b",
            r"\b(?:work[\s-]*from[\s-]*home|wfh|home[\s-]*based\s+(?:job|work|typing|data\s+entry))\b.{0,55}\b(?:security\s+deposit|registration\s+fee|software\s+fee|training\s+fee|kit\s+charge|telegram|whatsapp\s+hr|guaranteed\s+income|daily\s+payout|zero\s+risk)\b",
            r"\b(?:data\s+entry|form\s+filling|copy\s*paste)\s+(?:job|work)\b.{0,45}\b(?:deposit|fee|penalty|legal\s+notice|agreement\s+breach|earn)\b",
            r"(?:ಮನೆಯಿಂದಲೇ\s*(?:ಕೆಲಸ|ಸಂಪಾದನೆ)|ಡೇಟಾ\s*ಎಂಟ್ರಿ).{0,45}(?:ಶುಲ್ಕ|ಠೇವಣಿ|ಪಾವತಿಸಿ|ದಿನಕ್ಕೆ|ಹೂಡಿಕೆ|ಕೇವಲ|₹)",
            r"(?:घर\s*बैठे\s*(?:कमाई|कमाएं|कमाओ)|वर्क\s*फ्रॉम\s*होम|डेटा\s*एंट्री).{0,45}(?:फीस|शुल्क|जमा|रजिस्ट्रेशन|टेलीग्राम|सिर्फ|₹|निवेश)",
            r"\b(?:ghar\s+baithe|maneyindale)\b.{0,35}\b(?:kama(?:i|o|yen)|sampadisi|income)\b.{0,35}\b(?:sirf|just|kevala|rs\.?|₹|deposit|invest)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="task_based_earning_scam",
        title="Task-Based / Prepaid Earning Trap",
        weight=22,
        severity="medium",
        category="Task-Based Earning Scam",
        explanation=(
            "Scammers lure victims with small payouts for liking videos, rating hotels, or completing "
            "reviews before demanding larger 'prepaid task' deposits that vanish."
        ),
        patterns=(
            r"\b(?:like|subscribe|review|rate)\s+(?:youtube\s+)?(?:videos?|hotels?|products?|restaurants?|google\s+maps?)\b.{0,40}\b(?:earn|get\s+paid|commission|daily|telegram|rs|₹|inr|task)\b",
            r"\b(?:prepaid\s+task|vip\s+task|merchant\s+task|task\s+commission|unlock\s+next\s+task|complete\s+\d+\s+tasks?)\b",
            r"\b(?:telegram|whatsapp)\s+(?:task|earning)\s+(?:group|channel)\b",
            r"(?:ವಿಡಿಯೋ\s*ಲೈಕ್|ಹೋಟೆಲ್\s*ರೇಟ್|ಟಾಸ್ಕ್).{0,35}(?:ಸಂಪಾದಿಸಿ|ಕಮಿಷನ್|ಟೆಲಿಗ್ರಾಮ್|ಠೇವಣಿ)",
            r"(?:वीडियो\s*लाइक|होटल\s*रेट|प्रीपेड\s*टास्क|टास्क).{0,35}(?:कमाएं|कमीशन|टेलीग्राम|जमा)",
            r"\b(?:video\s+like|hotel\s+rate|prepaid\s+task)\b.{0,30}\b(?:kamao|earn|commission|telegram|deposit)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="investment_guarantee",
        title="Guaranteed High-Return Investment / Trading Scheme",
        weight=26,
        severity="high",
        category="Fake Investment & Trading Scam",
        explanation=(
            "No legitimate investment, advisor, or trading platform can guarantee fixed high returns, "
            "double/triple your money, or promise zero possibility of loss."
        ),
        patterns=(
            rf"\b(?:guarantee(?:s|d)?|assure(?:s|d)?|promise(?:s|d)?|fixed|100%|risk[\s-]*free|sure[\s-]*shot)\b.{{0,35}}\b(?:high\s+)?(?:returns?|profit(?:s)?|roi|income|gains?|{MULTIPLIER_EXPR})\b",
            rf"\b(?:double|triple|quadruple)\s+(?:your\s+)?(?:money|capital|investment|amount|returns?|funds?|deposit)\b",
            rf"\b(?:{MULTIPLIER_EXPR})\s+(?:returns?|profit|payout|income|gains?)\b",
            rf"\b(?:trading|invest(?:ment|ing)?|stock|forex|crypto)\b.{{0,50}}\b{NO_LOSS_EXPR}\b",
            r"\b(?:vip\s+trading|trading\s+experts?|stock\s+tip|ipo\s+allotment|institutional\s+account|forex\s+signal)\b.{0,45}\b(?:group|app|desk|club|tips?|guarantee|profit|double|triple|returns?|daily)\b",
            r"\b(?:earn|get|profit)\s+\d{1,3}\s*%\s*(?:daily|weekly|monthly|return|profit)\b",
            r"(?:ಖಚಿತ\s*ಲಾಭ|ಹಣ\s*(?:ದ್ವಿಗುಣ|ತ್ರಿಗುಣ)|100%\s*ರಿಟರ್ನ್|ವಿಐಪಿ\s*ಟ್ರೇಡಿಂಗ್|ನಷ್ಟ(?:ದ\s*ಸಾಧ್ಯತೆ)?\s*ಇಲ್ಲ|ಮೂರು\s*ಪಟ್ಟು|ಎರಡು\s*ಪಟ್ಟು)",
            r"(?:गारंटीड?\s*रिटर्न|गारंटी.{0,20}(?:मुनाफा|लाभ|रिटर्न|डबल|ट्रिपल|दुगना|तिगुना)|पैसा\s*(?:डबल|ट्रिपल|दोगुना|तिगुना)|पक्का\s*मुनाफा|100%\s*लाभ|नुकसान.{0,15}नहीं|वीआईपी\s*ट्रेडिंग)",
            r"\b(?:pakka\s+munafa|paisa\s+(?:double|triple|doguna|tiguna)|guaranteed?\s+(?:profit|return)|nuksa?n\s+(?:nahi|nahin|zero)|koi\s+loss\s+nahi|hana\s+(?:dviguna|triguna)|khachita\s+labha|eradu\s+pattu|mooru\s+pattu|nashta\s+(?:illa|aguvudilla))\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="crypto_investment_scam",
        title="Suspicious Cryptocurrency / Mining / Token Scheme",
        weight=24,
        severity="high",
        category="Cryptocurrency Investment Scam",
        explanation=(
            "Unsolicited crypto doubling offers, USDT mining groups, guaranteed token gains, or "
            "unofficial exchange APKs are high-risk cryptocurrency scams."
        ),
        patterns=(
            r"\b(?:crypto|bitcoin|btc|ethereum|eth|usdt|binance|airdrop|defi|mining\s+pool)\b.{0,50}\b(?:guaranteed|double|daily\s+profit|fixed\s+return|vip\s+group|deposit|send|wallet\s+connect|claim\s+free|bonus|airdrop|risk[\s-]*free|100%|300%|withdrawal\s+fee|tax\s+fee)\b",
            r"\b(?:send|deposit|invest)\b.{0,30}\b(?:usdt|btc|bitcoin|crypto)\b.{0,35}\b(?:receive|get|return|double|profit|unlock|withdraw)\b",
            r"(?:ಕ್ರಿಪ್ಟೋ|ಬಿಟ್\s*ಕಾಯಿನ್|USDT).{0,35}(?:ಖಚಿತ|ಲಾಭ|ದ್ವಿಗುಣ|ಠೇವಣಿ|ಹೂಡಿಕೆ)",
            r"(?:क्रिप्टो|बिटकॉइन|USDT).{0,35}(?:गारंटीड|मुनाफा|डबल|जमा|निवेश|फीस)",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="lottery_reward_claim",
        title="Unsolicited Lottery / Prize / Jackpot Claim",
        weight=20,
        severity="medium",
        category="Lottery & Prize Scam",
        explanation=(
            "Unexpected lottery, lucky draw, KBC, or gift claims — especially when asking for "
            "fees, GST, bank details, or quick claims — are classic advance-fee scams."
        ),
        patterns=(
            r"\b(?:congratulations|you\s+(?:have\s+)?won|selected\s+as\s+(?:the\s+)?(?:lucky\s+)?winner|lucky\s+(?:draw|winner)|jackpot|bumper\s+prize)\b.{0,55}\b(?:lottery|prize|lakh|crore|reward|cashback|gift\s+card|iphone|car|kbc|voucher|bonus|usd|\$|₹|rs\.?|inr)\b",
            r"\bclaim\s+(?:your\s+)?(?:free\s+)?(?:prize|reward|lottery|cashback|gift|jackpot|voucher)\b",
            r"(?:ಲಾಟರಿ|ಬಹುಮಾನ|ಲಕ್ಕಿ\s*ಡ್ರಾ).{0,25}(?:ಗೆದ್ದಿದ್ದೀರಿ|ಕ್ಲೈಮ್|ಪಡೆಯಿರಿ|ಶುಲ್ಕ)",
            r"(?:लॉटरी|इनाम|पुरस्कार|लकी\s*ड्रॉ).{0,25}(?:जीते\s*हैं|जीत\s*गए|क्लेम|प्राप्त\s*करें)",
            r"\b(?:lottery|inaam|prize|bahumana)\s+(?:jeet|jeeta|geddiddiri|won)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="fake_scholarship_scam",
        title="Suspicious Scholarship / Fellowship Offer Demanding Fees",
        weight=22,
        severity="medium",
        category="Fake Scholarship Scam",
        explanation=(
            "Official government and university scholarships NEVER ask selected students to pay "
            "a registration fee, refundable deposit, or processing charge via UPI or personal links."
        ),
        patterns=(
            r"\b(?:scholarship|fellowship|tuition\s+grant|education\s+grant|merit\s+grant|national\s+scholarship)\b.{0,65}\b(?:selected|approved|awarded|claim|sanctioned|eligible)\b.{0,50}\b(?:pay|fee|registration|processing|deposit|upi|link|click|bank\s+otp|tax|gst)\b",
            r"\b(?:scholarship|fellowship)\b.{0,50}\b(?:registration\s+fee|processing\s+fee|refundable\s+deposit|confirmation\s+fee)\b",
            r"(?:ವಿದ್ಯಾರ್ಥಿವೇತನ|ಸ್ಕಾಲರ್\s*ಶಿಪ್).{0,45}(?:ಶುಲ್ಕ|ಪಾವತಿಸಿ|ನೋಂದಣಿ|ಲಿಂಕ್|ಕ್ಲೈಮ್)",
            r"(?:छात्रवृत्ति|स्कॉलरशिप).{0,45}(?:फीस|शुल्क|भुगतान|रजिस्ट्रेशन|लिंक|जमा)",
            r"\b(?:scholarship|vidyarthi\s+vetana|chhatravritti)\b.{0,45}\b(?:fee|shulka|bharo|katti|pay\s*karo|deposit)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="fake_shopping_offer",
        title="Unrealistic Online Shopping Deal / Prepaid-Only Lure",
        weight=18,
        severity="medium",
        category="Fake Online Shopping Scam",
        explanation=(
            "Extreme discounts (80–95% off), countdown timers, and prepaid UPI-only checkout on "
            "unfamiliar links strongly indicate fake clone shopping sites."
        ),
        patterns=(
            r"\b(?:8[0-9]|9[0-9])\s*%\s*off\b.{0,45}\b(?:flash\s+sale|mega\s+sale|only\s+today|prepaid\s+only|no\s+cod|upi\s+only|limited\s+stock|iphone|laptop|smartwatch|tv)\b",
            r"\b(?:prepaid\s+(?:upi\s+)?only|no\s+cash\s+on\s+delivery|no\s+cod)\b.{0,40}\b(?:flash|deal|discount|offer|sale|buy\s+now|order\s+now)\b",
            r"\b(?:iphone|flagship\s+phone|laptop)\b.{0,30}\b(?:for\s+just|only\s+at)\s*(?:₹|rs\.?|inr)\s*[1-9]\d{2,3}\b",
            r"(?:90%|85%|80%)\s*(?:ರಿಯಾಯಿತಿ|ಆಫ್).{0,35}(?:ಇಂದು\s*ಮಾತ್ರ|UPI|COD\s*ಇಲ್ಲ)",
            r"(?:90%|85%|80%)\s*(?:छूट|ऑफ).{0,35}(?:आज\s*ही|प्रीपेड|UPI|कैश\s*ऑन\s*डिलीवरी\s*नहीं)",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="loan_app_scam",
        title="Predatory / Fake Instant Loan Offer",
        weight=22,
        severity="medium",
        category="Loan Application Scam",
        explanation=(
            "Fake instant-loan messages promise guaranteed approval without credit checks and "
            "demand upfront 'file charges', 'insurance fees', or risky APK permissions."
        ),
        patterns=(
            r"\b(?:instant\s+loan|pre[\s-]*approved\s+loan|personal\s+loan|zero\s+cibil|no\s+cibil|low\s+interest\s+loan)\b.{0,60}\b(?:approved|sanctioned|guaranteed|5\s*minutes|no\s+documents|file\s+charge|processing\s+fee|insurance\s+fee|gst|advance\s+fee|apk|whatsapp|link|disburse)\b",
            r"\b(?:loan\s+(?:is\s+)?(?:approved|sanctioned))\b.{0,50}\b(?:pay|transfer|file\s+charge|processing\s+fee|insurance|security\s+deposit|gst|release)\b",
            r"(?:ತಕ್ಷಣ\s*ಸಾಲ|ಲೋನ್\s*ಅನುಮೋದನೆ).{0,40}(?:ಶುಲ್ಕ|ಪಾವತಿಸಿ|ಫೈಲ್\s*ಚಾರ್ಜ್|CIBIL\s*ಇಲ್ಲ|APK)",
            r"(?:तुरंत\s*लोन|लोन\s*अप्रूव|पर्सनल\s*लोन).{0,40}(?:फाइल\s*चार्ज|प्रोसेसिंग\s*फीस|जमा|बिना\s*सिबिल|APK)",
            r"\b(?:instant\s+loan|loan\s+approve)\b.{0,40}\b(?:file\s+charge|processing\s+fee|bina\s+cibil|jama\s+karo|katti)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="govt_benefit_scam",
        title="Fake Government Benefit / Subsidy / Free Scheme Claim",
        weight=20,
        severity="medium",
        category="Fake Government Benefit Scheme",
        explanation=(
            "Scammers circulate fake PM/state scheme links promising free laptops, cash subsidies, "
            "or DBT payouts to steal personal IDs, OTPs, or registration charges."
        ),
        patterns=(
            r"\b(?:pm\s+(?:yojana|scheme|kisan|mudra|aw(?:a|aa)s|free\s+laptop|relief)|free\s+laptop\s+scheme|sarkari\s+yojana|govt\s+subsidy|government\s+grant|dbt\s+credit|ration\s+card\s+bonus|free\s+recharge\s+scheme)\b.{0,55}\b(?:claim|apply\s+now|approved|click|link|register|forward|whatsapp|fee|processing|kyc|otp|₹|rs\.?|inr)\b",
            r"(?:ಸರ್ಕಾರಿ\s*ಯೋಜನೆ|ಉಚಿತ\s*ಲ್ಯಾಪ್\s*ಟಾಪ್|ಸಬ್ಸಿಡಿ|ಪಿಎಂ\s*ಯೋಜನೆ).{0,40}(?:ಕ್ಲೈಮ್|ಲಿಂಕ್|ಶುಲ್ಕ|ಅರ್ಜಿ|ಕ್ಲಿಕ್)",
            r"(?:सरकारी\s*योजना|फ्री\s*लैपटॉप|पीएम\s*योजना|सब्सिडी).{0,40}(?:क्लेम|लिंक|फीस|आवेदन|क्लिक)",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="social_media_impersonation",
        title="Social Media / Friend Emergency Money Request",
        weight=24,
        severity="high",
        category="Social Media Impersonation",
        explanation=(
            "Fraudsters hijack or clone friends' profiles on WhatsApp/Instagram to ask for urgent "
            "emergency money while discouraging a direct phone call."
        ),
        patterns=(
            r"\b(?:hospital\s+emergency|medical\s+emergency|stuck\s+in|lost\s+my\s+(?:wallet|phone)|upi\s+(?:limit\s+)?(?:over|exceeded|not\s+working)|new\s+number)\b.{0,65}\b(?:send|transfer|gpay|phonepe|paytm|upi|borrow|urgent|₹|rs\.?|inr|return\s+(?:tonight|tomorrow))\b",
            r"\b(?:don'?t\s+call|can'?t\s+(?:pick\s+up|talk|take\s+calls)|mic\s+(?:is\s+)?broken)\b.{0,55}\b(?:send|transfer|pay|upi|money|urgent|₹|rs\.?|inr)\b",
            r"(?:ತುರ್ತು|ಆಸ್ಪತ್ರೆ|ಹೊಸ\s*ನಂಬರ್).{0,40}(?:ಹಣ\s*ಕಳುಹಿಸಿ|UPI|ಕರೆ\s*ಮಾಡಬೇಡಿ|ನಾಳೆ\s*ವಾಪಸ್)",
            r"(?:अस्पताल|इमरजेंसी|नया\s*नंबर|यूपीआई\s*लिमिट).{0,40}(?:पैसे\s*भेज|ट्रांसफर|कॉल\s*मत|कल\s*वापस)",
            r"\b(?:bhai|bro|friend)\b.{0,30}\b(?:urgent|emergency|hospital|upi\s+limit)\b.{0,40}\b(?:bhej\s*de|transfer|send|kal\s+de\s*dunga|kal\s+wapas|kalisi)\b",
        ),
        respect_negation=True,
    ),
    DetectionRule(
        rule_id="secrecy_demand",
        title="Secrecy / Isolation Demand",
        weight=15,
        severity="medium",
        category="Digital Arrest Scam",
        explanation=(
            "Instructing you NOT to inform family, friends, or local police isolates you "
            "from trusted people who would recognize the scam."
        ),
        patterns=(
            r"\b(?:do\s+not|don'?t|never)\s+(?:tell|inform|contact|call|discuss\s+with|share\s+with)\s+(?:anyone|anybody|your\s+family|family|friends|relatives|parents|local\s+police|bank)\b",
            r"\bkeep\s+(?:this|it|everything|the\s+matter)\s+(?:a\s+)?(?:secret|confidential|between\s+us|private)\b",
            r"\bunder\s+(?:rbi|court|police|cbi|supreme\s+court)\s+confidentiality\b",
            r"(?:ಯಾರಿಗೂ\s*ಹೇಳಬೇಡಿ|ಕುಟುಂಬದವರಿಗೆ\s*ತಿಳಿಸಬೇಡಿ|ರಹಸ್ಯವಾಗಿಡಿ)",
            r"(?:किसी\s*को\s*(?:मत|न)\s*बताएं|परिवार\s*को\s*(?:मत|न)\s*बताएं|गोपनीय\s*रखें)",
            r"\b(?:kisi\s+ko\s+mat\s+bata(?:o|na|iye)|yarigu\s+helabedi|rahasya(?:vagi|rakho))\b",
        ),
        respect_negation=False,
    ),
    DetectionRule(
        rule_id="urgency_pressure",
        title="Artificial Urgency / Time Pressure",
        weight=10,
        severity="low",
        category="Social Engineering",
        explanation=(
            "Time-pressure tactics ('within 2 hours', 'final warning', 'expires today') push "
            "victims to act emotionally before verifying the claim."
        ),
        patterns=(
            r"\b(?:urgent(?:ly)?|immediately|right\s+now|act\s+now|asap|final\s+(?:warning|notice)|last\s+chance|expires?\s+(?:today|tonight|soon|in\s+\d+\s*(?:min|hour|hr))|within\s+\d+\s*(?:minutes?|mins?|hours?|hrs?)|limited\s+(?:slots?|seats?|time|period)|hurry\s+up|tonight\s+at)\b",
            r"(?:ತಕ್ಷಣ|ಈಗಲೇ|ಕೊನೆಯ\s*ಎಚ್ಚರಿಕೆ|ಕೊನೆಯ\s*ಅವಕಾಶ|ಇಂದು\s*ರಾತ್ರಿ)",
            r"(?:तुरंत|अंतिम\s*चेतावनी|अभी\s*करें|आखिरी\s*मौका|24\s*घंटे\s*में|जल्दी\s*करें)",
            r"\b(?:turant|jaldi|abhi|takshana|egale|koneya\s+avaka?sha)\b",
        ),
        respect_negation=False,
    ),
)


# ---------------------------------------------------------------------------
# 3. Cross-Sentence Semantic Signal Slots (Evaluated ONLY on non-defensive sentences!)
# ---------------------------------------------------------------------------
CONTEXT_SLOTS: dict[str, tuple[str, ...]] = {
    "job_or_internship_offer": (
        r"\b(?:internship|intern|job\s+offer|paid\s+role|stipend|placement|recruitment|hiring|selected\s+for|shortlisted\s+for|offer\s+letter|campus\s+drive|career\s+opportunity|position|joining\s+letter|selected\s+candidate|monthly\s+salary|salary\s+package|work\s*from\s*home|wfh|home[\s-]*based\s+(?:typing|data\s+entry|work|job)|part[\s-]*time\s+job|freelance\s+role)\b",
        r"(?:ಇಂಟರ್ನ್\s*ಶಿಪ್|ನೌಕರಿ|ಕೆಲಸ|ವೇತನ|ಸ್ಟೈಪೆಂಡ್|ಆಯ್ಕೆಯಾಗಿದ್ದೀರಿ|ನೇಮಕಾತಿ)",
        r"(?:इंटर्नशिप|नौकरी|जॉब|वेतन|स्टाइपेंड|सैलरी|चयनित|सिलेक्शन|प्लेसमेंट|भर्ती)",
        r"\b(?:naukri|stipend|kelasa|ayke|chayanit)\b",
    ),
    "upfront_fee_or_payment": (
        rf"\b(?:pay|transfer|send|deposit|remit|submit|clear|recharge|bharo|jama\s*karo|katti|kattu|kalisi|pavati)\b.{{0,55}}\b(?:fee|fees|charge|charges|deposit|amount|payment|registration|confirmation|processing|training|software|kit|refundable|security|duty|tax|gst|clearance|activation|file|insurance|advance|unlock|release|{AMOUNT})\b",
        rf"\b(?:refundable|registration|confirmation|processing|training|software|kit|joining|onboarding|security|documentation|activation|release|clearance|verification|file|insurance|courier|redelivery|customs|delivery|advance|gst|tax)\s*(?:fee|fees|charge|charges|deposit|duty|payment|amount)\b",
        rf"\b(?:{AMOUNT})\s*(?:refundable|registration|deposit|fee|charge|processing|advance|security|tax|gst)\b",
        r"(?:ಶುಲ್ಕ|ಠೇವಣಿ|ಪಾವತಿಸಿ|ಹಣ\s*ಕಟ್ಟಿ|ನೋಂದಣಿ\s*ಶುಲ್ಕ|ವರ್ಗಾಯಿಸಿ)",
        r"(?:फीस|शुल्क|जमा\s*करें|भुगतान|डिपॉजिट|पंजीकरण\s*शुल्क|रजिस्ट्रेशन\s*फीस|ट्रांसफर\s*करें)",
    ),
    "prize_or_reward": (
        r"\b(?:lottery|prize|jackpot|lucky\s+draw|winner|you\s+won|have\s+won|kbc|bumper\s+reward|gift\s+voucher|cash\s+prize|mega\s+draw|cashback\s+won|congratulations.{0,30}won)\b",
        r"(?:ಲಾಟರಿ|ಬಹುಮಾನ|ಲಕ್ಕಿ\s*ಡ್ರಾ|ಗೆದ್ದಿದ್ದೀರಿ)",
        r"(?:लॉटरी|इनाम|पुरस्कार|लकी\s*ड्रॉ|जीते\s*हैं)",
        r"\b(?:inaam|bahumana|geddiddiri|jeeta)\b",
    ),
    "scholarship_offer": (
        r"\b(?:scholarship|fellowship|tuition\s+grant|education\s+grant|merit\s+award|student\s+grant|stipend\s+scheme)\b",
        r"(?:ವಿದ್ಯಾರ್ಥಿವೇತನ|ಸ್ಕಾಲರ್\s*ಶಿಪ್)",
        r"(?:छात्रवृत्ति|स्कॉलरशिप)",
        r"\b(?:vidyarthi\s+vetana|chhatravritti)\b",
    ),
    "investment_or_crypto": (
        r"\b(?:invest(?:ment|ing|or)?|trading|traders?|stock\s+tips?|share\s+market|ipo|mutual\s+fund|forex|portfolio|crypto(?:currency)?|bitcoin|btc|ethereum|eth|usdt|binance|token|mining|earning\s+from\s+home|earn\s+from\s+home|guaranteed?\s+returns?|assured\s+profit|double\s+(?:your\s+)?money|triple\s+(?:your\s+)?money|daily\s+(?:income|profit)|weekly\s+profit|vip\s+group|high\s+roi|risk[\s-]*free\s+profit)\b",
        r"(?:ಹೂಡಿಕೆ|ಟ್ರೇಡಿಂಗ್|ಕ್ರಿಪ್ಟೋ|ಖಚಿತ\s*ಲಾಭ|ಹಣ\s*(?:ದ್ವಿಗುಣ|ತ್ರಿಗುಣ)|ಷೇರು\s*ಮಾರುಕಟ್ಟೆ|ಮನೆಯಿಂದಲೇ\s*ಸಂಪಾದನೆ)",
        r"(?:निवेश|ट्रेडिंग|क्रिप्टो|बिटकॉइन|गारंटीड?\s*रिटर्न|पैसा\s*(?:डबल|ट्रिपल|दोगुना|तिगुना)|पक्का\s*मुनाफा|शेयर\s*बाजार|घर\s*बैठे\s*कमा)",
        r"\b(?:nivesh|munafa|hoodike|labha|dviguna|triguna|trading|crypto|ghar\s+baithe\s+kama)\b",
    ),
    "crypto_specific": (
        r"\b(?:crypto(?:currency)?|bitcoin|btc|ethereum|eth|usdt|binance|airdrop|defi|mining\s+pool|blockchain\s+profit|token\s+presale)\b",
        r"(?:ಕ್ರಿಪ್ಟೋ|ಬಿಟ್\s*ಕಾಯಿನ್|USDT)",
        r"(?:क्रिप्टो|बिटकॉइन|USDT)",
    ),
    "guaranteed_returns": (
        rf"\b(?:guarantee(?:s|d)?|assure(?:s|d)?|promise(?:s|d)?|fixed|100%|zero[\s-]*risk|no[\s-]*risk|risk[\s-]*free|zero[\s-]*loss|no[\s-]*loss|without\s+(?:any\s+)?(?:risk|loss|possibility\s+of\s+loss|chance\s+of\s+loss)|no\s+(?:possibility|chance|risk)\s+of\s+(?:losing|loss)|cannot\s+lose|sure[\s-]*shot|{MULTIPLIER_EXPR})\b",
        r"(?:ಖಚಿತ|100%|ದ್ವಿಗುಣ|ತ್ರಿಗುಣ|ಎರಡು\s*ಪಟ್ಟು|ಮೂರು\s*ಪಟ್ಟು|ಶೂನ್ಯ\s*ರಿಸ್ಕ್|ರಿಸ್ಕ್\s*ಇಲ್ಲ|ನಷ್ಟ(?:ದ\s*ಸಾಧ್ಯತೆ)?\s*ಇಲ್ಲ)",
        r"(?:गारंटीड?|पक्का|100%|डबल|ट्रिपल|दोगुना|तिगुना|जीरो\s*रिस्क|बिना\s*रिस्क|नुकसान.{0,15}नहीं|कोई\s*लॉस\s*नहीं)",
        r"\b(?:guaranteed?|pakka|double|triple|doguna|tiguna|dviguna|triguna|mooru\s+pattu|eradu\s+pattu|nuksa?n\s+(?:nahi|nahin|zero)|koi\s+loss\s+nahi|nashta\s+(?:illa|aguvudilla))\b",
    ),
    "short_term_period": (
        rf"\b{SHORT_PERIOD_EXPR}\b",
        r"(?:ಪ್ರತಿದಿನ|ದೈನಂದಿನ|(?:ಒಂದು|ಎರಡು|ಮೂರು|ಐದು|ಏಳು|\d+)\s*(?:ದಿನ|ಗಂಟೆ|ವಾರ))",
        r"(?:प्रतिदिन|रोजाना|दैनिक|(?:एक|दो|तीन|चार|पांच|सात|\d+)\s*(?:दिन|घंटे|हफ्ते|सप्ताह))",
        r"\b(?:pratidina|rojana|daily|ek|do|teen|chaar|paanch|saat|ondu|eradu|mooru|aidu|elu|\d+)\s*(?:din|dino|ghante|hafta|hafte|dina|gante|vara|days?|hours?|weeks?)\b",
    ),
    "authority_impersonation": (
        r"\b(?:police|cbi|ed|enforcement\s+directorate|ncb|narcotics|customs|trai|rbi|sebi|income\s+tax|court|supreme\s+court|cyber\s+cell|crime\s+branch|traffic\s+police|inspector|commissioner|parivahan|uidai)\b",
        r"(?:ಪೊಲೀಸ್|ಸಿಬಿಐ|ಕಸ್ಟಮ್ಸ್|ಸೈಬರ್\s*ಸೆಲ್|ಟ್ರಾಯ್)",
        r"(?:पुलिस|सीबीआई|कस्टम|ईडी|ट्राई|कोर्ट)",
    ),
    "threat_or_coercion": (
        r"\b(?:arrest|warrant|fir|case\s+registered|legal\s+action|jail|seized|money\s+laundering|blocked|suspended|deactivated|frozen|disconnected|cut\s+off|terminated|closed|blacklist(?:ed)?|penalty|prosecution|court\s+summon|confiscated)\b",
        r"(?:ಬಂಧನ|ವಾರಂಟ್|ಬ್ಲಾಕ್|ಸ್ಥಗಿತ|ಕಡಿತ|ಬಂದ್|ವಶ|ಕಾನೂನು\s*ಕ್ರಮ|ಕೇಸ್)",
        r"(?:गिरफ्तार|वारंट|ब्लॉक|बंद|सस्पेंड|काट|जब्त|कानूनी\s*कार्रवाई|केस|एफआईआर)",
        r"\b(?:giraftar|band\s*ho|bandh\s*agutte|block\s*agutte|cut\s*agutte|kat\s*jayeg)\b",
    ),
    "account_or_kyc": (
        r"\b(?:kyc|e-?kyc|re-?kyc|bank\s+account|account|pan\s+card|aadhaar|sim\s+card|debit\s+card|credit\s+card|upi|wallet|net\s*banking|atm\s+card)\b",
        r"(?:ಕೆವೈಸಿ|ಖಾತೆ|ಆಧಾರ್|ಪ್ಯಾನ್|ಸಿಮ್|ಕಾರ್ಡ್)",
        r"(?:केवाईसी|खाता|अकाउंट|आधार|पैन|सिम|कार्ड)",
        r"\b(?:khata|khate|kyc)\b",
    ),
    "verification_or_credential_ask": (
        r"\b(?:verify|update|confirm|click|tap\s+(?:the\s+)?link|open\s+(?:the\s+)?link|visit\s+http|share\s+(?:your\s+)?otp|otp|upi\s*pin|cvv|password|mpin|login|submit\s+details|scan\s+(?:this\s+)?qr|approve\s+request)\b",
        r"(?:ಪರಿಶೀಲಿಸಿ|ಅಪ್\s*ಡೇಟ್|ಕ್ಲಿಕ್|ಲಿಂಕ್|ಒಟಿಪಿ|ಪಿನ್|ಪಾಸ್\s*ವರ್ಡ್)",
        r"(?:सत्यापित|अपडेट|क्लिक|लिंक|ओटीपी|पिन|पासवर्ड)",
        r"\b(?:otp|pin|verify|update|link|click)\b",
    ),
    "refund_or_credit_claim": (
        r"\b(?:refund|revers(?:e|al)|cashback|excess\s+payment|wrong(?:ly)?\s+(?:sent|transferred)|mistakenly\s+(?:sent|transferred)|receive\s+(?:your\s+)?(?:money|amount|refund|advance|payment)|claim\s+(?:your\s+)?(?:refund|cashback|credit)|pending\s+refund)\b",
        r"(?:ರೀಫಂಡ್|ಕ್ಯಾಶ್\s*ಬ್ಯಾಕ್|ಹಣ\s*ವಾಪಸ್|ಸ್ವೀಕರಿಸಿ)",
        r"(?:रिफंड|कैशबैक|वापस|प्राप्त\s*करें)",
    ),
    "loan_offer": (
        r"\b(?:instant\s+loan|personal\s+loan|business\s+loan|pre[\s-]*approved\s+loan|loan\s+approved|loan\s+sanctioned|zero\s+cibil|no\s+cibil|low\s+interest\s+loan|quick\s+loan)\b",
        r"(?:ಸಾಲ|ಲೋನ್)",
        r"(?:लोन|ऋण)",
        r"\b(?:loan|sala)\b",
    ),
    "govt_benefit_claim": (
        r"\b(?:pm\s+(?:yojana|scheme|kisan|mudra|awas|relief)|government\s+(?:scheme|grant|subsidy|benefit)|free\s+laptop|sarkari\s+yojana|dbt\s+payment|welfare\s+scheme|subsidy\s+approved)\b",
        r"(?:ಸರ್ಕಾರಿ\s*ಯೋಜನೆ|ಸಬ್ಸಿಡಿ|ಉಚಿತ\s*ಲ್ಯಾಪ್\s*ಟಾಪ್)",
        r"(?:सरकारी\s*योजना|सब्सिडी|फ्री\s*लैपटॉप|पीएम\s*योजना)",
    ),
    "shopping_lure": (
        r"\b(?:(?:8[0-9]|9[0-9])\s*%\s*off|mega\s+flash\s+sale|flash\s+sale|clearance\s+sale|unbelievable\s+deal|limited\s+time\s+deal)\b",
        r"(?:ರಿಯಾಯಿತಿ|ಫ್ಲ್ಯಾಶ್\s*ಸೇಲ್)",
        r"(?:छूट|फ्लैश\s*सेल)",
    ),
    "prepaid_only": (
        r"\b(?:prepaid\s+(?:upi\s+)?only|no\s+cod|no\s+cash\s+on\s+delivery|upi\s+only|advance\s+payment\s+only|online\s+pay\s+only)\b",
        r"(?:COD\s*ಇಲ್ಲ|ಮುಂಗಡ\s*ಪಾವತಿ)",
        r"(?:प्रीपेड|कैश\s*ऑन\s*डिलीवरी\s*नहीं|सीओडी\s*नहीं)",
    ),
    "courier_context": (
        r"\b(?:parcel|package|courier|shipment|consignment|fedex|dhl|bluedart|india\s+post|delhivery|redelivery|customs\s+clearance|delivery\s+failed|address\s+incomplete)\b",
        r"(?:ಪಾರ್ಸೆಲ್|ಕೊರಿಯರ್|ಡೆಲಿವರಿ)",
        r"(?:पार्सल|कूरियर|डिलीवरी)",
    ),
    "utility_bill_context": (
        r"\b(?:electricity|power\s+supply|eb\s+bill|bescom|msedcl|tata\s+power|bijli|vidyut|power\s+bill|meter\s+bill|bill\s+not\s+updated|unpaid\s+bill)\b",
        r"(?:ವಿದ್ಯುತ್|ಕರೆಂಟ್|ಬಿಲ್)",
        r"(?:बिजली|पावर|बिल)",
    ),
    "traffic_challan_context": (
        r"\b(?:e[\s-]*challan|traffic\s+challan|traffic\s+fine|challan|parivahan|traffic\s+violation|pending\s+fine|vehicle\s+fine)\b",
        r"(?:ಚಲನ್|ಟ್ರಾಫಿಕ್\s*ದಂಡ)",
        r"(?:चालान|ट्रैफिक\s*जुर्माना)",
    ),
    "customer_care_context": (
        r"\b(?:customer\s+care|customer\s+support|helpline|helpdesk|support\s+executive|toll[\s-]*free|call\s+(?:our\s+)?officer)\b",
        r"(?:ಕಸ್ಟಮರ್\s*ಕೇರ್|ಸಹಾಯವಾಣಿ)",
        r"(?:कस्टमर\s*केयर|हेल्पलाइन)",
    ),
    "remote_access_context": (
        r"\b(?:anydesk|teamviewer|quicksupport|rustdesk|remote\s+access|remote\s+control|screen\s*shar(?:e|ing)|share\s+(?:your\s+)?screen)\b",
        r"(?:ಎನಿಡೆಸ್ಕ್|ಸ್ಕ್ರೀನ್\s*ಶೇರ್)",
        r"(?:एनीडेस्क|स्क्रीन\s*शेयर)",
    ),
    "social_impersonation_context": (
        r"\b(?:hospital\s+emergency|medical\s+emergency|accident|stuck\s+(?:at|in)|lost\s+(?:my\s+)?wallet|upi\s+limit|can'?t\s+take\s+calls?|don'?t\s+call|mic\s+broken|return\s+(?:tonight|tomorrow|by\s+evening))\b",
        r"(?:ಆಸ್ಪತ್ರೆ|ತುರ್ತು|ಕರೆ\s*ಮಾಡಬೇಡಿ|ನಾಳೆ\s*ವಾಪಸ್)",
        r"(?:अस्पताल|इमरजेंसी|कॉल\s*मत|कल\s*वापस)",
    ),
    "task_context": (
        r"\b(?:like\s+videos?|rate\s+hotels?|subscribe\s+channels?|review\s+products?|prepaid\s+task|vip\s+task|daily\s+task|commission\s+task|telegram\s+group)\b",
        r"(?:ವಿಡಿಯೋ\s*ಲೈಕ್|ಹೋಟೆಲ್\s*ರೇಟ್|ಟಾಸ್ಕ್|ಕಮಿಷನ್)",
        r"(?:वीडियो\s*लाइक|होटल\s*रेट|टास्क|कमीशन)",
    ),
    "upi_action_context": (
        r"\b(?:scan\s+(?:this\s+|the\s+)?qr|upi\s*pin|collect\s+request|approve\s+(?:the\s+|this\s+)?(?:upi\s+)?(?:collect|payment|request)|enter\s+(?:your\s+)?pin|(?:pay|send)\s+(?:rs\.?|₹|inr)?\s*(?:1|2|5|10|20)\b(?:\s+via\s+upi)?)\b",
        r"(?:QR|ಸ್ಕ್ಯಾನ್|UPI\s*ಪಿನ್)",
        r"(?:QR|स्कैन|यूपीआई\s*पिन|UPI\s*PIN)",
    ),
    "telegram_lure": (
        r"\b(?:join\s+(?:our\s+)?telegram|telegram\s+(?:group|channel|hr|link)|whatsapp\s+hr)\b",
        r"(?:ಟೆಲಿಗ್ರಾಮ್\s*ಗ್ರೂಪ್)",
        r"(?:टेलीग्राम\s*ग्रुप|टेलीग्राम\s*पर)",
    ),
    "money_ask_simple": (
        rf"\b(?:send|transfer|pay|lend|borrow|gpay|phonepe|paytm|upi|bhej|kalisi)\b.{{0,35}}\b(?:{AMOUNT}|money|cash|paise|hana|rupees|urgently|right\s+now)\b",
        r"(?:ಹಣ\s*ಕಳುಹಿಸಿ|ಕಳಿಸಿ|ವರ್ಗಾಯಿಸಿ)",
        r"(?:पैसे\s*भेज|रुपये\s*भेज|ट्रांसफर\s*कर)",
    ),
}


# ---------------------------------------------------------------------------
# 4. Cross-Sentence Contextual Combination Rules
# ---------------------------------------------------------------------------
CONTEXT_COMBINATIONS: tuple[ContextCombination, ...] = (
    ContextCombination(
        rule_id="ctx_job_upfront_fee",
        title="Job / Internship Offer Combined with Upfront Fee Request",
        weight=48,
        severity="high",
        category="Fake Internship & Recruitment Scam",
        required_slots=("job_or_internship_offer", "upfront_fee_or_payment"),
        explanation=(
            "The message pairs an employment, internship, or stipend selection offer with a request "
            "for an upfront or refundable registration/confirmation fee. Legitimate employers never "
            "charge candidates money to confirm a position."
        ),
        supersedes=("fake_internship_recruitment", "upfront_fee_demand"),
    ),
    ContextCombination(
        rule_id="ctx_scholarship_fee",
        title="Scholarship Offer Combined with Fee / Deposit Request",
        weight=46,
        severity="high",
        category="Fake Scholarship Scam",
        required_slots=("scholarship_offer", "upfront_fee_or_payment"),
        explanation=(
            "Combining a scholarship or education grant announcement with an upfront registration, "
            "processing, or refundable fee is a classic student-targeted advance-fee scam."
        ),
        supersedes=("fake_scholarship_scam", "upfront_fee_demand"),
    ),
    ContextCombination(
        rule_id="ctx_prize_fee",
        title="Prize / Lottery Announcement Combined with Charge or Fee",
        weight=46,
        severity="high",
        category="Lottery & Prize Scam",
        required_slots=("prize_or_reward", "upfront_fee_or_payment"),
        explanation=(
            "Announcing an unexpected prize/lottery and asking for a processing fee, GST, tax, "
            "or release charge is a classic advance-fee lottery scam."
        ),
        supersedes=("lottery_reward_claim", "upfront_fee_demand"),
    ),
    ContextCombination(
        rule_id="ctx_crypto_deposit",
        title="Cryptocurrency Scheme Combined with Guaranteed Return / Deposit",
        weight=48,
        severity="high",
        category="Cryptocurrency Investment Scam",
        required_slots=("crypto_specific", "guaranteed_returns"),
        explanation=(
            "Promising guaranteed, fixed, or doubled returns in cryptocurrency or USDT is a major "
            "indicator of a crypto investment scam."
        ),
        supersedes=("crypto_investment_scam", "investment_guarantee"),
    ),
    ContextCombination(
        rule_id="ctx_investment_deposit",
        title="Investment / Trading Offer Combined with Guaranteed Return / Zero Risk",
        weight=46,
        severity="high",
        category="Fake Investment & Trading Scam",
        required_slots=("investment_or_crypto", "guaranteed_returns"),
        explanation=(
            "No legitimate trading platform or advisor guarantees fixed high returns, zero risk, "
            "or doubled money. Always verify SEBI registration before investing."
        ),
        supersedes=("investment_guarantee",),
    ),
    ContextCombination(
        rule_id="ctx_loan_advance_fee",
        title="Loan Approval Combined with Advance Charge / Processing Fee",
        weight=44,
        severity="high",
        category="Loan Application Scam",
        required_slots=("loan_offer", "upfront_fee_or_payment"),
        explanation=(
            "Legitimate banks and NBFCs deduct approved processing fees transparently from loan "
            "documents/disbursal — they do not demand upfront UPI deposits to release a loan."
        ),
        supersedes=("loan_app_scam", "upfront_fee_demand"),
    ),
    ContextCombination(
        rule_id="ctx_govt_benefit_fee",
        title="Government Scheme / Subsidy Combined with Fee or Verification Ask",
        weight=42,
        severity="high",
        category="Fake Government Benefit Scheme",
        required_slots=("govt_benefit_claim", "upfront_fee_or_payment"),
        explanation=(
            "Genuine government benefit schemes never charge personal UPI registration or release fees."
        ),
        supersedes=("govt_benefit_scam", "upfront_fee_demand"),
    ),
    ContextCombination(
        rule_id="ctx_courier_fee",
        title="Courier / Parcel Notice Combined with Payment or Fee Demand",
        weight=36,
        severity="high",
        category="Courier & Parcel Scam",
        required_slots=("courier_context", "upfront_fee_or_payment"),
        explanation=(
            "Unexpected courier messages demanding redelivery fees, customs duties, or clearance "
            "payments are frequently used to steal card details or extort money."
        ),
        supersedes=("fake_courier_customs", "upfront_fee_demand"),
    ),
    ContextCombination(
        rule_id="ctx_utility_threat",
        title="Electricity / Utility Bill Combined with Disconnection Threat",
        weight=42,
        severity="high",
        category="Electricity Bill Disconnection Scam",
        required_slots=("utility_bill_context", "threat_or_coercion"),
        explanation=(
            "Threatening immediate power disconnection over SMS/WhatsApp is a widespread scam "
            "tactic to make victims call fake officers or install malicious apps."
        ),
        supersedes=("electricity_disconnection_scam", "account_blocking_threat"),
    ),
    ContextCombination(
        rule_id="ctx_challan_pressure",
        title="Traffic Challan Combined with Payment / Fee",
        weight=36,
        severity="medium",
        category="Fake Traffic Challan Scam",
        required_slots=("traffic_challan_context", "upfront_fee_or_payment"),
        explanation=(
            "Verify traffic challans only on the official Parivahan portal (echallan.parivahan.gov.in) "
            "rather than paying through SMS/WhatsApp links."
        ),
        supersedes=("traffic_challan_scam", "upfront_fee_demand"),
    ),
    ContextCombination(
        rule_id="ctx_challan_threat",
        title="Traffic Challan / Violation Combined with Suspension Threat",
        weight=36,
        severity="medium",
        category="Fake Traffic Challan Scam",
        required_slots=("traffic_challan_context", "threat_or_coercion"),
        explanation=(
            "Threatening RC or driving-license suspension over SMS/WhatsApp pushes victims to click "
            "phishing links or install malicious challan APKs. Always check echallan.parivahan.gov.in directly."
        ),
        supersedes=("traffic_challan_scam",),
    ),
    ContextCombination(
        rule_id="ctx_refund_payment",
        title="Refund / Credit Claim Combined with PIN, QR, or Payment Action",
        weight=44,
        severity="high",
        category="UPI Payment & Refund Scam",
        required_slots=("refund_or_credit_claim", "upi_action_context"),
        explanation=(
            "Receiving a refund or cashback NEVER requires scanning a QR code, approving a collect "
            "request, or entering your UPI PIN. Doing so sends money OUT of your account."
        ),
        supersedes=("upi_refund_scam",),
    ),
    ContextCombination(
        rule_id="ctx_social_money_ask",
        title="Emergency / Impersonation Context Combined with Money Request",
        weight=42,
        severity="high",
        category="Social Media Impersonation",
        required_slots=("social_impersonation_context", "money_ask_simple"),
        explanation=(
            "Urgent money requests citing hospitals, UPI limits, or inability to take calls strongly "
            "suggest a hacked or cloned friend account. Call them directly on their saved number first."
        ),
        supersedes=("social_media_impersonation",),
    ),
    ContextCombination(
        rule_id="ctx_account_verify",
        title="Account Suspension Threat Combined with Verification / Credential Ask",
        weight=38,
        severity="high",
        category="Banking & KYC Phishing",
        required_slots=("account_or_kyc", "threat_or_coercion", "verification_or_credential_ask"),
        explanation=(
            "Pairing an account/SIM/KYC blocking threat with a request to click a link, verify, or "
            "share OTP/PIN is a classic banking phishing pattern."
        ),
        supersedes=("account_blocking_threat",),
    ),
    ContextCombination(
        rule_id="ctx_authority_threat",
        title="Authority Impersonation Combined with Legal Threat / Coercion",
        weight=38,
        severity="high",
        category="Digital Arrest Scam",
        required_slots=("authority_impersonation", "threat_or_coercion"),
        explanation=(
            "Impersonating law enforcement, courts, or regulators alongside arrest, seizure, or "
            "money-laundering threats is a major coercion tactic used in digital arrest scams."
        ),
        supersedes=("govt_impersonation_threat",),
    ),
    ContextCombination(
        rule_id="ctx_task_deposit",
        title="Task-Based Earning Combined with Upfront Deposit / Fee",
        weight=44,
        severity="high",
        category="Task-Based Earning Scam",
        required_slots=("task_context", "upfront_fee_or_payment"),
        explanation=(
            "Online tasks that require you to deposit or recharge your own money to unlock "
            "commissions are almost always prepaid task scams."
        ),
        supersedes=("task_based_earning_scam", "upfront_fee_demand"),
    ),
    ContextCombination(
        rule_id="ctx_task_telegram",
        title="Simple Task Earning Lure Combined with Telegram / Messaging Group",
        weight=36,
        severity="medium",
        category="Task-Based Earning Scam",
        required_slots=("task_context", "telegram_lure"),
        explanation=(
            "Moving recruits to Telegram/WhatsApp groups for paid liking, rating, or review tasks "
            "is the primary entry point for prepaid task scams."
        ),
        supersedes=("task_based_earning_scam",),
    ),
    ContextCombination(
        rule_id="ctx_customer_care_remote",
        title="Customer Care Context Combined with Remote Access / Screen Sharing",
        weight=44,
        severity="high",
        category="Fake Customer Care Scam",
        required_slots=("customer_care_context", "remote_access_context"),
        explanation=(
            "Genuine support teams never ask customers to install AnyDesk/TeamViewer or share their "
            "screen to process refunds, KYC, or complaints."
        ),
        supersedes=("fake_customer_care",),
    ),
    ContextCombination(
        rule_id="ctx_shopping_prepaid",
        title="Extreme Shopping Discount Combined with Prepaid-Only Requirement",
        weight=36,
        severity="medium",
        category="Fake Online Shopping Scam",
        required_slots=("shopping_lure", "prepaid_only"),
        explanation=(
            "Extreme flash-sale discounts requiring irreversible prepaid UPI payment with no Cash on "
            "Delivery strongly indicate a fake shopping store."
        ),
        supersedes=("fake_shopping_offer",),
    ),
)
