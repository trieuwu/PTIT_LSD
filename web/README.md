# Web App (`web/`)

Ứng dụng web ôn tập **Lịch sử Đảng PTIT** xây dựng bằng **React 19 + TypeScript + Vite**, triển khai trên GitHub Pages.

## Tính năng chính

- `src/features/lms/`: Ôn theo LMS (100 câu, lọc theo chương/mục, hiện đáp án ngay, luyện câu sai).
- `src/features/quiz/`: Trắc nghiệm 4 đáp án có giải thích & trích dẫn Giáo trình.
- `src/features/match/`: Ghép cặp tốc độ + lưu danh sách *Kiến thức chưa nhớ*.
- `src/features/timeline/`: Dòng thời gian 1858–2011 & 5 bảng so sánh.

## Lệnh thường dùng

```powershell
cd web
npm install
npm run dev        # Chạy dev server (http://localhost:5173)
npm run typecheck  # Kiểm tra TypeScript
npm run build      # Build production ra web/dist/
npm run preview    # Xem thử bản build (http://localhost:4173)
```
