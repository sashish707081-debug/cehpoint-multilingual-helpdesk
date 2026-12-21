"""Offline evaluation of the deterministic classifier on data/tickets_600.json.

Usage (from project root):
    python -m backend.evaluate
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.classifier import CRITICAL_SECURITY_KEYWORDS, classify_ticket

DATA_PATH = PROJECT_ROOT / "data" / "tickets_600.json"
REPORT_JSON_PATH = PROJECT_ROOT / "data" / "evaluation_report.json"
REPORT_MD_PATH = PROJECT_ROOT / "docs" / "evaluation.md"

LANGUAGES = ["english", "hindi", "hinglish", "bangla", "banglish"]


def evaluate_dataset(dataset_path: Path = DATA_PATH) -> dict:
    records = json.loads(dataset_path.read_text(encoding="utf-8"))
    total = len(records)

    totals = Counter()
    by_lang: dict[str, Counter] = defaultdict(Counter)
    lang_confusion: Counter = Counter()

    sec_critical_total = 0
    sec_critical_escalated = 0

    for row in records:
        res = classify_ticket(row["subject"], row["body"])
        gold_lang = row["language"]
        gold_script = row["script"]
        gold_cat = row["category"]
        gold_urg = row["urgency"]

        lang_ok = res.language == gold_lang
        script_ok = res.script == gold_script
        cat_ok = res.category == gold_cat
        urg_ok = res.urgency == gold_urg

        totals["n"] += 1
        totals["lang"] += int(lang_ok)
        totals["script"] += int(script_ok)
        totals["cat"] += int(cat_ok)
        totals["urg"] += int(urg_ok)

        bucket = by_lang[gold_lang]
        bucket["n"] += 1
        bucket["lang"] += int(lang_ok)
        bucket["script"] += int(script_ok)
        bucket["cat"] += int(cat_ok)
        bucket["urg"] += int(urg_ok)

        if not lang_ok:
            lang_confusion[f"{gold_lang} -> {res.language}"] += 1

        text_lower = f"{row['subject']} {row['body']}".lower()
        if any(kw in text_lower for kw in CRITICAL_SECURITY_KEYWORDS) and gold_cat == "security incident" and gold_urg == "urgent":
            sec_critical_total += 1
            if res.category == "security incident" and res.urgency == "urgent":
                sec_critical_escalated += 1

    per_language = {}
    for lang in LANGUAGES:
        c = by_lang[lang]
        n = max(c["n"], 1)
        per_language[lang] = {
            "count": c["n"],
            "language_correct": c["lang"],
            "language_accuracy": round(c["lang"] / n, 4),
            "script_accuracy": round(c["script"] / n, 4),
            "category_correct": c["cat"],
            "category_accuracy": round(c["cat"] / n, 4),
            "urgency_correct": c["urg"],
            "urgency_accuracy": round(c["urg"] / n, 4),
        }

    overall_n = max(total, 1)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "total_tickets": total,
        "overall": {
            "language_accuracy": round(totals["lang"] / overall_n, 4),
            "language_correct": totals["lang"],
            "script_accuracy": round(totals["script"] / overall_n, 4),
            "category_accuracy": round(totals["cat"] / overall_n, 4),
            "category_correct": totals["cat"],
            "urgency_accuracy": round(totals["urg"] / overall_n, 4),
            "urgency_correct": totals["urg"],
            "critical_security_recall": round(
                sec_critical_escalated / max(sec_critical_total, 1), 4
            ),
            "critical_security_detected": sec_critical_escalated,
            "critical_security_total": sec_critical_total,
        },
        "per_language": per_language,
        "language_confusions": dict(lang_confusion.most_common()),
    }
    return report


def render_markdown(report: dict) -> str:
    ov = report["overall"]
    lines = [
        "# Offline Classifier Evaluation Report",
        "",
        f"- **Dataset:** `{report['dataset']}` ({report['total_tickets']} labelled tickets)",
        f"- **Generated:** `{report['generated_at']}`",
        f"- **Critical Security Escalation Recall:** {ov['critical_security_detected']}/{ov['critical_security_total']} ({ov['critical_security_recall'] * 100:.1f}%)",
        "",
        "## Per-Language Accuracy",
        "",
        "| Language | Tickets | Language Acc | Script Acc | Category Acc | Urgency Acc |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for lang, stats in report["per_language"].items():
        lines.append(
            f"| {lang.capitalize()} | {stats['count']} | "
            f"{stats['language_accuracy'] * 100:.1f}% ({stats['language_correct']}/{stats['count']}) | "
            f"{stats['script_accuracy'] * 100:.1f}% | "
            f"{stats['category_accuracy'] * 100:.1f}% ({stats['category_correct']}/{stats['count']}) | "
            f"{stats['urgency_accuracy'] * 100:.1f}% ({stats['urgency_correct']}/{stats['count']}) |"
        )
    lines.append(
        f"| **Overall** | **{report['total_tickets']}** | "
        f"**{ov['language_accuracy'] * 100:.1f}% ({ov['language_correct']}/{report['total_tickets']})** | "
        f"**{ov['script_accuracy'] * 100:.1f}%** | "
        f"**{ov['category_accuracy'] * 100:.1f}% ({ov['category_correct']}/{report['total_tickets']})** | "
        f"**{ov['urgency_accuracy'] * 100:.1f}% ({ov['urgency_correct']}/{report['total_tickets']})** |"
    )

    if report["language_confusions"]:
        lines.extend(["", "## Language Confusions", ""])
        for pair, count in report["language_confusions"].items():
            lines.append(f"- `{pair}`: {count}")
    else:
        lines.extend(["", "## Language Confusions", "", "None (0 misclassifications across all 600 tickets)."])

    lines.append("")
    return "\n".join(lines)


def main() -> None:
    report = evaluate_dataset(DATA_PATH)
    REPORT_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    md = render_markdown(report)
    REPORT_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD_PATH.write_text(md, encoding="utf-8")

    print(md)
    print(f"Saved JSON -> {REPORT_JSON_PATH}")
    print(f"Saved Markdown -> {REPORT_MD_PATH}")


if __name__ == "__main__":
    main()
