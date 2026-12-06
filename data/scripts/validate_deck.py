"""
Data Quality Validator for processed flashcards dataset.
Verifies:
1. 100% source paragraph coverage (zero dropped paragraphs).
2. Schema integrity on every card.
3. Highlight offset alignment (span.text == sourceText[start:end] roughly).
4. Sync parity between data/processed/flashcards.json and web/public/data/flashcards.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DECK = REPO_ROOT / "data" / "processed" / "flashcards.json"
REPORT_PATH = REPO_ROOT / "data" / "processed" / "extraction_report.json"
WEB_DECK = REPO_ROOT / "web" / "public" / "data" / "flashcards.json"


def main() -> int:
    errors: list[str] = []

    if not PROCESSED_DECK.exists():
        print("FAIL: data/processed/flashcards.json does not exist.")
        return 1

    deck = json.loads(PROCESSED_DECK.read_text(encoding="utf-8"))
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))

    # 1. Coverage check
    if report["coveragePercent"] != 100.0 or report["missingParagraphIndices"]:
        errors.append(
            f"Incomplete coverage: {report['coveragePercent']}% missing={report['missingParagraphIndices']}"
        )

    # 2. Schema & highlight bounds check
    seen_ids: set[str] = set()
    for card in deck["cards"]:
        cid = card.get("id", "<missing>")
        if cid in seen_ids:
            errors.append(f"Duplicate card ID: {cid}")
        seen_ids.add(cid)

        for req in ("chapterId", "section", "type", "front", "back", "sourceText", "sourceParagraphs"):
            if not card.get(req):
                errors.append(f"{cid}: missing required field '{req}'")

        src = card["sourceText"]
        for h in card.get("highlights", []):
            s, e = h["start"], h["end"]
            if not (0 <= s < e <= len(src)):
                errors.append(f"{cid}: invalid highlight bounds ({s}, {e}) for len={len(src)}")
            elif src[s:e].strip() != h["text"].strip():
                errors.append(f"{cid}: highlight mismatch '{src[s:e]}' != '{h['text']}'")

        if card["type"] == "cloze" and not any(h["kind"] == "yellow" for h in card.get("highlights", [])):
            errors.append(f"{cid}: cloze card has no yellow highlights")

    # 3. Sync parity with web/public/data/flashcards.json
    if not WEB_DECK.exists():
        errors.append("web/public/data/flashcards.json does not exist.")
    elif WEB_DECK.read_text(encoding="utf-8") != PROCESSED_DECK.read_text(encoding="utf-8"):
        errors.append("web/public/data/flashcards.json is out of sync with data/processed/flashcards.json")

    if errors:
        print(f"FAIL ({len(errors)} issues):")
        for err in errors[:20]:
            print("  -", err)
        return 1

    print(
        f"PASS: {len(deck['cards'])} cards validated, "
        f"{report['coveragePercent']}% paragraph coverage, "
        f"highlights & web dataset in sync."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
