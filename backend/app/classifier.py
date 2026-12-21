"""Baseline deterministic script/language detection and triage classification."""

from dataclasses import dataclass
import re

# Exclude shared Indic danda punctuation (U+0964, U+0965) used in both Hindi and Bangla.
DEVANAGARI_RE = re.compile(r"[\u0900-\u0963\u0966-\u097F]")
BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
LATIN_RE = re.compile(r"[A-Za-z]")
WORD_RE = re.compile(r"[A-Za-z0-9\u0900-\u097F\u0980-\u09FF]+")

# High-signal romanised lexical markers for Hinglish vs Banglish disambiguation.
HINGLISH_MARKERS = {
    "mera", "meri", "mere", "nahi", "nhi", "hai", "hain", "hua", "hui", "ho",
    "kar", "karo", "kijiye", "karna", "paisa", "paise", "kat", "gaya", "gayi",
    "gaye", "abhi", "bahut", "zaruri", "jaldi", "madad", "kripya", "aap",
    "aapka", "hum", "humara", "bhai", "sir", "chahiye", "problem", "khata",
    "mein", "main", "ka", "ki", "ke", "se", "par", "nahin", "raha", "rahi",
    "sakta", "sakti", "kyun", "kya", "lekin", "bilkul", "wapas", "bhejo",
    "batao", "dikkat", "pareshani", "chal", "khul", "gaya", "galti", "dobara",
}

BANGLISH_MARKERS = {
    "amar", "amader", "ami", "apni", "apnar", "korchi", "korte", "koren",
    "korun", "korbo", "hocche", "hoyeche", "hoyni", "hoye", "geche", "na",
    "nai", "taka", "kete", "niyeche", "ekhon", "khub", "dorkar", "taratari",
    "sahajjo", "doya", "kore", "ebong", "kintu", "karon", "ki", "keno",
    "parchi", "parchhi", "khulche", "cholche", "jache", "jachhe", "ache",
    "achhe", "bujhte", "dada", "bhai", "kono", "shomossha", "somossa", "bill",
    "ferot", "pathan", "dite", "holo", "chilo", "theke", "sathe", "shob",
    "sob", "ekta", "amar", "tai", "jodi", "tahole", "naki", "deben",
}

