"""Multilingual AI reply draft generator (deterministic offline templates + optional Gemini hook)."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Literal, Optional

from backend.app.config import settings
from backend.app.models import Ticket

logger = logging.getLogger("cehpoint.ai_draft")

DraftSource = Literal["offline_template", "gemini"]

RANSOMWARE_MARKERS = (
    "ransomware",
    "encrypted",
    "ransom",
    "bitcoin",
    "रैंसमवेयर",
    "এনক্রিপ্ট",
    "র‍্যানসমওয়্যার",
    "মুক্তিপণ",
)


def _is_ransomware_context(subject: str, body: str) -> bool:
    combined = f"{subject} {body}".lower()
    return any(marker in combined for marker in RANSOMWARE_MARKERS)


def generate_offline_reply_draft(
    *,
    ticket_number: str,
    customer_name: str,
    subject: str,
    body: str,
    language: str,
    category: str,
    urgency: str,
    agent_name: str = "Cehpoint Support",
) -> str:
    """Generate a polite, context-aware reply strictly in the customer's language & script."""
    lang = language.lower()
    cat = category.lower()
    urg = urgency.lower()
    is_ransomware = _is_ransomware_context(subject, body)
    is_high_priority = urg in {"urgent", "high"}

    if lang == "hindi":
        return _hindi_draft(
            ticket_number=ticket_number,
            customer_name=customer_name,
            category=cat,
            is_high_priority=is_high_priority,
            is_ransomware=is_ransomware,
            agent_name=agent_name,
        )
    if lang == "hinglish":
        return _hinglish_draft(
            ticket_number=ticket_number,
            customer_name=customer_name,
            category=cat,
            is_high_priority=is_high_priority,
            is_ransomware=is_ransomware,
            agent_name=agent_name,
        )
    if lang == "bangla":
        return _bangla_draft(
            ticket_number=ticket_number,
            customer_name=customer_name,
            category=cat,
            is_high_priority=is_high_priority,
            is_ransomware=is_ransomware,
            agent_name=agent_name,
        )
    if lang == "banglish":
        return _banglish_draft(
            ticket_number=ticket_number,
            customer_name=customer_name,
            category=cat,
            is_high_priority=is_high_priority,
            is_ransomware=is_ransomware,
            agent_name=agent_name,
        )
    return _english_draft(
        ticket_number=ticket_number,
        customer_name=customer_name,
        category=cat,
        is_high_priority=is_high_priority,
        is_ransomware=is_ransomware,
        agent_name=agent_name,
    )


def _english_draft(
    *,
    ticket_number: str,
    customer_name: str,
    category: str,
    is_high_priority: bool,
    is_ransomware: bool,
    agent_name: str,
) -> str:
    greeting = f"Hello {customer_name},\n\nThank you for contacting Cehpoint Support regarding ticket {ticket_number}."

    if category == "security incident":
        if is_ransomware:
            body = (
                "Our Security Incident Response Team has escalated this as a critical priority.\n\n"
                "Please take these immediate containment steps right away:\n"
                "1. Disconnect affected machines or shared drives from the network (Wi-Fi/Ethernet) without powering them off.\n"
                "2. Do not pay any ransom or delete encrypted files/ransom notes, as logs are needed for forensics.\n"
                "3. Revoke active admin sessions and rotate all workspace passwords and API keys from a clean device.\n\n"
                "Our security engineer is actively reviewing your case and will follow up shortly."
            )
        else:
            body = (
                "Our Security Team has prioritized your report and begun investigating.\n\n"
                "As an immediate precaution, please revoke all active sessions, enable multi-factor authentication (MFA), "
                "and rotate any exposed passwords or API tokens. Please share any suspicious IP addresses or timestamps if available."
            )
    elif category == "billing":
        urgency_line = "We have flagged this for priority billing review. " if is_high_priority else ""
        body = (
            f"{urgency_line}Our Billing Team is verifying your transaction, invoice, and payment reference details.\n\n"
            "If a duplicate charge or settlement discrepancy is confirmed, we will process the adjustment or refund "
            "and share an updated receipt with you shortly."
        )
    elif category == "technical":
        urgency_line = "Our engineering team is investigating this with high priority. " if is_high_priority else ""
        body = (
            f"{urgency_line}We are reviewing the logs and reproducing the technical issue you reported.\n\n"
            "If possible, please share the exact timestamp, error code, or request ID so we can pinpoint the root cause faster."
        )
    elif category == "account":
        urgency_line = "We are prioritizing your account access request. " if is_high_priority else ""
        body = (
            f"{urgency_line}Our Account Support team is reviewing your profile, verification status, and access settings.\n\n"
            "For security, please confirm your registered email address so we can complete the verification and restore access."
        )
    else:
        body = (
            "We have received your request and assigned it to the appropriate specialist.\n\n"
            "We are reviewing the details and will update you with next steps shortly."
        )

    return f"{greeting}\n\n{body}\n\nBest regards,\n{agent_name}"


