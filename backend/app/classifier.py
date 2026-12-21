"""Deterministic multilingual script/language detection and triage classification."""

from dataclasses import dataclass
import re

# Exclude shared Indic danda punctuation (U+0964, U+0965) used in both Hindi and Bangla.
DEVANAGARI_RE = re.compile(r"[\u0900-\u0963\u0966-\u097F]")
BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
LATIN_RE = re.compile(r"[A-Za-z]")
WORD_RE = re.compile(r"[A-Za-z0-9\u0900-\u0963\u0966-\u097F\u0980-\u09FF]+")

# High-signal romanised lexical markers for Hinglish vs Banglish disambiguation.
HINGLISH_MARKERS = {
    "mera", "meri", "mere", "aap", "aapka", "aapki", "aapke", "hum", "hamara",
    "hamari", "hamare", "humara", "maine", "mujhe", "humein", "unhe", "unki",
    "unka", "apna", "apni", "apne", "koi", "kuch", "sab", "saare", "saari",
    "mein", "main", "ka", "ki", "ke", "se", "par", "pe", "ko", "tak", "liye",
    "wala", "wali", "wale", "bhi", "aur", "ya", "lekin", "kyun", "kya", "kab",
    "kahan", "kaise", "kaunsa", "kaunsi", "kaun", "nahi", "nhi", "nahin", "mat",
    "phir", "toh", "bina", "pehle", "baad", "beech", "upar", "neeche", "andar",
    "bahar", "paas", "saath", "wajah", "hisab", "baare", "abhi", "kal", "aaj",
    "hai", "hain", "tha", "thi", "the", "hua", "hui", "hue", "ho", "hota",
    "hoti", "hote", "hoga", "hogi", "honge", "kar", "karo", "kijiye", "karna",
    "karta", "karti", "karte", "kiya", "kiye", "karein", "karun", "sakta",
    "sakti", "sakte", "raha", "rahi", "rahe", "gaya", "gayi", "gaye", "diya",
    "diye", "di", "dijiye", "dein", "dedo", "mila", "mili", "mil", "aaya",
    "aayi", "aaye", "aa", "aata", "ja", "jana", "chala", "chal", "khul",
    "kat", "kaatna", "bhej", "bhejo", "bhejiye", "bheja", "batao", "bataya",
    "banao", "bana", "bhar", "badal", "badalna", "lag", "laga", "lagi", "lagta",
    "rok", "roko", "khol", "kholo", "pakda", "nikala", "chhod", "utha", "chhapne",
    "sake", "pahuche", "chahiye", "padta", "pad", "atke", "atak", "ruka", "ruk",
    "paisa", "paise", "khata", "madad", "kripya", "shukriya", "dhanyavad",
    "bahut", "zaruri", "jaldi", "turant", "bilkul", "wapas", "dikkat", "pareshani",
    "galti", "galat", "dobara", "chhota", "chhote", "bada", "badi", "zyada",
    "thoda", "purana", "purane", "naya", "naye", "nayi", "sirf", "poora",
    "poori", "sabhi", "alag", "halka", "saaf", "accha", "ghanta",
    "ghante", "din", "mahine", "mahina", "hafte", "subah", "dopahar", "raat",
    "agle", "agli", "pichle", "pichli", "sahi", "band", "chalu", "khali",
    "anjaan", "chori", "firoti", "dono", "teen", "do", "ek", "bhai", "logon",
    "baat", "jankari", "jaankari", "sujhav", "sawal", "tarika", "ab",
    "har", "sir", "naam", "shehar", "waqt", "samay", "jagah", "chhutti",
}

