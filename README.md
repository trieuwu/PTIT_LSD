# PTIT - Lịch sử Đảng (Ôn Tập Phản Xạ)

Web ôn tập môn **Lịch sử Đảng Cộng sản Việt Nam** (PTIT — BAS1153), tối giản và tập trung vào phản xạ nhanh với 4 chế độ học:

- **🎓 Ôn theo LMS**: 100 câu chuẩn đáp án LMS PTIT (3 chương, 11 mục ôn tập), chọn xong hiện đáp án ngay, đảo đáp án mỗi lượt, tự lưu tiến độ và luyện lại câu sai.
- **⚡ Trắc nghiệm**: 125 câu 4 đáp án (tổng hợp đề cương & đối chiếu Giáo trình) có giải thích chi tiết, trích dẫn nguyên văn kèm số trang và tự gom câu sai cuối vòng.
- **🧩 Ghép cặp**: 61 cặp (5 cặp/ván), hỗ trợ **Bộ Siêu Dễ Nhầm**, bấm giờ kỷ lục và tự lưu cặp ghép sai vào *Kiến thức chưa nhớ*.
- **🗺️ Dòng thời gian**: Khung sự kiện 1858 → 2011 và 5 bảng so sánh chống nhầm.

🌐 **Học trực tuyến:** https://trieuwu.github.io/PTIT_LSD/

## Cấu trúc dự án

```text
PTIT_LSD/
├── .github/workflows/deploy-pages.yml  # Tự động build & deploy GitHub Pages khi push main
├── data/
│   └── scripts/                        # Pipeline ETL & kiểm định dữ liệu (Python)
├── web/                                # Ứng dụng web (React 19 + TypeScript + Vite)
│   ├── public/data/                    # study_data.json, lms_data.json dùng cho web
│   └── src/features/                   # lms/, quiz/, match/, timeline/
├── LICENSE                             # Giấy phép mã nguồn (MIT)
└── README.md
```

*(Các file tài liệu nguồn `.docx`, `.pdf`, `LMS_LSD.html`, `data/raw/`, `data/processed/` được lưu cục bộ và bỏ qua trong `.gitignore`.)*

## Chạy cục bộ

### 1. Chạy web (Localhost)

```powershell
cd web
npm install
npm run dev
```

Mở trình duyệt tại `http://localhost:5173`.

### 2. Chạy lại pipeline dữ liệu (khi cập nhật tài liệu cục bộ)

```powershell
pip install -r data/requirements.txt
python data/scripts/run_pipeline.py
```

## Deploy

Mỗi lần `git push` lên nhánh `main`, GitHub Actions tự động build `web/dist` và deploy lên GitHub Pages.

## Tác giả, Nguồn tài liệu & Giấy phép

- **Mã nguồn web & chuẩn hóa dữ liệu:** Hà Tiến Triệu ([@trieuwu](https://github.com/trieuwu)) — phát hành theo giấy phép [MIT License](LICENSE).
- **Tài liệu nguồn (`LSĐ.docx`):** Bản quyền trí tuệ thuộc về chị Văn Thị Mai Linh — D23 CNTT PTIT — CLB Lập Trình PTIT.
- **Ngân hàng câu hỏi ôn tập:** Đối chiếu theo Giáo trình Lịch sử Đảng Cộng sản Việt Nam, LMS PTIT (BAS1153) và đề cương ôn tập trên lớp.