def _hindi_draft(
    *,
    ticket_number: str,
    customer_name: str,
    category: str,
    is_high_priority: bool,
    is_ransomware: bool,
    agent_name: str,
) -> str:
    greeting = f"नमस्ते {customer_name},\n\nआपके टिकट {ticket_number} के लिए सेहपॉइंट सपोर्ट से संपर्क करने के लिए धन्यवाद।"

    if category == "security incident":
        if is_ransomware:
            body = (
                "हमारी सुरक्षा टीम ने इस मामले को सर्वोच्च प्राथमिकता पर लिया है।\n\n"
                "कृपया तुरंत ये सुरक्षा कदम उठाएं:\n"
                "1. प्रभावित कंप्यूटर या सर्वर को तुरंत नेटवर्क (वाई-फाई/केबल) से अलग करें, लेकिन सिस्टम बंद न करें।\n"
                "2. कोई भी फिरौती न दें और एन्क्रिप्टेड फाइलों या लॉग्स को न हटाएं।\n"
                "3. किसी सुरक्षित डिवाइस से सभी एडमिन पासवर्ड, सेशन और एपीआई कुंजियाँ तुरंत बदलें।\n\n"
                "हमारे सुरक्षा विशेषज्ञ इस घटना की जांच कर रहे हैं और शीघ्र ही आपसे संपर्क करेंगे।"
            )
        else:
            body = (
                "हमारी सुरक्षा टीम ने आपकी रिपोर्ट को प्राथमिकता दी है और जांच शुरू कर दी है।\n\n"
                "तुरंत सावधानी के तौर पर कृपया सभी सक्रिय सेशन बंद करें, दो-चरणीय प्रमाणीकरण चालू करें "
                "और अपना पासवर्ड बदल लें।"
            )
    elif category == "billing":
        urgency_line = "हमने इसे प्राथमिकता बिलिंग समीक्षा के लिए चिह्नित किया है। " if is_high_priority else ""
        body = (
            f"{urgency_line}हमारी बिलिंग टीम आपके भुगतान, चालान और लेन-देन विवरण की जांच कर रही है।\n\n"
            "पुष्टि होने पर हम शीघ्र ही आवश्यक सुधार या रिफंड की प्रक्रिया पूरी कर आपको सूचित करेंगे।"
        )
    elif category == "technical":
        urgency_line = "हमारी तकनीकी टीम इस समस्या की उच्च प्राथमिकता से जांच कर रही है। " if is_high_priority else ""
        body = (
            f"{urgency_line}हम आपके द्वारा बताई गई तकनीकी समस्या के लॉग्स की जांच कर रहे हैं।\n\n"
            "यदि संभव हो तो कृपया सटीक समय या त्रुटि संदेश साझा करें ताकि हम इसे जल्द हल कर सकें।"
        )
    elif category == "account":
        urgency_line = "हम आपके खाते की पहुंच बहाल करने को प्राथमिकता दे रहे हैं। " if is_high_priority else ""
        body = (
            f"{urgency_line}हमारी खाता सहायता टीम आपके प्रोफ़ाइल और सत्यापन स्थिति की जांच कर रही है।\n\n"
            "सुरक्षा जांच पूरी करने के लिए कृपया अपने पंजीकृत ईमेल की पुष्टि करें।"
        )
    else:
        body = (
            "हमें आपका अनुरोध प्राप्त हो गया है और संबंधित विशेषज्ञ को सौंप दिया गया है।\n\n"
            "हम विवरण की समीक्षा कर रहे हैं और जल्द ही आपको अद्यतन जानकारी देंगे।"
        )

    return f"{greeting}\n\n{body}\n\nसादर,\n{agent_name}"


