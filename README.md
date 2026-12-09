# PTIT - Lịch sử Đảng (Ôn Tập Phản Xạ)

Web ôn tập môn **Lịch sử Đảng Cộng sản Việt Nam** (PTIT — BAS1153), tối giản và tập trung vào phản xạ nhanh với 4 chế độ học:

- **🎓 Ôn theo LMS**: 100 câu chuẩn đáp án LMS PTIT (3 chương, 11 mục ôn tập), chọn xong hiện đáp án ngay, đảo đáp án mỗi lượt, tự lưu tiến độ và luyện lại câu sai.
- **⚡ Trắc nghiệm**: 83 câu 4 đáp án có giải thích chi tiết, trích dẫn nguyên văn Giáo trình kèm số trang và tự gom câu sai cuối vòng.
- **🧩 Ghép cặp**: 61 cặp (5 cặp/ván), hỗ trợ **Bộ Siêu Dễ Nhầm**, bấm giờ kỷ lục và tự lưu cặp ghép sai vào *Kiến thức chưa nhớ*.
- **🗺️ Dòng thời gian**: Khung sự kiện 1858 → 2011 và 5 bảng so sánh chống nhầm.

🌐 **Học trực tuyến:** https://trieuwu.github.io/PTIT_LSD/

## Tác giả & Nguồn tài liệu

- **Web & chuẩn hóa dữ liệu:** Hà Tiến Triệu ([@trieuwu](https://github.com/trieuwu))
- **Tài liệu `LSĐ.docx`:** Bản quyền trí tuệ thuộc về chị Văn Thị Mai Linh — D23 CNTT PTIT — CLB Lập Trình PTIT.
- **Ngân hàng câu hỏi LMS (`LMS_LSD.html`):** Đối chiếu theo LMS PTIT (BAS1153).

## Cấu trúc dự án

```text
PTIT_LSD/
├── .github/workflows/deploy-pages.yml  # Tự động build & deploy GitHub Pages khi push main
├── LMS_LSD.html                        # Nguồn 100 câu hỏi LMS PTIT
├── LSĐ.docx                            # Tài liệu ôn tập gốc
├── data/                               # ETL dữ liệu & kiểm định (Python)
│   ├── raw/Giáo trình Lịch sử Đảng.pdf # Giáo trình đối chiếu trích dẫn
│   ├── scripts/                        # run_pipeline.py + 5 bước bóc tách/kiểm định
│   └── processed/                      # study_data.json, lms_data.json, báo cáo QA
└── web/                                # Ứng dụng web (React 19 + TypeScript + Vite)
    ├── public/data/                    # study_data.json, lms_data.json (đồng bộ từ data/)
    └── src/features/                   # lms/, quiz/, match/, timeline/
```

## Chạy cục bộ

### 1. Chạy web (Localhost)

```powershell
cd web
npm install
npm run dev
```

Mở trình duyệt tại `http://localhost:5173`.

### 2. Cập nhật lại dữ liệu (khi thay đổi tài liệu nguồn)

```powershell
pip install -r data/requirements.txt
python data/scripts/run_pipeline.py
```

## Deploy

Mỗi lần `git push` lên nhánh `main`, GitHub Actions tự động build `web/dist` và deploy lên GitHub Pages.