BANGLISH_MARKERS = {
    "amar", "amader", "ami", "amra", "apni", "apnar", "apnader", "tumi",
    "tomar", "ora", "oder", "keu", "kono", "kichu", "kisu", "shob", "sob",
    "sobai", "ekta", "duito", "tinte", "char", "ekjon", "shokol",
    "er", "te", "e", "ke", "r", "theke", "sathe", "diye", "niye", "jonne",
    "jonno", "por", "pore", "age", "agei", "majhe", "majhkhane", "opore",
    "opor", "niche", "bhetore", "baire", "kache", "karone", "karon", "ebong",
    "ar", "kintu", "tai", "jodi", "tahole", "naki", "ba", "na", "nai", "nei",
    "ki", "keno", "kobe", "kothay", "kibhabe", "kon", "ekhon", "ekhono",
    "ekhoni", "tokhon", "goto", "agami", "notun", "purono", "shudhu",
    "sudhu", "tobuo", "charai", "chara", "puro", "pray", "bar", "baar",
    "korchi", "korte", "koren", "korun", "korbo", "korle", "korche", "korchen",
    "korechi", "korechen", "koreche", "kore", "korar", "hocche", "hoyeche",
    "hoyni", "hoye", "hobe", "holo", "howar", "hoto", "geche", "gechen",
    "gelo", "gelam", "ache", "achhe", "chilo", "thake", "thakleo", "thakun",
    "kete", "kata", "katche", "katben", "niyeche", "nicche", "aseni",
    "asche", "ase", "eseche", "esheche", "jacche", "jache", "jabe", "jay",
    "parchi", "parchhi", "parchen", "parbo", "paren", "khulche", "khulun",
    "khulte", "khullei", "cholche", "cholbe", "deben", "din", "dite", "dhorchen",
    "dhoreche", "dhokeni", "dhore", "dicche", "diyechen", "diyeche", "dilo",
    "pabo", "pai", "peyechi", "peyechen", "pathan", "pathaben", "pathalam",
    "pathacche", "pathiye", "janaben", "bolun", "bolchi", "dekhun", "dekhacche",
    "dekhay", "dekhchen", "dekhchi", "dekhte", "thaman", "thik", "atke",
    "hariye", "hariyeche", "bhenge", "bodle", "bodlanor", "chapte", "rakhbo",
    "rakhte", "rekhe", "lagbe", "lagche", "legeche", "bujhte", "joma", "sesh",
    "poucheni", "pouche", "banan", "bananor", "khujle", "gayeb", "uthe",
    "taka", "ferot", "dorkar", "taratari", "sahajjo", "sahajjer", "doya",
    "khub", "ektu", "ekdom", "shomossha", "somossa", "vul", "bhul", "beshi",
    "kom", "choto", "boro", "halka", "bhalo", "faka", "bondho", "chalu",
    "joruri", "tara", "dada", "didi", "bhai", "dhonnobad", "poramorsho",
    "motamot", "tottho", "somoy", "ghonta", "ghontay", "maser", "mase",
    "soptahe", "sokal", "dupurer", "bikel", "kalke", "aajke", "aajkei",
    "sombar", "shukrobar", "kaaj", "kaj", "nam", "namer", "sohor", "ochena",
    "ojana", "churi", "muktipon", "bodole", "dui", "tin", "gun", "gulo",
    "niyom", "kotha", "jayga", "chutir", "proshno", "shohoj", "sohoj",
}

AMBIGUOUS_ROMAN = {
    "bhai", "bill", "sir", "e", "r", "ar", "di", "do", "ki", "din", "ek",
    "plan", "error", "problem", "demo", "chat", "the", "main", "par", "be", "mat", "bar",
}

STRONG_HINGLISH_UNIQUE = {
    "mera", "meri", "mere", "nahi", "nhi", "nahin", "kijiye", "kripya", "paisa",
    "paise", "zaruri", "gaya", "gayi", "gaye", "chahiye", "hai", "hain", "hua",
    "hui", "kya", "kyun", "raha", "rahi", "rahe", "mein", "bhejo", "bhejiye",
    "dikkat", "dhanyavad", "shukriya", "turant", "karein", "karo", "kaunsa",
    "dijiye", "wala", "wali", "wale", "aapka", "aapki", "hamara", "humara",
    "batao", "lekin", "matlab", "jaldi", "bahut", "pichle", "agle",
}