def _hinglish_draft(
    *,
    ticket_number: str,
    customer_name: str,
    category: str,
    is_high_priority: bool,
    is_ransomware: bool,
    agent_name: str,
) -> str:
    greeting = f"Namaste {customer_name},\n\nAapke ticket {ticket_number} ke liye Cehpoint Support se sampark karne ke liye dhanyavaad."

    if category == "security incident":
        if is_ransomware:
            body = (
                "Hamari Security Team ne is incident ko urgent priority par escalate kar diya hai.\n\n"
                "Kripya turant yeh containment steps follow karein:\n"
                "1. Affected systems aur shared drives ko turant network (Wi-Fi/LAN) se disconnect karein, lekin machine power off na karein.\n"
                "2. Koi bhi ransom pay na karein aur encrypted files ya logs delete na karein.\n"
                "3. Ek clean device se saare active admin sessions revoke karein aur passwords/API keys turant rotate karein.\n\n"
                "Hamare security specialist is case par kaam kar rahe hain aur jaldi hi update denge."
            )
        else:
            body = (
                "Hamari Security Team ne aapki report ko priority par le liya hai aur investigation shuru ho gayi hai.\n\n"
                "Turant safety ke liye kripya saare active sessions logout karein, MFA enable karein, aur apna password reset karein."
            )
    elif category == "billing":
        urgency_line = "Humne isse priority billing review par mark kar diya hai. " if is_high_priority else ""
        body = (
            f"{urgency_line}Hamari Billing Team aapke payment, invoice aur transaction reference ko verify kar rahi hai.\n\n"
            "Confirm hote hi hum refund ya corrected invoice process karke aapko turant update karenge."
        )
    elif category == "technical":
        urgency_line = "Hamari engineering team is issue ko high priority par dekh rahi hai. " if is_high_priority else ""
        body = (
            f"{urgency_line}Hum aapke reported technical issue ke logs check aur reproduce kar rahe hain.\n\n"
            "Agar ho sake toh exact timestamp ya error code share karein taaki hum jaldi fix de sakein."
        )
    elif category == "account":
        urgency_line = "Hum aapke account access ko priority par restore kar rahe hain. " if is_high_priority else ""
        body = (
            f"{urgency_line}Hamari Account Team aapki profile aur verification details check kar rahi hai.\n\n"
            "Verification complete karne ke liye kripya apna registered email confirm karein."
        )
    else:
        body = (
            "Humein aapka request mil gaya hai aur sahi specialist ko assign kar diya gaya hai.\n\n"
            "Hum details check kar rahe hain aur jaldi hi aapko reply denge."
        )

    return f"{greeting}\n\n{body}\n\nDhanyavaad,\n{agent_name}"


