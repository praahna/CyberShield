"""On-demand Multilingual PDF Risk Assessment Report generator (EN / KN / HI).

PRIVACY BY DESIGN:
Excludes raw submitted messages, URLs, screenshots, or audio transcripts
by default so downloaded reports are safe to share.

Supports English, Kannada, and Hindi headings/labels and registers a local
Unicode Indic font (Nirmala.ttc on Windows) when available so non-Latin
characters render instead of blank boxes.
"""

from io import BytesIO
from app.utils.datetime_ist import format_ist_datetime, utc_now
from pathlib import Path
from typing import Any
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_UNICODE_FONT_NAME: str | None = None
_FONT_CHECKED = False


def _get_unicode_font() -> tuple[str, str]:
    """Register an Indic-capable TrueType font once if available; else fall back to Helvetica."""
    global _UNICODE_FONT_NAME, _FONT_CHECKED
    if not _FONT_CHECKED:
        _FONT_CHECKED = True
        candidates = [
            (r"C:\Windows\Fonts\Nirmala.ttc", 0),
            (r"/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf", None),
            (r"/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf", None),
        ]
        for path_str, subidx in candidates:
            p = Path(path_str)
            if p.exists():
                try:
                    kwargs = {"subfontIndex": subidx} if subidx is not None else {}
                    pdfmetrics.registerFont(TTFont("CSUnicode", str(p), **kwargs))
                    _UNICODE_FONT_NAME = "CSUnicode"
                    break
                except Exception:
                    continue
    if _UNICODE_FONT_NAME:
        return _UNICODE_FONT_NAME, _UNICODE_FONT_NAME
    return "Helvetica", "Helvetica-Bold"