# Category keyword signals across all 5 languages and scripts.
CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "security incident": (
        # English / shared
        "ransomware", "hacked", "hack", "breach", "phishing", "malware", "virus",
        "trojan", "encrypted", "ransom", "compromised", "unauthorized", "unauthorised",
        "stolen", "leak", "leaked", "ddos", "exploit", "attacker", "suspicious",
        "extortion", "keylogger", "spyware", "bitcoin", "decrypt",
        # Hindi Devanagari
        "रैंसमवेयर", "हैक", "फिशिंग", "मैलवेयर", "वायरस", "एन्क्रिप्ट", "फिरौती",
        "डेटा लीक", "अनधिकृत", "संदिग्ध", "हमला", "सुरक्षा", "बिटकॉइन", "अटैक",
        # Hinglish
        "hack ho", "account hack", "paisa chori", "data chori", "file lock",
        "files encrypt", "ajnabi login", "fraud link", "scam link", "firoti",
        # Bangla Bengali
        "র‍্যানসমওয়্যার", "হ্যাক", "ফিশিং", "ম্যালওয়্যার", "ভাইরাস", "এনক্রিপ্ট",
        "মুক্তিপণ", "ডেটা লিক", "অননুমোদিত", "সন্দেহজনক", "আক্রমণ", "নিরাপত্তা",
        # Banglish
        "hack hoyeche", "file encrypt", "file lock", "churi", "scam", "fraud",
        "muktipon", "ochena login", "account churi",
    ),
    "billing": (
        "invoice", "refund", "payment", "charged", "charge", "double", "billing",
        "subscription", "receipt", "gst", "tax", "upi", "card", "credit", "debit",
        "deducted", "renewal", "cancel plan", "pricing", "plan", "auto-debit",
        "transaction", "failed payment", "overcharged", "settlement", "payout",
        # Hindi Devanagari
        "बिल", "इनवॉइस", "रिफंड", "भुगतान", "पेमेंट", "पैसे", "कट गए", "कट",
        "सब्सक्रिप्शन", "रसीद", "चार्ज", "शुल्क", "टैक्स", "जीएसटी", "कार्ड",
        "लेनदेन", "वापस",
        # Hinglish
        "paisa", "paise", "kat gaya", "kat gaye", "double charge", "bill galat",
        "wapas", "refund chahiye", "payment fail", "upi se",
        # Bangla Bengali
        "বিল", "ইনভয়েস", "রিফান্ড", "পেমেন্ট", "টাকা", "কেটে", "সাবস্ক্রিপশন",
        "রসিদ", "চার্জ", "কর", "লেনদেন", "ফেরত", "নবায়ন", "কার্ড",
        # Banglish
        "taka", "kete niyeche", "ferot", "bill beshi", "payment fail",
        "transaction fail", "double kata",
    ),
    "technical": (
        "error", "bug", "crash", "crashes", "timeout", "500", "502", "503", "504",
        "404", "api", "webhook", "latency", "slow", "down", "outage", "broken",
        "loading", "freeze", "sync", "database", "server", "ssl", "dns", "deploy",
        "integration", "sdk", "dashboard", "upload", "export", "exception",
        # Hindi Devanagari
        "त्रुटि", "एरर", "बग", "क्रैश", "सर्वर", "डाउन", "धीमा", "लोड", "एपीआई",
        "तकनीकी", "समस्या", "काम नहीं", "फ्रीज", "अपलोड", "टाइमआउट", "खराब",
        # Hinglish
        "kaam nahi", "nahi chal", "crash ho", "load nahi", "hang ho", "slow chal",
        "server down", "error aa raha", "dikkat aa rahi", "fail ho raha",
        # Bangla Bengali
        "ত্রুটি", "এরর", "বাগ", "ক্র্যাশ", "সার্ভার", "ডাউন", "ধীর", "লোড",
        "এপিআই", "কারিগরি", "সমস্যা", "কাজ করছে না", "আপলোড", "টাইমআউট",
        # Banglish
        "kaaj korche na", "kaj korche na", "cholche na", "load hocche na",
        "crash korche", "error dicche", "slow hocche", "hang korche",
        "shomossha", "somossa",
    ),
    "account": (
        "login", "log in", "signin", "sign in", "password", "reset", "otp", "mfa",
        "2fa", "locked", "lockout", "verify", "verification", "kyc", "email change",
        "profile", "role", "permission", "sso", "invite", "deactivate", "username",
        "register", "signup", "access",
        # Hindi Devanagari
        "लॉगिन", "पासवर्ड", "रीसेट", "ओटीपी", "खाता", "अकाउंट", "सत्यापन", "लॉक",
        "प्रोफ़ाइल", "प्रोफाइल", "केवाईसी", "एक्सेस", "अनुमति", "पंजीकरण", "आईडी",
        # Hinglish
        "login nahi", "password bhul", "otp nahi", "account lock", "khata band",
        "access nahi", "verify nahi", "profile update", "email badalna",
        # Bangla Bengali
        "লগইন", "পাসওয়ার্ড", "রিসেট", "ওটিপি", "অ্যাকাউন্ট", "যাচাই", "লক",
        "প্রোফাইল", "কেওয়াইসি", "অ্যাক্সেস", "অনুমতি", "নিবন্ধন", "ইমেইল",
        # Banglish
        "login hocche na", "password vule", "password bhule", "otp asche na",
        "account lock", "profile update", "verify hocche na", "access pai na",
    ),
    "other": (
        "feedback", "feature request", "suggestion", "partnership", "demo",
        "documentation", "docs", "training", "onboarding", "webinar", "question",
        "inquiry", "enquiry", "general", "roadmap", "thanks", "appreciation",
        "office hours", "certificate", "brochure",
        # Hindi Devanagari
        "सुझाव", "फीडबैक", "डेमो", "प्रशिक्षण", "जानकारी", "साझेदारी", "दस्तावेज़",
        "वेबिनार", "सामान्य", "धन्यवाद", "पूछताछ",
        # Hinglish
        "sujhav", "jaankari", "jankari", "demo chahiye", "feature add", "general sawal",
        "training kab", "docs kahan",
        # Bangla Bengali
        "মতামত", "পরামর্শ", "ডেমো", "প্রশিক্ষণ", "তথ্য", "অংশীদারিত্ব", "নথি",
        "ওয়েবিনার", "সাধারণ", "ধন্যবাদ", "জিজ্ঞাসা",
        # Banglish
        "poramorsho", "motamot", "tottho", "demo lagbe", "training kobe",
        "sadaron proshno", "sadharon proshno", "dhonnobad",
    ),
}