def _bangla_draft(
    *,
    ticket_number: str,
    customer_name: str,
    category: str,
    is_high_priority: bool,
    is_ransomware: bool,
    agent_name: str,
) -> str:
    greeting = f"নমস্কার {customer_name},\n\nআপনার টিকিট {ticket_number} সম্পর্কে সেহপয়েন্ট সাপোর্টে যোগাযোগ করার জন্য ধন্যবাদ।"

    if category == "security incident":
        if is_ransomware:
            body = (
                "আমাদের নিরাপত্তা দল এই ঘটনাটিকে সর্বোচ্চ অগ্রাধিকার দিয়ে পর্যালোচনা শুরু করেছে।\n\n"
                "অনুগ্রহ করে এখনই এই জরুরি পদক্ষেপগুলো গ্রহণ করুন:\n"
                "১. আক্রান্ত কম্পিউটার বা সার্ভারগুলো এখনই নেটওয়ার্ক (ওয়াই-ফাই/কেবল) থেকে বিচ্ছিন্ন করুন, তবে সিস্টেম বন্ধ করবেন না।\n"
                "২. কোনো মুক্তিপণ দেবেন না এবং এনক্রিপ্ট হওয়া ফাইল বা লগ মুছবেন না।\n"
                "৩. একটি নিরাপদ ডিভাইস থেকে সব সক্রিয় সেশন বাতিল করুন এবং পাসওয়ার্ড ও এপিআই কী পরিবর্তন করুন।\n\n"
                "আমাদের নিরাপত্তা প্রকৌশলী বিষয়টি নিয়ে কাজ করছেন এবং খুব শীঘ্রই আপনাকে জানাবেন।"
            )
        else:
            body = (
                "আমাদের নিরাপত্তা দল আপনার রিপোর্টটিকে অগ্রাধিকার দিয়েছে এবং তদন্ত শুরু করেছে।\n\n"
                "তাৎক্ষণিক সতর্কতা হিসেবে অনুগ্রহ করে সব সক্রিয় সেশন বন্ধ করুন, দুই-স্তরের যাচাইকরণ চালু করুন "
                "এবং আপনার পাসওয়ার্ড পরিবর্তন করুন।"
            )
    elif category == "billing":
        urgency_line = "আমরা এটিকে অগ্রাধিকার বিলিং পর্যালোচনার জন্য চিহ্নিত করেছি। " if is_high_priority else ""
        body = (
            f"{urgency_line}আমাদের বিলিং দল আপনার পেমেন্ট, ইনভয়েস এবং লেনদেনের তথ্য যাচাই করছে।\n\n"
            "নিশ্চিত হলেই আমরা দ্রুত রিফান্ড বা সংশোধিত ইনভয়েস প্রক্রিয়া করে আপনাকে জানাব।"
        )
    elif category == "technical":
        urgency_line = "আমাদের প্রযুক্তি দল এই সমস্যাটিকে উচ্চ অগ্রাধিকার দিয়ে দেখছে। " if is_high_priority else ""
        body = (
            f"{urgency_line}আমরা আপনার জানানো কারিগরি সমস্যার লগ পরীক্ষা করছি।\n\n"
            "সম্ভব হলে সঠিক সময় বা ত্রুটি বার্তাটি আমাদের সাথে শেয়ার করুন যাতে দ্রুত সমাধান করা যায়।"
        )
    elif category == "account":
        urgency_line = "আমরা আপনার অ্যাকাউন্টের অ্যাক্সেস পুনরুদ্ধারে অগ্রাধিকার দিচ্ছি। " if is_high_priority else ""
        body = (
            f"{urgency_line}আমাদের অ্যাকাউন্ট সাপোর্ট দল আপনার প্রোফাইল ও যাচাইকরণ তথ্য পরীক্ষা করছে।\n\n"
            "নিরাপত্তা যাচাইয়ের জন্য অনুগ্রহ করে আপনার নিবন্ধিত ইমেইল নিশ্চিত করুন।"
        )
    else:
        body = (
            "আমরা আপনার অনুরোধটি পেয়েছি এবং সংশ্লিষ্ট বিশেষজ্ঞের কাছে পাঠিয়েছি।\n\n"
            "আমরা বিস্তারিত পর্যালোচনা করে শীঘ্রই আপনাকে পরবর্তী পদক্ষেপ জানাব।"
        )

    return f"{greeting}\n\n{body}\n\nশুভেচ্ছান্তে,\n{agent_name}"


def _banglish_draft(
    *,
    ticket_number: str,
    customer_name: str,
    category: str,
    is_high_priority: bool,
    is_ransomware: bool,
    agent_name: str,
) -> str:
    greeting = f"Nomoshkar {customer_name},\n\nApnar ticket {ticket_number} niye Cehpoint Support-e jogajog korar jonno dhonnobad."

    if category == "security incident":
        if is_ransomware:
            body = (
                "Amader Security Team ei ghotona-ke urgent priority hisebe escalate koreche.\n\n"
                "Doya kore ekhoni ei containment steps-gulo follow korun:\n"
                "1. Affected computer ba server-gulo ekhoni network (Wi-Fi/LAN) theke disconnect korun, kintu system power off korben na.\n"
                "2. Kono ransom pay korben na ebong encrypted file ba log delete korben na.\n"
                "3. Ekta safe device theke sob active session revoke korun ebong password o API key change korun.\n\n"
                "Amader security engineer apnar case-ta dekhchen ebong khub taratari update deben."
            )
        else:
            body = (
                "Amader Security Team apnar report-ta priority diye check korche.\n\n"
                "Immediate safety-r jonno doya kore sob active session logout korun, MFA enable korun, ebong password reset korun."
            )
    elif category == "billing":
        urgency_line = "Amra etake priority billing review-er jonno mark korechi. " if is_high_priority else ""
        body = (
            f"{urgency_line}Amader Billing Team apnar payment, invoice ebong transaction reference verify korche.\n\n"
            "Confirm holei amra refund ba updated invoice process kore apnake janabo."
        )
    elif category == "technical":
        urgency_line = "Amader engineering team ei issue-ta high priority diye dekhche. " if is_high_priority else ""
        body = (
            f"{urgency_line}Amra apnar report kora technical issue-r logs check korchi.\n\n"
            "Jodi sombhob hoy, exact timestamp ba error code share korle amra aro taratari solve korte parbo."
        )
    elif category == "account":
        urgency_line = "Amra apnar account access restore korar bishoy-e priority dichi. " if is_high_priority else ""
        body = (
            f"{urgency_line}Amader Account Team apnar profile ebong verification status check korche.\n\n"
            "Verification complete korar jonno doya kore apnar registered email confirm korun."
        )
    else:
        body = (
            "Amra apnar request-ta peyechi ebong relevant specialist-ke assign korechi.\n\n"
            "Amra details review kore khub shighroi apnake janabo."
        )

    return f"{greeting}\n\n{body}\n\nDhonnobad,\n{agent_name}"


