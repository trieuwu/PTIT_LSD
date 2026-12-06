"""
Textbook Verbatim Citation Enricher.

Reads 'Giáo trình Lịch sử Đảng.pdf' and attaches verified VERBATIM textbook
citations (`citation: { page, quote }`) to every matching Flashcard and Quiz
question in `data/processed/study_data.json` (and syncs to `web/public/data/study_data.json`).
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
PDF_PATH = REPO_ROOT / "Giáo trình Lịch sử Đảng.pdf"
STUDY_DATA_PATH = REPO_ROOT / "data" / "processed" / "study_data.json"
WEB_DATA_PATH = REPO_ROOT / "web" / "public" / "data" / "study_data.json"
SCRATCH_PAGES = Path(
    r"C:\Users\THTP\.gemini\antigravity-cli\brain\5360d6c9-8ccc-4ff6-adba-4673e962fc8c\scratch\textbook_pages.json"
)

STOPWORDS = {
    "cua", "va", "la", "cac", "cho", "trong", "den", "voi", "mot", "nhung",
    "duoc", "tu", "ve", "tai", "nam", "ngay", "thang", "nhu", "nay", "khi",
    "da", "se", "dang", "co", "khong", "bi", "do", "theo", "tren", "duoi",
    "giua", "sau", "truoc", "hay", "hoac", "ma", "thi", "de", "lam", "phai",
    "can", "ra", "vao", "len", "xuong", "nham", "nhieu", "hon", "cung", "rat",
    "nho", "giao", "trinh", "cau", "hoi", "dap", "dung", "nguyen", "van",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.replace("đ", "d").replace("Đ", "D").lower()
    s = re.sub(r"[^\w\s/-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_pdf_page_text(raw: str) -> str:
    # Remove leading standalone page number and normalize broken line wraps
    txt = re.sub(r"^\s*\d{1,3}\s+", "", raw)
    # Strip trailing bibliography footnotes starting with "1 Đảng Cộng sản..." or "1 Hồ Chí Minh..."
    txt = re.sub(r"\s+\d\s+(?:Đảng Cộng sản Việt Nam|Hồ Chí Minh Toàn tập|Văn kiện Đảng|Lê Duẩn|Trường Chinh|Phan Văn Trường):.*$", "", txt, flags=re.S)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def split_sentences(page_text: str) -> list[str]:
    # Split cleanly on sentence-ending punctuation followed by whitespace and uppercase/quote
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZĐÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴ“\"0-9])", page_text)
    return [p.strip() for p in parts if len(p.strip()) >= 30]


def load_textbook_sentences() -> list[dict[str, Any]]:
    if SCRATCH_PAGES.exists():
        pages = json.loads(SCRATCH_PAGES.read_text(encoding="utf-8"))
    else:
        from pypdf import PdfReader

        reader = PdfReader(str(PDF_PATH))
        pages = [{"page": i, "text": p.extract_text() or ""} for i, p in enumerate(reader.pages, 1)]

    sentences: list[dict[str, Any]] = []
    for p in pages:
        pg = p["page"]
        # Skip cover / TOC pages (1-4)
        if pg <= 4:
            continue
        cleaned = clean_pdf_page_text(p["text"])
        sents = split_sentences(cleaned)
        for s in sents:
            # Skip tiny headers or pure footnote lines
            if len(s) > 480:
                # Truncate super-long run-on block at nearest semicolon or period
                cut = s.find(";", 220)
                if cut != -1 and cut < 420:
                    s = s[: cut + 1]
                else:
                    s = s[:380].rsplit(" ", 1)[0] + "…"
            ns = norm(s)
            if len(ns) < 25:
                continue
            sentences.append(
                {
                    "page": pg,
                    "text": s,
                    "norm": ns,
                    "tokens": set(t for t in ns.split() if len(t) >= 2 and t not in STOPWORDS),
                }
            )
    return sentences


def find_best_citation(sentences: list[dict[str, Any]], query: str, min_score: float = 0.34) -> dict[str, Any] | None:
    nq = norm(query)
    q_tokens = [t for t in nq.split() if len(t) >= 2 and t not in STOPWORDS]
    q_tokens = list(dict.fromkeys(q_tokens))[:22]
    if not q_tokens:
        return None

    q_bigrams = [f"{q_tokens[i]} {q_tokens[i+1]}" for i in range(len(q_tokens) - 1)]
    years = [t for t in q_tokens if re.fullmatch(r"1[89]\d\d|20[012]\d", t)]

    best_score = 0.0
    best_sent: dict[str, Any] | None = None

    for s in sentences:
        stoks = s["tokens"]
        hits = sum(1 for t in q_tokens if t in stoks)
        if hits < 2:
            continue
        coverage = hits / min(len(q_tokens), 12)
        bg_hits = sum(1 for b in q_bigrams if b in s["norm"])
        year_bonus = 0.18 * sum(1 for y in years if y in s["norm"])
        score = coverage * 0.65 + min(bg_hits, 5) * 0.12 + year_bonus
        if score > best_score:
            best_score = score
            best_sent = s

    if best_sent is None or best_score < min_score:
        return None

    return {
        "page": best_sent["page"],
        "quote": best_sent["text"],
    }


def main() -> None:
    if not STUDY_DATA_PATH.exists():
        raise FileNotFoundError(STUDY_DATA_PATH)

    sentences = load_textbook_sentences()
    data = json.loads(STUDY_DATA_PATH.read_text(encoding="utf-8"))

    quiz_cited = 0
    for q in data["quizzes"]:
        ans = q["options"][q["correctIndex"]]
        cit = find_best_citation(sentences, f"{q['question']} {ans} {q['explanation']}", min_score=0.28)
        if cit:
            q["citation"] = cit
            quiz_cited += 1

    card_cited = 0
    for c in data["cards"]:
        cit = find_best_citation(sentences, c["sourceText"], min_score=0.38)
        if cit:
            c["citation"] = cit
            card_cited += 1

    data["meta"]["citedQuizzes"] = quiz_cited
    data["meta"]["citedCards"] = card_cited
    data["meta"]["textbookSource"] = "Giáo trình Lịch sử Đảng Cộng sản Việt Nam (222 trang)"

    out_json = json.dumps(data, ensure_ascii=False, indent=2)
    STUDY_DATA_PATH.write_text(out_json, encoding="utf-8")
    WEB_DATA_PATH.write_text(out_json, encoding="utf-8")

    print(
        f"Enriched verbatim citations from {len(sentences)} textbook sentences: "
        f"quizzes={quiz_cited}/{len(data['quizzes'])}, cards={card_cited}/{len(data['cards'])}."
    )


if __name__ == "__main__":
    main()
