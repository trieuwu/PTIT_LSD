# PTIT - Lịch sử Đảng (Ôn Tập Phản Xạ)

Web ôn tập môn **Lịch sử Đảng Cộng sản Việt Nam** (PTIT) tối giản, tươi sáng, dễ nhớ nhanh với 4 chế độ học phản xạ:
- **⚡ Trắc nghiệm 4 đáp án** (sát form thi PTIT, tự gom câu sai để ôn lại ngay)
- **🧩 Match Game ghép cặp tốc độ** (5 cặp/ván, có **Bộ Siêu Dễ Nhầm**, đếm giây & kỷ lục)
- **🃏 Flashcard tối giản** (368 thẻ chuẩn hóa từ `LSĐ.docx`, chế độ điền khuyết bôi vàng, chỉ 2 nút `Chưa nhớ` tự lặp sau 3 thẻ & `Đã nhớ`)
- **🗺️ Dòng thời gian (1858 → 2011) & 5 Bảng So sánh Chống Nhầm**

🌐 **Học online trực tiếp:** https://trieuwu.github.io/PTIT_LSD/

## Tài liệu nguồn & Bản quyền

- `LSĐ.docx` — Tài liệu gốc dùng để trích xuất và chuẩn hóa dữ liệu ôn tập.  
  *Bản quyền trí tuệ thuộc về chị Văn Thị Mai Linh - D23 CNTT PTIT - CLB Lập Trình PTIT.*

## Cấu trúc thư mục

```text
PTIT_LSD/
├── LSĐ.docx                                # Tài liệu gốc
├── .github/workflows/deploy-pages.yml      # Tự động build & deploy lên GitHub Pages
├── data/                                   # Lưu trữ & pipeline bóc tách chuẩn hóa dữ liệu
│   ├── scripts/
│   │   ├── extract_flashcards.py           # Bóc tách, sửa lỗi gõ & sinh Quiz/Match/Timeline
│   │   └── validate_deck.py                # Kiểm định 100% độ phủ & schema dữ liệu
│   ├── processed/
│   │   ├── study_data.json                 # Dữ liệu ôn tập hợp nhất đã chuẩn hóa
│   │   └── extraction_report.json          # Báo cáo thống kê
│   └── README.md
└── web/                                    # Mã nguồn Web App (React + TypeScript + Vite)
    ├── public/data/study_data.json         # Bản đồng bộ từ data/processed/
    ├── src/
    │   ├── app/                            # App shell gọn nhẹ
    │   ├── features/                       # quiz/, match/, study/, timeline/, deck/
    │   ├── hooks/                          # useLocalStorage
    │   ├── services/                       # deckService
    │   ├── styles/                         # Pastel theme tokens & global CSS
    │   ├── types/                          # Domain TypeScript types
    │   └── utils/                          # Chuẩn hóa tiếng Việt & shuffle
    └── README.md
```

## Chạy cục bộ (Localhost)

```powershell
# 1. Chạy lại bóc tách dữ liệu (khi cập nhật LSĐ.docx)
python data/scripts/extract_flashcards.py
python data/scripts/validate_deck.py

# 2. Chạy web localhost
cd web
npm install
npm run dev
```
Mở trình duyệt tại: **http://localhost:5173**
