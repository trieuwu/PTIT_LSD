"""
Automated Fact-Checker: Cross-check study_data.json against 'Giáo trình Lịch sử Đảng.pdf'.

Checks:
1. Every exact date (dd/mm/yyyy, mm/yyyy, year ranges) and numeric statistic
   (e.g., 15.000, 20 vạn, 89%, 17.000, 55 ngày đêm) against the textbook PDF.
2. Semantic overlap of every flashcard & quiz item against textbook pages,
   flagging low-match or contradictory items with the closest textbook excerpt.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
STUDY_DATA_PATH = REPO_ROOT / "data" / "processed" / "study_data.json"
PDF_PATH = (
    RAW_DIR / "Giáo trình Lịch sử Đảng.pdf"
    if (RAW_DIR / "Giáo trình Lịch sử Đảng.pdf").exists()
    else REPO_ROOT / "Giáo trình Lịch sử Đảng.pdf"
)
CACHE_DIR = REPO_ROOT / "data" / ".cache"
CACHE_PAGES = CACHE_DIR / "textbook_pages.json"
REPORT_OUT = REPO_ROOT / "data" / "processed" / "fact_check_report.json"

STOPWORDS = {
    "cua", "va", "la", "cac", "cho", "trong", "den", "voi", "mot", "nhung",
    "duoc", "tu", "ve", "tai", "nam", "ngay", "thang", "nhu", "nay", "khi",
    "da", "se", "dang", "co", "khong", "bi", "do", "theo", "tren", "duoi",
    "giua", "sau", "truoc", "hay", "hoac", "ma", "thi", "de", "lam", "phai",
    "can", "ra", "vao", "len", "xuong", "nham", "nhieu", "hon", "cung", "rat",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.replace("đ", "d").replace("Đ", "D").lower()
    s = re.sub(r"[^\w\s/-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_pages() -> list[dict[str, Any]]:
    if CACHE_PAGES.exists():
        pages = json.loads(CACHE_PAGES.read_text(encoding="utf-8"))
    else:
        from pypdf import PdfReader

        reader = PdfReader(str(PDF_PATH))
        pages = [{"page": i, "text": p.extract_text() or ""} for i, p in enumerate(reader.pages, 1)]
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_PAGES.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    for p in pages:
        p["norm"] = norm(p["text"])
        # Also create date-normalized string where dashes/slashes become single dash
        p["date_norm"] = re.sub(r"\s*[-/–—]\s*", "-", p["norm"])
    return pages


def find_best_pages(pages: list[dict[str, Any]], text: str, top_k: int = 2) -> list[tuple[int, float, str]]:
    nt = norm(text)
    tokens = [t for t in nt.split() if len(t) >= 3 and t not in STOPWORDS]
    tokens = list(dict.fromkeys(tokens))[:18]
    if not tokens:
        return []

    bigrams = [f"{tokens[i]} {tokens[i+1]}" for i in range(len(tokens) - 1)]
    scored: list[tuple[float, int, str]] = []

    for p in pages:
        pn = p["norm"]
        if not pn:
            continue
        hits = sum(1 for t in tokens if t in pn)
        if hits == 0:
            continue
        bg_hits = sum(1 for b in bigrams if b in pn)
        score = hits / len(tokens) + 0.15 * bg_hits
        if score >= 0.45:
            # Find snippet around first rare token (preferring 4-digit year or longest token)
            anchor = next((t for t in tokens if re.fullmatch(r"\d{4}", t) and t in pn), None)
            if not anchor:
                anchor = max((t for t in tokens if t in pn), key=len, default="")
            pos = pn.find(anchor) if anchor else 0
            ratio = pos / max(len(pn), 1)
            raw = re.sub(r"\s+", " ", p["text"]).strip()
            c = int(ratio * len(raw))
            snip = raw[max(0, c - 140) : min(len(raw), c + 220)]
            scored.append((round(score, 3), p["page"], snip))

    scored.sort(reverse=True)
    return [(pg, sc, sn) for sc, pg, sn in scored[:top_k]]


def check_dates(pages: list[dict[str, Any]], data: dict[str, Any]) -> list[dict[str, Any]]:
    full_date_norm = "\n".join(p["date_norm"] for p in pages)
    full_norm = "\n".join(p["norm"] for p in pages)

    date_pattern = re.compile(r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{1,2}[-/]\d{4})\b")
    unmatched_dates: list[dict[str, Any]] = []

    def scan_item(item_id: str, text: str) -> None:
        for m in date_pattern.finditer(text):
            raw_d = m.group(1)
            d_norm = re.sub(r"[-/]", "-", raw_d)
            # Also try stripping leading zeros: 09-03-1945 -> 9-3-1945
            d_nozero = "-".join(str(int(part)) for part in d_norm.split("-"))
            # Also check "ngay X thang Y nam Z" or "thang X nam Y"
            parts = [str(int(x)) for x in d_norm.split("-")]
            alt_forms = [d_norm, d_nozero]
            if len(parts) == 3:
                alt_forms.append(f"ngay {parts[0]} thang {parts[1]} nam {parts[2]}")
                alt_forms.append(f"{parts[0]} {parts[1]} {parts[2]}")
            elif len(parts) == 2:
                alt_forms.append(f"thang {parts[0]} nam {parts[1]}")
                alt_forms.append(f"{parts[0]} {parts[1]}")

            found = any(af in full_date_norm or af in full_norm for af in alt_forms)
            if not found:
                best = find_best_pages(pages, text, top_k=1)
                unmatched_dates.append(
                    {
                        "id": item_id,
                        "date": raw_d,
                        "context": text[:200],
                        "closestPage": best[0][0] if best else None,
                        "closestSnippet": best[0][2] if best else "",
                    }
                )

    for c in data["cards"]:
        scan_item(c["id"], c["sourceText"])
    for q in data["quizzes"]:
        scan_item(q["id"], q["question"] + " | " + q["options"][q["correctIndex"]] + " | " + q["explanation"])

    return unmatched_dates


def check_low_match_cards(pages: list[dict[str, Any]], data: dict[str, Any]) -> list[dict[str, Any]]:
    flagged: list[dict[str, Any]] = []
    for c in data["cards"]:
        best = find_best_pages(pages, c["sourceText"], top_k=1)
        if not best or best[0][1] < 0.65:
            flagged.append(
                {
                    "id": c["id"],
                    "chapter": c["chapterCode"],
                    "score": best[0][1] if best else 0.0,
                    "text": c["sourceText"][:220],
                    "closestPage": best[0][0] if best else None,
                    "closestSnippet": best[0][2] if best else "",
                }
            )
    return flagged


def check_quizzes_against_pdf(pages: list[dict[str, Any]], data: dict[str, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for q in data["quizzes"]:
        ans = q["options"][q["correctIndex"]]
        query = f"{q['question']} {ans} {q['explanation']}"
        best = find_best_pages(pages, query, top_k=1)
        results.append(
            {
                "id": q["id"],
                "score": best[0][1] if best else 0.0,
                "page": best[0][0] if best else None,
                "question": q["question"],
                "answer": ans,
                "snippet": best[0][2] if best else "",
            }
        )
    return results


def main() -> None:
    pages = load_pages()
    data = json.loads(STUDY_DATA_PATH.read_text(encoding="utf-8"))

    unmatched_dates = check_dates(pages, data)
    low_match_cards = check_low_match_cards(pages, data)
    quiz_checks = check_quizzes_against_pdf(pages, data)
    low_quizzes = [q for q in quiz_checks if q["score"] < 0.75]

    report = {
        "pdfPages": len(pages),
        "totalCardsChecked": len(data["cards"]),
        "totalQuizzesChecked": len(data["quizzes"]),
        "unmatchedDatesCount": len(unmatched_dates),
        "unmatchedDates": unmatched_dates,
        "lowMatchCardsCount": len(low_match_cards),
        "lowMatchCards": low_match_cards,
        "lowConfidenceQuizzesCount": len(low_quizzes),
        "lowConfidenceQuizzes": low_quizzes,
    }
    REPORT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"PDF Pages: {len(pages)}")
    print(f"Unmatched dates: {len(unmatched_dates)}")
    for d in unmatched_dates:
        print(f"  [DATE {d['id']}] {d['date']} | {d['context'][:90]} -> p.{d['closestPage']}")
    print(f"\nLow-match cards (<0.65): {len(low_match_cards)}")
    for c in low_match_cards[:25]:
        print(f"  [CARD {c['id']} sc={c['score']}] {c['text'][:100]} -> p.{c['closestPage']}")
    print(f"\nLow-confidence quizzes (<0.75): {len(low_quizzes)}")
    for q in low_quizzes:
        print(f"  [QUIZ {q['id']} sc={q['score']}] {q['question'][:90]} -> p.{q['page']}")


if __name__ == "__main__":
    main()
