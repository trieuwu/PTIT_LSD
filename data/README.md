# Data Pipeline & Storage (`data/`)

Module lưu trữ tài liệu gốc, bóc tách, chuẩn hóa, gắn trích dẫn nguyên văn từ Giáo trình PDF và kiểm định chất lượng dữ liệu (`study_data.json`).

> **Bản quyền tài liệu nguồn:** Bản quyền trí tuệ tài liệu gốc `LSĐ.docx` thuộc về **chị Văn Thị Mai Linh - D23 CNTT PTIT - CLB Lập Trình PTIT**.

## Cấu trúc

```text
data/
├── raw/                      # Tài liệu đầu vào (Giáo trình Lịch sử Đảng.pdf, LSĐ.docx)
├── scripts/
│   ├── run_pipeline.py       # Chạy tuần tự 4 bước ETL & QA bằng 1 lệnh duy nhất
│   ├── extract_flashcards.py # Bóc tách XML của LSĐ.docx + sinh Quiz, Match, Timeline, Bảng so sánh
│   ├── enrich_citations.py   # Gắn trích dẫn nguyên văn & số trang từ Giáo trình PDF
│   ├── fact_check_pdf.py     # Kiểm chứng ngày tháng & độ khớp văn bản với PDF
│   └── validate_deck.py      # Kiểm tra độ phủ 100%, biên highlight & đồng bộ sang web/
├── processed/                # Kết quả JSON & báo cáo kiểm định
├── requirements.txt          # Phụ thuộc Python (pypdf)
└── README.md
```

## Cách chạy trọn bộ pipeline

```powershell
pip install -r data/requirements.txt
python data/scripts/run_pipeline.py
```

*(Lưu ý: cache đọc PDF được lưu tự động tại `data/.cache/` và đã được bỏ qua trong `.gitignore`.)*
