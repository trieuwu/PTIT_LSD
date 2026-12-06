"""
ETL Pipeline: Extract structured flashcards from LSĐ.docx.

Design principles:
- Zero-loss extraction: every non-empty paragraph in LSĐ.docx is tracked and
  preserved verbatim (sourceParagraphs) so learners can double-check facts
  against the official textbook PDF without distortion.
- Smart yellow-highlight boundary repair: fixes accidental 1-char Word
  highlighting slips (e.g., "của Đản" + "g" -> "của Đảng") while ignoring
  accidental highlights on numbering/punctuation.
- Clean classification into three study-friendly card types:
  1. "cloze"   - Yellow-highlighted key phrases from the author.
  2. "qa"      - Explicit Q&A pairs, definition/colon statements, or grouped lists.
  3. "concept" - Historical events / factual statements with auto-generated prompt cues.
"""

from __future__ import annotations

import json
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
NS = {"w": W_NS}

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DOCX = REPO_ROOT / "LSĐ.docx"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
WEB_PUBLIC_DATA = REPO_ROOT / "web" / "public" / "data"

CHAPTER_META = {
    "ch1": {
        "id": "ch1",
        "code": "Chương I",
        "title": "Nhập môn & Đảng lãnh đạo đấu tranh giành chính quyền (1930–1945)",
        "color": "#FF8FAB",
        "emoji": "🌱",
    },
    "ch2": {
        "id": "ch2",
        "code": "Chương II",
        "title": "Đảng lãnh đạo hai cuộc kháng chiến (1945–1975)",
        "color": "#FFB703",
        "emoji": "🔥",
    },
    "ch3": {
        "id": "ch3",
        "code": "Chương III",
        "title": "Xây dựng CNXH, Đổi mới & Tổng hợp các kỳ Đại hội (1975–nay)",
        "color": "#4CC9F0",
        "emoji": "🚀",
    },
}


@dataclass
class Run:
    text: str
    highlight: str | None = None
    bold: bool = False
    italic: bool = False
    color: str | None = None


@dataclass
class RawParagraph:
    index: int  # 0-based index among non-empty paragraphs
    xml_index: int
    text: str
    runs: list[Run]
    num_id: str | None = None
    ilvl: str | None = None
    style: str | None = None


@dataclass
class Span:
    start: int
    end: int
    text: str
    kind: str = "yellow"  # yellow | red


def is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def normalize_spaces(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()


def read_docx_paragraphs(docx_path: Path) -> list[RawParagraph]:
    with zipfile.ZipFile(docx_path) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))

    paragraphs: list[RawParagraph] = []
    non_empty_idx = 0

    for xml_idx, p in enumerate(root.findall(".//w:p", NS)):
        ppr = p.find("w:pPr", NS)
        num_id = None
        ilvl = None
        pstyle = None
        if ppr is not None:
            st = ppr.find("w:pStyle", NS)
            if st is not None:
                pstyle = st.attrib.get(W + "val")
            numpr = ppr.find("w:numPr", NS)
            if numpr is not None:
                ni = numpr.find("w:numId", NS)
                il = numpr.find("w:ilvl", NS)
                if ni is not None:
                    num_id = ni.attrib.get(W + "val")
                if il is not None:
                    ilvl = il.attrib.get(W + "val")

        runs: list[Run] = []
        for r in p.findall(".//w:r", NS):
            txt = "".join(t.text or "" for t in r.findall("w:t", NS))
            if not txt:
                continue
            rpr = r.find("w:rPr", NS)
            hl = None
            bold = False
            italic = False
            color = None
            if rpr is not None:
                h_el = rpr.find("w:highlight", NS)
                if h_el is not None:
                    val = h_el.attrib.get(W + "val")
                    if val in ("yellow", "red"):
                        hl = val
                b_el = rpr.find("w:b", NS)
                if b_el is not None:
                    bold = b_el.attrib.get(W + "val") not in ("0", "false")
                i_el = rpr.find("w:i", NS)
                if i_el is not None:
                    italic = i_el.attrib.get(W + "val") not in ("0", "false")
                c_el = rpr.find("w:color", NS)
                if c_el is not None:
                    color = c_el.attrib.get(W + "val")
            runs.append(Run(text=txt, highlight=hl, bold=bold, italic=italic, color=color))

        full_text = "".join(r.text for r in runs).strip()
        if not full_text:
            continue

        paragraphs.append(
            RawParagraph(
                index=non_empty_idx,
                xml_index=xml_idx,
                text=full_text,
                runs=runs,
                num_id=num_id,
                ilvl=ilvl,
                style=pstyle,
            )
        )
        non_empty_idx += 1

    return paragraphs