_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "title": "CyberShield — Indicative Risk Assessment Report",
        "privacy": "Privacy Note: Raw submitted content is intentionally excluded from this report.",
        "generated": "Generated on",
        "type": "Assessment Type",
        "level": "Risk Level",
        "score": "Indicative Score",
        "category": "Suspected Category",
        "signs_heading": "Detected Warning Signs",
        "summary_heading": "Plain-Language Summary",
        "summary_high": "Strong scam warning signs were detected. Pause immediately, do not share money or personal codes, and follow the steps below.",
        "summary_med": "Some warning signs were found. Do not act under pressure — verify independently using official channels first.",
        "summary_low": "Few or no strong warning signs were detected. Stay cautious because new scams can still appear safe.",
        "summary_unable": "There was not enough readable information to assess this item safely.",
        "tech_heading": "Technical Reference (Rule Details)",
        "col_ind": "Warning Sign",
        "col_sev": "Level",
        "col_wt": "Points",
        "col_exp": "Why It Matters",
        "no_signs": "No strong rule-based warning signs were recorded. Absence of warning signs does not guarantee safety.",
        "rec_heading": "Recommended Safety Actions",
        "em_heading": "Emergency Reporting (India)",
        "em_body": (
            "• Financial Cyber Fraud Helpline: <b>1930</b> (report immediately, even if hours or days have passed)<br/>"
            "• Immediate Physical Danger / Police Emergency: <b>112</b><br/>"
            "• Official Reporting Portal: <b>https://cybercrime.gov.in/</b><br/>"
            "• Contact your bank through its official app or card-back number if money was transferred."
        ),
        "disc_title": "Limitations & Disclaimer:",
        "disc_tail": "CyberShield is an educational cybersecurity awareness tool and does not guarantee safety.",
        "levels": {
            "Low Risk": "Low Risk",
            "Medium Risk": "Medium Risk",
            "High Risk": "High Risk",
            "Unable to Assess": "Unable to Assess",
        },
    },
    "kn": {
        "title": "CyberShield — ಸೂಚನಾತ್ಮಕ ಅಪಾಯ ಮೌಲ್ಯಮಾಪನ ವರದಿ",
        "privacy": "ಗೌಪ್ಯತಾ ಸೂಚನೆ: ನೀವು ಸಲ್ಲಿಸಿದ ಮೂಲ ಸಂದೇಶ/URL ಅನ್ನು ಈ ವರದಿಯಿಂದ ಹೊರಗಿಡಲಾಗಿದೆ.",
        "generated": "ತಯಾರಿಸಿದ ಸಮಯ",
        "type": "ಮೌಲ್ಯಮಾಪನ ವಿಧ",
        "level": "ಅಪಾಯ ಮಟ್ಟ",
        "score": "ಸೂಚನಾತ್ಮಕ ಅಂಕ",
        "category": "ಶಂಕಿತ ವಿಭಾಗ",
        "signs_heading": "ಪತ್ತೆಯಾದ ಎಚ್ಚರಿಕೆ ಚಿಹ್ನೆಗಳು",
        "summary_heading": "ಸರಳ ವಿವರಣೆ",
        "summary_high": "ಬಲವಾದ ವಂಚನೆಯ ಎಚ್ಚರಿಕೆ ಚಿಹ್ನೆಗಳು ಕಂಡುಬಂದಿವೆ. ತಕ್ಷಣ ನಿಲ್ಲಿ, ಹಣ ಅಥವಾ OTP ಹಂಚಿಕೊಳ್ಳಬೇಡಿ ಮತ್ತು ಕೆಳಗಿನ ಕ್ರಮಗಳನ್ನು ಅನುಸರಿಸಿ.",
        "summary_med": "ಕೆಲವು ಎಚ್ಚರಿಕೆ ಚಿಹ್ನೆಗಳು ಕಂಡುಬಂದಿವೆ. ಒತ್ತಡದಲ್ಲಿ ಕ್ರಮ ಕೈಗೊಳ್ಳಬೇಡಿ — ಮೊದಲು ಅಧಿಕೃತ ಮೂಲದಿಂದ ಪರಿಶೀಲಿಸಿ.",
        "summary_low": "ಬಲವಾದ ಎಚ್ಚರಿಕೆ ಚಿಹ್ನೆಗಳು ಕಂಡುಬಂದಿಲ್ಲ. ಆದರೂ ಜಾಗರೂಕರಾಗಿರಿ, ಏಕೆಂದರೆ ಇದು ಸಂಪೂರ್ಣ ಸುರಕ್ಷತೆಯ ಭರವಸೆಯಲ್ಲ.",
        "summary_unable": "ಇದನ್ನು ಸುರಕ್ಷಿತವಾಗಿ ಮೌಲ್ಯಮಾಪನ ಮಾಡಲು ಸಾಕಷ್ಟು ಸ್ಪಷ್ಟ ಮಾಹಿತಿ ಇರಲಿಲ್ಲ.",
        "tech_heading": "ತಾಂತ್ರಿಕ ವಿವರಗಳು (ನಿಯಮ ಉಲ್ಲೇಖ)",
        "col_ind": "ಎಚ್ಚರಿಕೆ ಚಿಹ್ನೆ",
        "col_sev": "ಮಟ್ಟ",
        "col_wt": "ಅಂಕ",
        "col_exp": "ವಿವರಣೆ",
        "no_signs": "ಯಾವುದೇ ಬಲವಾದ ಎಚ್ಚರಿಕೆ ಚಿಹ್ನೆಗಳು ಪತ್ತೆಯಾಗಿಲ್ಲ. ಆದರೆ ಇದು ಸಂಪೂರ್ಣ ಸುರಕ್ಷತೆಯ ಭರವಸೆಯಲ್ಲ.",
        "rec_heading": "ಶಿಫಾರಸು ಮಾಡಲಾದ ಸುರಕ್ಷತಾ ಕ್ರಮಗಳು",
        "em_heading": "ತುರ್ತು ವರದಿ (ಭಾರತ)",
        "em_body": (
            "• ಹಣಕಾಸು ಸೈಬರ್ ವಂಚನೆ ಸಹಾಯವಾಣಿ: <b>1930</b> (ಗಂಟೆಗಳು ಅಥವಾ ದಿನಗಳು ಕಳೆದಿದ್ದರೂ ತಕ್ಷಣ ವರದಿ ಮಾಡಿ)<br/>"
            "• ತಕ್ಷಣದ ಅಪಾಯ / ತುರ್ತು ಪೊಲೀಸ್ ಸಹಾಯ: <b>112</b><br/>"
            "• ಅಧಿಕೃತ ವರದಿ ಪೋರ್ಟಲ್: <b>https://cybercrime.gov.in/</b><br/>"
            "• ಹಣ ಕಡಿತವಾಗಿದ್ದರೆ ತಕ್ಷಣ ನಿಮ್ಮ ಬ್ಯಾಂಕ್ ಅಧಿಕೃತ ಆ್ಯಪ್ ಅಥವಾ ಕಾರ್ಡ್ ಸಂಖ್ಯೆಯ ಮೂಲಕ ಸಂಪರ್ಕಿಸಿ."
        ),
        "disc_title": "ಮಿತಿಗಳು ಮತ್ತು ಹಕ್ಕು ನಿರಾಕರಣೆ:",
        "disc_tail": "CyberShield ಒಂದು ಶೈಕ್ಷಣಿಕ ಜಾಗೃತಿ ಸಾಧನವಾಗಿದೆ; ಸಂಪೂರ್ಣ ಸುರಕ್ಷತೆಯ ಭರವಸೆ ನೀಡುವುದಿಲ್ಲ.",
        "levels": {
            "Low Risk": "ಕಡಿಮೆ ಅಪಾಯ (Low Risk)",
            "Medium Risk": "ಮಧ್ಯಮ ಅಪಾಯ (Medium Risk)",
            "High Risk": "ಹೆಚ್ಚಿನ ಅಪಾಯ (High Risk)",
            "Unable to Assess": "ಮೌಲ್ಯಮಾಪನ ಸಾಧ್ಯವಿಲ್ಲ",
        },
    },
    "hi": {
        "title": "CyberShield — संकेतात्मक जोखिम मूल्यांकन रिपोर्ट",
        "privacy": "गोपनीयता सूचना: आपके द्वारा भेजा गया मूल संदेश/URL इस रिपोर्ट में शामिल नहीं है।",
        "generated": "बनाने का समय",
        "type": "मूल्यांकन प्रकार",
        "level": "जोखिम स्तर",
        "score": "संकेतात्मक स्कोर",
        "category": "संदिग्ध श्रेणी",
        "signs_heading": "मिले चेतावनी संकेत",
        "summary_heading": "सरल भाषा में सारांश",
        "summary_high": "धोखाधड़ी के मजबूत संकेत मिले हैं। तुरंत रुकें, पैसे या OTP साझा न करें और नीचे दिए गए कदम उठाएं।",
        "summary_med": "कुछ चेतावनी संकेत मिले हैं। जल्दबाज़ी न करें — पहले आधिकारिक माध्यम से जांच करें।",
        "summary_low": "कोई मजबूत चेतावनी संकेत नहीं मिला। फिर भी सतर्क रहें क्योंकि यह पूर्ण सुरक्षा की गारंटी नहीं है।",
        "summary_unable": "इसका सुरक्षित मूल्यांकन करने के लिए पर्याप्त पठनीय जानकारी उपलब्ध नहीं थी।",
        "tech_heading": "तकनीकी विवरण (नियम संदर्भ)",
        "col_ind": "चेतावनी संकेत",
        "col_sev": "स्तर",
        "col_wt": "अंक",
        "col_exp": "क्यों महत्वपूर्ण है",
        "no_signs": "कोई मजबूत नियम-आधारित चेतावनी संकेत नहीं मिला। संकेत न मिलने का अर्थ पूर्ण सुरक्षा नहीं है।",
        "rec_heading": "अनुशंसित सुरक्षा कदम",
        "em_heading": "आपातकालीन रिपोर्टिंग (भारत)",
        "em_body": (
            "• वित्तीय साइबर धोखाधड़ी हेल्पलाइन: <b>1930</b> (कई घंटे या दिन बीतने पर भी तुरंत रिपोर्ट करें)<br/>"
            "• तत्काल खतरा / पुलिस आपातकाल: <b>112</b><br/>"
            "• आधिकारिक रिपोर्टिंग पोर्टल: <b>https://cybercrime.gov.in/</b><br/>"
            "• पैसे कटने पर तुरंत अपने बैंक के आधिकारिक ऐप या कार्ड के पीछे छपे नंबर पर संपर्क करें।"
        ),
        "disc_title": "सीमाएं और अस्वीकरण:",
        "disc_tail": "CyberShield एक शैक्षिक साइबर सुरक्षा जागरूकता उपकरण है और पूर्ण सुरक्षा की गारंटी नहीं देता।",
        "levels": {
            "Low Risk": "कम जोखिम (Low Risk)",
            "Medium Risk": "मध्यम जोखिम (Medium Risk)",
            "High Risk": "उच्च जोखिम (High Risk)",
            "Unable to Assess": "मूल्यांकन संभव नहीं",
        },
    },
}


