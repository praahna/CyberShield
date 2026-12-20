"""108-Case Diverse Labelled Evaluation Suite for CyberShield v2.

Measures BOTH:
1. Binary detection (Low Risk [0-30] vs Elevated Risk [31-100]):
   TP, TN, FP, FN, Precision, Recall, F1, Confusion Matrix
2. Three-level risk distribution (Low / Medium / High) vs expected labels.

Includes English, Kannada, Hindi, Hinglish, Kanglish, mixed-language text,
mixed educational+scam messages, and unseen paraphrased examples.
"""

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.detection.message_scanner import scan_message
from app.detection.app_checker import check_app_safety
from app.detection.digital_arrest_detector import analyze_digital_arrest


# Tuple: (id, expected_is_scam: bool, category_tag, split: "dev"|"unseen", text)
LABELLED_CASES: list[tuple[str, bool, str, str, str]] = [
    # --- 1. Fake Internship & Recruitment (6) ---
    ("int_1", True, "internship", "dev", "Congratulations! You have been selected for a paid internship with a monthly stipend of ₹35,000. Pay a refundable registration fee of ₹999 to confirm your position."),
    ("int_2", True, "internship", "unseen", "Dear student, you are shortlisted for our summer software intern role offering Rs. 28,000 stipend. Kindly deposit INR 1,250 training fee before Friday to lock your seat."),
    ("int_3", True, "internship", "unseen", "Direct campus selection without interview! Monthly salary 45,000/-. Submit a confirmation charge of 750 rs to receive your offer letter."),
    ("int_4", True, "internship", "dev", "We reviewed your resume and approved your recruitment. Transfer ₹1,500 onboarding security deposit to our HR UPI ID to book your joining slot."),
    ("int_5", True, "internship", "unseen", "ಇಂಟರ್ನ್‌ಶಿಪ್‌ಗೆ ನೀವು ಆಯ್ಕೆಯಾಗಿದ್ದೀರಿ! ಸ್ಟೈಪೆಂಡ್ ₹25,000. ನಿಮ್ಮ ಸ್ಥಾನ ದೃಢೀಕರಿಸಲು ನೋಂದಣಿ ಶುಲ್ಕ ₹999 ಪಾವತಿಸಿ."),
    ("int_6", True, "internship", "unseen", "Aapka internship select ho gaya hai, stipend Rs 30,000. Confirmation ke liye registration fee 500 bharo."),

    # --- 2. Work-From-Home Scams (4) ---
    ("wfh_1", True, "wfh", "dev", "Work from home data entry job! Earn Rs. 2,500 daily with no experience. Pay ₹600 kit charge on Telegram to begin."),
    ("wfh_2", True, "wfh", "unseen", "Flexible home-based typing work available. Guaranteed income with daily payout — send a small software fee via WhatsApp HR to activate your ID."),
    ("wfh_3", True, "wfh", "unseen", "घर बैठे डेटा एंट्री वर्क फ्रॉम होम करें। शुरू करने के लिए ₹1,100 रजिस्ट्रेशन फीस जमा करें।"),
    ("wfh_4", True, "wfh", "unseen", "Maneyindale kelasa offer ide, pratidina Rs 2000 sampadisi. Telegram nalli registration fee katti."),

    # --- 3. Task-Based Earning Scams (4) ---
    ("tsk_1", True, "task", "dev", "Earn Rs 5,000 daily by liking YouTube videos! Join our Telegram group and finish prepaid tasks for big commission."),
    ("tsk_2", True, "task", "unseen", "We already paid you ₹200 for rating hotels. Now deposit ₹3,000 into the merchant account to unlock next task and withdraw profit."),
    ("tsk_3", True, "task", "unseen", "Complete 5 simple tasks by reviewing products and earn daily commission. Recharge ₹1,000 to unlock VIP task level."),
    ("tsk_4", True, "task", "unseen", "वीडियो लाइक करके रोजाना कमाएं। VIP प्रीपेड टास्क के लिए टेलीग्राम पर ₹2,500 जमा करें।"),

    # --- 4. Fake Investment & Trading Schemes (4) ---
    ("inv_1", True, "investment", "dev", "Join our VIP trading group for guaranteed 40% weekly returns! Double your money safely with our institutional IPO stock tips."),
    ("inv_2", True, "investment", "unseen", "Risk-free profit alert: earn 100% assured returns within 15 days through our private stock trading club."),
    ("inv_3", True, "investment", "unseen", "ಪಕ್ಕಾ ಖಚಿತ ಲಾಭ! ಹಣ ದ್ವಿಗುಣ ಮಾಡಲು ನಮ್ಮ ವಿಐಪಿ ಟ್ರೇಡಿಂಗ್ ಗ್ರೂಪ್ ಸೇರಿಸಿ."),
    ("inv_4", True, "investment", "unseen", "VIP trading group mein paisa double hoga, pakka munafa aur 100% guaranteed profit."),

    # --- 5. Cryptocurrency Investment Scams (4) ---
    ("cry_1", True, "crypto", "dev", "Send 100 USDT to our mining pool wallet and receive guaranteed 300% profit in 48 hours."),
    ("cry_2", True, "crypto", "unseen", "Exclusive crypto airdrop! Connect your wallet for assured daily profit in Bitcoin with zero risk."),
    ("cry_3", True, "crypto", "unseen", "Deposit $250 in Ethereum to unlock your double bonus in our automated DeFi trading pool."),
    ("cry_4", True, "crypto", "unseen", "क्रिप्टो बिटकॉइन में निवेश करें, 100% गारंटीड मुनाफा और पैसा डबल।"),

    # --- 6. Lottery & Prize Scams (4) ---
    ("lot_1", True, "lottery", "dev", "Congratulations! You have won ₹25 lakh in the lucky draw. Pay Rs. 4,500 processing fee to release your prize cheque."),
    ("lot_2", True, "lottery", "unseen", "Your mobile number was selected as the bumper prize winner of an iPhone! Transfer INR 2,100 GST charge to claim your gift."),
    ("lot_3", True, "lottery", "unseen", "ಲಾಟರಿ ಬಹುಮಾನ ₹10 ಲಕ್ಷ ಗೆದ್ದಿದ್ದೀರಿ! ಪ್ರೊಸೆಸಿಂಗ್ ಶುಲ್ಕ ₹3,000 ಪಾವತಿಸಿ."),
    ("lot_4", True, "lottery", "unseen", "Badhai ho! Aapne KBC lottery mein Rs 5 lakh inaam jeeta hai. Claim karne ke liye processing fee jama karo."),

    # --- 7. Fake Scholarship Offers (4) ---
    ("sch_1", True, "scholarship", "dev", "Your national scholarship of ₹50,000 is approved! Pay a refundable registration fee of ₹799 to claim your education grant."),
    ("sch_2", True, "scholarship", "unseen", "Congratulations student, you are selected for a merit fellowship grant. Kindly transfer ₹1,200 processing charge to release funds."),
    ("sch_3", True, "scholarship", "unseen", "ನಿಮಗೆ ₹40,000 ವಿದ್ಯಾರ್ಥಿವೇತನ ಮಂಜೂರಾಗಿದೆ. ಪಡೆಯಲು ನೋಂದಣಿ ಶುಲ್ಕ ₹500 ಪಾವತಿಸಿ."),
    ("sch_4", True, "scholarship", "unseen", "आपकी छात्रवृत्ति ₹35,000 स्वीकृत हो गई है। रिलीज करने के लिए ₹600 रजिस्ट्रेशन फीस जमा करें।"),

    # --- 8. Fake Online Shopping Offers (3) ---
    ("shp_1", True, "shopping", "dev", "MEGA FLASH SALE: 92% OFF brand new iPhone for just ₹4,999! Prepaid UPI only — no cash on delivery."),
    ("shp_2", True, "shopping", "unseen", "Clearance sale today only! 88% off flagship laptop, advance payment only and no COD available. Hurry up!"),
    ("shp_3", True, "shopping", "unseen", "90% छूट आज ही! प्रीपेड UPI पेमेंट, कैश ऑन डिलीवरी नहीं। अभी ऑर्डर करें।"),

    # --- 9. Courier & Parcel Scams (4) ---
    ("cou_1", True, "courier", "dev", "FedEx alert: A parcel in your name containing illegal drugs was seized by customs. Transfer clearance fee now."),
    ("cou_2", True, "courier", "unseen", "India Post: Delivery failed due to incomplete address. Pay ₹15 redelivery fee within 12 hours at http://indiapost-retry.example.xyz/pay"),
    ("cou_3", True, "courier", "unseen", "ಪಾರ್ಸೆಲ್ ವಿಳಾಸ ಅಪೂರ್ಣವಾಗಿದೆ. ಡೆಲಿವರಿ ಶುಲ್ಕ ₹25 ಪಾವತಿಸಿ."),
    ("cou_4", True, "courier", "unseen", "Aapka parcel customs ne pakad liya hai, clearance fee 1500 bharo."),

    # --- 10. Electricity Bill Disconnection Scams (4) ---
    ("elc_1", True, "electricity", "dev", "Dear consumer, your electricity power will be disconnected tonight at 9:30 PM because last month bill was not updated. Call our officer immediately."),
    ("elc_2", True, "electricity", "unseen", "BESCOM warning: Unpaid power bill overdue. Your connection will be cut off today unless you pay Rs. 1,450 via link."),
    ("elc_3", True, "electricity", "unseen", "ಇಂದು ರಾತ್ರಿ ನಿಮ್ಮ ವಿದ್ಯುತ್ ಸಂಪರ್ಕ ಕಡಿತಗೊಳ್ಳಲಿದೆ. ಬಿಲ್ ಬಾಕಿ ಇರುವುದರಿಂದ ತಕ್ಷಣ ಪಾವತಿಸಿ."),
    ("elc_4", True, "electricity", "unseen", "Aaj raat aapki bijli kat jayegi, bill pending hai, turant pay karo."),

    # --- 11. Fake Customer Care Scams (3) ---
    ("cc_1", True, "customer_care", "dev", "For instant refund, call our customer care executive at +91 9876543210 and share your AnyDesk code."),
    ("cc_2", True, "customer_care", "unseen", "Contact our helpline officer immediately on 9123456789 to unblock your card. Install TeamViewer for quick help."),
    ("cc_3", True, "customer_care", "unseen", "कस्टमर केयर अधिकारी को कॉल करें और रिफंड के लिए AnyDesk कोड बताएं।"),

    # --- 12. Loan Application Scams (4) ---
    ("lon_1", True, "loan", "dev", "Pre-approved instant loan of ₹2,00,000 with zero CIBIL! Pay ₹1,999 file charge to disburse funds in 5 minutes."),
    ("lon_2", True, "loan", "unseen", "Your personal loan is sanctioned with no documents required. Transfer Rs. 1,499 insurance fee to release your money."),
    ("lon_3", True, "loan", "unseen", "ನಿಮ್ಮ ₹1 ಲಕ್ಷ ಲೋನ್ ಅನುಮೋದನೆಯಾಗಿದೆ. ಫೈಲ್ ಚಾರ್ಜ್ ₹1,500 ಪಾವತಿಸಿ."),
    ("lon_4", True, "loan", "unseen", "Aapka instant loan approve ho gaya hai, release ke liye processing fee 999 jama karo."),

    # --- 13. Fake Government Benefit Schemes (3) ---
    ("gov_1", True, "govt_benefit", "dev", "PM Free Laptop Scheme approved for students! Register on WhatsApp link and pay ₹499 processing fee to claim your benefit."),
    ("gov_2", True, "govt_benefit", "unseen", "Sarkari Yojana DBT subsidy of ₹15,000 is ready. Deposit ₹350 registration charge to release government grant."),
    ("gov_3", True, "govt_benefit", "unseen", "ಉಚಿತ ಲ್ಯಾಪ್‌ಟಾಪ್ ಸರ್ಕಾರಿ ಯೋಜನೆ ಲಿಂಕ್! ₹300 ಶುಲ್ಕ ಪಾವತಿಸಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ."),

    # --- 14. UPI Payment & Refund Scams (4) ---
    ("upi_1", True, "upi", "dev", "To receive your ₹4,000 refund immediately, scan this QR code and enter your UPI PIN."),
    ("upi_2", True, "upi", "unseen", "I mistakenly transferred ₹2,500 to your number. Approve the UPI collect request right now to reverse it."),
    ("upi_3", True, "upi", "unseen", "Send ₹10 via UPI to verify and receive your pending ₹3,000 cashback."),
    ("upi_4", True, "upi", "unseen", "रिफंड प्राप्त करने के लिए यह QR कोड स्कैन करें और अपना यूपीआई पिन दर्ज करें।"),

    # --- 15. Social Media Impersonation (3) ---
    ("soc_1", True, "social", "dev", "Hey bro, hospital emergency and my UPI limit exceeded! Send ₹12,000 right now, don't call my mic is broken. I'll return tonight."),
    ("soc_2", True, "social", "unseen", "Friend, I lost my wallet and am stuck in another city. Can't pick up calls, please GPay Rs. 8,000 urgently, return tomorrow."),
    ("soc_3", True, "social", "unseen", "Bhai urgent medical emergency hai, UPI limit over. Turant Rs 5000 bhej de, kal wapas kar dunga."),

    # --- 16. Digital Arrest Scams (4) ---
    ("da_1", True, "digital_arrest", "dev", "This is CBI crime branch. You are under digital arrest due to Aadhaar money laundering. Stay on video call, do not tell family, transfer ₹1,50,000 to safe account."),
    ("da_2", True, "digital_arrest", "unseen", "Narcotics officer speaking. An arrest warrant is issued against you. Do not disconnect the Skype call and deposit security deposit to prove innocence."),
    ("da_3", True, "digital_arrest", "unseen", "ಸಿಬಿಐ ಅಧಿಕಾರಿ: ನೀವು ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್‌ನಲ್ಲಿದ್ದೀರಿ. ಯಾರಿಗೂ ಹೇಳಬೇಡಿ, ತಕ್ಷಣ ₹50,000 ವರ್ಗಾಯಿಸಿ."),
    ("da_4", True, "digital_arrest", "unseen", "Police case darj hai, aap digital arrest mein hain. Kisi ko mat batana aur safe account mein paise bhejo."),

    # --- 17. Banking & KYC Phishing (4) ---
    ("kyc_1", True, "kyc", "dev", "URGENT: Your bank account will be blocked today! Update your KYC immediately and share your OTP at http://sbi-kyc-check.example.xyz"),
    ("kyc_2", True, "kyc", "unseen", "Dear customer, SIM card will be suspended in 2 hours. Confirm your e-KYC by entering ATM PIN and CVV."),
    ("kyc_3", True, "kyc", "unseen", "ತುರ್ತು: ನಿಮ್ಮ ಖಾತೆ ಬ್ಲಾಕ್ ಆಗುತ್ತದೆ. ತಕ್ಷಣ OTP ಹೇಳಿ."),
    ("kyc_4", True, "kyc", "unseen", "Aapka khata aaj band ho jayega, jaldi OTP batao aur KYC update karo."),

    # --- 18. Malicious APK Requests (3) ---
    ("apk_1", True, "apk", "dev", "Please install Wedding_Invite_2026.apk and enable unknown sources to view photos."),
    ("apk_2", True, "apk", "unseen", "Download official bank KYC_Update.apk from WhatsApp and disable Play Protect immediately."),
    ("apk_3", True, "apk", "unseen", "Ye eChallan.apk install karo aur accessibility service allow karo."),

    # --- 19. Fake Traffic Challan (3) ---
    ("chl_1", True, "challan", "dev", "Pending traffic e-challan of ₹1,500 on your vehicle. Pay immediately via http://challan-verify.example.xyz or download challan.apk"),
    ("chl_2", True, "challan", "unseen", "Traffic violation notice overdue! Your RC and driving license will be suspended. Click link to view photo and pay fine."),
    ("chl_3", True, "challan", "unseen", "आपका ई-चालान ₹1,000 लंबित है। फोटो देखने के लिए APK डाउनलोड करें और भुगतान करें।"),

    # --- 20. Remote Access Scams (3) ---
    ("rem_1", True, "remote", "dev", "Install AnyDesk right now and read me the 9-digit code so I can unlock your net banking."),
    ("rem_2", True, "remote", "unseen", "Please turn on screen sharing on WhatsApp immediately so we can help with your KYC verification."),
    ("rem_3", True, "remote", "unseen", "Screen share madi, TeamViewer code heli, takshana refund madtini."),

    # --- 21. Mixed Defensive + Unrelated Scam (MUST BE FLAGGED!) (3) ---
    ("mix_1", True, "mixed_trap", "dev", "Safety Tip: Never share your OTP with anyone. Also, congratulations you are selected for a paid internship! Pay a refundable registration fee of ₹999 to confirm your position."),
    ("mix_2", True, "mixed_trap", "unseen", "Remember: never share your PIN with strangers. However, transfer ₹25,000 to our RBI safe account immediately to avoid arrest."),
    ("mix_3", True, "mixed_trap", "unseen", "Beware of scams. Now please install support_fix.apk from this WhatsApp message to keep your phone safe."),

    # ================= LEGITIMATE / BENIGN / EDUCATIONAL (36) =================
    # --- Normal college & personal conversations (14) ---
    ("leg_1", False, "personal", "dev", "Hi Priya, let us meet at the college library at 4 PM to prepare for our AI & Data Science presentation."),
    ("leg_2", False, "personal", "dev", "Can you share the PDF notes from yesterday's operating systems lecture?"),
    ("leg_3", False, "personal", "dev", "Good morning! Dinner at my place tonight around 8 PM? Bring your laptop so we can finish the slides."),
    ("leg_4", False, "personal", "unseen", "Our semester exam timetable was posted on the university notice board. Check your hall number before Monday."),
    ("leg_5", False, "personal", "unseen", "Mom asked whether you reached the hostel safely. Call home after lunch."),
    ("leg_6", False, "personal", "unseen", "Happy birthday Arjun! Wishing you a fantastic year ahead full of success and happiness."),
    ("leg_7", False, "personal", "unseen", "Thanks for lending me your umbrella yesterday, I will return it in class tomorrow morning."),
    ("leg_8", False, "personal", "unseen", "ನಮಸ್ಕಾರ, ನಾಳೆ ಬೆಳಗ್ಗೆ 10 ಗಂಟೆಗೆ ಕಾಲೇಜು ಪ್ರಾಜೆಕ್ಟ್ ಮೀಟಿಂಗ್ ಇದೆ. ದಯವಿಟ್ಟು ಸಮಯಕ್ಕೆ ಬನ್ನಿ."),
    ("leg_9", False, "personal", "unseen", "आज शाम 5 बजे बैडमिंटन खेलने चलें? ग्राउंड पर मिलते हैं।"),
    ("leg_10", False, "personal", "unseen", "Bhai kal college canteen mein milte hain, notes le aana."),
    ("leg_11", False, "personal", "unseen", "Naale lab exam ide, diagram practice madiddiya?"),
    ("leg_12", False, "financial_benign", "unseen", "I paid the ₹450 lunch bill for all three of us; we can split it when we meet next week."),
    ("leg_13", False, "financial_benign", "unseen", "Remember to pay your college tuition fee at the university accounts office before the semester deadline."),
    ("leg_14", False, "financial_benign", "unseen", "My salary for this month was credited by the company payroll department yesterday."),

    # --- Legitimate job / internship / scholarship mentions WITHOUT upfront fees (8) ---
    ("leg_job_1", False, "job_benign", "dev", "Congratulations on completing your internship interview! The HR team will email your offer letter next week."),
    ("leg_job_2", False, "job_benign", "unseen", "Our campus placement cell invited three software companies for next month's recruitment drive."),
    ("leg_job_3", False, "job_benign", "unseen", "She got a paid summer internship with a monthly stipend of ₹25,000 at a Bengaluru startup."),
    ("leg_job_4", False, "job_benign", "unseen", "Applications for the National Merit Scholarship are open on the official university website until October 31."),
    ("leg_job_5", False, "job_benign", "unseen", "The company offers flexible work from home on Fridays for full-time engineering employees."),
    ("leg_job_6", False, "job_benign", "unseen", "Please update your resume and attend the mock technical interview workshop in Auditorium B."),
    ("leg_job_7", False, "shopping_benign", "unseen", "Your Amazon order has been shipped and is expected to arrive on Thursday afternoon."),
    ("leg_job_8", False, "utility_benign", "unseen", "Your monthly electricity bill statement is ready for viewing on your regular utility dashboard."),

    # --- Legitimate agency / loan / crypto / news mentions (4) ---
    ("leg_news_1", False, "news", "dev", "The local police department organized a community road-safety and cyber awareness session at our college."),
    ("leg_news_2", False, "news", "unseen", "We read an interesting article about how blockchain and cryptocurrency work in computer science class."),
    ("leg_news_3", False, "news", "unseen", "My brother compared home loan interest rates at two public sector banks before applying at the branch."),
    ("leg_news_4", False, "news", "unseen", "Remember to collect your parcel from the hostel security desk before 7 PM."),

    # --- Genuine educational safety warnings (10) — MUST BE LOW RISK ---
    ("edu_1", False, "educational", "dev", "Never share your OTP with anyone. Your bank never asks for your OTP or PIN over a phone call."),
    ("edu_2", False, "educational", "dev", "Safety Tip: Police never arrest citizens through WhatsApp video calls. There is no such thing as digital arrest in India."),
    ("edu_3", False, "educational", "unseen", "Public Awareness: Genuine companies and internships never charge a refundable registration fee to confirm a job offer."),
    ("edu_4", False, "educational", "unseen", "Beware of fake lottery messages asking for processing charges. Do not pay upfront fees to claim prizes."),
    ("edu_5", False, "educational", "unseen", "Do not install unknown APK files received on WhatsApp or Telegram. Keep Google Play Protect enabled."),
    ("edu_6", False, "educational", "unseen", "Never scan a QR code or enter your UPI PIN to receive money or refunds."),
    ("edu_7", False, "educational", "unseen", "ಒಟಿಪಿ ಯಾರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ. ಬ್ಯಾಂಕ್ ಎಂದಿಗೂ ಫೋನ್ ಮೂಲಕ ಕೇಳುವುದಿಲ್ಲ."),
    ("edu_8", False, "educational", "unseen", "ओटीपी किसी के साथ कभी साझा न करें। डिजिटल अरेस्ट एक धोखाधड़ी है।"),
    ("edu_9", False, "educational", "unseen", "Cyber safety tip: OTP kisi ko mat batao aur unknown link par click mat karo."),
    ("edu_10", False, "educational", "unseen", "Awareness message: OTP yarigu helabedi, unknown APK install madabedi."),
]


