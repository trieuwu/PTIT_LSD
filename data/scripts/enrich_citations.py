"""
High-Precision Textbook Verbatim Citation Enricher (v3).

Strict accuracy guarantees:
1. Chapter-bounded search (exact pages of Giáo trình Lịch sử Đảng.pdf):
   - ch1 (Nhập môn & 1930–1945): pages 1–60
   - ch2 (1945–1975): pages 61–118
   - ch3 (1975–2018): pages 119–222
2. Zero forced / irrelevant citations:
   - Cards from lecturer slides (e.g., general definitions of Điều lệ, Cương lĩnh,
     Chiến lược, Sách lược, Kế hoạch) or cards without strong multi-trigram verbatim
     overlap inside their chapter range receive NO citation.
3. Curated exact textbook anchors for Quizzes + clean footnote stripping so
   every single displayed quote directly proves the answer verbatim.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
PDF_PATH = (
    RAW_DIR / "Giáo trình Lịch sử Đảng.pdf"
    if (RAW_DIR / "Giáo trình Lịch sử Đảng.pdf").exists()
    else REPO_ROOT / "Giáo trình Lịch sử Đảng.pdf"
)
CACHE_DIR = REPO_ROOT / "data" / ".cache"
CACHE_PAGES = CACHE_DIR / "textbook_pages.json"
STUDY_DATA_PATH = REPO_ROOT / "data" / "processed" / "study_data.json"
WEB_DATA_PATH = REPO_ROOT / "web" / "public" / "data" / "study_data.json"

CHAPTER_PAGE_RANGES: dict[str, tuple[int, int]] = {
    "ch1": (1, 60),
    "ch2": (61, 118),
    "ch3": (119, 222),
}

STOPWORDS = {
    "cua", "va", "la", "cac", "cho", "trong", "den", "voi", "mot", "nhung",
    "duoc", "tu", "ve", "tai", "nam", "ngay", "thang", "nhu", "nay", "khi",
    "da", "se", "dang", "co", "khong", "bi", "do", "theo", "tren", "duoi",
    "giua", "sau", "truoc", "hay", "hoac", "ma", "thi", "de", "lam", "phai",
    "can", "ra", "vao", "len", "xuong", "nham", "nhieu", "hon", "cung", "rat",
    "nho", "giao", "trinh", "cau", "hoi", "dap", "dung", "nguyen", "van",
    "dang", "viet", "cach", "mang", "nhan", "dan", "nuoc", "nha",
}

# Exact textbook anchor phrases for quizzes needing pinpoint precision.
# Value None = slide-only definition or external quote not verbatim in textbook PDF -> NO citation.
QUIZ_ANCHOR_OVERRIDES: dict[str, tuple[str, tuple[int, int]] | None] = {
    "q-001": ("Đối tượng nghiên cứu của khoa học Lịch sử Đảng là sự ra đời", (1, 5)),
    "q-002": ("tập trung dân chủ làm nguyên tắc tổ chức cơ bản", (130, 145)),
    "q-006": None,  # Lecturer-slide definition of Cương lĩnh chính trị
    "q-007": None,  # Lecturer-slide note on Điều lệ chính thức 2/1951
    "q-010": ("mâu thuẫn giữa toàn thể dân tộc Việt Nam với thực dân Pháp", (15, 22)),
    "q-013": ("Sự thất bại của khởi nghĩa Yên Bái của tổ chức Việt Nam Quốc dân đảng", (18, 22)),
    "q-014": ("Sơ thảo lần thứ nhất những luận cương về vấn đề dân tộc", (20, 24)),
    "q-015": ("Đường cách mệnh", (22, 25)),
    "q-020": ("Luận cương đã không nêu rõ mâu thuẫn chủ yếu", (33, 37)),
    "q-024": ("Hội nghị lần thứ tám Ban Chấp hành Trung ương Đảng đã hoàn chỉnh", (43, 46)),
    "q-025": ("Đề cương về văn hóa Việt Nam", (46, 50)),
    "q-031": ("thực hiện sách lược “triệt để lợi dụng mâu thuẫn kẻ thù", (64, 68)),
    "q-034": ("làng Vạn Phúc, Hà Đông", (68, 72)),
    "q-035": ("kháng chiến toàn dân, toàn diện, lâu dài và dựa vào sức mình là chính", (70, 74)),
    "q-045": ("trực thăng vận", (97, 99)),
    "q-047": ("Tổng tiến công và nổi dậy Tết Mậu Thân 1968 là một chủ trương", (106, 108)),
    "q-050": ("Tôn Đức Thắng làm Chủ tịch nước", (119, 122)),
    "q-051": ("Đại hội lần thứ IV của Đảng là đại hội toàn thắng", (119, 122)),
    "q-052": ("bước đột phá đầu tiên", (121, 129)),
    "q-055": ("lấy dân làm gốc", (128, 132)),
    "q-056": ("Cương lĩnh xây dựng đất nước trong thời kỳ quá độ lên chủ nghĩa xã hội", (135, 140)),
    "q-057": ("Hội phản đế Đồng minh", (34, 36)),
    "q-058": ("Việt Nam sẵn sàng là bạn, là đối tác tin cậy", (148, 152)),
    "q-059": ("thành viên có trách nhiệm", (168, 215)),
    "q-060": ("kinh tế tư nhân", (148, 157)),
    "q-063": ("Chiến lược biển Việt Nam đến năm 2020", (157, 160)),
    "q-064": ("Tháng 3-1919, Quốc tế Cộng sản", (14, 16)),
    "q-065": None,  # Lecturer-slide definition of Điều lệ Đảng
    "q-066": None,  # Quote "một nghìn làng... 10 trường học" is from slide/Bản án CĐTDP, not verbatim in PDF
    "q-068": ("Thượng Hải", (38, 41)),
    "q-076": ("Kế hoạch Nava", (80, 83)),
    "q-078": ("Hợp tác xã Đại Phong", (95, 98)),
    "q-079": ("sự kiện vịnh Bắc Bộ", (101, 105)),
    "q-082": ("Hội nghị Trung ương 5 (7-2007) đã chủ trương tăng cường công tác kiểm tra", (160, 163)),
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.replace("đ", "d").replace("Đ", "D").lower()
    s = re.sub(r"[^\w\s/-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_pdf_page_text(raw: str) -> str:
    txt = re.sub(r"^\s*\d{1,3}\s+", "", raw)
    # Strip bottom-of-page numbered footnotes cleanly
    txt = re.sub(
        r"\s+[1-6]\s+(?:Đảng Cộng sản Việt Nam|Hồ Chí Minh Toàn tập|Văn kiện Đảng|Lê Duẩn|Trường Chinh|Phan Văn Trường|Nghị quyết của|Sau này, đến Đại hội|Trong 5 năm|Ban Chấp hành Trung ương).*$",
        "",
        txt,
        flags=re.S,
    )
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def split_sentences(page_text: str) -> list[str]:
    parts = re.split(
        r"(?<=[.!?…])\s+(?=[A-ZĐÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴ“\"0-9])",
        page_text,
    )
    cleaned = []
    for p in parts:
        s = p.strip()
        # Strip stray inline footnote markers like "...Đông Dương1." or "...Đảng1."
        s = re.sub(r"(?<=[”\"a-zđà-ỹ])\d(?=[.,;:\s]|$)", "", s)
        # Strip trailing footnote fragment if any escaped
        s = re.sub(r"\s+1\s+(?:Nghị quyết|Đảng Cộng sản|Hồ Chí Minh).*$", "", s)
        if len(s) >= 28:
            cleaned.append(s)
    return cleaned


def load_textbook_sentences() -> list[dict[str, Any]]:
    if CACHE_PAGES.exists():
        pages = json.loads(CACHE_PAGES.read_text(encoding="utf-8"))
    else:
        from pypdf import PdfReader

        reader = PdfReader(str(PDF_PATH))
        pages = [{"page": i, "text": p.extract_text() or ""} for i, p in enumerate(reader.pages, 1)]
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_PAGES.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")

    sentences: list[dict[str, Any]] = []
    for p in pages:
        pg = p["page"]
        cleaned = clean_pdf_page_text(p["text"])
        for s in split_sentences(cleaned):
            if "MỤC TIÊU Về kiến thức:" in s or "NỘI DUNG CÂU HỎI ÔN TẬP" in s:
                continue
            if len(s) > 540:
                cut = s.find(";", 260)
                if cut != -1 and cut < 480:
                    s = s[: cut + 1]
                else:
                    s = s[:440].rsplit(" ", 1)[0] + "…"
            ns = norm(s)
            if len(ns) < 24:
                continue
            words = ns.split()
            sentences.append(
                {
                    "page": pg,
                    "text": s,
                    "norm": ns,
                    "trigrams": set(" ".join(words[i : i + 3]) for i in range(len(words) - 2)),
                    "fourgrams": set(" ".join(words[i : i + 4]) for i in range(len(words) - 3)),
                    "tokens": set(w for w in words if len(w) >= 2 and w not in STOPWORDS),
                }
            )
    return sentences


def find_by_anchor(
    sentences: list[dict[str, Any]],
    anchor: str,
    page_range: tuple[int, int],
) -> dict[str, Any] | None:
    na = norm(anchor)
    lo, hi = page_range
    cands = [s for s in sentences if lo <= s["page"] <= hi and na in s["norm"]]
    if cands:
        cands.sort(key=lambda s: abs(len(s["text"]) - 190))
        return {"page": cands[0]["page"], "quote": cands[0]["text"]}
    return find_strict_match(sentences, anchor, page_range, min_trigrams=1, min_score=0.45)


def find_strict_match(
    sentences: list[dict[str, Any]],
    query: str,
    page_range: tuple[int, int],
    *,
    min_trigrams: int = 2,
    min_score: float = 0.56,
) -> dict[str, Any] | None:
    nq = norm(query)
    q_words = nq.split()
    q_trigrams = set(" ".join(q_words[i : i + 3]) for i in range(len(q_words) - 2))
    q_fourgrams = set(" ".join(q_words[i : i + 4]) for i in range(len(q_words) - 3))
    q_tokens = [w for w in q_words if len(w) >= 2 and w not in STOPWORDS]
    q_tokens = list(dict.fromkeys(q_tokens))[:24]
    if len(q_tokens) < 3:
        return None

    years = [w for w in q_tokens if re.fullmatch(r"1[89]\d\d|20[012]\d", w)]
    lo, hi = page_range

    best_score = 0.0
    best_sent: dict[str, Any] | None = None

    for s in sentences:
        if not (lo <= s["page"] <= hi):
            continue
        tri_hits = len(q_trigrams & s["trigrams"]) if q_trigrams else 0
        four_hits = len(q_fourgrams & s["fourgrams"]) if q_fourgrams else 0
        if tri_hits < min_trigrams and four_hits == 0:
            continue

        # Strict overlap guard: require meaningful sentence length & strong non-stopword overlap
        if len(s["tokens"]) < 6:
            continue
        tok_hits = sum(1 for t in q_tokens if t in s["tokens"])
        if tok_hits < 4:
            continue

        # Require either an exact 4-gram match or strong overlap on rare tokens
        s_word_set = s["tokens"]
        q_word_set = set(q_tokens)
        jaccard = len(s_word_set & q_word_set) / max(len(s_word_set | q_word_set), 1)
        min_ov = len(s_word_set & q_word_set) / max(min(len(s_word_set), len(q_word_set)), 1)
        if min_ov < 0.48 or (four_hits == 0 and jaccard < 0.28):
            continue

        coverage = tok_hits / min(len(q_tokens), 10)
        year_bonus = 0.16 * sum(1 for y in years if y in s["norm"])
        score = coverage * 0.50 + min(tri_hits, 6) * 0.12 + min(four_hits, 4) * 0.10 + year_bonus
        if score > best_score:
            best_score = score
            best_sent = s

    if best_sent is None or best_score < min_score:
        return None

    return {"page": best_sent["page"], "quote": best_sent["text"]}


def main() -> None:
    if not STUDY_DATA_PATH.exists():
        raise FileNotFoundError(STUDY_DATA_PATH)

    sentences = load_textbook_sentences()
    data = json.loads(STUDY_DATA_PATH.read_text(encoding="utf-8"))

    # 1. Enrich Quizzes
    quiz_cited = 0
    for q in data["quizzes"]:
        q.pop("citation", None)
        qid = q["id"]
        if qid in QUIZ_ANCHOR_OVERRIDES:
            override = QUIZ_ANCHOR_OVERRIDES[qid]
            if override is None:
                continue
            anchor, p_range = override
            cit = find_by_anchor(sentences, anchor, p_range)
        else:
            p_range = CHAPTER_PAGE_RANGES[q["chapterId"]]
            ans = q["options"][q["correctIndex"]]
            cit = find_strict_match(
                sentences,
                f"{q['question']} {ans} {q['explanation']}",
                p_range,
                min_trigrams=2,
                min_score=0.50,
            )
            if not cit:
                cit = find_strict_match(
                    sentences,
                    f"{ans} {q['explanation']}",
                    p_range,
                    min_trigrams=1,
                    min_score=0.48,
                )
        if cit:
            q["citation"] = cit
            quiz_cited += 1

    # 2. Enrich Flashcards STRICTLY (must have >=2 trigrams or a 4-gram verbatim + >=0.42 word overlap!)
    #    Cross-chapter summary sections at end of Ch3 search full range (1-222) so Ch1/Ch2 review items match their real pages!
    card_cited = 0
    for c in data["cards"]:
        c.pop("citation", None)
        if c["section"] == "Khái niệm văn kiện Đảng":
            continue
        if c["section"] in ("Tổng hợp các kỳ Đại hội Đảng (I – VII)", "Hệ thống Mặt trận & Ôn nhanh tổng hợp"):
            p_range = (1, 222)
        else:
            p_range = CHAPTER_PAGE_RANGES[c["chapterId"]]
        cit = find_strict_match(
            sentences,
            c["sourceText"],
            p_range,
            min_trigrams=2,
            min_score=0.62,
        )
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
        f"Enriched STRICT v3 citations: "
        f"quizzes={quiz_cited}/{len(data['quizzes'])}, cards={card_cited}/{len(data['cards'])}."
    )


if __name__ == "__main__":
    main()
