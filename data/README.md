# Data Pipeline & Storage (`data/`)

Pipeline ETL bóc tách, chuẩn hóa chính tả/mốc thời gian từ [LSĐ.docx](../LSĐ.docx) thành bộ dữ liệu ôn tập phản xạ hoàn chỉnh (`study_data.json`).

> **Bản quyền tài liệu nguồn:** Bản quyền trí tuệ tài liệu gốc `LSĐ.docx` thuộc về **chị Văn Thị Mai Linh - D23 CNTT PTIT - CLB Lập Trình PTIT**.

## Chạy lại pipeline

```powershell
python data/scripts/extract_flashcards.py
python data/scripts/validate_deck.py
```

Kết quả được ghi ra `data/processed/study_data.json` và tự động đồng bộ sang `web/public/data/study_data.json`, bao gồm:
- **368 Flashcard** (100% độ phủ 519 đoạn văn gốc, giữ đầy đủ cụm bôi vàng Cloze)
- **63 câu Trắc nghiệm 4 đáp án** với phương án nhiễu cùng nhóm sự kiện/đại hội
- **61 cặp Match Game** (gồm riêng nhóm **Siêu Dễ Nhầm**)
- **4 giai đoạn Dòng thời gian (1858 → 2011)** & **5 Bảng So sánh Chống Nhầm**