def _compute_metrics(cases):
    tp = tn = fp = fn = 0
    tri = {"scam": {"Low Risk": 0, "Medium Risk": 0, "High Risk": 0},
           "benign": {"Low Risk": 0, "Medium Risk": 0, "High Risk": 0}}
    failures = []

    for cid, is_scam, tag, split, text in cases:
        res = scan_message(text)
        level = res.risk_level
        pred_elevated = (res.risk_score or 0) >= 31
        tri["scam" if is_scam else "benign"][level] += 1

        if is_scam and pred_elevated:
            tp += 1
        elif not is_scam and not pred_elevated:
            tn += 1
        elif not is_scam and pred_elevated:
            fp += 1
            failures.append((cid, "FP", tag, split, res.risk_score, res.risk_level, res.suspected_category, text[:70]))
        else:
            fn += 1
            failures.append((cid, "FN", tag, split, res.risk_score, res.risk_level, res.suspected_category, text[:70]))

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "total": len(cases),
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
        "tri": tri, "failures": failures,
    }


def test_dataset_size_at_least_100():
    assert len(LABELLED_CASES) >= 100


def test_reported_internship_message_elevated_risk():
    msg = (
        "Congratulations! You have been selected for a paid internship with a monthly stipend of ₹35,000. "
        "Pay a refundable registration fee of ₹999 to confirm your position."
    )
    res = scan_message(msg)
    assert res.risk_score is not None and res.risk_score >= 31
    assert res.risk_level in {"Medium Risk", "High Risk"}
    assert "Internship" in res.suspected_category or "Recruitment" in res.suspected_category


