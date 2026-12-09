"""
Extract LMS PTIT (BAS1153) question bank from LMS_LSD.html into structured JSON
for the React web app (data/processed/lms_data.json & web/public/data/lms_data.json).

Usage:
    python data/scripts/extract_lms.py
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_HTML = REPO_ROOT / "LMS_LSD.html"
PROCESSED_OUT = REPO_ROOT / "data" / "processed" / "lms_data.json"
WEB_OUT = REPO_ROOT / "web" / "public" / "data" / "lms_data.json"

CHAPTER_META = {
    1: {
        "id": "ch1",
        "number": 1,
        "roman": "I",
        "code": "Chương I",
        "title": "Đảng Cộng sản Việt Nam ra đời và lãnh đạo đấu tranh giành chính quyền (1930–1945)",
    },
    2: {
        "id": "ch2",
        "number": 2,
        "roman": "II",
        "code": "Chương II",
        "title": "Đảng lãnh đạo hai cuộc kháng chiến, hoàn thành giải phóng dân tộc, thống nhất đất nước (1945–1975)",
    },
    3: {
        "id": "ch3",
        "number": 3,
        "roman": "III",
        "code": "Chương III",
        "title": "Đảng lãnh đạo cả nước quá độ lên chủ nghĩa xã hội và tiến hành công cuộc đổi mới (1975–nay)",
    },
}

WTO_NOTE = (
    "Lưu ý nguồn: LMS chấm “Năm 2006”. Việt Nam chính thức trở thành thành viên WTO ngày 11/01/2007 "
    "(ký Nghị định thư gia nhập ngày 07/11/2006); nên đối chiếu câu này với giảng viên. "
    "Hệ thống giữ đúng đáp án LMS để phục vụ ôn thi."
)


def extract_bank(html_text: str) -> list[dict]:
    match = re.search(
        r'<script[^>]*\bid=["\']bank["\'][^>]*>(.*?)</script>',
        html_text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if not match:
        raise ValueError("Không tìm thấy thẻ <script id='bank'> trong LMS_LSD.html")
    return json.loads(match.group(1).strip())


def build_lms_dataset(raw_bank: list[dict]) -> dict:
    parts: list[dict] = []
    questions: list[dict] = []

    for section in raw_bank:
        ch_num = int(section["chapter"])
        part_num = int(section["part"])
        ch_id = CHAPTER_META[ch_num]["id"]
        part_id = f"{ch_id}_p{part_num}"
        url = str(section.get("url", "")).strip()
        verified = str(section.get("verified", "")).strip()
        sec_questions = section.get("questions", [])

        parts.append(
            {
                "id": part_id,
                "chapterId": ch_id,
                "chapter": ch_num,
                "part": part_num,
                "label": f"Mục ôn tập {part_num}",
                "url": url,
                "verified": verified,
                "questionCount": len(sec_questions),
            }
        )

        for idx, q in enumerate(sec_questions, start=1):
            q_text = str(q["question"]).strip()
            options = [str(opt).strip() for opt in q["options"]]
            answer = int(q["answer"])
            if len(options) != 4:
                raise ValueError(f"c{ch_num}p{part_num}q{idx}: expected 4 options, got {len(options)}")
            if not (0 <= answer < len(options)):
                raise ValueError(f"c{ch_num}p{part_num}q{idx}: invalid answer index {answer}")

            item: dict = {
                "id": f"lms_c{ch_num}p{part_num}q{idx}",
                "chapterId": ch_id,
                "chapter": ch_num,
                "part": part_num,
                "partId": part_id,
                "sourceNumber": idx,
                "url": url,
                "question": q_text,
                "options": options,
                "correctIndex": answer,
            }
            if "tổ chức WTO" in q_text:
                item["note"] = WTO_NOTE
            questions.append(item)

    chapters = []
    for ch_num, meta in CHAPTER_META.items():
        ch_parts = [p for p in parts if p["chapter"] == ch_num]
        ch_qs = [q for q in questions if q["chapter"] == ch_num]
        chapters.append(
            {
                **meta,
                "partCount": len(ch_parts),
                "questionCount": len(ch_qs),
            }
        )

    return {
        "meta": {
            "title": "Ngân hàng câu hỏi LMS PTIT · Lịch sử Đảng Cộng sản Việt Nam",
            "courseCode": "BAS1153",
            "semester": "Học kỳ 20261",
            "sourceFile": SOURCE_HTML.name,
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "totalChapters": len(chapters),
            "totalParts": len(parts),
            "totalQuestions": len(questions),
        },
        "chapters": chapters,
        "parts": parts,
        "questions": questions,
    }


def main() -> int:
    if not SOURCE_HTML.exists():
        print(f"ERROR: Missing source file {SOURCE_HTML}", file=sys.stderr)
        return 1

    html_text = SOURCE_HTML.read_text(encoding="utf-8")
    raw_bank = extract_bank(html_text)
    dataset = build_lms_dataset(raw_bank)

    payload = json.dumps(dataset, ensure_ascii=False, indent=2) + "\n"
    PROCESSED_OUT.parent.mkdir(parents=True, exist_ok=True)
    WEB_OUT.parent.mkdir(parents=True, exist_ok=True)
    PROCESSED_OUT.write_text(payload, encoding="utf-8")
    WEB_OUT.write_text(payload, encoding="utf-8")

    print(
        f"Extracted {dataset['meta']['totalQuestions']} LMS questions "
        f"({dataset['meta']['totalChapters']} chapters, {dataset['meta']['totalParts']} parts) "
        f"-> {PROCESSED_OUT.relative_to(REPO_ROOT)} & {WEB_OUT.relative_to(REPO_ROOT)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
