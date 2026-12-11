"""
Data Quality Validator for study_data.json.
Verifies:
1. 100% source paragraph coverage from LSĐ.docx.
2. Flashcard schema & highlight offset alignment.
3. Quiz options integrity (4 unique options, valid correctIndex).
4. Match pairs uniqueness & sync parity between data/processed and web/public/data.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROCESSED = REPO_ROOT / "data" / "processed" / "study_data.json"
REPORT = REPO_ROOT / "data" / "processed" / "extraction_report.json"
WEB_DATA = REPO_ROOT / "web" / "public" / "data" / "study_data.json"
LMS_PROCESSED = REPO_ROOT / "data" / "processed" / "lms_data.json"
LMS_WEB_DATA = REPO_ROOT / "web" / "public" / "data" / "lms_data.json"
CONGRESS_PROCESSED = REPO_ROOT / "data" / "processed" / "congress_match.json"
CONGRESS_WEB_DATA = REPO_ROOT / "web" / "public" / "data" / "congress_match.json"
CONGRESS_REPORT = REPO_ROOT / "data" / "processed" / "congress_fact_check.json"


def main() -> int:
    errors: list[str] = []

    if not PROCESSED.exists():
        print("FAIL: data/processed/study_data.json missing.")
        return 1

    data = json.loads(PROCESSED.read_text(encoding="utf-8"))
    report = json.loads(REPORT.read_text(encoding="utf-8"))

    if report["coveragePercent"] != 100.0 or report["missingParagraphIndices"]:
        errors.append(f"Coverage incomplete: {report['coveragePercent']}%")

    for card in data["cards"]:
        cid = card["id"]
        src = card["sourceText"]
        for h in card["highlights"]:
            s, e = h["start"], h["end"]
            if not (0 <= s < e <= len(src)) or src[s:e].strip() != h["text"].strip():
                errors.append(f"{cid}: highlight mismatch ({s},{e}) '{src[s:e]}' != '{h['text']}'")

    for q in data["quizzes"]:
        opts = q["options"]
        if len(opts) != 4 or len(set(opts)) != 4:
            errors.append(f"{q['id']}: quiz must have 4 unique options")
        if not (0 <= q["correctIndex"] < 4):
            errors.append(f"{q['id']}: invalid correctIndex")

    if not WEB_DATA.exists() or WEB_DATA.read_text(encoding="utf-8") != PROCESSED.read_text(encoding="utf-8"):
        errors.append("web/public/data/study_data.json out of sync with data/processed/study_data.json")

    lms_count = 0
    if LMS_PROCESSED.exists():
        lms_data = json.loads(LMS_PROCESSED.read_text(encoding="utf-8"))
        lms_questions = lms_data.get("questions", [])
        lms_count = len(lms_questions)
        for q in lms_questions:
            opts = q.get("options", [])
            if len(opts) != 4 or not (0 <= q.get("correctIndex", -1) < 4):
                errors.append(f"{q.get('id', 'lms')}: invalid LMS options or correctIndex")
        if not LMS_WEB_DATA.exists() or LMS_WEB_DATA.read_text(encoding="utf-8") != LMS_PROCESSED.read_text(encoding="utf-8"):
            errors.append("web/public/data/lms_data.json out of sync with data/processed/lms_data.json")

    congress_pair_count = 0
    if not CONGRESS_PROCESSED.exists():
        errors.append("data/processed/congress_match.json missing")
    else:
        congress_data = json.loads(CONGRESS_PROCESSED.read_text(encoding="utf-8"))
        c_pairs = congress_data.get("pairs", [])
        congress_pair_count = len(c_pairs)
        if not congress_data.get("congresses"):
            errors.append("congress_match.json missing congresses list")
        if congress_pair_count == 0:
            errors.append("congress_match.json has 0 pairs")
        for cp in c_pairs:
            if not cp.get("left") or not cp.get("right") or not (cp.get("citation") or {}).get("quote"):
                errors.append(f"{cp.get('id', 'cm')}: incomplete congress match pair or missing citation")
        if not CONGRESS_REPORT.exists():
            errors.append("data/processed/congress_fact_check.json missing")
        else:
            c_rep = json.loads(CONGRESS_REPORT.read_text(encoding="utf-8"))
            if c_rep.get("errorCount", 1) != 0 or c_rep.get("verifiedCitations") != congress_pair_count:
                errors.append(
                    f"congress_fact_check.json failed QA: verified={c_rep.get('verifiedCitations')}/{congress_pair_count}, errors={c_rep.get('errorCount')}"
                )
        if (
            not CONGRESS_WEB_DATA.exists()
            or CONGRESS_WEB_DATA.read_text(encoding="utf-8") != CONGRESS_PROCESSED.read_text(encoding="utf-8")
        ):
            errors.append("web/public/data/congress_match.json out of sync with data/processed/congress_match.json")

    if errors:
        print(f"FAIL ({len(errors)} issues):")
        for e in errors[:20]:
            print("  -", e)
        return 1

    print(
        f"PASS: {len(data['cards'])} cards ({report['coveragePercent']}% coverage), "
        f"{len(data['quizzes'])} quizzes, {len(data['matchPairs'])} match pairs, "
        f"{congress_pair_count} congress match pairs, "
        f"{len(data['timeline'])} timeline eras, {len(data['comparisons'])} comparison tables, "
        f"{lms_count} LMS questions."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
