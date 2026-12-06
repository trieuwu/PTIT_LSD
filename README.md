# PTIT - Lịch sử Đảng (Flashcards & Ôn tập)

Kho lưu trữ tài liệu, pipeline bóc tách dữ liệu và ứng dụng web localhost ôn tập **Lịch sử Đảng Cộng sản Việt Nam** (PTIT) kèm công cụ đối chiếu fact trực tiếp với file PDF giáo trình.

## Tài liệu nguồn & Bản quyền

- `LSĐ.docx` — Tài liệu gốc dùng để trích xuất kiến thức và tạo bộ flashcard.  
  *Bản quyền trí tuệ thuộc về chị Văn Thị Mai Linh - D23 CNTT PTIT - CLB Lập Trình PTIT.*

## Cấu trúc dự án

```text
PTIT_LSD/
├── LSĐ.docx                        # Tài liệu gốc
├── data/                           # Lưu trữ & pipeline bóc tách dữ liệu (ETL)
│   ├── scripts/
│   │   ├── extract_flashcards.py   # Bóc tách 100% nội dung + highlight bôi vàng -> JSON
│   │   └── validate_deck.py        # Kiểm định độ phủ 100% & schema dữ liệu
│   ├── processed/
│   │   ├── flashcards.json         # 375 flashcard đã chuẩn hóa (199 thẻ bôi vàng)
│   │   └── extraction_report.json  # Báo cáo thống kê bóc tách
│   └── README.md
└── web/                            # Mã nguồn ứng dụng web localhost (React + TypeScript + Vite)
    ├── public/data/flashcards.json # Dữ liệu đồng bộ tự động từ data/processed/
    ├── src/                        # Kiến trúc feature-based (deck, study, pdf-checker)
    └── README.md
```

## Hướng dẫn chạy nhanh (Localhost)

### 1. Chạy lại bộ bóc tách dữ liệu (khi cập nhật `LSĐ.docx`)
```powershell
python data/scripts/extract_flashcards.py
python data/scripts/validate_deck.py
```

### 2. Chạy web ôn tập Flashcard trên localhost
```powershell
cd web
npm install
npm run dev
```
Sau đó mở **http://localhost:5173** trên trình duyệt:
- Ôn tập đầy đủ **375 thẻ** (gồm **199 thẻ bôi vàng** có chế độ điền khuyết Cloze, gợi ý chữ cái đầu, lọc theo chương, xáo trộn, phím tắt `Space` / `←` `→` / `1` `2` `3`).
- Bấm **Soi PDF Giáo trình** để kéo-thả file `.pdf` giáo trình LSĐ (chạy 100% trên máy, không tải lên mạng), tự động tra cứu từ khóa của thẻ đang học, nhảy thẳng đến đúng trang PDF và đánh dấu `Đúng giáo trình` / `Có sai/lệch` + ghi chú đính chính.
