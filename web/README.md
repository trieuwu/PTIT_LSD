# Web Application (`web/`)

Ứng dụng web chạy **localhost** (React 19 + TypeScript + Vite) giúp ôn tập **375 flashcard** từ `LSĐ.docx` với giao diện pastel tươi sáng, dễ thương và tích hợp công cụ **import file PDF giáo trình** để kiểm chứng fact trực tiếp.

## Kiến trúc thư mục (Feature-Based Industrial Structure)

```text
web/
├── public/
│   └── data/
│       └── flashcards.json         # Bộ dữ liệu đồng bộ từ data/processed/
├── src/
│   ├── app/                        # App shell & orchestration
│   ├── components/                 # Shared UI components (Header, StatsBanner)
│   ├── features/
│   │   ├── deck/                   # Bộ lọc chương, chế độ học, tìm kiếm & modal danh sách
│   │   ├── study/                  # Flashcard lật thẻ, Cloze bôi vàng, đánh giá & ghi chú
│   │   └── pdf-checker/            # Import PDF giáo trình, tìm kiếm tiếng Việt & xem trang gốc
│   ├── hooks/                      # useLocalStorage, useStudyProgress, useKeyboardShortcuts
│   ├── services/                   # deckService (fetch JSON), pdfService (PDF.js + search engine)
│   ├── styles/                     # Design tokens & global pastel styling
│   ├── types/                      # Domain TypeScript interfaces
│   └── utils/                      # Chuẩn hóa tiếng Việt không dấu, tạo query & gợi ý chữ đầu
├── index.html
├── package.json
├── tsconfig.json
└── vite.config.ts
```

## Chạy ứng dụng trên localhost

```powershell
cd web
npm install
npm run dev
```

Mở trình duyệt tại: **http://localhost:5173**

## Kiểm tra TypeScript & Build Production

```powershell
cd web
npm run typecheck
npm run build
```