def extract_clean_text_and_spans(runs: list[Run], strip_prefix: str | None = None) -> tuple[str, list[Span]]:
    """
    Build cleaned text and exact character offsets of yellow/red highlights,
    repaired to whole Vietnamese word boundaries.
    """
    # Build raw text and character-level highlight array
    chars: list[str] = []
    tags: list[str | None] = []
    for r in runs:
        for ch in r.text:
            chars.append(ch)
            tags.append(r.highlight)

    raw_text = "".join(chars)

    # Optionally strip leading chapter marker (e.g., "Chương I" glued to "1.")
    start_trim = 0
    if strip_prefix and raw_text.startswith(strip_prefix):
        start_trim = len(strip_prefix)

    # Trim leading/trailing whitespace while tracking indices
    while start_trim < len(raw_text) and raw_text[start_trim].isspace():
        start_trim += 1
    end_trim = len(raw_text)
    while end_trim > start_trim and raw_text[end_trim - 1].isspace():
        end_trim -= 1

    chars = chars[start_trim:end_trim]
    tags = tags[start_trim:end_trim]

    # Collapse repeated internal spaces while preserving tags
    norm_chars: list[str] = []
    norm_tags: list[str | None] = []
    prev_space = False
    for ch, tg in zip(chars, tags):
        if ch in (" ", "\t", "\xa0"):
            if prev_space:
                continue
            norm_chars.append(" ")
            norm_tags.append(tg)
            prev_space = True
        else:
            norm_chars.append(ch)
            norm_tags.append(tg)
            prev_space = False

    text = "".join(norm_chars)

    # Group contiguous spans of the same highlight kind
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

    # Merge yellow spans separated only by whitespace/punctuation (<= 2 chars)
    merged: list[Span] = []
    for sp in raw_spans:
        if (
            merged
            and merged[-1].kind == sp.kind
            and sp.start - merged[-1].end <= 2
            and all(not is_word_char(c) for c in text[merged[-1].end : sp.start])
        ):
            merged[-1] = Span(
                start=merged[-1].start,
                end=sp.end,
                text=text[merged[-1].start : sp.end],
                kind=sp.kind,
            )
        else:
            merged.append(sp)

    # Repair word boundaries & filter out degenerate highlights (pure numbers/symbols)
    cleaned: list[Span] = []
    for sp in merged:
        s, e = sp.start, sp.end
        # Trim leading/trailing whitespace and stray punctuation
        while s < e and text[s] in " \t,.;:=>“”\"'()":
            s += 1
        while e > s and text[e - 1] in " \t,.;:=>“”\"'()":
            e -= 1
        if s >= e:
            continue

        # Expand left if we sliced in the middle of a word
        while s > 0 and is_word_char(text[s - 1]) and is_word_char(text[s]):
            s -= 1
        # Expand right if we sliced in the middle of a word
        while e < n and is_word_char(text[e - 1]) and is_word_char(text[e]):
            e += 1

        seg = text[s:e].strip()
        # Ignore lone numbering like "5" or "5." or arrows or single non-meaningful char
        if not seg or re.fullmatch(r"[\d.\s=>:-]+", seg) or len(seg) < 2:
            continue
        # Ignore pure list number prefixes like "5." or "12."
        if re.fullmatch(r"\d+\.?", seg):
            continue

        # Avoid overlapping with previous cleaned span
        if cleaned and s <= cleaned[-1].end:
            prev = cleaned[-1]
            if prev.kind == sp.kind:
                ns_end = max(prev.end, e)
                cleaned[-1] = Span(start=prev.start, end=ns_end, text=text[prev.start : ns_end], kind=prev.kind)
                continue
            s = prev.end
            if s >= e:
                continue
            seg = text[s:e].strip()

        cleaned.append(Span(start=s, end=e, text=seg, kind=sp.kind))

    return text, cleaned