def _escape(text: Any) -> str:
    s = str(text or "")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generate_risk_report_pdf(assessment: dict[str, Any]) -> BytesIO:
    """Build a clean, structured multilingual PDF report from a risk assessment dict."""
    lang = str(assessment.get("language") or "en").strip().lower()
    if lang not in _LABELS:
        lang = "en"
    L = _LABELS[lang]
    font_reg, font_bold = _get_unicode_font()

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="CyberShield Risk Assessment Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CSTitle",
        parent=styles["Heading1"],
        fontName=font_bold,
        fontSize=18,
        leading=24,
        textColor=colors.HexColor("#0F1B2D"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "CSSubtitle",
        parent=styles["Normal"],
        fontName=font_reg,
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "CSSection",
        parent=styles["Heading2"],
        fontName=font_bold,
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#1D4ED8"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "CSBody",
        parent=styles["Normal"],
        fontName=font_reg,
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
    )

    raw_level = str(assessment.get("risk_level", "Unable to Assess"))
    localized_level = L["levels"].get(raw_level, raw_level)
    risk_score = assessment.get("risk_score")
    score_display = f"{risk_score} / 100" if risk_score is not None else "N/A"
    badge_hex = {
        "High Risk": "#DC2626",
        "Medium Risk": "#D97706",
        "Low Risk": "#16A34A",
    }.get(raw_level, "#64748B")

    story = [
        Paragraph(L["title"], title_style),
        Paragraph(
            f"{L['generated']}: {format_ist_datetime(utc_now())}  |  {L['privacy']}",
            subtitle_style,
        ),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#3B82F6")),
        Spacer(1, 12),
    ]

    summary_rows = [
        [Paragraph(f"<b>{L['type']}</b>", body_style), Paragraph(_escape(assessment.get("input_type", "general")).replace("_", " ").title(), body_style)],
        [Paragraph(f"<b>{L['level']}</b>", body_style), Paragraph(f"<font color='{badge_hex}'><b>{_escape(localized_level)}</b></font>", body_style)],
        [Paragraph(f"<b>{L['score']}</b>", body_style), Paragraph(f"<b>{_escape(score_display)}</b>", body_style)],
        [Paragraph(f"<b>{L['category']}</b>", body_style), Paragraph(_escape(assessment.get("suspected_category", "Unknown")), body_style)],
    ]
    summary_table = Table(summary_rows, colWidths=[5.4 * cm, 11.6 * cm])
    summary_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 7),
        ])
    )
    story.append(summary_table)

    # Plain-language summary
    plain_key = {
        "High Risk": "summary_high",
        "Medium Risk": "summary_med",
        "Low Risk": "summary_low",
    }.get(raw_level, "summary_unable")
    story.append(Paragraph(L["summary_heading"], section_style))
    story.append(Paragraph(L[plain_key], body_style))

    # Recommended safety actions FIRST (prioritised for everyday readers)
    story.append(Paragraph(L["rec_heading"], section_style))
    for rec in assessment.get("recommendations") or []:
        story.append(Paragraph(f"• {_escape(rec)}", body_style))
        story.append(Spacer(1, 3))

    # Warning signs in plain language (no internal rule IDs or scoring weights)
    story.append(Paragraph(L["signs_heading"], section_style))
    indicators = assessment.get("indicators") or []
    if indicators:
        rows = [[
            Paragraph(f"<b><font color='white'>{L['col_ind']}</font></b>", body_style),
            Paragraph(f"<b><font color='white'>{L['col_exp']}</font></b>", body_style),
        ]]
        for ind in indicators:
            rows.append([
                Paragraph(f"<b>{_escape(ind.get('title', ''))}</b>", body_style),
                Paragraph(_escape(ind.get("explanation", "")), body_style),
            ])
        ind_table = Table(rows, colWidths=[5.4 * cm, 11.6 * cm], repeatRows=1)
        ind_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F1B2D")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 6),
            ])
        )
        story.append(ind_table)
    else:
        story.append(Paragraph(L["no_signs"], body_style))

    # Emergency Help
    story.append(Paragraph(L["em_heading"], section_style))
    story.append(Paragraph(L["em_body"], body_style))

    # Compact technical reference at the bottom (optional reference only)
    if indicators:
        story.append(Paragraph(L["tech_heading"], section_style))
        t_rows = [[
            Paragraph("<b><font color='white'>Rule</font></b>", body_style),
            Paragraph(f"<b><font color='white'>{L['col_sev']}</font></b>", body_style),
            Paragraph(f"<b><font color='white'>{L['col_wt']}</font></b>", body_style),
        ]]
        for ind in indicators:
            t_rows.append([
                Paragraph(_escape(ind.get("rule_id") or ind.get("title", "")), body_style),
                Paragraph(_escape(str(ind.get("severity", "")).upper()), body_style),
                Paragraph(f"+{ind.get('weight', 0)}", body_style),
            ])
        tech_table = Table(t_rows, colWidths=[10.2 * cm, 3.8 * cm, 3.0 * cm], repeatRows=1)
        tech_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(tech_table)

    # Disclaimer
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#94A3B8")))
    story.append(Spacer(1, 6))
    limitations = assessment.get("limitations") or (
        "This score is an indicative rule-based assessment, not a verified probability of fraud."
    )
    story.append(
        Paragraph(
            f"<b>{L['disc_title']}</b> {_escape(limitations)} {L['disc_tail']}",
            ParagraphStyle(
                "CSDisclaimer",
                parent=styles["Normal"],
                fontName=font_reg,
                fontSize=8.5,
                leading=12,
                textColor=colors.HexColor("#475569"),
            ),
        )
    )

    doc.build(story)
    buffer.seek(0)
    return buffer


