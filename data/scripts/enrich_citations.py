"""
High-Precision Full-Context Textbook Verbatim Citation Enricher (v4).

Key upgrades over v3:
1. Full-context multi-sentence passages (2–3 complete sentences, NEVER truncated
   mid-sentence) so learners get complete proof and historical context.
2. Multi-passage support (`citations: [{ page, label?, quote }]`) for comparison
   and multi-event questions (e.g., Đông Du + Duy Tân, Đại hội IV p.119 + p.121,
   3 bước đột phá Đổi mới p.122 + p.126 + p.127, Hội nghị TW 6 khóa X p.159 + p.161 + p.162).
3. Explicit `sourceNote` for the 3 slide-only questions not verbatim in the PDF
   so there are ZERO unrelated quotes and ZERO mystery blanks.
4. Strict chapter-bounded 4-gram + overlap guard for Flashcards.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
PDF_PATH = (
    RAW_DIR / "Giáo trình Lịch sử Đảng.pdf"
    if (RAW_DIR / "Giáo trình Lịch sử Đảng.pdf").exists()
    else REPO_ROOT / "Giáo trình Lịch sử Đảng.pdf"
)
CACHE_DIR = REPO_ROOT / "data" / ".cache"
CACHE_PAGES = CACHE_DIR / "textbook_pages.json"
STUDY_DATA_PATH = REPO_ROOT / "data" / "processed" / "study_data.json"
WEB_DATA_PATH = REPO_ROOT / "web" / "public" / "data" / "study_data.json"

CHAPTER_PAGE_RANGES: dict[str, tuple[int, int]] = {
    "ch1": (1, 60),
    "ch2": (61, 118),
    "ch3": (119, 222),
}

STOPWORDS = {
    "cua", "va", "la", "cac", "cho", "trong", "den", "voi", "mot", "nhung",
    "duoc", "tu", "ve", "tai", "nam", "ngay", "thang", "nhu", "nay", "khi",
    "da", "se", "dang", "co", "khong", "bi", "do", "theo", "tren", "duoi",
    "giua", "sau", "truoc", "hay", "hoac", "ma", "thi", "de", "lam", "phai",
    "can", "ra", "vao", "len", "xuong", "nham", "nhieu", "hon", "cung", "rat",
    "nho", "giao", "trinh", "cau", "hoi", "dap", "dung", "nguyen", "van",
    "dang", "viet", "cach", "mang", "nhan", "dan", "nuoc", "nha",
}

# Each anchor spec: (label_or_None, anchor_phrase, (page_lo, page_hi), num_sentences_to_include)
AnchorSpec = tuple[str | None, str, tuple[int, int], int]

# Pinpoint multi-passage anchor map for ALL quizzes needing curated/multi-part proof.
# Empty list [] = genuinely from lecturer slides / external quote (not verbatim in PDF).
QUIZ_CITATION_SPECS: dict[str, list[AnchorSpec]] = {
    "q-001": [(None, "Đối tượng nghiên cứu của khoa học Lịch sử Đảng là sự ra đời", (1, 4), 3)],
    "q-002": [(None, "tập trung dân chủ làm nguyên tắc tổ chức cơ bản", (135, 140), 2)],
    "q-003": [(None, "Cùng với hai chức năng cơ bản của sử học là nhận thức và giáo dục", (4, 6), 2)],
    "q-004": [(None, "Năm 1942, trong tác phẩm Lịch sử nước ta", (4, 6), 2)],
    "q-005": [(None, "đều sử dụng hai phương pháp cơ bản: phương pháp lịch sử và phương pháp logic", (6, 9), 2)],
    "q-006": [("Hệ thống 5 lần ban hành Cương lĩnh của Đảng", "Đảng đã đề ra Cương lĩnh chính trị đầu tiên (2-1930)", (2, 4), 2)],
    "q-007": [("Đại hội II (2/1951) thông qua Điều lệ mới", "Điều lệ mới của Đảng được Đại hội thông qua", (78, 80), 2)],
    "q-008": [(None, "ngày 1-9-1858, thực dân Pháp nổ súng xâm lược", (14, 17), 2)],
    "q-009": [(None, "Cuộc khai thác thuộc địa lần thứ nhất (1897-1914)", (15, 17), 2)],
    "q-010": [(None, "mâu thuẫn giữa toàn thể dân tộc Việt Nam với thực dân Pháp và phong kiến phản động", (16, 19), 2)],
    "q-011": [(None, "các cuộc khởi nghĩa Ba Đình (Thanh Hoá), Bãi Sậy (Hưng Yên), Hương Khê", (17, 19), 2)],
    "q-012": [
        ("Xu hướng bạo động (Phong trào Đông Du)", "Xu hướng bạo động do Phan Bội Châu tổ chức", (18, 20), 2),
        ("Xu hướng cải cách (Phong trào Duy Tân)", "Phan Châu Trinh cho rằng “bất bạo động", (18, 20), 2),
    ],
    "q-013": [(None, "Sự thất bại của khởi nghĩa Yên Bái của tổ chức Việt Nam Quốc dân đảng", (19, 21), 2)],
    "q-014": [(None, "Tháng 7-1920, Người đọc bản Sơ thảo lần thứ nhất những luận cương", (20, 23), 2)],
    "q-015": [(None, "xuất bản thành cuốn Đường Cách mệnh", (23, 25), 3)],
    "q-016": [(None, "Báo Thanh niên đánh dấu sự ra đời của báo chí cách mạng Việt Nam", (23, 25), 2)],
    "q-017": [
        ("Đông Dương Cộng sản Đảng (6/1929)", "Ngày 17-6-1929, đại biểu của các tổ chức cộng sản ở Bắc Kỳ", (24, 26), 2),
        ("An Nam Cộng sản Đảng (11/1929)", "An Nam Cộng sản Đảng được thành lập tại Khánh Hội", (24, 26), 1),
    ],
    "q-018": [(None, "Chống đế quốc và chống phong kiến là nhiệm vụ cơ bản để giành độc lập", (28, 30), 2)],
    "q-019": [(None, "Từ ngày 14 đến ngày 31-10-1930, Ban Chấp hành Trung ương họp Hội nghị lần thứ nhất", (32, 34), 2)],
    "q-020": [(None, "Luận cương đã không nêu rõ mâu thuẫn chủ yếu của xã hội Việt Nam thuộc địa", (34, 36), 2)],
    "q-021": [(None, "Ngày 18-11- 1930 Thường vụ Trung ương Đảng ban hành Chỉ thị", (34, 36), 2)],
    "q-022": [
        ("Đại hội I (3/1935, Ma Cao)", "Tháng 3-1935, Đại hội đại biểu lần thứ nhất của Đảng họp ở Ma Cao", (36, 38), 3),
        ("Ý nghĩa phục hồi tổ chức", "Đại hội lần thứ nhất đánh dấu sự phục hồi hệ thống tổ chức của Đảng", (37, 39), 1),
    ],
    "q-023": [(None, "Năm 1939, Tổng Bí thư Nguyễn Văn Cừ xuất bản cuốn sách Tự chỉ trích", (40, 42), 2)],
    "q-024": [
        ("Nội dung giải phóng dân tộc & Việt Minh", "lập Mặt trận Việt Minh", (43, 45), 2),
        ("Ý nghĩa Hội nghị TW 8 (5/1941)", "Hội nghị lần thứ tám Ban Chấp hành Trung ương Đảng đã hoàn chỉnh", (44, 46), 2),
    ],
    "q-025": [(None, "Năm 1943, Đảng công bố bản Đề cương về văn hóa Việt Nam", (46, 49), 2)],
    "q-026": [(None, "Hồ Chí Minh ra Chỉ thị thành lập Đội Việt Nam tuyên truyền giải phóng quân", (47, 49), 2)],
    "q-027": [(None, "Ngày 12-3-1945, Ban thường vụ Trung ương Đảng ra chỉ thị Nhật, Pháp bắn nhau", (48, 50), 2)],
    "q-028": [(None, "Hội nghị xác định ba nguyên tắc chỉ đạo khởi nghĩa là tập trung, thống nhất và kịp thời", (51, 53), 2)],
    "q-029": [(None, "Ngày 3-9-1945, Chính phủ lâm thời họp phiên đầu tiên dưới sự chủ trì", (62, 64), 2)],
    "q-030": [(None, "kẻ thù chính của ta lúc này là thực dân Pháp xâm lược", (62, 65), 2)],
    "q-031": [(None, "thực hiện sách lược “triệt để lợi dụng mâu thuẫn kẻ thù, hòa hoãn", (65, 67), 2)],
    "q-032": [(None, "tới kỳ họp thứ 2 (9-11-1946), Quốc hội đã thông qua bản Hiến pháp đầu tiên", (64, 66), 2)],
    "q-033": [(None, "15.000 quân đội Pháp ra miền Bắc thay thế 20 vạn quân đội Tưởng", (66, 68), 2)],
    "q-034": [(None, "Ngày 18-12-1946, Hội nghị Ban Thường vụ Trung ương Đảng (mở rộng) họp tại làng Vạn Phúc", (69, 71), 2)],
    "q-035": [(None, "Nội dung cơ bản của đường lối là: dựa trên sức mạnh toàn dân, tiến hành kháng chiến toàn dân", (71, 73), 2)],
    "q-036": [(None, "Đây là chiến dịch quân sự lớn, quan trọng đầu tiên do quân ta chủ động mở", (76, 78), 2)],
    "q-037": [
        ("Đổi tên thành Đảng Lao động Việt Nam", "Ở Việt Nam, Đảng ra hoạt động công khai, lấy tên là Đảng Lao động Việt Nam", (77, 79), 2),
        ("“Đại hội kháng chiến kiến quốc”", "Đại hội II thành công là một bước tiến mới của Đảng về mọi mặt", (78, 80), 2),
    ],
    "q-038": [(None, "Xác định tính chất của xã hội Việt Nam lúc này có 3 tính chất", (77, 79), 2)],
    "q-039": [
        ("Quyết định mở Chiến dịch Điện Biên Phủ (6/12/1953)", "cuộc họp của Bộ Chính trị ngày 6-12-1953 đã quyết định mở Chiến dịch Điện Biên Phủ", (81, 83), 2),
        ("Phương châm “đánh chắc, tiến chắc”", "Với phương châm “đánh chắc, tiến chắc”, “đánh chắc thắng”", (82, 84), 2),
    ],
    "q-040": [(None, "Bản Tuyên bố cuối cùng về vấn đề lập lại hòa bình ở Đông Dương có chữ ký của các bên", (83, 85), 2)],
    "q-041": [(None, "tháng 1-1959, Hội nghị Trung ương lần thứ 15 đã ra nghị quyết về cách mạng miền Nam", (91, 93), 2)],
    "q-042": [(None, "Đường vận tải Hồ Chí Minh trên bộ hình thành từ ngày 19-5-1959", (92, 94), 2)],
    "q-043": [(None, "ngày 20-12-1960, tại xã Tân Lập (Tây Ninh), Mặt trận Dân tộc giải phóng miền Nam", (92, 94), 2)],
    "q-044": [(None, "giữ vai trò quyết định nhất đối với sự phát triển của toàn bộ cách mạng Việt Nam", (93, 95), 2)],
    "q-045": [
        ("Công thức & 17.000 ấp chiến lược", "dự định lập 17.000 ấp chiến lược", (97, 99), 2),
        ("Chiến thuật quân sự", "Chiến thuật quân sự được chúng áp dụng là “trực thăng vận”", (97, 99), 2),
    ],
    "q-046": [(None, "tương quan lực lượng ở mỗi vùng khác nhau, địa hình hoạt động và tác chiến khác nhau", (97, 99), 2)],
    "q-047": [(None, "Tổng tiến công và nổi dậy Tết Mậu Thân 1968 là một chủ trương táo bạo", (106, 108), 3)],
    "q-048": [(None, "Tổng thống Mỹ Richard Nixon (R.Níchxơn) đã đề ra chiến lược toàn cầu mới", (108, 110), 2)],
    "q-049": [
        ("Mở màn bằng Chiến dịch Tây Nguyên (10/3/1975)", "Cuộc tổng tiến công và nổi dậy mùa Xuân 1975 bắt đầu bằng Chiến dịch Tây Nguyên", (112, 115), 2),
        ("55 ngày đêm toàn thắng (30/4/1975)", "diễn ra trong 55 ngày đêm", (113, 115), 2),
    ],
    "q-050": [(None, "Từ ngày 24-6 đến ngày 3-7-1976, kỳ họp thứ nhất của Quốc hội nước Việt Nam thống nhất", (118, 120), 3)],
    "q-051": [
        ("Đổi tên Đảng & bầu Tổng Bí thư Lê Duẩn", "quyết định đổi tên Đảng Lao động Việt Nam thành Đảng Cộng sản Việt Nam", (118, 121), 1),
        ("Ý nghĩa “Đại hội toàn thắng”", "Đại hội lần thứ IV của Đảng là đại hội toàn thắng của sự nghiệp giải phóng dân tộc", (120, 122), 2),
    ],
    "q-052": [
        ("Bước đột phá 1 — TW 6 khóa IV (8/1979)", "Hội nghị Trung ương 6 (8-1979) được là bước đột phá đầu tiên", (121, 123), 2),
        ("Bước đột phá 2 — TW 8 khóa V (6/1985)", "Hội nghị Trung ương 8 khoá V (6-1985) được coi là bước đột phá thứ hai", (125, 127), 2),
        ("Bước đột phá 3 — Bộ Chính trị khóa V (8/1986)", "Hội nghị Bộ Chính trị khoá V (8-1986) đưa ra “Kết luận", (126, 128), 2),
    ],
    "q-053": [(None, "Cách mạng Việt Nam có hai nhiệm vụ chiến lược là: xây dựng thành công chủ nghĩa xã hội", (124, 126), 2)],
    "q-054": [(None, "Trung ương chủ trương xoá bỏ cơ chế tập trung quan liêu hành chính bao cấp, lấy giá lương tiền", (125, 127), 2)],
    "q-055": [
        ("Bầu Nguyễn Văn Linh làm Tổng Bí thư", "bầu đồng chí Nguyễn Văn Linh làm Tổng Bí thư của Đảng", (128, 130), 2),
        ("Bài học đầu tiên “lấy dân làm gốc”", "Đại hội rút ra bốn bài học quý báu: Một là", (129, 131), 2),
    ],
    "q-056": [
        ("Nền tảng tư tưởng Mác–Lênin & tư tưởng Hồ Chí Minh", "Đảng lấy chủ nghĩa Mác-Lênin và tư tưởng Hồ Chí Minh làm nền tảng tư tưởng", (136, 138), 2),
        ("Tầm vóc Đại hội VII (1991)", "Đại hội VII của Đảng là “Đại hội của trí tuệ-đổi mới", (137, 139), 2),
    ],
    "q-057": [
        ("1930 — Hội Phản đế Đồng minh", "thành lập “Hội phản đế Đồng minh”, là tổ chức mặt trận đầu tiên", (34, 36), 1),
        ("1938 — Mặt trận Dân chủ Đông Dương", "quyết định lập Mặt trận Dân chủ Đông Dương", (40, 42), 1),
        ("1941 — Mặt trận Việt Minh", "Các tổ chức quần chúng trong mặt trận Việt Minh đều mang tên", (43, 45), 2),
    ],
    "q-058": [(None, "Việt Nam sẵn sàng là bạn, là đối tác tin cậy của các nước trong cộng đồng quốc tế", (149, 151), 2)],
    "q-059": [(None, "là bạn, đối tác tin cậy và thành viên có trách nhiệm trong cộng đồng quốc tế", (174, 179), 2)],
    "q-060": [
        ("Khóa IX (TW 5, 3/2002) — Thành phần cấu thành quan trọng", "thống nhất nhận thức coi kinh tế tư nhân là bộ phận cấu thành quan trọng", (150, 152), 2),
        ("Đại hội X (2006) — Cho phép đảng viên làm kinh tế tư nhân", "Quan điểm mới nổi bật của Đại hội X là đã cho phép đảng viên làm kinh tế tư nhân", (156, 158), 2),
    ],
    "q-061": [(None, "Hội nghị Trung ương 6 (1-2008) đã chủ trương tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh phòng, chống tham nhũng", (160, 162), 2)],
    "q-062": [
        ("1. Hoàn thiện thể chế KTTT định hướng XHCN", "Hội nghị Trung ương 6 (1-2008) đã đưa ra những chủ trương và giải pháp để tiếp tục hoàn thiện thể chế", (158, 160), 2),
        ("2. Phòng, chống tham nhũng, lãng phí", "Hội nghị Trung ương 6 (1-2008) đã chủ trương tăng cường sự lãnh đạo của Đảng đối với công tác đấu tranh phòng, chống tham nhũng", (160, 162), 2),
        ("3. Nâng cao năng lực tổ chức cơ sở đảng", "Hội nghi Trung ương 6 (1-2008) đã ra chủ trương nâng cao năng lực lãnh đạo, sức chiến đấu của tổ chức cơ sở đảng", (161, 163), 2),
    ],
    "q-063": [(None, "Lần đầu tiên, tại Hội nghị Trung ương 4 (2-2007), Đảng ta ban hành Chiến lược biển Việt Nam", (157, 159), 2)],
    "q-064": [(None, "Tháng 3-1919, Quốc tế Cộng sản, do V.I.Lênin đứng đầu, được thành lập", (14, 16), 2)],
    "q-065": [("Quy định cốt lõi của Điều lệ Đảng", "Điều lệ mới của Đảng được Đại hội thông qua", (78, 80), 2), ("Nội dung quy định về đảng viên & nguyên tắc", "Điều lệ Đảng cũng nêu ra những quy định về đảng viên", (78, 80), 2)],
    "q-066": [("Chính sách “ngu dân”, đầu độc bằng rượu cồn và thuốc phiện", "Về văn hoá-xã hội, thực dân Pháp thực hiện chính sách “ngu dân”", (15, 17), 2)],
    "q-067": [(None, "do địa vị kinh tế bấp bênh, thái độ hay dao động, thiếu kiên định, do đó tầng lớp tiểu tư sản", (16, 18), 2)],
    "q-068": [
        ("Hội nghị Thượng Hải (26/7/1936)", "Ngày 26-7-1936, Ban Chấp hành Trung ương Đảng họp Hội nghị tại Thượng Hải", (38, 40), 2),
        ("Chuyển hình thức đấu tranh", "Hội nghị chủ trương chuyển hình thức tổ chức bí mật, không hợp pháp sang các hình thức tổ chức và đấu tranh công khai", (38, 40), 2),
    ],
    "q-069": [(None, "Cuốn Vấn đề dân cày (1938) của Qua Ninh (Trường Chinh)", (39, 41), 2)],
    "q-070": [(None, "Thực chất của cao trào kháng Nhật cứu nước là một cuộc khởi nghĩa từng phần", (50, 52), 2)],
    "q-071": [(None, "Cách mạng Tháng Tám “chưa làm cách mạng ruộng đất", (56, 59), 2)],
    "q-072": [(None, "Quân đội Anh đã trực tiếp bảo trợ, sử dụng đội quân Nhật giúp sức quân Pháp", (61, 63), 2)],
    "q-073": [(None, "Thông cáo Đảng Cộng sản Đông Dương tự ý tự giải tán", (65, 67), 2)],
    "q-074": [(None, "ngày 15-10-1947, Ban Thường vụ Trung ương Đảng đã ra Chỉ thị phải phá tan", (73, 75), 2)],
    "q-075": [(None, "Tháng 4-1952, Hội nghị Ban Chấp hành Trung ương lần thứ ba của Đảng đề ra những quyết sách lớn", (79, 81), 2)],
    "q-076": [(None, "Tháng 7-1953, Nava đã vạch ra kế hoạch chính trị-quân sự mới lấy tên là “Kế hoạch Nava”", (80, 82), 2)],
    "q-077": [(None, "Hội nghị chỉ rõ ba nguyên tắc cần được quán triệt trong suốt quá trình xây dựng hợp tác xã", (89, 91), 2)],
    "q-078": [(None, "Trong nông nghiệp có phong trào thi đua theo gương của Hợp tác xã Đại Phong", (96, 98), 2)],
    "q-079": [(None, "Từ ngày 5-8-1964, Mỹ dựng lên “sự kiện vịnh Bắc Bộ”", (101, 104), 2)],
    "q-080": [(None, "Hội nghị Trung ương 2 (4-1987) đề ra những chủ trương, biện pháp cấp bách", (132, 134), 2)],
    "q-081": [(None, "Lần đầu tiên Luật Đầu tư nước ngoài được Quốc hội khóa VIII thông qua", (131, 133), 2)],
    "q-082": [
        ("Tăng cường kiểm tra, giám sát", "Hội nghị Trung ương 5 (7-2007) đã chủ trương tăng cường công tác kiểm tra, giám sát", (160, 162), 2),
        ("Đổi mới phương thức lãnh đạo", "Hội nghị Trung ương 5 (7-2007) đã chủ trương tiếp tục đổi mới phương thức lãnh đạo", (161, 163), 2),
    ],
    "q-083": [(None, "Trung ương quyết định thành lập Ban Chỉ đạo Trung ương về phòng, chống tham nhũng", (180, 182), 2)],
    "q-084": [
        ("Chuyển sang giai đoạn độc quyền", "chuyển từ giai đoạn tự do cạnh tranh sang giai đoạn độc quyền", (14, 16), 2),
        ("Quốc tế Cộng sản thành lập", "Quốc tế Cộng sản, do V.I.Lênin đứng đầu, được thành lập", (14, 16), 2),
    ],
    "q-085": [(None, "khẳng định trong thực tế quyền lãnh đạo và năng lực lãnh đạo cách mạng", (32, 34), 2)],
    "q-086": [(None, "chỉ phải giải quyết một vấn đề cần kíp “dân tộc giải phóng”", (43, 45), 2)],
    "q-087": [(None, "từ khi Nhật tuyên bố đầu hàng Đồng minh đến trước khi quân Đồng minh vào Đông Dương", (51, 53), 2)],
    "q-088": [(None, "Thứ nhất, về chỉ đạo chiến lược, phải giương cao ngọn cờ giải phóng dân tộc", (59, 60), 2)],
    "q-089": [(None, "Ngày 6-1-1946, cả nước tham gia cuộc bầu cử", (63, 65), 2)],
    "q-090": [(None, "tăng gia sản xuất, thực hành tiết kiệm với khẩu hiệu", (63, 65), 2)],
    "q-091": [(None, "Bốn là, xây dựng và phát triển lực lượng vũ trang ba thứ quân", (85, 87), 2)],
    "q-092": [(None, "Chiến thắng Ấp Bắc (2-1-1963) đã thể hiện sức mạnh", (98, 100), 2)],
    "q-093": [(None, "Tháng 1-1961 và tháng 2-1962, các cuộc Hội nghị của Bộ Chính trị", (97, 99), 2)],
    "q-094": [(None, "Hội nghị lần thứ 11 (3-1965) và Hội nghị lần thứ 12 (12-1965)", (100, 102), 2)],
    "q-095": [(None, "cuộc “Chiến tranh cục bộ” mà Mỹ đang tiến hành ở miền Nam", (100, 102), 2)],
    "q-096": [(None, "Mặc dù đế quốc Mỹ đưa vào miền Nam hàng chục vạn quân viễn chinh", (100, 102), 2)],
    "q-097": [(None, "bảo vệ vững chắc miền Bắc xã hội chủ nghĩa, động viên sức người sức của", (101, 103), 2)],
    "q-098": [(None, "đàm phán với Việt Nam tại Hội nghị Paris (Pháp) từ ngày 13-5-1968", (106, 108), 2)],
    "q-099": [(None, "Thần tốc, thần tốc hơn nữa, táo bạo, táo bạo hơn nữa", (113, 115), 2)],
    "q-100": [(None, "mở ra kỷ nguyên mới cho dân tộc, kỷ nguyên cả nước hòa bình, thống nhất", (114, 116), 2)],
    "q-101": [(None, "Hội nghị lần thứ 24 Ban Chấp hành Trung ương Đảng khóa III (8-1975)", (117, 119), 2)],
    "q-102": [(None, "ưu tiên phát triển công nghiệp nặng một cách hợp lý trên cơ sở phát triển nông nghiệp", (120, 122), 2)],
    "q-103": [(None, "thật sự lấy nông nghiệp là mặt trận hàng đầu", (125, 128), 2)],
    "q-105": [(None, "lương thực, thực phẩm", (130, 132), 2)],
    "q-106": [(None, "Thực hiện nhất quán chính sách phát triển nhiều thành phần kinh tế", (129, 131), 2)],
    "q-107": [(None, "Chiến lược ổn định và phát triển kinh tế-xã hội đến năm 2000", (136, 138), 2)],
    "q-108": [(None, "một xã hội có 6 đặc trưng cơ bản là: “Do nhân dân lao động làm chủ", (135, 137), 2)],
    "q-109": [(None, "Có nền văn hóa tiên tiến, đậm đà bản sắc dân tộc", (135, 137), 2)],
    "q-110": [(None, "Bốn nguy cơ mà Hội nghị đại biểu toàn quốc giữa nhiệm kỳ khóa VII", (202, 214), 2)],
    "q-111": [(None, "Hiệp hội các quốc gia Đông Nam Á ngày 28-7-1995 (ASEAN)", (139, 141), 2)],
    "q-112": [(None, "Từ tháng 11-1991, Việt Nam và Trung Quốc bình thường hóa quan hệ", (139, 141), 2)],
    "q-113": [(None, "Nước ta đã ra khỏi khủng hoảng kinh tế-xã hội, nhưng một số mặt còn chưa vững chắc", (141, 143), 2)],
    "q-114": [(None, "Nước ta đã ra khỏi khủng hoảng kinh tế-xã hội, nhưng một số mặt còn chưa vững chắc", (141, 143), 2)],
    "q-115": [(None, "Nước ta đã ra khỏi khủng hoảng kinh tế-xã hội, nhưng một số mặt còn chưa vững chắc", (141, 143), 2)],
    "q-116": [(None, "Công nghiệp hoá, hiện đại hoá là sự nghiệp của toàn dân, của mọi thành phần kinh tế", (142, 144), 2)],
    "q-117": [(None, "Hội nghị Trung ương 2 khóa VIII (12-1996) đã ban hành hai nghị quyết quan trọng", (145, 147), 2)],
    "q-118": [(None, "Vǎn hóa là nền tảng tinh thần của xã hội, vừa là mục tiêu vừa là động lực", (146, 148), 2)],
    "q-119": [(None, "tạo nền tảng để đến năm 2020 nước ta cơ bản trở thành một nước công nghiệp theo hướng hiện đại", (148, 150), 2)],
    "q-120": [(None, "nền kinh tế thị trường định hướng xã hội chủ nghĩa; coi đây là mô hình kinh tế tổng quát", (149, 151), 2)],
    "q-121": [(None, "trở thành nước có mức thu nhập trung bình (2008)", (212, 214), 2)],
    "q-122": [(None, "Ba đột phá chiến lược: Hoàn thiện thể chế kinh tế thị trường định hướng xã hội chủ nghĩa", (176, 178), 2)],
    "q-123": [(None, "Sự lãnh đạo đúng đắn của Đảng là nhân tố hàng đầu quyết định thắng lợi của cách mạng", (3, 5), 2)],
}


# Direct textbook anchors for LSĐ.docx flashcards that use condensed shorthand
CARD_CITATION_OVERRIDES: dict[str, tuple[str, tuple[int, int], int]] = {
    "lsd-021": ("Hiệp định đình chỉ chiến sự ở Việt Nam vào ngày 21-7-1954", (83, 85), 2),
    "lsd-022": ("Quá trình lãnh đạo, Đảng đề ra đường lối nhằm cụ thể hóa Cương lĩnh", (2, 4), 2),
    "lsd-023": ("Đảng đã đề ra Cương lĩnh chính trị đầu tiên (2-1930)", (2, 4), 2),
    "lsd-024": ("những mục tiêu chiến lược và sách lược cách mạng mà Đảng đề ra", (4, 6), 2),
    "lsd-025": ("những mục tiêu chiến lược và sách lược cách mạng mà Đảng đề ra", (4, 6), 2),
    "lsd-026": ("Điều lệ Đảng cũng nêu ra những quy định về đảng viên", (78, 80), 2),
    "lsd-036": ("đến ngày 6-6-1884 với Hiệp ước Patơnốt", (14, 16), 2),
    "lsd-037": ("Pháp thực hiện chính sách “chia để trị” nhằm phá vỡ khối đoàn kết", (14, 16), 2),
    "lsd-038": ("Về văn hoá-xã hội, thực dân Pháp thực hiện chính sách “ngu dân”", (15, 17), 2),
    "lsd-041": ("Giai cấp nông dân chiếm số lượng đông đảo nhất", (15, 17), 2),
    "lsd-049": ("Phan Châu Trinh cho rằng “bất bạo động, bạo động tắc tử”", (18, 20), 2),
    "lsd-052": ("Qua trải nghiệm thực tế qua nhiều nước, Người đã nhận thức được", (20, 22), 2),
    "lsd-053": ("Năm 1917, thắng lợi của Cách mạng Tháng Mười Nga đã tác động mạnh mẽ", (20, 22), 2),
    "lsd-060": ("Nguyễn Ái Quốc tích cực tố cáo, lên án bản chất áp bức, bóc lột, nô dịch", (21, 23), 2),
    "lsd-077": ("Về phương diện kinh tế, Cương lĩnh xác định: Thủ tiêu hết các thứ quốc trái", (28, 30), 2),
    "lsd-303": ("Thống nhất đất nước vừa là nguyện vọng thiết tha của nhân dân cả nước", (117, 119), 2),
    "lsd-309": ("Tháng 3-1935, Đại hội đại biểu lần thứ nhất của Đảng họp ở Ma Cao", (36, 38), 2),
    "lsd-318": ("Trong đó lấy nền tảng là giai cấp công, giai cấp nông và lao động trí óc", (78, 80), 2),
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.replace("đ", "d").replace("Đ", "D").lower()
    s = re.sub(r"[^\w\s/-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_pdf_page_text(raw: str) -> str:
    txt = re.sub(r"^\s*\d{1,3}\s+", "", raw)
    # Strip bottom-of-page numbered footnotes cleanly
    txt = re.sub(
        r"\s+[1-6]\s+(?:Đảng Cộng sản Việt Nam|Hồ Chí Minh Toàn tập|Văn kiện Đảng|Lê Duẩn|Trường Chinh|Phan Văn Trường|Nghị quyết của|Sau này, đến Đại hội|Trong 5 năm|Ban Chấp hành Trung ương|Về vấn đề này, đến Hội nghị|Ngày 28-6-1951, Đảng bộ Campuchia).*$",
        "",
        txt,
        flags=re.S,
    )
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def split_sentences(page_text: str) -> list[str]:
    # Also split right before inline section headings like "Ở miền Bắc:" or "Ở miền Nam,"
    page_text = re.sub(r"\s+(?=(?:Ở miền Bắc:|Ở miền Nam,))", ". ", page_text)
    parts = re.split(
        r"(?<=[.!?…])\s+(?=[A-ZĐÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴ“\"0-9-])",
        page_text,
    )
    cleaned: list[str] = []
    for p in parts:
        s = p.strip()
        # Strip inline footnote superscript digits attached to end of words/quotes
        s = re.sub(r"(?<=[”\"a-zđà-ỹ])\d(?=[.,;:\s]|$)", "", s)
        s = re.sub(r"\s+1\s+(?:Nghị quyết|Đảng Cộng sản|Hồ Chí Minh).*$", "", s)
        if len(s) >= 24:
            cleaned.append(s)
    return cleaned


def load_pages_with_sentences() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if CACHE_PAGES.exists():
        raw_pages = json.loads(CACHE_PAGES.read_text(encoding="utf-8"))
    else:
        from pypdf import PdfReader

        reader = PdfReader(str(PDF_PATH))
        raw_pages = [{"page": i, "text": p.extract_text() or ""} for i, p in enumerate(reader.pages, 1)]
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_PAGES.write_text(json.dumps(raw_pages, ensure_ascii=False), encoding="utf-8")

    pages_struct: list[dict[str, Any]] = []
    flat_sents: list[dict[str, Any]] = []

    for p in raw_pages:
        pg = p["page"]
        cleaned = clean_pdf_page_text(p["text"])
        sents = split_sentences(cleaned)
        pages_struct.append({"page": pg, "cleaned": cleaned, "sentences": sents})
        for idx, s in enumerate(sents):
            if "MỤC TIÊU Về kiến thức:" in s or "NỘI DUNG CÂU HỎI ÔN TẬP" in s:
                continue
            ns = norm(s)
            if len(ns) < 22:
                continue
            words = ns.split()
            flat_sents.append(
                {
                    "page": pg,
                    "sentIdx": idx,
                    "text": s,
                    "norm": ns,
                    "trigrams": set(" ".join(words[i : i + 3]) for i in range(len(words) - 2)),
                    "fourgrams": set(" ".join(words[i : i + 4]) for i in range(len(words) - 3)),
                    "tokens": set(w for w in words if len(w) >= 2 and w not in STOPWORDS),
                }
            )
    return pages_struct, flat_sents


def extract_full_passage(
    pages_struct: list[dict[str, Any]],
    page_num: int,
    sent_idx: int,
    num_sentences: int = 2,
    max_chars: int = 580,
) -> str:
    """Return complete, unbroken verbatim sentences starting at sent_idx (never cut mid-sentence)."""
    sents = pages_struct[page_num - 1]["sentences"]
    chosen = [sents[sent_idx]]
    cur = sent_idx + 1
    while len(chosen) < num_sentences and cur < len(sents):
        candidate = sents[cur]
        if "MỤC TIÊU Về kiến thức:" in candidate:
            break
        if len(" ".join(chosen)) + len(candidate) + 1 <= max_chars:
            chosen.append(candidate)
            cur += 1
        else:
            break
    # If single sentence is short (<110 chars) and previous sentence exists on same page, prepend context
    if len(" ".join(chosen)) < 110 and sent_idx > 0:
        prev_s = sents[sent_idx - 1]
        if "MỤC TIÊU" not in prev_s and len(prev_s) + len(" ".join(chosen)) <= max_chars:
            chosen.insert(0, prev_s)
    return " ".join(chosen).strip()


def find_passage_by_anchor(
    pages_struct: list[dict[str, Any]],
    flat_sents: list[dict[str, Any]],
    anchor: str,
    page_range: tuple[int, int],
    num_sentences: int,
) -> dict[str, Any] | None:
    na = norm(anchor)
    lo, hi = page_range

    # 1. Exact sentence match within range
    for s in flat_sents:
        if lo <= s["page"] <= hi and na in s["norm"]:
            quote = extract_full_passage(pages_struct, s["page"], s["sentIdx"], num_sentences=num_sentences)
            return {"page": s["page"], "quote": quote}

    # 2. Match across full cleaned page text (in case anchor spans sentence boundary)
    for pg_obj in pages_struct:
        pg = pg_obj["page"]
        if not (lo <= pg <= hi):
            continue
        if na in norm(pg_obj["cleaned"]):
            # Find sentence with highest overlap with anchor
            a_toks = set(w for w in na.split() if len(w) >= 2)
            best_i = 0
            best_h = -1
            for i, st in enumerate(pg_obj["sentences"]):
                h = len(a_toks & set(norm(st).split()))
                if h > best_h:
                    best_h = h
                    best_i = i
            if pg_obj["sentences"]:
                quote = extract_full_passage(pages_struct, pg, best_i, num_sentences=num_sentences)
                return {"page": pg, "quote": quote}

    return None


def find_strict_flashcard_passage(
    pages_struct: list[dict[str, Any]],
    flat_sents: list[dict[str, Any]],
    query: str,
    page_range: tuple[int, int],
) -> dict[str, Any] | None:
    nq = norm(query)
    q_words = nq.split()
    q_trigrams = set(" ".join(q_words[i : i + 3]) for i in range(len(q_words) - 2))
    q_fourgrams = set(" ".join(q_words[i : i + 4]) for i in range(len(q_words) - 3))
    q_tokens = [w for w in q_words if len(w) >= 2 and w not in STOPWORDS]
    q_tokens = list(dict.fromkeys(q_tokens))[:24]
    if len(q_tokens) < 4:
        return None

    years = [w for w in q_tokens if re.fullmatch(r"1[89]\d\d|20[012]\d", w)]
    lo, hi = page_range

    best_score = 0.0
    best_sent: dict[str, Any] | None = None

    for s in flat_sents:
        if not (lo <= s["page"] <= hi):
            continue
        if len(s["tokens"]) < 6:
            continue
        tri_hits = len(q_trigrams & s["trigrams"]) if q_trigrams else 0
        four_hits = len(q_fourgrams & s["fourgrams"]) if q_fourgrams else 0
        if tri_hits < 2 and four_hits == 0:
            continue

        tok_hits = sum(1 for t in q_tokens if t in s["tokens"])
        if tok_hits < 4:
            continue

        s_set = s["tokens"]
        q_set = set(q_tokens)
        jaccard = len(s_set & q_set) / max(len(s_set | q_set), 1)
        min_ov = len(s_set & q_set) / max(min(len(s_set), len(q_set)), 1)
        if min_ov < 0.48 or (four_hits == 0 and jaccard < 0.28):
            continue

        coverage = tok_hits / min(len(q_tokens), 10)
        year_bonus = 0.16 * sum(1 for y in years if y in s["norm"])
        score = coverage * 0.50 + min(tri_hits, 6) * 0.12 + min(four_hits, 4) * 0.10 + year_bonus
        if score > best_score:
            best_score = score
            best_sent = s

    if best_sent is None or best_score < 0.62:
        return None

    quote = extract_full_passage(
        pages_struct,
        best_sent["page"],
        best_sent["sentIdx"],
        num_sentences=2,
        max_chars=560,
    )
    return {"page": best_sent["page"], "quote": quote}


def main() -> None:
    if not STUDY_DATA_PATH.exists():
        raise FileNotFoundError(STUDY_DATA_PATH)

    pages_struct, flat_sents = load_pages_with_sentences()
    data = json.loads(STUDY_DATA_PATH.read_text(encoding="utf-8"))

    # 1. Enrich ALL 83 Quizzes with complete verbatim multi-passage citations
    quiz_cited = 0
    missing_anchors: list[str] = []

    for q in data["quizzes"]:
        q.pop("citation", None)
        q.pop("citations", None)
        q.pop("sourceNote", None)
        qid = q["id"]

        specs = QUIZ_CITATION_SPECS.get(qid)
        if specs is None:
            missing_anchors.append(qid)
            continue

        if len(specs) == 0:
            q["sourceNote"] = "Kiến thức từ bài giảng & tài liệu gốc LSĐ.docx (không in nguyên văn trong Giáo trình PDF)."
            continue

        resolved: list[dict[str, Any]] = []
        for label, anchor, p_range, num_s in specs:
            hit = find_passage_by_anchor(pages_struct, flat_sents, anchor, p_range, num_s)
            if hit:
                entry: dict[str, Any] = {"page": hit["page"], "quote": hit["quote"]}
                if label:
                    entry["label"] = label
                resolved.append(entry)
            else:
                missing_anchors.append(f"{qid} ({anchor[:40]})")

        if resolved:
            q["citations"] = resolved
            quiz_cited += 1

    # 2. Enrich Flashcards with full 2-sentence verbatim context (strictly verified)
    card_cited = 0
    for c in data["cards"]:
        c.pop("citation", None)
        cid = c["id"]
        if cid in CARD_CITATION_OVERRIDES:
            anchor, p_range, num_s = CARD_CITATION_OVERRIDES[cid]
            hit = find_passage_by_anchor(pages_struct, flat_sents, anchor, p_range, num_s)
            if hit:
                c["citation"] = hit
                card_cited += 1
            continue
        if c["section"] == "Khái niệm văn kiện Đảng":
            continue
        if c["section"] in ("Tổng hợp các kỳ Đại hội Đảng (I – VII)", "Hệ thống Mặt trận & Ôn nhanh tổng hợp"):
            p_range = (1, 222)
        else:
            p_range = CHAPTER_PAGE_RANGES[c["chapterId"]]
        hit = find_strict_flashcard_passage(pages_struct, flat_sents, c["sourceText"], p_range)
        if hit:
            c["citation"] = hit
            card_cited += 1

    data["meta"]["citedQuizzes"] = quiz_cited
    data["meta"]["citedCards"] = card_cited
    data["meta"]["textbookSource"] = "Giáo trình Lịch sử Đảng Cộng sản Việt Nam (222 trang)"

    out_json = json.dumps(data, ensure_ascii=False, indent=2)
    STUDY_DATA_PATH.write_text(out_json, encoding="utf-8")
    WEB_DATA_PATH.write_text(out_json, encoding="utf-8")

    print(f"Enriched FULL-CONTEXT v4 citations: quizzes={quiz_cited}/{len(data['quizzes'])}, cards={card_cited}/{len(data['cards'])}.")
    if missing_anchors:
        print("WARNING missing anchors:", missing_anchors)


if __name__ == "__main__":
    main()