URGENT_KEYWORDS = (
    "ransomware", "hacked", "breach", "compromised", "encrypted", "ransom",
    "extortion", "production down", "outage", "critical", "urgent", "asap",
    "immediately", "emergency", "p0", "sev1", "data leak", "all users affected",
    # Hindi
    "रैंसमवेयर", "हैक", "फिरौती", "तुरंत", "अत्यावश्यक", "गंभीर", "इमरजेंसी", "डेटा लीक",
    # Hinglish
    "turant", "abhi turant", "bahut zaruri", "emergency", "sab band",
    # Bangla
    "র‍্যানসমওয়্যার", "হ্যাক", "মুক্তিপণ", "জরুরি", "অবিলম্বে", "এখনই", "গুরুতর", "ডেটা লিক",
    # Banglish
    "ekhoni", "khub joruri", "joruri", "taratari", "sob bondho",
)

HIGH_KEYWORDS = (
    "blocked", "unable", "cannot", "failed", "failing", "double charged",
    "overcharged", "500", "502", "503", "crash", "deadline", "locked out",
    "stolen", "unauthorized", "unauthorised", "phishing", "suspicious",
    # Hindi
    "बंद", "असमर्थ", "विफल", "फेल", "डबल", "लॉक", "अनधिकृत", "संदिग्ध",
    # Hinglish
    "band ho", "fail ho", "nahi ho raha", "dobara kat", "lock ho",
    # Bangla
    "বন্ধ", "ব্যর্থ", "দুইবার", "লক", "অননুমোদিত", "সন্দেহজনক",
    # Banglish
    "bondho", "hoyeche na", "hoyni", "dui bar", "parchi na",
)

LOW_KEYWORDS = (
    "feedback", "suggestion", "feature request", "roadmap", "brochure",
    "documentation", "webinar", "when convenient", "no rush", "thanks",
    "appreciation", "general question",
    # Hindi
    "सुझाव", "फीडबैक", "धन्यवाद", "कोई जल्दी नहीं", "सामान्य जानकारी",
    # Hinglish
    "koi jaldi nahi", "sujhav", "feature idea", "dhanyavad",
    # Bangla
    "মতামত", "পরামর্শ", "ধন্যবাদ", "তাড়া নেই", "সাধারণ তথ্য",
    # Banglish
    "tara nei", "poramorsho", "dhonnobad", "no rush",
)


@dataclass(frozen=True)
class ClassificationResult:
    language: str
    script: str
    category: str
    urgency: str
    confidence: float
    matched_keywords: list[str]