def _try_gemini_draft(
    *,
    ticket: Ticket,
    customer_body: str,
    agent_name: str,
) -> Optional[str]:
    api_key = (settings.gemini_api_key or "").strip().strip('"').strip("'")
    if not api_key:
        return None

    model = (settings.gemini_model or "").strip().strip('"').strip("'") or "gemini-flash-latest"

    lang_instructions = {
        "english": "English in Latin script",
        "hindi": "Hindi strictly in Devanagari script (हिन्दी)",
        "hinglish": "Hinglish (romanised Hindi) strictly in Latin script",
        "bangla": "Bangla strictly in Bengali script (বাংলা)",
        "banglish": "Banglish (romanised Bangla) strictly in Latin script",
    }
    target_lang = lang_instructions.get(ticket.language, "English in Latin script")
    security_note = (
        "Because this is a security incident, include concrete immediate containment steps "
        "(isolate affected hosts, revoke sessions, rotate credentials/API keys, do not pay ransom)."
        if ticket.category == "security incident"
        else ""
    )

    prompt = (
        f"You are {agent_name}, a helpful support agent at Cehpoint Helpdesk.\n"
        f"Write a polite, concise, actionable customer support reply to ticket {ticket.ticket_number}.\n"
        f"Language & script requirement: Reply STRICTLY in {target_lang}. Do not switch languages.\n"
        f"Category: {ticket.category}. Urgency: {ticket.urgency}. {security_note}\n"
        f"Customer name: {ticket.customer_name}\n"
        f"Subject: {ticket.subject}\n"
        f"Customer message: {customer_body[:1500]}\n"
        "Output only the reply message text."
    )

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 1024},
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        candidates = data.get("candidates") or []
        if not candidates:
            logger.warning(
                "Gemini API returned no candidates for model=%s ticket=%s: %s",
                model,
                ticket.ticket_number,
                data.get("promptFeedback") or data,
            )
            return None
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            logger.warning(
                "Gemini API returned empty text for model=%s ticket=%s finishReason=%s",
                model,
                ticket.ticket_number,
                candidates[0].get("finishReason"),
            )
            return None
        return text
    except urllib.error.HTTPError as exc:
        error_body = ""
        try:
            error_body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        logger.error(
            "Gemini API HTTP %s for model=%s ticket=%s: %s",
            exc.code,
            model,
            ticket.ticket_number,
            error_body or exc.reason,
        )
        return None
    except urllib.error.URLError as exc:
        logger.error(
            "Gemini API network/URL error for model=%s ticket=%s: %s",
            model,
            ticket.ticket_number,
            exc.reason,
        )
        return None
    except (TimeoutError, json.JSONDecodeError, KeyError, IndexError) as exc:
        logger.error(
            "Gemini API response/timeout error for model=%s ticket=%s: %r",
            model,
            ticket.ticket_number,
            exc,
        )
        return None
    except Exception as exc:
        logger.exception(
            "Unexpected Gemini API error for model=%s ticket=%s: %r",
            model,
            ticket.ticket_number,
            exc,
        )
        return None


def generate_reply_draft(
    *,
    ticket: Ticket,
    customer_body: str,
    agent_name: str = "Cehpoint Support",
) -> tuple[str, DraftSource]:
    """Generate a reply draft using Gemini if configured, else deterministic offline templates."""
    llm_draft = _try_gemini_draft(
        ticket=ticket,
        customer_body=customer_body,
        agent_name=agent_name,
    )
    if llm_draft:
        return llm_draft, "gemini"

    offline_draft = generate_offline_reply_draft(
        ticket_number=ticket.ticket_number,
        customer_name=ticket.customer_name,
        subject=ticket.subject,
        body=customer_body,
        language=ticket.language,
        category=ticket.category,
        urgency=ticket.urgency,
        agent_name=agent_name,
    )
    return offline_draft, "offline_template"