_STATS_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "title": "CyberShield — Community Statistics Report",
        "subtitle": "Anonymous aggregate metrics only. Excludes personal data and raw submitted content.",
        "generated": "Generated",
        "range": "Date Range",
        "scope": "Data Scope",
        "campaign": "Campaign",
        "summary": "Summary Metrics",
        "risk_dist": "Risk Level Distribution",
        "scanner_usage": "Scanner Usage Breakdown",
        "scam_cats": "Suspected Scam Categories (Medium / High Risk)",
        "normal_cats": "Normal & Educational Assessments (Low Risk)",
        "quiz_comp": "Quiz & Awareness Comparison",
        "daily_ist": "Daily Scans (IST)",
        "no_data": "No assessments recorded for the selected filter.",
    },
    "kn": {
        "title": "CyberShield — ಸಮುದಾಯ ಅಂಕಿಅಂಶಗಳ ವರದಿ",
        "subtitle": "ಅನಾಮಧೇಯ ಒಟ್ಟು ಅಂಕಿಅಂಶಗಳು ಮಾತ್ರ. ವೈಯಕ್ತಿಕ ಮಾಹಿತಿ ಅಥವಾ ಮೂಲ ಸಂದೇಶಗಳನ್ನು ಸೇರಿಸಲಾಗಿಲ್ಲ.",
        "generated": "ತಯಾರಿಸಿದ ಸಮಯ",
        "range": "ದಿನಾಂಕ ಅವಧಿ",
        "scope": "ಡೇಟಾ ವ್ಯಾಪ್ತಿ",
        "campaign": "ಅಭಿಯಾನ",
        "summary": "ಸಾರಾಂಶ ಅಂಕಿಅಂಶಗಳು",
        "risk_dist": "ಅಪಾಯ ಮಟ್ಟದ ಹಂಚಿಕೆ",
        "scanner_usage": "ಸ್ಕ್ಯಾನರ್ ಬಳಕೆಯ ವಿವರ",
        "scam_cats": "ಶಂಕಿತ ವಂಚನೆ ವಿಭಾಗಗಳು (ಮಧ್ಯಮ / ಹೆಚ್ಚಿನ ಅಪಾಯ)",
        "normal_cats": "ಸಾಮಾನ್ಯ ಮತ್ತು ಶೈಕ್ಷಣಿಕ ಮೌಲ್ಯಮಾಪನಗಳು (ಕಡಿಮೆ ಅಪಾಯ)",
        "quiz_comp": "ರಸಪ್ರಶ್ನೆ ಮತ್ತು ಜಾಗೃತಿ ಹೋಲಿಕೆ",
        "daily_ist": "ದೈನಂದಿನ ಸ್ಕ್ಯಾನ್‌ಗಳು (IST)",
        "no_data": "ಆಯ್ಕೆಮಾಡಿದ ಫಿಲ್ಟರ್‌ಗೆ ಯಾವುದೇ ದಾಖಲೆಗಳಿಲ್ಲ.",
    },
    "hi": {
        "title": "CyberShield — सामुदायिक सांख्यिकी रिपोर्ट",
        "subtitle": "केवल गुमनाम समग्र आंकड़े। व्यक्तिगत जानकारी और मूल संदेश शामिल नहीं हैं।",
        "generated": "बनाने का समय",
        "range": "तिथि अवधि",
        "scope": "डेटा दायरा",
        "campaign": "अभियान",
        "summary": "सारांश आंकड़े",
        "risk_dist": "जोखिम स्तर वितरण",
        "scanner_usage": "स्कैनर उपयोग विवरण",
        "scam_cats": "संदिग्ध स्कैम श्रेणियां (मध्यम / उच्च जोखिम)",
        "normal_cats": "सामान्य और शैक्षिक आकलन (कम जोखिम)",
        "quiz_comp": "क्विज़ और जागरूकता तुलना",
        "daily_ist": "दैनिक स्कैन (IST)",
        "no_data": "चुने गए फ़िल्टर के लिए कोई रिकॉर्ड उपलब्ध नहीं है।",
    },
}