STRONG_BANGLISH_UNIQUE = {
    "amar", "amader", "ami", "amra", "apnar", "korchi", "korche", "korchen",
    "korle", "korun", "korbo", "koren", "hocche", "hoyeche", "hoyni", "taka",
    "kete", "niyeche", "dorkar", "taratari", "sahajjo", "shomossha", "somossa",
    "ferot", "pathan", "pathaben", "eseche", "aseni", "peyechi", "peyechen",
    "lagbe", "khulche", "cholche", "dicche", "dekhacche", "dekhay", "deben",
    "ghonta", "ghontay", "bondho", "ekhoni", "ekhono", "joruri", "dhonnobad",
    "poramorsho", "theke", "jonne", "jonno", "ebong", "kintu", "thaman",
    "kibhabe", "kothay", "kobe", "shob", "tobuo", "naki", "dada",
}

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "security incident": (
        "ransomware", "hacked", "hack", "breach", "phishing", "malware", "virus",
        "trojan", "encrypted", "ransom", "compromised", "unauthorized", "unauthorised",
        "stolen", "leak", "leaked", "ddos", "exploit", "attacker", "suspicious",
        "extortion", "keylogger", "spyware", "bitcoin", "decrypt", "scam",
        "security", "soc 2", "soc2", "vapt", "allowlist", "unrecognized",
        "takeover", "credential-stuffing", "credential stuffing", "exfiltration",
        "exposed", "misconfigured", "s3 share", "api key", "revoke", "hmac",
        "data retention", "password policy", "failed login", "failed logins",
        "lookalike", "clone", "cloning", "public repo", "public github",
        "security review", "security sheet", "security questionnaire", "audit log",
        # Hindi Devanagari
        "रैंसमवेयर", "हैक", "फिशिंग", "मैलवेयर", "वायरस", "एन्क्रिप्ट", "फिरौती",
        "डेटा लीक", "अनधिकृत", "संदिग्ध", "हमला", "सुरक्षा", "बिटकॉइन", "अटैक",
        "अनजान", "लीक", "नकली", "अलाउलिस्ट", "पासवर्ड नीति", "रिटेंशन", "असफल लॉगिन",
        "धोखाधड़ी", "चोरी", "hmac", "api कुंजी", "स्टेजिंग कुंजी", "टोकन लीक",
        # Hinglish
        "hack ho", "account hack", "paisa chori", "data chori", "file lock",
        "files encrypt", "ajnabi login", "fraud link", "scam link", "firoti",
        "scam mail", "anjaan", "api key", "token leak", "security report",
        "security review", "staging key", "fake sms", "failed login",
        # Bangla Bengali
        "র‍্যানসমওয়্যার", "হ্যাক", "ফিশিং", "ম্যালওয়্যার", "ভাইরাস", "এনক্রিপ্ট",
        "মুক্তিপণ", "ডেটা লিক", "অননুমোদিত", "সন্দেহজনক", "আক্রমণ", "নিরাপত্তা",
        "হামলা", "অচেনা", "অজানা", "ফাঁস", "ভুয়া", "নকল", "অ্যালাউলিস্ট",
        "পাসওয়ার্ড নীতি", "প্রতারণা", "চুরি", "ব্যর্থ লগইন", "স্টেজিং api",
        # Banglish
        "hack hoyeche", "file encrypt", "file lock", "churi", "scam", "fraud",
        "muktipon", "ochena login", "account churi", "ochena", "ojana",
        "security report", "security review", "token leak", "scam mail",
    ),
    "billing": (
        "invoice", "refund", "payment", "charged", "charge", "double", "billing",
        "subscription", "receipt", "gst", "tax", "upi", "card", "credit", "debit",
        "deducted", "renewal", "cancel plan", "pricing", "plan", "auto-debit",
        "transaction", "failed payment", "overcharged", "settlement", "payout",
        "proration", "po number", "credit note", "wire transfer", "escrow",
        "metered usage", "billing hold", "add-on", "billing portal", "overdue",
        "billing address", "igst", "cgst", "sgst", "seat", "seats",
        # Hindi Devanagari
        "बिल", "इनवॉइस", "रिफंड", "भुगतान", "पेमेंट", "पैसे", "कट गए", "कट",
        "सब्सक्रिप्शन", "रसीद", "चार्ज", "शुल्क", "टैक्स", "जीएसटी", "कार्ड",
        "लेनदेन", "वापस", "क्रेडिट नोट", "ऑटो-डेबिट", "नवीनीकरण", "सीट", "यूपीआई",
        "पीओ नंबर", "बिलिंग", "डेबिट", "ओवरड्यू", "मीटर", "कोटेशन", "ऐड-ऑन",
        # Hinglish
        "paisa", "paise", "kat gaya", "kat gaye", "double charge", "bill galat",
        "wapas", "refund chahiye", "payment fail", "upi se", "kat raha",
        "auto-debit", "renewal", "credit note", "po number", "billing",
        # Bangla Bengali
        "বিল", "ইনভয়েস", "রিফান্ড", "পেমেন্ট", "টাকা", "কেটে", "সাবস্ক্রিপশন",
        "রসিদ", "চার্জ", "কর", "লেনদেন", "ফেরত", "নবায়ন", "কার্ড",
        "ক্রেডিট নোট", "অটো-ডেবিট", "পিও নম্বর", "বিলিং", "জিএসটি", "বকেয়া",
        "অ্যাড-অন", "কোটেশন", "সিট", "ডেবিট", "মিটার",
        # Banglish
        "taka", "kete niyeche", "ferot", "bill beshi", "payment fail",
        "transaction fail", "double kata", "katche", "kata", "kete",
        "renewal", "credit note", "po number", "billing", "auto-debit",
    ),
    "technical": (
        "error", "bug", "crash", "crashes", "timeout", "500", "502", "503", "504",
        "404", "api", "webhook", "latency", "slow", "down", "outage", "broken",
        "loading", "freeze", "sync", "database", "server", "ssl", "dns", "deploy",
        "integration", "sdk", "dashboard", "upload", "export", "exception",
        "ui overlap", "csv", "tooltip", "firefox", "chrome", "safari", "tls",
        "timezone", "table border", "print", "scheduled report", "hyphen",
        "search filter", "graph blank", "chart", "attachment", "worker node",
        "memory", "reload", "parser", "pipeline", "http", "pdf", "mb",
        # Hindi Devanagari
        "त्रुटि", "एरर", "बग", "क्रैश", "सर्वर", "डाउन", "धीमा", "लोड", "एपीआई",
        "तकनीकी", "समस्या", "काम नहीं", "फ्रीज", "अपलोड", "टाइमआउट", "खराब",
        "यूआई", "ओवरलैप", "सीएसवी", "एक्सपोर्ट", "वेबहुक", "टूलटिप", "फ़ायरफ़ॉक्स",
        "क्रोम", "सफारी", "एसएसएल", "डेटाबेस", "सिंक", "ब्राउज़र", "ग्राफ", "चार्ट",
        "टाइमज़ोन", "अटैचमेंट", "आउटेज", "वर्कर", "पाइपलाइन", "tls", "ssl", "पीडीएफ",
        "सर्च", "हाइफन", "रिफ्रेश", "प्रिंट", "रिपोर्ट", "रीलोड", "हैंडशेक",
        # Hinglish
        "kaam nahi", "nahi chal", "crash ho", "load nahi", "hang ho", "slow chal",
        "server down", "error aa raha", "dikkat aa rahi", "fail ho raha",
        "ui overlap", "csv", "tooltip", "refresh", "graph", "hyphen", "sync",
        "export", "upload", "attachment", "outage", "worker", "crash", "slow",
        "tls", "ssl", "timeout", "webhook", "pipeline",
        # Bangla Bengali
        "ত্রুটি", "এরর", "বাগ", "ক্র্যাশ", "সার্ভার", "ডাউন", "ধীর", "লোড",
        "এপিআই", "কারিগরি", "সমস্যা", "কাজ করছে না", "আপলোড", "টাইমআউট",
        "ওভারল্যাপ", "সিএসভি", "এক্সপোর্ট", "ওয়েবহুক", "টুলটিপ", "ফায়ারফক্স",
        "ক্রোম", "সাফারি", "ডেটাবেস", "সিঙ্ক", "ব্রাউজার", "গ্রাফ", "চার্ট",
        "টাইমজোন", "অ্যাটাচমেন্ট", "আউটেজ", "ওয়ার্কার", "পাইপলাইন", "সার্চ",
        "হাইফেন", "রিফ্রেশ", "প্রিন্ট", "রিলোড", "ssl", "tls",
        # Banglish
        "kaaj korche na", "kaj korche na", "cholche na", "load hocche na",
        "crash korche", "error dicche", "slow hocche", "hang korche",
        "shomossha", "somossa", "ui overlap", "csv", "tooltip", "refresh",
        "graph", "hyphen", "sync", "export", "upload", "attachment", "outage",
        "worker", "crash", "tls", "ssl", "timeout", "webhook", "pipeline",
    ),
    "account": (
        "login", "log in", "signin", "sign in", "password", "reset", "otp", "mfa",
        "2fa", "locked", "lockout", "verify", "verification", "kyc", "email change",
        "profile", "role", "permission", "sso", "invite", "deactivate", "username",
        "register", "signup", "access", "display name", "auditor", "timezone",
        "inactive", "team lead", "suspended", "authenticator", "backup codes",
        "ownership transfer", "duplicate admin", "email alias", "domain verification",
        "invite link", "idp", "reminder", "on-call", "shift", "unlock",
        # Hindi Devanagari
        "लॉगिन", "पासवर्ड", "रीसेट", "ओटीपी", "खाता", "अकाउंट", "सत्यापन", "लॉक",
        "प्रोफ़ाइल", "प्रोफाइल", "केवाईसी", "एक्सेस", "अनुमति", "पंजीकरण", "आईडी",
        "ऑडिटर", "रोल", "निष्क्रिय", "आमंत्रण", "निलंबित", "अनलॉक", "सुपरवाइज़र",
        "ओनर", "ऑथेंटिकेटर", "sso", "2fa", "mfa", "otp", "kyc", "लॉकआउट",
        # Hinglish
        "login nahi", "password bhul", "otp nahi", "account lock", "khata band",
        "access nahi", "verify nahi", "profile update", "email badalna",
        "role", "sso", "2fa", "mfa", "otp", "kyc", "lock", "unlock", "invite",
        "suspend", "deactivate", "auditor", "display name", "permission", "transfer",
        # Bangla Bengali
        "লগইন", "পাসওয়ার্ড", "রিসেট", "ওটিপি", "অ্যাকাউন্ট", "যাচাই", "লক",
        "প্রোফাইল", "কেওয়াইসি", "অ্যাক্সেস", "অনুমতি", "নিবন্ধন", "ইমেইল",
        "অডিটর", "রোল", "নিষ্ক্রিয়", "আমন্ত্রণ", "সাসপেন্ডেড", "আনলক",
        "সুপারভাইজার", "ওনার", "অথেনটিকেটর", "sso", "2fa", "mfa", "otp",
        # Banglish
        "login hocche na", "password vule", "password bhule", "otp asche na",
        "account lock", "profile update", "verify hocche na", "access pai na",
        "role", "sso", "2fa", "mfa", "otp", "kyc", "lock", "unlock", "invite",
        "suspend", "auditor", "display name", "permission", "transfer",
    ),
    "other": (
        "feedback", "feature request", "suggestion", "partnership", "demo",
        "documentation", "docs", "training", "onboarding", "webinar", "question",
        "inquiry", "enquiry", "general", "roadmap", "thanks", "appreciation",
        "office hours", "certificate", "brochure", "reseller", "rfp", "slides",
        "briefing deck", "kickoff", "agenda", "contract", "redline", "press",
        "case-study", "case study", "sandbox", "media quote", "attestation",
        "announcement email", "outreach", "venue", "whatsapp", "shortcut",
        "workshop", "holiday", "executive",
        # Hindi Devanagari
        "सुझाव", "फीडबैक", "डेमो", "प्रशिक्षण", "जानकारी", "साझेदारी", "दस्तावेज़",
        "वेबिनार", "सामान्य", "धन्यवाद", "पूछताछ", "ब्रोशर", "प्रमाणपत्र", "वर्कशॉप",
        "रोडमैप", "पार्टनरशिप", "ट्रेनिंग", "rfp", "स्लाइड", "एजेंडा", "अनुबंध",
        "केस स्टडी", "सैंडबॉक्स", "अवकाश", "शॉर्टकट", "घोषणा", "व्हाट्सएप",
        # Hinglish
        "sujhav", "jaankari", "jankari", "demo chahiye", "feature add", "general sawal",
        "training kab", "docs kahan", "dhanyavad", "shukriya", "brochure", "webinar",
        "partnership", "reseller", "workshop", "certificate", "rfp", "slides",
        "agenda", "kickoff", "contract", "sandbox", "whatsapp", "shortcut",
        # Bangla Bengali
        "মতামত", "পরামর্শ", "ডেমো", "প্রশিক্ষণ", "তথ্য", "অংশীদারিত্ব", "নথি",
        "ওয়েবিনার", "সাধারণ", "ধন্যবাদ", "জিজ্ঞাসা", "ব্রোশিওর", "সনদপত্র",
        "কর্মশালা", "রোডম্যাপ", "rfp", "স্লাইড", "এজেন্ডা", "চুক্তি", "কেস স্টাডি",
        "স্যান্ডবক্স", "ছুটির দিন", "শর্টকাট", "ঘোষণা", "হোয়াটসঅ্যাপ",
        # Banglish
        "poramorsho", "motamot", "tottho", "demo lagbe", "training kobe",
        "sadaron proshno", "sadharon proshno", "dhonnobad", "brochure", "webinar",
        "partnership", "reseller", "workshop", "certificate", "rfp", "slides",
        "agenda", "kickoff", "contract", "sandbox", "whatsapp", "shortcut",
    ),
}

