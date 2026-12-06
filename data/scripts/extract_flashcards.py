"""
ETL Pipeline v2: Extract, normalize, and enrich study datasets from LSĐ.docx.

Produces:
- data/processed/study_data.json (synced to web/public/data/study_data.json)
- data/processed/extraction_report.json

Includes:
1. Standardized & typo-cleaned flashcards covering 100% of LSĐ.docx content
   (applying user-approved factual corrections & deduplication).
2. High-precision 4-option multiple-choice quizzes with same-category distractors
   (Congresses, Conferences, Fronts, Dates, Documents, Leaders, Strategies, Concepts).
3. Crisp reflex Match Game pairs (by chapter + "Bộ Siêu Dễ Nhầm").
4. Visual Timeline (1858 -> 2011) & 5 Exam Comparison Matrices.
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
NS = {"w": W_NS}

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
SOURCE_DOCX = RAW_DIR / "LSĐ.docx" if (RAW_DIR / "LSĐ.docx").exists() else REPO_ROOT / "LSĐ.docx"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
WEB_PUBLIC_DATA = REPO_ROOT / "web" / "public" / "data"

CHAPTER_META = {
    "ch1": {
        "id": "ch1",
        "code": "Chương I",
        "shortTitle": "1930–1945",
        "title": "Nhập môn & Giành chính quyền (1930–1945)",
        "color": "#FF7AA2",
        "emoji": "🌱",
    },
    "ch2": {
        "id": "ch2",
        "code": "Chương II",
        "shortTitle": "1945–1975",
        "title": "Kháng chiến chống Pháp & Mỹ (1945–1975)",
        "color": "#FFB703",
        "emoji": "🔥",
    },
    "ch3": {
        "id": "ch3",
        "code": "Chương III",
        "shortTitle": "1975–nay",
        "title": "Xây dựng CNXH, Đổi mới & Các kỳ Đại hội",
        "color": "#4CC9F0",
        "emoji": "🚀",
    },
}


@dataclass
class Run:
    text: str
    highlight: str | None = None


@dataclass
class RawParagraph:
    index: int
    text: str
    runs: list[Run]


@dataclass
class Span:
    start: int
    end: int
    text: str
    kind: str = "yellow"


def is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


# ---------------------------------------------------------------------------
# 1. Text Normalization (fixing hand-typed typos while keeping highlight spans)
# ---------------------------------------------------------------------------

TYPO_REPLACEMENTS: list[tuple[str, str]] = [
    # Broken dates (space instead of / or -)
    (r"\(10 1930\)", "(10/1930)"),
    (r"\(12 1920\)", "(12/1920)"),
    (r"\b18-11 1930\b", "18/11/1930"),
    (r"\b23-9 1945\b", "23/9/1945"),
    (r"\b2-3 1946\b", "2/3/1946"),
    (r"\b1-10 1949\b", "1/10/1949"),
    (r"\b18-1 1950\b", "18/1/1950"),
    (r"\(2 1950\)", "(2/1950)"),
    (r"\bTháng 11 1953\b", "Tháng 11/1953"),
    (r"\b23-9 1969\b", "23/9/1969"),
    (r"\bngày16-8-1945\b", "ngày 16/8/1945"),
    (r"\b1919\s*-\s*1924\b", "1919–1929"),  # User-approved fix (A1)
    (r"\b7\s*-\s*1920\b", "7/1920"),
    (r"\b6-4\s*-1975\b", "6/4/1975"),
    (r"\btháng 2-\s*1930\b", "tháng 2/1930"),
    (r"\b1\s*-\s*2008\b", "1/2008"),
    # Clear hand-typing typos & abbreviations
    (r"\blịc sử\b", "lịch sử"),
    (r"\bsxpk\b", "sản xuất phong kiến"),
    (r"\blàm tay sau\b", "làm tay sai"),
    (r"\blong thương\b", "lòng thương"),
    (r"\bđọc lâp\b", "độc lập"),
    (r"\bđộng lựuc\b", "động lực"),
    (r"\bdường lối\b", "đường lối"),
    (r"\btiền tiền tư bản\b", "tiền tư bản"),
    (r"\bnhađanh\b", "nhanh"),
    (r"\bvùng rùng núi\b", "vùng rừng núi"),
    (r"\bnông thôn rùng núi\b", "nông thôn rừng núi"),
    (r"\bdấu tranh của ta\b", "đấu tranh của ta"),
    (r"\bở Pais\b", "ở Paris"),
    (r"\bxã hộiđa\b", "xã hội"),
    (r"\bđường lối đổi mới của Đản$", "đường lối đổi mới của Đảng"),
    (r"\bkhẳng định thắng lợi củ$", "khẳng định thắng lợi to lớn của nhân dân ta"),
    (r"^y 27 đến ngày 31-3-1982$", "Từ ngày 27 đến ngày 31/3/1982"),
    (r"\bHộii nghị\b", "Hội nghị"),
    (r"\bđồng chí Trường Chinh làm tbt\b", "đồng chí Trường Chinh làm Tổng Bí thư"),
    (r"\blàm TBT\b", "làm Tổng Bí thư"),
    (r"\blàm Tổng BT\b", "làm Tổng Bí thư"),
    (r"\blàm tbt\b", "làm Tổng Bí thư"),
    (r"\bVNam\b", "Việt Nam"),
    (r"\bMẶt trận\b", "Mặt trận"),
    (r"\bHÀ Nội\b", "Hà Nội"),
    (r"\bNGô Đình Diệm\b", "Ngô Đình Diệm"),
    (r"\btiến hình xâm lược\b", "tiến hành xâm lược"),
    (r"\bĐảng xã hội Phap\b", "Đảng Xã hội Pháp"),
    (r"\bhội nghị vecxay\b", "Hội nghị Vécxây"),
    (r"\bchủ nghĩa Mác-Lênin\b", "chủ nghĩa Mác–Lênin"),
    (r"\bchủ nghĩa Mác Lênin\b", "chủ nghĩa Mác–Lênin"),
    (r"\bhội nghi trung ương\b", "Hội nghị Trung ương"),
    (r"\bViệt Nam Dân Chủ Cộng hòa\b", "Việt Nam Dân chủ Cộng hòa"),
    (r"\bCộng hoà\b", "Cộng hòa"),
    (r"\bkhởi nghĩa vũ tranh\b", "khởi nghĩa vũ trang"),
    (r"\bnhiệm vụ nhiệm vụ\b", "nhiệm vụ"),
    (r"\bcủa của báo cáo\b", "của báo cáo"),
    (r"\bdân dân tộc\b", "dân tộc"),
    (r"\bhình các thức\b", "các hình thức"),
    (r"\bchỉ có vỏn vẹn 10 trường học$", "chỉ có vỏn vẹn 10 trường học”."),
    (r"đại biểu di dự", "đại biểu đi dự"),
    (r"Phải lấy nguồn nội lực của dân tộc, phát huy nguồn sức mạnh vật chất, tinh thần Phải lấy nguồn nội lực của dân tộc, phát huy nguồn sức mạnh vật chất, tinh thần",
     "Phải lấy nguồn nội lực của dân tộc, phát huy nguồn sức mạnh vật chất và tinh thần"),
    (r"cách mạng Việt Nam\.Báo cáo", "cách mạng Việt Nam. Báo cáo"),
    (r"sức mạnh của Mỹ”và", "sức mạnh của Mỹ” và"),
    (r"những bộ phần bị chèn ép", "một bộ phận bị chèn ép"),
    (r"một bộ phần bị chèn ép", "một bộ phận bị chèn ép"),
    (r"\bko\b", "không"),
    (r"\bđc\b", "được"),
    (r"\bpp\b", "phương pháp"),
    (r"\bPp\b", "Phương pháp"),
    (r"\bCM T8\b", "Cách mạng Tháng Tám"),
    (r"\bCMVN\b", "Cách mạng Việt Nam"),
    (r"\bCM T10\b", "Cách mạng Tháng Mười"),
    (r"\bNAQ\b", "Nguyễn Ái Quốc"),
    (r"\bHCM\b", "Hồ Chí Minh"),
    (r"\bQT Cộng sản\b", "Quốc tế Cộng sản"),
    (r"\bgiơ ne vơ\b", "Giơnevơ"),
    (r"\bGeneve\b", "Giơnevơ"),
    (r"\bcn đế quốc\b", "chủ nghĩa đế quốc"),
    (r"\bcnxh\b", "chủ nghĩa xã hội"),
    (r"\bMĩ\b", "Mỹ"),
]


def clean_prose(text: str) -> str:
    out = text
    for pattern, repl in TYPO_REPLACEMENTS:
        out = re.sub(pattern, repl, out)
    # Normalize spaces around punctuation
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"\s+([,.;:?!])", r"\1", out)
    out = re.sub(r"([,;])([^\s\"”\d])", r"\1 \2", out)
    return out.strip()


def clean_text_and_remap_spans(text: str, spans: list[Span]) -> tuple[str, list[Span]]:
    """Apply typo normalization while cleanly preserving highlight spans."""
    # Clean individual highlight texts and locate them inside cleaned full text
    cleaned_full = clean_prose(text)
    new_spans: list[Span] = []
    search_from = 0

    for sp in spans:
        cleaned_seg = clean_prose(sp.text).strip(" ,.;:=>“”\"'()")
        if len(cleaned_seg) < 2 or re.fullmatch(r"[\d.\s=>:-]+", cleaned_seg):
            continue
        pos = cleaned_full.find(cleaned_seg, search_from)
        if pos == -1:
            pos = cleaned_full.lower().find(cleaned_seg.lower(), search_from)
        if pos == -1:
            pos = cleaned_full.lower().find(cleaned_seg.lower())
        if pos == -1:
            continue
        end = pos + len(cleaned_seg)
        # Ensure whole word boundaries
        while pos > 0 and is_word_char(cleaned_full[pos - 1]) and is_word_char(cleaned_full[pos]):
            pos -= 1
        while end < len(cleaned_full) and is_word_char(cleaned_full[end - 1]) and is_word_char(cleaned_full[end]):
            end += 1
        if new_spans and pos < new_spans[-1].end:
            continue
        new_spans.append(Span(start=pos, end=end, text=cleaned_full[pos:end], kind=sp.kind))
        search_from = end

    return cleaned_full, new_spans


# ---------------------------------------------------------------------------
# 2. Read LSĐ.docx XML
# ---------------------------------------------------------------------------

def read_docx_paragraphs(docx_path: Path) -> list[RawParagraph]:
    with zipfile.ZipFile(docx_path) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))

    paragraphs: list[RawParagraph] = []
    idx = 0
    for p in root.findall(".//w:p", NS):
        runs: list[Run] = []
        for r in p.findall(".//w:r", NS):
            txt = "".join(t.text or "" for t in r.findall("w:t", NS))
            if not txt:
                continue
            rpr = r.find("w:rPr", NS)
            hl = None
            if rpr is not None:
                h_el = rpr.find("w:highlight", NS)
                if h_el is not None:
                    val = h_el.attrib.get(W + "val")
                    if val in ("yellow", "red"):
                        hl = val
            runs.append(Run(text=txt, highlight=hl))
        full = "".join(r.text for r in runs).strip()
        if not full:
            continue
        paragraphs.append(RawParagraph(index=idx, text=full, runs=runs))
        idx += 1
    return paragraphs


def extract_raw_spans(runs: list[Run], strip_prefix: str | None = None) -> tuple[str, list[Span]]:
    chars: list[str] = []
    tags: list[str | None] = []
    for r in runs:
        for ch in r.text:
            chars.append(ch)
            tags.append(r.highlight)

    raw_text = "".join(chars)
    start_trim = len(strip_prefix) if strip_prefix and raw_text.startswith(strip_prefix) else 0
    while start_trim < len(raw_text) and raw_text[start_trim].isspace():
        start_trim += 1
    end_trim = len(raw_text)
    while end_trim > start_trim and raw_text[end_trim - 1].isspace():
        end_trim -= 1

    chars = chars[start_trim:end_trim]
    tags = tags[start_trim:end_trim]

    norm_chars: list[str] = []
    norm_tags: list[str | None] = []
    prev_sp = False
    for ch, tg in zip(chars, tags):
        if ch in (" ", "\t", "\xa0"):
            if prev_sp:
                continue
            norm_chars.append(" ")
            norm_tags.append(tg)
            prev_sp = True
        else:
            norm_chars.append(ch)
            norm_tags.append(tg)
            prev_sp = False

    text = "".join(norm_chars)
    raw_spans: list[Span] = []
    i = 0
    n = len(text)
    while i < n:
        tg = norm_tags[i]
        if tg is None:
            i += 1
            continue
        j = i
        while j < n and norm_tags[j] == tg:
            j += 1
        raw_spans.append(Span(start=i, end=j, text=text[i:j], kind=tg))
        i = j

    merged: list[Span] = []
    for sp in raw_spans:
        if (
            merged
            and merged[-1].kind == sp.kind
            and sp.start - merged[-1].end <= 2
            and all(not is_word_char(c) for c in text[merged[-1].end : sp.start])
        ):
            merged[-1] = Span(merged[-1].start, sp.end, text[merged[-1].start : sp.end], sp.kind)
        else:
            merged.append(sp)

    cleaned: list[Span] = []
    for sp in merged:
        s, e = sp.start, sp.end
        while s < e and text[s] in " \t,.;:=>“”\"'()":
            s += 1
        while e > s and text[e - 1] in " \t,.;:=>“”\"'()":
            e -= 1
        if s >= e:
            continue
        while s > 0 and is_word_char(text[s - 1]) and is_word_char(text[s]):
            s -= 1
        while e < n and is_word_char(text[e - 1]) and is_word_char(text[e]):
            e += 1
        seg = text[s:e].strip()
        if not seg or re.fullmatch(r"[\d.\s=>:-]+", seg) or len(seg) < 2:
            continue
        if cleaned and s <= cleaned[-1].end:
            prev = cleaned[-1]
            if prev.kind == sp.kind:
                ne = max(prev.end, e)
                cleaned[-1] = Span(prev.start, ne, text[prev.start : ne], prev.kind)
                continue
            s = prev.end
            if s >= e:
                continue
            seg = text[s:e].strip()
        cleaned.append(Span(s, e, seg, sp.kind))

    return clean_text_and_remap_spans(text, cleaned)


def generate_front_prompt(text: str, section: str) -> tuple[str, str, str]:
    cleaned = re.sub(r"^\d+\.\s*", "", text).strip()

    if "=>" in cleaned:
        left, right = cleaned.split("=>", 1)
        left = left.strip(" :.-")
        right = right.strip(" :.-")
        if len(left) >= 4 and len(right) >= 2:
            left_cap = left[0].upper() + left[1:]
            return ("qa", f"{left_cap} — Nội dung / ý nghĩa là gì?", cleaned)

    colon_match = re.match(r"^([^:]{4,80}):\s*(.+)$", cleaned)
    if colon_match:
        left = colon_match.group(1).strip()
        right = colon_match.group(2).strip()
        if len(right) >= 4 and not left.startswith("“"):
            left_cap = left[0].upper() + left[1:]
            return ("qa", f"{left_cap}?", cleaned)

    date_prefix = re.match(
        r"^((?:Ngày|Từ ngày|Đêm|Sáng|Cuối|Đầu|Giữa|Tháng|Năm|Sau)\s+[^,;]{3,42})[,:]\s*(.+)$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if date_prefix:
        when = date_prefix.group(1).strip()
        return ("concept", f"Sự kiện gắn với mốc: {when}?", cleaned)

    entity_match = re.match(
        r"^((?:Đại hội|Hội nghị|Chiến thắng|Chiến dịch|Cương lĩnh|Luận cương|Chính cương|Nghị quyết|Chỉ thị|Lời kêu gọi|Hiệp định|Hiệp ước|Quốc hội|Mặt trận|Đảng Cộng sản|Cách mạng Tháng Tám)[^,.;:]{2,58})",
        cleaned,
        flags=re.IGNORECASE,
    )
    if entity_match:
        subject = entity_match.group(1).strip()
        if len(subject) < len(cleaned) - 8:
            return ("concept", f"Nội dung trọng tâm về: {subject}?", cleaned)

    short_hint = " ".join(cleaned.split()[:7])
    return ("concept", f"[{section}] Nhớ lại: “{short_hint}…”", cleaned)


# ---------------------------------------------------------------------------
# 3. Build Standardized Flashcards (with User-Approved Factual Corrections)
# ---------------------------------------------------------------------------

def build_flashcards(paragraphs: list[RawParagraph]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    covered: set[int] = set()

    current_chapter = "ch1"
    current_section = "Nhập môn Khoa học Lịch sử Đảng"

    cleaned_items: list[tuple[RawParagraph, str, list[Span]]] = []
    for p in paragraphs:
        strip_prefix = "Chương I" if p.index == 0 and p.text.startswith("Chương I1.") else None
        txt, spans = extract_raw_spans(p.runs, strip_prefix=strip_prefix)
        cleaned_items.append((p, txt, spans))

    # Apply user-approved paragraph-level corrections cleanly
    # 1. Paragraph 287: Fix misattributed ĐCS Đông Dương name change (Hội nghị TW 1 10/1930, NOT Đại hội I 3/1935)
    p287_txt = (
        "Tiến trình đổi tên Đảng: 2/1930 (thành lập) là Đảng Cộng sản Việt Nam → "
        "10/1930 (Hội nghị TW lần thứ nhất) đổi tên thành Đảng Cộng sản Đông Dương → "
        "2/1951 (Đại hội II) tách đảng, lấy tên Đảng Lao động Việt Nam → "
        "12/1976 (Đại hội IV) đổi lại thành Đảng Cộng sản Việt Nam."
    )
    cleaned_items[287] = (
        cleaned_items[287][0],
        p287_txt,
        [
            Span(p287_txt.index("Hội nghị TW lần thứ nhất"), p287_txt.index("Hội nghị TW lần thứ nhất") + len("Hội nghị TW lần thứ nhất"), "Hội nghị TW lần thứ nhất", "yellow"),
            Span(p287_txt.index("Đảng Cộng sản Đông Dương"), p287_txt.index("Đảng Cộng sản Đông Dương") + len("Đảng Cộng sản Đông Dương"), "Đảng Cộng sản Đông Dương", "yellow"),
            Span(p287_txt.index("Đảng Lao động Việt Nam"), p287_txt.index("Đảng Lao động Việt Nam") + len("Đảng Lao động Việt Nam"), "Đảng Lao động Việt Nam", "yellow"),
        ],
    )

    # 2. Paragraph 434: Fix Đại hội I (3/1935) summary -> phục hồi hệ thống tổ chức Đảng
    p434_txt = (
        "Đại hội I (3/1935, Ma Cao – Trung Quốc): Đánh dấu sự phục hồi hệ thống tổ chức của Đảng, "
        "bầu Lê Hồng Phong làm Tổng Bí thư (lúc này Đảng vẫn mang tên Đảng Cộng sản Đông Dương đã đổi từ Hội nghị TW 10/1930)."
    )
    cleaned_items[434] = (
        cleaned_items[434][0],
        p434_txt,
        [
            Span(p434_txt.index("phục hồi hệ thống tổ chức của Đảng"), p434_txt.index("phục hồi hệ thống tổ chức của Đảng") + len("phục hồi hệ thống tổ chức của Đảng"), "phục hồi hệ thống tổ chức của Đảng", "yellow"),
            Span(p434_txt.index("Lê Hồng Phong"), p434_txt.index("Lê Hồng Phong") + len("Lê Hồng Phong"), "Lê Hồng Phong", "yellow"),
        ],
    )

    # 3. Paragraph 504: Clarify Hội nghị TW 6 khóa IV (8/1979)
    p504_txt = "Hội nghị Trung ương 6 khóa IV (8/1979): bước đột phá thứ nhất trong quá trình tìm tòi đổi mới kinh tế của Đảng"
    cleaned_items[504] = (cleaned_items[504][0], p504_txt, [])

    # 4. Paragraph 513: Keep concise as approved (A4)
    p513_txt = "Nghị quyết 10 Bộ Chính trị khóa VI (4/1988 — Khoán 10): đổi mới quản lý kinh tế nông nghiệp"
    cleaned_items[513] = (cleaned_items[513][0], p513_txt, [])

    # 5. Paragraph 516: Keep concise & memorable (A5 - no heavy -NQ/TW codes)
    p516_txt = "Nghị quyết Chiến lược biển Việt Nam (Hội nghị TW 4 khóa X, 2007) => Nghị quyết số 09"
    cleaned_items[516] = (cleaned_items[516][0], p516_txt, [])

    # 6. Paragraph 517-518: Verified verbatim on p.161 of PTIT textbook PDF -> Hội nghị TW 6 khóa X (1/2008)
    p518_txt = "Hội nghị Trung ương 6 khóa X (1/2008) — Theo Giáo trình LSĐ tr.161"
    cleaned_items[518] = (cleaned_items[518][0], p518_txt, [])

    # Structural header indices + deduplicated misplaced indices (user-approved A3)
    # - 228: misplaced 1957 Ngo Dinh Diem line (already properly at 346)
    # - 481-484: duplicate Tan Trao 8/1945 lines in Ch3 (merged into Ch1's 192-195 below!)
    skip_structural = {
        218, 219, 321, 330, 333, 342, 356, 359, 362, 374, 416,
        110, 112, 121, 126, 128, 131, 152, 197, 69, 70, 73, 81, 98, 23,
        228,  # duplicate of 346 (approved A3)
        481, 482, 483, 484,  # merged into 192-193 in Ch1 (approved A3)
    }

    # Grouped list cards
    grouped_lists: dict[int, tuple[str, list[int]]] = {
        11: ("Chức năng của khoa học Lịch sử Đảng là gì?", [11, 12, 13, 14, 15]),
        17: ("Các nhiệm vụ của khoa học Lịch sử Đảng là gì?", [17, 18, 19, 20, 21]),
        48: ("Chính sách cai trị của thực dân Pháp tại Việt Nam (Chính trị, Kinh tế, Văn hóa)?", [48, 49, 50, 51, 52, 53, 54, 55]),
        65: ("Hai mâu thuẫn cơ bản trong xã hội Việt Nam thuộc địa nửa phong kiến là gì?", [65, 66, 67, 68]),
        199: ("Tại sao Cách mạng Tháng Tám là cuộc cách mạng giải phóng dân tộc điển hình?", [199, 200, 201, 202, 203, 204, 205]),
        206: ("Ý nghĩa lịch sử của Cách mạng Tháng Tám năm 1945?", [206, 207, 208, 209, 210]),
        211: ("Các bài học kinh nghiệm của Cách mạng Tháng Tám năm 1945?", [211, 212, 213, 214, 215, 216, 217]),
        # Grouped concise Đại hội economic milestones from end of file (user-approved A4)
        511: ("Tổng hợp nhanh trọng tâm kinh tế các kỳ Đại hội IV, V, khóa VI, IX, X?", [511, 512, 513, 514, 515]),
    }

    explicit_merges: dict[int, tuple[str | None, list[int]]] = {
        0: (None, [0, 1]),
        35: (None, [35, 36, 37]),
        57: (None, [57, 58, 59]),
        74: (None, [74, 75]),
        77: (None, [77, 78, 79, 80]),
        99: ("Các tổ chức cộng sản ra đời năm 1929 từ những tổ chức tiền thân nào?", [99, 100]),
        104: (None, [104, 105]),
        106: (None, [106, 107, 108, 109]),
        129: (None, [129, 130]),
        138: (None, [138, 139]),
        147: (None, [147, 148, 149]),
        155: (None, [155, 156]),
        157: (None, [157, 158, 159]),
        161: (None, [161, 162, 163]),
        167: (None, [167, 168]),
        169: (None, [169, 170]),
        171: (None, [171, 172, 173]),
        186: (None, [186, 187]),
        # Merge Tan Trao's 2 extra yellow details from 482 into Ch1's 192-193 (approved A3!)
        192: (None, [192, 193, 482]),
        194: (None, [194, 195]),
        231: (None, [231, 232, 233]),
        248: (None, [248, 249]),
        267: (None, [267, 268]),
        280: (None, [280, 281, 282]),
        283: (None, [283, 284, 285, 286]),
        295: (None, [295, 296]),
        298: (None, [298, 299]),
        308: (None, [308, 309]),
        311: (None, [311, 312]),
        315: (None, [315, 316]),
        317: (None, [317, 318]),
        319: (None, [319, 320]),
        353: (None, [353, 354]),
        375: (None, [375, 376, 377]),
        384: (None, [384, 385]),
        386: (None, [386, 387]),
        396: (None, [396, 397]),
        400: (None, [400, 401, 402]),
        404: (None, [404, 405]),
        413: (None, [413, 414, 415]),
        421: (None, [421, 422, 423]),
        425: (None, [425, 426, 427]),
        430: (None, [430, 431, 432, 433]),
        435: (None, [435, 436]),
        444: (None, [444, 445, 446]),
        452: (None, [452, 453, 454, 455]),
        457: (None, [457, 458, 459]),
        467: (None, [467, 468, 469]),
        474: (None, [474, 475]),
        494: (None, [494, 495]),
        498: ("Hội nghị toàn xứ Đảng bộ Nam Kỳ (25/10/1945) đã quyết định điều gì?", [498, 499]),
        500: ("Sách lược ngoại giao của Đảng và Chính phủ từ tháng 9/1945 đến trước tháng 3/1946 là gì?", [500, 501]),
        502: ("Một trong những nội dung của bản Hiệp định sơ bộ (6/3/1946) là gì?", [502, 503]),
        504: ("Ba bước đột phá trong quá trình tìm tòi đổi mới kinh tế của Đảng (1979–1986) là những hội nghị nào?", [504, 505, 506]),
        507: ('Đại hội lần thứ mấy của Đảng đưa ra mục tiêu đối ngoại: "Việt Nam là bạn, đối tác tin cậy và thành viên có trách nhiệm trong cộng đồng quốc tế..."?', [507, 508]),
        509: ('Đại hội Đảng nào đưa ra phương châm đối ngoại: "Việt Nam sẵn sàng là bạn, là đối tác tin cậy của các nước trong cộng đồng quốc tế..."?', [509, 510]),
        517: ('Nghị quyết "Tăng cường sự lãnh đạo của Đảng đối với công tác phòng, chống tham nhũng, lãng phí" được ban hành tại hội nghị nào?', [517, 518]),
    }

    consumed: set[int] = set()
    for grp in [v[1] for v in grouped_lists.values()] + [v[1] for v in explicit_merges.values()]:
        consumed.update(grp[1:])

    def combine_indices(indices: list[int]) -> tuple[str, list[Span], list[str]]:
        combined_text = ""
        combined_spans: list[Span] = []
        lines: list[str] = []
        for k, idx in enumerate(indices):
            _, txt, spans = cleaned_items[idx]
            # Avoid duplicate sentence when merging 193 + 482 (keep only the extra Khẩu hiệu & 3 nguyên tắc)
            if idx == 482 and 193 in indices:
                marker = "Khẩu hiệu đấu tranh"
                mpos = txt.find(marker)
                if mpos != -1:
                    sub_txt = txt[mpos:]
                    sub_spans = [
                        Span(s.start - mpos, s.end - mpos, s.text, s.kind)
                        for s in spans
                        if s.start >= mpos
                    ]
                    txt, spans = sub_txt, sub_spans

            lines.append(txt)
            if k == 0:
                offset = 0
                combined_text = txt
            elif indices in ([295, 296], [161, 162, 163]):
                sep = " "
                offset = len(combined_text) + 1
                combined_text += sep + txt
            else:
                sep = "\n"
                offset = len(combined_text) + 1
                combined_text += sep + txt

            for sp in spans:
                combined_spans.append(Span(sp.start + offset, sp.end + offset, sp.text, sp.kind))
        return combined_text, combined_spans, lines

    def push_card(
        *,
        chapter_id: str,
        section: str,
        card_type: str,
        front: str,
        back: str,
        source_text: str,
        spans: list[Span],
        source_indices: list[int],
        bullets: list[str] | None = None,
    ) -> None:
        num = len(cards) + 1
        cards.append(
            {
                "id": f"lsd-{num:03d}",
                "order": num,
                "chapterId": chapter_id,
                "chapterCode": CHAPTER_META[chapter_id]["code"],
                "section": section,
                "type": card_type,
                "front": front,
                "back": back,
                "sourceText": source_text,
                "bullets": bullets or [],
                "highlights": [
                    {"start": s.start, "end": s.end, "text": s.text, "kind": s.kind}
                    for s in spans
                ],
                "hasYellowHighlight": any(s.kind == "yellow" for s in spans),
                "sourceParagraphs": source_indices,
            }
        )
        covered.update(source_indices)

    for i, (_, txt, spans) in enumerate(cleaned_items):
        if i == 218:
            current_chapter = "ch2"
            current_section = "Tình hình sau Cách mạng Tháng Tám"
        elif i == 416:
            current_chapter = "ch3"
            current_section = "Đất nước thống nhất & Quá độ lên CNXH"

        if i in skip_structural:
            if i not in (218, 416, 112, 228, 481, 482, 483, 484):
                sec = re.sub(r"^\d+\.\s*", "", txt).rstrip(":.").strip()
                if sec:
                    current_section = sec
            covered.add(i)
            continue

        if i == 25:
            current_section = "Khái niệm văn kiện Đảng"
        elif i == 42:
            current_section = "Bối cảnh trước khi có Đảng"
        elif i == 257:
            current_section = "Toàn quốc kháng chiến chống Pháp (1946–1950)"
        elif i == 283:
            current_section = "Đại hội II & Điện Biên Phủ (1951–1954)"
        elif i == 357:
            current_section = "Đại hội III & Hai chiến lược (1960–1965)"
        elif i == 386:
            current_section = "Chống Mỹ & Đại thắng mùa Xuân 1975"
        elif i == 421:
            current_section = "Đại hội IV (1976) & Đại hội V (1982)"
        elif i == 434:
            current_section = "Tổng hợp các kỳ Đại hội Đảng (I – VII)"
        elif i == 467:
            current_section = "Đại hội VI (1986) & Đại hội VII (1991)"
        elif i == 488:
            current_section = "Hệ thống Mặt trận & Ôn nhanh tổng hợp"

        if i in consumed:
            continue

        if i in grouped_lists:
            q, idxs = grouped_lists[i]
            ctext, cspans, lines = combine_indices(idxs)
            body_bullets = lines[1:] if i != 511 else lines
            push_card(
                chapter_id=current_chapter,
                section=current_section,
                card_type="qa",
                front=q,
                back=ctext,
                source_text=ctext,
                spans=cspans,
                source_indices=idxs,
                bullets=body_bullets,
            )
            continue

        if i in explicit_merges:
            custom_q, idxs = explicit_merges[i]
            ctext, cspans, lines = combine_indices(idxs)
            if custom_q:
                if i in (498, 500, 502, 507, 509, 517):
                    ans = "\n".join(lines[1:]).lstrip("=> ").strip()
                    push_card(
                        chapter_id=current_chapter,
                        section=current_section,
                        card_type="qa",
                        front=custom_q,
                        back=ans,
                        source_text=ctext,
                        spans=cspans,
                        source_indices=idxs,
                    )
                else:
                    push_card(
                        chapter_id=current_chapter,
                        section=current_section,
                        card_type="qa",
                        front=custom_q,
                        back=ctext,
                        source_text=ctext,
                        spans=cspans,
                        source_indices=idxs,
                        bullets=lines,
                    )
            else:
                has_y = any(s.kind == "yellow" for s in cspans)
                y_ratio = sum(s.end - s.start for s in cspans if s.kind == "yellow") / max(len(ctext), 1)
                if has_y and y_ratio < 0.85:
                    push_card(
                        chapter_id=current_chapter,
                        section=current_section,
                        card_type="cloze",
                        front=ctext,
                        back=ctext,
                        source_text=ctext,
                        spans=cspans,
                        source_indices=idxs,
                    )
                else:
                    ctype, fr, bk = generate_front_prompt(ctext, current_section)
                    push_card(
                        chapter_id=current_chapter,
                        section=current_section,
                        card_type=ctype,
                        front=fr,
                        back=bk,
                        source_text=ctext,
                        spans=cspans,
                        source_indices=idxs,
                    )
            continue

        has_y = any(s.kind == "yellow" for s in spans)
        y_ratio = sum(s.end - s.start for s in spans if s.kind == "yellow") / max(len(txt), 1)
        if has_y and y_ratio < 0.85:
            push_card(
                chapter_id=current_chapter,
                section=current_section,
                card_type="cloze",
                front=txt,
                back=txt,
                source_text=txt,
                spans=spans,
                source_indices=[i],
            )
        else:
            ctype, fr, bk = generate_front_prompt(txt, current_section)
            push_card(
                chapter_id=current_chapter,
                section=current_section,
                card_type=ctype,
                front=fr,
                back=bk,
                source_text=txt,
                spans=spans,
                source_indices=[i],
            )

    # Add bonus card for Hội nghị TW 6 khóa X (1/2008) matching exact textbook pages 159, 161, 162
    tw6_text = (
        "Hội nghị Trung ương 6 khóa X (1/2008) — 3 chủ trương lớn trong Giáo trình LSĐ (tr.159, 161, 162):\n"
        "1. Tiếp tục hoàn thiện thể chế kinh tế thị trường định hướng XHCN (tr.159).\n"
        "2. Tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh phòng, chống tham nhũng, lãng phí (tr.161).\n"
        "3. Nâng cao năng lực lãnh đạo, sức chiến đấu của tổ chức cơ sở đảng và chất lượng đội ngũ cán bộ, đảng viên (tr.162)."
    )
    push_card(
        chapter_id="ch3",
        section="Hệ thống Mặt trận & Ôn nhanh tổng hợp",
        card_type="qa",
        front="Hội nghị Trung ương 6 khóa X (1/2008) trong Giáo trình LSĐ đề ra 3 chủ trương lớn nào?",
        back=tw6_text,
        source_text=tw6_text,
        spans=[],
        source_indices=[],
        bullets=[
            "Tiếp tục hoàn thiện thể chế kinh tế thị trường định hướng XHCN (tr.159).",
            "Tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh phòng, chống tham nhũng, lãng phí (tr.161).",
            "Nâng cao năng lực lãnh đạo, sức chiến đấu của tổ chức cơ sở đảng và chất lượng đội ngũ cán bộ, đảng viên (tr.162).",
        ],
    )

    missing = sorted(set(range(len(paragraphs))) - covered)
    report = {
        "totalNonEmptyParagraphs": len(paragraphs),
        "coveredParagraphs": len(covered),
        "missingParagraphIndices": missing,
        "coveragePercent": round(len(covered) / max(len(paragraphs), 1) * 100, 2),
        "totalCards": len(cards),
    }
    return cards, report


# ---------------------------------------------------------------------------
# 4. Curated High-Precision Quiz Bank (Same-Category Plausible Distractors!)
# ---------------------------------------------------------------------------

def deterministic_shuffle(options: list[str], seed_key: str) -> tuple[list[str], int]:
    """Shuffle options deterministically while tracking the correct index (originally 0)."""
    correct = options[0]
    rng = random.Random(int(hashlib.md5(seed_key.encode("utf-8")).hexdigest()[:8], 16))
    shuffled = list(options)
    rng.shuffle(shuffled)
    return shuffled, shuffled.index(correct)


def build_curated_quizzes() -> list[dict[str, Any]]:
    # Format: (chapterId, category, question, [correct, dist1, dist2, dist3], explanation)
    raw_items: list[tuple[str, str, str, list[str], str]] = [
        # --- CHƯƠNG I: NHẬP MÔN, THÀNH LẬP ĐẢNG & 1930-1945 ---
        ("ch1", "Nhập môn", "Đối tượng nghiên cứu cốt lõi của môn Lịch sử Đảng Cộng sản Việt Nam là gì?",
         ["Các sự kiện lịch sử Đảng, Cương lĩnh, đường lối và quá trình lãnh đạo thực tiễn của Đảng",
          "Lịch sử phát triển các hình thái kinh tế - xã hội thế giới",
          "Hệ thống pháp luật và tổ chức bộ máy hành chính nhà nước",
          "Lịch sử các cuộc chiến tranh quân sự từ thời phong kiến đến hiện đại"],
         "Lịch sử Đảng nghiên cứu các sự kiện lịch sử Đảng gắn liền với sự lãnh đạo của Đảng, có đối tượng nghiên cứu là Cương lĩnh, đường lối và quá trình chỉ đạo, tổ chức thực tiễn."),
        ("ch1", "Nhập môn", "Đảng Cộng sản Việt Nam lấy nguyên tắc nào làm nguyên tắc tổ chức cơ bản?",
         ["Nguyên tắc tập trung dân chủ",
          "Nguyên tắc hiệp thương dân chủ",
          "Nguyên tắc phân quyền độc lập",
          "Nguyên tắc đồng thuận tuyệt đối"],
         "Đảng lấy chủ nghĩa Mác–Lênin, tư tưởng Hồ Chí Minh làm nền tảng tư tưởng và lấy nguyên tắc tập trung dân chủ làm nguyên tắc tổ chức cơ bản."),
        ("ch1", "Nhập môn", "Hai chức năng cơ bản của khoa học Lịch sử Đảng là gì?",
         ["Chức năng nhận thức và chức năng giáo dục",
          "Chức năng dự báo và chức năng phê phán",
          "Chức năng tuyên truyền và chức năng kiểm tra",
          "Chức năng tổng kết và chức năng điều hành"],
         "Khoa học Lịch sử Đảng có 2 chức năng cơ bản là nhận thức và giáo dục (ngoài ra còn có chức năng dự báo và phê phán)."),
        ("ch1", "Nhập môn", "Năm 1942, trong tác phẩm nào Hồ Chí Minh đã dự báo: “Năm 1945 Việt Nam độc lập”?",
         ["Lịch sử nước ta",
          "Đường cách mệnh",
          "Bản án chế độ thực dân Pháp",
          "Nhật ký trong tù"],
         "Năm 1942, trong tác phẩm “Lịch sử nước ta”, Hồ Chí Minh đã dự báo chính xác: “Năm 1945 Việt Nam độc lập”."),
        ("ch1", "Nhập môn", "Hai phương pháp nghiên cứu cụ thể cơ bản của khoa học Lịch sử Đảng là gì?",
         ["Phương pháp lịch sử và phương pháp logic",
          "Phương pháp thống kê và phương pháp điều tra",
          "Phương pháp quy nạp và phương pháp diễn dịch",
          "Phương pháp thực nghiệm và phương pháp phân tích"],
         "Hai phương pháp cụ thể cơ bản là phương pháp lịch sử và phương pháp logic (ngoài ra có tổng kết thực tiễn gắn với nghiên cứu lý luận và phương pháp so sánh)."),
        ("ch1", "Văn kiện", "Văn bản nào có giá trị cao nhất trong các văn bản của Đảng Cộng sản?",
         ["Cương lĩnh chính trị",
          "Nghị quyết Đại hội",
          "Chỉ thị của Trung ương",
          "Chiến lược phát triển"],
         "Cương lĩnh chính trị là văn bản có giá trị cao nhất, trình bày mục tiêu, đường lối, nhiệm vụ và phương pháp cách mạng trong một giai đoạn nhất định (Đảng ta đã 5 lần ban hành)."),
        ("ch1", "Văn kiện", "Điều lệ Đảng chính thức đầu tiên của Đảng ta được thông qua vào thời gian nào?",
         ["Tháng 2/1951 (Đại hội II)",
          "Tháng 2/1930 (Hội nghị thành lập Đảng)",
          "Tháng 10/1930 (Hội nghị TW lần thứ nhất)",
          "Tháng 3/1935 (Đại hội I)"],
         "Năm 1930 mới là Điều lệ vắn tắt; Điều lệ chính thức được thông qua tháng 2/1951 tại Đại hội II."),
        ("ch1", "Mốc thời gian", "Thực dân Pháp nổ súng xâm lược Việt Nam lần đầu tiên vào ngày nào, ở đâu?",
         ["Ngày 1/9/1858 tại bán đảo Sơn Trà (Đà Nẵng)",
          "Ngày 6/6/1884 tại kinh thành Huế",
          "Ngày 23/9/1945 tại Sài Gòn – Chợ Lớn",
          "Ngày 19/12/1946 tại Hà Nội"],
         "Ngày 1/9/1858, Pháp nổ súng xâm lược Việt Nam tại bán đảo Sơn Trà (Đà Nẵng). Đến 6/6/1884, nhà Nguyễn ký Hiệp ước Patơnốt đầu hàng."),
        ("ch1", "Mốc thời gian", "Hai cuộc khai thác thuộc địa của thực dân Pháp ở Việt Nam diễn ra vào các giai đoạn nào?",
         ["Lần 1: 1897–1914; Lần 2: 1919–1929",
          "Lần 1: 1884–1896; Lần 2: 1914–1918",
          "Lần 1: 1897–1918; Lần 2: 1920–1930",
          "Lần 1: 1858–1884; Lần 2: 1897–1914"],
         "Pháp tiến hành khai thác thuộc địa lần 1 (1897–1914) và lần 2 (1919–1929), làm biến đổi sâu sắc cơ cấu giai cấp xã hội Việt Nam."),
        ("ch1", "Bối cảnh", "Mâu thuẫn chủ yếu nhất trong xã hội Việt Nam thuộc địa nửa phong kiến là gì?",
         ["Mâu thuẫn giữa toàn thể dân tộc Việt Nam với đế quốc Pháp xâm lược và tay sai",
          "Mâu thuẫn giữa giai cấp nông dân với giai cấp địa chủ phong kiến",
          "Mâu thuẫn giữa giai cấp công nhân với giai cấp tư sản dân tộc",
          "Mâu thuẫn giữa tiểu tư sản trí thức với triều đình nhà Nguyễn"],
         "Có 2 mâu thuẫn cơ bản, trong đó mâu thuẫn giữa toàn thể dân tộc Việt Nam với đế quốc Pháp xâm lược và tay sai là mâu thuẫn chủ yếu."),
        ("ch1", "Phong trào", "Trong phong trào Cần Vương (1885–1896), cuộc khởi nghĩa nào diễn ra lâu nhất và điển hình nhất?",
         ["Khởi nghĩa Hương Khê (Hà Tĩnh)",
          "Khởi nghĩa Ba Đình (Thanh Hóa)",
          "Khởi nghĩa Bãi Sậy (Hưng Yên)",
          "Khởi nghĩa nông dân Yên Thế (Bắc Giang)"],
         "Khởi nghĩa Hương Khê là cuộc khởi nghĩa diễn ra lâu nhất và điển hình nhất trong phong trào Cần Vương."),
        ("ch1", "Phong trào", "Phong trào Đông Du (Phan Bội Châu) và Phong trào Duy Tân (Phan Châu Trinh) có xu hướng lần lượt là gì?",
         ["Đông Du: bạo động dựa Nhật đuổi Pháp; Duy Tân: cải cách (khai dân trí, chấn dân khí, hậu dân sinh)",
          "Đông Du: cải cách ôn hòa; Duy Tân: vũ trang bạo động",
          "Đông Du: dựa Pháp cải cách; Duy Tân: dựa Nhật đuổi Pháp",
          "Cả hai đều theo khuynh hướng cách mạng vô sản"],
         "Phan Bội Châu chủ trương bạo động dựa Nhật đuổi Pháp (Đông Du); Phan Châu Trinh chủ trương cải cách nhưng lại dựa vào lòng thương của Pháp (Duy Tân)."),
        ("ch1", "Phong trào", "Khẩu hiệu “Không thành công cũng thành nhân” gắn liền với cuộc khởi nghĩa nào?",
         ["Khởi nghĩa Yên Bái (Việt Nam Quốc dân đảng – Nguyễn Thái Học)",
          "Khởi nghĩa Yên Thế (Hoàng Hoa Thám)",
          "Khởi nghĩa Bắc Sơn (1940)",
          "Khởi nghĩa Hương Khê (Phan Đình Phùng)"],
         "Việt Nam Quốc dân đảng (thành lập 12/1927) do Nguyễn Thái Học lãnh đạo phát động khởi nghĩa Yên Bái với khẩu hiệu “Không thành công cũng thành nhân”."),
        ("ch1", "Nguyễn Ái Quốc", "Sự kiện nào vào tháng 7/1920 đánh dấu bước ngoặt Nguyễn Ái Quốc tìm thấy con đường cứu nước đúng đắn?",
         ["Đọc Sơ thảo lần thứ nhất Luận cương về vấn đề dân tộc và thuộc địa của Lênin",
          "Gửi Bản yêu sách của nhân dân An Nam tới Hội nghị Vécxây",
          "Bỏ phiếu tán thành gia nhập Quốc tế Cộng sản tại Đại hội Tua",
          "Xuất bản tác phẩm Bản án chế độ thực dân Pháp"],
         "Tháng 7/1920, đọc Luận cương của Lênin giúp Nguyễn Ái Quốc tìm thấy con đường giải phóng dân tộc là cách mạng vô sản."),
        ("ch1", "Nguyễn Ái Quốc", "Tác phẩm nào của Nguyễn Ái Quốc xuất bản năm 1927 được coi là cuốn sách chính trị đầu tiên của cách mạng Việt Nam?",
         ["Đường cách mệnh",
          "Bản án chế độ thực dân Pháp",
          "Lịch sử nước ta",
          "Sơ thảo lịch sử phong trào cộng sản Đông Dương"],
         "Đường cách mệnh (1927) tập hợp các bài giảng của Nguyễn Ái Quốc tại Quảng Châu, là cuốn sách chính trị đầu tiên của cách mạng Việt Nam."),
        ("ch1", "Nguyễn Ái Quốc", "Tờ báo nào đánh dấu sự ra đời của báo chí cách mạng Việt Nam?",
         ["Báo Thanh niên (cơ quan ngôn luận của Hội Việt Nam Cách mạng Thanh niên)",
          "Báo Người cùng khổ (Le Paria)",
          "Báo Búa liềm",
          "Tạp chí Bônsơvích"],
         "Tháng 6/1925, Hội Việt Nam Cách mạng Thanh niên ra đời lấy Báo Thanh niên làm cơ quan ngôn luận — đánh dấu sự ra đời của báo chí cách mạng Việt Nam."),
        ("ch1", "Thành lập Đảng", "Cơ quan ngôn luận của Đông Dương Cộng sản Đảng (17/6/1929) và An Nam Cộng sản Đảng (11/1929) lần lượt là gì?",
         ["Báo Búa liềm và Tạp chí Bônsơvích",
          "Báo Thanh niên và Báo Người cùng khổ",
          "Báo Nhân dân và Tạp chí Cộng sản",
          "Báo Cứu quốc và Báo Việt Nam độc lập"],
         "Đông Dương Cộng sản Đảng (Bắc Kỳ, 6/1929) xuất bản báo Búa liềm; An Nam Cộng sản Đảng (Nam Kỳ, 11/1929) xuất bản Tạp chí Bônsơvích."),
        ("ch1", "Cương lĩnh 1930", "Trong Cương lĩnh chính trị đầu tiên (2/1930), nhiệm vụ nào được đặt lên hàng đầu?",
         ["Chống đế quốc, giành độc lập dân tộc là hàng đầu",
          "Chống phong kiến, chia ruộng đất cho dân cày là hàng đầu",
          "Đặt ngang hàng nhiệm vụ chống đế quốc và chống phong kiến",
          "Chỉ tập trung cải cách dân chủ, chưa đòi độc lập"],
         "Cương lĩnh 2/1930 xác định chống đế quốc và chống phong kiến là cơ bản, trong đó chống đế quốc giành độc lập là hàng đầu."),
        ("ch1", "Tên Đảng & Đại hội", "Quyết định đổi tên “Đảng Cộng sản Việt Nam” thành “Đảng Cộng sản Đông Dương” diễn ra tại đâu và khi nào?",
         ["Hội nghị BCH Trung ương lần thứ nhất (10/1930, Hương Cảng)",
          "Đại hội đại biểu toàn quốc lần thứ I (3/1935, Ma Cao)",
          "Hội nghị hợp nhất thành lập Đảng (2/1930, Cửu Long)",
          "Hội nghị Trung ương lần thứ 8 (5/1941, Pác Bó)"],
         "Đừng nhầm với Đại hội I! Chính Hội nghị TW lần thứ nhất (14–31/10/1930) đã đổi tên thành Đảng Cộng sản Đông Dương và bầu Trần Phú làm Tổng Bí thư đầu tiên."),
        ("ch1", "Cương lĩnh 1930", "Hạn chế nổi bật của Luận cương chính trị (10/1930) so với Cương lĩnh chính trị đầu tiên (2/1930) là gì?",
         ["Không đặt nhiệm vụ giải phóng dân tộc lên hàng đầu, nặng về đấu tranh giai cấp và chỉ giới hạn động lực ở công – nông",
          "Chưa xác định con đường bạo lực cách mạng",
          "Chưa khẳng định vai trò lãnh đạo của Đảng Cộng sản",
          "Chủ trương cải cách ôn hòa, dựa vào chính phủ Pháp"],
         "Luận cương 10/1930 chịu ảnh hưởng tư tưởng tả khuynh: đặt ngang hàng 2 nhiệm vụ, nặng về cách mạng ruộng đất và chưa có chiến lược liên minh dân tộc rộng rãi."),
        ("ch1", "Mặt trận", "Tổ chức mặt trận đầu tiên do Đảng thành lập (18/11/1930) có tên là gì?",
         ["Hội Phản đế Đồng minh",
          "Mặt trận Dân chủ Đông Dương",
          "Mặt trận Việt Minh",
          "Mặt trận Liên Việt"],
         "Ngày 18/11/1930, Thường vụ Trung ương Đảng ra chỉ thị thành lập Hội Phản đế Đồng minh — tổ chức mặt trận đầu tiên của cách mạng Việt Nam."),
        ("ch1", "Tên Đảng & Đại hội", "Đại hội đại biểu toàn quốc lần thứ I của Đảng (3/1935, Ma Cao) có ý nghĩa lịch sử gì và bầu ai làm Tổng Bí thư?",
         ["Đánh dấu sự phục hồi hệ thống tổ chức của Đảng; bầu Lê Hồng Phong làm Tổng Bí thư",
          "Đổi tên Đảng thành Đảng Cộng sản Đông Dương; bầu Trần Phú làm Tổng Bí thư",
          "Tách thành 3 Đảng ở Đông Dương; bầu Trường Chinh làm Tổng Bí thư",
          "Phát động Tổng khởi nghĩa Tháng Tám; bầu Nguyễn Văn Cừ làm Tổng Bí thư"],
         "Đại hội I (3/1935, Ma Cao) đánh dấu sự phục hồi hệ thống tổ chức của Đảng và bầu Lê Hồng Phong làm Tổng Bí thư."),
        ("ch1", "1936–1939", "Cuốn sách “Tự chỉ trích” (1939) thẳng thắn chỉ rõ sai lầm, khuyết điểm trong lãnh đạo của Đảng là của Tổng Bí thư nào?",
         ["Nguyễn Văn Cừ",
          "Hà Huy Tập",
          "Trần Phú",
          "Lê Hồng Phong"],
         "Năm 1939, Tổng Bí thư Nguyễn Văn Cừ xuất bản cuốn “Tự chỉ trích”. (Còn Hà Huy Tập viết “Sơ thảo lịch sử phong trào cộng sản Đông Dương” 1933 và “Tờrốtxky và phản cách mạng” 1937.)"),
        ("ch1", "1939–1945", "Hội nghị Trung ương nào (5/1941) do Nguyễn Ái Quốc chủ trì quyết định đặt giải phóng dân tộc lên hàng đầu và lập Mặt trận Việt Minh?",
         ["Hội nghị Trung ương lần thứ 8 (5/1941)",
          "Hội nghị Trung ương lần thứ 6 (11/1939 tại Bà Điểm)",
          "Hội nghị Trung ương lần thứ 7 (11/1940)",
          "Hội nghị Trung ương tại Thượng Hải (7/1936)"],
         "Hội nghị TW 8 (5/1941) do Nguyễn Ái Quốc chủ trì xác định dứt khoát nhiệm vụ giải phóng dân tộc, lập Mặt trận Việt Minh và bầu Trường Chinh làm Tổng Bí thư."),
        ("ch1", "1939–1945", "Bản “Đề cương về văn hóa Việt Nam” (1943) nêu ra 3 nguyên tắc xây dựng nền văn hóa mới là gì?",
         ["Dân tộc – Khoa học – Đại chúng",
          "Độc lập – Tự do – Hạnh phúc",
          "Tập trung – Thống nhất – Kịp thời",
          "Toàn dân – Toàn diện – Lâu dài"],
         "Đề cương văn hóa Việt Nam (1943) xác định 3 nguyên tắc: dân tộc, khoa học và đại chúng."),
        ("ch1", "1939–1945", "Chỉ thị nào của Hồ Chí Minh được đánh giá “có giá trị như một cương lĩnh quân sự tóm tắt của Đảng”?",
         ["Chỉ thị thành lập Đội Việt Nam Tuyên truyền Giải phóng quân (12/1944)",
          "Chỉ thị Nhật – Pháp bắn nhau và hành động của chúng ta (12/3/1945)",
          "Chỉ thị Toàn dân kháng chiến (12/12/1946)",
          "Chỉ thị Kháng chiến kiến quốc (25/11/1945)"],
         "Chỉ thị thành lập Đội Việt Nam Tuyên truyền Giải phóng quân (đội ra đời 22/12/1944 tại Cao Bằng do Võ Nguyên Giáp tổ chức) có giá trị như một cương lĩnh quân sự tóm tắt."),
        ("ch1", "1939–1945", "Sau khi Nhật đảo chính Pháp (9/3/1945), Chỉ thị “Nhật – Pháp bắn nhau và hành động của chúng ta” (12/3/1945) xác định kẻ thù duy nhất trước mắt là ai?",
         ["Phát xít Nhật",
          "Cả phát xít Nhật và thực dân Pháp",
          "Thực dân Pháp và quân Tưởng",
          "Quân Đồng minh sắp vào Đông Dương"],
         "Chỉ thị 12/3/1945 thay khẩu hiệu “đánh đuổi phát xít Nhật–Pháp” bằng “đánh đuổi phát xít Nhật”."),
        ("ch1", "Cách mạng Tháng Tám", "Hội nghị toàn quốc của Đảng tại Tân Trào (14–15/8/1945) xác định 3 nguyên tắc chỉ đạo Tổng khởi nghĩa là gì?",
         ["Tập trung – Thống nhất – Kịp thời",
          "Đánh chắc – Tiến chắc – Đánh chắc thắng",
          "Tự nguyện – Cùng có lợi – Quản lý dân chủ",
          "Dân tộc – Khoa học – Đại chúng"],
         "Hội nghị toàn quốc Tân Trào xác định 3 nguyên tắc chỉ đạo khởi nghĩa là: tập trung, thống nhất và kịp thời."),

        # --- CHƯƠNG II: KHÁNG CHIẾN CHỐNG PHÁP & CHỐNG MỸ (1945–1975) ---
        ("ch2", "1945–1946", "Phiên họp đầu tiên của Chính phủ lâm thời (3/9/1945) xác định 3 nhiệm vụ cấp bách trước mắt là gì?",
         ["Diệt giặc đói, diệt giặc dốt và diệt giặc ngoại xâm",
          "Cải cách ruộng đất, công nghiệp hóa và hợp tác hóa",
          "Kháng chiến toàn dân, toàn diện và lâu dài",
          "Chỉnh Đảng, chỉnh quân và cải cách tài chính"],
         "Ngày 3/9/1945, Hồ Chí Minh chủ trì phiên họp đầu tiên xác định 3 nhiệm vụ: diệt giặc đói, diệt giặc dốt, diệt giặc ngoại xâm."),
        ("ch2", "1945–1946", "Chỉ thị “Kháng chiến kiến quốc” (25/11/1945) xác định kẻ thù chính của ta lúc này là ai?",
         ["Thực dân Pháp xâm lược",
          "Quân đội Tưởng Giới Thạch",
          "Phát xít Nhật chưa rút quân",
          "Đế quốc Mỹ can thiệp"],
         "Chỉ thị Kháng chiến kiến quốc (25/11/1945) nêu rõ kẻ thù chính là thực dân Pháp xâm lược, khẩu hiệu “Dân tộc trên hết, Tổ quốc trên hết”."),
        ("ch2", "1945–1946", "Sách lược ngoại giao của Đảng và Chính phủ từ tháng 9/1945 đến trước tháng 3/1946 là gì?",
         ["Hòa hoãn với quân Tưởng ở miền Bắc để tập trung đánh Pháp ở miền Nam",
          "Hòa hoãn với Pháp để đuổi quân Tưởng về nước",
          "Đánh cả Pháp và Tưởng cùng một lúc",
          "Ký Hiệp định sơ bộ ngay sau ngày 2/9/1945"],
         "Từ 9/1945 đến trước 3/1946: “Hoa–Việt thân thiện” (hòa hoãn có nguyên tắc với Tưởng để đánh Pháp ở Nam Bộ). Từ 3/1946 mới chuyển sang “Hòa để tiến” với Pháp để đuổi 20 vạn quân Tưởng."),
        ("ch2", "1945–1946", "Bản Hiến pháp đầu tiên của nước Việt Nam Dân chủ Cộng hòa được Quốc hội thông qua vào ngày nào?",
         ["Ngày 9/11/1946 (kỳ họp thứ 2 Quốc hội khóa I)",
          "Ngày 6/1/1946 (ngày Tổng tuyển cử)",
          "Ngày 2/3/1946 (kỳ họp thứ 1 Quốc hội khóa I)",
          "Ngày 19/12/1946 (ngày Toàn quốc kháng chiến)"],
         "6/1/1946: Tổng tuyển cử; 2/3/1946: Quốc hội khóa I họp phiên đầu tiên; 9/11/1946: thông qua Hiến pháp năm 1946."),
        ("ch2", "1945–1946", "Theo Hiệp định Sơ bộ (6/3/1946), ta đồng ý để bao nhiêu quân Pháp ra miền Bắc thay quân Tưởng và rút dần trong bao lâu?",
         ["15.000 quân Pháp, rút dần trong thời hạn 5 năm",
          "20.000 quân Pháp, rút dần trong thời hạn 3 năm",
          "10.000 quân Pháp, rút dần trong thời hạn 2 năm",
          "50.000 quân Pháp, rút dần trong thời hạn 10 năm"],
         "Việt Nam đồng ý để 15.000 quân Pháp ra Bắc thay 20 vạn quân Tưởng và phải rút dần hết trong thời hạn 5 năm."),
        ("ch2", "Chống Pháp", "Hội nghị Ban Thường vụ TW Đảng mở rộng (18/12/1946) quyết định phát động Toàn quốc kháng chiến họp tại đâu?",
         ["Làng Vạn Phúc (Hà Đông)",
          "Tân Trào (Tuyên Quang)",
          "Chiêm Hóa (Tuyên Quang)",
          "Bà Điểm (Gia Định)"],
         "Ngày 18/12/1946, Hội nghị họp tại làng Vạn Phúc (Hà Đông); tối 19/12/1946 (20h03), pháo đài Láng bắn loạt đại bác đầu tiên mở màn Toàn quốc kháng chiến."),
        ("ch2", "Chống Pháp", "Đường lối kháng chiến chống thực dân Pháp của Đảng gồm 4 phương châm cốt lõi nào?",
         ["Toàn dân, toàn diện, lâu dài và dựa vào sức mình là chính",
          "Tập trung, thống nhất, kịp thời và thần tốc",
          "Đánh nhanh, thắng nhanh, dựa vào viện trợ quốc tế",
          "Đấu tranh chính trị là chủ yếu, kết hợp ngoại giao"],
         "Đường lối kháng chiến chống Pháp: dựa trên sức mạnh toàn dân, kháng chiến toàn dân, toàn diện, lâu dài và dựa vào sức mình là chính."),
        ("ch2", "Chống Pháp", "Chiến dịch quân sự lớn, quan trọng đầu tiên do quân ta chủ động mở (1950), đích thân Chủ tịch Hồ Chí Minh đi thị sát chỉ đạo là chiến dịch nào?",
         ["Chiến dịch Biên giới Thu Đông 1950",
          "Chiến dịch Việt Bắc Thu Đông 1947",
          "Chiến dịch Hòa Bình (12/1951)",
          "Chiến dịch Điện Biên Phủ (1954)"],
         "Chiến dịch Biên giới Thu Đông 1950 (16/9–17/10/1950) là chiến dịch tiến công lớn đầu tiên do ta chủ động mở, kết thúc thời kỳ chiến đấu trong vòng vây."),
        ("ch2", "Tên Đảng & Đại hội", "Đại hội đại biểu toàn quốc lần thứ II (2/1951 tại Chiêm Hóa, Tuyên Quang) được mệnh danh là gì và đổi tên Đảng thành gì?",
         ["“Đại hội kháng chiến kiến quốc” — lấy tên Đảng Lao động Việt Nam",
          "“Đại hội toàn thắng” — lấy tên Đảng Cộng sản Việt Nam",
          "“Đại hội đổi mới” — giữ tên Đảng Cộng sản Đông Dương",
          "“Đại hội xây dựng CNXH ở miền Bắc” — lấy tên Đảng Lao động Việt Nam"],
         "Đại hội II (11–19/2/1951) là “Đại hội kháng chiến kiến quốc”, tách 3 Đảng Đông Dương, ở Việt Nam lấy tên Đảng Lao động Việt Nam, bầu Hồ Chí Minh làm Chủ tịch Đảng và Trường Chinh làm Tổng Bí thư."),
        ("ch2", "Chống Pháp", "Chính cương Đảng Lao động Việt Nam (2/1951) xác định xã hội Việt Nam lúc này có 3 tính chất nào?",
         ["Dân chủ nhân dân, một phần thuộc địa và nửa phong kiến",
          "Thuộc địa nửa phong kiến hoàn toàn",
          "Xã hội chủ nghĩa và tư bản chủ nghĩa",
          "Phong kiến độc lập và dân chủ tư sản"],
         "Chính cương 2/1951 xác định xã hội Việt Nam có 3 tính chất: “dân chủ nhân dân, một phần thuộc địa và nửa phong kiến”."),
        ("ch2", "Chống Pháp", "Bộ Chính trị họp quyết định mở Chiến dịch Điện Biên Phủ vào ngày nào và theo phương châm nào?",
         ["Ngày 6/12/1953 — phương châm “đánh chắc, tiến chắc”, “đánh chắc thắng”",
          "Ngày 13/3/1954 — phương châm “đánh nhanh, thắng nhanh”",
          "Ngày 7/5/1954 — phương châm “thần tốc, táo bạo”",
          "Ngày 15/10/1947 — phương châm “phá tan cuộc tấn công mùa đông”"],
         "Ngày 6/12/1953, Bộ Chính trị quyết định mở Chiến dịch Điện Biên Phủ, giao Đại tướng Võ Nguyên Giáp làm Tư lệnh; ngày 13/3/1954 nổ súng mở màn theo phương châm “đánh chắc, tiến chắc”."),
        ("ch2", "Chống Pháp", "Tại Hội nghị Giơnevơ (21/7/1954), thái độ của đại biểu Mỹ đối với Bản Tuyên bố cuối cùng như thế nào?",
         ["Không ký vào Bản Tuyên bố cuối cùng nhưng tuyên bố cam kết tôn trọng Hiệp định",
          "Ký trực tiếp cùng Pháp và Việt Nam Dân chủ Cộng hòa",
          "Tuyên bố rút toàn bộ cố vấn khỏi Đông Dương ngay lập tức",
          "Công nhận chính phủ Hồ Chí Minh trên cả hai miền"],
         "Đại biểu Mỹ không ký nhưng tuyên bố cam kết tôn trọng; đồng thời ép Pháp đưa Ngô Đình Diệm về làm Thủ tướng dựng chính quyền thân Mỹ."),
        ("ch2", "1954–1960", "Hội nghị Trung ương nào (1/1959) ra nghị quyết chuyển cách mạng miền Nam sang sử dụng bạo lực cách mạng kết hợp chính trị với vũ trang?",
         ["Hội nghị Trung ương lần thứ 15 (1/1959)",
          "Hội nghị Trung ương lần thứ 10 (9/1956)",
          "Hội nghị Trung ương lần thứ 14 (11/1958)",
          "Hội nghị Trung ương lần thứ 16 (4/1959)"],
         "Hội nghị TW 15 (1/1959) ra nghị quyết về cách mạng miền Nam: dùng bạo lực cách mạng với 2 lực lượng chính trị và vũ trang -> dẫn tới phong trào Đồng khởi (17/1/1960 ở Bến Tre)."),
        ("ch2", "1954–1960", "Đường vận tải Hồ Chí Minh trên bộ (đường 559) và trên biển (đường 759) lần lượt hình thành vào ngày nào?",
         ["Trên bộ: 19/5/1959; Trên biển: 23/10/1961",
          "Trên bộ: 23/10/1961; Trên biển: 19/5/1959",
          "Trên bộ: 17/1/1960; Trên biển: 20/12/1960",
          "Trên bộ: 2/9/1955; Trên biển: 15/2/1961"],
         "Đường 559 (trên bộ) mở ngày 19/5/1959; Đường 759 (trên biển) mở ngày 23/10/1961."),
        ("ch2", "1954–1960", "Mặt trận Dân tộc giải phóng miền Nam Việt Nam thành lập ngày 20/12/1960 do ai làm Chủ tịch?",
         ["Luật sư Nguyễn Hữu Thọ",
          "Kiến trúc sư Huỳnh Tấn Phát",
          "Đồng chí Nguyễn Thị Định",
          "Đồng chí Nguyễn Văn Linh"],
         "Ngày 20/12/1960, Mặt trận Dân tộc giải phóng miền Nam Việt Nam thành lập tại Tân Lập (Tây Ninh) do Luật sư Nguyễn Hữu Thọ làm Chủ tịch. (Huỳnh Tấn Phát là Chủ tịch Chính phủ CMLT năm 1969.)"),
        ("ch2", "Tên Đảng & Đại hội", "Đại hội đại biểu toàn quốc lần thứ III (9/1960 tại Hà Nội) xác định vai trò của cách mạng hai miền như thế nào?",
         ["Miền Bắc giữ vai trò quyết định nhất đối với toàn bộ CMVN; miền Nam giữ vai trò quyết định trực tiếp đối với sự nghiệp giải phóng miền Nam",
          "Miền Nam giữ vai trò quyết định nhất đối với toàn bộ CMVN; miền Bắc chỉ làm hậu phương phụ trợ",
          "Cả hai miền đều tiến hành cách mạng xã hội chủ nghĩa song song",
          "Tạm gác xây dựng CNXH ở miền Bắc để tập trung 100% quân sự ở miền Nam"],
         "Đại hội III (9/1960): Miền Bắc = quyết định nhất với toàn bộ CMVN; Miền Nam = quyết định trực tiếp với sự nghiệp giải phóng miền Nam."),
        ("ch2", "Chống Mỹ", "Công thức và chiến thuật quân sự của Mỹ trong chiến lược “Chiến tranh đặc biệt” (1961–1965) là gì?",
         ["Cố vấn, vũ khí Mỹ + quân chủ lực VNCH; chiến thuật “trực thăng vận”, “thiết xa vận”; quốc sách “ấp chiến lược”",
          "Quân chiến đấu Mỹ trực tiếp tham chiến làm chủ yếu; quân Sài Gòn hỗ trợ bình định",
          "“Dùng người Việt Nam đánh người Việt Nam” theo Học thuyết Níchxơn",
          "Dùng không quân B52 đánh phá 12 ngày đêm ở miền Bắc"],
         "Chiến tranh đặc biệt = cố vấn + vũ khí Mỹ + quân đội Sài Gòn, áp dụng “trực thăng vận”, “thiết xa vận”, lập 17.000 ấp chiến lược."),
        ("ch2", "Chống Mỹ", "Phương châm đấu tranh linh hoạt của ta theo 3 vùng chiến lược (rừng núi, đồng bằng, đô thị) ở miền Nam là gì?",
         ["Rừng núi: vũ trang là chủ yếu; Đồng bằng: kết hợp vũ trang + chính trị; Đô thị: chính trị là chủ yếu",
          "Rừng núi: chính trị là chủ yếu; Đô thị: vũ trang là chủ yếu",
          "Cả 3 vùng đều lấy đấu tranh vũ trang là duy nhất",
          "Cả 3 vùng đều lấy đấu tranh chính trị là chủ yếu"],
         "Rừng núi -> vũ trang chủ yếu; Nông thôn đồng bằng -> kết hợp vũ trang & chính trị; Đô thị -> chính trị chủ yếu."),
        ("ch2", "Chống Mỹ", "Thắng lợi nào năm 1968 làm phá sản chiến lược “Chiến tranh cục bộ”, buộc Mỹ phải ngồi vào bàn đàm phán Paris (13/5/1968)?",
         ["Cuộc Tổng tiến công và nổi dậy Tết Mậu Thân 1968",
          "Chiến thắng Ấp Bắc (2/1/1963)",
          "Trận “Điện Biên Phủ trên không” (12/1972)",
          "Chiến dịch Tây Nguyên (3/1975)"],
         "Tổng tiến công và nổi dậy Tết Mậu Thân 1968 giáng đòn vào ý chí xâm lược của Mỹ, làm phá sản “Chiến tranh cục bộ”, buộc Mỹ đàm phán ở Paris."),
        ("ch2", "Chống Mỹ", "“Học thuyết Níchxơn” (1969) gắn liền với chiến lược chiến tranh nào của Mỹ ở miền Nam?",
         ["“Việt Nam hóa chiến tranh” (dùng người Việt Nam đánh người Việt Nam)",
          "“Chiến tranh đặc biệt”",
          "“Chiến tranh cục bộ”",
          "“Chiến tranh đơn phương”"],
         "Từ 1969, Tổng thống Níchxơn đề ra Học thuyết Níchxơn (3 trụ cột: cùng chia sẻ, sức mạnh của Mỹ, sẵn sàng thương lượng) và thực hiện “Việt Nam hóa chiến tranh”."),
        ("ch2", "Chống Mỹ", "Cuộc Tổng tiến công và nổi dậy mùa Xuân 1975 diễn ra trong bao nhiêu ngày đêm và bắt đầu bằng chiến dịch nào?",
         ["55 ngày đêm (10/3 – 30/4/1975), mở màn bằng Chiến dịch Tây Nguyên",
          "56 ngày đêm, mở màn bằng Chiến dịch Hồ Chí Minh",
          "30 ngày đêm, mở màn bằng Chiến dịch Huế – Đà Nẵng",
          "12 ngày đêm, mở màn bằng trận Điện Biên Phủ trên không"],
         "Tổng tiến công mùa Xuân 1975 kéo dài 55 ngày đêm (10/3–30/4/1975), bắt đầu bằng Chiến dịch Tây Nguyên và kết thúc bằng Chiến dịch Hồ Chí Minh (26–30/4/1975)."),

        # --- CHƯƠNG III: SAU 1975, ĐỔI MỚI & TỔNG HỢP CÁC ĐẠI HỘI ---
        ("ch3", "Thống nhất 1976", "Kỳ họp thứ nhất Quốc hội nước Việt Nam thống nhất (24/6–3/7/1976) quyết định đổi tên nước và bầu ai làm Chủ tịch nước?",
         ["Nước Cộng hòa Xã hội chủ nghĩa Việt Nam; bầu Tôn Đức Thắng làm Chủ tịch nước",
          "Nước Việt Nam Dân chủ Cộng hòa; bầu Trường Chinh làm Chủ tịch nước",
          "Nước Cộng hòa Xã hội chủ nghĩa Việt Nam; bầu Phạm Văn Đồng làm Chủ tịch nước",
          "Nước Cộng hòa Xã hội chủ nghĩa Việt Nam; bầu Lê Duẩn làm Chủ tịch nước"],
         "Quốc hội 1976 bầu Tôn Đức Thắng làm Chủ tịch nước, Trường Chinh làm Chủ tịch Quốc hội, Phạm Văn Đồng làm Thủ tướng Chính phủ."),
        ("ch3", "Tên Đảng & Đại hội", "Đại hội đại biểu toàn quốc lần thứ IV (12/1976) được gọi là gì và quyết định đổi tên Đảng như thế nào?",
         ["“Đại hội toàn thắng” — đổi tên Đảng Lao động Việt Nam thành Đảng Cộng sản Việt Nam",
          "“Đại hội kháng chiến kiến quốc” — đổi tên thành Đảng Lao động Việt Nam",
          "“Đại hội của trí tuệ – đổi mới” — giữ nguyên tên Đảng",
          "“Đại hội khởi xướng đổi mới” — bầu Nguyễn Văn Linh làm Tổng Bí thư"],
         "Đại hội IV (14–20/12/1976) là “Đại hội toàn thắng”, đổi tên Đảng thành Đảng Cộng sản Việt Nam, bầu Lê Duẩn làm Tổng Bí thư, ưu tiên phát triển công nghiệp nặng."),
        ("ch3", "Đổi mới kinh tế", "Ba bước đột phá trong quá trình tìm tòi đổi mới kinh tế của Đảng (1979–1986) lần lượt là những hội nghị nào?",
         ["Bước 1: Hội nghị TW 6 khóa IV (8/1979) → Bước 2: Hội nghị TW 8 khóa V (6/1985) → Bước 3: Hội nghị Bộ Chính trị khóa V (8/1986)",
          "Bước 1: Đại hội IV (1976) → Bước 2: Đại hội V (1982) → Bước 3: Đại hội VI (1986)",
          "Bước 1: Hội nghị TW 6 khóa V (7/1984) → Bước 2: Hội nghị TW 7 khóa V (12/1984) → Bước 3: Hội nghị TW 2 khóa VI (4/1987)",
          "Bước 1: Khoán 10 (1988) → Bước 2: Cương lĩnh 1991 → Bước 3: Đại hội IX (2001)"],
         "Nhớ chuỗi 3 bước đột phá: TW 6 khóa IV (8/1979) → TW 8 khóa V (6/1985: xóa bao cấp, giá–lương–tiền) → Bộ Chính trị khóa V (8/1986: bước quyết định ra đời đường lối đổi mới)."),
        ("ch3", "Tên Đảng & Đại hội", "Đại hội V (3/1982) xác định hai nhiệm vụ chiến lược của cách mạng Việt Nam là gì?",
         ["Xây dựng thành công chủ nghĩa xã hội và bảo vệ vững chắc Tổ quốc Việt Nam XHCN",
          "Giải phóng miền Nam và xây dựng CNXH ở miền Bắc",
          "Chống đế quốc Pháp và xóa bỏ tàn tích phong kiến",
          "Công nghiệp hóa, hiện đại hóa và hội nhập kinh tế quốc tế"],
         "Đại hội V (27–31/3/1982) xác định 2 nhiệm vụ chiến lược có quan hệ mật thiết: xây dựng thành công CNXH và bảo vệ vững chắc Tổ quốc, tập trung mặt trận nông nghiệp."),
        ("ch3", "Tên Đảng & Đại hội", "Hội nghị Trung ương 8 khóa V (6/1985 — bước đột phá thứ 2) chủ trương lấy khâu nào làm đột phá để xóa bỏ cơ chế bao cấp?",
         ["Giá – Lương – Tiền",
          "Phân phối – Lưu thông",
          "Nông nghiệp – Công nghiệp nhẹ",
          "Đầu tư nước ngoài"],
         "Hội nghị TW 8 khóa V (6/1985) chủ trương xóa bỏ cơ chế tập trung quan liêu bao cấp, lấy Giá – Lương – Tiền làm khâu đột phá."),
        ("ch3", "Tên Đảng & Đại hội", "Đại hội VI (12/1986 — khởi xướng đường lối Đổi mới toàn diện) bầu ai làm Tổng Bí thư và rút ra bài học đầu tiên là gì?",
         ["Bầu Nguyễn Văn Linh làm Tổng Bí thư; bài học đầu tiên: quán triệt tư tưởng “lấy dân làm gốc”",
          "Bầu Trường Chinh làm Tổng Bí thư; bài học đầu tiên: ưu tiên công nghiệp nặng",
          "Bầu Lê Duẩn làm Tổng Bí thư; bài học đầu tiên: giương cao ngọn cờ tư tưởng Hồ Chí Minh",
          "Bầu Đỗ Mười làm Tổng Bí thư; bài học đầu tiên: phát triển kinh tế tư nhân"],
         "Đại hội VI (1986) bầu Nguyễn Văn Linh làm TBT, khởi xướng Đổi mới toàn diện và rút ra 4 bài học (đầu tiên là “lấy dân làm gốc”)."),
        ("ch3", "Tên Đảng & Đại hội", "Đại hội VII (1991) có những dấu mốc nổi bật nào?",
         ["Thông qua Cương lĩnh 1991, lần đầu tiên khẳng định chủ nghĩa Mác–Lênin và tư tưởng Hồ Chí Minh là nền tảng tư tưởng; “Đại hội của trí tuệ – đổi mới, dân chủ – kỷ cương – đoàn kết”",
          "Khởi xướng đường lối Đổi mới toàn diện, bầu Nguyễn Văn Linh làm TBT",
          "Đổi tên Đảng Lao động Việt Nam thành Đảng Cộng sản Việt Nam",
          "Bổ sung, phát triển Cương lĩnh năm 2011"],
         "Đại hội VII (1991) thông qua Cương lĩnh 1991 + Chiến lược đến năm 2000 và lần đầu tiên giương cao ngọn cờ tư tưởng Hồ Chí Minh cùng chủ nghĩa Mác–Lênin."),
        ("ch3", "Mặt trận", "Thứ tự đúng của các Mặt trận từ năm 1930 đến 1946 là gì?",
         ["1930 Hội Phản đế Đồng minh → 1936 MT Nhân dân phản đế ĐD → 1938 MT Dân chủ ĐD → 1939 MT Dân tộc thống nhất phản đế ĐD → 1941 Việt Minh → 1946 Liên Việt",
          "1930 Việt Minh → 1936 MT Dân chủ → 1941 Hội Phản đế Đồng minh → 1946 Liên Việt",
          "1930 Hội Phản đế Đồng minh → 1936 MT Dân chủ → 1938 MT Liên Việt → 1941 Việt Minh",
          "1930 MT Dân tộc thống nhất → 1938 Việt Minh → 1941 MT Dân chủ → 1946 Liên Việt"],
         "Nhớ theo mốc năm: 1930 Phản đế Đồng minh → 1936 Nhân dân phản đế → 1938 Dân chủ → 1939 Dân tộc thống nhất phản đế → 1941 Việt Minh → 1946 Liên Việt."),
        ("ch3", "Đối ngoại & KT", "Đại hội nào đưa ra phương châm đối ngoại: “Việt Nam sẵn sàng là bạn, là đối tác tin cậy của các nước trong cộng đồng quốc tế…”?",
         ["Đại hội đại biểu toàn quốc lần thứ IX (2001)",
          "Đại hội đại biểu toàn quốc lần thứ XI (2011)",
          "Đại hội đại biểu toàn quốc lần thứ VII (1991)",
          "Đại hội đại biểu toàn quốc lần thứ X (2006)"],
         "Mẹo nhớ không nhầm: Đại hội IX = “sẵn sàng là bạn, là đối tác tin cậy”; Đại hội XI (2011) nâng lên = “là bạn, đối tác tin cậy và thành viên có trách nhiệm”."),
        ("ch3", "Đối ngoại & KT", "Đại hội nào đưa ra mục tiêu đối ngoại: “Việt Nam là bạn, đối tác tin cậy và thành viên có trách nhiệm trong cộng đồng quốc tế…”?",
         ["Đại hội đại biểu toàn quốc lần thứ XI (2011)",
          "Đại hội đại biểu toàn quốc lần thứ IX (2001)",
          "Đại hội đại biểu toàn quốc lần thứ X (2006)",
          "Đại hội đại biểu toàn quốc lần thứ VI (1986)"],
         "Đại hội XI (2011) khẳng định Việt Nam “là bạn, đối tác tin cậy và thành viên có trách nhiệm”."),
        ("ch3", "Đối ngoại & KT", "Điểm khác nhau về vai trò kinh tế tư nhân giữa Đại hội IX và Đại hội X là gì?",
         ["Đại hội IX: thành phần quan trọng của kinh tế quốc dân; Đại hội X: một trong những động lực của nền kinh tế",
          "Đại hội IX: một trong những động lực của nền kinh tế; Đại hội X: chưa thừa nhận kinh tế tư nhân",
          "Đại hội IX: ưu tiên công nghiệp nặng; Đại hội X: tập trung nông nghiệp",
          "Cả Đại hội IX và X đều coi kinh tế tư nhân giữ vai trò chủ đạo"],
         "Đại hội IX: thành phần quan trọng → Đại hội X nâng tầm: một trong những động lực của nền kinh tế."),
        ("ch3", "Hội nghị khóa X", "Theo Giáo trình LSĐ (tr.161), chủ trương “Tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh phòng, chống tham nhũng, lãng phí” được trình bày tại hội nghị nào?",
         ["Hội nghị Trung ương 6 khóa X (1/2008)",
          "Hội nghị Trung ương 4 khóa X (2/2007)",
          "Hội nghị Trung ương 5 khóa X (7/2007)",
          "Hội nghị Trung ương 7 khóa X (2008)"],
         "Đúng nguyên văn Giáo trình LSĐ tr.161: Hội nghị Trung ương 6 (1/2008) chủ trương tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh phòng, chống tham nhũng, lãng phí. (Đến TW 4 khóa XI tháng 1/2012 tiếp tục kết luận & lập Ban Chỉ đạo TW.)"),
        ("ch3", "Hội nghị khóa X", "Hội nghị Trung ương 6 khóa X (1/2008) trong Giáo trình LSĐ (tr.159–162) đề ra những chủ trương lớn nào?",
         ["Hoàn thiện thể chế KTTT định hướng XHCN; Phòng chống tham nhũng, lãng phí; Nâng cao năng lực tổ chức cơ sở đảng",
          "Chiến lược biển Việt Nam 09; Tam nông (nông nghiệp – nông dân – nông thôn); Công tác dân vận",
          "Xóa bao cấp giá–lương–tiền; Luật Đầu tư nước ngoài; Khoán 10 nông nghiệp",
          "Tổng kết kháng chiến chống Mỹ; Thống nhất đất nước; Đổi tên Đảng"],
         "Hội nghị TW 6 khóa X (1/2008) xuất hiện tại 3 điểm lớn trong Giáo trình: hoàn thiện thể chế KTTT XHCN (tr.159), phòng chống tham nhũng (tr.161), nâng cao năng lực tổ chức cơ sở đảng (tr.162)."),
        ("ch3", "Hội nghị khóa X", "Nghị quyết về Chiến lược biển Việt Nam (Hội nghị TW 4 khóa X, 2/2007) mang số mấy?",
         ["Nghị quyết số 09",
          "Nghị quyết số 10",
          "Nghị quyết số 06",
          "Nghị quyết số 15"],
         "Chiến lược biển Việt Nam đến năm 2020 (Hội nghị TW 4 khóa X, 2/2007, tr.158) = Nghị quyết số 09. Đừng nhầm với Nghị quyết 10 khóa VI (Khoán 10)!"),

        # --- BỔ SUNG CÁC CÂU HỎI LIÊN QUAN TRỌNG TÂM TỪ GIÁO TRÌNH & LSĐ.DOCX ---
        ("ch1", "Quốc tế", "Quốc tế Cộng sản (Quốc tế III) do Lênin đứng đầu được thành lập vào thời gian nào?",
         ["Tháng 3/1919",
          "Tháng 10/1917",
          "Tháng 7/1920",
          "Tháng 12/1920"],
         "Tháng 3/1919, Quốc tế Cộng sản (Quốc tế III) do V.I. Lênin đứng đầu được thành lập; đến năm 1920 Đại hội II QTCS thông qua Luận cương về dân tộc và thuộc địa."),
        ("ch1", "Văn kiện", "Văn bản nào của Đảng xác định tôn chỉ, mục đích, hệ tư tưởng, nguyên tắc tổ chức và quyền hạn, nghĩa vụ của đảng viên?",
         ["Điều lệ Đảng",
          "Cương lĩnh chính trị",
          "Chiến lược cách mạng",
          "Chỉ thị của Trung ương"],
         "Điều lệ Đảng xác định tôn chỉ, mục đích, hệ tư tưởng, nguyên tắc tổ chức, cơ cấu bộ máy và trách nhiệm, nghĩa vụ, quyền hạn của đảng viên."),
        ("ch1", "Bối cảnh", "Hồ Chí Minh viết câu “Lúc ấy, cứ một nghìn làng thì có đến một nghìn năm trăm đại lý bán lẻ rượu và thuốc phiện… chỉ có vỏn vẹn 10 trường học” trong tác phẩm nào?",
         ["Bản án chế độ thực dân Pháp (1925)",
          "Đường cách mệnh (1927)",
          "Lịch sử nước ta (1942)",
          "Tuyên ngôn Độc lập (1945)"],
         "Trích tác phẩm “Bản án chế độ thực dân Pháp” (1925) tố cáo chính sách “ngu dân” và đầu độc bằng rượu cồn, thuốc phiện của thực dân Pháp."),
        ("ch1", "Giai cấp", "Giai cấp nào trong xã hội Việt Nam thuộc địa có tinh thần yêu nước nhưng do địa vị bấp bênh, thái độ hay dao động thiếu kiên định nên không thể lãnh đạo cách mạng?",
         ["Giai cấp tiểu tư sản",
          "Giai cấp công nhân",
          "Giai cấp địa chủ phong kiến",
          "Tư sản mại bản"],
         "Tiểu tư sản (tiểu thương, tiểu chủ, sinh viên…) yêu nước, nhạy cảm chính trị nhưng địa vị bấp bênh, hay dao động; chỉ có giai cấp công nhân mới có sứ mệnh lãnh đạo cách mạng."),
        ("ch1", "1936–1939", "Hội nghị Ban Chấp hành Trung ương Đảng tại Thượng Hải (26/7/1936) chủ trương chuyển đổi hình thức đấu tranh như thế nào?",
         ["Chuyển từ bí mật, bất hợp pháp sang công khai, nửa công khai, hợp pháp, nửa hợp pháp kết hợp với bí mật, bất hợp pháp",
          "Chuyển từ đấu tranh chính trị sang khởi nghĩa vũ trang toàn quốc ngay lập tức",
          "Chỉ đấu tranh nghị trường, xóa bỏ hoàn toàn tổ chức bí mật",
          "Phát động chiến tranh du kích cục bộ trên cả nước"],
         "Hội nghị Thượng Hải (26/7/1936) tận dụng bối cảnh Chính phủ Mặt trận nhân dân Pháp để kết hợp đấu tranh công khai, hợp pháp với bí mật, bất hợp pháp."),
        ("ch1", "1936–1939", "Tác phẩm “Vấn đề dân cày” (1938) tố cáo tội ác của đế quốc, phong kiến và làm rõ vai trò của nông dân là của hai tác giả nào?",
         ["Qua Ninh (Trường Chinh) và Vân Đình (Võ Nguyên Giáp)",
          "Nguyễn Ái Quốc và Phạm Văn Đồng",
          "Hà Huy Tập và Nguyễn Văn Cừ",
          "Trần Phú và Lê Hồng Phong"],
         "Năm 1938, Qua Ninh (Trường Chinh) và Vân Đình (Võ Nguyên Giáp) xuất bản cuốn “Vấn đề dân cày”."),
        ("ch1", "1939–1945", "Thực chất của cao trào kháng Nhật cứu nước (từ tháng 3/1945) là gì?",
         ["Một cuộc khởi nghĩa từng phần và chiến tranh du kích cục bộ, giành chính quyền ở những nơi có điều kiện",
          "Một cuộc đấu tranh chính trị hòa bình đòi quyền dân sinh dân chủ",
          "Một cuộc tổng tiến công chính quy đánh thẳng vào Sài Gòn",
          "Một chiến dịch ngoại giao thương lượng với quân Đồng minh"],
         "Cao trào kháng Nhật cứu nước thực chất là cuộc khởi nghĩa từng phần và chiến tranh du kích cục bộ, tạo đà trực tiếp cho Tổng khởi nghĩa Tháng Tám."),
        ("ch1", "Cách mạng Tháng Tám", "Vì sao nói Cách mạng Tháng Tám (1945) có tính chất dân chủ nhưng “tính chất đó chưa được đầy đủ và sâu sắc”?",
         ["Vì chưa làm cách mạng ruộng đất, chưa thực hiện khẩu hiệu “người cày có ruộng” và chưa xóa bỏ hoàn toàn quan hệ địa chủ – nông dân",
          "Vì chưa lật đổ được chế độ quân chủ phong kiến",
          "Vì chưa lập được chính quyền nhà nước dân chủ nhân dân",
          "Vì chỉ diễn ra ở nông thôn mà không diễn ra ở thành thị"],
         "Cách mạng Tháng Tám đã xóa bỏ chế độ quân chủ, lập nhà nước dân chủ nhân dân nhưng chưa làm cách mạng ruộng đất triệt để nên tính chất dân chủ chưa đầy đủ và sâu sắc."),
        ("ch2", "1945–1946", "Sự kiện nào vào rạng sáng ngày 23/9/1945 mở đầu cuộc chiến tranh xâm lược lần thứ hai của thực dân Pháp ở Việt Nam?",
         ["Quân Pháp (được quân Anh bảo trợ) nổ súng đánh chiếm Sài Gòn – Chợ Lớn (Nam Bộ)",
          "Quân Pháp tấn công Hải Phòng và Lạng Sơn",
          "Quân Pháp gửi 3 tối hậu thư đòi giải giáp ở Hà Nội",
          "Quân Pháp mở cuộc tiến công lên căn cứ địa Việt Bắc"],
         "Rạng sáng 23/9/1945, Pháp nổ súng đánh chiếm Sài Gòn – Chợ Lớn; Chủ tịch Hồ Chí Minh đã tặng nhân dân Nam Bộ danh hiệu “Thành đồng Tổ quốc”."),
        ("ch2", "1945–1946", "Ngày 11/11/1945, để tránh mũi nhọn phá hoại “diệt Cộng, cầm Hồ” của quân Tưởng, Đảng ta đã thực hiện sách lược gì?",
         ["Ra thông cáo “Đảng Cộng sản Đông Dương tự ý tự giải tán”, rút vào bí mật và để bộ phận công khai dưới tên “Hội nghiên cứu chủ nghĩa Mác ở Đông Dương”",
          "Đổi tên ngay thành Đảng Lao động Việt Nam",
          "Ký Hiệp ước Trùng Khánh với quân Tưởng Giới Thạch",
          "Ngừng toàn bộ hoạt động cách mạng ở miền Bắc"],
         "Đảng rút vào hoạt động bí mật (11/11/1945) với danh nghĩa công khai là “Hội nghiên cứu chủ nghĩa Mác ở Đông Dương” nhưng thực chất vẫn nắm quyền lãnh đạo cách mạng."),
        ("ch2", "Chống Pháp", "Để đối phó cuộc tiến công của Pháp lên Việt Bắc Thu Đông 1947, ngày 15/10/1947 Ban Thường vụ TW Đảng đã ra chỉ thị gì?",
         ["Chỉ thị “Phải phá tan cuộc tấn công mùa đông của giặc Pháp”",
          "Chỉ thị “Toàn dân kháng chiến”",
          "Chỉ thị “Hòa để tiến”",
          "Chỉ thị “Kháng chiến kiến quốc”"],
         "Ngày 15/10/1947, Ban Thường vụ TW Đảng ra Chỉ thị “Phải phá tan cuộc tấn công mùa đông của giặc Pháp”, làm thất bại âm mưu đánh nhanh thắng nhanh của Pháp."),
        ("ch2", "Chống Pháp", "Hội nghị Trung ương lần thứ ba (4/1952) xác định nhiệm vụ trọng tâm nào về xây dựng Đảng và quân đội?",
         ["Công tác “chỉnh Đảng, chỉnh quân”",
          "Tạm ngừng phát triển Đảng trên toàn quốc",
          "Thông qua Luật cải cách ruộng đất",
          "Thống nhất lực lượng vũ trang thành Việt Nam Giải phóng quân"],
         "Tháng 4/1952, Hội nghị TW lần thứ 3 đề ra quyết sách lớn về “chỉnh Đảng, chỉnh quân”."),
        ("ch2", "Chống Pháp", "Kế hoạch quân sự – chính trị do Pháp – Mỹ đề ra tháng 7/1953 với tham vọng trong 18 tháng chuyển bại thành thắng là kế hoạch nào?",
         ["Kế hoạch Nava (Navarre)",
          "Kế hoạch Rơve (Revers)",
          "Chiến thuật mạng nhện",
          "Học thuyết Níchxơn"],
         "Tháng 7/1953, tướng Hăngri Nava vạch ra “Kế hoạch Nava” dự định 18 tháng chuyển bại thành thắng và bị đập tan bởi cuộc tiến công Đông Xuân 1953–1954 đỉnh cao là Điện Biên Phủ."),
        ("ch2", "1954–1960", "Hội nghị Trung ương 16 (4/1959) nêu 3 nguyên tắc cần quán triệt trong quá trình xây dựng hợp tác xã nông nghiệp ở miền Bắc là gì?",
         ["Tự nguyện – Cùng có lợi – Quản lý dân chủ",
          "Tập trung – Thống nhất – Kịp thời",
          "Dân tộc – Khoa học – Đại chúng",
          "Cần – Kiệm – Liêm – Chính"],
         "Hội nghị TW 16 (4/1959) chỉ rõ 3 nguyên tắc xây dựng hợp tác xã: tự nguyện, cùng có lợi và quản lý dân chủ."),
        ("ch2", "1961–1965", "Các phong trào thi đua tiêu biểu ở miền Bắc trong Kế hoạch 5 năm lần thứ nhất (1961–1965) gồm những gương điển hình nào?",
         ["Đại Phong (nông nghiệp), Duyên Hải (công nghiệp), Thành Công (tiểu thủ công nghiệp), Bắc Lý (giáo dục), Ba nhất (quân đội)",
          "Đồng khởi (Bến Tre), Ấp Bắc (Mỹ Tho), Vạn Tường (Quảng Ngãi)",
          "Xô viết Nghệ Tĩnh, Bắc Sơn, Nam Kỳ, Đô Lương",
          "Khoán 10, Bốn giảm, Giá–Lương–Tiền"],
         "Miền Bắc 1961–1965 nổi bật với: Đại Phong (nông nghiệp), Duyên Hải (công nghiệp), Thành Công (TTCN), Bắc Lý (giáo dục), Ba nhất (quân đội)."),
        ("ch2", "Chống Mỹ", "Ngày 5/8/1964, đế quốc Mỹ dựng lên sự kiện gì để lấy cớ dùng không quân, hải quân đánh phá miền Bắc lần thứ nhất?",
         ["Sự kiện Vịnh Bắc Bộ",
          "Sự kiện Tết Mậu Thân",
          "Sự kiện Sài Gòn – Chợ Lớn",
          "Sự kiện đảo chính 9/3"],
         "Ngày 5/8/1964, Mỹ dựng lên “Sự kiện Vịnh Bắc Bộ” mở đầu chiến tranh phá hoại miền Bắc lần thứ nhất với ý đồ đưa miền Bắc “trở về thời kỳ đồ đá”."),
        ("ch3", "Đổi mới 1986–1991", "Hội nghị Trung ương 2 khóa VI (4/1987) đề ra chủ trương thực hiện “bốn giảm” về phân phối lưu thông gồm những nội dung nào?",
         ["Giảm bội chi ngân sách, giảm nhịp độ tăng giá, giảm lạm phát, giảm khó khăn về đời sống nhân dân",
          "Giảm biên chế, giảm thuế nông nghiệp, giảm quân số, giảm thủ tục hành chính",
          "Giảm công nghiệp nặng, giảm xuất khẩu, giảm đầu tư nước ngoài, giảm tập thể hóa",
          "Giảm giá, giảm lương, giảm tiền mặt, giảm tín dụng"],
         "Hội nghị TW 2 khóa VI (4/1987) thực hiện “bốn giảm”: giảm bội chi ngân sách, giảm nhịp độ tăng giá, giảm lạm phát, giảm khó khăn về đời sống nhân dân."),
        ("ch3", "Đổi mới 1986–1991", "Lần đầu tiên Luật Đầu tư nước ngoài tại Việt Nam được Quốc hội khóa VIII thông qua có hiệu lực từ ngày nào?",
         ["Ngày 1/1/1988",
          "Ngày 15/12/1986",
          "Ngày 30/4/1975",
          "Ngày 1/1/1991"],
         "Luật Đầu tư nước ngoài đầu tiên được Quốc hội khóa VIII thông qua có hiệu lực từ ngày 1/1/1988."),
        ("ch3", "Hội nghị khóa X", "Hội nghị Trung ương 5 khóa X (7/2007) đề ra chủ trương nổi bật nào về xây dựng Đảng?",
         ["Tăng cường công tác kiểm tra, giám sát và tiếp tục đổi mới phương thức lãnh đạo của Đảng đối với hệ thống chính trị",
          "Ban hành Chiến lược biển Việt Nam đến năm 2020 (Nghị quyết 09)",
          "Giải quyết đồng thời 3 vấn đề nông nghiệp, nông dân, nông thôn (Tam nông)",
          "Thành lập Ban Chỉ đạo Trung ương về phòng, chống tham nhũng trực thuộc Bộ Chính trị"],
         "Theo Giáo trình LSĐ (tr.161–162): Hội nghị TW 5 khóa X (7/2007) chủ trương tăng cường kiểm tra, giám sát và tiếp tục đổi mới phương thức lãnh đạo của Đảng."),
        ("ch3", "Hội nghị khóa XI", "Hội nghị Trung ương 4 khóa XI (1/2012) ban hành nghị quyết cấp bách về xây dựng Đảng và quyết định thành lập cơ quan nào về phòng chống tham nhũng?",
         ["Thành lập Ban Chỉ đạo Trung ương về phòng, chống tham nhũng trực thuộc Bộ Chính trị (do Tổng Bí thư làm Trưởng ban) và lập lại Ban Nội chính Trung ương",
          "Ban hành Chiến lược biển Việt Nam đến năm 2020",
          "Khởi xướng đường lối Đổi mới toàn diện",
          "Điều chỉnh địa giới hành chính Thủ đô Hà Nội"],
         "Theo Giáo trình LSĐ (tr.180–181): Hội nghị TW 4 khóa XI (1/2012) ban hành Nghị quyết về 3 vấn đề cấp bách xây dựng Đảng và quyết định lập Ban Chỉ đạo TW về phòng chống tham nhũng trực thuộc Bộ Chính trị."),
    ]

    quizzes: list[dict[str, Any]] = []
    for idx, (ch_id, cat, q, opts, exp) in enumerate(raw_items, 1):
        shuffled, ans_idx = deterministic_shuffle(opts, f"quiz-{idx}-{q}")
        quizzes.append(
            {
                "id": f"q-{idx:03d}",
                "chapterId": ch_id,
                "category": cat,
                "question": q,
                "options": shuffled,
                "correctIndex": ans_idx,
                "explanation": exp,
            }
        )
    return quizzes


# ---------------------------------------------------------------------------
# 5. Crisp Reflex Match Game Pairs (by chapter + "tricky" Siêu Dễ Nhầm)
# ---------------------------------------------------------------------------

def build_match_pairs() -> list[dict[str, Any]]:
    raw_pairs: list[tuple[str, bool, str, str]] = [
        # (chapterId, isTricky, left_cue, right_answer)
        # --- Chương I ---
        ("ch1", False, "1/9/1858", "Pháp nổ súng xâm lược VN tại Sơn Trà (Đà Nẵng)"),
        ("ch1", False, "6/6/1884", "Hiệp ước Patơnốt — Nhà Nguyễn đầu hàng Pháp"),
        ("ch1", True, "Khai thác thuộc địa lần 1 & lần 2", "Lần 1: 1897–1914 • Lần 2: 1919–1929"),
        ("ch1", False, "Khởi nghĩa Hương Khê", "Diễn ra lâu nhất & điển hình nhất Cần Vương"),
        ("ch1", False, "Phong trào Đông Du (Phan Bội Châu)", "Xu hướng bạo động, dựa Nhật đuổi Pháp"),
        ("ch1", False, "Phong trào Duy Tân (Phan Châu Trinh)", "Xu hướng cải cách: khai dân trí, chấn dân khí"),
        ("ch1", False, "Khởi nghĩa Yên Bái (Nguyễn Thái Học)", "Khẩu hiệu: Không thành công cũng thành nhân"),
        ("ch1", False, "Tháng 7/1920", "Nguyễn Ái Quốc đọc Luận cương Lênin → tìm ra con đường cứu nước"),
        ("ch1", False, "Đường cách mệnh (1927)", "Cuốn sách chính trị đầu tiên của CM Việt Nam"),
        ("ch1", False, "Báo Thanh niên (6/1925)", "Đánh dấu sự ra đời của báo chí CM Việt Nam"),
        ("ch1", False, "Đông Dương Cộng sản Đảng (6/1929)", "Cờ đỏ búa liềm, cơ quan ngôn luận: báo Búa liềm"),
        ("ch1", False, "An Nam Cộng sản Đảng (11/1929)", "Thành lập tại Sài Gòn, Tạp chí Bônsơvích"),
        ("ch1", True, "Cương lĩnh chính trị đầu tiên (2/1930)", "Chống đế quốc, giành độc lập lên hàng đầu"),
        ("ch1", True, "Hội nghị TW lần thứ nhất (10/1930)", "Đổi tên thành ĐCS Đông Dương, bầu Trần Phú làm TBT"),
        ("ch1", True, "Luận cương chính trị (10/1930)", "Đặt ngang hàng 2 nhiệm vụ, nặng đấu tranh giai cấp"),
        ("ch1", True, "18/11/1930 — Hội Phản đế Đồng minh", "Tổ chức Mặt trận đầu tiên của CM Việt Nam"),
        ("ch1", True, "Đại hội I (3/1935, Ma Cao)", "Phục hồi hệ thống tổ chức Đảng, bầu Lê Hồng Phong làm TBT"),
        ("ch1", False, "Cuốn Tự chỉ trích (1939)", "Tổng Bí thư Nguyễn Văn Cừ viết"),
        ("ch1", True, "Hội nghị TW 8 (5/1941, Nguyễn Ái Quốc)", "Đặt giải phóng dân tộc lên hàng đầu, lập Việt Minh, bầu Trường Chinh"),
        ("ch1", False, "Đề cương văn hóa Việt Nam (1943)", "3 nguyên tắc: Dân tộc – Khoa học – Đại chúng"),
        ("ch1", False, "22/12/1944 (Cao Bằng)", "Thành lập Đội Việt Nam Tuyên truyền Giải phóng quân"),
        ("ch1", False, "Chỉ thị 12/3/1945", "Nhật – Pháp bắn nhau → kẻ thù duy nhất: phát xít Nhật"),
        ("ch1", True, "Hội nghị Tân Trào (14–15/8/1945)", "3 nguyên tắc khởi nghĩa: Tập trung – Thống nhất – Kịp thời"),
        ("ch1", False, "Tác phẩm Lịch sử nước ta (1942)", "Hồ Chí Minh dự báo: “Năm 1945 Việt Nam độc lập”"),

        # --- Chương II ---
        ("ch2", False, "Phiên họp Chính phủ đầu tiên (3/9/1945)", "Diệt giặc đói, diệt giặc dốt, diệt giặc ngoại xâm"),
        ("ch2", True, "Chỉ thị Kháng chiến kiến quốc (25/11/1945)", "Kẻ thù chính là thực dân Pháp xâm lược"),
        ("ch2", True, "Sách lược 9/1945 – trước 3/1946", "Hòa hoãn với quân Tưởng để đánh Pháp ở miền Nam"),
        ("ch2", False, "Ngày 6/1/1946", "Tổng tuyển cử đầu tiên (>89% cử tri đi bầu)"),
        ("ch2", True, "Hiệp định Sơ bộ (6/3/1946)", "15.000 quân Pháp ra Bắc thay Tưởng, rút dần trong 5 năm"),
        ("ch2", False, "Ngày 9/11/1946", "Thông qua Hiến pháp đầu tiên (Hiến pháp 1946)"),
        ("ch2", False, "18–19/12/1946 (Vạn Phúc & Pháo đài Láng)", "Phát động Toàn quốc kháng chiến chống Pháp"),
        ("ch2", False, "Đường lối kháng chiến chống Pháp", "Toàn dân, toàn diện, lâu dài, dựa vào sức mình là chính"),
        ("ch2", False, "Chiến dịch Biên giới Thu Đông 1950", "Chiến dịch lớn đầu tiên quân ta chủ động mở"),
        ("ch2", True, "Đại hội II (2/1951, Tuyên Quang)", "“Đại hội kháng chiến kiến quốc” — Đảng Lao động VN, Trường Chinh TBT"),
        ("ch2", False, "Chiến dịch Điện Biên Phủ (13/3–7/5/1954)", "Phương châm “đánh chắc, tiến chắc” — thiên sử vàng"),
        ("ch2", False, "Hiệp định Giơnevơ (21/7/1954)", "Văn bản pháp lý quốc tế đầu tiên công nhận quyền dân tộc 3 nước ĐD"),
        ("ch2", True, "Hội nghị TW 15 (1/1959)", "Dùng bạo lực CM ở miền Nam → dẫn tới Đồng khởi 1960"),
        ("ch2", True, "Đường 559 & Đường 759", "Đường bộ: 19/5/1959 • Đường biển: 23/10/1961"),
        ("ch2", False, "20/12/1960 (Tây Ninh)", "Thành lập Mặt trận DTGPMNVN (Luật sư Nguyễn Hữu Thọ)"),
        ("ch2", True, "Đại hội III (9/1960, Hà Nội)", "2 chiến lược: Miền Bắc quyết định nhất, Miền Nam quyết định trực tiếp"),
        ("ch2", True, "Chiến tranh đặc biệt (1961–1965)", "Cố vấn + vũ khí Mỹ + quân VNCH; trực thăng vận, ấp chiến lược"),
        ("ch2", True, "Chiến tranh cục bộ (1965–1968)", "Quân chiến đấu Mỹ trực tiếp tham chiến làm chủ yếu"),
        ("ch2", True, "Việt Nam hóa chiến tranh (từ 1969)", "Học thuyết Níchxơn: dùng người Việt đánh người Việt"),
        ("ch2", False, "Tết Mậu Thân 1968", "Phá sản Chiến tranh cục bộ, buộc Mỹ đàm phán Paris"),
        ("ch2", False, "12 ngày đêm cuối năm 1972", "Trận “Điện Biên Phủ trên không” đánh bại B52 Mỹ"),
        ("ch2", False, "10/3 – 30/4/1975 (55 ngày đêm)", "Tổng tiến công Xuân 1975 (Tây Nguyên → Chiến dịch Hồ Chí Minh)"),

        # --- Chương III ---
        ("ch3", False, "Quốc hội thống nhất (24/6–3/7/1976)", "Đổi tên nước CHXHCN Việt Nam; Tôn Đức Thắng Chủ tịch nước"),
        ("ch3", True, "Đại hội IV (12/1976, Hà Nội)", "“Đại hội toàn thắng” — đổi tên Đảng CSVN, Lê Duẩn TBT, ưu tiên CN nặng"),
        ("ch3", True, "Hội nghị TW 6 khóa IV (8/1979)", "Bước đột phá thứ nhất về đổi mới kinh tế"),
        ("ch3", True, "Đại hội V (3/1982, Hà Nội)", "2 nhiệm vụ chiến lược (xây dựng & bảo vệ TQ), tập trung nông nghiệp"),
        ("ch3", True, "Hội nghị TW 8 khóa V (6/1985)", "Bước đột phá thứ hai: xóa bao cấp, lấy Giá–Lương–Tiền làm khâu đột phá"),
        ("ch3", True, "Hội nghị Bộ Chính trị khóa V (8/1986)", "Bước đột phá thứ ba — quyết định ra đời đường lối Đổi mới"),
        ("ch3", True, "Đại hội VI (12/1986, Hà Nội)", "Khởi xướng Đổi mới toàn diện, Nguyễn Văn Linh TBT, “lấy dân làm gốc”"),
        ("ch3", True, "Nghị quyết 10 khóa VI (4/1988)", "Khoán 10 — đổi mới quản lý kinh tế nông nghiệp"),
        ("ch3", True, "Đại hội VII (1991, Hà Nội)", "Cương lĩnh 1991, lần đầu nêu tư tưởng HCM là nền tảng tư tưởng"),
        ("ch3", True, "Đại hội IX (2001)", "Đối ngoại “sẵn sàng là bạn…” • KT tư nhân là thành phần quan trọng"),
        ("ch3", True, "Đại hội X (2006)", "KT tư nhân là một trong những động lực của nền kinh tế"),
        ("ch3", True, "Đại hội XI (2011)", "Đối ngoại “là bạn, đối tác tin cậy và thành viên có trách nhiệm”"),
        ("ch3", True, "Hội nghị TW 4 khóa X (2/2007)", "Nghị quyết số 09 — Chiến lược biển Việt Nam đến năm 2020"),
        ("ch3", True, "Hội nghị TW 5 khóa X (7/2007)", "Tăng cường kiểm tra, giám sát & đổi mới phương thức lãnh đạo của Đảng"),
        ("ch3", True, "Hội nghị TW 6 khóa X (1/2008)", "Thể chế KTTT XHCN • Phòng chống tham nhũng • Nâng cao năng lực tổ chức cơ sở đảng"),
    ]

    return [
        {
            "id": f"m-{i:03d}",
            "chapterId": ch,
            "isTricky": tricky,
            "left": left,
            "right": right,
        }
        for i, (ch, tricky, left, right) in enumerate(raw_pairs, 1)
    ]


# ---------------------------------------------------------------------------
# 6. Visual Timeline & Anti-Confusion Comparison Matrices
# ---------------------------------------------------------------------------

def build_timeline() -> list[dict[str, Any]]:
    return [
        {
            "eraId": "era-1",
            "eraTitle": "Giai đoạn 1: Trước khi có Đảng & Thành lập Đảng (1858–1930)",
            "color": "#FF7AA2",
            "emoji": "🌱",
            "events": [
                {"year": "1/9/1858", "title": "Pháp xâm lược Việt Nam", "detail": "Nổ súng tại bán đảo Sơn Trà (Đà Nẵng). Đến 6/6/1884 ký Hiệp ước Patơnốt, nhà Nguyễn đầu hàng."},
                {"year": "1897–1929", "title": "2 cuộc khai thác thuộc địa", "detail": "Lần 1 (1897–1914), Lần 2 (1919–1929) → xuất hiện giai cấp công nhân, tư sản, tiểu tư sản."},
                {"year": "6/1911", "title": "Nguyễn Tất Thành ra đi tìm đường cứu nước", "detail": "Nghiên cứu CM Pháp/Mỹ (không tới nơi) → CM Tháng Mười Nga 1917 (đến nơi)."},
                {"year": "7/1920", "title": "Đọc Luận cương Lênin", "detail": "Tìm thấy con đường cách mạng vô sản; 12/1920 bỏ phiếu gia nhập Quốc tế Cộng sản tại Đại hội Tua."},
                {"year": "6/1925", "title": "Hội Việt Nam Cách mạng Thanh niên", "detail": "Thành lập tại Quảng Châu, ra Báo Thanh niên (khai sinh báo chí CM Việt Nam). Năm 1927 xuất bản Đường cách mệnh."},
                {"year": "1929", "title": "3 tổ chức cộng sản ra đời", "detail": "Đông Dương CS Đảng (6/1929, báo Búa liềm), An Nam CS Đảng (11/1929, tạp chí Bônsơvích), Đông Dương CS Liên đoàn (12/1929)."},
                {"year": "2/1930", "title": "Thành lập Đảng Cộng sản Việt Nam", "detail": "Nguyễn Ái Quốc hợp nhất tại Cửu Long (Hồng Kông), thông qua Cương lĩnh chính trị đầu tiên (chống đế quốc lên hàng đầu)."},
            ],
        },
        {
            "eraId": "era-2",
            "eraTitle": "Giai đoạn 2: Đấu tranh giành chính quyền (1930–1945)",
            "color": "#FF9F1C",
            "emoji": "⚡",
            "events": [
                {"year": "10/1930", "title": "Hội nghị TW lần thứ nhất (Hương Cảng)", "detail": "Đổi tên thành Đảng Cộng sản Đông Dương, thông qua Luận cương chính trị, bầu Trần Phú làm Tổng Bí thư đầu tiên."},
                {"year": "18/11/1930", "title": "Hội Phản đế Đồng minh", "detail": "Tổ chức Mặt trận đầu tiên do Đảng thành lập."},
                {"year": "3/1935", "title": "Đại hội I của Đảng (Ma Cao)", "detail": "Đánh dấu phục hồi hệ thống tổ chức của Đảng, bầu Lê Hồng Phong làm Tổng Bí thư."},
                {"year": "1936–1939", "title": "Phong trào Dân chủ", "detail": "Đấu tranh chính trị công khai/nửa công khai; 3/1938 lập Mặt trận Dân chủ Đông Dương, bầu Nguyễn Văn Cừ làm TBT (viết Tự chỉ trích 1939)."},
                {"year": "11/1939", "title": "Hội nghị TW 6 (Bà Điểm)", "detail": "Bước chuyển hướng chiến lược đầu tiên: tạm gác cách mạng ruộng đất, lập Mặt trận Dân tộc thống nhất phản đế Đông Dương."},
                {"year": "5/1941", "title": "Hội nghị TW 8 (Nguyễn Ái Quốc chủ trì)", "detail": "Hoàn chỉnh chuyển hướng: đặt giải phóng dân tộc lên hàng đầu, lập Mặt trận Việt Minh, bầu Trường Chinh làm TBT."},
                {"year": "22/12/1944", "title": "Đội VN Tuyên truyền Giải phóng quân", "detail": "Thành lập tại Cao Bằng (Võ Nguyên Giáp tổ chức) theo Chỉ thị của Hồ Chí Minh (cương lĩnh quân sự tóm tắt)."},
                {"year": "12/3/1945", "title": "Chỉ thị Nhật – Pháp bắn nhau", "detail": "Sau đảo chính 9/3/1945, xác định kẻ thù duy nhất là phát xít Nhật, phát động cao trào kháng Nhật cứu nước."},
                {"year": "8/1945", "title": "Tổng khởi nghĩa Cách mạng Tháng Tám", "detail": "14–15/8 Hội nghị toàn quốc Tân Trào (Tập trung–Thống nhất–Kịp thời); 16/8 Đại hội quốc dân; 2/9 Tuyên ngôn Độc lập."},
            ],
        },
        {
            "eraId": "era-3",
            "eraTitle": "Giai đoạn 3: Hai cuộc kháng chiến chống Pháp & chống Mỹ (1945–1975)",
            "color": "#2EC4B6",
            "emoji": "🔥",
            "events": [
                {"year": "25/11/1945", "title": "Chỉ thị Kháng chiến kiến quốc", "detail": "Kẻ thù chính là thực dân Pháp; 6/1/1946 Tổng tuyển cử; 6/3/1946 Hiệp định Sơ bộ (Hòa để tiến); 9/11/1946 Hiến pháp 1946."},
                {"year": "19/12/1946", "title": "Toàn quốc kháng chiến chống Pháp", "detail": "20h03 pháo đài Láng nổ súng; đường lối toàn dân, toàn diện, lâu dài, dựa vào sức mình là chính."},
                {"year": "Thu Đông 1950", "title": "Chiến dịch Biên giới 1950", "detail": "Chiến dịch tiến công lớn đầu tiên ta chủ động mở, kết thúc thời kỳ chiến đấu trong vòng vây."},
                {"year": "2/1951", "title": "Đại hội II (Tuyên Quang)", "detail": "“Đại hội kháng chiến kiến quốc” — lấy tên Đảng Lao động Việt Nam, Trường Chinh làm TBT, thông qua Chính cương 1951."},
                {"year": "7/5/1954", "title": "Chiến thắng Điện Biên Phủ & Giơnevơ", "detail": "Phương châm “đánh chắc, tiến chắc”; 21/7/1954 ký Hiệp định Giơnevơ (Mỹ không ký nhưng cam kết tôn trọng)."},
                {"year": "1/1959", "title": "Hội nghị TW 15 & Đường 559", "detail": "Chuyển cách mạng miền Nam sang bạo lực cách mạng → 17/1/1960 Đồng khởi Bến Tre → 20/12/1960 Mặt trận DTGPMNVN."},
                {"year": "9/1960", "title": "Đại hội III (Hà Nội)", "detail": "2 chiến lược: Miền Bắc CNXH (quyết định nhất), Miền Nam CMDTDCND (quyết định trực tiếp); Kế hoạch 5 năm lần I (1961–1965)."},
                {"year": "1961–1973", "title": "Đánh bại 3 chiến lược chiến tranh của Mỹ", "detail": "Chiến tranh đặc biệt (1961–1965) → Chiến tranh cục bộ (Tết Mậu Thân 1968) → Việt Nam hóa & Điện Biên Phủ trên không (12/1972)."},
                {"year": "30/4/1975", "title": "Đại thắng mùa Xuân 1975", "detail": "55 ngày đêm (10/3–30/4/1975): mở màn Tây Nguyên, kết thúc bằng Chiến dịch Hồ Chí Minh (11h30 cắm cờ Dinh Độc Lập)."},
            ],
        },
        {
            "eraId": "era-4",
            "eraTitle": "Giai đoạn 4: Thống nhất, Đổi mới & Hội nhập (1975–2011)",
            "color": "#4CC9F0",
            "emoji": "🚀",
            "events": [
                {"year": "7/1976", "title": "Thống nhất nước CHXHCN Việt Nam", "detail": "Quốc hội khóa VI họp tại Hà Nội, bầu Tôn Đức Thắng làm Chủ tịch nước, đổi tên Sài Gòn thành TP. Hồ Chí Minh."},
                {"year": "12/1976", "title": "Đại hội IV (“Đại hội toàn thắng”)", "detail": "Đổi tên thành Đảng Cộng sản Việt Nam, bầu Lê Duẩn làm TBT, ưu tiên công nghiệp nặng."},
                {"year": "8/1979", "title": "Hội nghị TW 6 khóa IV — Đột phá 1", "detail": "Bước đột phá thứ nhất tìm tòi đổi mới kinh tế."},
                {"year": "3/1982", "title": "Đại hội V (Hà Nội)", "detail": "2 nhiệm vụ chiến lược (xây dựng CNXH & bảo vệ Tổ quốc), tập trung mặt trận nông nghiệp, bầu lại Lê Duẩn làm TBT."},
                {"year": "6/1985 & 8/1986", "title": "Đột phá 2 & Đột phá 3", "detail": "TW 8 khóa V (6/1985): xóa bao cấp, Giá–Lương–Tiền → Bộ Chính trị khóa V (8/1986): quyết định ra đời đường lối Đổi mới."},
                {"year": "12/1986", "title": "Đại hội VI — Khởi xướng Đổi mới", "detail": "Bầu Nguyễn Văn Linh làm TBT, rút 4 bài học (“lấy dân làm gốc”). Năm 1988: Luật Đầu tư nước ngoài & Nghị quyết 10 (Khoán 10)."},
                {"year": "1991", "title": "Đại hội VII — Cương lĩnh 1991", "detail": "“Trí tuệ – đổi mới, dân chủ – kỷ cương – đoàn kết”; lần đầu khẳng định tư tưởng Hồ Chí Minh cùng chủ nghĩa Mác–Lênin là nền tảng tư tưởng."},
                {"year": "2001–2011", "title": "Đại hội IX, X, XI & Các Hội nghị khóa X", "detail": "ĐH IX (2001): “sẵn sàng là bạn”, KT tư nhân quan trọng; ĐH X (2006): KT tư nhân là động lực, TW 4 (2/2007) Chiến lược biển 09, TW 6 (1/2008) thể chế KTTT XHCN + phòng chống tham nhũng + tổ chức cơ sở đảng; ĐH XI (2011): “thành viên có trách nhiệm”."},
            ],
        },
    ]


def build_comparisons() -> list[dict[str, Any]]:
    return [
        {
            "id": "cmp-congress",
            "title": "1. Bảng chống nhầm: Đổi tên Đảng & Các kỳ Đại hội (1930 → 2011)",
            "emoji": "🏛️",
            "headers": ["Mốc / Sự kiện", "Tên Đảng", "Tổng Bí thư", "Từ khóa nhớ phản xạ"],
            "rows": [
                ["Thành lập (2/1930)", "Đảng Cộng sản Việt Nam", "Nguyễn Ái Quốc chủ trì", "Cương lĩnh đầu tiên — chống đế quốc lên hàng đầu"],
                ["Hội nghị TW 1 (10/1930)", "Đổi → ĐCS Đông Dương", "Trần Phú (TBT đầu tiên)", "Luận cương 10/1930 — đừng nhầm sang Đại hội I!"],
                ["Đại hội I (3/1935, Ma Cao)", "ĐCS Đông Dương", "Lê Hồng Phong", "Phục hồi hệ thống tổ chức của Đảng"],
                ["Đại hội II (2/1951, Tuyên Quang)", "Đổi → Đảng Lao động VN", "Trường Chinh (HCM Chủ tịch)", "“Đại hội kháng chiến kiến quốc”, tách 3 Đảng ĐD"],
                ["Đại hội III (9/1960, Hà Nội)", "Đảng Lao động VN", "Lê Duẩn (Bí thư thứ I)", "2 chiến lược: Miền Bắc quyết định nhất, Miền Nam trực tiếp"],
                ["Đại hội IV (12/1976, Hà Nội)", "Đổi → ĐCS Việt Nam", "Lê Duẩn", "“Đại hội toàn thắng”, ưu tiên công nghiệp nặng"],
                ["Đại hội V (3/1982, Hà Nội)", "ĐCS Việt Nam", "Lê Duẩn", "2 nhiệm vụ chiến lược, tập trung nông nghiệp"],
                ["Đại hội VI (12/1986, Hà Nội)", "ĐCS Việt Nam", "Nguyễn Văn Linh", "Khởi xướng Đổi mới toàn diện, “lấy dân làm gốc”"],
                ["Đại hội VII (1991, Hà Nội)", "ĐCS Việt Nam", "Đỗ Mười", "Cương lĩnh 1991, lần đầu nêu tư tưởng Hồ Chí Minh"],
                ["Đại hội IX (2001) & X (2006)", "ĐCS Việt Nam", "Nông Đức Mạnh", "ĐH IX: “sẵn sàng là bạn”, KT tư nhân quan trọng → ĐH X: động lực"],
                ["Đại hội XI (2011)", "ĐCS Việt Nam", "Nguyễn Phú Trọng", "Cương lĩnh bổ sung 2011; đối ngoại “thành viên có trách nhiệm”"],
            ],
        },
        {
            "id": "cmp-cuonglinh",
            "title": "2. So sánh: Cương lĩnh đầu tiên (2/1930) vs Luận cương chính trị (10/1930)",
            "emoji": "⚖️",
            "headers": ["Tiêu chí", "Cương lĩnh đầu tiên (2/1930 — NAQ)", "Luận cương chính trị (10/1930 — Trần Phú)"],
            "rows": [
                ["Nhiệm vụ hàng đầu", "Chống đế quốc, giành độc lập lên hàng đầu", "Đặt ngang hàng chống đế quốc & chống phong kiến (nặng ruộng đất)"],
                ["Lực lượng / Động lực", "Công – nông là chính; lôi kéo tiểu tư sản, trí thức, trung nông, trung lập phú nông/địa chủ nhỏ (sáng tạo!)", "Chỉ giới hạn động lực ở công nhân và nông dân"],
                ["Mâu thuẫn chủ yếu", "Nắm đúng mâu thuẫn dân tộc là chủ yếu", "Chưa nêu rõ mâu thuẫn chủ yếu dân tộc, ảnh hưởng tả khuynh"],
                ["Điểm giống nhau", "Phương hướng đi lên xã hội cộng sản; bạo lực cách mạng; Đảng lãnh đạo; gắn với CM thế giới", "Giữ nguyên tính chất CM tư sản dân quyền & vai trò lãnh đạo của Đảng"],
            ],
        },
        {
            "id": "cmp-fronts",
            "title": "3. Chuỗi các Mặt trận dân tộc thống nhất (1930 → 1946)",
            "emoji": "🤝",
            "headers": ["Năm", "Tên Mặt trận", "Mục tiêu / Đặc điểm nhớ nhanh"],
            "rows": [
                ["18/11/1930", "Hội Phản đế Đồng minh", "Tổ chức Mặt trận ĐẦU TIÊN của cách mạng Việt Nam"],
                ["1936", "Mặt trận Nhân dân phản đế Đông Dương", "Chống phát xít, chống chiến tranh, đòi dân sinh dân chủ"],
                ["3/1938", "Mặt trận Dân chủ Đông Dương", "Tập hợp rộng rãi đấu tranh công khai, nửa công khai (TBT Nguyễn Văn Cừ)"],
                ["11/1939", "Mặt trận Dân tộc thống nhất phản đế ĐD", "Hội nghị Bà Điểm — giải phóng dân tộc, chống Pháp"],
                ["5/1941", "Mặt trận Việt Minh (VN Độc lập Đồng minh)", "Hội nghị TW 8 — các hội quần chúng đều mang tên “Cứu quốc”"],
                ["1946", "Mặt trận Liên Việt (Hội Liên hiệp Quốc dân VN)", "Huỳnh Thúc Kháng Hội trưởng, Tôn Đức Thắng Hội phó"],
            ],
        },
        {
            "id": "cmp-uswar",
            "title": "4. Ba chiến lược chiến tranh của Mỹ ở miền Nam (1961 → 1975)",
            "emoji": "🎯",
            "headers": ["Chiến lược", "Giai đoạn", "Lực lượng & Thủ đoạn chính", "Bước ngoặt đánh bại"],
            "rows": [
                ["Chiến tranh đặc biệt", "1961–1965", "Cố vấn + vũ khí Mỹ + quân VNCH; “trực thăng vận”, “thiết xa vận”, 17.000 ấp chiến lược", "Chiến thắng Ấp Bắc (2/1/1963) & phá ấp chiến lược"],
                ["Chiến tranh cục bộ", "1965–1968", "Quân Mỹ & đồng minh trực tiếp tham chiến làm chủ yếu; đánh phá miền Bắc (sự kiện Vịnh Bắc Bộ 5/8/1964)", "Tổng tiến công Tết Mậu Thân 1968 → Mỹ đàm phán Paris"],
                ["Việt Nam hóa chiến tranh", "1969–1975", "Học thuyết Níchxơn: “dùng người Việt đánh người Việt”; đánh phá miền Bắc lần 2 (1972)", "Điện Biên Phủ trên không (12/1972) & Đại thắng 30/4/1975"],
            ],
        },
        {
            "id": "cmp-doimoi",
            "title": "5. Ba bước đột phá Đổi mới (1979–1986) & Các Hội nghị khóa X",
            "emoji": "💡",
            "headers": ["Hội nghị", "Thời gian", "Nội dung cốt lõi (cực hay ra trắc nghiệm!)"],
            "rows": [
                ["Hội nghị TW 6 khóa IV", "8/1979", "Bước đột phá thứ nhất về đổi mới kinh tế"],
                ["Hội nghị TW 8 khóa V", "6/1985", "Bước đột phá thứ hai: xóa cơ chế bao cấp, lấy Giá–Lương–Tiền làm khâu đột phá"],
                ["Hội nghị Bộ Chính trị khóa V", "8/1986", "Bước đột phá thứ ba — quyết định trực tiếp sự ra đời đường lối Đổi mới"],
                ["Nghị quyết 10 khóa VI", "4/1988", "Khoán 10 — đổi mới quản lý kinh tế nông nghiệp"],
                ["Hội nghị TW 4 khóa X", "2/2007", "Nghị quyết số 09 về Chiến lược biển Việt Nam đến năm 2020 (tr.158)"],
                ["Hội nghị TW 5 khóa X", "7/2007", "Tăng cường công tác kiểm tra, giám sát & đổi mới phương thức lãnh đạo (tr.161–162)"],
                ["Hội nghị TW 6 khóa X", "1/2008", "Hoàn thiện thể chế KTTT XHCN (tr.159) • Phòng chống tham nhũng (tr.161) • Nâng cao năng lực tổ chức cơ sở đảng (tr.162)"],
            ],
        },
    ]


def main() -> None:
    if not SOURCE_DOCX.exists():
        raise FileNotFoundError(f"Missing source docx: {SOURCE_DOCX}")

    paragraphs = read_docx_paragraphs(SOURCE_DOCX)
    cards, card_report = build_flashcards(paragraphs)
    quizzes = build_curated_quizzes()
    match_pairs = build_match_pairs()
    timeline = build_timeline()
    comparisons = build_comparisons()

    chapters = []
    for cid in ("ch1", "ch2", "ch3"):
        ch_cards = [c for c in cards if c["chapterId"] == cid]
        ch_quizzes = [q for q in quizzes if q["chapterId"] == cid]
        ch_pairs = [m for m in match_pairs if m["chapterId"] == cid]
        chapters.append(
            {
                **CHAPTER_META[cid],
                "cardCount": len(ch_cards),
                "yellowCardCount": sum(1 for c in ch_cards if c["hasYellowHighlight"]),
                "quizCount": len(ch_quizzes),
                "matchCount": len(ch_pairs),
            }
        )

    study_data = {
        "meta": {
            "title": "LSĐ PTIT • Ôn Tập Phản Xạ",
            "sourceFile": "LSĐ.docx",
            "attribution": "Bản quyền trí tuệ tài liệu gốc LSĐ.docx thuộc về chị Văn Thị Mai Linh - D23 CNTT PTIT - CLB Lập Trình PTIT",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "totalCards": len(cards),
            "yellowHighlightCards": sum(1 for c in cards if c["hasYellowHighlight"]),
            "totalQuizzes": len(quizzes),
            "totalMatchPairs": len(match_pairs),
        },
        "chapters": chapters,
        "cards": cards,
        "quizzes": quizzes,
        "matchPairs": match_pairs,
        "timeline": timeline,
        "comparisons": comparisons,
    }

    report = {
        **card_report,
        "totalQuizzes": len(quizzes),
        "totalMatchPairs": len(match_pairs),
        "trickyMatchPairs": sum(1 for m in match_pairs if m["isTricky"]),
        "timelineEras": len(timeline),
        "comparisonTables": len(comparisons),
        "byChapter": {ch["id"]: ch["cardCount"] for ch in chapters},
    }

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    WEB_PUBLIC_DATA.mkdir(parents=True, exist_ok=True)

    data_json = json.dumps(study_data, ensure_ascii=False, indent=2)
    (PROCESSED_DIR / "study_data.json").write_text(data_json, encoding="utf-8")
    (WEB_PUBLIC_DATA / "study_data.json").write_text(data_json, encoding="utf-8")
    (PROCESSED_DIR / "extraction_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Remove old unused flashcards.json copies to keep data/ and web/ spotless
    for old_file in (PROCESSED_DIR / "flashcards.json", WEB_PUBLIC_DATA / "flashcards.json"):
        if old_file.exists():
            old_file.unlink()

    print(f"OK: {len(cards)} cards | {len(quizzes)} quizzes | {len(match_pairs)} match pairs | {len(timeline)} eras | {len(comparisons)} comparison tables")
    print(f"Coverage: {report['coveragePercent']}% (missing: {len(report['missingParagraphIndices'])})")


if __name__ == "__main__":
    main()