def generate_statistics_report_pdf(stats: dict[str, Any], lang: str = "en") -> BytesIO:
    """Build an anonymous aggregate dashboard statistics PDF in EN, KN, or HI."""
    code = lang if lang in _STATS_LABELS else "en"
    L = _STATS_LABELS[code]
    font_reg, font_bold = _get_unicode_font()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.6 * cm,
        leftMargin=1.6 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title="CyberShield Statistics Report",
    )
    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("STitle", parent=styles["Heading1"], fontName=font_bold, fontSize=17, textColor=colors.HexColor("#0F1B2D"), spaceAfter=4)
    sub_st = ParagraphStyle("SSub", parent=styles["Normal"], fontName=font_reg, fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=8)
    sec_st = ParagraphStyle("SSec", parent=styles["Heading2"], fontName=font_bold, fontSize=12, textColor=colors.HexColor("#1D4ED8"), spaceBefore=10, spaceAfter=5)
    body_st = ParagraphStyle("SBody", parent=styles["Normal"], fontName=font_reg, fontSize=9, leading=13, textColor=colors.HexColor("#1E293B"))

    totals = stats.get("totals") or {}
    charts = stats.get("charts") or {}
    pre_post = charts.get("pre_vs_post") or {}
    gen_at = stats.get("generated_at") or format_ist_datetime(utc_now())

    def _tbl(rows: list[list[Any]], widths: list[float]) -> Table:
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F1B2D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        return t

    story: list[Any] = [
        Paragraph(L["title"], title_st),
        Paragraph(
            f"{L['generated']}: {_escape(gen_at)}  |  {L['range']}: {_escape(stats.get('range', 'all'))}  |  "
            f"{L['scope']}: {_escape(stats.get('data_scope', 'real'))}  |  {L['campaign']}: {_escape(stats.get('campaign', 'all'))}",
            sub_st,
        ),
        Paragraph(L["subtitle"], sub_st),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#3B82F6")),
        Spacer(1, 8),
    ]

    story.append(Paragraph(L["summary"], sec_st))
    sum_rows = [
        [Paragraph("<b><font color='white'>Metric</font></b>", body_st), Paragraph("<b><font color='white'>Value</font></b>", body_st)],
        [Paragraph("Total Scans", body_st), Paragraph(str(totals.get("total_scans", 0)), body_st)],
        [Paragraph("Suspected Scam Assessments (Med/High)", body_st), Paragraph(str(totals.get("suspected_scam_scans", 0)), body_st)],
        [Paragraph("Normal / Educational Assessments (Low)", body_st), Paragraph(str(totals.get("normal_or_educational_scans", 0)), body_st)],
        [Paragraph("Completed Quizzes", body_st), Paragraph(str(totals.get("completed_quizzes", 0)), body_st)],
        [Paragraph("Average Quiz Score", body_st), Paragraph(f"{totals.get('average_quiz_score')}%" if totals.get("average_quiz_score") is not None else "N/A", body_st)],
        [Paragraph("Matched Pre/Post Sessions", body_st), Paragraph(str(totals.get("paired_sessions_count", 0)), body_st)],
        [
            Paragraph("Average Awareness Improvement", body_st),
            Paragraph(
                f"{totals.get('average_awareness_improvement'):+} pp"
                if totals.get("average_awareness_improvement") is not None
                else "N/A",
                body_st,
            ),
        ],
    ]
    story.append(_tbl(sum_rows, [10.5 * cm, 7.3 * cm]))

    story.append(Paragraph(L["risk_dist"], sec_st))
    risk_rows = [[Paragraph("<b><font color='white'>Risk Level</font></b>", body_st), Paragraph("<b><font color='white'>Count</font></b>", body_st), Paragraph("<b><font color='white'>Share</font></b>", body_st)]]
    total_scans = max(0, int(totals.get("total_scans", 0)))
    for lvl in ("High Risk", "Medium Risk", "Low Risk"):
        cnt = int((charts.get("risk_distribution") or {}).get(lvl, 0))
        pct = f"{round(100.0 * cnt / total_scans, 1)}%" if total_scans else "0.0%"
        risk_rows.append([Paragraph(lvl, body_st), Paragraph(str(cnt), body_st), Paragraph(pct, body_st)])
    story.append(_tbl(risk_rows, [8.8 * cm, 4.5 * cm, 4.5 * cm]))

    story.append(Paragraph(L["scanner_usage"], sec_st))
    usage_rows = [[Paragraph("<b><font color='white'>Scanner</font></b>", body_st), Paragraph("<b><font color='white'>Count</font></b>", body_st), Paragraph("<b><font color='white'>Share</font></b>", body_st)]]
    usage_map = charts.get("scanner_usage") or {}
    for k in ("message", "url", "digital_arrest", "app", "screenshot", "qr", "audio"):
        cnt = int(usage_map.get(k, 0))
        pct = f"{round(100.0 * cnt / total_scans, 1)}%" if total_scans else "0.0%"
        usage_rows.append([Paragraph(k.replace("_", " ").title(), body_st), Paragraph(str(cnt), body_st), Paragraph(pct, body_st)])
    story.append(_tbl(usage_rows, [8.8 * cm, 4.5 * cm, 4.5 * cm]))

    story.append(Paragraph(L["scam_cats"], sec_st))
    cats = charts.get("categories") or []
    if cats:
        cat_rows = [[Paragraph("<b><font color='white'>Category</font></b>", body_st), Paragraph("<b><font color='white'>Count</font></b>", body_st), Paragraph("<b><font color='white'>Share</font></b>", body_st)]]
        for c in cats:
            cat_rows.append([Paragraph(_escape(c.get("label", "")), body_st), Paragraph(str(c.get("count", 0)), body_st), Paragraph(f"{c.get('percentage', 0)}%", body_st)])
        story.append(_tbl(cat_rows, [11.2 * cm, 3.0 * cm, 3.6 * cm]))
    else:
        story.append(Paragraph(L["no_data"], body_st))

    story.append(Paragraph(L["normal_cats"], sec_st))
    norm_cats = charts.get("normal_categories") or []
    if norm_cats:
        n_rows = [[Paragraph("<b><font color='white'>Category</font></b>", body_st), Paragraph("<b><font color='white'>Count</font></b>", body_st), Paragraph("<b><font color='white'>Share</font></b>", body_st)]]
        for c in norm_cats:
            n_rows.append([Paragraph(_escape(c.get("label", "")), body_st), Paragraph(str(c.get("count", 0)), body_st), Paragraph(f"{c.get('percentage', 0)}%", body_st)])
        story.append(_tbl(n_rows, [11.2 * cm, 3.0 * cm, 3.6 * cm]))
    else:
        story.append(Paragraph(L["no_data"], body_st))

    story.append(Paragraph(L["quiz_comp"], sec_st))
    qp_rows = [
        [Paragraph("<b><font color='white'>Metric</font></b>", body_st), Paragraph("<b><font color='white'>Value</font></b>", body_st)],
        [Paragraph("Pre-Assessment Count / Avg", body_st), Paragraph(f"{pre_post.get('pre_count', 0)} / {pre_post.get('pre_avg') if pre_post.get('pre_avg') is not None else 'N/A'}%", body_st)],
        [Paragraph("Post-Assessment Count / Avg", body_st), Paragraph(f"{pre_post.get('post_count', 0)} / {pre_post.get('post_avg') if pre_post.get('post_avg') is not None else 'N/A'}%", body_st)],
        [Paragraph("Matched Pairs Pre / Post Avg", body_st), Paragraph(f"{pre_post.get('paired_count', 0)} pairs ({pre_post.get('paired_pre_avg') if pre_post.get('paired_pre_avg') is not None else 'N/A'}% → {pre_post.get('paired_post_avg') if pre_post.get('paired_post_avg') is not None else 'N/A'}%)", body_st)],
    ]
    story.append(_tbl(qp_rows, [8.8 * cm, 9.0 * cm]))

    daily_scans = charts.get("daily_scans") or []
    if daily_scans:
        story.append(Paragraph(L["daily_ist"], sec_st))
        d_rows = [[
            Paragraph("<b><font color='white'>Date (IST)</font></b>", body_st),
            Paragraph("<b><font color='white'>Scans</font></b>", body_st),
        ]]
        for d in daily_scans:
            d_rows.append([
                Paragraph(_escape(d.get("date", "")), body_st),
                Paragraph(str(d.get("count", 0)), body_st),
            ])
        story.append(_tbl(d_rows, [8.8 * cm, 9.0 * cm]))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor("#94A3B8")))
    story.append(Spacer(1, 4))
    story.append(Paragraph(_escape(stats.get("note", "Anonymous warning-sign assessments only — not confirmed cybercrime cases.")), sub_st))

    doc.build(story)
    buffer.seek(0)
    return buffer