def extract_search_keywords(text: str, spans: list[Span], section: str) -> list[str]:
    """Generate high-signal search keywords for quick textbook PDF fact-checking."""
    keywords: list[str] = []

    def add_kw(kw: str) -> None:
        k = normalize_spaces(kw.replace("\n", " ")).strip(".,;:()\"“”'?!=> ")
        if len(k) < 3:
            return
        if len(k) > 48:
            words = k.split()
            k = " ".join(words[:6])
        if k.lower() not in {x.lower() for x in keywords}:
            keywords.append(k)

    # 1. Yellow highlight snippets (short & sharp)
    for sp in spans:
        if sp.kind == "yellow":
            add_kw(sp.text)
            if len(keywords) >= 2:
                break

    # 2. Historical dates / years / congresses / conferences (stop cleanly at punctuation/newline/colon)
    date_matches = re.findall(
        r"(?:\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{1,2}[-/]\d{4}|Đại hội\s+[^\n.,;:?!=>()]{2,28}|Hội nghị\s+[^\n.,;:?!=>()]{2,30}|Chiến dịch\s+[^\n.,;:?!=>()]{2,24}|Hiệp định\s+[^\n.,;:?!=>()]{2,24}|Cương lĩnh\s+[^\n.,;:?!=>()]{2,24}|Luận cương\s+[^\n.,;:?!=>()]{2,24})",
        text,
        flags=re.IGNORECASE,
    )
    for m in date_matches:
        # Trim at word boundary if trailing word looks truncated
        m_clean = m.strip()
        if m_clean.lower().endswith(" nào"):
            continue
        add_kw(m_clean)
        if len(keywords) >= 4:
            break

    # 3. Quoted phrases (often exact textbook quotes!)
    quotes = re.findall(r"[“\"]([^”\"]{6,60})[”\"]", text)
    for q in quotes:
        add_kw(q)
        if len(keywords) >= 5:
            break

    # 4. Fallback: clean first phrase of text or section
    if not keywords:
        cleaned = re.sub(r"^\d+\.\s*", "", text)
        add_kw(cleaned)
    if len(keywords) < 2 and section:
        sec_clean = re.sub(r"^\d+\.\s*", "", section)
        add_kw(sec_clean)

    return keywords[:5]


