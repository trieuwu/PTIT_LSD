"""
Single entry-point runner for the entire PTIT_LSD data ETL & QA pipeline.

Usage:
    python data/scripts/run_pipeline.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
STEPS = [
    ("1/4 Extract & normalize LSĐ.docx", SCRIPTS_DIR / "extract_flashcards.py"),
    ("2/4 Enrich verbatim textbook citations", SCRIPTS_DIR / "enrich_citations.py"),
    ("3/4 Run textbook PDF fact-check", SCRIPTS_DIR / "fact_check_pdf.py"),
    ("4/4 Validate dataset schema & web sync", SCRIPTS_DIR / "validate_deck.py"),
]


def main() -> int:
    for label, script in STEPS:
        print(f"\n=== {label} ({script.name}) ===")
        result = subprocess.run([sys.executable, str(script)], check=False)
        if result.returncode != 0:
            print(f"Pipeline stopped with error at: {script.name}")
            return result.returncode
    print("\nALL PIPELINE STEPS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