# Explicit high-priority security incident escalation keywords.
CRITICAL_SECURITY_KEYWORDS = (
    "ransomware", "hacked", "account hack", "hack ho", "hack hoyeche",
    "रैंसमवेयर", "हैक", "র‍্যানসমওয়্যার", "হ্যাক",
    "data breach", "data leak", "डेटा लीक", "ডেটা লিক",
    "extortion", "ransom note", "फिरौती", "মুক্তিপণ",
)

URGENT_KEYWORDS = (
    "ransomware", "hacked", "breach", "compromised", "encrypted", "ransom",
    "extortion", "production down", "outage", "critical", "urgent", "asap",
    "immediately", "emergency", "p0", "sev1", "data leak", "all users affected",
    "shut down in 2", "shutdown in 2", "2 hours", "20 minutes", "30 minutes",
    "1 hour", "on stage", "board-level", "board call", "sole on-call",
    "zero staff", "all shift", "all customer", "every corporate", "10x",
    "triple", "three duplicate", "last-minute",
    # Hindi
    "रैंसमवेयर", "हैक", "फिरौती", "तुरंत", "अत्यावश्यक", "गंभीर", "इमरजेंसी", "डेटा लीक",
    "2 घंटे", "20 मिनट", "30 मिनट", "1 घंटे", "दो घंटे", "अभी रोक", "पूरी तरह बंद",
    "तीन बार", "10 गुना", "मंच पर", "तत्काल", "आपातकालीन",
    # Hinglish
    "turant", "abhi turant", "bahut zaruri", "emergency", "sab band",
    "poori tarah", "teen baar", "2 ghante", "20 min", "30 min", "1 ghante",
    "stage par", "abhi roko", "abhi bhejo", "10x", "board call",
    # Bangla
    "র‍্যানসমওয়্যার", "হ্যাক", "মুক্তিপণ", "জরুরি", "অবিলম্বে", "এখনই", "গুরুতর", "ডেটা লিক",
    "২ ঘণ্টায়", "২০ মিনিটে", "৩০ মিনিটে", "১ ঘণ্টায়", "তিনবার", "১০ গুণ",
    "সম্পূর্ণ বন্ধ", "সম্পূর্ণ অচল", "মঞ্চে", "থামান",
    # Banglish
    "ekhoni", "khub joruri", "joruri", "taratari", "sob bondho", "shob bondho",
    "tin bar", "2 ghontay", "20 min", "30 min", "1 ghontay", "10 gun",
    "puro bondho", "stage e", "thaman", "board call",
)