def generate_prompt_for_non_cloze(text: str, section: str) -> tuple[str, str, str]:
    """
    Create (card_type, front_prompt, back_answer) for paragraphs without yellow highlights.
    Always keeps back_answer faithful to the original text.
    """
    cleaned = re.sub(r"^\d+\.\s*", "", text).strip()

    # Case A: "Topic => Explanation"
    if "=>" in cleaned:
        parts = cleaned.split("=>", 1)
        left = parts[0].strip(" :.-")
        right = parts[1].strip(" :.-")
        if len(left) >= 4 and len(right) >= 2:
            left_cap = left[0].upper() + left[1:]
            return ("qa", f"{left_cap} — Nội dung / đáp án là gì?", cleaned)

    # Case B: "Concept: Definition" where left side is concise
    colon_match = re.match(r"^([^:]{4,75}):\s*(.+)$", cleaned)
    if colon_match:
        left = colon_match.group(1).strip()
        right = colon_match.group(2).strip()
        # Avoid splitting if left is a quote or long sentence
        if len(right) >= 4 and not left.startswith("“"):
            left_cap = left[0].upper() + left[1:]
            return ("qa", f"{left_cap}?", cleaned)

    # Case C: Starts with a date/period (e.g. "Ngày 6-1-1946, ...", "Tháng 5-1945, ...", "Năm 1943, ...")
    date_prefix = re.match(
        r"^((?:Ngày|Từ ngày|Đêm|Sáng|Cuối|Đầu|Giữa|Tháng|Năm|Sau)\s+[^,;]{3,42})[,:]\s*(.+)$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if date_prefix:
        when = date_prefix.group(1).strip()
        return ("concept", f"Sự kiện lịch sử gắn với mốc: {when}?", cleaned)

    # Case D: Named historical event / document / conference
    entity_match = re.match(
        r"^((?:Đại hội|Hội nghị|Chiến thắng|Chiến dịch|Cương lĩnh|Luận cương|Chính cương|Nghị quyết|Chỉ thị|Lời kêu gọi|Hiệp định|Hiệp ước|Quốc hội|Mặt trận|Đảng Cộng sản|Cách mạng Tháng Tám)[^,.;:]{2,55})",
        cleaned,
        flags=re.IGNORECASE,
    )
    if entity_match:
        subject = entity_match.group(1).strip()
        if len(subject) < len(cleaned) - 8:
            return ("concept", f"Trình bày nội dung trọng tâm về: {subject}", cleaned)

    # Case E: Fallback with section cue
    short_hint = " ".join(cleaned.split()[:7])
    cue = f"[{section}] " if section else ""
    return ("concept", f"{cue}Nhớ lại nội dung: “{short_hint}...”", cleaned)


def build_deck(paragraphs: list[RawParagraph]) -> tuple[dict[str, Any], dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    structural_paragraphs: list[dict[str, Any]] = []
    covered_indices: set[int] = set()

    current_chapter = "ch1"
    current_section = "Nhập môn Khoa học Lịch sử Đảng"

    # Helper to create and register a card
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
        tags: list[str] | None = None,
        bullets: list[str] | None = None,
    ) -> None:
        card_num = len(cards) + 1
        yellow_highlights = [
            {"start": s.start, "end": s.end, "text": s.text, "kind": s.kind}
            for s in spans
        ]
        keywords = extract_search_keywords(source_text, spans, section)
        card_tags = list(tags or [])
        if any(s.kind == "yellow" for s in spans) and "bôi-vàng" not in card_tags:
            card_tags.append("bôi-vàng")
        if any(s.kind == "red" for s in spans) and "bôi-đỏ" not in card_tags:
            card_tags.append("bôi-đỏ")

        cards.append(
            {
                "id": f"lsd-{card_num:03d}",
                "order": card_num,
                "chapterId": chapter_id,
                "chapterCode": CHAPTER_META[chapter_id]["code"],
                "section": section,
                "type": card_type,
                "front": front,
                "back": back,
                "sourceText": source_text,
                "bullets": bullets or [],
                "highlights": yellow_highlights,
                "hasYellowHighlight": any(s.kind == "yellow" for s in spans),
                "searchKeywords": keywords,
                "tags": card_tags,
                "sourceParagraphs": source_indices,
            }
        )
        covered_indices.update(source_indices)

    # Pre-clean all paragraphs
    cleaned_items: list[tuple[RawParagraph, str, list[Span]]] = []
    for p in paragraphs:
        strip_prefix = "Chương I" if p.index == 0 and p.text.startswith("Chương I1.") else None
        txt, spans = extract_clean_text_and_spans(p.runs, strip_prefix=strip_prefix)
        cleaned_items.append((p, txt, spans))

    # Pure structural header patterns (update chapter/section without making an empty card)
    section_only_indices = {
        218,  # Chương II.
        219,  # Tình hình Việt Nam sau Cách mạng Tháng Tám
        321,  # Kinh nghiệm của Đảng về lãnh đạo kháng chiến
        330,  # Sau hiệp định giơ ne vơ:
        333,  # Miền Bắc:
        342,  # Ở miền Nam, từ năm 1954,
        356,  # Miền bắc
        359,  # Về đường lối chung của cách mạng Việt Nam:
        362,  # Về vị trí, vai trò, nhiệm vụ cụ thể
        374,  # Ở miền Nam, từ năm 1961
        416,  # chương 3
        110,  # 38. Nội dung cơ bản của Cương lĩnh chính trị đầu tiên của Đảng
        112,  # Nội dung:
        121,  # 39. Ý nghĩa lịch sử của việc thành lập Đảng Cộng Sản
        126,  # 40. Lãnh đạo quá trình đấu tranh giành chính quyền 1930-1945
        128,  # Luận cương chính trị của Đảng Cộng sản Đông Dương, tháng 10-1930
        131,  # Nội dung luận cương chính trị Tháng 10
        152,  # 41. Phong trào dân chủ 1936-1939
        197,  # 42. Tính chất, ý nghĩa của CM T8
        69,   # 35. Các phong trào yêu nước trước khi có Đảng
        70,   # Khuynh hướng phong kiến:
        73,   # Khuynh hướng dân chủ tư sản:
        81,   # 36. Nguyễn Ái Quốc chuẩn bị điều kiện để thành lập Đảng
        98,   # 37. Các tổ chức cộng sản ra đời:
        23,   # 14. Phương pháp nghiên cứu
    }

    # Grouped list sections: heading index -> list of child indices that belong together as 1 cohesive card
    grouped_lists: dict[int, tuple[str, list[int]]] = {
        11: ("Chức năng của khoa học Lịch sử Đảng là gì?", [11, 12, 13, 14, 15]),
        17: ("Các nhiệm vụ của khoa học Lịch sử Đảng là gì?", [17, 18, 19, 20, 21]),
        48: ("Chính sách cai trị của thực dân Pháp tại Việt Nam (Chính trị, Kinh tế, Văn hóa)?", [48, 49, 50, 51, 52, 53, 54, 55]),
        65: ("Hai mâu thuẫn cơ bản trong xã hội Việt Nam thuộc địa nửa phong kiến là gì?", [65, 66, 67, 68]),
        199: ("Tại sao nói Cách mạng Tháng Tám là một cuộc cách mạng giải phóng dân tộc điển hình?", [199, 200, 201, 202, 203, 204, 205]),
        206: ("Ý nghĩa lịch sử của Cách mạng Tháng Tám năm 1945?", [206, 207, 208, 209, 210]),
        211: ("Các bài học kinh nghiệm của Cách mạng Tháng Tám năm 1945?", [211, 212, 213, 214, 215, 216, 217]),
    }

    # Explicit multi-paragraph merges (continuations, split sentences, explicit Q&A pairs)
    explicit_merges: dict[int, tuple[str | None, list[int]]] = {
        0: (None, [0, 1]),          # "1. Lịch sử Đảng => ..." + "hay nghiên cứu..."
        35: (None, [35, 36, 37]),   # Điều lệ Đảng + đầu tiên 1930 + chính thức 2/1951
        57: (None, [57, 58, 59]),   # VN thuộc địa nửa PK + cơ cấu giai cấp thay đổi
        74: (None, [74, 75]),       # Phong trào Đông Du + 1912 Quang phục hội
        77: (None, [77, 78, 79, 80]), # VN Quốc Dân Đảng + Yên Bái + nguyên nhân thất bại
        99: ("Các tổ chức cộng sản ra đời từ những tổ chức tiền thân nào?", [99, 100]),
        104: (None, [104, 105]),    # Tân Việt -> Đông Dương CS Liên đoàn
        106: (None, [106, 107, 108, 109]),  # Hội nghị hợp nhất + các văn kiện + 24-2-1930
        129: (None, [129, 130]),    # Hội nghị TW 1 (10/1930) + bầu Trần Phú
        138: (None, [138, 139]),    # 18-11-1930 Hội phản đế Đồng minh + ý nghĩa
        147: (None, [147, 148, 149]),  # Đại hội I Ma Cao + Lê Hồng Phong TBT
        155: (None, [155, 156]),    # Mặt trận nhân dân Pháp -> Chính phủ Mặt trận ND Pháp
        157: (None, [157, 158, 159]),  # Hội nghị Thượng Hải 26-7-1936 + nhiệm vụ + hình thức đấu tranh
        161: (None, [161, 162, 163]),  # Cuốn Vấn đề dân cày (1938) bị ngắt dòng
        167: (None, [167, 168]),    # Hội nghị TW 11/1939 tại Bà Điểm
        169: (None, [169, 170]),    # Hội nghị 11/1940 + nhận xét so với 1939
        171: (None, [171, 172, 173]),  # Hội nghị TW 8 (5/1941) + bầu Trường Chinh
        186: (None, [186, 187]),    # Chỉ thị Nhật-Pháp bắn nhau 12-3-1945 + kẻ thù duy nhất
        192: (None, [192, 193]),    # Hội nghị toàn quốc Tân Trào 14-15/8/1945
        194: (None, [194, 195]),    # Đại hội quốc dân Tân Trào 16-8-1945
        231: (None, [231, 232, 233]),  # Chỉ thị Kháng chiến kiến quốc 25-11-1945
        248: (None, [248, 249]),    # Hiệp ước Trùng Khánh 28-2-1946 + nhận xét
        267: (None, [267, 268]),    # Thu Đông 1947 + nhiệm vụ quân sự
        280: (None, [280, 281, 282]),  # Kế hoạch Rơve + Chiến dịch Biên giới Thu Đông 1950
        283: (None, [283, 284, 285, 286, 287]),  # Đại hội II (2/1951) bối cảnh & đổi tên Đảng
        295: (None, [295, 296]),    # Câu bị ngắt giữa chữ "thân" / "sĩ"
        298: (None, [298, 299]),    # Đại hội II bầu HCM & Trường Chinh
        308: (None, [308, 309]),    # Tập đoàn cứ điểm ĐBP + chủ trương Đông Xuân 53-54
        311: (None, [311, 312]),    # Phong trào quần chúng chi viện ĐBP
        315: (None, [315, 316]),    # Hội nghị Giơnevơ + ký 21-7-1954
        317: (None, [317, 318]),    # Mỹ ép Pháp đưa Ngô Đình Diệm
        319: (None, [319, 320]),    # Tuyên bố cuối cùng Giơnevơ + ý nghĩa pháp lý
        353: (None, [353, 354]),    # Mặt trận DTGPMNVN 20-12-1960
        375: (None, [375, 376, 377]),  # Chiến tranh đặc biệt + công thức
        384: (None, [384, 385]),    # Hội nghị TW 9 (12-1963)
        386: (None, [386, 387]),    # Chiến tranh cục bộ
        396: (None, [396, 397]),    # Tết Mậu Thân 1968 + đàm phán Paris
        400: (None, [400, 401, 402]),  # Phá hoại miền Bắc lần 2 + ĐBP trên không
        404: (None, [404, 405]),    # Việt Nam hóa chiến tranh
        413: (None, [413, 414, 415]),  # Đại hội IV khẳng định thắng lợi chống Mỹ
        421: (None, [421, 422, 423]),  # Đại hội IV thời gian, địa điểm, Lê Duẩn TBT
        425: (None, [425, 426, 427]),  # Tổng kết chống Mỹ -> Đại hội toàn thắng
        430: (None, [430, 431, 432, 433]),  # Đại hội V thời gian, bối cảnh, bầu Lê Duẩn
        435: (None, [435, 436]),    # Tóm tắt Đại hội II - đại hội kháng chiến kiến quốc
        444: (None, [444, 445, 446]),  # Tóm tắt Đại hội III
        452: (None, [452, 453, 454, 455]),  # Tóm tắt Đại hội IV
        457: (None, [457, 458, 459]),  # Tóm tắt Đại hội V
        467: (None, [467, 468, 469]),  # Đại hội VI - 1986
        474: (None, [474, 475]),    # Đại hội VII - 1991
        481: (None, [481, 482]),    # Hội nghị toàn quốc Tân Trào (phần ôn tổng hợp cuối)
        483: (None, [483, 484]),    # Đại hội quốc dân Tân Trào (phần ôn tổng hợp cuối)
        494: (None, [494, 495]),    # Tổ chức mặt trận đầu tiên: Hội phản đế Đồng minh 1930
        # Explicit Q&A pairs at the end of the file
        498: ("Hội nghị toàn xứ Đảng bộ Nam Kỳ (ngày 25/10/1945) đã quyết định điều gì?", [498, 499]),
        500: ("Sách lược ngoại giao của Đảng và Chính phủ đối với nước Việt Nam Dân chủ Cộng hòa trong giai đoạn từ tháng 9-1945 đến trước tháng 3-1946 là gì?", [500, 501]),
        502: ("Một trong những nội dung của bản Hiệp định sơ bộ được Hồ Chí Minh ký kết với Pháp ngày 6/3/1946 là gì?", [502, 503]),
        507: ('Đại hội đại biểu toàn quốc lần thứ mấy của Đảng đưa ra mục tiêu đối ngoại: "Việt Nam là bạn, đối tác tin cậy và thành viên có trách nhiệm trong cộng đồng quốc tế..."?', [507, 508]),
        509: ('Đại hội Đảng nào đã đưa ra phương châm đối ngoại "Việt Nam sẵn sàng là bạn, là đối tác tin cậy của các nước trong cộng đồng quốc tế, phấn đấu vì hòa bình, độc lập, phát triển"?', [509, 510]),
        517: ('"Tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh, phòng chống tham nhũng" được trình bày trong hội nghị nào?', [517, 518]),
    }

    # Build quick lookup of indices consumed by grouped_lists or explicit_merges
    consumed_by_group: set[int] = set()
    for grp_indices in [v[1] for v in grouped_lists.values()] + [v[1] for v in explicit_merges.values()]:
        consumed_by_group.update(grp_indices[1:])

    def combine_indices(indices: list[int]) -> tuple[str, list[Span], list[str]]:
        """Combine multiple paragraphs preserving exact highlight offsets."""
        combined_text = ""
        combined_spans: list[Span] = []
        bullet_lines: list[str] = []

        for k, idx in enumerate(indices):
            _, txt, spans = cleaned_items[idx]
            bullet_lines.append(txt)
            # Determine joiner: keep smooth space for broken sentence (295+296), newline otherwise
            if k == 0:
                offset = 0
                combined_text = txt
            elif indices == [295, 296] or indices == [161, 162, 163]:
                sep = " "
                offset = len(combined_text) + len(sep)
                combined_text += sep + txt
            else:
                sep = "\n"
                offset = len(combined_text) + len(sep)
                combined_text += sep + txt

            for sp in spans:
                combined_spans.append(
                    Span(
                        start=sp.start + offset,
                        end=sp.end + offset,
                        text=sp.text,
                        kind=sp.kind,
                    )
                )
        return combined_text, combined_spans, bullet_lines

    for i, (p, txt, spans) in enumerate(cleaned_items):
        # Update chapter tracking
        if i == 218:
            current_chapter = "ch2"
            current_section = "Tình hình Việt Nam sau Cách mạng Tháng Tám"
        elif i == 416:
            current_chapter = "ch3"
            current_section = "Đất nước thống nhất & Quá độ lên CNXH (sau 1975)"

        # Update section tracking for key milestones
        if i in section_only_indices:
            if i not in (218, 416, 112):
                clean_sec = re.sub(r"^\d+\.\s*", "", txt).rstrip(":.").strip()
                if clean_sec:
                    current_section = clean_sec
            structural_paragraphs.append(
                {"index": i, "text": txt, "chapterId": current_chapter}
            )
            covered_indices.add(i)
            continue

        # Also update section label organically when entering big sub-topics
        if i == 25:
            current_section = "Khái niệm văn kiện Đảng"
        elif i == 42:
            current_section = "Bối cảnh lịch sử thế giới & Việt Nam trước khi có Đảng"
        elif i == 257:
            current_section = "Toàn quốc kháng chiến chống thực dân Pháp (1946–1950)"
        elif i == 283:
            current_section = "Đại hội II & Chiến thắng Điện Biên Phủ (1951–1954)"
        elif i == 357:
            current_section = "Đại hội III & Hai chiến lược cách mạng (1960–1965)"
        elif i == 386:
            current_section = "Chống Chiến tranh cục bộ, Việt Nam hóa & Đại thắng 1975"
        elif i == 421:
            current_section = "Đại hội IV (1976) & Đại hội V (1982)"
        elif i == 434:
            current_section = "Ôn tập tổng hợp các kỳ Đại hội Đảng (I – VII)"
        elif i == 467:
            current_section = "Đại hội VI (1986) – Đổi mới & Đại hội VII (1991)"
        elif i == 488:
            current_section = "Hệ thống Mặt trận & Câu hỏi ôn nhanh tổng hợp"

        if i in consumed_by_group:
            continue

        # 1. Grouped list cards
        if i in grouped_lists:
            prompt_q, idxs = grouped_lists[i]
            combined_text, combined_spans, lines = combine_indices(idxs)
            # Remove the heading line from bullets display
            body_bullets = lines[1:] if len(lines) > 1 else lines
            card_type = "qa"
            push_card(
                chapter_id=current_chapter,
                section=current_section,
                card_type=card_type,
                front=prompt_q,
                back=combined_text,
                source_text=combined_text,
                spans=combined_spans,
                source_indices=idxs,
                tags=["tổng-hợp"],
                bullets=body_bullets,
            )
            continue

        # 2. Explicit merged cards (Q&A pairs or multi-line continuations)
        if i in explicit_merges:
            custom_q, idxs = explicit_merges[i]
            combined_text, combined_spans, lines = combine_indices(idxs)
            if custom_q:
                # For explicit Q&A pairs at the end, back is the answer part (keep full sourceText too)
                if i in (498, 500, 502, 507, 509, 517):
                    ans_text = "\n".join(lines[1:]).lstrip("=> ").strip()
                    push_card(
                        chapter_id=current_chapter,
                        section=current_section,
                        card_type="qa",
                        front=custom_q,
                        back=ans_text,
                        source_text=combined_text,
                        spans=combined_spans,
                        source_indices=idxs,
                        tags=["hỏi-đáp"],
                    )
                else:
                    push_card(
                        chapter_id=current_chapter,
                        section=current_section,
                        card_type="qa",
                        front=custom_q,
                        back=combined_text,
                        source_text=combined_text,
                        spans=combined_spans,
                        source_indices=idxs,
                        tags=["tổng-hợp"],
                        bullets=lines,
                    )
            else:
                has_yellow = any(s.kind == "yellow" for s in combined_spans)
                if has_yellow:
                    push_card(
                        chapter_id=current_chapter,
                        section=current_section,
                        card_type="cloze",
                        front=combined_text,
                        back=combined_text,
                        source_text=combined_text,
                        spans=combined_spans,
                        source_indices=idxs,
                        tags=["điền-khuyết"],
                    )
                else:
                    ctype, front, back = generate_prompt_for_non_cloze(combined_text, current_section)
                    push_card(
                        chapter_id=current_chapter,
                        section=current_section,
                        card_type=ctype,
                        front=front,
                        back=back,
                        source_text=combined_text,
                        spans=combined_spans,
                        source_indices=idxs,
                    )
            continue

        # 3. Single paragraph card
        has_yellow = any(s.kind == "yellow" for s in spans)
        # Special case: if the ENTIRE paragraph is highlighted yellow (>= 88% of chars),
        # a cloze card would hide the whole sentence leaving no context! Turn it into a Q&A/Concept card
        # while still preserving the yellow highlight badge & highlight spans on the back!
        yellow_chars = sum(s.end - s.start for s in spans if s.kind == "yellow")
        ratio = yellow_chars / max(len(txt), 1)

        if has_yellow and ratio < 0.85:
            push_card(
                chapter_id=current_chapter,
                section=current_section,
                card_type="cloze",
                front=txt,
                back=txt,
                source_text=txt,
                spans=spans,
                source_indices=[i],
                tags=["điền-khuyết"],
            )
        else:
            ctype, front, back = generate_prompt_for_non_cloze(txt, current_section)
            tags = ["trọng-tâm"] if has_yellow else []
            push_card(
                chapter_id=current_chapter,
                section=current_section,
                card_type=ctype,
                front=front,
                back=back,
                source_text=txt,
                spans=spans,
                source_indices=[i],
                tags=tags,
            )

    # Compute chapter counts
    chapters = []
    for cid in ("ch1", "ch2", "ch3"):
        ch_cards = [c for c in cards if c["chapterId"] == cid]
        chapters.append(
            {
                **CHAPTER_META[cid],
                "cardCount": len(ch_cards),
                "yellowCardCount": sum(1 for c in ch_cards if c["hasYellowHighlight"]),
            }
        )

    deck = {
        "meta": {
            "title": "Flashcards Lịch sử Đảng Cộng sản Việt Nam (PTIT)",
            "sourceFile": "LSĐ.docx",
            "attribution": "Bản quyền trí tuệ tài liệu gốc thuộc về chị Văn Thị Mai Linh - D23 CNTT PTIT - CLB Lập Trình PTIT",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "totalCards": len(cards),
            "totalSourceParagraphs": len(paragraphs),
            "yellowHighlightCards": sum(1 for c in cards if c["hasYellowHighlight"]),
            "cardTypes": {
                "cloze": sum(1 for c in cards if c["type"] == "cloze"),
                "qa": sum(1 for c in cards if c["type"] == "qa"),
                "concept": sum(1 for c in cards if c["type"] == "concept"),
            },
        },
        "chapters": chapters,
        "cards": cards,
    }

    missing = sorted(set(range(len(paragraphs))) - covered_indices)
    report = {
        "sourceFile": str(SOURCE_DOCX.name),
        "totalNonEmptyParagraphs": len(paragraphs),
        "coveredParagraphs": len(covered_indices),
        "structuralHeaderParagraphs": len(structural_paragraphs),
        "missingParagraphIndices": missing,
        "coveragePercent": round(len(covered_indices) / max(len(paragraphs), 1) * 100, 2),
        "totalCards": len(cards),
        "byChapter": {ch["id"]: ch["cardCount"] for ch in chapters},
        "byType": deck["meta"]["cardTypes"],
        "yellowCards": deck["meta"]["yellowHighlightCards"],
    }
    return deck, report


def main() -> None:
    if not SOURCE_DOCX.exists():
        raise FileNotFoundError(f"Source file not found: {SOURCE_DOCX}")

    paragraphs = read_docx_paragraphs(SOURCE_DOCX)
    deck, report = build_deck(paragraphs)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    WEB_PUBLIC_DATA.mkdir(parents=True, exist_ok=True)

    deck_path = PROCESSED_DIR / "flashcards.json"
    report_path = PROCESSED_DIR / "extraction_report.json"
    web_deck_path = WEB_PUBLIC_DATA / "flashcards.json"

    deck_json = json.dumps(deck, ensure_ascii=False, indent=2)
    deck_path.write_text(deck_json, encoding="utf-8")
    web_deck_path.write_text(deck_json, encoding="utf-8")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Extracted {report['totalCards']} flashcards from {report['totalNonEmptyParagraphs']} paragraphs.")
    print(f"Coverage: {report['coveragePercent']}% (missing: {len(report['missingParagraphIndices'])})")
    print(f"By chapter: {report['byChapter']}")
    print(f"By type: {report['byType']}")
    print(f"Yellow highlight cards: {report['yellowCards']}")
    print(f"Written to: {deck_path} & {web_deck_path}")


if __name__ == "__main__":
    main()
