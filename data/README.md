# Data Pipeline (`data/`)

Bóc tách, chuẩn hóa, gắn trích dẫn Giáo trình PDF và kiểm định dữ liệu cho web (`study_data.json`, `lms_data.json`, `congress_match.json`).

> **Bản quyền nguồn:** Tài liệu gốc `LSĐ.docx` thuộc về chị Văn Thị Mai Linh — D23 CNTT PTIT — CLB Lập Trình PTIT.

## Cấu trúc

```text
data/
├── raw/                            # Giáo trình Lịch sử Đảng.pdf
├── scripts/
│   ├── run_pipeline.py             # Chạy đủ 6 bước ETL & QA bằng 1 lệnh
│   ├── extract_flashcards.py       # LSĐ.docx -> study_data.json (Quiz, Match, Timeline, So sánh)
│   ├── extract_lms.py              # LMS_LSD.html -> lms_data.json (100 câu / 3 chương / 11 phần)
│   ├── enrich_citations.py         # Gắn trích dẫn nguyên văn & số trang từ Giáo trình PDF
│   ├── extract_congress_match.py   # Giáo trình PDF -> congress_match.json (14 mốc ĐH, 71 cặp ghép & QA PDF)
│   ├── fact_check_pdf.py           # Đối chiếu mốc thời gian & dữ kiện với PDF
│   └── validate_deck.py            # Kiểm định schema, độ phủ & đồng bộ sang web/public/data/
├── processed/                      # study_data.json, lms_data.json, congress_match.json & báo cáo kiểm định
└── requirements.txt                # pypdf
```

## Chạy pipeline

```powershell
pip install -r data/requirements.txt
python data/scripts/run_pipeline.py
```

*(Cache đọc PDF nằm tại `data/.cache/`, đã bỏ qua trong `.gitignore`.)*
