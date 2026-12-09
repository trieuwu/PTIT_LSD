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

        if i == 31:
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
         "Theo Giáo trình (tr.2–3), đối tượng nghiên cứu của khoa học Lịch sử Đảng là sự ra đời, phát triển và hoạt động lãnh đạo của Đảng qua các thời kỳ lịch sử — thể hiện qua hệ thống sự kiện lịch sử Đảng, Cương lĩnh, đường lối, chủ trương và quá trình chỉ đạo thực tiễn (phân biệt với lịch sử dân tộc hay lịch sử quân sự nói chung)."),
        ("ch1", "Nhập môn", "Đảng Cộng sản Việt Nam lấy nguyên tắc nào làm nguyên tắc tổ chức cơ bản?",
         ["Nguyên tắc tập trung dân chủ",
          "Nguyên tắc hiệp thương dân chủ",
          "Nguyên tắc phân quyền độc lập",
          "Nguyên tắc đồng thuận tuyệt đối"],
         "Đảng lấy chủ nghĩa Mác–Lênin và tư tưởng Hồ Chí Minh làm nền tảng tư tưởng, kim chỉ nam cho hành động; đồng thời lấy nguyên tắc tập trung dân chủ làm nguyên tắc tổ chức cơ bản (kết hợp lãnh đạo tập trung thống nhất với mở rộng dân chủ trong Đảng)."),
        ("ch1", "Nhập môn", "Hai chức năng cơ bản của khoa học Lịch sử Đảng là gì?",
         ["Chức năng nhận thức và chức năng giáo dục",
          "Chức năng dự báo và chức năng phê phán",
          "Chức năng tuyên truyền và chức năng kiểm tra",
          "Chức năng tổng kết và chức năng điều hành"],
         "Khoa học Lịch sử Đảng có 2 chức năng cơ bản là nhận thức (hiểu có hệ thống tri thức và quy luật ra đời, lãnh đạo của Đảng) và giáo dục (bồi đắp tinh thần yêu nước, lý tưởng độc lập dân tộc gắn với CNXH). Đừng nhầm: dự báo và phê phán là 2 chức năng bổ sung ngoài 2 chức năng cơ bản."),
        ("ch1", "Nhập môn", "Năm 1942, trong tác phẩm nào Hồ Chí Minh đã dự báo: “Năm 1945 Việt Nam độc lập”?",
         ["Lịch sử nước ta",
          "Đường cách mệnh",
          "Bản án chế độ thực dân Pháp",
          "Nhật ký trong tù"],
         "Trong tác phẩm “Lịch sử nước ta” viết năm 1942 (dẫn chứng điển hình cho chức năng dự báo của khoa học lịch sử — tr.5), Hồ Chí Minh đã tổng kết lịch sử dân tộc và dự báo chính xác mốc “Năm 1945 Việt Nam độc lập”. (Đừng nhầm với Đường cách mệnh 1927 hay Bản án CĐTDP 1925.)"),
        ("ch1", "Nhập môn", "Hai phương pháp nghiên cứu cụ thể cơ bản của khoa học Lịch sử Đảng là gì?",
         ["Phương pháp lịch sử và phương pháp logic",
          "Phương pháp thống kê và phương pháp điều tra",
          "Phương pháp quy nạp và phương pháp diễn dịch",
          "Phương pháp thực nghiệm và phương pháp phân tích"],
         "Trên nền tảng phương pháp luận Mác-xít (chủ nghĩa duy vật biện chứng và duy vật lịch sử), khoa học Lịch sử Đảng sử dụng 2 phương pháp cụ thể cơ bản là phương pháp lịch sử (trình bày diễn biến cụ thể, sống động) và phương pháp logic (vạch ra bản chất, quy luật chung), kết hợp thêm tổng kết thực tiễn và so sánh."),
        ("ch1", "Văn kiện", "Văn bản nào có giá trị cao nhất trong các văn bản của Đảng Cộng sản?",
         ["Cương lĩnh chính trị",
          "Nghị quyết Đại hội",
          "Chỉ thị của Trung ương",
          "Chiến lược phát triển"],
         "Cương lĩnh chính trị là văn bản có giá trị cao nhất của Đảng, xác định mục tiêu, đường lối, nhiệm vụ và phương pháp cách mạng trong cả một giai đoạn lịch sử lâu dài. Đảng ta đã 5 lần ban hành Cương lĩnh hoặc văn bản mang tính cương lĩnh: 2/1930, 10/1930, 2/1951, 6/1991 và bổ sung phát triển năm 2011."),
        ("ch1", "Văn kiện", "Điều lệ Đảng chính thức đầu tiên của Đảng ta được thông qua vào thời gian nào?",
         ["Tháng 2/1951 (Đại hội II)",
          "Tháng 2/1930 (Hội nghị thành lập Đảng)",
          "Tháng 10/1930 (Hội nghị TW lần thứ nhất)",
          "Tháng 3/1935 (Đại hội I)"],
         "Cần phân biệt kỹ: tại Hội nghị thành lập Đảng (2/1930) mới thông qua “Điều lệ vắn tắt” của ĐCSVN; đến Đại hội đại biểu toàn quốc lần thứ II (2/1951, khi Đảng ra hoạt động công khai với tên Đảng Lao động Việt Nam), Đại hội mới thông qua bản Điều lệ mới chính thức gồm 13 chương (tr.79)."),
        ("ch1", "Mốc thời gian", "Thực dân Pháp nổ súng xâm lược Việt Nam lần đầu tiên vào ngày nào, ở đâu?",
         ["Ngày 1/9/1858 tại bán đảo Sơn Trà (Đà Nẵng)",
          "Ngày 6/6/1884 tại kinh thành Huế",
          "Ngày 23/9/1945 tại Sài Gòn – Chợ Lớn",
          "Ngày 19/12/1946 tại Hà Nội"],
         "Ngày 1/9/1858, liên quân Pháp–Tây Ban Nha nổ súng tấn công bán đảo Sơn Trà (Đà Nẵng), mở đầu quá trình xâm lược lần 1. Phân biệt các mốc nhiễu: 6/6/1884 là Hiệp ước Patơnốt (nhà Nguyễn đầu hàng); 23/9/1945 là Pháp nổ súng xâm lược lần 2 ở Nam Bộ; 19/12/1946 là Toàn quốc kháng chiến."),
        ("ch1", "Mốc thời gian", "Hai cuộc khai thác thuộc địa của thực dân Pháp ở Việt Nam diễn ra vào các giai đoạn nào?",
         ["Lần 1: 1897–1914; Lần 2: 1919–1929",
          "Lần 1: 1884–1896; Lần 2: 1914–1918",
          "Lần 1: 1897–1918; Lần 2: 1920–1930",
          "Lần 1: 1858–1884; Lần 2: 1897–1914"],
         "Theo Giáo trình (tr.16): Pháp tiến hành khai thác thuộc địa lần 1 (1897–1914, do Toàn quyền Paul Doumer khởi xướng) và lần 2 (1919–1929, sau Thế chiến I). Hai cuộc khai thác này vừa duy trì phương thức phong kiến vừa du nhập hạn chế TBCN, làm hình thành giai cấp công nhân, tư sản và tiểu tư sản Việt Nam."),
        ("ch1", "Bối cảnh", "Mâu thuẫn chủ yếu nhất trong xã hội Việt Nam thuộc địa nửa phong kiến là gì?",
         ["Mâu thuẫn giữa toàn thể dân tộc Việt Nam với đế quốc Pháp xâm lược và tay sai",
          "Mâu thuẫn giữa giai cấp nông dân với giai cấp địa chủ phong kiến",
          "Mâu thuẫn giữa giai cấp công nhân với giai cấp tư sản dân tộc",
          "Mâu thuẫn giữa tiểu tư sản trí thức với triều đình nhà Nguyễn"],
         "Xã hội Việt Nam thuộc địa nửa phong kiến tồn tại 2 mâu thuẫn cơ bản: (1) nông dân với địa chủ (có sẵn từ xã hội phong kiến) và (2) toàn thể dân tộc Việt Nam với thực dân Pháp xâm lược và phong kiến tay sai — trong đó mâu thuẫn dân tộc là mâu thuẫn chủ yếu nhất, quyết định nhiệm vụ giải phóng dân tộc phải đặt lên hàng đầu."),
        ("ch1", "Phong trào", "Trong phong trào Cần Vương (1885–1896), cuộc khởi nghĩa nào diễn ra lâu nhất và điển hình nhất?",
         ["Khởi nghĩa Hương Khê (Hà Tĩnh)",
          "Khởi nghĩa Ba Đình (Thanh Hóa)",
          "Khởi nghĩa Bãi Sậy (Hưng Yên)",
          "Khởi nghĩa nông dân Yên Thế (Bắc Giang)"],
         "Phong trào Cần Vương (1885–1896) do vua Hàm Nghi và Tôn Thất Thuyết khởi xướng gồm nhiều khởi nghĩa tiêu biểu như Ba Đình, Bãi Sậy, Hương Khê — trong đó Hương Khê (Phan Đình Phùng lãnh đạo) kéo dài lâu nhất và điển hình nhất. (Khởi nghĩa Yên Thế của Hoàng Hoa Thám là phong trào nông dân tự phát, không thuộc Cần Vương.)"),
        ("ch1", "Phong trào", "Phong trào Đông Du (Phan Bội Châu) và Phong trào Duy Tân (Phan Châu Trinh) có xu hướng lần lượt là gì?",
         ["Đông Du: bạo động dựa Nhật đuổi Pháp; Duy Tân: cải cách (khai dân trí, chấn dân khí, hậu dân sinh)",
          "Đông Du: cải cách ôn hòa; Duy Tân: vũ trang bạo động",
          "Đông Du: dựa Pháp cải cách; Duy Tân: dựa Nhật đuổi Pháp",
          "Cả hai đều theo khuynh hướng cách mạng vô sản"],
         "Đầu thế kỷ XX xuất hiện 2 xu hướng cứu nước dân chủ tư sản tiêu biểu: Phan Bội Châu chủ trương bạo động, đưa thanh niên sang Nhật học (Đông Du) nhằm dựa Nhật đánh Pháp; ngược lại, Phan Châu Trinh chủ trương cải cách ôn hòa “khai dân trí, chấn dân khí, hậu dân sinh” nhưng lại ảo tưởng trông chờ vào lòng độ lượng của thực dân Pháp."),
        ("ch1", "Phong trào", "Khẩu hiệu “Không thành công cũng thành nhân” gắn liền với cuộc khởi nghĩa nào?",
         ["Khởi nghĩa Yên Bái (Việt Nam Quốc dân đảng – Nguyễn Thái Học)",
          "Khởi nghĩa Yên Thế (Hoàng Hoa Thám)",
          "Khởi nghĩa Bắc Sơn (1940)",
          "Khởi nghĩa Hương Khê (Phan Đình Phùng)"],
         "Việt Nam Quốc dân đảng (thành lập 12/1927 tại Bắc Kỳ do Nguyễn Thái Học lãnh đạo) chủ trương đấu tranh vũ trang nhưng manh động, bị động phát động khởi nghĩa Yên Bái (2/1930) với khẩu hiệu “Không thành công cũng thành nhân” và nhanh chóng thất bại, chấm dứt vai trò lịch sử của khuynh hướng dân chủ tư sản."),
        ("ch1", "Nguyễn Ái Quốc", "Sự kiện nào vào tháng 7/1920 đánh dấu bước ngoặt Nguyễn Ái Quốc tìm thấy con đường cứu nước đúng đắn?",
         ["Đọc Sơ thảo lần thứ nhất Luận cương về vấn đề dân tộc và thuộc địa của Lênin",
          "Gửi Bản yêu sách của nhân dân An Nam tới Hội nghị Vécxây",
          "Bỏ phiếu tán thành gia nhập Quốc tế Cộng sản tại Đại hội Tua",
          "Xuất bản tác phẩm Bản án chế độ thực dân Pháp"],
         "Tháng 7/1920, khi đọc Luận cương của Lênin đăng trên báo L'Humanité, Nguyễn Ái Quốc tìm ra con đường giải phóng dân tộc đúng đắn là cách mạng vô sản. Phân biệt các mốc liền kề: 6/1919 gửi Bản yêu sách 8 điểm tới Vécxây; 12/1920 bỏ phiếu gia nhập Quốc tế Cộng sản tại Đại hội Tua (sáng lập ĐCS Pháp)."),
        ("ch1", "Nguyễn Ái Quốc", "Tác phẩm nào của Nguyễn Ái Quốc xuất bản năm 1927 được coi là cuốn sách chính trị đầu tiên của cách mạng Việt Nam?",
         ["Đường cách mệnh",
          "Bản án chế độ thực dân Pháp",
          "Lịch sử nước ta",
          "Sơ thảo lịch sử phong trào cộng sản Đông Dương"],
         "Cuốn “Đường cách mệnh” (xuất bản 1927) tập hợp các bài giảng của Nguyễn Ái Quốc tại các lớp huấn luyện Hội Việt Nam Cách mạng Thanh niên ở Quảng Châu — là cuốn sách chính trị đầu tiên của cách mạng Việt Nam, trình bày hệ thống mục tiêu, lực lượng và phương pháp cách mạng."),
        ("ch1", "Nguyễn Ái Quốc", "Tờ báo nào đánh dấu sự ra đời của báo chí cách mạng Việt Nam?",
         ["Báo Thanh niên (cơ quan ngôn luận của Hội Việt Nam Cách mạng Thanh niên)",
          "Báo Người cùng khổ (Le Paria)",
          "Báo Búa liềm",
          "Tạp chí Bônsơvích"],
         "Tháng 6/1925, Nguyễn Ái Quốc sáng lập Hội Việt Nam Cách mạng Thanh niên (tổ chức tiền thân của Đảng) tại Quảng Châu và ra Báo Thanh niên làm cơ quan ngôn luận — đánh dấu sự ra đời của báo chí cách mạng Việt Nam (tr.24). (Còn Người cùng khổ 1922 là của Hội Liên hiệp thuộc địa ở Pháp.)"),
        ("ch1", "Thành lập Đảng", "Cơ quan ngôn luận của Đông Dương Cộng sản Đảng (17/6/1929) và An Nam Cộng sản Đảng (11/1929) lần lượt là gì?",
         ["Báo Búa liềm và Tạp chí Bônsơvích",
          "Báo Thanh niên và Báo Người cùng khổ",
          "Báo Nhân dân và Tạp chí Cộng sản",
          "Báo Cứu quốc và Báo Việt Nam độc lập"],
         "Năm 1929, từ Hội Việt Nam Cách mạng Thanh niên phân hóa ra 2 tổ chức cộng sản: Đông Dương Cộng sản Đảng (17/6/1929 tại Bắc Kỳ, lấy cờ đỏ búa liềm, xuất bản báo Búa liềm) và An Nam Cộng sản Đảng (11/1929 tại Khánh Hội – Sài Gòn, xuất bản Tạp chí Bônsơvích). Ngoài ra ở Trung Kỳ, Tân Việt chuyển hóa thành Đông Dương Cộng sản Liên đoàn."),
        ("ch1", "Cương lĩnh 1930", "Trong Cương lĩnh chính trị đầu tiên (2/1930), nhiệm vụ nào được đặt lên hàng đầu?",
         ["Chống đế quốc, giành độc lập dân tộc là hàng đầu",
          "Chống phong kiến, chia ruộng đất cho dân cày là hàng đầu",
          "Đặt ngang hàng nhiệm vụ chống đế quốc và chống phong kiến",
          "Chỉ tập trung cải cách dân chủ, chưa đòi độc lập"],
         "Cương lĩnh chính trị đầu tiên (2/1930, gồm Chính cương vắn tắt, Sách lược vắn tắt…) xác định chống đế quốc và chống phong kiến là hai nhiệm vụ cơ bản, trong đó chống đế quốc giành độc lập dân tộc được đặt lên hàng đầu — đây là điểm sáng tạo lớn so với Luận cương 10/1930 sau đó."),
        ("ch1", "Tên Đảng & Đại hội", "Quyết định đổi tên “Đảng Cộng sản Việt Nam” thành “Đảng Cộng sản Đông Dương” diễn ra tại đâu và khi nào?",
         ["Hội nghị BCH Trung ương lần thứ nhất (10/1930, Hương Cảng)",
          "Đại hội đại biểu toàn quốc lần thứ I (3/1935, Ma Cao)",
          "Hội nghị hợp nhất thành lập Đảng (2/1930, Cửu Long)",
          "Hội nghị Trung ương lần thứ 8 (5/1941, Pác Bó)"],
         "Rất hay nhầm với Đại hội I! Chính Hội nghị BCH Trung ương lần thứ nhất (14–31/10/1930 tại Hương Cảng, theo chỉ thị Quốc tế Cộng sản) đã đổi tên ĐCSVN thành Đảng Cộng sản Đông Dương, thông qua Luận cương chính trị và bầu Trần Phú làm Tổng Bí thư đầu tiên. Đến Đại hội I (3/1935) Đảng đã mang tên này rồi."),
        ("ch1", "Cương lĩnh 1930", "Hạn chế nổi bật của Luận cương chính trị (10/1930) so với Cương lĩnh chính trị đầu tiên (2/1930) là gì?",
         ["Không đặt nhiệm vụ giải phóng dân tộc lên hàng đầu, nặng về đấu tranh giai cấp và chỉ giới hạn động lực ở công – nông",
          "Chưa xác định con đường bạo lực cách mạng",
          "Chưa khẳng định vai trò lãnh đạo của Đảng Cộng sản",
          "Chủ trương cải cách ôn hòa, dựa vào chính phủ Pháp"],
         "Do nhận thức chưa đầy đủ thực tiễn thuộc địa và ảnh hưởng tư tưởng tả khuynh từ Quốc tế Cộng sản, Luận cương 10/1930 không nêu rõ mâu thuẫn chủ yếu dân tộc, đặt ngang hàng 2 nhiệm vụ (nặng đấu tranh giai cấp, cách mạng ruộng đất) và chỉ giới hạn động lực ở công nhân – nông dân, thiếu liên minh dân tộc rộng rãi."),
        ("ch1", "Mặt trận", "Tổ chức mặt trận đầu tiên do Đảng thành lập (18/11/1930) có tên là gì?",
         ["Hội Phản đế Đồng minh",
          "Mặt trận Dân chủ Đông Dương",
          "Mặt trận Việt Minh",
          "Mặt trận Liên Việt"],
         "Ngày 18/11/1930, Thường vụ Trung ương Đảng ban hành Chỉ thị thành lập “Hội Phản đế Đồng minh” — tổ chức mặt trận đầu tiên để tập hợp đoàn kết các giai cấp, tầng lớp dân tộc chống đế quốc (tr.35). Các mặt trận sau ra đời lần lượt: Dân chủ ĐD (1938), Việt Minh (1941), Liên Việt (1946)."),
        ("ch1", "Tên Đảng & Đại hội", "Đại hội đại biểu toàn quốc lần thứ I của Đảng (3/1935, Ma Cao) có ý nghĩa lịch sử gì và bầu ai làm Tổng Bí thư?",
         ["Đánh dấu sự phục hồi hệ thống tổ chức của Đảng; bầu Lê Hồng Phong làm Tổng Bí thư",
          "Đổi tên Đảng thành Đảng Cộng sản Đông Dương; bầu Trần Phú làm Tổng Bí thư",
          "Tách thành 3 Đảng ở Đông Dương; bầu Trường Chinh làm Tổng Bí thư",
          "Phát động Tổng khởi nghĩa Tháng Tám; bầu Nguyễn Văn Cừ làm Tổng Bí thư"],
         "Sau đợt khủng bố trắng 1931–1932, Đại hội I (3/1935 tại Ma Cao, Trung Quốc) đánh dấu sự phục hồi hệ thống tổ chức của Đảng và phong trào quần chúng, đề ra 3 nhiệm vụ trước mắt (củng cố Đảng, tập hợp quần chúng, chống đế quốc chiến tranh) và bầu Lê Hồng Phong làm Tổng Bí thư. Tuy nhiên Đại hội vẫn chưa đặt giải phóng dân tộc lên hàng đầu."),
        ("ch1", "1936–1939", "Cuốn sách “Tự chỉ trích” (1939) thẳng thắn chỉ rõ sai lầm, khuyết điểm trong lãnh đạo của Đảng là của Tổng Bí thư nào?",
         ["Nguyễn Văn Cừ",
          "Hà Huy Tập",
          "Trần Phú",
          "Lê Hồng Phong"],
         "Tổng Bí thư Nguyễn Văn Cừ (được bầu tại Hội nghị TW 3/1938) đã xuất bản cuốn “Tự chỉ trích” (1939) nhằm thẳng thắn phê bình khuyết điểm, rút ra bài học lãnh đạo. Phân biệt tác phẩm các TBT khác: Hà Huy Tập viết “Sơ thảo lịch sử phong trào cộng sản Đông Dương” (1933) và “Tờrốtxky và phản cách mạng” (1937)."),
        ("ch1", "1939–1945", "Hội nghị Trung ương nào (5/1941) do Nguyễn Ái Quốc chủ trì quyết định đặt giải phóng dân tộc lên hàng đầu và lập Mặt trận Việt Minh?",
         ["Hội nghị Trung ương lần thứ 8 (5/1941)",
          "Hội nghị Trung ương lần thứ 6 (11/1939 tại Bà Điểm)",
          "Hội nghị Trung ương lần thứ 7 (11/1940)",
          "Hội nghị Trung ương tại Thượng Hải (7/1936)"],
         "Quá trình chuyển hướng chiến lược trải qua 3 hội nghị: TW 6 (11/1939, Bà Điểm) mở đầu chuyển hướng; TW 7 (11/1940) còn do dự; đến Hội nghị TW 8 (5/1941) do Nguyễn Ái Quốc trực tiếp chủ trì đã hoàn chỉnh dứt khoát chủ trương đặt giải phóng dân tộc lên hàng đầu, tạm gác cách mạng ruộng đất, lập Mặt trận Việt Minh và bầu Trường Chinh làm Tổng Bí thư."),
        ("ch1", "1939–1945", "Bản “Đề cương về văn hóa Việt Nam” (1943) nêu ra 3 nguyên tắc xây dựng nền văn hóa mới là gì?",
         ["Dân tộc – Khoa học – Đại chúng",
          "Độc lập – Tự do – Hạnh phúc",
          "Tập trung – Thống nhất – Kịp thời",
          "Toàn dân – Toàn diện – Lâu dài"],
         "Năm 1943, Đảng công bố “Đề cương về văn hóa Việt Nam”, xác định văn hóa là một mặt trận cách mạng và xây dựng nền văn hóa mới theo 3 nguyên tắc: Dân tộc – Khoa học – Đại chúng (cuối năm 1944 lập Hội Văn hóa cứu quốc). Đừng nhầm với Tập trung–Thống nhất–Kịp thời (3 nguyên tắc khởi nghĩa 8/1945)."),
        ("ch1", "1939–1945", "Chỉ thị nào của Hồ Chí Minh được đánh giá “có giá trị như một cương lĩnh quân sự tóm tắt của Đảng”?",
         ["Chỉ thị thành lập Đội Việt Nam Tuyên truyền Giải phóng quân (12/1944)",
          "Chỉ thị Nhật – Pháp bắn nhau và hành động của chúng ta (12/3/1945)",
          "Chỉ thị Toàn dân kháng chiến (12/12/1946)",
          "Chỉ thị Kháng chiến kiến quốc (25/11/1945)"],
         "Trong Chỉ thị thành lập Đội Việt Nam Tuyên truyền Giải phóng quân (đội ra đời ngày 22/12/1944 tại Cao Bằng do Võ Nguyên Giáp tổ chức), Hồ Chí Minh xác định rõ nguyên tắc tổ chức, phương thức hoạt động và phương châm tác chiến của lực lượng vũ trang — có giá trị như một cương lĩnh quân sự tóm tắt của Đảng (tr.48)."),
        ("ch1", "1939–1945", "Sau khi Nhật đảo chính Pháp (9/3/1945), Chỉ thị “Nhật – Pháp bắn nhau và hành động của chúng ta” (12/3/1945) xác định kẻ thù duy nhất trước mắt là ai?",
         ["Phát xít Nhật",
          "Cả phát xít Nhật và thực dân Pháp",
          "Thực dân Pháp và quân Tưởng",
          "Quân Đồng minh sắp vào Đông Dương"],
         "Đêm 9/3/1945, Nhật đảo chính lật đổ Pháp để độc chiếm Đông Dương. Chỉ 3 ngày sau (12/3/1945), Ban Thường vụ TW Đảng ra Chỉ thị “Nhật – Pháp bắn nhau và hành động của chúng ta”, xác định kẻ thù cụ thể, trước mắt và duy nhất là phát xít Nhật, đổi khẩu hiệu thành “Đánh đuổi phát xít Nhật” và phát động cao trào kháng Nhật cứu nước."),
        ("ch1", "Cách mạng Tháng Tám", "Hội nghị toàn quốc của Đảng tại Tân Trào (14–15/8/1945) xác định 3 nguyên tắc chỉ đạo Tổng khởi nghĩa là gì?",
         ["Tập trung – Thống nhất – Kịp thời",
          "Đánh chắc – Tiến chắc – Đánh chắc thắng",
          "Tự nguyện – Cùng có lợi – Quản lý dân chủ",
          "Dân tộc – Khoa học – Đại chúng"],
         "Hội nghị toàn quốc tại Tân Trào (14–15/8/1945) quyết định Tổng khởi nghĩa giành chính quyền trước khi quân Đồng minh vào, đề ra 3 nguyên tắc chỉ đạo là Tập trung – Thống nhất – Kịp thời (tiếp đó 16/8 Đại hội quốc dân Tân Trào tán thành và lập Ủy ban giải phóng dân tộc do Hồ Chí Minh làm Chủ tịch)."),

        # --- CHƯƠNG II: KHÁNG CHIẾN CHỐNG PHÁP & CHỐNG MỸ (1945–1975) ---
        ("ch2", "1945–1946", "Phiên họp đầu tiên của Chính phủ lâm thời (3/9/1945) xác định 3 nhiệm vụ cấp bách trước mắt là gì?",
         ["Diệt giặc đói, diệt giặc dốt và diệt giặc ngoại xâm",
          "Cải cách ruộng đất, công nghiệp hóa và hợp tác hóa",
          "Kháng chiến toàn dân, toàn diện và lâu dài",
          "Chỉnh Đảng, chỉnh quân và cải cách tài chính"],
         "Sau Tuyên ngôn Độc lập 2/9/1945, đất nước ở tình thế “ngàn cân treo sợi tóc” (2 triệu người chết đói, 95% dân số mù chữ, thù trong giặc ngoài). Ngày 3/9/1945, phiên họp đầu tiên của Chính phủ lâm thời do Hồ Chí Minh chủ trì xác định ngay 3 nhiệm vụ cấp bách: diệt giặc đói, diệt giặc dốt và diệt giặc ngoại xâm."),
        ("ch2", "1945–1946", "Chỉ thị “Kháng chiến kiến quốc” (25/11/1945) xác định kẻ thù chính của ta lúc này là ai?",
         ["Thực dân Pháp xâm lược",
          "Quân đội Tưởng Giới Thạch",
          "Phát xít Nhật chưa rút quân",
          "Đế quốc Mỹ can thiệp"],
         "Dù miền Bắc có hơn 20 vạn quân Tưởng nhưng Chỉ thị “Kháng chiến kiến quốc” (25/11/1945) phân tích sâu sắc và chỉ rõ kẻ thù chính của ta lúc này là thực dân Pháp xâm lược (đã nổ súng đánh chiếm Nam Bộ từ 23/9/1945); đề ra khẩu hiệu “Dân tộc trên hết, Tổ quốc trên hết” và 4 nhiệm vụ trước mắt."),
        ("ch2", "1945–1946", "Sách lược ngoại giao của Đảng và Chính phủ từ tháng 9/1945 đến trước tháng 3/1946 là gì?",
         ["Hòa hoãn với quân Tưởng ở miền Bắc để tập trung đánh Pháp ở miền Nam",
          "Hòa hoãn với Pháp để đuổi quân Tưởng về nước",
          "Đánh cả Pháp và Tưởng cùng một lúc",
          "Ký Hiệp định sơ bộ ngay sau ngày 2/9/1945"],
         "Cần phân biệt 2 giai đoạn sách lược ngoại giao 1945–1946 để không bị bẫy đề: (1) Từ 9/1945 đến trước 3/1946: “Hoa–Việt thân thiện” — hòa hoãn có nguyên tắc với quân Tưởng ở Bắc để dồn lực đánh Pháp ở Nam Bộ; (2) Sau Hiệp ước Hoa–Pháp (28/2/1946), từ 3/1946 ta chuyển sang “Hòa để tiến” — hòa hoãn với Pháp (Hiệp định Sơ bộ 6/3/1946) để đuổi 20 vạn quân Tưởng về nước."),
        ("ch2", "1945–1946", "Bản Hiến pháp đầu tiên của nước Việt Nam Dân chủ Cộng hòa được Quốc hội thông qua vào ngày nào?",
         ["Ngày 9/11/1946 (kỳ họp thứ 2 Quốc hội khóa I)",
          "Ngày 6/1/1946 (ngày Tổng tuyển cử)",
          "Ngày 2/3/1946 (kỳ họp thứ 1 Quốc hội khóa I)",
          "Ngày 19/12/1946 (ngày Toàn quốc kháng chiến)"],
         "Chuỗi 3 mốc lập hiến năm 1946 rất hay ra trắc nghiệm: 6/1/1946 Tổng tuyển cử bầu Quốc hội khóa I (>89% cử tri đi bầu) → 2/3/1946 Quốc hội khóa I họp phiên đầu tiên lập Chính phủ chính thức → 9/11/1946 (kỳ họp thứ 2) thông qua Hiến pháp đầu tiên (Hiến pháp 1946)."),
        ("ch2", "1945–1946", "Theo Hiệp định Sơ bộ (6/3/1946), ta đồng ý để bao nhiêu quân Pháp ra miền Bắc thay quân Tưởng và rút dần trong bao lâu?",
         ["15.000 quân Pháp, rút dần trong thời hạn 5 năm",
          "20.000 quân Pháp, rút dần trong thời hạn 3 năm",
          "10.000 quân Pháp, rút dần trong thời hạn 2 năm",
          "50.000 quân Pháp, rút dần trong thời hạn 10 năm"],
         "Ngày 6/3/1946, Chủ tịch Hồ Chí Minh ký Hiệp định Sơ bộ với J. Sainteny: Pháp công nhận Việt Nam là quốc gia tự do (có chính phủ, nghị viện, tài chính, quân đội riêng) trong khối Liên hiệp Pháp; đổi lại Việt Nam đồng ý cho 15.000 quân Pháp ra Bắc thay thế 20 vạn quân Tưởng rút về nước và quân Pháp phải rút dần trong 5 năm."),
        ("ch2", "Chống Pháp", "Hội nghị Ban Thường vụ TW Đảng mở rộng (18/12/1946) quyết định phát động Toàn quốc kháng chiến họp tại đâu?",
         ["Làng Vạn Phúc (Hà Đông)",
          "Tân Trào (Tuyên Quang)",
          "Chiêm Hóa (Tuyên Quang)",
          "Bà Điểm (Gia Định)"],
         "Sau khi Pháp liên tiếp khiêu khích và gửi 3 tối hậu thư đòi giải giáp ở Hà Nội, ngày 18/12/1946 Hội nghị Ban Thường vụ TW Đảng mở rộng họp tại làng Vạn Phúc (Hà Đông) quyết định Toàn quốc kháng chiến. Tối 19/12/1946 (20h03), pháo đài Láng bắn loạt đại bác đầu tiên mở màn kháng chiến toàn quốc. (Đừng nhầm với Tân Trào 8/1945 hay Chiêm Hóa 2/1951.)"),
        ("ch2", "Chống Pháp", "Đường lối kháng chiến chống thực dân Pháp của Đảng gồm 4 phương châm cốt lõi nào?",
         ["Toàn dân, toàn diện, lâu dài và dựa vào sức mình là chính",
          "Tập trung, thống nhất, kịp thời và thần tốc",
          "Đánh nhanh, thắng nhanh, dựa vào viện trợ quốc tế",
          "Đấu tranh chính trị là chủ yếu, kết hợp ngoại giao"],
         "Đường lối kháng chiến chống Pháp (thể hiện qua Chỉ thị Toàn dân kháng chiến 12/12/1946, Lời kêu gọi 19/12/1946 và tác phẩm Kháng chiến nhất định thắng lợi của Trường Chinh) gồm 4 trụ cột: Toàn dân (mỗi người dân là một chiến sĩ), Toàn diện (mọi mặt trận, quân sự là mũi nhọn), Lâu dài (đánh bại đánh nhanh thắng nhanh của Pháp) và Dựa vào sức mình là chính."),
        ("ch2", "Chống Pháp", "Chiến dịch quân sự lớn, quan trọng đầu tiên do quân ta chủ động mở (1950), đích thân Chủ tịch Hồ Chí Minh đi thị sát chỉ đạo là chiến dịch nào?",
         ["Chiến dịch Biên giới Thu Đông 1950",
          "Chiến dịch Việt Bắc Thu Đông 1947",
          "Chiến dịch Hòa Bình (12/1951)",
          "Chiến dịch Điện Biên Phủ (1954)"],
         "Để phá kế hoạch Rơve khóa chặt biên giới Việt–Trung, tháng 6/1950 ta quyết định mở Chiến dịch Biên giới Thu Đông 1950 (16/9–17/10/1950, suốt 30 ngày đêm) — chiến dịch tiến công lớn đầu tiên quân ta chủ động mở, mở rộng căn cứ Việt Bắc và kết thúc thời kỳ chiến đấu trong vòng vây. (Việt Bắc 1947 là chiến dịch phản công.)"),
        ("ch2", "Tên Đảng & Đại hội", "Đại hội đại biểu toàn quốc lần thứ II (2/1951 tại Chiêm Hóa, Tuyên Quang) được mệnh danh là gì và đổi tên Đảng thành gì?",
         ["“Đại hội kháng chiến kiến quốc” — lấy tên Đảng Lao động Việt Nam",
          "“Đại hội toàn thắng” — lấy tên Đảng Cộng sản Việt Nam",
          "“Đại hội đổi mới” — giữ tên Đảng Cộng sản Đông Dương",
          "“Đại hội xây dựng CNXH ở miền Bắc” — lấy tên Đảng Lao động Việt Nam"],
         "Đại hội II (11–19/2/1951 tại Vinh Quang/Kim Bình, Chiêm Hóa, Tuyên Quang) quyết định mỗi nước Đông Dương lập một đảng riêng; ở Việt Nam Đảng ra hoạt động công khai lấy tên Đảng Lao động Việt Nam, bầu Hồ Chí Minh làm Chủ tịch Đảng, Trường Chinh làm Tổng Bí thư, được mệnh danh là “Đại hội kháng chiến kiến quốc”."),
        ("ch2", "Chống Pháp", "Chính cương Đảng Lao động Việt Nam (2/1951) xác định xã hội Việt Nam lúc này có 3 tính chất nào?",
         ["Dân chủ nhân dân, một phần thuộc địa và nửa phong kiến",
          "Thuộc địa nửa phong kiến hoàn toàn",
          "Xã hội chủ nghĩa và tư bản chủ nghĩa",
          "Phong kiến độc lập và dân chủ tư sản"],
         "Khác với thời kỳ trước 1945 (thuộc địa nửa phong kiến), sau CMT8 nước ta đã lập chế độ dân chủ nhân dân trên vùng tự do trong khi Pháp chiếm đóng một số vùng — nên Chính cương 2/1951 xác định xã hội Việt Nam mang 3 tính chất: “dân chủ nhân dân, một phần thuộc địa và nửa phong kiến” (tr.78)."),
        ("ch2", "Chống Pháp", "Bộ Chính trị họp quyết định mở Chiến dịch Điện Biên Phủ vào ngày nào và theo phương châm nào?",
         ["Ngày 6/12/1953 — phương châm “đánh chắc, tiến chắc”, “đánh chắc thắng”",
          "Ngày 13/3/1954 — phương châm “đánh nhanh, thắng nhanh”",
          "Ngày 7/5/1954 — phương châm “thần tốc, táo bạo”",
          "Ngày 15/10/1947 — phương châm “phá tan cuộc tấn công mùa đông”"],
         "Ngày 6/12/1953, Bộ Chính trị quyết định mở Chiến dịch Điện Biên Phủ và giao Đại tướng Võ Nguyên Giáp làm Tư lệnh kiêm Bí thư Đảng ủy chiến dịch. Sau khi phân tích tương quan lực lượng, ta chuyển từ “đánh nhanh, thắng nhanh” sang “đánh chắc, tiến chắc”, nổ súng ngày 13/3/1954 và toàn thắng ngày 7/5/1954."),
        ("ch2", "Chống Pháp", "Tại Hội nghị Giơnevơ (21/7/1954), thái độ của đại biểu Mỹ đối với Bản Tuyên bố cuối cùng như thế nào?",
         ["Không ký vào Bản Tuyên bố cuối cùng nhưng tuyên bố cam kết tôn trọng Hiệp định",
          "Ký trực tiếp cùng Pháp và Việt Nam Dân chủ Cộng hòa",
          "Tuyên bố rút toàn bộ cố vấn khỏi Đông Dương ngay lập tức",
          "Công nhận chính phủ Hồ Chí Minh trên cả hai miền"],
         "Hiệp định Giơnevơ (21/7/1954) là văn bản pháp lý quốc tế đầu tiên công nhận các quyền dân tộc cơ bản của 3 nước Đông Dương. Riêng đại biểu Mỹ không ký vào Bản Tuyên bố cuối cùng (chỉ tuyên bố cam kết tôn trọng), đồng thời ép Pháp đưa Ngô Đình Diệm về làm Thủ tướng nhằm dựng chính quyền thân Mỹ, hất cẳng Pháp."),
        ("ch2", "1954–1960", "Hội nghị Trung ương nào (1/1959) ra nghị quyết chuyển cách mạng miền Nam sang sử dụng bạo lực cách mạng kết hợp chính trị với vũ trang?",
         ["Hội nghị Trung ương lần thứ 15 (1/1959)",
          "Hội nghị Trung ương lần thứ 10 (9/1956)",
          "Hội nghị Trung ương lần thứ 14 (11/1958)",
          "Hội nghị Trung ương lần thứ 16 (4/1959)"],
         "Trước chính sách khủng bố “tố cộng, diệt cộng” tàn bạo của Mỹ–Diệm, Hội nghị TW 15 (1/1959) ra nghị quyết lịch sử chuyển cách mạng miền Nam sang sử dụng bạo lực cách mạng (kết hợp đấu tranh chính trị với vũ trang), mở đường cho phong trào Đồng khởi (17/1/1960 ở Bến Tre). Phân biệt: TW 10 (9/1956) sửa sai cải cách ruộng đất; TW 14 (11/1958) kế hoạch 3 năm; TW 16 (4/1959) hợp tác hóa nông nghiệp."),
        ("ch2", "1954–1960", "Đường vận tải Hồ Chí Minh trên bộ (đường 559) và trên biển (đường 759) lần lượt hình thành vào ngày nào?",
         ["Trên bộ: 19/5/1959; Trên biển: 23/10/1961",
          "Trên bộ: 23/10/1961; Trên biển: 19/5/1959",
          "Trên bộ: 17/1/1960; Trên biển: 20/12/1960",
          "Trên bộ: 2/9/1955; Trên biển: 15/2/1961"],
         "Để miền Bắc hậu phương lớn chi viện sức người, sức của cho miền Nam tiền tuyến lớn, Đảng mở tuyến đường Trường Sơn trên bộ (Đoàn 559) từ ngày 19/5/1959 (đúng sinh nhật Bác Hồ) và đường Hồ Chí Minh trên biển (Đoàn 759) từ ngày 23/10/1961."),
        ("ch2", "1954–1960", "Mặt trận Dân tộc giải phóng miền Nam Việt Nam thành lập ngày 20/12/1960 do ai làm Chủ tịch?",
         ["Luật sư Nguyễn Hữu Thọ",
          "Kiến trúc sư Huỳnh Tấn Phát",
          "Đồng chí Nguyễn Thị Định",
          "Đồng chí Nguyễn Văn Linh"],
         "Từ thắng lợi của phong trào Đồng khởi, ngày 20/12/1960 tại xã Tân Lập (Tây Ninh), Mặt trận Dân tộc giải phóng miền Nam Việt Nam ra đời do Luật sư Nguyễn Hữu Thọ làm Chủ tịch. Phân biệt các nhân vật dễ nhầm: Nguyễn Thị Định lãnh đạo Đồng khởi Bến Tre (1/1960); Nguyễn Văn Linh là Bí thư TW Cục miền Nam (10/1961); Huỳnh Tấn Phát là Chủ tịch Chính phủ CMLT (6/1969)."),
        ("ch2", "Tên Đảng & Đại hội", "Đại hội đại biểu toàn quốc lần thứ III (9/1960 tại Hà Nội) xác định vai trò của cách mạng hai miền như thế nào?",
         ["Miền Bắc giữ vai trò quyết định nhất đối với toàn bộ CMVN; miền Nam giữ vai trò quyết định trực tiếp đối với sự nghiệp giải phóng miền Nam",
          "Miền Nam giữ vai trò quyết định nhất đối với toàn bộ CMVN; miền Bắc chỉ làm hậu phương phụ trợ",
          "Cả hai miền đều tiến hành cách mạng xã hội chủ nghĩa song song",
          "Tạm gác xây dựng CNXH ở miền Bắc để tập trung 100% quân sự ở miền Nam"],
         "Đại hội III (9/1960) hoàn chỉnh đường lối tiến hành đồng thời 2 chiến lược ở 2 miền hướng tới mục tiêu chung là hòa bình, thống nhất: Cách mạng XHCN ở miền Bắc xây dựng căn cứ địa, hậu thuẫn nên giữ vai trò QUYẾT ĐỊNH NHẤT đối với toàn bộ CMVN; còn CMDTDCND ở miền Nam giữ vai trò QUYẾT ĐỊNH TRỰC TIẾP đối với sự nghiệp giải phóng miền Nam."),
        ("ch2", "Chống Mỹ", "Công thức và chiến thuật quân sự của Mỹ trong chiến lược “Chiến tranh đặc biệt” (1961–1965) là gì?",
         ["Cố vấn, vũ khí Mỹ + quân chủ lực VNCH; chiến thuật “trực thăng vận”, “thiết xa vận”; quốc sách “ấp chiến lược”",
          "Quân chiến đấu Mỹ trực tiếp tham chiến làm chủ yếu; quân Sài Gòn hỗ trợ bình định",
          "“Dùng người Việt Nam đánh người Việt Nam” theo Học thuyết Níchxơn",
          "Dùng không quân B52 đánh phá 12 ngày đêm ở miền Bắc"],
         "Phân biệt rõ 3 chiến lược của Mỹ: (1) Chiến tranh đặc biệt (1961–1965): cố vấn + vũ khí Mỹ + quân đội Sài Gòn, chiến thuật “trực thăng vận”, “thiết xa vận”, lập 17.000 “ấp chiến lược”; (2) Chiến tranh cục bộ (1965–1968): quân chiến đấu Mỹ trực tiếp tham chiến làm chủ yếu; (3) Việt Nam hóa chiến tranh (từ 1969): Học thuyết Níchxơn."),
        ("ch2", "Chống Mỹ", "Phương châm đấu tranh linh hoạt của ta theo 3 vùng chiến lược (rừng núi, đồng bằng, đô thị) ở miền Nam là gì?",
         ["Rừng núi: vũ trang là chủ yếu; Đồng bằng: kết hợp vũ trang + chính trị; Đô thị: chính trị là chủ yếu",
          "Rừng núi: chính trị là chủ yếu; Đô thị: vũ trang là chủ yếu",
          "Cả 3 vùng đều lấy đấu tranh vũ trang là duy nhất",
          "Cả 3 vùng đều lấy đấu tranh chính trị là chủ yếu"],
         "Để đánh bại “Chiến tranh đặc biệt”, Đảng chỉ đạo tiến công địch trên cả 3 vùng chiến lược bằng 3 mũi giáp công (quân sự, chính trị, binh vận) rất linh hoạt theo địa hình: Rừng núi → đấu tranh vũ trang là chủ yếu; Nông thôn đồng bằng → kết hợp cả vũ trang và chính trị; Đô thị → đấu tranh chính trị là chủ yếu."),
        ("ch2", "Chống Mỹ", "Thắng lợi nào năm 1968 làm phá sản chiến lược “Chiến tranh cục bộ”, buộc Mỹ phải ngồi vào bàn đàm phán Paris (13/5/1968)?",
         ["Cuộc Tổng tiến công và nổi dậy Tết Mậu Thân 1968",
          "Chiến thắng Ấp Bắc (2/1/1963)",
          "Trận “Điện Biên Phủ trên không” (12/1972)",
          "Chiến dịch Tây Nguyên (3/1975)"],
         "Tổng tiến công và nổi dậy Tết Mậu Thân 1968 đánh thẳng vào ý chí xâm lược của giới cầm quyền Mỹ, làm phá sản chiến lược “Chiến tranh cục bộ”, buộc Mỹ phải hạn chế rồi chấm dứt ném bom miền Bắc (1/11/1968) và ngồi vào đàm phán tại Hội nghị Paris từ ngày 13/5/1968. (Còn Điện Biên Phủ trên không 12/1972 đánh bại chiến tranh phá hoại lần 2.)"),
        ("ch2", "Chống Mỹ", "“Học thuyết Níchxơn” (1969) gắn liền với chiến lược chiến tranh nào của Mỹ ở miền Nam?",
         ["“Việt Nam hóa chiến tranh” (dùng người Việt Nam đánh người Việt Nam)",
          "“Chiến tranh đặc biệt”",
          "“Chiến tranh cục bộ”",
          "“Chiến tranh đơn phương”"],
         "Sau thất bại của “Chiến tranh cục bộ”, đầu năm 1969 Tổng thống Mỹ R. Nixon đề ra Học thuyết Níchxơn dựa trên 3 trụ cột (“cùng chia sẻ”, “sức mạnh của Mỹ”, “sẵn sàng thương lượng”) và triển khai chiến lược “Việt Nam hóa chiến tranh” — thâm độc “dùng người Việt Nam đánh người Việt Nam”."),
        ("ch2", "Chống Mỹ", "Cuộc Tổng tiến công và nổi dậy mùa Xuân 1975 diễn ra trong bao nhiêu ngày đêm và bắt đầu bằng chiến dịch nào?",
         ["55 ngày đêm (10/3 – 30/4/1975), mở màn bằng Chiến dịch Tây Nguyên",
          "56 ngày đêm, mở màn bằng Chiến dịch Hồ Chí Minh",
          "30 ngày đêm, mở màn bằng Chiến dịch Huế – Đà Nẵng",
          "12 ngày đêm, mở màn bằng trận Điện Biên Phủ trên không"],
         "Cuộc Tổng tiến công và nổi dậy mùa Xuân 1975 kéo dài đúng 55 ngày đêm (10/3–30/4/1975): mở màn bằng Chiến dịch Tây Nguyên (đánh Buôn Ma Thuột 10/3), tiếp đến Huế – Đà Nẵng và kết thúc bằng Chiến dịch Hồ Chí Minh (26–30/4/1975, 11h30 cắm cờ trên Dinh Độc Lập). Đừng nhầm với 56 ngày đêm (Điện Biên Phủ 1954) hay 30 ngày đêm (Biên giới 1950)."),

        # --- CHƯƠNG III: SAU 1975, ĐỔI MỚI & TỔNG HỢP CÁC ĐẠI HỘI ---
        ("ch3", "Thống nhất 1976", "Kỳ họp thứ nhất Quốc hội nước Việt Nam thống nhất (24/6–3/7/1976) quyết định đổi tên nước và bầu ai làm Chủ tịch nước?",
         ["Nước Cộng hòa Xã hội chủ nghĩa Việt Nam; bầu Tôn Đức Thắng làm Chủ tịch nước",
          "Nước Việt Nam Dân chủ Cộng hòa; bầu Trường Chinh làm Chủ tịch nước",
          "Nước Cộng hòa Xã hội chủ nghĩa Việt Nam; bầu Phạm Văn Đồng làm Chủ tịch nước",
          "Nước Cộng hòa Xã hội chủ nghĩa Việt Nam; bầu Lê Duẩn làm Chủ tịch nước"],
         "Kỳ họp thứ nhất Quốc hội khóa VI (24/6–3/7/1976 tại Hà Nội) hoàn thành thống nhất đất nước về mặt Nhà nước: đặt tên nước là Cộng hòa Xã hội chủ nghĩa Việt Nam, đổi Sài Gòn thành TP. Hồ Chí Minh, bầu Tôn Đức Thắng làm Chủ tịch nước, Trường Chinh làm Chủ tịch Quốc hội và Phạm Văn Đồng làm Thủ tướng Chính phủ."),
        ("ch3", "Tên Đảng & Đại hội", "Đại hội đại biểu toàn quốc lần thứ IV (12/1976) được gọi là gì và quyết định đổi tên Đảng như thế nào?",
         ["“Đại hội toàn thắng” — đổi tên Đảng Lao động Việt Nam thành Đảng Cộng sản Việt Nam",
          "“Đại hội kháng chiến kiến quốc” — đổi tên thành Đảng Lao động Việt Nam",
          "“Đại hội của trí tuệ – đổi mới” — giữ nguyên tên Đảng",
          "“Đại hội khởi xướng đổi mới” — bầu Nguyễn Văn Linh làm Tổng Bí thư"],
         "Đại hội IV (14–20/12/1976 tại Hà Nội) tổng kết thắng lợi chống Mỹ, được gọi là “Đại hội toàn thắng”, đổi tên Đảng Lao động Việt Nam thành Đảng Cộng sản Việt Nam, bầu Lê Duẩn làm Tổng Bí thư và xác định đường lối đưa cả nước đi lên CNXH (ưu tiên công nghiệp nặng). Phân biệt: ĐH II = “kháng chiến kiến quốc”; ĐH VI = khởi xướng đổi mới; ĐH VII = “trí tuệ – đổi mới”."),
        ("ch3", "Đổi mới kinh tế", "Ba bước đột phá trong quá trình tìm tòi đổi mới kinh tế của Đảng (1979–1986) lần lượt là những hội nghị nào?",
         ["Bước 1: Hội nghị TW 6 khóa IV (8/1979) → Bước 2: Hội nghị TW 8 khóa V (6/1985) → Bước 3: Hội nghị Bộ Chính trị khóa V (8/1986)",
          "Bước 1: Đại hội IV (1976) → Bước 2: Đại hội V (1982) → Bước 3: Đại hội VI (1986)",
          "Bước 1: Hội nghị TW 6 khóa V (7/1984) → Bước 2: Hội nghị TW 7 khóa V (12/1984) → Bước 3: Hội nghị TW 2 khóa VI (4/1987)",
          "Bước 1: Khoán 10 (1988) → Bước 2: Cương lĩnh 1991 → Bước 3: Đại hội IX (2001)"],
         "Chuỗi 3 bước đột phá tư duy kinh tế cực hay ra thi: (1) Hội nghị TW 6 khóa IV (8/1979) — làm cho sản xuất “bung ra”; (2) Hội nghị TW 8 khóa V (6/1985) — xóa bao cấp, lấy Giá–Lương–Tiền làm khâu đột phá; (3) Hội nghị Bộ Chính trị khóa V (8/1986) — Kết luận quan điểm kinh tế, bước quyết định trực tiếp dẫn tới đường lối Đổi mới tại Đại hội VI."),
        ("ch3", "Tên Đảng & Đại hội", "Đại hội V (3/1982) xác định hai nhiệm vụ chiến lược của cách mạng Việt Nam là gì?",
         ["Xây dựng thành công chủ nghĩa xã hội và bảo vệ vững chắc Tổ quốc Việt Nam XHCN",
          "Giải phóng miền Nam và xây dựng CNXH ở miền Bắc",
          "Chống đế quốc Pháp và xóa bỏ tàn tích phong kiến",
          "Công nghiệp hóa, hiện đại hóa và hội nhập kinh tế quốc tế"],
         "Trong bối cảnh bị bao vây cấm vận và “kế hoạch hậu chiến”, Đại hội V (27–31/3/1982, bầu lại Lê Duẩn làm TBT) bổ sung đường lối của Đại hội IV: khẳng định 2 nhiệm vụ chiến lược có quan hệ mật thiết là xây dựng thành công CNXH và bảo vệ vững chắc Tổ quốc, đồng thời coi nông nghiệp là mặt trận hàng đầu."),
        ("ch3", "Tên Đảng & Đại hội", "Hội nghị Trung ương 8 khóa V (6/1985 — bước đột phá thứ 2) chủ trương lấy khâu nào làm đột phá để xóa bỏ cơ chế bao cấp?",
         ["Giá – Lương – Tiền",
          "Phân phối – Lưu thông",
          "Nông nghiệp – Công nghiệp nhẹ",
          "Đầu tư nước ngoài"],
         "Hội nghị TW 8 khóa V (6/1985) được coi là bước đột phá thứ hai: chủ trương xóa bỏ cơ chế tập trung quan liêu hành chính bao cấp, lấy Giá – Lương – Tiền làm khâu đột phá để chuyển sang cơ chế hạch toán kinh doanh XHCN (tính đủ chi phí vào giá, trả lương bằng tiền, xóa bỏ tem phiếu)."),
        ("ch3", "Tên Đảng & Đại hội", "Đại hội VI (12/1986 — khởi xướng đường lối Đổi mới toàn diện) bầu ai làm Tổng Bí thư và rút ra bài học đầu tiên là gì?",
         ["Bầu Nguyễn Văn Linh làm Tổng Bí thư; bài học đầu tiên: quán triệt tư tưởng “lấy dân làm gốc”",
          "Bầu Trường Chinh làm Tổng Bí thư; bài học đầu tiên: ưu tiên công nghiệp nặng",
          "Bầu Lê Duẩn làm Tổng Bí thư; bài học đầu tiên: giương cao ngọn cờ tư tưởng Hồ Chí Minh",
          "Bầu Đỗ Mười làm Tổng Bí thư; bài học đầu tiên: phát triển kinh tế tư nhân"],
         "Đại hội VI (12/1986, Hà Nội) nhìn thẳng sự thật, khởi xướng đường lối Đổi mới toàn diện, bầu Nguyễn Văn Linh làm Tổng Bí thư và tổng kết 4 bài học quý báu — trong đó bài học đầu tiên là quán triệt tư tưởng “lấy dân làm gốc”. (Lưu ý: Trường Chinh giữ chức TBT trong vài tháng từ 7/1986 sau khi TBT Lê Duẩn mất để chuẩn bị Đại hội VI.)"),
        ("ch3", "Tên Đảng & Đại hội", "Đại hội VII (1991) có những dấu mốc nổi bật nào?",
         ["Thông qua Cương lĩnh 1991, lần đầu tiên khẳng định chủ nghĩa Mác–Lênin và tư tưởng Hồ Chí Minh là nền tảng tư tưởng; “Đại hội của trí tuệ – đổi mới, dân chủ – kỷ cương – đoàn kết”",
          "Khởi xướng đường lối Đổi mới toàn diện, bầu Nguyễn Văn Linh làm TBT",
          "Đổi tên Đảng Lao động Việt Nam thành Đảng Cộng sản Việt Nam",
          "Bổ sung, phát triển Cương lĩnh năm 2011"],
         "Đại hội VII (6/1991, Hà Nội) thông qua 2 văn kiện lịch sử: Cương lĩnh xây dựng đất nước trong thời kỳ quá độ lên CNXH (Cương lĩnh 1991) và Chiến lược ổn định, phát triển KT–XH đến năm 2000; lần đầu tiên chính thức khẳng định Đảng lấy chủ nghĩa Mác–Lênin và tư tưởng Hồ Chí Minh làm nền tảng tư tưởng, kim chỉ nam cho hành động."),
        ("ch3", "Mặt trận", "Thứ tự đúng của các Mặt trận từ năm 1930 đến 1946 là gì?",
         ["1930 Hội Phản đế Đồng minh → 1936 MT Nhân dân phản đế ĐD → 1938 MT Dân chủ ĐD → 1939 MT Dân tộc thống nhất phản đế ĐD → 1941 Việt Minh → 1946 Liên Việt",
          "1930 Việt Minh → 1936 MT Dân chủ → 1941 Hội Phản đế Đồng minh → 1946 Liên Việt",
          "1930 Hội Phản đế Đồng minh → 1936 MT Dân chủ → 1938 MT Liên Việt → 1941 Việt Minh",
          "1930 MT Dân tộc thống nhất → 1938 Việt Minh → 1941 MT Dân chủ → 1946 Liên Việt"],
         "Chuỗi 6 tên Mặt trận theo đúng diễn biến chiến lược của Đảng: 1930 Hội Phản đế Đồng minh (đầu tiên) → 1936 MT Nhân dân phản đế ĐD (chống phát xít) → 3/1938 MT Dân chủ ĐD → 11/1939 MT Dân tộc thống nhất phản đế ĐD → 5/1941 Mặt trận Việt Minh (hội quần chúng mang tên Cứu quốc) → 1946 Mặt trận Liên Việt."),
        ("ch3", "Đối ngoại & KT", "Đại hội nào đưa ra phương châm đối ngoại: “Việt Nam sẵn sàng là bạn, là đối tác tin cậy của các nước trong cộng đồng quốc tế…”?",
         ["Đại hội đại biểu toàn quốc lần thứ IX (2001)",
          "Đại hội đại biểu toàn quốc lần thứ XI (2011)",
          "Đại hội đại biểu toàn quốc lần thứ VII (1991)",
          "Đại hội đại biểu toàn quốc lần thứ X (2006)"],
         "Mẹo phân biệt sự phát triển tư duy đối ngoại cực hay ra thi: Đại hội VII = “muốn là bạn” → Đại hội IX (2001, tr.150) nâng lên “sẵn sàng là bạn, là đối tác tin cậy” → Đại hội XI (2011, tr.175) khẳng định chủ động “là bạn, đối tác tin cậy và thành viên có trách nhiệm trong cộng đồng quốc tế”."),
        ("ch3", "Đối ngoại & KT", "Đại hội nào đưa ra mục tiêu đối ngoại: “Việt Nam là bạn, đối tác tin cậy và thành viên có trách nhiệm trong cộng đồng quốc tế…”?",
         ["Đại hội đại biểu toàn quốc lần thứ XI (2011)",
          "Đại hội đại biểu toàn quốc lần thứ IX (2001)",
          "Đại hội đại biểu toàn quốc lần thứ X (2006)",
          "Đại hội đại biểu toàn quốc lần thứ VI (1986)"],
         "Đại hội XI (2011, tr.175) đánh dấu bước chuyển từ “sẵn sàng là bạn” (Đại hội IX) sang tâm thế chủ động hội nhập quốc tế toàn diện: “là bạn, đối tác tin cậy và thành viên có trách nhiệm trong cộng đồng quốc tế”."),
        ("ch3", "Đối ngoại & KT", "Điểm khác nhau về vai trò kinh tế tư nhân giữa Đại hội IX và Đại hội X là gì?",
         ["Đại hội IX: thành phần quan trọng của kinh tế quốc dân; Đại hội X: một trong những động lực của nền kinh tế",
          "Đại hội IX: một trong những động lực của nền kinh tế; Đại hội X: chưa thừa nhận kinh tế tư nhân",
          "Đại hội IX: ưu tiên công nghiệp nặng; Đại hội X: tập trung nông nghiệp",
          "Cả Đại hội IX và X đều coi kinh tế tư nhân giữ vai trò chủ đạo"],
         "Nhận thức về kinh tế tư nhân ngày càng mở rộng: Khóa IX (cụ thể hóa tại TW 5 tháng 3/2002, tr.151) thống nhất coi kinh tế tư nhân là bộ phận cấu thành quan trọng của nền kinh tế quốc dân; đến Đại hội X (2006, tr.157) nâng tầm là một trong những động lực của nền kinh tế và lần đầu cho phép đảng viên làm kinh tế tư nhân. (Kinh tế nhà nước mới giữ vai trò chủ đạo.)"),
        ("ch3", "Hội nghị khóa X", "Theo Giáo trình LSĐ (tr.161), chủ trương “Tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh phòng, chống tham nhũng, lãng phí” được trình bày tại hội nghị nào?",
         ["Hội nghị Trung ương 6 khóa X (1/2008)",
          "Hội nghị Trung ương 4 khóa X (2/2007)",
          "Hội nghị Trung ương 5 khóa X (7/2007)",
          "Hội nghị Trung ương 7 khóa X (2008)"],
         "Đúng nguyên văn Giáo trình LSĐ (tr.161): “Trong tình hình mới, Hội nghị Trung ương 6 (1-2008) đã chủ trương tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh phòng, chống tham nhũng, lãng phí” — gắn phòng chống tham nhũng với xây dựng, chỉnh đốn Đảng. Phân biệt các hội nghị khác cùng khóa X: TW 4 (2/2007) Chiến lược biển; TW 5 (7/2007) Kiểm tra, giám sát; TW 7 (2008) Tam nông."),
        ("ch3", "Hội nghị khóa X", "Hội nghị Trung ương 6 khóa X (1/2008) trong Giáo trình LSĐ (tr.159–162) đề ra những chủ trương lớn nào?",
         ["Hoàn thiện thể chế KTTT định hướng XHCN; Phòng chống tham nhũng, lãng phí; Nâng cao năng lực tổ chức cơ sở đảng",
          "Chiến lược biển Việt Nam 09; Tam nông (nông nghiệp – nông dân – nông thôn); Công tác dân vận",
          "Xóa bao cấp giá–lương–tiền; Luật Đầu tư nước ngoài; Khoán 10 nông nghiệp",
          "Tổng kết kháng chiến chống Mỹ; Thống nhất đất nước; Đổi tên Đảng"],
         "Trong Giáo trình LSĐ, Hội nghị Trung ương 6 khóa X (1/2008) gắn liền với 3 nội dung cốt lõi trải qua 3 trang: (1) Tiếp tục hoàn thiện thể chế kinh tế thị trường định hướng XHCN (tr.159); (2) Tăng cường sự lãnh đạo đối với đấu tranh phòng, chống tham nhũng, lãng phí (tr.161); (3) Nâng cao năng lực lãnh đạo, sức chiến đấu của tổ chức cơ sở đảng (tr.162)."),
        ("ch3", "Hội nghị khóa X", "Nghị quyết về Chiến lược biển Việt Nam (Hội nghị TW 4 khóa X, 2/2007) mang số mấy?",
         ["Nghị quyết số 09",
          "Nghị quyết số 10",
          "Nghị quyết số 06",
          "Nghị quyết số 15"],
         "Tại Hội nghị TW 4 khóa X (2/2007, tr.158), lần đầu tiên Đảng ban hành Nghị quyết số 09 về Chiến lược biển Việt Nam đến năm 2020 với mục tiêu đưa Việt Nam trở thành quốc gia mạnh về biển, làm giàu từ biển (đóng góp 53–55% GDP). Đừng nhầm với Nghị quyết 10 khóa VI (Khoán 10 năm 1988)."),

        # --- BỔ SUNG CÁC CÂU HỎI LIÊN QUAN TRỌNG TÂM TỪ GIÁO TRÌNH & LSĐ.DOCX ---
        ("ch1", "Quốc tế", "Quốc tế Cộng sản (Quốc tế III) do Lênin đứng đầu được thành lập vào thời gian nào?",
         ["Tháng 3/1919",
          "Tháng 10/1917",
          "Tháng 7/1920",
          "Tháng 12/1920"],
         "Tháng 3/1919, Quốc tế Cộng sản (Quốc tế III) do V.I. Lênin đứng đầu được thành lập (tr.15), trở thành bộ tham mưu lãnh đạo phong trào cách mạng vô sản thế giới và cách mạng thuộc địa. Phân biệt các mốc liền kề: 10/1917 Cách mạng Tháng Mười Nga; 7/1920 NAQ đọc Luận cương Lênin; 12/1920 NAQ gia nhập QTCS tại Đại hội Tua."),
        ("ch1", "Văn kiện", "Văn bản nào của Đảng xác định tôn chỉ, mục đích, hệ tư tưởng, nguyên tắc tổ chức và quyền hạn, nghĩa vụ của đảng viên?",
         ["Điều lệ Đảng",
          "Cương lĩnh chính trị",
          "Chiến lược cách mạng",
          "Chỉ thị của Trung ương"],
         "Phân biệt 4 loại văn kiện hay gặp: Điều lệ Đảng quy định tôn chỉ, mục đích, nguyên tắc tổ chức bộ máy và quyền hạn/nghĩa vụ đảng viên; Cương lĩnh định hướng mục tiêu & đường lối cả giai đoạn; Chiến lược định hướng phát triển toàn cục các lĩnh vực; Chỉ thị dùng để chỉ đạo cấp dưới thực hiện nhiệm vụ cụ thể."),
        ("ch1", "Bối cảnh", "Hồ Chí Minh viết câu “Lúc ấy, cứ một nghìn làng thì có đến một nghìn năm trăm đại lý bán lẻ rượu và thuốc phiện… chỉ có vỏn vẹn 10 trường học” trong tác phẩm nào?",
         ["Bản án chế độ thực dân Pháp (1925)",
          "Đường cách mệnh (1927)",
          "Lịch sử nước ta (1942)",
          "Tuyên ngôn Độc lập (1945)"],
         "Câu nói đanh thép này trích từ tác phẩm “Bản án chế độ thực dân Pháp” (xuất bản năm 1925 tại Pháp) của Nguyễn Ái Quốc, tố cáo chính sách văn hóa “ngu dân”, lập nhà tù và đại lý rượu, thuốc phiện nhiều hơn trường học để đầu độc và dễ bề cai trị nhân dân ta."),
        ("ch1", "Giai cấp", "Giai cấp nào trong xã hội Việt Nam thuộc địa có tinh thần yêu nước nhưng do địa vị bấp bênh, thái độ hay dao động thiếu kiên định nên không thể lãnh đạo cách mạng?",
         ["Giai cấp tiểu tư sản",
          "Giai cấp công nhân",
          "Giai cấp địa chủ phong kiến",
          "Tư sản mại bản"],
         "Phân biệt rõ thái độ các giai cấp mới dưới thời Pháp (tr.16–17): Công nhân là giai cấp duy nhất có sứ mệnh lãnh đạo; Tư sản mại bản câu kết Pháp, còn tư sản dân tộc yếu ớt không đủ sức tập hợp lực lượng; Tiểu tư sản (tiểu thương, học sinh, sinh viên, trí thức) yêu nước, nhạy cảm chính trị nhưng địa vị kinh tế bấp bênh, hay dao động nên không thể lãnh đạo cách mạng."),
        ("ch1", "1936–1939", "Hội nghị Ban Chấp hành Trung ương Đảng tại Thượng Hải (26/7/1936) chủ trương chuyển đổi hình thức đấu tranh như thế nào?",
         ["Chuyển từ bí mật, bất hợp pháp sang công khai, nửa công khai, hợp pháp, nửa hợp pháp kết hợp với bí mật, bất hợp pháp",
          "Chuyển từ đấu tranh chính trị sang khởi nghĩa vũ trang toàn quốc ngay lập tức",
          "Chỉ đấu tranh nghị trường, xóa bỏ hoàn toàn tổ chức bí mật",
          "Phát động chiến tranh du kích cục bộ trên cả nước"],
         "Khi Chính phủ Mặt trận nhân dân Pháp lên cầm quyền và ban bố một số quyền tự do dân chủ ở thuộc địa, Hội nghị TW tại Thượng Hải (26/7/1936, tr.38–39) kịp thời chủ trương chuyển từ tổ chức bí mật thuần túy sang kết hợp đấu tranh công khai, nửa công khai, hợp pháp, nửa hợp pháp với bí mật, bất hợp pháp để đòi tự do, dân chủ, cơm áo, hòa bình."),
        ("ch1", "1936–1939", "Tác phẩm “Vấn đề dân cày” (1938) tố cáo tội ác của đế quốc, phong kiến và làm rõ vai trò của nông dân là của hai tác giả nào?",
         ["Qua Ninh (Trường Chinh) và Vân Đình (Võ Nguyên Giáp)",
          "Nguyễn Ái Quốc và Phạm Văn Đồng",
          "Hà Huy Tập và Nguyễn Văn Cừ",
          "Trần Phú và Lê Hồng Phong"],
         "Trong phong trào dân chủ 1936–1939, cùng với việc phát triển báo chí công khai, hai đồng chí Trường Chinh (bút danh Qua Ninh) và Võ Nguyên Giáp (bút danh Vân Đình) xuất bản cuốn “Vấn đề dân cày” (1938, tr.40), tố cáo tội ác của đế quốc – phong kiến và khẳng định vai trò lực lượng to lớn của nông dân trong cách mạng."),
        ("ch1", "1939–1945", "Thực chất của cao trào kháng Nhật cứu nước (từ tháng 3/1945) là gì?",
         ["Một cuộc khởi nghĩa từng phần và chiến tranh du kích cục bộ, giành chính quyền ở những nơi có điều kiện",
          "Một cuộc đấu tranh chính trị hòa bình đòi quyền dân sinh dân chủ",
          "Một cuộc tổng tiến công chính quy đánh thẳng vào Sài Gòn",
          "Một chiến dịch ngoại giao thương lượng với quân Đồng minh"],
         "Sau Chỉ thị “Nhật – Pháp bắn nhau và hành động của chúng ta” (12/3/1945), cao trào kháng Nhật cứu nước bùng nổ mạnh mẽ (phá kho thóc giải quyết nạn đói, lập Khu giải phóng 4/6/1945). Theo Giáo trình (tr.51), thực chất của cao trào này là khởi nghĩa từng phần và chiến tranh du kích cục bộ, tạo bước đệm trực tiếp cho Tổng khởi nghĩa Tháng Tám."),
        ("ch1", "Cách mạng Tháng Tám", "Vì sao nói Cách mạng Tháng Tám (1945) có tính chất dân chủ nhưng “tính chất đó chưa được đầy đủ và sâu sắc”?",
         ["Vì chưa làm cách mạng ruộng đất, chưa thực hiện khẩu hiệu “người cày có ruộng” và chưa xóa bỏ hoàn toàn quan hệ địa chủ – nông dân",
          "Vì chưa lật đổ được chế độ quân chủ phong kiến",
          "Vì chưa lập được chính quyền nhà nước dân chủ nhân dân",
          "Vì chỉ diễn ra ở nông thôn mà không diễn ra ở thành thị"],
         "Cách mạng Tháng Tám là cuộc cách mạng giải phóng dân tộc điển hình, mang tính chất dân chủ mới (xóa bỏ chế độ quân chủ, lập nhà nước dân chủ nhân dân đầu tiên, giải quyết một số quyền lợi cho nông dân). Tuy nhiên, do tập trung toàn lực giải phóng dân tộc nên “chưa làm cách mạng ruộng đất, chưa xóa bỏ chế độ phong kiến chiếm hữu ruộng đất” — vì vậy tính dân chủ chưa đầy đủ và sâu sắc (tr.57)."),
        ("ch2", "1945–1946", "Sự kiện nào vào rạng sáng ngày 23/9/1945 mở đầu cuộc chiến tranh xâm lược lần thứ hai của thực dân Pháp ở Việt Nam?",
         ["Quân Pháp (được quân Anh bảo trợ) nổ súng đánh chiếm Sài Gòn – Chợ Lớn (Nam Bộ)",
          "Quân Pháp tấn công Hải Phòng và Lạng Sơn",
          "Quân Pháp gửi 3 tối hậu thư đòi giải giáp ở Hà Nội",
          "Quân Pháp mở cuộc tiến công lên căn cứ địa Việt Bắc"],
         "Rạng sáng 23/9/1945, được quân Anh bảo trợ và dùng quân Nhật giúp sức, thực dân Pháp nổ súng đánh chiếm Sài Gòn – Chợ Lớn, mở đầu cuộc chiến tranh xâm lược lần thứ hai (tr.62). Ngay lập tức, quân dân Nam Bộ nhất tề kháng chiến, được Chủ tịch Hồ Chí Minh tặng danh hiệu “Thành đồng Tổ quốc”. (Hải Phòng/Lạng Sơn là cuối 11/1946; Hà Nội là 12/1946.)"),
        ("ch2", "1945–1946", "Ngày 11/11/1945, để tránh mũi nhọn phá hoại “diệt Cộng, cầm Hồ” của quân Tưởng, Đảng ta đã thực hiện sách lược gì?",
         ["Ra thông cáo “Đảng Cộng sản Đông Dương tự ý tự giải tán”, rút vào bí mật và để bộ phận công khai dưới tên “Hội nghiên cứu chủ nghĩa Mác ở Đông Dương”",
          "Đổi tên ngay thành Đảng Lao động Việt Nam",
          "Ký Hiệp ước Trùng Khánh với quân Tưởng Giới Thạch",
          "Ngừng toàn bộ hoạt động cách mạng ở miền Bắc"],
         "Đây là sách lược cực kỳ khôn khéo của Đảng trước âm mưu “diệt Cộng, cầm Hồ, phá Việt Minh” của 20 vạn quân Tưởng và tay sai Việt Quốc, Việt Cách: ngày 11/11/1945 Đảng tuyên bố “tự giải tán”, thực chất là rút vào hoạt động bí mật và giữ một bộ phận công khai dưới tên “Hội nghiên cứu chủ nghĩa Mác ở Đông Dương” (tr.66)."),
        ("ch2", "Chống Pháp", "Để đối phó cuộc tiến công của Pháp lên Việt Bắc Thu Đông 1947, ngày 15/10/1947 Ban Thường vụ TW Đảng đã ra chỉ thị gì?",
         ["Chỉ thị “Phải phá tan cuộc tấn công mùa đông của giặc Pháp”",
          "Chỉ thị “Toàn dân kháng chiến”",
          "Chỉ thị “Hòa để tiến”",
          "Chỉ thị “Kháng chiến kiến quốc”"],
         "Thu Đông 1947, Pháp mở cuộc tiến công lớn lên căn cứ địa Việt Bắc nhằm chụp bắt cơ quan đầu não kháng chiến. Ngày 15/10/1947, Ban Thường vụ TW Đảng ra Chỉ thị “Phải phá tan cuộc tấn công mùa đông của giặc Pháp” (tr.74), phát động chiến tranh du kích rộng khắp, đánh bại hoàn toàn chiến lược “đánh nhanh, thắng nhanh” của Pháp."),
        ("ch2", "Chống Pháp", "Hội nghị Trung ương lần thứ ba (4/1952) xác định nhiệm vụ trọng tâm nào về xây dựng Đảng và quân đội?",
         ["Công tác “chỉnh Đảng, chỉnh quân”",
          "Tạm ngừng phát triển Đảng trên toàn quốc",
          "Thông qua Luật cải cách ruộng đất",
          "Thống nhất lực lượng vũ trang thành Việt Nam Giải phóng quân"],
         "Sau khi tạm ngừng phát triển Đảng cuối năm 1950 vì phát triển “quá nóng”, tháng 4/1952 Hội nghị TW lần thứ 3 đề ra quyết sách lớn về công tác “chỉnh Đảng, chỉnh quân”, xác định đây là nhiệm vụ trọng tâm để nâng cao sức chiến đấu cho giai đoạn quyết định của cuộc kháng chiến chống Pháp (tr.80)."),
        ("ch2", "Chống Pháp", "Kế hoạch quân sự – chính trị do Pháp – Mỹ đề ra tháng 7/1953 với tham vọng trong 18 tháng chuyển bại thành thắng là kế hoạch nào?",
         ["Kế hoạch Nava (Navarre)",
          "Kế hoạch Rơve (Revers)",
          "Chiến thuật mạng nhện",
          "Học thuyết Níchxơn"],
         "Tháng 7/1953, Đại tướng Hăngri Nava (tổng chỉ huy mới của Pháp, có Mỹ viện trợ lớn) đề ra “Kế hoạch Nava” nhằm tập trung “quả đấm thép” chuyển bại thành thắng trong 18 tháng, biến Điện Biên Phủ thành tập đoàn cứ điểm mạnh nhất Đông Dương (tr.81–82). Phân biệt: Kế hoạch Rơve (1949) bị phá sản bởi Chiến dịch Biên giới 1950."),
        ("ch2", "1954–1960", "Hội nghị Trung ương 16 (4/1959) nêu 3 nguyên tắc cần quán triệt trong quá trình xây dựng hợp tác xã nông nghiệp ở miền Bắc là gì?",
         ["Tự nguyện – Cùng có lợi – Quản lý dân chủ",
          "Tập trung – Thống nhất – Kịp thời",
          "Dân tộc – Khoa học – Đại chúng",
          "Cần – Kiệm – Liêm – Chính"],
         "Tháng 4/1959, Hội nghị TW 16 thông qua Nghị quyết về hợp tác hóa nông nghiệp (hợp tác hóa đi trước cơ giới hóa, gắn với thủy lợi hóa và tổ chức lại lao động), chỉ rõ 3 nguyên tắc vàng cần quán triệt: Tự nguyện – Cùng có lợi – Quản lý dân chủ (tr.90). Đừng nhầm với 3 nguyên tắc khởi nghĩa 8/1945 hay 3 nguyên tắc văn hóa 1943."),
        ("ch2", "1961–1965", "Các phong trào thi đua tiêu biểu ở miền Bắc trong Kế hoạch 5 năm lần thứ nhất (1961–1965) gồm những gương điển hình nào?",
         ["Đại Phong (nông nghiệp), Duyên Hải (công nghiệp), Thành Công (tiểu thủ công nghiệp), Bắc Lý (giáo dục), Ba nhất (quân đội)",
          "Đồng khởi (Bến Tre), Ấp Bắc (Mỹ Tho), Vạn Tường (Quảng Ngãi)",
          "Xô viết Nghệ Tĩnh, Bắc Sơn, Nam Kỳ, Đô Lương",
          "Khoán 10, Bốn giảm, Giá–Lương–Tiền"],
         "Trong Kế hoạch 5 năm lần thứ nhất (1961–1965) ở miền Bắc, phong trào thi đua xã hội chủ nghĩa lan tỏa khắp các ngành (tr.97): Đại Phong (Quảng Bình – nông nghiệp), Duyên Hải (Hải Phòng – công nghiệp), Thành Công (Thanh Hóa – tiểu thủ công nghiệp), Bắc Lý (Hà Nam – giáo dục), “Ba nhất” (quân đội) và “Mỗi người làm việc bằng hai” (3/1964)."),
        ("ch2", "Chống Mỹ", "Ngày 5/8/1964, đế quốc Mỹ dựng lên sự kiện gì để lấy cớ dùng không quân, hải quân đánh phá miền Bắc lần thứ nhất?",
         ["Sự kiện Vịnh Bắc Bộ",
          "Sự kiện Tết Mậu Thân",
          "Sự kiện Sài Gòn – Chợ Lớn",
          "Sự kiện đảo chính 9/3"],
         "Ngày 5/8/1964, đế quốc Mỹ dựng lên “Sự kiện Vịnh Bắc Bộ” để lấy cớ mở cuộc chiến tranh phá hoại bằng không quân và hải quân ra miền Bắc lần thứ nhất, với ý đồ của Tổng thống Johnson “đưa miền Bắc trở về thời kỳ đồ đá” và ngăn chặn chi viện cho miền Nam (tr.102)."),
        ("ch3", "Đổi mới 1986–1991", "Hội nghị Trung ương 2 khóa VI (4/1987) đề ra chủ trương thực hiện “bốn giảm” về phân phối lưu thông gồm những nội dung nào?",
         ["Giảm bội chi ngân sách, giảm nhịp độ tăng giá, giảm lạm phát, giảm khó khăn về đời sống nhân dân",
          "Giảm biên chế, giảm thuế nông nghiệp, giảm quân số, giảm thủ tục hành chính",
          "Giảm công nghiệp nặng, giảm xuất khẩu, giảm đầu tư nước ngoài, giảm tập thể hóa",
          "Giảm giá, giảm lương, giảm tiền mặt, giảm tín dụng"],
         "Ngay sau Đại hội VI (12/1986), để tháo gỡ tình trạng rối ren trong phân phối lưu thông và lạm phát phi mã, Hội nghị TW 2 khóa VI (4/1987, tr.133) đề ra chủ trương cấp bách thực hiện “bốn giảm”: giảm bội chi ngân sách, giảm nhịp độ tăng giá, giảm lạm phát và giảm khó khăn về đời sống của nhân dân."),
        ("ch3", "Đổi mới 1986–1991", "Lần đầu tiên Luật Đầu tư nước ngoài tại Việt Nam được Quốc hội khóa VIII thông qua có hiệu lực từ ngày nào?",
         ["Ngày 1/1/1988",
          "Ngày 15/12/1986",
          "Ngày 30/4/1975",
          "Ngày 1/1/1991"],
         "Cụ thể hóa đường lối mở cửa kinh tế của Đại hội VI, Quốc hội khóa VIII đã thông qua Luật Đầu tư nước ngoài đầu tiên tại Việt Nam, chính thức có hiệu lực từ ngày 1/1/1988 (tr.132) — tạo hành lang pháp lý quan trọng thu hút vốn FDI trong thời kỳ Đổi mới."),
        ("ch3", "Hội nghị khóa X", "Hội nghị Trung ương 5 khóa X (7/2007) đề ra chủ trương nổi bật nào về xây dựng Đảng?",
         ["Tăng cường công tác kiểm tra, giám sát và tiếp tục đổi mới phương thức lãnh đạo của Đảng đối với hệ thống chính trị",
          "Ban hành Chiến lược biển Việt Nam đến năm 2020 (Nghị quyết 09)",
          "Giải quyết đồng thời 3 vấn đề nông nghiệp, nông dân, nông thôn (Tam nông)",
          "Thành lập Ban Chỉ đạo Trung ương về phòng, chống tham nhũng trực thuộc Bộ Chính trị"],
         "Theo Giáo trình LSĐ (tr.161–162), Hội nghị TW 5 khóa X (7/2007) tập trung vào công tác xây dựng Đảng với 2 chủ trương lớn: tăng cường công tác kiểm tra, giám sát của Đảng và tiếp tục đổi mới phương thức lãnh đạo của Đảng đối với hoạt động của hệ thống chính trị. (TW 4 là Chiến lược biển; TW 7 là Tam nông; TW 4 khóa XI lập Ban Chỉ đạo TW phòng chống tham nhũng.)"),
        ("ch3", "Hội nghị khóa XI", "Hội nghị Trung ương 4 khóa XI (1/2012) ban hành nghị quyết cấp bách về xây dựng Đảng và quyết định thành lập cơ quan nào về phòng chống tham nhũng?",
         ["Thành lập Ban Chỉ đạo Trung ương về phòng, chống tham nhũng trực thuộc Bộ Chính trị (do Tổng Bí thư làm Trưởng ban) và lập lại Ban Nội chính Trung ương",
          "Ban hành Chiến lược biển Việt Nam đến năm 2020",
          "Khởi xướng đường lối Đổi mới toàn diện",
          "Điều chỉnh địa giới hành chính Thủ đô Hà Nội"],
         "Tại Hội nghị TW 4 khóa XI (1/2012, tr.180–181), Đảng ban hành Nghị quyết “Một số vấn đề cấp bách về xây dựng Đảng hiện nay” (3 vấn đề cấp bách, trọng tâm là chống suy thoái tư tưởng chính trị, đạo đức, lối sống) và quyết định thành lập Ban Chỉ đạo Trung ương về phòng, chống tham nhũng trực thuộc Bộ Chính trị do Tổng Bí thư làm Trưởng ban, đồng thời lập lại Ban Nội chính Trung ương."),
        # --- Bổ sung không trùng từ Đề cương LSĐ (Lớp thầy Ninh & Lớp thầy Cường) ---
        ("ch1", "Bối cảnh quốc tế", "Những nhân tố quốc tế nào ảnh hưởng đến cách mạng Việt Nam giai đoạn cuối thế kỷ XIX – đầu thế kỷ XX?",
         ["Sự chuyển biến của CNTB từ tự do cạnh tranh sang giai đoạn độc quyền; phong trào đấu tranh của giai cấp vô sản và các dân tộc thuộc địa; Cách mạng Tháng Mười Nga thắng lợi và Quốc tế Cộng sản thành lập",
          "Sự chuyển biến của CNTB sang giai đoạn độc quyền; Chiến tranh thế giới thứ hai bùng nổ; hệ thống XHCN thế giới ra đời",
          "Cách mạng công nghiệp lần thứ nhất ở Anh; Cách mạng tư sản Pháp 1789; phong trào Cần Vương bùng nổ",
          "Chiến tranh lạnh hình thành; phong trào không liên kết ra đời; Liên Hợp Quốc thành lập"],
         "Cuối thế kỷ XIX – đầu thế kỷ XX (tr.12–13), bối cảnh quốc tế tác động trực tiếp đến cách mạng Việt Nam gồm: chủ nghĩa tư bản chuyển sang giai đoạn đế quốc chủ nghĩa (độc quyền), phong trào đấu tranh mạnh mẽ của giai cấp vô sản và các dân tộc thuộc địa, đặc biệt là thắng lợi của Cách mạng Tháng Mười Nga (1917) và sự ra đời của Quốc tế Cộng sản (3/1919)."),
        ("ch1", "Cao trào 1930–1931", "Nguyên nhân cơ bản nhất quyết định sự bùng nổ của phong trào cách mạng 1930–1931 là gì?",
         ["Đảng Cộng sản Việt Nam ra đời đã kịp thời lãnh đạo phong trào đấu tranh",
          "Chính sách khủng bố trắng của thực dân Pháp sau khởi nghĩa Yên Bái",
          "Ảnh hưởng của cuộc khủng hoảng kinh tế thế giới 1929–1933",
          "Giai cấp địa chủ phong kiến câu kết với thực dân Pháp tăng cường bóc lột nhân dân"],
         "Khủng hoảng kinh tế 1929–1933 và sự khủng bố của Pháp làm mâu thuẫn xã hội thêm gay gắt, nhưng nhân tố cơ bản và quyết định nhất làm bùng nổ cao trào cách mạng 1930–1931 (tr.31–33) là sự ra đời của Đảng Cộng sản Việt Nam với hệ thống tổ chức thống nhất và đường lối cách mạng đúng đắn đã kịp thời lãnh đạo quần chúng đấu tranh."),
        ("ch1", "Hội nghị TW 8 (5/1941)", "Điền từ còn thiếu vào nhận định của Đảng tại Hội nghị Trung ương lần thứ 8 (5/1941): “Cuộc cách mạng Đông Dương trong giai đoạn hiện tại là một cuộc cách mạng ……”",
         ["Dân tộc giải phóng",
          "Xã hội chủ nghĩa",
          "Tư sản dân quyền",
          "Dân chủ tư sản"],
         "Hội nghị BCH Trung ương lần thứ 8 (5/1941, tr.44) do Nguyễn Ái Quốc chủ trì khẳng định rõ: cuộc cách mạng Đông Dương trong giai đoạn hiện tại không phải là cách mạng giải quyết hai vấn đề phản đế và điền địa, mà chỉ phải giải quyết một vấn đề cần kíp là “dân tộc giải phóng” — chưa chủ trương làm cách mạng tư sản dân quyền mà chủ trương làm cách mạng giải phóng dân tộc."),
        ("ch1", "Cách mạng Tháng Tám", "Trong Cách mạng Tháng Tám năm 1945, Đảng ta xác định thời cơ giành chính quyền diễn ra trong khoảng thời gian nào?",
         ["Ngay khi phát xít Nhật đầu hàng quân Đồng minh tới trước khi quân Đồng minh vào Đông Dương",
          "Ngay khi phát xít Nhật đầu hàng quân Đồng minh",
          "Ngay khi quân Đồng minh vào Đông Dương giải giáp vũ khí quân Nhật",
          "Ngay khi phát xít Nhật đầu hàng quân Đồng minh tới sau khi quân Đồng minh vào Đông Dương"],
         "Theo Giáo trình LSĐ (tr.52), thời cơ khách quan thuận lợi “ngàn năm có một” của Cách mạng Tháng Tám năm 1945 chỉ tồn tại trong khoảng thời gian rất ngắn: từ khi phát xít Nhật tuyên bố đầu hàng Đồng minh (15/8/1945) đến trước khi quân Đồng minh kéo vào Đông Dương giải giáp quân Nhật."),
        ("ch1", "Cách mạng Tháng Tám", "Đâu KHÔNG phải là bài học kinh nghiệm rút ra từ thắng lợi của Cách mạng Tháng Tám năm 1945?",
         ["Tranh thủ sự ủng hộ của bạn bè quốc tế trong cuộc đấu tranh giải phóng dân tộc",
          "Giương cao ngọn cờ giải phóng dân tộc, giải quyết đúng đắn mối quan hệ giữa độc lập dân tộc và cách mạng ruộng đất",
          "Trên cơ sở khối liên minh công – nông, khơi dậy tinh thần đoàn kết của mọi tầng lớp nhân dân",
          "Nắm vững quan điểm bạo lực cách mạng, kết hợp đấu tranh chính trị với đấu tranh vũ trang"],
         "Giáo trình LSĐ (tr.59–60) đúc kết 4 kinh nghiệm lớn của Cách mạng Tháng Tám 1945: (1) Chỉ đạo chiến lược giương cao ngọn cờ giải phóng dân tộc; (2) Xây dựng lực lượng trên cơ sở khối liên minh công – nông; (3) Phương pháp cách mạng bạo lực kết hợp chính trị – vũ trang, chớp thời cơ; (4) Xây dựng Đảng vững mạnh. Tranh thủ ủng hộ quốc tế không nằm trong 4 bài học rút ra riêng của Cách mạng Tháng Tám."),
        ("ch2", "Xây dựng chính quyền 1945–1946", "Để khẳng định địa vị pháp lý của Nhà nước Việt Nam Dân chủ Cộng hòa, đầu năm 1946 Đảng đã chủ trương tổ chức hoạt động nào?",
         ["Tổng tuyển cử bầu Quốc hội trong cả nước theo hình thức phổ thông đầu phiếu",
          "Đưa Đảng Cộng sản Đông Dương ra hoạt động công khai trên toàn quốc",
          "Thành lập Liên minh Việt – Miên – Lào tại căn cứ địa Việt Bắc",
          "Ký Hiệp định Giơnevơ công nhận chủ quyền và toàn vẹn lãnh thổ Việt Nam"],
         "Ngày 6/1/1946, cuộc Tổng tuyển cử bầu Quốc hội khóa I diễn ra thắng lợi trên phạm vi cả nước theo nguyên tắc phổ thông đầu phiếu, chính thức khẳng định địa vị pháp lý vững chắc của Nhà nước Việt Nam Dân chủ Cộng hòa trước nhân dân và thế giới."),
        ("ch2", "Diệt giặc đói 1945–1946", "Sau Cách mạng Tháng Tám năm 1945, biện pháp cơ bản, lâu dài nhằm giải quyết nạn đói là gì?",
         ["Tăng gia sản xuất và thực hành tiết kiệm",
          "Lập hũ gạo cứu đói, tổ chức “Ngày đồng tâm” nhường cơm sẻ áo",
          "Tịch thu toàn bộ thóc gạo của địa chủ chia cho nông dân nghèo",
          "Nhập khẩu lương thực cứu trợ từ các nước Đồng minh"],
         "Nếu lập hũ gạo cứu đói, nhường cơm sẻ áo là biện pháp cấp bách trước mắt thì biện pháp cơ bản, lâu dài để giải quyết tận gốc nạn đói (tr.64) là đẩy mạnh phong trào “Tăng gia sản xuất, thực hành tiết kiệm” với khẩu hiệu “Tăng gia sản xuất! Tăng gia sản xuất ngay! Tăng gia sản xuất nữa!”."),
        ("ch2", "Kháng chiến chống Pháp", "Đâu KHÔNG phải là bài học kinh nghiệm của Đảng về lãnh đạo cuộc kháng chiến chống thực dân Pháp xâm lược (1945–1954)?",
         ["Đề ra đường lối đúng đắn vừa xây dựng miền Bắc vững chắc vừa tiến hành chống Pháp",
          "Đề ra đường lối đúng đắn, sáng tạo, phù hợp với thực tiễn lịch sử của cuộc kháng chiến ngay từ những ngày đầu",
          "Kết hợp chặt chẽ và giải quyết đúng đắn mối quan hệ giữa hai nhiệm vụ cơ bản vừa kháng chiến vừa kiến quốc, chống đế quốc và chống phong kiến",
          "Xây dựng và phát triển lực lượng vũ trang ba thứ quân (bộ đội chủ lực, bộ đội địa phương, dân quân du kích) một cách thích hợp"],
         "Theo Giáo trình LSĐ (tr.85–86), các bài học của kháng chiến chống Pháp gồm: đề ra đường lối đúng đắn ngay từ đầu; kết hợp kháng chiến với kiến quốc; hoàn thiện phương thức điều hành; xây dựng lực lượng vũ trang ba thứ quân và xây dựng Đảng vững mạnh. Đường lối “vừa xây dựng miền Bắc XHCN vững chắc làm hậu phương lớn, vừa chiến đấu giải phóng miền Nam” là đặc trưng của kháng chiến chống Mỹ (1954–1975), không phải chống Pháp."),
        ("ch2", "Chống Chiến tranh đặc biệt", "Thắng lợi nào dưới đây chứng tỏ quân dân miền Nam có khả năng đánh bại hoàn toàn chiến lược “Chiến tranh đặc biệt” của đế quốc Mỹ?",
         ["Chiến thắng Ấp Bắc (2/1/1963)",
          "Chiến thắng Vạn Tường (8/1965)",
          "Chiến thắng Bình Giã (12/1964)",
          "Chiến thắng Đồng Xoài (5/1965)"],
         "Chiến thắng Ấp Bắc (Mỹ Tho, ngày 2/1/1963, tr.99) đánh bại chiến thuật “trực thăng vận”, “thiết xa vận” của Mỹ – ngụy, mở ra phong trào “Thi đua Ấp Bắc, giết giặc lập công” và chứng tỏ quân dân miền Nam hoàn toàn có khả năng đánh bại chiến lược “Chiến tranh đặc biệt” của đế quốc Mỹ. (Vạn Tường 1965 mở đầu cao trào chống “Chiến tranh cục bộ”.)"),
        ("ch2", "Chống Chiến tranh đặc biệt", "Hội nghị nào của Đảng đã xác định đường lối, phương châm đấu tranh chống chiến lược “Chiến tranh đặc biệt” của đế quốc Mỹ?",
         ["Hội nghị Bộ Chính trị tháng 1/1961 và tháng 2/1962",
          "Hội nghị Trung ương lần thứ 15 khóa II (1/1959)",
          "Hội nghị Trung ương lần thứ 11 (3/1965) và lần thứ 12 (12/1965)",
          "Hội nghị Trung ương lần thứ 18 khóa III (1/1970)"],
         "Tháng 1/1961 và tháng 2/1962 (tr.98), các Hội nghị Bộ Chính trị đã đề ra chủ trương giữ vững thế chiến lược tiến công, kết hợp đấu tranh quân sự với đấu tranh chính trị, tiến công địch trên cả ba vùng chiến lược (rừng núi, đồng bằng, đô thị) bằng ba mũi giáp công để đánh bại chiến lược “Chiến tranh đặc biệt” của Mỹ."),
        ("ch2", "Chống Chiến tranh cục bộ", "Hội nghị nào của Ban Chấp hành Trung ương Đảng đã xác định đường lối đấu tranh chống chiến lược “Chiến tranh cục bộ” của đế quốc Mỹ?",
         ["Hội nghị Trung ương lần thứ 11 (3/1965) và lần thứ 12 (12/1965)",
          "Hội nghị Bộ Chính trị tháng 1/1961 và tháng 2/1962",
          "Hội nghị Trung ương lần thứ 15 khóa II (1/1959)",
          "Hội nghị Trung ương lần thứ 21 khóa III (7/1973)"],
         "Trước việc Mỹ ồ ạt đưa quân viễn chinh vào miền Nam và đánh phá miền Bắc, Hội nghị Trung ương lần thứ 11 (3/1965) và lần thứ 12 (12/1965) (tr.100–102) đã phát động cuộc kháng chiến chống Mỹ, cứu nước trên phạm vi toàn quốc và vạch ra đường lối đánh bại chiến lược “Chiến tranh cục bộ”."),
        ("ch2", "Chống Chiến tranh cục bộ", "Giai đoạn 1965–1968, Đảng đã lãnh đạo nhân dân cả nước đánh bại chiến lược chiến tranh nào của đế quốc Mỹ?",
         ["Chiến lược “Chiến tranh cục bộ”",
          "Chiến lược “Chiến tranh đặc biệt”",
          "Chiến lược “Việt Nam hóa chiến tranh”",
          "Chiến lược “Chiến tranh đơn phương”"],
         "Nhớ mốc 4 chiến lược chiến tranh của Mỹ ở miền Nam: 1954–1960 Chiến tranh đơn phương → 1961–1965 Chiến tranh đặc biệt → 1965–1968 Chiến tranh cục bộ → 1969–1975 Việt Nam hóa chiến tranh."),
        ("ch2", "Chống Chiến tranh cục bộ", "Nhận định “Mặc dù đế quốc Mỹ đưa hàng chục vạn quân viễn chinh vào miền Nam, nhưng so sánh lực lượng giữa ta và địch vẫn không thay đổi lớn” được Đảng nêu ra khi đối phó với chiến lược nào?",
         ["Chiến lược “Chiến tranh cục bộ”",
          "Chiến lược “Chiến tranh đơn phương”",
          "Chiến lược “Chiến tranh đặc biệt”",
          "Chiến lược “Việt Nam hóa chiến tranh”"],
         "Trong Nghị quyết Hội nghị Trung ương 11 & 12 năm 1965 (tr.101), về Quyết tâm chiến lược chống “Chiến tranh cục bộ”, Đảng nhận định: dù Mỹ đưa hàng chục vạn quân viễn chinh vào miền Nam nhưng so sánh lực lượng giữa ta và địch vẫn không thay đổi lớn, nhân dân ta có cơ sở chắc chắn để giữ vững thế chủ động và đánh thắng Mỹ."),
        ("ch2", "Chống Chiến tranh cục bộ", "Phương châm chiến lược “Đánh lâu dài, dựa vào sức mình là chính, càng đánh càng mạnh” được Đảng xác định trong đường lối chống chiến lược chiến tranh nào của Mỹ?",
         ["Chiến lược “Chiến tranh cục bộ”",
          "Chiến lược “Chiến tranh đơn phương”",
          "Chiến lược “Chiến tranh đặc biệt”",
          "Chiến lược “Việt Nam hóa chiến tranh”"],
         "Tại Hội nghị Trung ương 11 & 12 (1965, tr.101–102) đề ra đường lối chống “Chiến tranh cục bộ”, Đảng xác định phương châm chiến lược: đánh lâu dài, dựa vào sức mình là chính, càng đánh càng mạnh, đồng thời cố gắng đến mức độ cao tập trung lực lượng của cả hai miền mở những cuộc tiến công lớn, tranh thủ thời cơ giành thắng lợi quyết định trong thời gian tương đối ngắn."),
        ("ch2", "Hiệp định Paris", "Quá trình đàm phán đi đến ký kết Hiệp định Paris về chấm dứt chiến tranh, lập lại hòa bình ở Việt Nam diễn ra trong thời gian nào?",
         ["Từ tháng 5/1968 đến tháng 1/1973",
          "Từ tháng 4/1972 đến tháng 1/1973",
          "Chỉ trong tháng 1/1973",
          "Từ năm 1970 đến tháng 1/1973"],
         "Sau thắng lợi Tết Mậu Thân 1968, Mỹ buộc phải ngồi vào bàn đàm phán tại Hội nghị Paris từ ngày 13/5/1968 (tr.107). Sau gần 5 năm đấu tranh ngoại giao kiên cường kết hợp thắng lợi “Điện Biên Phủ trên không” (12/1972), Hiệp định Paris chính thức được ký kết ngày 27/1/1973."),
        ("ch2", "Tổng tiến công Xuân 1975", "Phương châm “Thần tốc, táo bạo, bất ngờ, chắc thắng” thể hiện tinh thần và khí thế của quân dân ta trong chiến dịch nào?",
         ["Chiến dịch Hồ Chí Minh (4/1975)",
          "Chiến dịch Tây Nguyên (3/1975)",
          "Chiến dịch Huế – Đà Nẵng (3/1975)",
          "Chiến dịch Đường 9 – Nam Lào (1971)"],
         "Trên đà đại thắng Tây Nguyên và Huế – Đà Nẵng, ngày 6/4/1975 Đại tướng Võ Nguyên Giáp ra mệnh lệnh lịch sử “Thần tốc, thần tốc hơn nữa; táo bạo, táo bạo hơn nữa…” (tr.114), tạo nên khí thế “Thần tốc, táo bạo, bất ngờ, chắc thắng” cho Chiến dịch Hồ Chí Minh giải phóng Sài Gòn – Gia Định (26–30/4/1975)."),
        ("ch2", "Ý nghĩa chống Mỹ 1975", "Nội dung nào sau đây KHÔNG chính xác khi nói về ý nghĩa thắng lợi của cuộc kháng chiến chống Mỹ, cứu nước (1975)?",
         ["Chấm dứt 21 năm chiến đấu chống thực dân Pháp và đế quốc Mỹ xâm lược",
          "Kết thúc cuộc cách mạng dân tộc dân chủ nhân dân trên phạm vi cả nước",
          "Mở ra kỷ nguyên mới cho dân tộc: kỷ nguyên cả nước hòa bình, thống nhất, đi lên CNXH",
          "Nâng cao uy tín của Đảng và dân tộc Việt Nam trên trường quốc tế"],
         "Thắng lợi mùa Xuân 1975 kết thúc **21 năm** kháng chiến chống đế quốc Mỹ (1954–1975) và **30 năm** chiến tranh giải phóng dân tộc chống cả thực dân Pháp và đế quốc Mỹ (1945–1975), nên nói “21 năm chống Pháp và Mỹ” là sai con số lịch sử (tr.115)."),
        ("ch3", "Thống nhất đất nước 1975", "Hội nghị lần thứ 24 Ban Chấp hành Trung ương Đảng khóa III (8–9/1975) đã đề ra nhiệm vụ trọng tâm nào?",
         ["Hoàn thành thống nhất đất nước về mặt nhà nước",
          "Tổ chức Hội nghị hiệp thương chính trị hai miền tại Sài Gòn",
          "Xây dựng kinh tế thị trường định hướng XHCN trên cả nước",
          "Tiến hành công cuộc Đổi mới toàn diện đất nước"],
         "Ngay sau đại thắng mùa Xuân 1975, Hội nghị lần thứ 24 BCH Trung ương Đảng khóa III (8/1975, tr.118) chủ trương: hoàn thành thống nhất nước nhà về mặt nhà nước, đưa cả nước tiến nhanh, tiến mạnh, tiến vững chắc lên chủ nghĩa xã hội."),
        ("ch3", "Đại hội IV (1976)", "Đại hội đại biểu toàn quốc lần thứ IV của Đảng (12/1976) xác định đẩy mạnh công nghiệp hóa XHCN bằng cách ưu tiên phát triển ngành kinh tế nào?",
         ["Công nghiệp nặng",
          "Nông nghiệp",
          "Thương mại và dịch vụ",
          "Cả công nghiệp nặng, nông nghiệp và dịch vụ ngang nhau"],
         "Đại hội IV (12/1976, tr.121) xác định đẩy mạnh công nghiệp hóa XHCN bằng cách ưu tiên phát triển công nghiệp nặng một cách hợp lý trên cơ sở phát triển nông nghiệp và công nghiệp nhẹ."),
        ("ch3", "Đại hội V (1982)", "Điền từ còn thiếu trong quan điểm của Đảng tại Đại hội lần thứ V (3/1982): “Tập trung sức phát triển mạnh ……, coi …… là mặt trận hàng đầu”?",
         ["Nông nghiệp",
          "Công nghiệp nặng",
          "Văn hóa – giáo dục",
          "Thương mại – dịch vụ"],
         "Rút kinh nghiệm từ chặng đường 1976–1981, Đại hội V (3/1982, tr.126–127) điều chỉnh trọng tâm công nghiệp hóa trong chặng đường đầu tiên: tập trung sức phát triển mạnh nông nghiệp, coi nông nghiệp là mặt trận hàng đầu, đồng thời đẩy mạnh sản xuất hàng tiêu dùng."),
        ("ch3", "Giai đoạn 1975–1986", "Đặc điểm nào sau đây KHÔNG phải là hạn chế của kinh tế – xã hội Việt Nam sau 10 năm xây dựng CNXH (1975–1986)?",
         ["Dân số tăng nhanh",
          "Khủng hoảng kinh tế – xã hội kéo dài",
          "Sản xuất tăng chậm và không ổn định",
          "Lạm phát tăng cao và kéo dài"],
         "Sau 10 năm xây dựng CNXH (1975–1986), đất nước lâm vào khủng hoảng kinh tế – xã hội nghiêm trọng với các hạn chế chủ yếu: sản xuất tăng chậm, mất cân đối lớn, lạm phát phi mã kéo dài, đời sống nhân dân gặp nhiều khó khăn; “dân số tăng nhanh” không phải đặc trưng cốt lõi của khủng hoảng cơ chế quản lý giai đoạn này."),
        ("ch3", "Đại hội VI (1986)", "Đại hội đại biểu toàn quốc lần thứ VI của Đảng (12/1986) xác định phải tập trung thực hiện ba chương trình kinh tế lớn nào?",
         ["Lương thực – thực phẩm, hàng tiêu dùng và hàng xuất khẩu",
          "Nông nghiệp, lâm nghiệp và ngư nghiệp",
          "Công nghiệp nặng, giao thông vận tải và năng lượng",
          "Lương thực – thực phẩm, công nghiệp nặng và hàng xuất khẩu"],
         "Tại Đại hội VI (12/1986), Đảng xác định bố trí lại cơ cấu sản xuất, cơ cấu đầu tư và tập trung sức người, sức của thực hiện bằng được **ba chương trình kinh tế lớn**: lương thực – thực phẩm, hàng tiêu dùng và hàng xuất khẩu."),
        ("ch3", "Đại hội VI (1986)", "Đại hội lần thứ VI (1986) của Đảng đã đề ra chủ trương đổi mới kinh tế nào sau đây?",
         ["Thực hiện nhất quán chính sách phát triển nền kinh tế nhiều thành phần",
          "Đẩy mạnh hội nhập kinh tế quốc tế sâu rộng và toàn diện",
          "Đẩy mạnh phát triển kinh tế tri thức và chuyển đổi số",
          "Thực hiện nhất quán phát triển nền kinh tế kế hoạch hóa tập trung bao cấp"],
         "Đại hội VI (12/1986, tr.130) đánh dấu bước ngoặt đổi mới tư duy kinh tế: thực hiện nhất quán chính sách phát triển nhiều thành phần kinh tế, xóa bỏ cơ chế tập trung quan liêu, hành chính, bao cấp chuyển sang hạch toán kinh doanh XHCN."),
        ("ch3", "Đại hội VII (1991)", "Trong “Chiến lược ổn định và phát triển kinh tế – xã hội đến năm 2000” thông qua tại Đại hội VII (1991), Đảng xác định phấn đấu ra khỏi khủng hoảng vào năm nào?",
         ["Năm 2000",
          "Năm 2005",
          "Năm 2010",
          "Năm 2020"],
         "Tại Đại hội VII (6/1991, tr.137), lần đầu tiên Đảng thông qua “Chiến lược ổn định và phát triển kinh tế – xã hội đến năm 2000”, xác định mục tiêu tổng quát đến năm 2000 là ra khỏi khủng hoảng, ổn định tình hình kinh tế – xã hội và phấn đấu vượt qua tình trạng nước nghèo và kém phát triển."),
        ("ch3", "Cương lĩnh 1991", "Nội dung nào sau đây KHÔNG phải là một trong 6 đặc trưng của chủ nghĩa xã hội được Đại hội lần thứ VII (1991) thông qua?",
         ["Dân giàu, nước mạnh, dân chủ, công bằng, văn minh",
          "Do nhân dân lao động làm chủ",
          "Có nền kinh tế phát triển cao dựa trên lực lượng sản xuất hiện đại và chế độ công hữu về các tư liệu sản xuất chủ yếu",
          "Có nền văn hóa tiên tiến, đậm đà bản sắc dân tộc"],
         "Cương lĩnh năm 1991 (ĐH VII, tr.136) xác định **6 đặc trưng** của CNXH (chưa có đặc trưng “Dân giàu, nước mạnh, dân chủ, công bằng, văn minh” — đặc trưng này được bổ sung từ ĐH X năm 2006 và hoàn thiện trong 8 đặc trưng của Cương lĩnh 2011)."),
        ("ch3", "Cương lĩnh 1991", "Đặc trưng xây dựng CNXH “Có nền văn hóa tiên tiến, đậm đà bản sắc dân tộc” được thông qua lần đầu tiên tại Đại hội nào của Đảng?",
         ["Đại hội lần thứ VII (1991) của Đảng",
          "Đại hội lần thứ VIII (1996) của Đảng",
          "Đại hội lần thứ X (2006) của Đảng",
          "Đại hội lần thứ XI (2011) của Đảng"],
         "Trong Cương lĩnh xây dựng đất nước trong thời kỳ quá độ lên CNXH thông qua tại Đại hội VII (6/1991, tr.136), Đảng lần đầu tiên xác định một trong 6 đặc trưng cơ bản của xã hội XHCN ở nước ta là “Có nền văn hóa tiên tiến, đậm đà bản sắc dân tộc”."),
        ("ch3", "Hội nghị giữa nhiệm kỳ 1994", "Nội dung nào sau đây KHÔNG phải là một trong bốn nguy cơ mà Hội nghị đại biểu toàn quốc giữa nhiệm kỳ khóa VII (1/1994) chỉ ra?",
         ["Nguy cơ xuống cấp về văn hóa, đạo đức và lối sống",
          "Nguy cơ tụt hậu xa hơn về kinh tế so với nhiều nước trong khu vực và trên thế giới",
          "Nguy cơ chệch hướng xã hội chủ nghĩa",
          "Nguy cơ “diễn biến hòa bình” của các thế lực thù địch"],
         "Hội nghị đại biểu toàn quốc giữa nhiệm kỳ khóa VII (1/1994, tr.138, 203, 213) lần đầu chỉ rõ **4 nguy cơ lớn**: (1) tụt hậu xa hơn về kinh tế; (2) chệch hướng XHCN; (3) nạn tham nhũng và tệ quan liêu; (4) “diễn biến hòa bình” của các thế lực thù địch."),
        ("ch3", "Đối ngoại 1995", "Thành công nổi bật của ngoại giao Việt Nam trong năm 1995 là sự kiện nào sau đây?",
         ["Việt Nam chính thức gia nhập Hiệp hội các quốc gia Đông Nam Á (ASEAN)",
          "Việt Nam chính thức gia nhập Tổ chức Thương mại Thế giới (WTO)",
          "Việt Nam gia nhập Diễn đàn Hợp tác Kinh tế châu Á – Thái Bình Dương (APEC)",
          "Việt Nam trở thành thành viên chính thức của Liên Hợp Quốc"],
         "Năm 1995 ghi dấu hai mốc son ngoại giao lớn (tr.140): bình thường hóa, thiết lập quan hệ ngoại giao Việt Nam – Hoa Kỳ (11/7/1995) và trở thành thành viên đầy đủ thứ 7 của ASEAN (28/7/1995). (LHQ: 1977; APEC: 1998; WTO: chính thức 1/2007.)"),
        ("ch3", "Đối ngoại Đổi mới", "Sự kiện nào sau đây KHÔNG phải là thành tựu đối ngoại của Việt Nam trong giai đoạn 1986–1996?",
         ["Trở thành thành viên chính thức của Liên Hợp Quốc",
          "Bình thường hóa quan hệ với Trung Quốc (11/1991)",
          "Trở thành thành viên đầy đủ của ASEAN (7/1995)",
          "Thiết lập quan hệ ngoại giao với Hoa Kỳ (7/1995)"],
         "Trong giai đoạn 1986–1996 (tr.140), Việt Nam phá thế bao vây cấm vận với loạt dấu mốc lớn: bình thường hóa quan hệ với Trung Quốc (11/1991), thiết lập quan hệ ngoại giao với Hoa Kỳ (11/7/1995) và gia nhập ASEAN (28/7/1995). Còn Việt Nam đã trở thành thành viên Liên Hợp Quốc từ ngày 20/9/1977."),
        ("ch3", "Đại hội VIII (1996)", "Đại hội nào của Đảng nhận định nước ta đã ra khỏi khủng hoảng kinh tế – xã hội?",
         ["Đại hội lần thứ VIII (1996) của Đảng",
          "Đại hội lần thứ VII (1991) của Đảng",
          "Đại hội lần thứ VI (1986) của Đảng",
          "Đại hội lần thứ X (2006) của Đảng"],
         "Tổng kết 10 năm Đổi mới (1986–1996), Đại hội đại biểu toàn quốc lần thứ VIII (6/1996, tr.142) khẳng định: “Nước ta đã ra khỏi khủng hoảng kinh tế – xã hội, nhưng một số mặt còn chưa vững chắc”."),
        ("ch3", "Đại hội VIII (1996)", "Đại hội nào của Đảng chủ trương chuyển sang thời kỳ mới — đẩy mạnh công nghiệp hóa, hiện đại hóa đất nước?",
         ["Đại hội lần thứ VIII (1996) của Đảng",
          "Đại hội lần thứ VII (1991) của Đảng",
          "Đại hội lần thứ VI (1986) của Đảng",
          "Đại hội lần thứ X (2006) của Đảng"],
         "Sau khi ra khỏi khủng hoảng kinh tế – xã hội, Đại hội VIII (1996, tr.142–143) xác định nhiệm vụ đề ra cho chặng đường đầu của thời kỳ quá độ đã cơ bản hoàn thành, cho phép chuyển sang thời kỳ phát triển mới: đẩy mạnh công nghiệp hóa, hiện đại hóa đất nước."),
        ("ch3", "Đại hội VIII (1996)", "Vì sao Đảng xác định bắt đầu đẩy mạnh công nghiệp hóa, hiện đại hóa đất nước từ năm 1996?",
         ["Do Việt Nam đã thoát khỏi tình trạng khủng hoảng về kinh tế – xã hội",
          "Do Việt Nam đã hoàn thành công nghiệp hóa toàn diện",
          "Do kế hoạch bắt buộc đã đặt ra từ Đại hội VI",
          "Do Việt Nam vừa trải qua đủ 10 năm đổi mới"],
         "Theo nhận định của Đại hội VIII (6/1996, tr.142), cơ sở trực tiếp để nước ta chuyển sang thời kỳ đẩy mạnh công nghiệp hóa, hiện đại hóa đất nước từ năm 1996 là vì nước ta đã ra khỏi khủng hoảng kinh tế – xã hội, hoàn thành cơ bản nhiệm vụ chặng đường đầu của thời kỳ quá độ."),
        ("ch3", "Đại hội VIII (1996)", "Nội dung nào sau đây KHÔNG nằm trong 6 quan điểm về công nghiệp hóa, hiện đại hóa do Đại hội VIII (1996) của Đảng đề ra?",
         ["Công nghiệp hóa – hiện đại hóa nông nghiệp, nông thôn, lấy nông nghiệp là mặt trận hàng đầu",
          "Công nghiệp hóa, hiện đại hóa là sự nghiệp của toàn dân, của mọi thành phần kinh tế, trong đó kinh tế nhà nước giữ vai trò chủ đạo",
          "Lấy việc phát huy nguồn lực con người là yếu tố cơ bản cho sự phát triển nhanh và bền vững",
          "Khoa học và công nghệ là động lực của công nghiệp hóa, hiện đại hóa"],
         "Theo Giáo trình LSĐ (tr.143), 6 quan điểm CNH–HĐH của Đại hội VIII gồm: giữ vững độc lập tự chủ đi đôi với mở rộng hợp tác quốc tế; CNH–HĐH là sự nghiệp của toàn dân (kinh tế nhà nước chủ đạo); phát huy nguồn lực con người là yếu tố cơ bản; khoa học và công nghệ là động lực; lấy hiệu quả KT–XH làm tiêu chuẩn cơ bản; kết hợp kinh tế với quốc phòng – an ninh. Khẩu hiệu “coi nông nghiệp là mặt trận hàng đầu” là của Đại hội V (1982)."),
        ("ch3", "Hội nghị khóa VIII", "Trong nhiệm kỳ Đại hội VIII (1996), Hội nghị Trung ương nào ban hành Nghị quyết về “Định hướng chiến lược phát triển giáo dục – đào tạo trong thời kỳ CNH, HĐH và nhiệm vụ đến năm 2000”?",
         ["Hội nghị Trung ương lần thứ 2 khóa VIII (12/1996)",
          "Hội nghị Trung ương lần thứ 3 khóa VIII (6/1997)",
          "Hội nghị Trung ương lần thứ 5 khóa VIII (7/1998)",
          "Hội nghị Trung ương lần thứ 7 khóa VIII (8/1999)"],
         "Hội nghị Trung ương 2 khóa VIII (12/1996, tr.146) ban hành hai nghị quyết quan trọng về giáo dục – đào tạo và khoa học – công nghệ, khẳng định coi giáo dục – đào tạo cùng với khoa học và công nghệ là quốc sách hàng đầu."),
        ("ch3", "Hội nghị khóa VIII", "Trong nhiệm kỳ Đại hội VIII (1996), Hội nghị Trung ương nào thông qua Nghị quyết về xây dựng và phát triển nền văn hóa Việt Nam tiên tiến, đậm đà bản sắc dân tộc?",
         ["Hội nghị Trung ương lần thứ 5 khóa VIII (7/1998)",
          "Hội nghị Trung ương lần thứ 2 khóa VIII (12/1996)",
          "Hội nghị Trung ương lần thứ 3 khóa VIII (6/1997)",
          "Hội nghị Trung ương lần thứ 7 khóa VIII (8/1999)"],
         "Hội nghị Trung ương 5 khóa VIII (7/1998, tr.147) ban hành Nghị quyết về xây dựng và phát triển nền văn hóa Việt Nam tiên tiến, đậm đà bản sắc dân tộc — được ví như “Tuyên ngôn văn hóa” của Đảng trong thời kỳ CNH–HĐH, khẳng định văn hóa là nền tảng tinh thần của xã hội, vừa là mục tiêu vừa là động lực phát triển."),
        ("ch3", "Đại hội IX (2001)", "Mục tiêu chiến lược tạo nền tảng để đến năm 2020 nước ta cơ bản trở thành “một nước công nghiệp theo hướng hiện đại” được nêu trong Chiến lược 2001–2010 tại Đại hội nào?",
         ["Đại hội lần thứ IX (2001) của Đảng",
          "Đại hội lần thứ VII (1991) của Đảng",
          "Đại hội lần thứ VIII (1996) của Đảng",
          "Đại hội lần thứ X (2006) của Đảng"],
         "Đại hội IX (4/2001, tr.149) thông qua Chiến lược phát triển kinh tế – xã hội 10 năm 2001–2010 với mục tiêu đưa nước ta ra khỏi tình trạng kém phát triển và tạo nền tảng để đến năm 2020 nước ta cơ bản trở thành một nước công nghiệp theo hướng hiện đại."),
        ("ch3", "KTTT định hướng XHCN", "Nền kinh tế thị trường định hướng xã hội chủ nghĩa ở Việt Nam là nền kinh tế như thế nào?",
         ["Là một kiểu tổ chức kinh tế vừa tuân thủ theo quy luật của kinh tế thị trường vừa chịu sự dẫn dắt, chi phối bởi các nguyên tắc và bản chất của chủ nghĩa xã hội",
          "Là nền kinh tế tuân thủ hoàn toàn quy luật thị trường tự do, Nhà nước không can thiệp vào phân phối",
          "Là nền kinh tế mà Nhà nước đề ra toàn bộ chỉ tiêu, kế hoạch pháp lệnh thay cho quy luật cung – cầu",
          "Là một kiểu tổ chức kinh tế chỉ chịu sự chi phối của kế hoạch tập trung theo định hướng XHCN"],
         "Đại hội IX (2001, tr.150) xác định KTTT định hướng XHCN là mô hình kinh tế tổng quát của nước ta trong thời kỳ quá độ: vừa vận động theo quy luật kinh tế thị trường (cung – cầu, giá trị, cạnh tranh) vừa chịu sự quản lý của Nhà nước và dẫn dắt, chi phối bởi các nguyên tắc, bản chất của CNXH."),
        ("ch3", "Thành tựu Đổi mới", "Việt Nam đã ra khỏi tình trạng nước nghèo, kém phát triển, bước vào nhóm các nước có thu nhập trung bình từ năm nào?",
         ["Năm 2008",
          "Năm 2007",
          "Năm 2009",
          "Năm 2010"],
         "Theo Giáo trình LSĐ (tr.160, 213), nhờ thành tựu Đổi mới liên tục, đến năm 2008 Việt Nam đã chính thức ra khỏi tình trạng nước nghèo, kém phát triển, đứng vào nhóm các nước đang phát triển có thu nhập trung bình."),
        ("ch3", "Đại hội XI (2011)", "Nội dung nào sau đây KHÔNG phải là một trong ba bước đột phá chiến lược mà Đại hội XI (2011) của Đảng đề ra?",
         ["Chuyển mạnh về cải cách hành chính, đẩy mạnh đấu tranh phòng chống tham nhũng, lãng phí, tăng cường sự lãnh đạo của Đảng",
          "Hoàn thiện thể chế kinh tế thị trường định hướng XHCN, trọng tâm là tạo lập môi trường cạnh tranh bình đẳng và cải cách hành chính",
          "Phát triển nhanh nguồn nhân lực, nhất là nguồn nhân lực chất lượng cao gắn với đổi mới căn bản nền giáo dục và ứng dụng khoa học, công nghệ",
          "Xây dựng hệ thống kết cấu hạ tầng đồng bộ, với một số công trình hiện đại, tập trung vào hệ thống giao thông và hạ tầng đô thị lớn"],
         "Chiến lược phát triển KT–XH 2011–2020 tại Đại hội XI (tr.177) xác định **3 đột phá chiến lược**: (1) Hoàn thiện thể chế KTTT định hướng XHCN; (2) Phát triển nhanh nguồn nhân lực chất lượng cao; (3) Xây dựng hệ thống kết cấu hạ tầng đồng bộ. Nội dung phòng chống tham nhũng và tăng cường lãnh đạo của Đảng thuộc công tác xây dựng Đảng, không phải 1 trong 3 đột phá chiến lược."),
        ("ch3", "Cương lĩnh 2011", "Điền từ còn thiếu trong bài học kinh nghiệm về sự lãnh đạo của Đảng: “Sự lãnh đạo đúng đắn của Đảng là nhân tố …… thắng lợi của cách mạng Việt Nam”?",
         ["Hàng đầu quyết định",
          "Hàng đầu bảo đảm",
          "Đặc biệt quyết định",
          "Quan trọng quyết định"],
         "Cương lĩnh 2011 và Giáo trình LSĐ (tr.4, 12, 31) khẳng định nguyên văn bài học kinh nghiệm lớn: “Sự lãnh đạo đúng đắn của Đảng là nhân tố hàng đầu quyết định thắng lợi của cách mạng Việt Nam”."),
        ("ch3", "Đại hội XIII (2021)", "Đại hội đại biểu toàn quốc lần thứ XIII của Đảng diễn ra vào thời gian nào?",
         ["Tháng 1 năm 2021",
          "Tháng 2 năm 2021",
          "Tháng 3 năm 2021",
          "Tháng 4 năm 2021"],
         "Đại hội đại biểu toàn quốc lần thứ XIII của Đảng Cộng sản Việt Nam diễn ra từ ngày 25/1 đến ngày 1/2/2021 tại Thủ đô Hà Nội (khai mạc tháng 1/2021)."),
        ("ch3", "Đại hội XIII (2021)", "Tại Đại hội lần thứ XIII (2021), Đảng xác định mục tiêu phấn đấu đến năm 2025 (kỷ niệm 50 năm giải phóng hoàn toàn miền Nam, thống nhất đất nước) Việt Nam sẽ đạt mức nào?",
         ["Là nước đang phát triển, có công nghiệp theo hướng hiện đại, vượt qua mức thu nhập trung bình thấp",
          "Là nước đang phát triển, có công nghiệp hiện đại, thu nhập trung bình cao",
          "Trở thành nước phát triển, thu nhập cao",
          "Trở thành nước phát triển, thu nhập thấp"],
         "Đại hội XIII (2021) xác định 3 mốc mục tiêu chiến lược: đến **2025** là nước đang phát triển, có công nghiệp theo hướng hiện đại, vượt qua mức thu nhập trung bình thấp; đến **2030** có công nghiệp hiện đại, thu nhập trung bình cao; đến **2045** trở thành nước phát triển, thu nhập cao."),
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
