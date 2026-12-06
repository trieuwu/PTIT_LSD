# PTIT - Lịch sử Đảng (Ôn Tập Phản Xạ)

Web ôn tập môn **Lịch sử Đảng Cộng sản Việt Nam** (PTIT) tối giản, tươi sáng, dễ nhớ nhanh với 4 chế độ học phản xạ đã đối chiếu nguyên văn theo Giáo trình:
- **⚡ Trắc nghiệm 4 đáp án** (83 câu sát form thi PTIT, trích dẫn nguyên văn Giáo trình kèm số trang, tự gom câu sai để ôn lại ngay)
- **🧩 Match Game ghép cặp tốc độ** (61 cặp, 5 cặp/ván, có **Bộ Siêu Dễ Nhầm**, đếm giây & kỷ lục)
- **🃏 Flashcard tối giản** (368 thẻ chuẩn hóa 100% từ `LSĐ.docx`, chế độ điền khuyết bôi vàng, chỉ 2 nút `Chưa nhớ` tự lặp sau 3 thẻ & `Đã nhớ`)
- **🗺️ Dòng thời gian (1858 → 2011) & 5 Bảng So sánh Chống Nhầm**

🌐 **Học online trực tiếp:** https://trieuwu.github.io/PTIT_LSD/

## Tác giả & Bản quyền

- **Xây dựng web & chuẩn hóa dữ liệu:** **Hà Tiến Triệu** — GitHub [@trieuwu](https://github.com/trieuwu)
- **Tài liệu gốc (`LSĐ.docx`):** *Bản quyền trí tuệ thuộc về chị Văn Thị Mai Linh - D23 CNTT PTIT - CLB Lập Trình PTIT.*

## Cấu trúc thư mục chuẩn dự án

```text
PTIT_LSD/
├── .editorconfig                           # Chuẩn định dạng code (UTF-8, LF, indent)
├── .gitattributes                          # Chuẩn hóa line-endings & file binary
├── .gitignore                              # Loại trừ node_modules, dist, .env, cache
├── .github/
│   └── workflows/
│       └── deploy-pages.yml                # CI/CD tự động build & deploy GitHub Pages
├── data/                                   # Module dữ liệu, bóc tách & kiểm chứng (ETL)
│   ├── raw/                                # Tài liệu nguồn (Giáo trình PDF, LSĐ.docx)
│   ├── scripts/
│   │   ├── run_pipeline.py                 # Lệnh chạy trọn bộ 4 bước ETL + QA
│   │   ├── extract_flashcards.py           # Bóc tách & chuẩn hóa LSĐ.docx -> study_data.json
│   │   ├── enrich_citations.py             # Đối chiếu trích dẫn nguyên văn từ Giáo trình PDF
│   │   ├── fact_check_pdf.py               # Kiểm tra chéo ngày tháng & dữ kiện theo PDF
│   │   └── validate_deck.py                # Kiểm định 100% độ phủ, schema & đồng bộ web
│   ├── processed/
│   │   ├── study_data.json                 # Dữ liệu ôn tập hợp nhất đã kiểm chứng
│   │   ├── extraction_report.json          # Thống kê bóc tách
│   │   └── fact_check_report.json          # Báo cáo đối chiếu giáo trình
│   ├── requirements.txt                    # Thư viện Python cho ETL (pypdf)
│   └── README.md
├── web/                                    # Module ứng dụng Web (React 19 + TypeScript + Vite)
│   ├── public/data/study_data.json         # Bản đồng bộ tự động từ data/processed/
│   ├── src/
│   │   ├── app/                            # App shell & điều hướng
│   │   ├── components/                     # SplashIntro, OnboardingGuide
│   │   ├── features/                       # quiz/, match/, study/, timeline/, deck/
│   │   ├── hooks/                          # useLocalStorage
│   │   ├── services/                       # deckService
│   │   ├── styles/                         # Pastel design tokens & global CSS
│   │   ├── types/                          # Domain TypeScript types
│   │   └── utils/                          # Chuẩn hóa tiếng Việt & shuffle
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── README.md
└── README.md
```

## Hướng dẫn chạy cục bộ (Localhost)

### 1. Chạy lại trọn bộ pipeline dữ liệu (khi cập nhật tài liệu)
```powershell
pip install -r data/requirements.txt
python data/scripts/run_pipeline.py
```

### 2. Chạy ứng dụng web localhost
```powershell
cd web
npm install
npm run dev
```
Mở trình duyệt tại: **http://localhost:5173**