HIGH_KEYWORDS = (
    "blocked", "unable", "cannot", "failed", "failing", "double charged",
    "overcharged", "500", "502", "503", "crash", "deadline", "locked out",
    "stolen", "unauthorized", "unauthorised", "phishing", "suspicious",
    "consistent http", "lagging by 45", "invalid ssl", "dropping attachments",
    "overdue after", "credit note", "before audit", "before friday",
    "tomorrow morning", "4 hours", "today", "this afternoon", "exposed",
    "malware", "trojan", "takeover", "credential-stuffing", "credential stuffing",
    "scam attachment", "missing sandbox", "disabled unexpectedly", "duplicate admin",
    "mandatory mfa", "domain verification broke",
    # Hindi
    "बंद", "असमर्थ", "विफल", "फेल", "दो बार", "डबल", "लॉक", "अनधिकृत", "मैलवेयर",
    "क्रैश", "कल", "शुक्रवार", "4 घंटे", "आज दोपहर", "ऑडिट", "लीक", "फिशिंग",
    "10 दिन", "अचानक", "हस्ताक्षर", "लगातार http", "ssl", "45 मिनट",
    # Hinglish
    "band ho", "fail ho", "nahi ho raha", "dobara kat", "do baar", "lock ho",
    "crash", "malware", "phishing", "kal ", "friday", "4 ghante", "dopahar",
    "audit", "10 din", "achanak", "ssl", "45 min", "token leak",
    # Bangla
    "বন্ধ", "ব্যর্থ", "দুইবার", "লক", "অননুমোদিত", "ম্যালওয়্যার", "ক্র্যাশ",
    "কাল ", "শুক্রবার", "৪ ঘণ্টা", "আজ বিকেলে", "অডিট", "ফাঁস", "ফিশিং",
    "১০ দিন", "হঠাৎ", "সই করার", "ssl", "৪৫ মিনিট",
    # Banglish
    "bondho", "hoyeche na", "hoyni", "dui bar", "parchi na", "crash",
    "malware", "phishing", "kal ", "shukrobar", "4 ghonta", "bikel",
    "audit", "10 din", "achanak", "ssl", "45 min", "leak hoyeche",
)