def detect_script_and_language(text: str) -> tuple[str, str]:
    """Detect Unicode script and infer one of the 5 supported languages."""
    dev_count = len(DEVANAGARI_RE.findall(text))
    ben_count = len(BENGALI_RE.findall(text))
    lat_count = len(LATIN_RE.findall(text))

    non_latin = dev_count + ben_count
    total = non_latin + lat_count

    if total == 0:
        return "latin", "english"

    if dev_count >= 3 and ben_count >= 3:
        primary = "hindi" if dev_count >= ben_count else "bangla"
        return "mixed", primary

    if dev_count > 0:
        ratio = dev_count / total
        if ben_count > 0 and ben_count / total >= 0.15:
            return "mixed", "hindi" if dev_count >= ben_count else "bangla"
        script = "mixed" if (lat_count / total >= 0.35 and dev_count >= 3) else "devanagari"
        if ratio >= 0.2:
            return script, "hindi"

    if ben_count > 0:
        ratio = ben_count / total
        script = "mixed" if (lat_count / total >= 0.35 and ben_count >= 3) else "bengali"
        if ratio >= 0.2:
            return script, "bangla"

    tokens = {tok.lower() for tok in WORD_RE.findall(text)}
    hi_hits = len(tokens & HINGLISH_MARKERS)
    bn_hits = len(tokens & BANGLISH_MARKERS)

    if hi_hits >= 2 and hi_hits > bn_hits:
        return "latin", "hinglish"
    if bn_hits >= 2 and bn_hits > hi_hits:
        return "latin", "banglish"
    if hi_hits == 1 and bn_hits == 0 and any(w in tokens for w in ("mera", "nahi", "kijiye", "kripya", "paisa", "zaruri", "gaya", "chahiye")):
        return "latin", "hinglish"
    if bn_hits == 1 and hi_hits == 0 and any(w in tokens for w in ("amar", "korchi", "hoyeche", "taka", "dorkar", "taratari", "sahajjo", "shomossha")):
        return "latin", "banglish"

    return "latin", "english"


def classify_ticket(
    subject: str,
    body: str,
    language_hint: str | None = None,
    category_hint: str | None = None,
    urgency_hint: str | None = None,
) -> ClassificationResult:
    """Classify language, script, category, urgency, and confidence for a ticket."""
    combined = f"{subject} {body}".strip()
    lower = combined.lower()

    detected_script, detected_lang = detect_script_and_language(combined)
    language = language_hint if language_hint in {"english", "hindi", "hinglish", "bangla", "banglish"} else detected_lang

    scores: dict[str, int] = {}
    matched_by_cat: dict[str, list[str]] = {}
    for cat, keywords in CATEGORY_KEYWORDS.items():
        hits = [kw for kw in keywords if kw in lower]
        # Give subject matches slightly higher weight.
        subject_lower = subject.lower()
        subj_hits = [kw for kw in keywords if kw in subject_lower]
        scores[cat] = len(hits) + len(subj_hits)
        matched_by_cat[cat] = hits

    # Escalate explicit ransomware / hacked signals strongly to security incident.
    best_cat = max(scores, key=lambda c: (scores[c], 1 if c == "security incident" else 0))
    best_score = scores[best_cat]

    if category_hint in CATEGORY_KEYWORDS:
        category = category_hint
        confidence = 0.88
        matched = matched_by_cat.get(category_hint, [])
    elif best_score == 0:
        category = "other"
        confidence = 0.38
        matched = []
    else:
        sorted_scores = sorted(scores.values(), reverse=True)
        runner_up = sorted_scores[1] if len(sorted_scores) > 1 else 0
        margin = best_score - runner_up
        raw_conf = 0.56 + min(best_score, 5) * 0.06 + min(margin, 3) * 0.04
        category = best_cat
        confidence = round(min(raw_conf, 0.98), 2)
        matched = matched_by_cat[best_cat][:6]

    # Determine urgency
    if urgency_hint in {"low", "medium", "high", "urgent"}:
        urgency = urgency_hint
    elif any(kw in lower for kw in URGENT_KEYWORDS):
        urgency = "urgent"
    elif category == "security incident" and any(kw in lower for kw in ("ransom", "hack", "हैक", "হ্যাক", "encrypt", "breach", "leak")):
        urgency = "urgent"
    elif any(kw in lower for kw in HIGH_KEYWORDS):
        urgency = "high"
    elif any(kw in lower for kw in LOW_KEYWORDS) or category == "other":
        urgency = "low" if any(kw in lower for kw in LOW_KEYWORDS) else "medium"
    else:
        urgency = "medium"

    return ClassificationResult(
        language=language,
        script=detected_script,
        category=category,
        urgency=urgency,
        confidence=confidence,
        matched_keywords=matched,
    )
