# Data Pipeline & Storage (`data/`)

Thư mục này chứa toàn bộ quy trình bóc tách (ETL), kiểm định chất lượng và dữ liệu đã xử lý từ tài liệu gốc [LSĐ.docx](../LSĐ.docx).

> **Bản quyền tài liệu nguồn:** Bản quyền trí tuệ nội dung trong `LSĐ.docx` thuộc về **chị Văn Thị Mai Linh - D23 CNTT PTIT - CLB Lập Trình PTIT**.

## Cấu trúc thư mục

```text
data/
├── scripts/
│   ├── extract_flashcards.py   # Bóc tách XML của LSĐ.docx (kể cả phần bôi vàng/đỏ) -> JSON
│   └── validate_deck.py        # Kiểm định 100% độ phủ đoạn văn, biên highlight & đồng bộ sang web
├── processed/
│   ├── flashcards.json         # Bộ dữ liệu flashcard chính thức
│   └── extraction_report.json  # Thống kê số thẻ, độ phủ, phân bổ theo chương & loại thẻ
└── README.md
```

## Cách chạy lại pipeline bóc tách

Từ thư mục gốc dự án (`D:\prj\PTIT_LSD`), chạy bằng Python 3 (chỉ dùng thư viện chuẩn, không cần cài thêm package):

```powershell
python data/scripts/extract_flashcards.py
python data/scripts/validate_deck.py
```

Script tự động cập nhật cả `data/processed/flashcards.json` và bản đồng bộ cho ứng dụng web tại `web/public/data/flashcards.json`.

## Quy tắc bóc tách & bảo toàn dữ liệu

1. **Không làm mất nội dung:** 100% đoạn văn không rỗng trong `LSĐ.docx` đều được ánh xạ (`sourceParagraphs`) và giữ nguyên văn (`sourceText`) để đối chiếu với giáo trình PDF.
2. **Nhận diện phần bôi vàng (`w:highlight w:val="yellow"`):**
   - Tự động sửa lỗi bôi lệch 1 ký tự ở rìa từ (ví dụ `của Đản` + `g` -> `của Đảng`).
   - Bỏ qua các dấu bôi nhầm vào số thứ tự (`5. `) hoặc ký tự mũi tên (`=>`).
3. **Phân loại 3 dạng thẻ học:**
   - `cloze`: Thẻ điền khuyết che cụm từ bôi vàng (mở mặt sau sẽ hiển thị nổi bật đáp án).
   - `qa`: Thẻ hỏi–đáp (cặp câu hỏi–đáp án cuối tài liệu, định nghĩa có dấu `:`/`=>`, nhóm danh sách cùng mục).
   - `concept`: Thẻ sự kiện / mốc lịch sử tự sinh gợi ý mốc thời gian hoặc đối tượng ở mặt trước.