LOW_KEYWORDS = (
    "feedback", "suggestion", "feature request", "roadmap", "brochure",
    "documentation", "webinar", "when convenient", "no rush", "thanks",
    "appreciation", "general question", "minor", "faint", "tooltip",
    "trailing spaces", "abbreviation", "copy of gst", "update billing address",
    "annual plan pricing", "receipt request", "po number", "proration",
    "change display name", "read-only auditor", "notification timezone",
    "archive inactive", "sso setup checklist", "clarify permission",
    "latest soc 2", "best practice", "data retention", "ip allowlist",
    "password policy", "security questionnaire", "office hours", "keyboard shortcut",
    # Hindi
    "सुझाव", "फीडबैक", "धन्यवाद", "कोई जल्दी नहीं", "सामान्य जानकारी", "छोटा सा",
    "कम प्राथमिकता", "हल्की", "धीरे", "अतिरिक्त स्पेस", "ब्रोशर", "वेबिनार",
    "जीएसटी कॉपी", "पता अपडेट", "रसीद", "पीओ नंबर", "वार्षिक", "ऑडिटर",
    "चेकलिस्ट", "अवकाश", "प्रश्नावली", "अवधि",
    # Hinglish
    "koi jaldi nahi", "sujhav", "feature idea", "dhanyavad", "shukriya",
    "chhota", "low priority", "halka", "extra space", "brochure", "webinar",
    "gst copy", "address update", "receipt", "po number", "annual", "auditor",
    "checklist", "holiday", "retention", "policy", "abhi utc",
    # Bangla
    "মতামত", "পরামর্শ", "ধন্যবাদ", "তাড়া নেই", "সাধারণ তথ্য", "সামান্য",
    "সাধারণ অগ্রাধিকার", "হালকা", "দেরিতে", "অতিরিক্ত স্পেস", "ব্রোশিওর",
    "ওয়েবিনার", "জিএসটি কপি", "ঠিকানা পরিবর্তন", "রসিদ", "পিও নম্বর",
    "বার্ষিক", "অডিটর", "তালিকা", "ছুটির দিন", "প্রশ্নপত্র", "কতদিন",
    # Banglish
    "tara nei", "poramorsho", "dhonnobad", "choto", "low priority", "halka",
    "extra space", "brochure", "webinar", "gst copy", "address update",
    "receipt", "po number", "annual", "auditor", "checklist", "holiday",
    "kotodin", "policy",
)


