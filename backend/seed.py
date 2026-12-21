"""Deterministic 600-ticket multilingual dataset generator and idempotent DB seeder.

Usage (from project root):
    python -m backend.seed
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import sys
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database import Base, SessionLocal, engine
from backend.app.models import Message, Queue, RoutingRule, Ticket, User
from backend.app.routing import compute_sla_due_at, ensure_default_queues
from backend.app.security import hash_password

DATA_PATH = PROJECT_ROOT / "data" / "tickets_600.json"

LANGUAGES = ["english", "hindi", "hinglish", "bangla", "banglish"]
CATEGORIES = ["billing", "technical", "security incident", "account", "other"]
URGENCIES = ["low", "medium", "high", "urgent"]

LANGUAGE_SCRIPT = {
    "english": "latin",
    "hindi": "devanagari",
    "hinglish": "latin",
    "bangla": "bengali",
    "banglish": "latin",
}

CATEGORY_TO_QUEUE = {
    "billing": "billing",
    "technical": "technical",
    "security incident": "security",
    "account": "account",
    "other": "other",
}

DEFAULT_USERS = [
    ("admin@cehpoint.in", "CehpointAdmin#2026", "Rohan Mukherjee", "admin"),
    ("agent.en@cehpoint.in", "AgentPass#2026", "Priya Nair", "agent"),
    ("agent.hi@cehpoint.in", "AgentPass#2026", "Ankit Verma", "agent"),
    ("agent.bn@cehpoint.in", "AgentPass#2026", "Subhankar Sen", "agent"),
]

# Ordered by priority ascending (lowest number = highest priority).
DEFAULT_ROUTING_RULES = [
    ("Ransomware Escalation (EN)", "security incident", "ransomware", 0.0, "security", 1),
    ("Ransomware Escalation (HI)", "security incident", "रैंसमवेयर", 0.0, "security", 2),
    ("Ransomware Escalation (BN)", "security incident", "র‍্যানসমওয়্যার", 0.0, "security", 3),
    ("Hacked Account Escalation (EN)", "security incident", "hacked", 0.0, "security", 4),
    ("Hacked Account Escalation (HI)", "security incident", "हैक", 0.0, "security", 5),
    ("Hacked Account Escalation (BN)", "security incident", "হ্যাক", 0.0, "security", 6),
    ("Data Breach / Leak (EN)", "security incident", "breach", 0.0, "security", 7),
    ("Phishing Alert (EN)", "security incident", "phishing", 0.0, "security", 8),
    ("Security Keyword Guard", None, "ransomware", 0.0, "security", 9),
    ("Encrypted Files Guard", None, "encrypted", 0.0, "security", 10),
    ("Security Category Rule", "security incident", None, 0.35, "security", 20),
    ("Billing Category Rule", "billing", None, 0.50, "billing", 30),
    ("Technical Category Rule", "technical", None, 0.50, "technical", 40),
    ("Account Category Rule", "account", None, 0.50, "account", 50),
    ("Other Category Rule", "other", None, 0.50, "other", 60),
    ("Low Confidence Triage", None, None, 0.0, "triage", 100),
]

NAMES_BY_LANG = {
    "english": [
        "Aarav Mehta", "Neha Kulkarni", "Daniel Brooks", "Sophia Patel",
        "Vikram Rao", "Hannah Joseph", "Siddharth Iyer", "Claire Thomas",
        "Karan Malhotra", "Maya Krishnan", "David Chen", "Riya Kapoor",
    ],
    "hindi": [
        "राहुल शर्मा", "पूजा वर्मा", "अमित गुप्ता", "नेहा सिंह",
        "विवेक तिवारी", "अंजलि मिश्रा", "सौरभ यादव", "काव्या जोशी",
        "मनीष दुबे", "दीप्ति अग्रवाल", "रवि पांडेय", "श्रेया सक्सेना",
    ],
    "hinglish": [
        "Rohit Sharma", "Simran Kaur", "Aakash Jain", "Komal Agarwal",
        "Nikhil Tiwari", "Preeti Yadav", "Gaurav Mishra", "Tanya Saxena",
        "Harshvardhan Dubey", "Shruti Bansal", "Deepak Pandey", "Megha Sinha",
    ],
    "bangla": [
        "অনির্বাণ ব্যানার্জি", "সায়নী চক্রবর্তী", "সৌম্যজিৎ দাস", "তানিয়া ঘোষ",
        "ঋত্বিক মুখার্জি", "অদিতি সেন", "প্রতীক রায়", "সুস্মিতা বোস",
        "অরিত্র চ্যাটার্জি", "মৌমিতা পাল", "দেবাশীষ মিত্র", "ইন্দ্রাণী কর",
    ],
    "banglish": [
        "Arjun Banerjee", "Sraboni Chatterjee", "Subhajit Das", "Piyali Ghosh",
        "Ritwik Mukherjee", "Moumita Sen", "Sayan Roy", "Ananya Bose",
        "Abhishek Paul", "Tanushree Mitra", "Debanjan Kar", "Rimi Dutta",
    ],
}

EMAIL_HANDLES = [
    "aarav.m", "neha.k", "daniel.b", "sophia.p", "vikram.r", "hannah.j",
    "rahul.s", "pooja.v", "amit.g", "anirban.b", "sayani.c", "soumya.d",
    "rohit.sh", "simran.k", "arjun.bn", "sraboni.ch", "tanya.s", "debanjan.k",
]

DOMAINS = [
    "northstar.in", "meridianworks.co", "pixelcraft.in", "bluewave.io",
    "induscloud.in", "bengaltech.co.in", "civicpay.in", "mail.example.com",
]

# Six authentic templates per (language, category, urgency) so every cell of 6
# tickets has distinct, realistic content. For (lang, "security incident", "urgent"),
# indices 0 & 1 are explicitly ransomware, 2 & 3 are explicitly hacked accounts,
# and 4 & 5 are active phishing / data-breach incidents.
TEMPLATES: dict[tuple[str, str, str], list[tuple[str, str]]] = {
    # ---------------- ENGLISH ----------------
    ("english", "billing", "low"): [
        ("Copy of GST invoice {inv}", "Could you please email a PDF copy of GST invoice {inv} for our monthly bookkeeping? No rush."),
        ("Update billing address for {inv}", "Please update our company billing address before the next cycle. Current reference is {inv}."),
        ("Clarification on annual plan pricing", "We are reviewing next quarter's budget and would like the annual discount sheet for {plan}."),
        ("Receipt request for payment {ref}", "Kindly share the tax receipt for completed payment {ref} when convenient."),
        ("Add PO number to future invoices", "Can you include PO number {ref} on upcoming invoices for the {plan} subscription?"),
        ("Question about proration rules", "How is proration calculated if we add three seats mid-month on our {plan} plan?"),
    ],
    ("english", "billing", "medium"): [
        ("Incorrect tax line on invoice {inv}", "Invoice {inv} shows IGST instead of CGST/SGST. Please issue a revised invoice for {amt}."),
        ("Card update failed in billing portal", "I tried switching from our old corporate card to a new Visa ending {last4}, but the portal did not save it."),
        ("Subscription renewal amount discrepancy", "Our renewal quote said {amt}, yet invoice {inv} reflects a slightly higher subtotal."),
        ("Refund timeline for cancelled add-on", "We removed the analytics add-on three days ago under ref {ref}. When will the refund post?"),
        ("Auto-debit did not trigger for {inv}", "Our monthly mandate usually settles automatically, but invoice {inv} still shows pending."),
        ("Invoice email not reaching finance team", "Please verify why finance@ is not receiving billing PDFs for {plan} ({inv})."),
    ],
    ("english", "billing", "high"): [
        ("Double charged {amt} for invoice {inv}", "Our corporate card ending {last4} was charged twice ({amt} each) for {inv}. Please refund the duplicate charge."),
        ("Payment deducted but subscription still paused", "UPI payment {ref} for {amt} succeeded on our bank statement, yet our {plan} plan remains paused."),
        ("Refund overdue after 10 business days", "Approved refund {ref} for {amt} has still not reflected in our account. This is blocking reconciliation."),
        ("Failed settlement locking invoice exports", "Our payment {ref} failed twice with bank timeout and the billing tab now restricts invoice downloads."),
        ("Unauthorized plan upgrade charged {amt}", "We did not authorize an upgrade to {plan}; invoice {inv} billed {amt}. Please reverse it promptly."),
        ("Urgent credit note needed before audit", "Statutory audit closes tomorrow and we need a corrected credit note for {inv} ({amt})."),
    ],
    ("english", "billing", "urgent"): [
        ("Account suspended after valid payment {ref}", "Our production workspace was suspended for non-payment even though {amt} cleared under {ref}. Restore immediately."),
        ("Critical duplicate debit blocking payroll", "Three duplicate auto-debits totaling {amt} hit our account for {inv}. Immediate reversal required today."),
        ("Gateway rejecting all renewals for {plan}", "Every corporate card we try fails on invoice {inv}, risking complete service shutdown in 2 hours."),
        ("Emergency billing freeze before cutoff", "Do not charge {amt} on {inv} again — the previous payment {ref} is already debited from our escrow account."),
        ("Overcharged 10x on metered usage {inv}", "Invoice {inv} billed {amt} instead of our normal monthly fee due to a billing meter spike. Escalate ASAP."),
        ("Live checkout blocked by billing hold", "Our customer billing portal shows 'overdue' despite settled wire transfer {ref} for {amt}."),
    ],
    ("english", "technical", "low"): [
        ("Minor UI overlap in reports filter", "On smaller laptop screens, the date picker slightly overlaps the export button on the {mod} page."),
        ("CSV export formatting suggestion", "Exported CSV headers for {mod} include trailing spaces, causing minor cleanup in Excel."),
        ("Webhook docs mismatch for payload field", "The documentation lists `createdAt` while the webhook sends `created_at` in {mod} events."),
        ("Dark table borders look faint on print", "Printing the summary view from {mod} renders table dividers very lightly. Low priority fix."),
        ("Slow tooltip delay on chart hover", "Hover tooltips inside {mod} take about a second to appear on Firefox."),
        ("Timezone abbreviation display issue", "The audit log shows UTC+05:30 instead of IST for {mod} timestamps."),
    ],
    ("english", "technical", "medium"): [
        ("API endpoint returning intermittent {err}", "Calls to `{ep}` return HTTP {err} about 10% of the time during peak hours."),
        ("File upload fails for PDFs above 8 MB", "Uploading customer attachments to {mod} stalls at 90% and displays a generic error."),
        ("Scheduled report email arrived 4 hours late", "Our daily digest from {mod} normally arrives at 08:00 IST but arrived past noon today."),
        ("Search filter ignores hyphenated IDs", "Searching tickets with hyphenated codes returns empty results in {mod}."),
        ("Webhook retries sending duplicate events", "Our receiver got three identical POST callbacks from `{ep}` within 30 seconds."),
        ("Dashboard graph blank after browser refresh", "Hard-refreshing {mod} leaves the SLA chart blank until we switch tabs and return."),
    ],
    ("english", "technical", "high"): [
        ("Consistent HTTP {err} blocking {mod} saves", "Agents cannot save replies in {mod} since 09:30 IST; every POST to `{ep}` fails with {err}."),
        ("Database sync lagging by 45 minutes", "New orders from `{ep}` are taking nearly an hour to appear inside {mod}, delaying dispatch."),
        ("Bulk export crashes browser tab", "Exporting more than 500 records from {mod} freezes Chrome and throws an out-of-memory error."),
        ("SSL certificate warning on custom domain", "Customers visiting our custom portal domain see an invalid SSL warning since this morning."),
        ("Inbound email parser dropping attachments", "Incoming support emails with invoices are creating tickets without attaching the PDFs."),
        ("Mobile web app crashes on login redirect", "After entering credentials on iOS Safari, {mod} reloads endlessly and throws error {err}."),
    ],
    ("english", "technical", "urgent"): [
        ("Production outage on `{ep}` returning {err}", "All customer API requests to `{ep}` are failing with HTTP {err} since 10 minutes ago. Immediate outage response needed."),
        ("Helpdesk completely down for all agents", "No agent can open queues or send replies in {mod}. Critical SEV1 outage impacting live customers."),
        ("Real-time webhook pipeline halted", "Zero webhook deliveries from `{ep}` have processed in the last 35 minutes. Production fulfillment is stuck."),
        ("Database write errors halting ticket creation", "Every public submission throws {err} database timeout right now. Emergency engineering help required."),
        ("Critical memory crash loop on worker node", "Background jobs for {mod} are crashing every 90 seconds, leaving SLA alerts frozen."),
        ("Primary DNS/TLS outage on customer portal", "Our entire portal domain is unreachable with TLS handshake failure across regions. Escalate ASAP."),
    ],
    ("english", "security incident", "low"): [
        ("Request for latest SOC 2 / VAPT summary", "Our compliance team would like your latest security posture summary for annual vendor review."),
        ("Best practice query on webhook signatures", "How do we rotate HMAC signing secrets for `{ep}` with zero downtime?"),
        ("Clarification on data retention window", "Please confirm how long deleted customer logs remain in encrypted backups."),
        ("IP allowlist configuration question", "We want to restrict admin console access to two office static IPs. Where is that setting?"),
        ("Inquiry about password policy defaults", "Does the workspace enforce 12+ character passwords by default for new agents?"),
        ("Security questionnaire attachment follow-up", "Sharing our standard 20-question security review sheet for routine onboarding."),
    ],
    ("english", "security incident", "medium"): [
        ("Suspicious login email reported by staff", "An employee received a slightly misspelled login alert claiming a sign-in from an unfamiliar city."),
        ("Review needed for repeated failed logins", "Our audit log shows 14 failed login attempts against a shared inbox over the past hour."),
        ("Potential misconfigured S3 share link", "We noticed a test attachment link opened without session login. Please inspect access controls."),
        ("API key accidentally posted in internal Slack", "A developer pasted a staging token for `{ep}` into a private channel; please revoke and rotate it."),
        ("Unrecognized browser session in account log", "A staff member spotted an older Linux Firefox session listed inside active devices."),
        ("Received lookalike phishing SMS", "A customer forwarded an SMS pretending to be Cehpoint asking for OTP verification."),
    ],
    ("english", "security incident", "high"): [
        ("Targeted phishing campaign hitting our admins", "Four employees received credential-harvesting phishing emails cloning our SSO page. One clicked the link."),
        ("Unauthorized API key usage from unknown IP", "Audit logs show our live key for `{ep}` making unexpected export calls from IP {ip}."),
        ("Suspicious outbound emails from support mailbox", "Customers report receiving scam attachment emails sent from our connected mailbox."),
        ("Exposed production token in public repo", "Automated scanner alerted that a live webhook secret leaked into a GitHub commit 15 minutes ago."),
        ("Malware warning triggered on downloaded invoice", "Endpoint protection flagged a suspicious trojan payload inside an uploaded customer archive."),
        ("Multiple account takeover attempts detected", "We are seeing coordinated credential-stuffing attacks from {ip} hitting 30+ agent accounts."),
    ],
    ("english", "security incident", "urgent"): [
        ("URGENT: Ransomware encrypted our shared drive", "Ransomware has encrypted files on our office server and dropped a ransom note demanding Bitcoin. Need immediate incident containment."),
        ("CRITICAL ransomware attack locking billing files", "Active ransomware detected on host {host}: all `.docx` and `.pdf` files are renamed and encrypted with an extortion message."),
        ("URGENT: Admin account hacked and password changed", "Our primary admin account was hacked from IP {ip}. Attacker disabled MFA and exported customer records."),
        ("My account was hacked — unauthorized logins now", "Someone hacked my workspace account and is actively sending scam links to our clients. Lock and revoke sessions immediately!"),
        ("ACTIVE data breach — customer emails leaked", "We confirmed unauthorized database exfiltration from `{ep}` involving customer contact records. Start SEV0 breach response."),
        ("URGENT phishing takeover of finance mailbox", "Attacker compromised finance login via phishing and modified bank payout details. Emergency security lockdown needed."),
    ],
    ("english", "account", "low"): [
        ("Change display name on agent profile", "Please update my profile display name spelling from 'Sonia' to 'Sonia Patel'."),
        ("How to invite a read-only auditor", "Which role allows an external auditor to view tickets without replying or editing queues?"),
        ("Update preferred notification timezone", "My daily email reminders still arrive in UTC; please explain how to set IST."),
        ("Archive inactive former employee seat", "One team member left last month; please advise how to deactivate their seat while keeping history."),
        ("Request for SSO setup checklist", "We plan to enable Google Workspace SSO next quarter and need the checklist."),
        ("Clarify permission scope for team leads", "Can a team lead reassign tickets across queues without full admin settings access?"),
    ],
    ("english", "account", "medium"): [
        ("Password reset link expired immediately", "Every time I request a password reset link, clicking it shows 'token expired'."),
        ("OTP delivery delayed by 10 minutes", "SMS OTP codes for 2FA are arriving too late and expiring before I can sign in."),
        ("Unable to update company email address", "When I change my email in profile settings, the verification link never arrives at the new inbox."),
        ("Role downgrade error after editing team", "After moving a member to agent role, they still see restricted queue settings."),
        ("KYC document upload stuck in review", "We submitted updated GST and PAN documents for verification 48 hours ago."),
        ("Invite link shows invalid token", "New support agent clicked their invite email twice and now gets an invalid invitation error."),
    ],
    ("english", "account", "high"): [
        ("Locked out after 2FA phone replacement", "I lost my authenticator phone and backup codes are rejected. Locked out of my primary account."),
        ("Team cannot sign in via SSO after cert update", "All 12 support agents are blocked from logging in since our IdP certificate rotated."),
        ("Account disabled unexpectedly before deadline", "My account shows 'suspended by admin' though nobody on our team disabled it."),
        ("Verification failing and blocking ticket replies", "Our email domain verification broke today, preventing agents from sending outbound responses."),
        ("Duplicate admin profiles causing access conflict", "Two accounts share the same email alias and neither can access billing permissions."),
        ("Mandatory MFA reset needed for regional lead", "Regional manager is locked out during shift handover; please trigger verified MFA reset."),
    ],
    ("english", "account", "urgent"): [
        ("Critical lockout stopping shift operations", "All shift supervisors are locked out of the admin portal during peak SLA window. Immediate unlock required."),
        ("Emergency access recovery for on-call engineer", "Our sole on-call engineer cannot sign in or receive OTP while handling a live incident."),
        ("SSO outage locking entire support org out", "Zero staff can authenticate via SSO since 11:00 IST. Urgent account recovery needed."),
        ("VIP customer portal account falsely locked", "Enterprise client account {ref} was falsely locked right before their board demo. Unlock ASAP."),
        ("Emergency ownership transfer requested", "Former founder account holds sole billing owner role and must be transferred immediately."),
        ("OTP bypass/failure blocking critical release", "Production admin cannot receive MFA OTP to approve an urgent configuration change."),
    ],
    ("english", "other", "low"): [
        ("Appreciation for fast support last week", "Just wanted to thank your team for resolving our onboarding query so smoothly."),
        ("Feature suggestion: keyboard shortcut guide", "Adding a quick `?` modal listing triage shortcuts would be a nice productivity touch."),
        ("Request for product brochure PDF", "Could you share your latest overview brochure for our internal leadership deck?"),
        ("Question about upcoming customer webinar", "Do you have the registration link for next month's multilingual AI webinar?"),
        ("Feedback on new inbox layout", "The compact queue badges look clean and easy to scan. Great improvement."),
        ("General inquiry about office hours", "What are your standard holiday support hours for IST customers?"),
    ],
    ("english", "other", "medium"): [
        ("Partnership inquiry for regional reseller", "We serve SMBs across West Bengal and would like to discuss a reseller partnership."),
        ("Request to schedule a 30-min product demo", "Our operations lead wants to see multilingual routing live next week. Please share slots."),
        ("Training session request for 15 new agents", "We are onboarding 15 agents next Monday and need a guided training syllabus."),
        ("Documentation link returning outdated info", "The onboarding guide still references the old navigation menu names."),
        ("Certificate of participation for workshop", "I attended Friday's admin workshop and need a participation certificate for HR."),
        ("General question about roadmap features", "Is WhatsApp Business intake planned on your Q3 product roadmap?"),
    ],
    ("english", "other", "high"): [
        ("Urgent RFP response needed before Friday", "Our procurement team requires answers to the attached vendor overview before closing."),
        ("Executive briefing deck request for tomorrow", "We are presenting Cehpoint Helpdesk to our VP tomorrow morning; please send updated slides."),
        ("Onboarding kickoff blocked awaiting agenda", "Our kickoff call is in 4 hours and 20 attendees still do not have the meeting agenda."),
        ("Contract redline follow-up pending legal", "Legal needs confirmation on the support hours annexure before signing today."),
        ("Press inquiry regarding outage transparency", "Requesting an official communications contact for our upcoming case-study publication."),
        ("Missing sandbox demo credentials before session", "Our live stakeholder demo starts this afternoon and the promised sandbox link has not arrived."),
    ],
    ("english", "other", "urgent"): [
        ("Emergency contact escalation requested", "Our account manager is unreachable during a board-level vendor review call happening right now."),
        ("Urgent executive sign-off letter needed", "Compliance deadline closes in 2 hours and we need your signed service attestation immediately."),
        ("Critical misunderstanding on live webinar link", "150 registered attendees received a broken webinar URL starting in 20 minutes. Send corrected link ASAP."),
        ("Immediate cancellation of scheduled outreach", "Please pause the co-branded announcement email scheduled for dispatch in 30 minutes."),
        ("Urgent media quote verification needed", "A partner blog is publishing in 1 hour with inaccurate pricing details — please connect comms team."),
        ("Last-minute venue/demo credential issue", "Standing by on stage for the live demo — need emergency fallback sandbox credentials immediately."),
    ],

    # ---------------- HINDI (Devanagari) ----------------
    ("hindi", "billing", "low"): [
        ("इनवॉइस {inv} की जीएसटी कॉपी चाहिए", "कृपया हमारे मासिक खाते के लिए इनवॉइस {inv} की जीएसटी पीडीएफ कॉपी ईमेल कर दें। कोई जल्दी नहीं है।"),
        ("बिलिंग पता अपडेट करने का अनुरोध", "कृपया अगले बिलिंग चक्र से पहले हमारी कंपनी का बिलिंग पता अपडेट कर दें। संदर्भ संख्या {inv}।"),
        ("वार्षिक प्लान की कीमत की जानकारी", "हम अगली तिमाही का बजट बना रहे हैं। कृपया {plan} के वार्षिक डिस्काउंट की जानकारी भेजें।"),
        ("भुगतान {ref} की रसीद भेजें", "सफल भुगतान {ref} की टैक्स रसीद सुविधा अनुसार साझा करें। धन्यवाद।"),
        ("इनवॉइस पर पीओ नंबर जोड़ें", "क्या आगामी {plan} बिलों पर हमारा पीओ नंबर {ref} जोड़ा जा सकता है?"),
        ("अतिरिक्त सीट चार्ज कैसे जुड़ता है", "यदि हम महीने के बीच में तीन नए एजेंट जोड़ें तो {plan} में शुल्क कैसे गिना जाएगा?"),
    ],
    ("hindi", "billing", "medium"): [
        ("इनवॉइस {inv} में गलत टैक्स दिख रहा है", "इनवॉइस {inv} में CGST/SGST की जगह IGST लगा है। कृपया {amt} का संशोधित बिल जारी करें।"),
        ("बिलिंग पोर्टल में नया कार्ड सेव नहीं हो रहा", "पुराने कार्ड से नए वीज़ा कार्ड ({last4}) में बदलाव करते समय पोर्टल सेव नहीं कर रहा है।"),
        ("नवीनीकरण राशि में अंतर है", "हमें कोटेशन {amt} मिला था लेकिन इनवॉइस {inv} में थोड़ी अधिक राशि दिख रही है।"),
        ("कैंसिल किए गए प्लान का रिफंड समय", "तीन दिन पहले हमने ऐड-ऑन बंद किया था (संदर्भ {ref})। रिफंड कब तक वापस आएगा?"),
        ("ऑटो-डेबिट भुगतान नहीं कटा", "इस महीने इनवॉइस {inv} के लिए ऑटो-डेबिट अपने आप नहीं हुआ और अभी भी पेंडिंग है।"),
        ("फाइनेंस टीम को बिलिंग ईमेल नहीं मिल रहा", "कृपया जांचें कि इनवॉइस {inv} की पीडीएफ फाइनेंस ईमेल पर क्यों नहीं पहुंच रही।"),
    ],
    ("hindi", "billing", "high"): [
        ("इनवॉइस {inv} के लिए दो बार पैसे कट गए", "हमारे कार्ड ({last4}) से {amt} दो बार कट गए हैं। कृपया अतिरिक्त भुगतान का रिफंड तुरंत शुरू करें।"),
        ("पेमेंट कट गया लेकिन प्लान अभी भी बंद है", "यूपीआई भुगतान {ref} ({amt}) सफल हो गया है, फिर भी हमारा {plan} सब्सक्रिप्शन चालू नहीं हुआ।"),
        ("10 दिन बाद भी रिफंड नहीं आया", "स्वीकृत रिफंड {ref} ({amt}) अभी तक खाते में नहीं आया है। इससे हिसाब-किताब रुका हुआ है।"),
        ("पेमेंट फेल होने से इनवॉइस डाउनलोड बंद", "लेनदेन {ref} बैंक टाइमआउट से विफल हुआ और अब पोर्टल बिल डाउनलोड नहीं करने दे रहा।"),
        ("बिना अनुमति के प्लान अपग्रेड चार्ज", "हमने {plan} अपग्रेड नहीं किया था फिर भी {amt} का बिल ({inv}) बन गया। कृपया रद्द करें।"),
        ("ऑडिट के लिए तुरंत क्रेडिट नोट चाहिए", "कल हमारा ऑडिट है, कृपया इनवॉइस {inv} ({amt}) का क्रेडिट नोट आज जारी करें।"),
    ],
    ("hindi", "billing", "urgent"): [
        ("भुगतान {ref} के बाद भी खाता निलंबित", "हमने {amt} का भुगतान ({ref}) पूरा कर दिया है, फिर भी कार्यक्षेत्र बंद कर दिया गया है। तुरंत चालू करें।"),
        ("तीन बार पैसे कटने से काम रुका", "इनवॉइस {inv} के लिए कुल {amt} तीन बार डेबिट हो गया है। कृपया आज ही तुरंत वापस करें।"),
        ("सभी कार्ड पेमेंट फेल, सेवा बंद होने वाली है", "इनवॉइस {inv} के भुगतान पर हर कार्ड फेल हो रहा है और 2 घंटे में सेवा बंद हो सकती है।"),
        ("दोबारा चार्ज तुरंत रोकें", "इनवॉइस {inv} पर {amt} दोबारा न काटें, पहले ही {ref} से राशि कट चुकी है।"),
        ("मीटर बिलिंग में 10 गुना अधिक चार्ज", "तकनीकी गड़बड़ी से इनवॉइस {inv} पर {amt} का बहुत बड़ा बिल आ गया है। तुरंत जांच करें।"),
        ("बिलिंग होल्ड से लाइव ग्राहक भुगतान रुका", "भुगतान {ref} ({amt}) पूरा होने के बावजूद पोर्टल 'ओवरड्यू' दिखा रहा है। तुरंत ठीक करें।"),
    ],
    ("hindi", "technical", "low"): [
        ("रिपोर्ट फ़िल्टर में छोटा सा यूआई ओवरलैप", "छोटे लैपटॉप स्क्रीन पर {mod} पेज में डेट पिकर एक्सपोर्ट बटन को हल्का ढक रहा है।"),
        ("सीएसवी एक्सपोर्ट में अतिरिक्त स्पेस", "{mod} की सीएसवी फाइल के हेडर में अतिरिक्त स्पेस आ रहा है जिसे एक्सेल में हटाना पड़ता है।"),
        ("वेबहुक डॉक्यूमेंटेशन में फ़ील्ड नाम अलग", "दस्तावेज़ में `createdAt` लिखा है जबकि `{ep}` से `created_at` प्राप्त होता है।"),
        ("प्रिंट करने पर तालिका बॉर्डर हल्की दिखती है", "{mod} रिपोर्ट प्रिंट करते समय लाइन्स बहुत फीकी आती हैं। कम प्राथमिकता का सुझाव।"),
        ("चार्ट टूलटिप धीरे खुलता है", "फ़ायरफ़ॉक्स में {mod} चार्ट पर होवर करने के लगभग एक सेकंड बाद टूलटिप दिखता है।"),
        ("टाइमज़ोन लेबल में छोटा सुधार", "ऑडिट लॉग में IST की जगह UTC+05:30 लिखा दिखाई दे रहा है।"),
    ],
    ("hindi", "technical", "medium"): [
        ("एपीआई `{ep}` से बीच-बीच में {err} एरर", "पीक समय में `{ep}` कॉल करने पर लगभग 10% अनुरोधों में HTTP {err} त्रुटि आ रही है।"),
        ("8 MB से बड़ी पीडीएफ अपलोड नहीं हो रही", "{mod} में बड़ी फाइल अपलोड करते समय प्रोसेस 90% पर रुक जाता है और एरर दिखाता है।"),
        ("दैनिक रिपोर्ट ईमेल 4 घंटे देर से आई", "{mod} का सुबह 8 बजे वाला ईमेल आज दोपहर बाद प्राप्त हुआ। कृपया कारण जांचें।"),
        ("हाइफन वाले टिकट आईडी सर्च नहीं होते", "{mod} में हाइफन युक्त टिकट नंबर खोजने पर कोई परिणाम नहीं मिलता।"),
        ("वेबहुक से डुप्लीकेट इवेंट आ रहे हैं", "हमारे सर्वर को `{ep}` से 30 सेकंड में तीन एक जैसे कॉलबैक मिले हैं।"),
        ("रिफ्रेश के बाद डैशबोर्ड ग्राफ खाली दिखता है", "{mod} पेज रिफ्रेश करने पर चार्ट खाली हो जाता है और टैब बदलने पर वापस आता है।"),
    ],
    ("hindi", "technical", "high"): [
        ("लगातार HTTP {err} से {mod} में सेव बंद", "सुबह 9:30 से एजेंट {mod} में जवाब सेव नहीं कर पा रहे हैं; `{ep}` लगातार {err} दे रहा है।"),
        ("डेटाबेस सिंक 45 मिनट पीछे चल रहा है", "`{ep}` से आने वाले नए टिकट लगभग एक घंटे देर से {mod} में दिख रहे हैं।"),
        ("बल्क एक्सपोर्ट करने पर ब्राउज़र क्रैश", "500 से अधिक रिकॉर्ड एक्सपोर्ट करते ही क्रोम हैंग होकर क्रैश हो जाता है।"),
        ("कस्टम डोमेन पर एसएसएल सुरक्षा चेतावनी", "ग्राहकों को हमारे पोर्टल डोमेन पर आज सुबह से अमान्य SSL प्रमाणपत्र की चेतावनी दिख रही है।"),
        ("ईमेल से आने वाले अटैचमेंट गायब", "सपोर्ट ईमेल के साथ भेजी गई पीडीएफ फाइलें टिकट में जुड़ नहीं रही हैं।"),
        ("मोबाइल ब्राउज़र पर लॉगिन के बाद क्रैश", "सफारी में लॉगिन के बाद {mod} लगातार रीलोड होता है और त्रुटि {err} दिखाता है।"),
    ],
    ("hindi", "technical", "urgent"): [
        ("गंभीर आउटेज: `{ep}` पर लगातार {err}", "पिछले 10 मिनट से `{ep}` के सभी अनुरोध HTTP {err} से विफल हो रहे हैं। तुरंत मदद चाहिए।"),
        ("पूरा हेल्पडेस्क सर्वर डाउन है", "कोई भी एजेंट कतार नहीं खोल पा रहा है और न ही जवाब भेज पा रहा है। गंभीर आउटेज!"),
        ("वेबहुक पाइपलाइन पूरी तरह बंद", "पिछले 35 मिनट से `{ep}` से एक भी वेबहुक प्रोसेस नहीं हुआ है। काम ठप है।"),
        ("डेटाबेस टाइमआउट से टिकट नहीं बन रहे", "पब्लिक फॉर्म सबमिट करने पर तुरंत {err} डेटाबेस एरर आ रहा है। अत्यावश्यक सहायता भेजें।"),
        ("वर्कर नोड बार-बार क्रैश हो रहा है", "{mod} की बैकग्राउंड जॉब हर 90 सेकंड में क्रैश हो रही है जिससे SLA अलर्ट रुक गए हैं।"),
        ("ग्राहक पोर्टल पूरी तरह बंद (TLS एरर)", "सभी क्षेत्रों से हमारा पोर्टल खुल नहीं रहा है और TLS एरर दिखा रहा है। तुरंत ठीक करें।"),
    ],
    ("hindi", "security incident", "low"): [
        ("नवीनतम सुरक्षा ऑडिट रिपोर्ट चाहिए", "वार्षिक समीक्षा के लिए हमारी टीम को आपकी नवीनतम सुरक्षा रिपोर्ट का सारांश चाहिए।"),
        ("वेबहुक सिग्नेचर रोटेशन की प्रक्रिया", "डाउनटाइम के बिना `{ep}` के HMAC सिग्नेचर की कैसे बदलें, कृपया मार्गदर्शन करें।"),
        ("डेटा रिटेंशन अवधि की जानकारी", "हटाए गए ग्राहक लॉग एन्क्रिप्टेड बैकअप में कितने दिन सुरक्षित रहते हैं?"),
        ("IP अलाउलिस्ट सेटिंग कहां है", "हम एडमिन लॉगिन को केवल ऑफिस के दो आईपी पतों तक सीमित करना चाहते हैं।"),
        ("पासवर्ड नीति के बारे में सामान्य सवाल", "क्या नए एजेंटों के लिए 12 अक्षरों से लंबा पासवर्ड अनिवार्य रहता है?"),
        ("सुरक्षा प्रश्नावली फ़ॉर्म भेजा गया", "सामान्य ऑनबोर्डिंग के तहत हमारी 20 प्रश्नों की सुरक्षा शीट संलग्न है।"),
    ],
    ("hindi", "security incident", "medium"): [
        ("संदिग्ध लॉगिन अलर्ट ईमेल मिला", "हमारे कर्मचारी को किसी अनजान शहर से लॉगिन का संदिग्ध ईमेल अलर्ट प्राप्त हुआ है।"),
        ("लगातार असफल लॉगिन प्रयासों की जांच", "पिछले एक घंटे में साझा खाते पर 14 बार गलत पासवर्ड से लॉगिन का प्रयास हुआ है।"),
        ("अस्थायी शेयर लिंक की सुरक्षा जांच", "एक टेस्ट अटैचमेंट लिंक बिना लॉगिन के खुलता दिखा। कृपया अनुमति की जांच करें।"),
        ("स्टेजिंग API कुंजी गलती से साझा हुई", "एक डेवलपर ने `{ep}` की स्टेजिंग कुंजी चैट में डाल दी थी, कृपया उसे रद्द कर दें।"),
        ("अनजान ब्राउज़र सेशन दिखाई दिया", "एक एजेंट को अपने सक्रिय डिवाइस लॉग में पुराना लिनक्स सेशन दिख रहा है।"),
        ("फिशिंग जैसा एसएमएस प्राप्त हुआ", "ग्राहक ने ओटीपी मांगने वाला एक नकली एसएमएस हमें भेजा है। कृपया सतर्क रहें।"),
    ],
    ("hindi", "security incident", "high"): [
        ("हमारे एडमिन पर फिशिंग हमला", "चार कर्मचारियों को नकली SSO लॉगिन वाले फिशिंग ईमेल मिले और एक ने लिंक पर क्लिक कर दिया।"),
        ("अनजान आईपी {ip} से API कुंजी का उपयोग", "ऑडिट लॉग में `{ep}` की लाइव कुंजी से आईपी {ip} द्वारा अनधिकृत डेटा एक्सपोर्ट दिख रहा है।"),
        ("सपोर्ट मेलबॉक्स से संदिग्ध ईमेल जा रहे हैं", "ग्राहकों को हमारे जुड़े हुए ईमेल से संदिग्ध अटैचमेंट वाले मेल मिल रहे हैं।"),
        ("पब्लिक रिपॉज़िटरी में लाइव टोकन लीक", "अलर्ट मिला है कि 15 मिनट पहले एक लाइव वेबहुक सीक्रेट कोड में लीक हो गया है।"),
        ("अपलोड की गई फाइल में मैलवेयर चेतावनी", "एंटीवायरस ने ग्राहक की भेजी आर्काइव फाइल में संदिग्ध मैलवेयर पकड़ा है।"),
        ("कई खातों पर अनधिकृत लॉगिन हमले", "आईपी {ip} से 30 से अधिक एजेंट खातों पर लगातार पासवर्ड अनुमान हमले हो रहे हैं।"),
    ],
    ("hindi", "security incident", "urgent"): [
        ("अत्यावश्यक: रैंसमवेयर ने ऑफिस सर्वर एन्क्रिप्ट किया", "रैंसमवेयर ने हमारी सभी फाइलें लॉक कर दी हैं और फिरौती का नोट छोड़कर बिटकॉइन मांगा जा रहा है। तुरंत कार्रवाई करें।"),
        ("गंभीर रैंसमवेयर हमला — बिलिंग फाइलें बंद", "होस्ट {host} पर सक्रिय रैंसमवेयर हमला हुआ है और सभी PDF व दस्तावेज़ एन्क्रिप्ट हो गए हैं।"),
        ("अत्यावश्यक: एडमिन अकाउंट हैक हो गया", "हमारा मुख्य एडमिन अकाउंट आईपी {ip} से हैक हो गया है। हमलावर ने MFA बंद करके डेटा निकाला है।"),
        ("मेरा खाता हैक हो गया — तुरंत लॉक करें", "किसी ने मेरा अकाउंट हैक कर लिया है और मेरे खाते से ग्राहकों को धोखाधड़ी के लिंक भेज रहा है। सभी सेशन तुरंत बंद करें।"),
        ("सक्रिय डेटा लीक — तुरंत सुरक्षा जांच", "`{ep}` से ग्राहक ईमेल डेटा लीक होने की पुष्टि हुई है। तत्काल आपातकालीन सुरक्षा सहायता चाहिए।"),
        ("फाइनेंस ईमेल फिशिंग से हैक हुआ", "फिशिंग लिंक से फाइनेंस खाते का नियंत्रण चोरी हुआ है और बैंक विवरण बदले गए हैं। तुरंत खाता ब्लॉक करें।"),
    ],
    ("hindi", "account", "low"): [
        ("प्रोफ़ाइल में नाम सही करना है", "कृपया मेरे एजेंट प्रोफ़ाइल का नाम सुधार कर सही वर्तनी कर दें।"),
        ("ऑडिटर के लिए रीड-ओनली रोल कैसे दें", "कौन सी अनुमति से ऑडिटर केवल टिकट देख सकता है लेकिन बदलाव नहीं कर सकता?"),
        ("ईमेल सूचना का टाइमज़ोन बदलना", "मेरे दैनिक रिमाइंडर UTC में आते हैं, कृपया IST सेट करने की विधि बताएं।"),
        ("निष्क्रिय कर्मचारी खाता बंद करना", "एक पुराना कर्मचारी छोड़ चुका है; इतिहास सुरक्षित रखते हुए खाता कैसे निष्क्रिय करें?"),
        ("SSO सेटअप चेकलिस्ट चाहिए", "हम अगली तिमाही में SSO शुरू करने जा रहे हैं, कृपया निर्देश सूची भेजें।"),
        ("टीम लीड की अनुमतियों के बारे में प्रश्न", "क्या टीम लीड बिना एडमिन अधिकार के टिकट दूसरी कतार में भेज सकता है?"),
    ],
    ("hindi", "account", "medium"): [
        ("पासवर्ड रीसेट लिंक तुरंत एक्सपायर हो जाता है", "हर बार पासवर्ड रीसेट लिंक पर क्लिक करते ही 'लिंक समाप्त' लिखा आता है।"),
        ("ओटीपी 10 मिनट देर से आ रहा है", "2FA लॉगिन के लिए एसएमएस ओटीपी बहुत देर से मिल रहा है जिससे समय समाप्त हो जाता है।"),
        ("नए ईमेल पते पर वेरिफिकेशन नहीं आया", "प्रोफ़ाइल में नया ईमेल डालने के बाद सत्यापन लिंक इनबॉक्स में नहीं आया।"),
        ("रोल बदलने के बाद अनुमति अपडेट नहीं हुई", "एजेंट रोल करने के बाद भी सदस्य को पुरानी सेटिंग्स दिखाई दे रही हैं।"),
        ("केवाईसी दस्तावेज़ सत्यापन अटका है", "48 घंटे पहले GST और PAN दस्तावेज़ अपलोड किए थे, अभी भी रिव्यू में हैं।"),
        ("आमंत्रण लिंक अमान्य बता रहा है", "नए एजेंट ने लिंक दो बार खोला और अब अमान्य टोकन त्रुटि आ रही है।"),
    ],
    ("hindi", "account", "high"): [
        ("फोन खोने से 2FA खाता लॉक हो गया", "मेरा ऑथेंटिकेटर फोन खो गया है और बैकअप कोड काम नहीं कर रहे। खाता लॉक है।"),
        ("SSO प्रमाणपत्र के बाद टीम लॉगिन बंद", "सर्टिफिकेट अपडेट होने के बाद सभी 12 एजेंट लॉगिन नहीं कर पा रहे हैं।"),
        ("महत्वपूर्ण काम से पहले खाता अचानक बंद", "मेरा खाता 'एडमिन द्वारा निलंबित' दिख रहा है जबकि किसी ने बंद नहीं किया।"),
        ("डोमेन वेरिफिकेशन टूटने से जवाब बंद", "आज ईमेल सत्यापन विफल हो गया जिससे ग्राहक को उत्तर नहीं जा रहे।"),
        ("डुप्लीकेट एडमिन खातों से एक्सेस दिक्कत", "एक ही ईमेल से दो प्रोफ़ाइल बन गई हैं और बिलिंग अनुमति नहीं खुल रही।"),
        ("रीजनल लीड के लिए MFA रीसेट चाहिए", "शिफ्ट बदलते समय मैनेजर लॉक आउट हो गए हैं। कृपया सत्यापित MFA रीसेट करें।"),
    ],
    ("hindi", "account", "urgent"): [
        ("गंभीर लॉकआउट से शिफ्ट काम ठप", "पीक SLA समय में सभी सुपरवाइज़र एडमिन पोर्टल से लॉक आउट हो गए हैं। तुरंत खोलें।"),
        ("ऑन-कॉल इंजीनियर को तुरंत एक्सेस चाहिए", "लाइव समस्या के दौरान हमारे मुख्य इंजीनियर को ओटीपी नहीं मिल रहा है।"),
        ("SSO बंद होने से पूरी टीम लॉगिन नहीं कर पा रही", "सुबह 11 बजे से कोई कर्मचारी लॉगिन नहीं कर पा रहा है। अत्यावश्यक सहायता।"),
        ("वीआईपी ग्राहक पोर्टल खाता गलत लॉक हुआ", "ग्राहक खाता {ref} महत्वपूर्ण बैठक से ठीक पहले लॉक हो गया है। तुरंत अनलॉक करें।"),
        ("बिलिंग ओनर अधिकार तुरंत ट्रांसफर करें", "पुराने ओनर का खाता अब उपलब्ध नहीं है; तुरंत नया ओनर जोड़ना आवश्यक है।"),
        ("महत्वपूर्ण रिलीज़ के लिए OTP फेल", "एडमिन को ज़रूरी सेटिंग बदलने के लिए 2FA कोड नहीं मिल रहा है। तुरंत मदद करें।"),
    ],
    ("hindi", "other", "low"): [
        ("तेज़ सहायता के लिए धन्यवाद", "पिछले सप्ताह हमारी समस्या इतनी जल्दी सुलझाने के लिए पूरी टीम को धन्यवाद।"),
        ("नया सुझाव: कीबोर्ड शॉर्टकट गाइड", "टिकट ट्राइएज के लिए शॉर्टकट सूची जोड़ने से काम और तेज़ हो जाएगा।"),
        ("प्रोडक्ट ब्रोशर पीडीएफ भेजें", "कृपया हमारी आंतरिक प्रस्तुति के लिए नवीनतम प्रोडक्ट ब्रोशर साझा करें।"),
        ("आगामी वेबिनार की जानकारी", "अगले महीने होने वाले बहुभाषी एआई वेबिनार का पंजीकरण लिंक साझा करें।"),
        ("नए इनबॉक्स डिज़ाइन पर फीडबैक", "नए कतार बैज साफ और पढ़ने में आसान हैं। बढ़िया सुधार है।"),
        ("अवकाश के समय सपोर्ट घंटे", "IST ग्राहकों के लिए छुट्टियों में सपोर्ट समय क्या रहता है?"),
    ],
    ("hindi", "other", "medium"): [
        ("क्षेत्रीय पार्टनरशिप के बारे में पूछताछ", "हम पश्चिम बंगाल में SMB ग्राहकों को सेवा देते हैं और साझेदारी पर चर्चा करना चाहते हैं।"),
        ("30 मिनट का लाइव डेमो बुक करना है", "हमारी टीम अगले सप्ताह बहुभाषी रूटिंग का डेमो देखना चाहती है। समय बताएं।"),
        ("15 नए एजेंटों के प्रशिक्षण की मांग", "अगले सोमवार 15 नए एजेंट जुड़ रहे हैं, कृपया ट्रेनिंग प्लान भेजें।"),
        ("दस्तावेज़ में पुराना मेनू नाम है", "ऑनबोर्डिंग गाइड में अभी भी पुराने मेनू विकल्प लिखे हैं। कृपया अपडेट करें।"),
        ("वर्कशॉप भागीदारी प्रमाणपत्र चाहिए", "शुक्रवार की एडमिन वर्कशॉप का प्रमाणपत्र एचआर जमा करने के लिए चाहिए।"),
        ("व्हाट्सएप इंटीग्रेशन रोडमैप प्रश्न", "क्या आगामी तिमाही में व्हाट्सएप टिकट सपोर्ट जोड़ने की योजना है?"),
    ],
    ("hindi", "other", "high"): [
        ("शुक्रवार से पहले RFP उत्तर चाहिए", "हमारी खरीद टीम को अंतिम तिथि से पहले वेंडर समीक्षा फॉर्म का उत्तर चाहिए।"),
        ("कल सुबह की मीटिंग के लिए डेक भेजें", "कल हमारे वीपी के सामने प्रस्तुति है, कृपया अद्यतन स्लाइड भेजें।"),
        ("ऑनबोर्डिंग कॉल का एजेंडा नहीं मिला", "4 घंटे में 20 लोगों की बैठक है और एजेंडा अभी तक साझा नहीं किया गया।"),
        ("अनुबंध शर्तों पर कानूनी स्पष्टीकरण", "हस्ताक्षर से पहले कानूनी टीम को सपोर्ट समय शर्त पर पुष्टि चाहिए।"),
        ("केस स्टडी के लिए संपर्क विवरण", "आगामी प्रकाशन के लिए कृपया आधिकारिक संचार संपर्क साझा करें।"),
        ("डेमो से पहले सैंडबॉक्स लिंक नहीं मिला", "आज दोपहर लाइव डेमो है लेकिन सैंडबॉक्स लॉगिन विवरण नहीं आया।"),
    ],
    ("hindi", "other", "urgent"): [
        ("तत्काल प्रबंधन संपर्क चाहिए", "अभी चल रही बोर्ड समीक्षा कॉल के दौरान हमारे अकाउंट मैनेजर से संपर्क नहीं हो रहा।"),
        ("2 घंटे में हस्ताक्षरित पत्र आवश्यक", "अनुपालन समय सीमा दो घंटे में खत्म हो रही है, कृपया सेवा प्रमाणपत्र तुरंत भेजें।"),
        ("लाइव वेबिनार लिंक खराब है", "20 मिनट में वेबिनार शुरू होगा और 150 लोगों को गलत लिंक चला गया है। तुरंत नया लिंक भेजें।"),
        ("निर्धारित ईमेल तुरंत रोकें", "30 मिनट में जाने वाला घोषणा ईमेल अभी रोकना बहुत आवश्यक है।"),
        ("गलत कीमत प्रकाशित होने से रोकें", "एक लेख 1 घंटे में छपने वाला है जिसमें गलत कीमत लिखी है। तुरंत टीम जोड़ें।"),
        ("मंच पर डेमो के लिए तुरंत क्रेडेंशियल चाहिए", "लाइव कार्यक्रम शुरू होने वाला है, आपातकालीन सैंडबॉक्स लॉगिन तुरंत भेजें।"),
    ],

    # ---------------- HINGLISH (Romanised) ----------------
    ("hinglish", "billing", "low"): [
        ("Invoice {inv} ka GST copy chahiye", "Sir, kripya invoice {inv} ka PDF GST copy mail par bhej dijiye. Koi jaldi nahi hai."),
        ("Billing address update karna hai", "Agle month ke bill se pehle mera company billing address update kar dena. Ref {inv}."),
        ("Annual plan pricing batao", "Hum next quarter ka budget bana rahe hain, {plan} ke annual discount details share karo."),
        ("Payment {ref} ki receipt chahiye", "Mera payment {ref} ho chuka hai, kripya uski tax receipt bhej dijiye."),
        ("PO number bill mein add karo", "Kya aane wale {plan} invoices mein mera PO number {ref} lag sakta hai?"),
        ("Mid-month seat add karne ka bill", "Agar mahine ke beech mein 3 seat add karein to {plan} ka charge kaise calculate hoga?"),
    ],
    ("hinglish", "billing", "medium"): [
        ("Invoice {inv} mein tax galat laga hai", "Mere bill {inv} mein CGST ki jagah IGST lag gaya hai. Kripya {amt} ka sahi bill bhejo."),
        ("Naya card save nahi ho raha", "Billing portal mein naya Visa card ending {last4} update karne ki koshish ki par save nahi hua."),
        ("Renewal bill amount zyada aa raha hai", "Quote mein {amt} tha lekin invoice {inv} mein thoda zyada charge dikh raha hai."),
        ("Cancel add-on ka refund kab milega", "3 din pehle add-on cancel kiya tha (ref {ref}). Paisa wapas kab tak aayega?"),
        ("Auto-debit kat nahi raha", "Is mahine invoice {inv} ka auto-debit trigger nahi hua, abhi bhi pending dikh raha hai."),
        ("Finance ko invoice mail nahi ja raha", "Check kijiye ki {plan} ka invoice {inv} finance email par kyun nahi aa raha."),
    ],
    ("hinglish", "billing", "high"): [
        ("Mere account se double paisa kat gaya", "Card {last4} se invoice {inv} ke liye {amt} do baar kat gaye hain. Jaldi refund kijiye."),
        ("UPI payment kat gaya par plan band hai", "UPI ref {ref} se {amt} kat gaya hai lekin mera {plan} plan abhi bhi paused hai."),
        ("10 din ho gaye refund nahi aaya", "Approved refund {ref} ({amt}) abhi tak bank mein nahi aaya. Bahut dikkat ho rahi hai."),
        ("Payment fail hone se bill download band", "Transaction {ref} fail hone ke baad portal invoice download nahi karne de raha."),
        ("Bina pooche plan upgrade charge {amt}", "Maine {plan} upgrade nahi kiya tha par invoice {inv} mein {amt} laga diya. Reverse karo."),
        ("Audit ke liye kal tak credit note chahiye", "Kal audit close ho raha hai, kripya {inv} ({amt}) ka credit note jaldi bhejo."),
    ],
    ("hinglish", "billing", "urgent"): [
        ("Payment {ref} ke baad bhi account suspend", "Mera {amt} payment ({ref}) clear ho chuka hai phir bhi workspace band kar diya. Turant chalu karo!"),
        ("Teen baar paisa kat gaya jaldi refund karo", "Invoice {inv} ke liye total {amt} teen baar debit ho gaya hai. Bahut zaruri hai, aaj hi wapas karo."),
        ("Saare cards fail ho rahe, service band hogi", "Invoice {inv} par koi bhi card kaam nahi kar raha, 2 ghante mein account shutdown ho jayega."),
        ("Dobara charge mat karna turant roko", "Invoice {inv} par {amt} phir se mat kaatna, {ref} se pehle hi kat chuka hai."),
        ("Galat meter se 10x bill aa gaya", "Bug ki wajah se invoice {inv} mein {amt} ka bill aa gaya hai. Turant escalate karo."),
        ("Billing hold se live portal ruk gaya", "Wire transfer {ref} ({amt}) clear hai phir bhi portal overdue dikha raha hai. Turant fix karo."),
    ],
    ("hinglish", "technical", "low"): [
        ("Report filter mein chhota UI overlap", "Chhote laptop par {mod} page mein date picker export button ke upar thoda aa raha hai."),
        ("CSV export mein extra space aa raha", "{mod} ke CSV header mein trailing space hai, Excel mein saaf karna padta hai."),
        ("Webhook docs mein field mismatch", "Docs mein `createdAt` likha hai lekin `{ep}` se `created_at` aa raha hai."),
        ("Print karne par table border halka hai", "{mod} print karte waqt lines bahut light dikhti hain. Low priority hai."),
        ("Chart tooltip thoda slow khulta hai", "Firefox mein {mod} chart hover karne par 1 second delay hota hai."),
        ("Timezone mein IST dikhana chahiye", "Audit log mein IST ki jagah UTC+05:30 likha aa raha hai."),
    ],
    ("hinglish", "technical", "medium"): [
        ("API `{ep}` mein beech mein {err} error", "Peak time par `{ep}` hit karne par kabhi kabhi HTTP {err} error aa raha hai."),
        ("8 MB se bada PDF upload nahi ho raha", "{mod} mein badi PDF upload karte waqt 90% par atak jata hai aur error deta hai."),
        ("Daily report mail 4 ghante late aayi", "{mod} ki subah 8 baje wali mail aaj dopahar ke baad aayi."),
        ("Hyphen ticket ID search nahi ho raha", "{mod} mein hyphen wale code search karne par blank result aa raha hai."),
        ("Webhook duplicate events bhej raha hai", "Hamare server par `{ep}` se 30 second mein teen same callback aaye."),
        ("Refresh karne par graph blank ho jata hai", "{mod} hard refresh karne par chart gayab ho jata hai, tab badlo to dikhta hai."),
    ],
    ("hinglish", "technical", "high"): [
        ("HTTP {err} se {mod} save nahi ho raha", "Subah 9:30 se agents reply save nahi kar pa rahe; `{ep}` par lagatar {err} aa raha hai."),
        ("Database sync 45 min late chal raha", "`{ep}` se naye records {mod} mein 1 ghante late dikh rahe hain, kaam ruk gaya."),
        ("Bulk export se Chrome crash ho raha", "500 se zyada record export karte hi browser freeze aur crash ho raha hai."),
        ("Custom domain par SSL error aa raha", "Customers ko portal kholte hi invalid SSL warning dikh rahi hai."),
        ("Email attachment ticket mein nahi aa raha", "Incoming support emails ki PDF file ticket mein attach nahi ho rahi."),
        ("Mobile login ke baad app crash", "iPhone Safari mein login karne par {mod} reload hokar {err} de raha hai."),
    ],
    ("hinglish", "technical", "urgent"): [
        ("Production down: `{ep}` par {err} error", "Pichle 10 minute se saari API calls `{ep}` par HTTP {err} de rahi hain. Turant dekho bhai!"),
        ("Poora helpdesk band ho gaya hai", "Koi bhi agent queue open nahi kar pa raha ya reply nahi bhej pa raha. Bahut zaruri outage hai."),
        ("Webhook pipeline poori tarah ruk gayi", "35 minute se `{ep}` se ek bhi webhook nahi aaya. Production kaam atak gaya."),
        ("DB timeout se ticket create nahi ho rahe", "Public form submit karte hi {err} error aa raha hai. Turant engineering team ko bhejo."),
        ("Worker crash loop chal raha hai", "{mod} ki background jobs har 90 second mein crash ho rahi hain."),
        ("Portal unreachable hai TLS failure se", "Har location se customer portal down hai aur TLS error aa raha hai. Jaldi fix karo!"),
    ],
    ("hinglish", "security incident", "low"): [
        ("Latest security report share karo", "Hamari compliance team ko vendor review ke liye latest SOC2 summary chahiye."),
        ("Webhook secret rotate kaise karein", "Bina downtime ke `{ep}` ka signing secret rotate karne ka tarika batao."),
        ("Deleted logs kitne din rehte hain", "Data retention policy ke hisab se deleted customer logs kitne time backup mein rehte hain?"),
        ("IP allowlist kahan se set karein", "Admin console ko sirf office ke 2 IP addresses tak restrict karna hai."),
        ("Password rules kya hain", "Kya naye agents ke liye 12 character ka password mandatory hota hai?"),
        ("Security review sheet bheji hai", "Routine onboarding ke liye 20-question security sheet share kar rahe hain."),
    ],
    ("hinglish", "security incident", "medium"): [
        ("Suspicious login email alert aaya", "Ek staff ko kisi anjaan shehar se login hone ka email alert aaya hai."),
        ("Failed login attempts check kijiye", "Audit log mein shared inbox par 14 baar galat password try hua hai."),
        ("Test share link bina login khul raha", "Ek attachment link bina session ke open ho gaya, kripya check karo."),
        ("Staging API key Slack mein chali gayi", "Developer ne `{ep}` ki staging key private channel mein paste kar di, revoke karo."),
        ("Anjaan browser session dikh raha", "Active devices mein ek purana Linux Firefox session dikh raha hai."),
        ("Fake phishing SMS mila customer ko", "Ek client ne OTP maangne wala scam SMS forward kiya hai."),
    ],
    ("hinglish", "security incident", "high"): [
        ("Admin team par phishing attack hua", "4 staff ko fake SSO phishing mail aayi aur ek ne link par click kar diya."),
        ("Unknown IP {ip} se live API key chal rahi", "Logs mein `{ep}` ki key se {ip} se ajeeb data export calls dikh rahi hain."),
        ("Support mailbox se scam mail ja rahi", "Customers ko hamare email se suspicious attachment wali mails mil rahi hain."),
        ("Public GitHub repo mein token leak hua", "Scanner ne bataya ki 15 min pehle live webhook secret commit mein chala gaya."),
        ("Invoice zip mein malware alert aaya", "Antivirus ne uploaded file mein trojan malware flag kiya hai."),
        ("30+ accounts par attack chal raha", "IP {ip} se lagatar credential stuffing attempts ho rahe hain."),
    ],
    ("hinglish", "security incident", "urgent"): [
        ("URGENT: Ransomware ne server files encrypt kar di", "Hamare office server par ransomware attack hua hai aur ransom note mein bitcoin maanga ja raha hai. Turant madad karo!"),
        ("Critical ransomware: saare PDF lock ho gaye", "Host {host} par ransomware aa gaya hai, sari billing aur client files encrypt ho chuki hain. Emergency!"),
        ("Mera admin account hack ho gaya hai", "IP {ip} se mera admin account hacked ho gaya hai, hacker ne MFA band karke data nikala hai."),
        ("Account hacked! Turant lock aur logout karo", "Kisi ne mera khata hack kar liya hai aur clients ko fraud link bhej raha hai. Abhi saare session band karo!"),
        ("Active data breach: customer mail leak", "`{ep}` se customer emails leak hone ka proof mila hai. Turant emergency response shuru karo."),
        ("Finance email phishing se hacked hua", "Phishing se finance login chori hua aur payout bank details badal di gayi hain. Abhi lock karo!"),
    ],
    ("hinglish", "account", "low"): [
        ("Profile display name change karna hai", "Kripya mere agent profile mein naam ki spelling theek kar dijiye."),
        ("Read-only auditor role kaise dein", "External auditor ko sirf view access dene ke liye kaunsa role select karein?"),
        ("Notification timezone IST karna hai", "Daily reminders abhi UTC mein aa rahe hain, IST kaise set karun?"),
        ("Purane employee ka account band karo", "Ek staff chhod kar gaya hai, history bacha ke seat kaise deactivate karein?"),
        ("SSO setup checklist bhejo", "Agli quarter Google SSO enable karna hai, guide share kar dijiye."),
        ("Team lead permissions batao", "Kya team lead bina full admin bane queue transfer kar sakta hai?"),
    ],
    ("hinglish", "account", "medium"): [
        ("Password reset link turant expire ho raha", "Har baar reset link kholte hi token expired dikhata hai."),
        ("OTP 10 minute late aa raha hai", "Login ke time SMS OTP bahut der se aata hai aur expire ho jata hai."),
        ("New email verification mail nahi aayi", "Profile mein email change kiya par verify link inbox mein nahi aaya."),
        ("Role change ke baad access purana hai", "Agent banane ke baad bhi user ko admin settings dikh rahi hain."),
        ("KYC documents pending mein atke hain", "48 ghante pehle PAN/GST upload kiya tha, abhi tak verify nahi hua."),
        ("Invite link invalid dikha raha", "Naye agent ne link do baar click kiya aur ab error aa raha hai."),
    ],
    ("hinglish", "account", "high"): [
        ("2FA phone kho gaya account lock hai", "Authenticator phone kho gaya aur backup codes chal nahi rahe. Access band hai."),
        ("SSO cert update ke baad login band", "Saare 12 agents SSO se login nahi kar pa rahe hain."),
        ("Mera account achanak suspend ho gaya", "Kisi ne band nahi kiya phir bhi 'suspended by admin' dikha raha hai."),
        ("Email verify toot gaya replies band", "Domain verification fail ho gaya aur clients ko reply nahi ja raha."),
        ("Duplicate admin ID se billing blocked", "Ek email se do accounts hain, permission clash ho raha hai."),
        ("Manager ka MFA reset karna zaruri hai", "Shift handover mein manager lock out ho gaye hain, reset karo."),
    ],
    ("hinglish", "account", "urgent"): [
        ("Saare supervisors lock out ho gaye", "Peak SLA time par admin portal khul nahi raha. Turant unlock karo!"),
        ("On-call engineer ko OTP nahi mil raha", "Live outage ke beech engineer login nahi kar pa raha. Jaldi access do."),
        ("SSO outage: poori team bahar hai", "11 baje se koi employee login nahi kar pa raha. Emergency recovery karo."),
        ("VIP client portal account lock ho gaya", "Demo se pehle client account {ref} galat lock ho gaya. Turant kholo."),
        ("Billing owner transfer turant chahiye", "Purane founder account ko naye owner par transfer karna zaruri hai."),
        ("Urgent release ke liye MFA fail", "Production admin ko code nahi mil raha hai. Jaldi madad chahiye."),
    ],
    ("hinglish", "other", "low"): [
        ("Fast help ke liye dhanyavad", "Pichle week hamara issue jaldi solve karne ke liye shukriya team!"),
        ("Feature idea: keyboard shortcut", "Triage ke liye ek `?` shortcut help modal add ho jaye to accha rahega."),
        ("Brochure PDF bhej dijiye", "Internal leadership meeting ke liye latest brochure share karo."),
        ("Webinar registration link chahiye", "Agle mahine wale multilingual AI webinar ka link bhej do."),
        ("New inbox layout accha laga", "Queue badges bahut clean aur easy to read lag rahe hain."),
        ("Holiday support hours kya hain", "IST customers ke liye chhutti ke din timing kya rehti hai?"),
    ],
    ("hinglish", "other", "medium"): [
        ("Reseller partnership ke baare mein baat", "Hum West Bengal mein SMBs ko serve karte hain, partnership discuss karni hai."),
        ("30 minute demo schedule karna hai", "Hum next week multilingual routing live dekhna chahte hain, slots bhejo."),
        ("15 naye agents ke liye training", "Agle Monday 15 agents join karenge, training plan bhej dijiye."),
        ("Onboarding docs mein purane steps", "Guide mein purane menu names hain, kripya update karo."),
        ("Workshop certificate chahiye", "Friday workshop ka participation certificate HR ke liye bhejo."),
        ("WhatsApp intake roadmap kab hai", "Kya Q3 mein WhatsApp ticket support aa raha hai?"),
    ],
    ("hinglish", "other", "high"): [
        ("Friday se pehle RFP reply chahiye", "Procurement deadline close ho rahi hai, attached sheet bhar ke bhejo."),
        ("Kal VP demo ke liye slides chahiye", "Subah presentation hai, updated deck share kar do."),
        ("Kickoff call ka agenda nahi aaya", "4 ghante mein 20 logon ki meeting hai, agenda bhej do."),
        ("Contract clause confirm karna hai", "Legal team signing se pehle support hours par confirmation maang rahi hai."),
        ("Case study ke liye comms contact", "Press note ke liye official contact share kijiye."),
        ("Live demo sandbox link nahi mila", "Dopahar ko demo hai, sandbox login abhi tak nahi aaya."),
    ],
    ("hinglish", "other", "urgent"): [
        ("Turant executive contact chahiye", "Abhi board call chal rahi hai aur account manager phone nahi utha rahe."),
        ("2 ghante mein signed letter chahiye", "Compliance cutoff 2 ghante mein hai, attestation turant bhejo."),
        ("Webinar link galat chala gaya", "20 min mein start hai aur 150 logon ko broken link gaya hai. Jaldi naya bhejo!"),
        ("Scheduled announcement email roko", "30 min mein jaane wala email turant pause karna zaruri hai."),
        ("Blog mein galat pricing chhapne wali hai", "1 ghante mein post live hoga, comms team ko turant connect karo."),
        ("Stage par demo credentials chahiye", "Live demo start hone wala hai, emergency sandbox access abhi bhejo!"),
    ],

    # ---------------- BANGLA (Bengali Script) ----------------
    ("bangla", "billing", "low"): [
        ("ইনভয়েস {inv}-এর জিএসটি কপি প্রয়োজন", "আমাদের মাসিক হিসাবের জন্য ইনভয়েস {inv}-এর পিডিএফ জিএসটি কপি ইমেইল করবেন। কোনো তাড়া নেই।"),
        ("বিলিং ঠিকানা পরিবর্তনের অনুরোধ", "পরবর্তী বিলিং চক্রের আগে আমাদের প্রতিষ্ঠানের ঠিকানা হালনাগাদ করুন। সূত্র {inv}।"),
        ("বার্ষিক প্ল্যানের মূল্য তালিকা", "পরবর্তী ত্রৈমাসিকের বাজেটের জন্য {plan} বার্ষিক ছাড়ের তথ্য পাঠান।"),
        ("পেমেন্ট {ref}-এর রসিদ দিন", "সম্পন্ন হওয়া পেমেন্ট {ref}-এর কর রসিদ সুবিধা মতো পাঠিয়ে দিন। ধন্যবাদ।"),
        ("ইনভয়েসে পিও নম্বর যোগ করুন", "আগামী {plan} বিলগুলোতে আমাদের পিও নম্বর {ref} যোগ করা যাবে কি?"),
        ("মাসের মাঝে সিট বাড়ালে বিল কীভাবে হবে", "{plan} প্ল্যানে মাসের মাঝখানে তিনটি সিট যোগ করলে চার্জ কীভাবে হিসাব হবে?"),
    ],
    ("bangla", "billing", "medium"): [
        ("ইনভয়েস {inv}-এ ভুল কর দেখানো হয়েছে", "ইনভয়েস {inv}-এ CGST/SGST এর বদলে IGST ধরা হয়েছে। {amt}-এর সংশোধিত বিল দিন।"),
        ("নতুন কার্ড বিলিং পোর্টালে সেভ হচ্ছে না", "পুরোনো কার্ড বদলে নতুন ভিসা কার্ড ({last4}) দেওয়ার সময় সেভ হচ্ছে না।"),
        ("নবায়ন বিলের পরিমাণে পার্থক্য", "কোটেশনে {amt} ছিল কিন্তু ইনভয়েস {inv}-এ কিছুটা বেশি দেখাচ্ছে।"),
        ("বাতিল অ্যাড-অনের রিফান্ড কবে আসবে", "তিন দিন আগে অ্যাড-অন বন্ধ করেছি (সূত্র {ref})। টাকা কবে ফেরত পাব?"),
        ("অটো-ডেবিট পেমেন্ট হয়নি", "এ মাসে ইনভয়েস {inv}-এর অটো-ডেবিট হয়নি, এখনও পেন্ডিং দেখাচ্ছে।"),
        ("অর্থ বিভাগে বিলিং ইমেইল যাচ্ছে না", "ইনভয়েস {inv}-এর পিডিএফ কেন ফাইন্যান্স ইনবক্সে পৌঁছচ্ছে না দেখবেন।"),
    ],
    ("bangla", "billing", "high"): [
        ("ইনভয়েস {inv}-এর জন্য দুইবার টাকা কেটেছে", "আমাদের কার্ড ({last4}) থেকে {amt} দুইবার কেটে নেওয়া হয়েছে। দ্রুত রিফান্ড করুন।"),
        ("টাকা কেটেছে কিন্তু প্ল্যান চালু হয়নি", "পেমেন্ট {ref} ({amt}) সফল হয়েছে, তবুও {plan} সাবস্ক্রিপশন বন্ধ দেখাচ্ছে।"),
        ("১০ দিন পরেও রিফান্ড আসেনি", "অনুমোদিত রিফান্ড {ref} ({amt}) এখনও ব্যাংক অ্যাকাউন্টে জমা হয়নি।"),
        ("পেমেন্ট ব্যর্থ হওয়ায় বিল ডাউনলোড বন্ধ", "লেনদেন {ref} টাইমআউট হওয়ার পর পোর্টাল বিল ডাউনলোড করতে দিচ্ছে না।"),
        ("অনুমতি ছাড়া প্ল্যান আপগ্রেড চার্জ", "আমরা {plan} আপগ্রেড করিনি তবুও {amt} বিল ({inv}) এসেছে। বাতিল করুন।"),
        ("অডিটের জন্য আজই ক্রেডিট নোট দরকার", "আগামীকাল অডিট শেষ হবে, ইনভয়েস {inv} ({amt})-এর ক্রেডিট নোট দ্রুত দিন।"),
    ],
    ("bangla", "billing", "urgent"): [
        ("পেমেন্ট {ref} করার পরেও অ্যাকাউন্ট বন্ধ", "{amt} পরিশোধ ({ref}) সম্পন্ন হলেও আমাদের ওয়ার্কস্পেস বন্ধ রাখা হয়েছে। এখনই চালু করুন।"),
        ("তিনবার টাকা কাটায় কাজ আটকে গেছে", "ইনভয়েস {inv}-এ মোট {amt} তিনবার কেটেছে। জরুরি ভিত্তিতে আজই ফেরত দিন।"),
        ("সব কার্ড ব্যর্থ, সেবা বন্ধ হতে চলেছে", "ইনভয়েস {inv}-এ কোনো কার্ড কাজ করছে না, ২ ঘণ্টায় সেবা বন্ধ হয়ে যেতে পারে।"),
        ("দ্বিতীয়বার চার্জ এখনই বন্ধ করুন", "ইনভয়েস {inv}-এ {amt} আবার কাটবেন না, আগে থেকেই {ref}-এ পরিশোধ হয়েছে।"),
        ("ভুল মিটারে ১০ গুণ বেশি বিল এসেছে", "ত্রুটির কারণে ইনভয়েস {inv}-এ {amt} বিল তৈরি হয়েছে। অবিলম্বে দেখুন।"),
        ("বিলিং হোল্ডে গ্রাহক পেমেন্ট আটকে আছে", "পেমেন্ট {ref} ({amt}) সম্পন্ন হলেও পোর্টাল বকেয়া দেখাচ্ছে। জরুরি সমাধান চাই।"),
    ],
    ("bangla", "technical", "low"): [
        ("রিপোর্ট ফিল্টারে সামান্য ইউআই ওভারল্যাপ", "ছোট ল্যাপটপে {mod} পাতায় ডেট পিকার এক্সপোর্ট বাটনের ওপর সামান্য উঠে যাচ্ছে।"),
        ("সিএসভি এক্সপোর্টে অতিরিক্ত স্পেস", "{mod}-এর সিএসভি হেডারে বাড়তি স্পেস আসছে, এক্সেলে ঠিক করতে হয়।"),
        ("ওয়েবহুক ডকুমেন্টেশনে নামের অমিল", "নথিতে `createdAt` লেখা আছে কিন্তু `{ep}` থেকে `created_at` আসে।"),
        ("প্রিন্ট করলে টেবিলের দাগ হালকা দেখায়", "{mod} রিপোর্ট প্রিন্ট করলে বর্ডার খুব হালকা আসে। সাধারণ অগ্রাধিকার।"),
        ("চার্ট টুলটিপ একটু দেরিতে খোলে", "ফায়ারফক্সে {mod} চার্টে মাউস রাখলে প্রায় এক সেকেন্ড পর টুলটিপ আসে।"),
        ("টাইমজোন লেবেল সংশোধন", "অডিট লগে IST এর বদলে UTC+05:30 দেখাচ্ছে।"),
    ],
    ("bangla", "technical", "medium"): [
        ("এপিআই `{ep}`-এ মাঝে মাঝে {err} ত্রুটি", "ব্যস্ত সময়ে `{ep}` কলে প্রায় ১০% ক্ষেত্রে HTTP {err} এরর আসছে।"),
        ("৮ এমবি-র বড় পিডিএফ আপলোড হচ্ছে না", "{mod}-এ বড় ফাইল আপলোড করলে ৯০% এ আটকে গিয়ে ত্রুটি দেখায়।"),
        ("দৈনিক রিপোর্ট ইমেইল ৪ ঘণ্টা দেরিতে এল", "{mod}-এর সকাল ৮টার ইমেইল আজ দুপুরের পর এসেছে।"),
        ("হাইফেন থাকা টিকিট আইডি খুঁজে পাওয়া যাচ্ছে না", "{mod}-এ হাইফেন যুক্ত নম্বর সার্চ করলে কোনো ফলাফল আসছে না।"),
        ("ওয়েবহুকে ডুপ্লিকেট ইভেন্ট আসছে", "`{ep}` থেকে ৩০ সেকেন্ডে তিনটি একই কলব্যাক এসেছে।"),
        ("রিফ্রেশের পর ড্যাশবোর্ড চার্ট ফাঁকা", "{mod} পাতা রিফ্রেশ করলে গ্রাফ হারিয়ে যায়, ট্যাব বদলালে ফেরে।"),
    ],
    ("bangla", "technical", "high"): [
        ("HTTP {err} ত্রুটিতে {mod} সেভ বন্ধ", "সকাল ৯:৩০ থেকে এজেন্টরা {mod}-এ উত্তর সেভ করতে পারছেন না; `{ep}` বারবার {err} দিচ্ছে।"),
        ("ডেটাবেস সিঙ্ক ৪৫ মিনিট পিছিয়ে আছে", "`{ep}` থেকে নতুন তথ্য {mod}-এ প্রায় এক ঘণ্টা দেরিতে আসছে।"),
        ("বাল্ক এক্সপোর্টে ব্রাউজার ক্র্যাশ করছে", "৫০০টির বেশি রেকর্ড এক্সপোর্ট করলেই ক্রোম আটকে ক্র্যাশ করছে।"),
        ("কাস্টম ডোমেইনে SSL সতর্কতা", "গ্রাহকরা আমাদের পোর্টালে ঢুকলে অবৈধ SSL সতর্কতা দেখছেন।"),
        ("ইমেইলের অ্যাটাচমেন্ট টিকিটে যুক্ত হচ্ছে না", "আগত ইমেইলের সাথে থাকা পিডিএফ ফাইলগুলো টিকিটে দেখাচ্ছে না।"),
        ("মোবাইল ব্রাউজারে লগইনের পর ক্র্যাশ", "সাফারিতে লগইন করার পর {mod} বারবার রিলোড হয়ে {err} এরর দিচ্ছে।"),
    ],
    ("bangla", "technical", "urgent"): [
        ("জরুরি আউটেজ: `{ep}`-এ {err} এরর", "গত ১০ মিনিট ধরে `{ep}`-এর সব অনুরোধ HTTP {err}-এ ব্যর্থ হচ্ছে। এখনই ব্যবস্থা নিন।"),
        ("পুরো হেল্পডেস্ক সার্ভার ডাউন", "কোনো এজেন্ট কিউ খুলতে বা উত্তর পাঠাতে পারছেন না। গুরুতর আউটেজ!"),
        ("ওয়েবহুক পাইপলাইন সম্পূর্ণ বন্ধ", "গত ৩৫ মিনিটে `{ep}` থেকে একটিও ওয়েবহুক প্রসেস হয়নি। কাজ থেমে গেছে।"),
        ("ডেটাবেস টাইমআউটে টিকিট তৈরি বন্ধ", "পাবলিক ফর্ম জমা দিলেই {err} এরর আসছে। জরুরি প্রযুক্তিগত সহায়তা দিন।"),
        ("ওয়ার্কার নোড বারবার ক্র্যাশ করছে", "{mod}-এর ব্যাকগ্রাউন্ড জব প্রতি ৯০ সেকেন্ডে ক্র্যাশ করছে।"),
        ("পোর্টাল সম্পূর্ণ অচল (TLS ত্রুটি)", "সব এলাকা থেকে গ্রাহক পোর্টাল খোলা যাচ্ছে না। অবিলম্বে ঠিক করুন।"),
    ],
    ("bangla", "security incident", "low"): [
        ("সর্বশেষ নিরাপত্তা অডিট সারাংশ চাই", "বার্ষিক পর্যালোচনার জন্য আমাদের টিমের সর্বশেষ নিরাপত্তা প্রতিবেদন প্রয়োজন।"),
        ("ওয়েবহুক সিগনেচার বদলের নিয়ম", "ডাউনটাইম ছাড়া `{ep}`-এর HMAC কি কীভাবে বদলাব?"),
        ("মুছে ফেলা লগ কতদিন থাকে", "এনক্রিপ্টেড ব্যাকআপে মুছে ফেলা লগ কতদিন সংরক্ষিত থাকে?"),
        ("আইপি অ্যালাউলিস্ট সেটিং কোথায়", "অ্যাডমিন প্যানেল শুধু অফিসের দুটি আইপিতে সীমাবদ্ধ করতে চাই।"),
        ("পাসওয়ার্ড নীতি সম্পর্কে প্রশ্ন", "নতুন এজেন্টদের জন্য কি ১২ অক্ষরের পাসওয়ার্ড বাধ্যতামূলক?"),
        ("নিরাপত্তা প্রশ্নপত্র পাঠানো হলো", "সাধারণ অনবোর্ডিং প্রক্রিয়ায় ২০ প্রশ্নের নিরাপত্তা তালিকা সংযুক্ত করা হলো।"),
    ],
    ("bangla", "security incident", "medium"): [
        ("সন্দেহজনক লগইন অ্যালার্ট ইমেইল এসেছে", "আমাদের এক কর্মী অচেনা শহর থেকে লগইনের সন্দেহজনক ইমেইল পেয়েছেন।"),
        ("বারবার ব্যর্থ লগইন চেষ্টার তদন্ত", "গত এক ঘণ্টায় শেয়ার্ড ইনবক্সে ১৪ বার ভুল পাসওয়ার্ড দিয়ে চেষ্টা হয়েছে।"),
        ("টেস্ট শেয়ার লিংক লগইন ছাড়াই খুলছে", "একটি অ্যাটাচমেন্ট লিংক লগইন ছাড়াই খোলা গেছে, অনুমতি যাচাই করুন।"),
        ("স্টেজিং API কি ভুলে চ্যাটে গেছে", "ডেভেলপার `{ep}`-এর স্টেজিং কি চ্যাটে দিয়েছেন, দয়া করে বাতিল করুন।"),
        ("অচেনা ব্রাউজার সেশন দেখা যাচ্ছে", "সক্রিয় ডিভাইসের তালিকায় একটি পুরোনো লিনাক্স সেশন দেখাচ্ছে।"),
        ("ফিশিং সন্দেহে এসএমএস ফরোয়ার্ড", "গ্রাহক ওটিপি চাওয়ার একটি ভুয়া এসএমএস আমাদের পাঠিয়েছেন।"),
    ],
    ("bangla", "security incident", "high"): [
        ("আমাদের অ্যাডমিনদের ওপর ফিশিং হামলা", "চারজন কর্মী নকল SSO ফিশিং ইমেইল পেয়েছেন এবং একজন লিংকে ক্লিক করেছেন।"),
        ("অজানা আইপি {ip} থেকে API কি ব্যবহৃত", "লগে দেখা যাচ্ছে `{ep}`-এর লাইভ কি দিয়ে {ip} থেকে ডেটা এক্সপোর্ট হচ্ছে।"),
        ("সাপোর্ট ইমেইল থেকে সন্দেহজনক মেইল যাচ্ছে", "গ্রাহকরা আমাদের ইমেইল থেকে ক্ষতিকর অ্যাটাচমেন্ট পাচ্ছেন।"),
        ("পাবলিক রিপোতে লাইভ টোকেন ফাঁস", "১৫ মিনিট আগে একটি লাইভ ওয়েবহুক সিক্রেট কোডে ফাঁস হয়েছে।"),
        ("আপলোড ফাইলে ম্যালওয়্যার সতর্কতা", "অ্যান্টিভাইরাস গ্রাহকের পাঠানো ফাইলে ট্রোজান ম্যালওয়্যার ধরেছে।"),
        ("একাধিক অ্যাকাউন্টে আক্রমণের চেষ্টা", "আইপি {ip} থেকে ৩০টির বেশি এজেন্ট অ্যাকাউন্টে হামলা চলছে।"),
    ],
    ("bangla", "security incident", "urgent"): [
        ("জরুরি: র‍্যানসমওয়্যার সার্ভার ফাইল এনক্রিপ্ট করেছে", "আমাদের অফিস সার্ভারে র‍্যানসমওয়্যার আক্রমণ হয়েছে এবং মুক্তিপণ চেয়ে বিটকয়েন দাবি করছে। এখনই সাহায্য করুন।"),
        ("গুরুতর র‍্যানসমওয়্যার হামলা — বিলিং ফাইল লক", "হোস্ট {host}-এ র‍্যানসমওয়্যার ধরা পড়েছে এবং সব PDF ফাইল এনক্রিপ্ট হয়ে গেছে। অবিলম্বে ব্যবস্থা নিন।"),
        ("জরুরি: অ্যাডমিন অ্যাকাউন্ট হ্যাক হয়েছে", "আইপি {ip} থেকে আমাদের মূল অ্যাডমিন অ্যাকাউন্ট হ্যাক করে MFA বন্ধ করে ডেটা নেওয়া হয়েছে।"),
        ("আমার অ্যাকাউন্ট হ্যাক হয়েছে — এখনই লক করুন", "কেউ আমার অ্যাকাউন্ট হ্যাক করে গ্রাহকদের প্রতারণার লিংক পাঠাচ্ছে। সব সেশন অবিলম্বে বন্ধ করুন!"),
        ("সক্রিয় ডেটা লিক — জরুরি নিরাপত্তা সাড়া", "`{ep}` থেকে গ্রাহক ইমেইল ডেটা লিক হওয়ার প্রমাণ মিলেছে। এখনই তদন্ত শুরু করুন।"),
        ("ফিশিংয়ে ফাইন্যান্স ইমেইল হ্যাক হয়েছে", "ফিশিংয়ের মাধ্যমে ফাইন্যান্স লগইন চুরি হয়ে ব্যাংক তথ্য বদলে দেওয়া হয়েছে। জরুরি লক প্রয়োজন।"),
    ],
    ("bangla", "account", "low"): [
        ("প্রোফাইলের নাম ঠিক করতে চাই", "আমার এজেন্ট প্রোফাইলে নামের বানানটি দয়া করে ঠিক করে দিন।"),
        ("অডিটরের জন্য রিড-অনলি রোল", "বাইরের অডিটরকে কেবল দেখার অনুমতি দিতে কোন রোল দেব?"),
        ("নোটিফিকেশন টাইমজোন পরিবর্তন", "দৈনিক রিমাইন্ডার UTC-তে আসছে, IST কীভাবে করব?"),
        ("পুরোনো কর্মীর অ্যাকাউন্ট নিষ্ক্রিয় করা", "একজন কর্মী চলে গেছেন, ইতিহাস রেখে অ্যাকাউন্ট বন্ধ করার নিয়ম কী?"),
        ("SSO সেটআপ তালিকা প্রয়োজন", "পরবর্তী ত্রৈমাসিকে SSO চালু করব, নির্দেশনা পাঠান।"),
        ("টিম লিড অনুমতির বিস্তারিত", "টিম লিড কি পূর্ণ অ্যাডমিন না হয়েও কিউ পরিবর্তন করতে পারেন?"),
    ],
    ("bangla", "account", "medium"): [
        ("পাসওয়ার্ড রিসেট লিংক দ্রুত শেষ হচ্ছে", "রিসেট লিংকে ক্লিক করলেই 'মেয়াদোত্তীর্ণ' দেখাচ্ছে।"),
        ("ওটিপি ১০ মিনিট দেরিতে আসছে", "লগইনের সময় এসএমএস ওটিপি দেরিতে আসায় সময় শেষ হয়ে যায়।"),
        ("নতুন ইমেইল যাচাই লিংক আসেনি", "ইমেইল বদলানোর পর নতুন ইনবক্সে যাচাই লিংক পৌঁছায়নি।"),
        ("রোল বদলানোর পরও অনুমতি একই আছে", "এজেন্ট রোল দেওয়ার পরও পুরোনো সেটিংস দেখা যাচ্ছে।"),
        ("কেওয়াইসি যাচাই আটকে আছে", "৪৮ ঘণ্টা আগে নথি আপলোড করেছি, এখনও পর্যালোচনায় আছে।"),
        ("আমন্ত্রণ লিংক অবৈধ দেখাচ্ছে", "নতুন এজেন্ট দুইবার লিংকে ক্লিক করায় অবৈধ টোকেন এরর দিচ্ছে।"),
    ],
    ("bangla", "account", "high"): [
        ("ফোন হারানোয় 2FA অ্যাকাউন্ট লক", "অথেনটিকেটর ফোন হারিয়ে গেছে এবং ব্যাকআপ কোড কাজ করছে না।"),
        ("SSO সার্টিফিকেট আপডেটের পর লগইন বন্ধ", "১২ জন এজেন্টের সবাই লগইন করতে পারছেন না।"),
        ("হঠাৎ অ্যাকাউন্ট বন্ধ দেখানো হচ্ছে", "কেউ বন্ধ করেনি তবুও 'সাসপেন্ডেড' দেখাচ্ছে।"),
        ("ডোমেইন যাচাই ভাঙায় উত্তর যাচ্ছে না", "ইমেইল যাচাই ব্যর্থ হওয়ায় গ্রাহকদের উত্তর পাঠানো যাচ্ছে না।"),
        ("ডুপ্লিকেট অ্যাডমিন প্রোফাইলে সমস্যা", "একই ইমেইলে দুটি অ্যাকাউন্ট থাকায় বিলিং অনুমতি খুলছে না।"),
        ("ম্যানেজারের MFA রিসেট দরকার", "শিফট পরিবর্তনের সময় ম্যানেজার লক আউট হয়েছেন, দ্রুত রিসেট করুন।"),
    ],
    ("bangla", "account", "urgent"): [
        ("সব সুপারভাইজার লক আউট হয়েছেন", "ব্যস্ত SLA সময়ে অ্যাডমিন পোর্টাল খোলা যাচ্ছে না। এখনই আনলক করুন।"),
        ("অন-কল ইঞ্জিনিয়ার ওটিপি পাচ্ছেন না", "লাইভ সমস্যার সময় লগইন করা যাচ্ছে না। জরুরি অ্যাক্সেস দিন।"),
        ("SSO বন্ধ হওয়ায় পুরো টিম বাইরে", "সকাল ১১টা থেকে কেউ লগইন করতে পারছেন না। জরুরি সমাধান দরকার।"),
        ("ভিআইপি গ্রাহক অ্যাকাউন্ট ভুল লক হয়েছে", "ডেমোর ঠিক আগে অ্যাকাউন্ট {ref} লক হয়ে গেছে। এখনই খুলুন।"),
        ("বিলিং ওনার অধিকার জরুরি বদল", "পুরোনো ওনার অনুপস্থিত, অবিলম্বে নতুন ওনার যুক্ত করা দরকার।"),
        ("জরুরি আপডেটে MFA ব্যর্থ", "অ্যাডমিন সেটিং বদলাতে ওটিপি পাচ্ছি না। এখনই সাহায্য করুন।"),
    ],
    ("bangla", "other", "low"): [
        ("দ্রুত সহায়তার জন্য ধন্যবাদ", "গত সপ্তাহে দ্রুত সমাধান দেওয়ার জন্য পুরো টিমকে ধন্যবাদ।"),
        ("পরামর্শ: কিবোর্ড শর্টকাট গাইড", "ট্রায়াজের জন্য শর্টকাট তালিকা যোগ করলে কাজ আরও সহজ হবে।"),
        ("প্রোডাক্ট ব্রোশিওর পিডিএফ দিন", "অভ্যন্তরীণ উপস্থাপনার জন্য সর্বশেষ ব্রোশিওর পাঠাবেন।"),
        ("আসন্ন ওয়েবিনারের লিংক", "পরবর্তী মাসের বহুভাষী এআই ওয়েবিনারের নিবন্ধন লিংক দিন।"),
        ("নতুন ইনবক্স ডিজাইন ভালো লেগেছে", "কিউ ব্যাজগুলো পরিষ্কার ও পড়তে খুব সুবিধা হচ্ছে।"),
        ("ছুটির দিনের সাপোর্ট সময়", "IST গ্রাহকদের জন্য ছুটির দিনে সহায়তার সময় কতটা?"),
    ],
    ("bangla", "other", "medium"): [
        ("আঞ্চলিক অংশীদারিত্বের প্রস্তাব", "আমরা পশ্চিমবঙ্গে SMB গ্রাহকদের সেবা দিই, অংশীদারিত্ব নিয়ে কথা বলতে চাই।"),
        ("৩০ মিনিটের ডেমো সময় চাই", "পরবর্তী সপ্তাহে বহুভাষী রাউটিং লাইভ দেখতে চাই, সময় জানান।"),
        ("১৫ জন নতুন এজেন্টের প্রশিক্ষণ", "সোমবার ১৫ জন এজেন্ট যোগ দেবেন, প্রশিক্ষণ সূচি পাঠান।"),
        ("নথিতে পুরোনো মেনু নাম", "অনবোর্ডিং গাইডে এখনও পুরোনো মেনু দেখানো আছে।"),
        ("কর্মশালার সনদপত্র চাই", "শুক্রবারের কর্মশালায় অংশগ্রহণের সনদপত্র এইচআরে জমা দিতে হবে।"),
        ("হোয়াটসঅ্যাপ সাপোর্ট কবে আসবে", "আগামী ত্রৈমাসিকে হোয়াটসঅ্যাপ টিকিট যুক্ত হবে কি?"),
    ],
    ("bangla", "other", "high"): [
        ("শুক্রবারের আগে RFP উত্তর দরকার", "কেনাকাটার সময়সীমার আগে ভেন্ডর ফর্মের উত্তর পাঠান।"),
        ("কাল সকালের মিটিংয়ের স্লাইড চাই", "ভিপি-র সামনে উপস্থাপনার জন্য হালনাগাদ স্লাইড পাঠান।"),
        ("কিকঅফ মিটিংয়ের এজেন্ডা আসেনি", "৪ ঘণ্টা পর ২০ জনের বৈঠক, এখনও এজেন্ডা পাইনি।"),
        ("চুক্তির শর্তে আইনি নিশ্চিতকরণ", "সই করার আগে সাপোর্ট সময়ের বিষয়ে নিশ্চিতকরণ দরকার।"),
        ("কেস স্টাডির জন্য যোগাযোগ", "প্রকাশনার জন্য দয়া করে যোগাযোগের ঠিকানা দিন।"),
        ("ডেমোর আগে স্যান্ডবক্স লিংক আসেনি", "আজ বিকেলে লাইভ ডেমো কিন্তু লগইন তথ্য পাইনি।"),
    ],
    ("bangla", "other", "urgent"): [
        ("জরুরি ম্যানেজমেন্ট যোগাযোগ চাই", "এখন চলা বোর্ড সভায় অ্যাকাউন্ট ম্যানেজারকে পাচ্ছি না।"),
        ("২ ঘণ্টায় স্বাক্ষরিত পত্র প্রয়োজন", "সময়সীমা ২ ঘণ্টায় শেষ হচ্ছে, সেবা প্রত্যয়নপত্র এখনই পাঠান।"),
        ("ওয়েবিনার লিংক ভুল চলে গেছে", "২০ মিনিটে শুরু হবে, ১৫০ জন ভুল লিংক পেয়েছেন। এখনই নতুন লিংক দিন।"),
        ("নির্ধারিত ঘোষণা ইমেইল থামান", "৩০ মিনিটে যেতে থাকা ইমেইলটি এখনই স্থগিত করুন।"),
        ("ভুল মূল্য প্রকাশ আটকাতে হবে", "১ ঘণ্টায় একটি ব্লগ প্রকাশিত হবে যেখানে ভুল দাম আছে। এখনই যোগাযোগ করুন।"),
        ("মঞ্চে ডেমোর জন্য জরুরি লগইন", "লাইভ অনুষ্ঠান শুরু হতে যাচ্ছে, জরুরি স্যান্ডবক্স অ্যাক্সেস এখনই দিন।"),
    ],

    # ---------------- BANGLISH (Romanised) ----------------
    ("banglish", "billing", "low"): [
        ("Invoice {inv} er GST copy dorkar", "Dada, amar maser hisaber jonne invoice {inv} er GST PDF copy email korben. Tara nei."),
        ("Billing address update korte hobe", "Poroborti bill er age amader company address update kore deben. Ref {inv}."),
        ("Annual plan pricing janaben", "Next quarter budget korchi, {plan} er annual discount sheet pathaben."),
        ("Payment {ref} er receipt pathan", "Amar payment {ref} hoye geche, doya kore tax receipt ta pathiye deben."),
        ("PO number bill e add koren", "Agami {plan} invoice gulo te amar PO number {ref} add kora jabe ki?"),
        ("Maser majhe seat add er charge", "Maser majhkhane 3te seat add korle {plan} er bill ki bhabe count hobe?"),
    ],
    ("banglish", "billing", "medium"): [
        ("Invoice {inv} e vul tax legeche", "Amar bill {inv} e CGST er bodole IGST eseche. Doya kore {amt} er thik bill deben."),
        ("Notun card save hocche na", "Billing portal e notun Visa card ({last4}) save korte gelam kintu holo na."),
        ("Renewal bill amount beshi", "Quote e {amt} chilo kintu invoice {inv} e ektu beshi taka dekhacche."),
        ("Cancel add-on er refund kobe pabo", "3 din age add-on bondho korechi (ref {ref}). Taka ferot kobe pabo?"),
        ("Auto-debit taka katche na", "Ei mase invoice {inv} er auto-debit hoyni, ekhono pending ache."),
        ("Finance e invoice mail jacche na", "Check koren keno {plan} er bill {inv} finance inbox e pouche ni."),
    ],
    ("banglish", "billing", "high"): [
        ("Amar card theke dui bar taka kete niyeche", "Card ({last4}) theke invoice {inv} er jonne {amt} dui bar kata hoyeche. Taratari refund korun."),
        ("Taka kete geche kintu plan chalu hoyni", "Payment {ref} ({amt}) successful hoyeche kintu {plan} plan ekhono bondho ache."),
        ("10 din hoye gelo refund aseni", "Approved refund {ref} ({amt}) ekhono bank e dhokeni. Khub shomossha hocche."),
        ("Payment fail hoye invoice download bondho", "Transaction {ref} fail howar por portal invoice download korte dicche na."),
        ("Kono onumoti charai upgrade charge", "Ami {plan} upgrade korini tobuo {amt} bill ({inv}) eseche. Cancel korun."),
        ("Audit er jonne aajke credit note lagbe", "Kalke audit sesh hobe, invoice {inv} ({amt}) er credit note aajkei pathan."),
    ],
    ("banglish", "billing", "urgent"): [
        ("Payment {ref} er por o account bondho", "Amar {amt} taka ({ref}) clear hoye geche tobuo workspace suspend kore diyechen. Ekhoni chalu korun!"),
        ("Tin bar taka kata hoyeche taratari ferot din", "Invoice {inv} e mot {amt} tin bar kete niyeche. Khub joruri, aajkei ferot korun."),
        ("Shob card fail hocche, service bondho hobe", "Invoice {inv} e kono card kaaj korche na, 2 ghontay service bondho hoye jabe."),
        ("Abar charge korben na ekhoni bondho korun", "Invoice {inv} e {amt} abar katben na, {ref} diye agei payment hoyeche."),
        ("Vul meter e 10 gun beshi bill eseche", "Bug er karone invoice {inv} e {amt} bill eseche. Ekhoni escalate korun."),
        ("Billing hold e live portal atke geche", "Transfer {ref} ({amt}) clear thakleo portal overdue dekhacche. Taratari fix korun."),
    ],
    ("banglish", "technical", "low"): [
        ("Report filter e choto UI overlap", "Choto laptop e {mod} page e date picker export button er opor ektu uthe jacche."),
        ("CSV export e extra space ache", "{mod} CSV header e extra space asche, Excel e clean korte hocche."),
        ("Webhook docs e field alada", "Docs e `createdAt` lekha ache kintu `{ep}` theke `created_at` ase."),
        ("Print korle table border halka", "{mod} print korle line gulo khub halka dekhay. Low priority fix."),
        ("Chart tooltip ektu late khule", "Firefox e {mod} chart hover korle 1 second por tooltip dekhay."),
        ("Timezone e IST dekhan", "Audit log e IST er bodole UTC+05:30 dekhacche."),
    ],
    ("banglish", "technical", "medium"): [
        ("API `{ep}` e majhe majhe {err} error", "Busy time e `{ep}` call korle pray 10% somoy HTTP {err} error dicche."),
        ("8 MB er boro PDF upload hocche na", "{mod} e boro file upload korle 90% e atke jacche ar error dicche."),
        ("Daily report mail 4 ghonta late eseche", "{mod} er sokal 8tar email aaj dupurer por eseche."),
        ("Hyphen ticket ID search hocche na", "{mod} e hyphen wala code khujle kono result asche na."),
        ("Webhook duplicate event pathacche", "`{ep}` theke 30 second e tinte same callback eseche."),
        ("Refresh korle graph faka dekhay", "{mod} refresh korle chart gayeb hoye jay, tab change korle ase."),
    ],
    ("banglish", "technical", "high"): [
        ("HTTP {err} er jonne {mod} save hocche na", "Sokal 9:30 theke agent ra reply save korte parchen na; `{ep}` bar bar {err} dicche."),
        ("Database sync 45 min pichiye ache", "`{ep}` theke notun ticket {mod} e 1 ghonta late asche."),
        ("Bulk export korle Chrome crash korche", "500 er beshi record export korlei browser hang hoye crash korche."),
        ("Custom domain e SSL warning asche", "Customer ra portal khullei invalid SSL error dekhchen."),
        ("Email attachment ticket e asche na", "Aga email er PDF file gulo ticket e attach hocche na."),
        ("Mobile login er por app crash", "Safari te login korle {mod} reload hoye {err} dicche."),
    ],
    ("banglish", "technical", "urgent"): [
        ("Production down: `{ep}` e {err} error", "Goto 10 minute dhore `{ep}` er shob API call HTTP {err} dicche. Ekhoni dekhun dada!"),
        ("Puro helpdesk server bondho hoye geche", "Kono agent queue khulte ba reply dite parchen na. Khub joruri outage!"),
        ("Webhook pipeline puro bondho", "35 minute dhore `{ep}` theke ekta o webhook ase ni. Kaaj atke ache."),
        ("DB timeout e ticket create hocche na", "Public form submit korlei {err} error asche. Taratari engineer pathan."),
        ("Worker crash loop cholche", "{mod} er background job proti 90 second e crash korche."),
        ("Portal bondho TLS handshake error e", "Shob jayga theke customer portal khulche na. Ekhoni thik korun!"),
    ],
    ("banglish", "security incident", "low"): [
        ("Latest security report pathaben", "Compliance team er jonne apnader latest security summary dorkar."),
        ("Webhook secret rotate korbo ki bhabe", "Downtime chara `{ep}` er HMAC secret rotate korar niyom bolun."),
        ("Deleted log kotodin thake", "Encrypted backup e deleted customer log kotodin thake janaben."),
        ("IP allowlist setting kothay", "Admin login sudhu office er 2te IP te rakhte chai."),
        ("Password policy ki ache", "Notun agent der jonne ki 12 character password dorkar?"),
        ("Security review sheet pathalam", "Onboarding er jonne 20-question security sheet share korchi."),
    ],
    ("banglish", "security incident", "medium"): [
        ("Suspicious login email alert peyechi", "Ekjon staff ochena sohor theke login korar email peyechen."),
        ("Failed login attempt check korun", "Shared inbox e ek ghontay 14 bar vul password diye try hoyeche."),
        ("Test share link login charai khulche", "Ekta attachment link login charai khola jacche, check koren."),
        ("Staging API key bhule chat e geche", "Developer `{ep}` er staging key chat e diyechen, revoke korun."),
        ("Ochena browser session dekhacche", "Active device list e ekta purono Linux session ache."),
        ("Fake phishing SMS peyechen customer", "Ekjon client OTP chawa scam SMS forward korechen."),
    ],
    ("banglish", "security incident", "high"): [
        ("Admin team er opor phishing attack", "4 jon staff fake SSO phishing mail peyechen ebong ekjon link e click korechen."),
        ("Ojana IP {ip} theke API key cholche", "Logs e `{ep}` er live key diye {ip} theke data export dekhacche."),
        ("Support mailbox theke scam mail jacche", "Customer ra amader email theke suspicious attachment pacchen."),
        ("Public GitHub e token leak hoyeche", "15 min age ekta live webhook secret code e leak hoye geche."),
        ("Invoice zip e malware warning eseche", "Antivirus uploaded file e trojan malware dhoreche."),
        ("30+ account e attack cholche", "IP {ip} theke lagatar credential stuffing attack hocche."),
    ],
    ("banglish", "security incident", "urgent"): [
        ("JORURI: Ransomware server file encrypt koreche", "Amader office server e ransomware attack hoyeche ebong muktipon cheye bitcoin chaiche. Ekhoni sahajjo korun!"),
        ("Critical ransomware: shob PDF lock hoyeche", "Host {host} e ransomware dhoreche ebong shob client file encrypt hoye geche. Emergency response dorkar!"),
        ("Amar admin account hack hoyeche", "IP {ip} theke amar admin account hacked hoyeche, attacker MFA bondho kore data niyeche."),
        ("Account hacked! Ekhoni lock o logout korun", "Keu amar account churi kore client der fraud link pathacche. Shob session ekhoni bondho korun!"),
        ("Active data breach: customer email leak", "`{ep}` theke customer email data leak hoye geche. Taratari security team pathan."),
        ("Phishing e finance email hack hoyeche", "Phishing diye finance login churi hoyeche ar bank payout details bodle diyeche. Ekhoni lock korun!"),
    ],
    ("banglish", "account", "low"): [
        ("Profile display name thik korun", "Amar agent profile e namer banan ta doya kore thik kore deben."),
        ("Read-only auditor role ki bhabe debo", "External auditor ke sudhu view access dite kon role select korbo?"),
        ("Notification timezone IST korbo", "Daily reminder UTC te asche, IST ki bhabe set korbo?"),
        ("Purono staff account bondho korbo", "Ekjon staff chole gechen, history rekhe seat ki bhabe off korbo?"),
        ("SSO setup guide pathan", "Next quarter Google SSO enable korbo, checklist din."),
        ("Team lead permission janaben", "Team lead ki full admin na hoyeo queue change korte paren?"),
    ],
    ("banglish", "account", "medium"): [
        ("Password reset link taratari expire hocche", "Reset link e click korlei token expired dekhacche."),
        ("OTP 10 minute late asche", "Login er somoy SMS OTP khub late asche ar expire hoye jacche."),
        ("New email verification aseni", "Profile e email bodlanor por verify link inbox e aseni."),
        ("Role change korar por access purono", "Agent bananor por o admin settings dekhacche."),
        ("KYC document pending e atke ache", "48 ghonta age PAN/GST upload korechi, ekhono verify hoyni."),
        ("Invite link invalid dekhacche", "Notun agent dui bar click koray invalid token error dicche."),
    ],
    ("banglish", "account", "high"): [
        ("2FA phone hariyeche account lock", "Authenticator phone hariye geche ar backup code kaaj korche na."),
        ("SSO cert update er por login bondho", "12 jon agent er keu SSO diye login korte parchen na."),
        ("Achanak account suspend hoye geche", "Keu bondho koreni tobuo 'suspended by admin' dekhacche."),
        ("Email verify bhenge reply bondho", "Domain verification fail hoyeche, client ke reply jacche na."),
        ("Duplicate admin ID te problem", "Ek email e duito account, billing permission khulche na."),
        ("Manager er MFA reset dorkar", "Shift handover e manager lock out hoyechen, reset korun."),
    ],
    ("banglish", "account", "urgent"): [
        ("Shob supervisor lock out hoyechen", "Peak SLA somoy admin portal khulche na. Ekhoni unlock korun!"),
        ("On-call engineer OTP pacchen na", "Live issue er majhe login korte parchen na. Taratari access din."),
        ("SSO outage: puro team baire", "11ta theke keu login korte parchen na. Emergency recovery dorkar."),
        ("VIP client account bhul lock hoyeche", "Demo er age account {ref} lock hoyeche. Ekhoni khulun."),
        ("Billing owner transfer joruri", "Purono owner nei, ekhoni notun owner add kora dorkar."),
        ("Urgent release e MFA fail", "Production admin OTP pacchen na. Taratari sahajjo korun."),
    ],
    ("banglish", "other", "low"): [
        ("Taratari sahajjer jonne dhonnobad", "Goto soptahe problem ta eto taratari solve korar jonne dhonnobad!"),
        ("Poramorsho: keyboard shortcut", "Triage er jonne `?` shortcut help modal add korle bhalo hobe."),
        ("Brochure PDF pathaben", "Internal meeting er jonne latest brochure share korun."),
        ("Webinar link dorkar", "Next month er multilingual AI webinar er link pathaben."),
        ("New inbox design khub bhalo", "Queue badge gulo clean ar pora khub sohoj lagche."),
        ("Holiday support hours ki", "IST customer der jonne chutir din support timing ki thake?"),
    ],
    ("banglish", "other", "medium"): [
        ("Reseller partnership niye kotha", "Amra West Bengal e SMB der service di, partnership discuss korte chai."),
        ("30 min demo book korte chai", "Next week multilingual routing live dekhte chai, slot janaben."),
        ("15 notun agent er training", "Sombar 15 jon agent join korben, training plan pathan."),
        ("Docs e purono menu lekha", "Onboarding guide e ekhono purono menu nam ache, update korun."),
        ("Workshop certificate lagbe", "Shukrobar workshop er certificate HR e joma dite hobe."),
        ("WhatsApp ticket kobe asbe", "Q3 te ki WhatsApp intake support add hocche?"),
    ],
    ("banglish", "other", "high"): [
        ("Shukrobar er age RFP reply dorkar", "Procurement deadline er age vendor sheet fill kore pathan."),
        ("Kal VP demo er slides lagbe", "Sokal e presentation, updated deck share korun."),
        ("Kickoff call er agenda aseni", "4 ghonta por 20 joner meeting, agenda ekhono pai ni."),
        ("Contract clause confirm korun", "Sign er age legal team support hours confirmation chaiche."),
        ("Case study er comms contact", "Press note er jonne official contact share korun."),
        ("Demo er age sandbox link aseni", "Bikel e live demo kintu login details ekhono aseni."),
    ],
    ("banglish", "other", "urgent"): [
        ("Ekhoni executive contact dorkar", "Board call cholche ar account manager phone dhorchen na."),
        ("2 ghontay signed letter lagbe", "Compliance cutoff 2 ghontay sesh, attestation ekhoni pathan."),
        ("Webinar link vul chole geche", "20 min e start hobe, 150 jon vul link peyechen. Notun link din!"),
        ("Scheduled announcement email thaman", "30 min e jawa email ta ekhoni pause korun."),
        ("Blog e vul pricing chapte cholche", "1 ghontay post live hobe, comms team ke ekhoni connect korun."),
        ("Stage e demo credentials dorkar", "Live demo start hobe, emergency sandbox access ekhoni pathan!"),
    ],
}

PLANS = ["Growth", "Business", "Enterprise", "Starter Plus"]
MODULES = ["Queue Inbox", "SLA Reports", "Webhook Console", "Billing Portal", "Agent Workspace"]
ENDPOINTS = ["/api/v2/tickets", "/api/v2/webhooks", "/api/v2/exports", "/api/v2/billing/sync"]
ERROR_CODES = ["500", "502", "503", "504"]
AMOUNTS = ["₹1,499", "₹4,999", "₹12,500", "₹24,000", "₹48,900"]
HOSTS = ["srv-fin-01", "nas-office-02", "db-prod-03", "fileserver-kol-01"]
IPS = ["185.220.101.42", "91.134.188.19", "45.142.212.61", "194.26.135.88"]


def generate_tickets_600(seed: int = 42) -> list[dict[str, Any]]:
    """Generate exactly 600 balanced, realistic, labelled synthetic tickets."""
    rng = random.Random(seed)
    base_time = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    records: list[dict[str, Any]] = []
    idx = 0

    for lang in LANGUAGES:
        names = NAMES_BY_LANG[lang]
        script = LANGUAGE_SCRIPT[lang]
        for cat in CATEGORIES:
            target_queue = CATEGORY_TO_QUEUE[cat]
            for urg in URGENCIES:
                cell_templates = TEMPLATES[(lang, cat, urg)]
                assert len(cell_templates) == 6, f"Expected 6 templates for {(lang, cat, urg)}"
                for t_i, (subj_tpl, body_tpl) in enumerate(cell_templates):
                    idx += 1
                    ctx = {
                        "inv": f"INV-2026-{1100 + idx:04d}",
                        "ref": f"PAY-{80000 + idx * 7}",
                        "plan": rng.choice(PLANS),
                        "mod": rng.choice(MODULES),
                        "ep": rng.choice(ENDPOINTS),
                        "err": rng.choice(ERROR_CODES),
                        "amt": rng.choice(AMOUNTS),
                        "last4": f"{rng.randint(1000, 9999)}",
                        "host": rng.choice(HOSTS),
                        "ip": rng.choice(IPS),
                    }
                    subject = subj_tpl.format(**ctx)
                    body = body_tpl.format(**ctx)
                    customer_name = names[(idx + t_i) % len(names)]
                    handle = EMAIL_HANDLES[(idx + t_i) % len(EMAIL_HANDLES)]
                    domain = DOMAINS[(idx * 3 + t_i) % len(DOMAINS)]
                    customer_email = f"{handle}.{idx:03d}@{domain}"

                    # Realistic status distribution skewed toward open/in_progress
                    status_pool = ["open", "open", "open", "in_progress", "pending", "resolved"]
                    if cat == "security incident" and urg == "urgent":
                        status = "open"
                        confidence = round(rng.uniform(0.92, 0.99), 2)
                    else:
                        status = status_pool[(idx + t_i) % len(status_pool)]
                        confidence = round(rng.uniform(0.76, 0.97), 2)

                    created_at = base_time + timedelta(
                        hours=(idx * 37) % (20 * 24),
                        minutes=(idx * 19) % 60,
                    )

                    records.append(
                        {
                            "ticket_number": f"TKT-2026-{idx:04d}",
                            "customer_name": customer_name,
                            "customer_email": customer_email,
                            "subject": subject,
                            "body": body,
                            "language": lang,
                            "script": script,
                            "category": cat,
                            "urgency": urg,
                            "confidence": confidence,
                            "status": status,
                            "queue": target_queue,
                            "created_at": created_at.isoformat(),
                        }
                    )

    rng.shuffle(records)
    return records


def write_dataset(path: Path = DATA_PATH, seed: int = 42) -> list[dict[str, Any]]:
    records = generate_tickets_600(seed=seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return records


def seed_database(db: Session, dataset_path: Path = DATA_PATH, regenerate: bool = False) -> dict[str, int]:
    """Idempotently seed queues, routing rules, sample users, and the 600 tickets."""
    if regenerate or not dataset_path.exists():
        records = write_dataset(dataset_path)
    else:
        records = json.loads(dataset_path.read_text(encoding="utf-8"))

    # 1. Queues
    queues_by_name = ensure_default_queues(db)

    # 2. Sample admin / agent users
    users_added = 0
    for email, raw_password, full_name, role in DEFAULT_USERS:
        existing_user = db.scalar(select(User).where(User.email == email))
        if existing_user is None:
            db.add(
                User(
                    email=email,
                    password_hash=hash_password(raw_password),
                    full_name=full_name,
                    role=role,
                )
            )
            users_added += 1

    # 3. Routing rules
    rules_added = 0
    for name, category, keyword, min_confidence, queue_name, priority in DEFAULT_ROUTING_RULES:
        existing_rule = db.scalar(select(RoutingRule).where(RoutingRule.name == name))
        if existing_rule is None:
            db.add(
                RoutingRule(
                    name=name,
                    category=category,
                    keyword=keyword,
                    min_confidence=min_confidence,
                    target_queue_id=queues_by_name[queue_name].id,
                    priority=priority,
                    is_active=True,
                )
            )
            rules_added += 1

    db.flush()

    # 4. Tickets & initial messages (idempotent by ticket_number)
    existing_numbers = set(db.scalars(select(Ticket.ticket_number)).all())
    tickets_added = 0
    for row in records:
        if row["ticket_number"] in existing_numbers:
            continue
        target_queue = queues_by_name[row["queue"]]
        created_at = datetime.fromisoformat(row["created_at"])
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        sla_due_at = compute_sla_due_at(target_queue, created_at, row["urgency"])

        ticket = Ticket(
            ticket_number=row["ticket_number"],
            customer_name=row["customer_name"],
            customer_email=row["customer_email"],
            subject=row["subject"],
            language=row["language"],
            script=row["script"],
            category=row["category"],
            urgency=row["urgency"],
            confidence=row["confidence"],
            status=row["status"],
            queue_id=target_queue.id,
            sla_due_at=sla_due_at,
            created_at=created_at,
        )
        db.add(ticket)
        db.flush()

        db.add_all(
            [
                Message(
                    ticket_id=ticket.id,
                    sender_type="customer",
                    is_internal_note=False,
                    body=row["body"],
                    drafted_by_ai=False,
                    created_at=created_at,
                ),
                Message(
                    ticket_id=ticket.id,
                    sender_type="system",
                    is_internal_note=True,
                    body=(
                        f"Seeded into queue '{target_queue.name}' "
                        f"(language={row['language']}, script={row['script']}, "
                        f"category={row['category']}, urgency={row['urgency']}, "
                        f"confidence={row['confidence']:.2f})."
                    ),
                    drafted_by_ai=False,
                    created_at=created_at,
                ),
            ]
        )
        tickets_added += 1

    db.commit()
    return {
        "queues": len(queues_by_name),
        "users_added": users_added,
        "rules_added": rules_added,
        "tickets_added": tickets_added,
        "dataset_total": len(records),
    }


def main() -> None:
    Base.metadata.create_all(bind=engine)
    records = write_dataset(DATA_PATH)
    print(f"Generated {len(records)} labelled multilingual tickets -> {DATA_PATH}")
    with SessionLocal() as db:
        summary = seed_database(db, dataset_path=DATA_PATH, regenerate=False)
    print(f"Seed complete: {summary}")


if __name__ == "__main__":
    main()