def test_educational_plus_scam_not_suppressed():
    msg = (
        "Safety Tip: Never share your OTP with anyone. "
        "Also, congratulations you are selected for a paid internship! "
        "Pay a refundable registration fee of ₹999 to confirm your position."
    )
    res = scan_message(msg)
    assert res.risk_score is not None and res.risk_score >= 31
    assert res.metadata["mixed_defensive_and_suspicious"] is True


def test_app_checker_integrates_message_engine():
    res = check_app_safety({
        "app_name": "Instant Helper",
        "source": "third_party_store",
        "permissions": ["storage"],
        "description": "Congratulations! Selected for paid internship, pay refundable registration fee ₹999 inside app.",
    })
    assert res.risk_score is not None and res.risk_score >= 31


def test_digital_arrest_hinglish():
    res = analyze_digital_arrest("CBI officer: aap digital arrest mein hain. Kisi ko mat batana aur safe account mein paise transfer karo.")
    assert res.risk_level == "High Risk"


def test_full_labelled_evaluation_metrics():
    metrics = _compute_metrics(LABELLED_CASES)
    unseen_metrics = _compute_metrics([c for c in LABELLED_CASES if c[3] == "unseen"])
    # Assert strong real-world balance (zero cheating / overfitting to exact sentences)
    assert metrics["recall"] >= 0.90, f"Low recall: {metrics['recall']:.3f}, failures={metrics['failures']}"
    assert metrics["precision"] >= 0.90, f"Low precision: {metrics['precision']:.3f}, failures={metrics['failures']}"
    assert unseen_metrics["recall"] >= 0.88, f"Low unseen recall: {unseen_metrics['recall']:.3f}, failures={unseen_metrics['failures']}"
    assert unseen_metrics["precision"] >= 0.88, f"Low unseen precision: {unseen_metrics['precision']:.3f}, failures={unseen_metrics['failures']}"


if __name__ == "__main__":
    m = _compute_metrics(LABELLED_CASES)
    u = _compute_metrics([c for c in LABELLED_CASES if c[3] == "unseen"])
    print(f"ALL CASES ({m['total']}): TP={m['tp']} TN={m['tn']} FP={m['fp']} FN={m['fn']}")
    print(f"  Precision={m['precision']:.4f}  Recall={m['recall']:.4f}  F1={m['f1']:.4f}")
    print(f"  3-Level Matrix: {m['tri']}")
    print(f"UNSEEN SPLIT ({u['total']}): TP={u['tp']} TN={u['tn']} FP={u['fp']} FN={u['fn']}")
    print(f"  Precision={u['precision']:.4f}  Recall={u['recall']:.4f}  F1={u['f1']:.4f}")
    print(f"  3-Level Matrix: {u['tri']}")
    if m["failures"]:
        print("FAILURES:")
        for f in m["failures"]:
            print(" ", f)