@dataclass(frozen=True)
class ClassificationResult:
    language: str
    script: str
    category: str
    urgency: str
    confidence: float
    matched_keywords: list[str]


def _count_scripts(text: str) -> tuple[int, int, int]:
    return (
        len(DEVANAGARI_RE.findall(text)),
        len(BENGALI_RE.findall(text)),
        len(LATIN_RE.findall(text)),
    )


def _score_romanised_language(text: str) -> str:
    """Distinguish English vs Hinglish vs Banglish on Latin-script text."""
    raw_tokens = [tok.lower() for tok in WORD_RE.findall(text)]
    if not raw_tokens:
        return "english"

    unique_tokens = set(raw_tokens)

    hi_unique_hits = len(unique_tokens & STRONG_HINGLISH_UNIQUE)
    bn_unique_hits = len(unique_tokens & STRONG_BANGLISH_UNIQUE)

    hi_all_hits = sum(
        1 for tok in raw_tokens if tok in HINGLISH_MARKERS and tok not in AMBIGUOUS_ROMAN
    )
    bn_all_hits = sum(
        1 for tok in raw_tokens if tok in BANGLISH_MARKERS and tok not in AMBIGUOUS_ROMAN
    )

    hi_score = hi_unique_hits * 2 + hi_all_hits
    bn_score = bn_unique_hits * 2 + bn_all_hits

    if hi_score > bn_score and (hi_unique_hits >= 1 or hi_all_hits >= 2):
        return "hinglish"
    if bn_score > hi_score and (bn_unique_hits >= 1 or bn_all_hits >= 2):
        return "banglish"

    if hi_unique_hits > bn_unique_hits:
        return "hinglish"
    if bn_unique_hits > hi_unique_hits:
        return "banglish"

    return "english"


def detect_script_and_language(subject: str, body: str = "") -> tuple[str, str]:
    """Detect Unicode script and infer one of the 5 supported languages.

    When a ticket has an English/Latin subject (e.g. 'Ransomware attack') but
    a Bangla or Hindi body (regression: TKT-2026-0601), non-Latin Indic script
    characters in the body are prioritized so it is accurately classified as
    bangla (bengali script) or hindi (devanagari script) rather than english.
    """
    body_dev, body_ben, body_lat = _count_scripts(body)
    body_total = body_dev + body_ben + body_lat

    # 1. Prioritize non-Latin Indic script in the body.
    if body_total > 0 and (body_dev > 0 or body_ben > 0):
        dev_ratio = body_dev / body_total
        ben_ratio = body_ben / body_total
        if body_dev >= 3 and body_ben >= 3:
            primary = "hindi" if body_dev >= body_ben else "bangla"
            return "mixed", primary
        if body_dev >= 3 or dev_ratio >= 0.15:
            script = "devanagari" if (body_dev >= body_lat or dev_ratio >= 0.25) else "mixed"
            return script, "hindi"
        if body_ben >= 3 or ben_ratio >= 0.15:
            script = "bengali" if (body_ben >= body_lat or ben_ratio >= 0.25) else "mixed"
            return script, "bangla"

    # 2. Fall back to combined subject + body counts.
    combined = f"{subject} {body}".strip()
    dev_count, ben_count, lat_count = _count_scripts(combined)
    total = dev_count + ben_count + lat_count

    if total == 0:
        return "latin", "english"

    if dev_count >= 3 and ben_count >= 3:
        primary = "hindi" if dev_count >= ben_count else "bangla"
        return "mixed", primary

    if dev_count >= 3 or (dev_count > 0 and dev_count / total >= 0.15):
        return "devanagari", "hindi"

    if ben_count >= 3 or (ben_count > 0 and ben_count / total >= 0.15):
        return "bengali", "bangla"

    # 3. Latin-script disambiguation (english vs hinglish vs banglish).
    return "latin", _score_romanised_language(combined)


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
    subject_lower = subject.lower()

    detected_script, detected_lang = detect_script_and_language(subject, body)
    language = (
        language_hint
        if language_hint in {"english", "hindi", "hinglish", "bangla", "banglish"}
        else detected_lang
    )

    scores: dict[str, int] = {}
    matched_by_cat: dict[str, list[str]] = {}
    for cat, keywords in CATEGORY_KEYWORDS.items():
        hits = [kw for kw in keywords if kw in lower]
        subj_hits = [kw for kw in keywords if kw in subject_lower]
        scores[cat] = len(hits) + len(subj_hits)
        matched_by_cat[cat] = hits

    # Deterministic security escalation for ransomware / hacked account / active breach.
    critical_security_hits = [kw for kw in CRITICAL_SECURITY_KEYWORDS if kw in lower]
    is_critical_security = bool(critical_security_hits)

    if category_hint in CATEGORY_KEYWORDS:
        category = category_hint
        confidence = 0.90
        matched = matched_by_cat.get(category_hint, [])
    elif is_critical_security:
        category = "security incident"
        confidence = 0.96
        matched = critical_security_hits[:6]
    else:
        best_cat = max(scores, key=lambda c: (scores[c], 1 if c == "security incident" else 0))
        best_score = scores[best_cat]
        if best_score == 0:
            category = "other"
            confidence = 0.36
            matched = []
        else:
            sorted_scores = sorted(scores.values(), reverse=True)
            runner_up = sorted_scores[1] if len(sorted_scores) > 1 else 0
            margin = best_score - runner_up
            raw_conf = 0.56 + min(best_score, 5) * 0.06 + min(margin, 3) * 0.04
            category = best_cat
            confidence = round(min(raw_conf, 0.98), 2)
            matched = matched_by_cat[best_cat][:6]

    if urgency_hint in {"low", "medium", "high", "urgent"}:
        urgency = urgency_hint
    elif is_critical_security:
        urgency = "urgent"
    elif any(kw in lower for kw in URGENT_KEYWORDS):
        urgency = "urgent"
    elif any(kw in lower for kw in HIGH_KEYWORDS):
        urgency = "high"
    elif any(kw in lower for kw in LOW_KEYWORDS):
        urgency = "low"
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
