"""
Extract and build the structured Congress Match dataset (`congress_match.json`)
strictly from `Giáo trình Lịch sử Đảng.pdf` (cached at `data/.cache/textbook_pages.json`).

Coverage (to the very last Congress in the textbook):
  - Hội nghị thành lập Đảng (6/1–7/2/1930) + Hội nghị TW lần thứ nhất (10/1930)
  - Đại hội I (3/1935) -> Đại hội XII (1/2016)
  - Hội nghị đại biểu toàn quốc giữa nhiệm kỳ khóa VII (1/1994)

Every match pair carries a verbatim quote & page number that is programmatically
verified against `data/.cache/textbook_pages.json`.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
PDF_PATH = DATA_DIR / "raw" / "Giáo trình Lịch sử Đảng.pdf"
CACHE_PATH = DATA_DIR / ".cache" / "textbook_pages.json"
OUT_PATH = DATA_DIR / "processed" / "congress_match.json"
WEB_OUT_PATH = ROOT_DIR / "web" / "public" / "data" / "congress_match.json"
REPORT_PATH = DATA_DIR / "processed" / "congress_fact_check.json"


def load_or_build_textbook_pages() -> list[dict]:
    """Load cached textbook pages or build cache directly from the raw PDF."""
    if CACHE_PATH.exists():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))

    if not PDF_PATH.exists():
        raise FileNotFoundError(f"Missing raw textbook PDF at {PDF_PATH}")

    from pypdf import PdfReader

    reader = PdfReader(str(PDF_PATH))
    pages = [{"page": idx + 1, "text": page.extract_text() or ""} for idx, page in enumerate(reader.pages)]
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    return pages


def normalize_for_match(text: str) -> str:
    """Normalize whitespace, hyphenation and case for strict substring verification."""
    text = unicodedata.normalize("NFC", text)
    # Fix line-break hyphenation and collapse whitespace
    text = re.sub(r"-\s*\n\s*", "-", text)
    text = re.sub(r"(\d),\s+(\d)", r"\1,\2", text)
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("“", '"').replace("”", '"').replace("’", "'")
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text


CATEGORIES = [
    {
        "id": "time_place",
        "label": "Mốc thời gian & Địa điểm",
        "emoji": "📅",
        "description": "Ngày/tháng/năm tổ chức và địa điểm của từng kỳ Đại hội từ 1930 đến 2016",
    },
    {
        "id": "personnel_scale",
        "label": "Nhân sự & Quy mô Đại hội",
        "emoji": "👥",
        "description": "Tổng Bí thư/Chủ tịch Đảng, số đại biểu, số đảng viên và quy mô BCH Trung ương",
    },
    {
        "id": "core_content",
        "label": "Nội dung, Văn kiện & Chủ đề",
        "emoji": "📜",
        "description": "Tên gọi gắn liền, văn kiện lịch sử, chủ đề và đường lối trọng tâm từng kỳ",
    },
    {
        "id": "key_changes",
        "label": "Điều thay đổi & Bước ngoặt tư duy",
        "emoji": "🔄",
        "description": "Đổi tên Đảng, thay đổi mô hình kinh tế, đặc trưng CNXH, đối ngoại và xây dựng Đảng",
    },
    {
        "id": "numbers_evolution",
        "label": "Số liệu & Chỉ tiêu thay đổi",
        "emoji": "🔢",
        "description": "Biến động các con số cốt lõi (đặc trưng, phương hướng, mối quan hệ lớn, lạm phát, GDP, đảng viên...)",
    },
]


CONGRESSES = [
    {
        "id": "hn-1930",
        "order": 1,
        "shortName": "Hội nghị thành lập Đảng (1930)",
        "fullName": "Hội nghị thành lập Đảng Cộng sản Việt Nam (có giá trị như một Đại hội Đảng)",
        "chapterId": "ch1",
        "time": "6/1 – 7/2/1930 (lấy 3/2 dương lịch làm ngày kỷ niệm)",
        "location": "Cửu Long (Hồng Kông, Trung Quốc)",
        "leader": "Chủ trì: Nguyễn Ái Quốc (phái viên Quốc tế Cộng sản)",
        "delegates": "4 đại biểu (2 ĐCSĐD + 2 ANCSĐ) dưới sự chủ trì của Nguyễn Ái Quốc",
        "partyMembers": "Hợp nhất 2 tổ chức cộng sản (24/2/1930 chấp nhận ĐDCSLĐ gia nhập)",
        "centralCommittee": "Chủ trương lập Ban Trung ương lâm thời",
        "themeOrLabel": "Hợp nhất các tổ chức cộng sản, thông qua Cương lĩnh chính trị đầu tiên",
        "highlights": [
            "Thông qua Chánh cương vắn tắt, Sách lược vắn tắt (Cương lĩnh chính trị đầu tiên), Chương trình tóm tắt và Điều lệ vắn tắt",
            "Đặt nhiệm vụ chống đế quốc, giành độc lập dân tộc lên hàng đầu",
            "Chấm dứt khủng hoảng bế tắc về đường lối cứu nước",
        ],
        "changes": [
            "Định tên Đảng là Đảng Cộng sản Việt Nam (đến HN TW 1 tháng 10/1930 đổi thành Đảng Cộng sản Đông Dương)",
            "Hợp nhất các tổ chức cộng sản phân tán năm 1929 thành một chính đảng duy nhất",
        ],
        "numbers": [
            "5 điểm lớn do Nguyễn Ái Quốc nêu ra cần thảo luận và thống nhất",
            "2 văn kiện hợp thành Cương lĩnh chính trị đầu tiên (Chánh cương vắn tắt & Sách lược vắn tắt)",
            "Xuất bản 1 tạp chí lý luận và 3 tờ báo tuyên truyền của Đảng",
        ],
        "pages": "26–31",
    },
    {
        "id": "dh-1",
        "order": 2,
        "shortName": "Đại hội I (3/1935)",
        "fullName": "Đại hội đại biểu lần thứ nhất của Đảng Cộng sản Đông Dương",
        "chapterId": "ch1",
        "time": "Tháng 3/1935",
        "location": "Ma Cao (Trung Quốc)",
        "leader": "Tổng Bí thư: Lê Hồng Phong (Nguyễn Ái Quốc làm đại diện Đảng bên cạnh QTCS)",
        "delegates": "Không nêu con số cụ thể trong giáo trình",
        "partyMembers": "Đánh dấu phục hồi hệ thống tổ chức Đảng sau khủng bố trắng 1930–1931",
        "centralCommittee": "Bầu BCH Trung ương mới và đoàn đại biểu dự Đại hội VII QTCS",
        "themeOrLabel": "Đánh dấu sự phục hồi hệ thống tổ chức của Đảng và phong trào quần chúng",
        "highlights": [
            "Đề ra 3 nhiệm vụ trước mắt: củng cố phát triển Đảng; tập hợp quần chúng; tuyên truyền chống đế quốc, chống chiến tranh, ủng hộ Liên Xô và CM Trung Quốc",
            "Thông qua Nghị quyết chính trị, Điều lệ Đảng và các nghị quyết về vận động quần chúng",
        ],
        "changes": [
            "Phục hồi hệ thống tổ chức Đảng sau thời kỳ Ban Chỉ huy ở ngoài điều hành (1934)",
            "Hạn chế: vẫn chưa đặt nhiệm vụ giải phóng dân tộc lên hàng đầu, còn gắn chặt phản đế với điền địa (chỉ bắt đầu khắc phục từ Hội nghị TW tháng 7/1936)",
        ],
        "numbers": [
            "3 nhiệm vụ trước mắt",
        ],
        "pages": "37–38",
    },
    {
        "id": "dh-2",
        "order": 3,
        "shortName": "Đại hội II (2/1951)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ II của Đảng",
        "chapterId": "ch1",
        "time": "11 – 19/2/1951",
        "location": "Xã Vinh Quang (nay là Kim Bình), huyện Chiêm Hóa, tỉnh Tuyên Quang",
        "leader": "Chủ tịch Đảng: Hồ Chí Minh • Tổng Bí thư: Trường Chinh",
        "delegates": "158 đại biểu chính thức, 53 đại biểu dự khuyết",
        "partyMembers": "Hơn 766.000 đảng viên toàn Đảng",
        "centralCommittee": "BCH TW: 19 chính thức, 10 dự khuyết • Bộ Chính trị: 7 chính thức, 1 dự khuyết",
        "themeOrLabel": "Đại hội kháng chiến kiến quốc",
        "highlights": [
            "Thông qua Chính cương của Đảng Lao động Việt Nam (phản ánh Báo cáo của Trường Chinh)",
            "Xác định 3 tính chất xã hội VN: dân chủ nhân dân, một phần thuộc địa và nửa phong kiến",
            "Động lực cách mạng gồm 4 giai cấp (công nhân, nông dân, tiểu tư sản, tư sản dân tộc) và thân sĩ yêu nước; nền tảng là công–nông–lao động trí óc",
        ],
        "changes": [
            "Tách Đảng Cộng sản Đông Dương để mỗi nước VN, Lào, Campuchia có một đảng riêng",
            "Ở Việt Nam: Đảng ra hoạt động công khai, đổi tên thành Đảng Lao động Việt Nam",
            "Điều lệ mới: 13 chương, 71 điều",
        ],
        "numbers": [
            "158 ĐB chính thức, 53 ĐB dự khuyết / hơn 766.000 đảng viên",
            "3 tính chất xã hội • 4 giai cấp động lực • 15 chính sách lớn • Điều lệ 13 chương, 71 điều",
            "BCH TW: 19 chính thức, 10 dự khuyết • BCT: 7 chính thức, 1 dự khuyết",
        ],
        "pages": "77–79",
    },
    {
        "id": "dh-3",
        "order": 4,
        "shortName": "Đại hội III (9/1960)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ III của Đảng",
        "chapterId": "ch2",
        "time": "Tháng 9/1960",
        "location": "Thủ đô Hà Nội",
        "leader": "Chủ tịch Đảng: Hồ Chí Minh • Bí thư thứ nhất BCH TW: Lê Duẩn",
        "delegates": "Không nêu con số cụ thể trong giáo trình",
        "partyMembers": "Không nêu con số cụ thể trong giáo trình",
        "centralCommittee": "BCH TW: 47 chính thức, 31 dự khuyết • Bộ Chính trị: 11 chính thức, 2 dự khuyết",
        "themeOrLabel": "Đại hội xây dựng chủ nghĩa xã hội ở miền Bắc và đấu tranh hòa bình thống nhất nước nhà",
        "highlights": [
            "Hoàn chỉnh đường lối tiến hành đồng thời 2 chiến lược cách mạng ở hai miền: CM XHCN ở miền Bắc (vai trò quyết định nhất) và CM DTDCND ở miền Nam (vai trò quyết định trực tiếp)",
            "Đề ra Kế hoạch 5 năm lần thứ nhất (1961–1965) ở miền Bắc",
            "Công nghiệp hóa XHCN là nhiệm vụ trung tâm trong suốt thời kỳ quá độ",
        ],
        "changes": [
            "Quyết nghị lấy ngày 3 tháng 2 dương lịch hằng năm làm ngày kỷ niệm thành lập Đảng (tr. 27)",
            "Thay chức danh Tổng Bí thư bằng Bí thư thứ nhất BCH TW (Lê Duẩn)",
            "Chuyển từ kế hoạch 3 năm cải tạo XHCN (1958–1960) sang Kế hoạch 5 năm lần thứ nhất (1961–1965)",
        ],
        "numbers": [
            "2 chiến lược cách mạng đồng thời ở hai miền",
            "BCH TW: 47 chính thức, 31 dự khuyết • BCT: 11 chính thức, 2 dự khuyết",
            "Kế hoạch 5 năm lần thứ nhất (1961–1965); đến 1965 bộ đội chi viện miền Nam tăng 9 lần, vật chất tăng 10 lần so với 1961",
        ],
        "pages": "27, 93–97",
    },
    {
        "id": "dh-4",
        "order": 5,
        "shortName": "Đại hội IV (12/1976)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ IV của Đảng",
        "chapterId": "ch2",
        "time": "14 – 20/12/1976",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Lê Duẩn",
        "delegates": "1.008 đại biểu (và 29 đoàn đại biểu quốc tế)",
        "partyMembers": "Hơn 1,5 triệu đảng viên trên cả nước",
        "centralCommittee": "BCH TW: 101 chính thức, 32 dự khuyết",
        "themeOrLabel": "Đại hội toàn thắng của sự nghiệp giải phóng dân tộc, thống nhất Tổ quốc, đưa cả nước tiến lên CNXH",
        "highlights": [
            "Nêu 3 đặc điểm lớn của CMVN (lớn nhất: từ sản xuất nhỏ tiến thẳng lên CNXH bỏ qua giai đoạn phát triển TBCN)",
            "Đường lối chung: nắm vững chuyên chính vô sản, tiến hành đồng thời 3 cuộc cách mạng (QHSX, KH-KT, tư tưởng–văn hóa; trong đó KH-KT là then chốt)",
            "Nhận thức mới về CNXH gồm 4 đặc trưng cơ bản (chế độ làm chủ tập thể, nền sản xuất lớn, nền văn hóa mới, con người mới XHCN)",
            "Thông qua Kế hoạch 5 năm (1976–1980) với 2 mục tiêu cơ bản và cấp bách",
        ],
        "changes": [
            "Đổi tên Đảng Lao động Việt Nam thành Đảng Cộng sản Việt Nam (trở lại tên gọi năm 1930)",
            "Khôi phục chức danh Tổng Bí thư (từ Bí thư thứ nhất ở ĐH III)",
            "Hạn chế: dự kiến nóng vội hoàn thành đưa sản xuất nhỏ lên sản xuất lớn XHCN trong khoảng 20 năm để kết thúc thời kỳ quá độ",
        ],
        "numbers": [
            "1.008 đại biểu / hơn 1,5 triệu đảng viên / 29 đoàn quốc tế",
            "BCH TW: 101 chính thức, 32 dự khuyết",
            "3 đặc điểm lớn • 3 cuộc cách mạng • 4 đặc trưng cơ bản của CNXH • dự kiến nóng vội ~20 năm kết thúc quá độ",
        ],
        "pages": "119–121",
    },
    {
        "id": "dh-5",
        "order": 6,
        "shortName": "Đại hội V (3/1982)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ V của Đảng",
        "chapterId": "ch2",
        "time": "27 – 31/3/1982",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Lê Duẩn (sau khi Lê Duẩn mất 10/7/1986, HN bất thường 14/7/1986 bầu Trường Chinh làm TBT)",
        "delegates": "1.033 đại biểu (và 47 đoàn đại biểu quốc tế)",
        "partyMembers": "Hơn 1,7 triệu đảng viên cả nước",
        "centralCommittee": "BCH TW: 116 chính thức • Bộ Chính trị: 13 chính thức",
        "themeOrLabel": "Xác định chặng đường đầu tiên của thời kỳ quá độ, coi nông nghiệp là mặt trận hàng đầu",
        "highlights": [
            "Xác định 2 nhiệm vụ chiến lược: xây dựng thành công CNXH (đặt lên hàng đầu) và bảo vệ vững chắc Tổ quốc XHCN",
            "Nội dung CNH trong chặng đường đầu tiên: tập trung phát triển mạnh nông nghiệp, coi nông nghiệp là mặt trận hàng đầu; đẩy mạnh hàng tiêu dùng và chọn lọc CN nặng",
        ],
        "changes": [
            "Bổ sung quan điểm mới so với ĐH IV: khẳng định nước ta đang ở chặng đường đầu tiên của thời kỳ quá độ (1981–1985 và kéo dài đến những năm 1990), không nóng vội kết thúc nhanh",
            "Điều chỉnh trọng tâm CNH từ ưu tiên công nghiệp nặng quy mô lớn (ĐH IV) sang coi nông nghiệp là mặt trận hàng đầu",
            "Trong khóa V xuất hiện bước đột phá thứ 2 (HN TW 8 tháng 6/1985: xóa bao cấp, giá–lương–tiền) và bước đột phá thứ 3 (HN BCT tháng 8/1986)",
        ],
        "numbers": [
            "1.033 đại biểu / hơn 1,7 triệu đảng viên / 47 đoàn quốc tế",
            "BCH TW: 116 chính thức • BCT: 13 chính thức",
            "2 nhiệm vụ chiến lược",
        ],
        "pages": "124–129",
    },
    {
        "id": "dh-6",
        "order": 7,
        "shortName": "Đại hội VI (12/1986)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ VI của Đảng",
        "chapterId": "ch3",
        "time": "15 – 18/12/1986",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Nguyễn Văn Linh",
        "delegates": "1.129 đại biểu (và 32 đoàn đại biểu quốc tế)",
        "partyMembers": "Gần 2 triệu đảng viên cả nước",
        "centralCommittee": "BCH TW: 124 chính thức • Bộ Chính trị: 13 chính thức",
        "themeOrLabel": "Đại hội khởi xướng đường lối đổi mới toàn diện",
        "highlights": [
            "Nhìn thẳng vào sự thật, đánh giá đúng sự thật, nói rõ sự thật; chỉ ra bệnh chủ quan duy ý chí thời kỳ 1975–1986",
            "Rút ra 4 bài học quý báu (bài học đầu tiên: 'lấy dân làm gốc')",
            "Thực hiện 3 chương trình kinh tế lớn (lương thực–thực phẩm, hàng tiêu dùng, hàng xuất khẩu), 5 phương hướng lớn phát triển kinh tế, 4 nhóm chính sách xã hội",
            "Thực hiện phương châm 'dân biết, dân bàn, dân làm, dân kiểm tra'",
        ],
        "changes": [
            "Khởi xướng đường lối đổi mới toàn diện, trước hết là đổi mới tư duy kinh tế",
            "Xóa bỏ cơ chế tập trung quan liêu, hành chính, bao cấp → hạch toán kinh doanh, kết hợp kế hoạch với thị trường, nhất quán phát triển nhiều thành phần kinh tế",
            "Trong khóa VI: HN TW 6 (3/1989) lần đầu dùng khái niệm 'hệ thống chính trị' thay cho 'hệ thống chuyên chính vô sản' và nêu 6 nguyên tắc chỉ đạo đổi mới",
        ],
        "numbers": [
            "1.129 đại biểu / gần 2 triệu đảng viên / 32 đoàn quốc tế",
            "BCH TW: 124 chính thức • BCT: 13 chính thức",
            "Lạm phát tăng từ 300% (1985) lên 774% (1986) → giảm từ 774,7% (1986) xuống 67,1% (1991)",
            "4 bài học quý báu • 3 chương trình kinh tế lớn • 5 phương hướng kinh tế • 4 nhóm chính sách xã hội",
        ],
        "pages": "129–135",
    },
    {
        "id": "dh-7",
        "order": 8,
        "shortName": "Đại hội VII (6/1991)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ VII của Đảng",
        "chapterId": "ch3",
        "time": "24 – 27/6/1991",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Đỗ Mười",
        "delegates": "1.176 đại biểu",
        "partyMembers": "Trên 2 triệu đảng viên cả nước",
        "centralCommittee": "BCH TW: 146 ủy viên • Bộ Chính trị: 13 đồng chí",
        "themeOrLabel": "Đại hội của trí tuệ–đổi mới, dân chủ–kỷ cương–đoàn kết",
        "highlights": [
            "Thông qua Cương lĩnh xây dựng đất nước trong thời kỳ quá độ lên CNXH (Cương lĩnh 1991): 5 bài học lớn, 6 đặc trưng cơ bản, 7 phương hướng lớn",
            "Lần đầu thông qua Chiến lược ổn định và phát triển KT-XH đến năm 2000 (mục tiêu GDP năm 2000 tăng gấp đôi năm 1990)",
            "Tổng kết 5 bài học bước đầu qua 5 năm đổi mới",
        ],
        "changes": [
            "Lần đầu tiên giương cao ngọn cờ tư tưởng Hồ Chí Minh: khẳng định lấy chủ nghĩa Mác–Lênin và tư tưởng Hồ Chí Minh là nền tảng tư tưởng và kim chỉ nam cho hành động",
            "Định hình nền kinh tế hàng hóa nhiều thành phần, vận động theo cơ chế thị trường có sự quản lý của Nhà nước, theo định hướng XHCN",
            "Trong khóa VII: HN TW 3 (6/1992) lần đầu đưa ra chủ trương tự đổi mới, tự chỉnh đốn Đảng; năm 1995 gia nhập ASEAN (28/7) và thiết lập ngoại giao Việt Nam–Hoa Kỳ (11/7)",
        ],
        "numbers": [
            "1.176 đại biểu / trên 2 triệu đảng viên • BCH TW: 146 ủy viên • BCT: 13 đồng chí",
            "Cương lĩnh 1991: 5 bài học lớn • 6 đặc trưng cơ bản • 7 phương hướng lớn",
            "GDP 1991–1995 đạt 8,2% (KH: 5,5–6,5%) • Lạm phát giảm từ 67,1% (1991) xuống 12,7% (1995)",
        ],
        "pages": "135–140",
    },
    {
        "id": "dh-7-mid",
        "order": 9,
        "shortName": "Hội nghị giữa nhiệm kỳ khóa VII (1/1994)",
        "fullName": "Hội nghị đại biểu toàn quốc giữa nhiệm kỳ của Đảng (khóa VII)",
        "chapterId": "ch3",
        "time": "Tháng 1/1994",
        "location": "Hà Nội (lần đầu tiên Đảng tổ chức Hội nghị giữa nhiệm kỳ)",
        "leader": "Tổng Bí thư: Đỗ Mười (nhiệm kỳ khóa VII)",
        "delegates": "Hội nghị đại biểu toàn quốc giữa nhiệm kỳ đầu tiên của Đảng",
        "partyMembers": "Nhiệm kỳ khóa VII",
        "centralCommittee": "Bầu bổ sung 20 ủy viên Trung ương Đảng mới",
        "themeOrLabel": "Chỉ rõ 4 nguy cơ và lần đầu khẳng định xây dựng Nhà nước pháp quyền Việt Nam",
        "highlights": [
            "Chỉ rõ 4 nguy cơ: tụt hậu xa hơn về kinh tế; chệch hướng XHCN; nạn tham nhũng và tệ quan liêu; 'diễn biến hòa bình' của các thế lực thù địch",
            "Cụ thể hóa Nghị quyết ĐH VII và đánh giá thách thức lớn đan xen cơ hội lớn",
        ],
        "changes": [
            "Lần đầu tiên Đảng tổ chức Hội nghị đại biểu toàn quốc giữa nhiệm kỳ",
            "Lần đầu tiên trong Văn kiện của Đảng khẳng định xây dựng Nhà nước pháp quyền Việt Nam của nhân dân, do nhân dân, vì nhân dân",
        ],
        "numbers": [
            "4 nguy cơ lớn đối với cách mạng nước ta",
            "Bầu bổ sung 20 ủy viên Trung ương Đảng mới",
        ],
        "pages": "141",
    },
    {
        "id": "dh-8",
        "order": 10,
        "shortName": "Đại hội VIII (6–7/1996)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ VIII của Đảng",
        "chapterId": "ch3",
        "time": "28/6 – 1/7/1996",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Đỗ Mười (đến HN TW 4 khóa VIII tháng 12/1997 bầu Lê Khả Phiêu làm Tổng Bí thư)",
        "delegates": "1.198 đại biểu",
        "partyMembers": "Hơn 2,1 triệu đảng viên trong cả nước",
        "centralCommittee": "Không nêu tổng số UV TW trong giáo trình",
        "themeOrLabel": "Bước ngoặt chuyển sang thời kỳ mới đẩy mạnh công nghiệp hóa, hiện đại hóa",
        "highlights": [
            "Tổng kết 10 năm đổi mới (1986–1996): khẳng định nước ta đã ra khỏi khủng hoảng kinh tế–xã hội",
            "Rút ra 6 bài học chủ yếu qua 10 năm đổi mới (coi xây dựng Đảng là nhiệm vụ then chốt)",
            "Đề ra 6 quan điểm về công nghiệp hóa trong thời kỳ mới (KH&CN là động lực, nguồn lực con người là yếu tố cơ bản)",
        ],
        "changes": [
            "Chuyển từ chặng đường đầu chuẩn bị tiền đề sang thời kỳ mới đẩy mạnh công nghiệp hóa, hiện đại hóa đất nước",
            "Bổ sung đặc trưng tổng quát về mục tiêu xây dựng CNXH: 'Dân giàu, nước mạnh, xã hội công bằng, văn minh'",
            "Trong khóa VIII: HN TW 2 (12/1996) coi GD-ĐT cùng KH&CN là quốc sách hàng đầu; HN TW 5 (7/1998) ban hành 'Tuyên ngôn văn hóa' của Đảng",
        ],
        "numbers": [
            "1.198 đại biểu / hơn 2,1 triệu đảng viên",
            "Tổng kết 10 năm đổi mới • 6 bài học chủ yếu • 6 quan điểm về công nghiệp hóa",
            "GDP bình quân 1996–2000 đạt 7%/năm (chỉ tiêu ĐH VIII đề ra 9–10% không đạt do khủng hoảng tài chính 1997)",
        ],
        "pages": "142–148",
    },
    {
        "id": "dh-9",
        "order": 11,
        "shortName": "Đại hội IX (4/2001)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ IX của Đảng",
        "chapterId": "ch3",
        "time": "19 – 22/4/2001",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Nông Đức Mạnh",
        "delegates": "1.168 đại biểu",
        "partyMembers": "Hơn 2,2 triệu đảng viên trong cả nước",
        "centralCommittee": "BCH TW: 150 ủy viên • Bộ Chính trị: 15 đồng chí",
        "themeOrLabel": "Đại hội mở đầu thế kỷ XXI, xác lập mô hình kinh tế thị trường định hướng XHCN",
        "highlights": [
            "Thông qua Chiến lược phát triển KT-XH 2001–2010: ra khỏi tình trạng kém phát triển, tạo nền tảng đến năm 2020 cơ bản trở thành nước công nghiệp theo hướng hiện đại, GDP 2010 gấp đôi năm 2000",
            "Xác định rõ khái niệm và nội dung cơ bản của Tư tưởng Hồ Chí Minh",
            "Xác định động lực chủ yếu phát triển đất nước là đại đoàn kết toàn dân trên cơ sở liên minh công–nông–trí thức",
        ],
        "changes": [
            "Lần đầu xác định 'kinh tế thị trường định hướng XHCN' là mô hình kinh tế tổng quát trong thời kỳ quá độ (phát triển từ 'kinh tế hàng hóa nhiều thành phần' ở ĐH VII–VIII)",
            "Làm rõ nhận thức mới về 'bỏ qua chế độ TBCN': bỏ qua vị trí thống trị của QHSX và KTTT TBCN, nhưng kế thừa thành tựu KH–CN nhân loại",
            "Đối ngoại chuyển từ 'muốn là bạn' sang 'Việt Nam sẵn sàng là bạn, là đối tác tin cậy của các nước trong cộng đồng quốc tế'",
        ],
        "numbers": [
            "1.168 đại biểu / hơn 2,2 triệu đảng viên • BCH TW: 150 ủy viên • BCT: 15 đồng chí",
            "GDP tăng từ 15,5 tỷ USD (1991) lên trên 35 tỷ USD (2000) • Mục tiêu 2020 cơ bản thành nước công nghiệp theo hướng hiện đại",
            "GDP bình quân 2001–2005 đạt 7,5%/năm",
        ],
        "pages": "148–155, 198",
    },
    {
        "id": "dh-10",
        "order": 12,
        "shortName": "Đại hội X (4/2006)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ X của Đảng",
        "chapterId": "ch3",
        "time": "18 – 25/4/2006",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Nông Đức Mạnh (bầu lại)",
        "delegates": "1.176 đại biểu",
        "partyMembers": "Hơn 3,1 triệu đảng viên trong cả nước",
        "centralCommittee": "BCH TW: 160 chính thức, 21 dự khuyết • Bộ Chính trị: 14 đồng chí",
        "themeOrLabel": "Nâng cao năng lực lãnh đạo và sức chiến đấu của Đảng... sớm đưa nước ta ra khỏi tình trạng kém phát triển",
        "highlights": [
            "Tổng kết 20 năm đổi mới và rút ra 5 bài học",
            "Đẩy mạnh CNH–HĐH gắn với phát triển kinh tế tri thức; chủ động, tích cực hội nhập kinh tế quốc tế",
            "Trong khóa X: HN TW 4 (2/2007) lần đầu ban hành Chiến lược biển Việt Nam đến năm 2020; HN TW 7 (2008) lần đầu ra quyết sách đồng thời về tam nông",
        ],
        "changes": [
            "Lần đầu đặt chú trọng hàng đầu đến xây dựng, chỉnh đốn Đảng làm thành tố đầu tiên của chủ đề Đại hội",
            "Bổ sung 2 đặc trưng mới của CNXH so với Cương lĩnh 1991 (6 → 8 đặc trưng): 'dân giàu, nước mạnh, công bằng, dân chủ, văn minh' và 'có Nhà nước pháp quyền XHCN'",
            "Làm sáng tỏ bản chất Đảng: đội tiên phong của giai cấp công nhân, đồng thời là đội tiên phong của nhân dân lao động và của dân tộc Việt Nam",
            "Quan điểm mới nổi bật: cho phép đảng viên làm kinh tế tư nhân (kể cả tư bản tư nhân)",
            "Đối ngoại chuyển từ 'sẵn sàng là bạn' (ĐH IX) sang 'Việt Nam là bạn, đối tác tin cậy của các nước trong cộng đồng quốc tế'",
        ],
        "numbers": [
            "1.176 đại biểu / hơn 3,1 triệu đảng viên • BCH TW: 160 chính thức, 21 dự khuyết • BCT: 14 đồng chí",
            "Tổng kết 20 năm đổi mới (5 bài học) • Bổ sung 2 đặc trưng mới (6 → 8 đặc trưng)",
            "Năm 2008 ra khỏi nhóm kém phát triển (GDP/người đạt 1.047 USD); năm 2010 GDP đạt 101,6 tỷ USD (gấp 3,26 lần năm 2000)",
        ],
        "pages": "155–159, 198, 213",
    },
    {
        "id": "dh-11",
        "order": 13,
        "shortName": "Đại hội XI (1/2011)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ XI của Đảng",
        "chapterId": "ch3",
        "time": "12 – 19/1/2011",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Nguyễn Phú Trọng",
        "delegates": "1.377 đại biểu",
        "partyMembers": "3,6 triệu đảng viên cả nước",
        "centralCommittee": "Bộ Chính trị: 14 người (giáo trình tr.169 có lỗi in số UV TW)",
        "themeOrLabel": "Thông qua Cương lĩnh (bổ sung, phát triển năm 2011) và Chiến lược 2011–2020 với 3 đột phá chiến lược",
        "highlights": [
            "Thông qua Cương lĩnh năm 2011 (kết cấu 4 phần như Cương lĩnh 1991 nhưng bổ sung, phát triển toàn diện)",
            "Thông qua Chiến lược phát triển KT-XH 2011–2020: phát triển nhanh gắn liền với bền vững; 3 đột phá chiến lược",
            "Mục tiêu đến giữa thế kỷ XXI xây dựng nước ta thành nước công nghiệp hiện đại theo định hướng XHCN",
        ],
        "changes": [
            "Cương lĩnh 2011 so với 1991: 6 → 8 đặc trưng (đổi trật tự thành 'dân chủ, công bằng, văn minh'; 'do nhân dân làm chủ' thay 'do nhân dân lao động làm chủ'); 7 → 8 phương hướng; bổ sung 8 mối quan hệ lớn",
            "Sửa 2 từ ở bài học thứ 5 của Cương lĩnh: từ 'bảo đảm' thành 'quyết định'; bổ sung 2 vấn đề toàn cầu cấp bách (chống khủng bố & ứng phó biến đổi khí hậu)",
            "Bổ sung cơ chế 'kiểm soát' bên cạnh 'phân công, phối hợp' giữa lập pháp, hành pháp, tư pháp",
            "Đối ngoại nâng tầm thành 'là bạn, đối tác tin cậy và thành viên có trách nhiệm' và chuyển sang 'chủ động và tích cực hội nhập quốc tế'",
        ],
        "numbers": [
            "1.377 đại biểu / 3,6 triệu đảng viên • BCT: 14 người",
            "8 đặc trưng • 8 phương hướng cơ bản • 8 mối quan hệ lớn • 3 đột phá chiến lược • 5 kinh nghiệm mới",
            "2 vấn đề toàn cầu bổ sung • Mục tiêu đến giữa thế kỷ XXI thành nước công nghiệp hiện đại",
        ],
        "pages": "169–178",
    },
    {
        "id": "dh-12",
        "order": 14,
        "shortName": "Đại hội XII (1/2016)",
        "fullName": "Đại hội đại biểu toàn quốc lần thứ XII của Đảng",
        "chapterId": "ch3",
        "time": "21 – 28/1/2016",
        "location": "Thủ đô Hà Nội",
        "leader": "Tổng Bí thư: Nguyễn Phú Trọng (bầu lại; đến 23/10/2018 kiêm Chủ tịch nước)",
        "delegates": "Hơn 1.510 đại biểu",
        "partyMembers": "4,6 triệu đảng viên trong toàn Đảng",
        "centralCommittee": "BCH TW: 180 chính thức, 20 dự khuyết • Bộ Chính trị: 19 đồng chí",
        "themeOrLabel": "Đại hội 'Đoàn kết–Dân chủ–Kỷ cương–Đổi mới', tổng kết 30 năm đổi mới",
        "highlights": [
            "Tổng kết 30 năm đổi mới (1986–2016) và kiểm điểm 5 năm khóa XI (5 kinh nghiệm, 5 bài học 30 năm đổi mới)",
            "Đề ra 6 nhiệm vụ trọng tâm nhiệm kỳ XII, tiếp tục thực hiện 3 đột phá chiến lược",
            "Khẳng định 4 trụ cột gắn kết: KT-XH là trung tâm; xây dựng Đảng là then chốt; văn hóa là nền tảng tinh thần; QP-AN là trọng yếu, thường xuyên",
            "Trong khóa XII: HN TW 4 (10/2016) chỉ rõ 27 biểu hiện suy thoái/'tự diễn biến', 'tự chuyển hóa'; HN TW 5 (5/2017) khẳng định kinh tế tư nhân là một động lực quan trọng",
        ],
        "changes": [
            "Bổ sung xây dựng Đảng về 'đạo đức' bên cạnh chính trị, tư tưởng, tổ chức (3 mặt → 4 mặt); nhấn mạnh ngăn chặn 'tự diễn biến', 'tự chuyển hóa' và tinh gọn bộ máy hệ thống chính trị",
            "Phát triển từ 8 mối quan hệ lớn (ĐH XI) lên 9 mối quan hệ lớn (bổ sung quan hệ 'giữa nhà nước và thị trường', tr. 215)",
            "Đối ngoại nhấn mạnh lấy 'lợi ích quốc gia–dân tộc làm mục tiêu cao nhất'",
        ],
        "numbers": [
            "Hơn 1.510 đại biểu / 4,6 triệu đảng viên • BCH TW: 180 chính thức, 20 dự khuyết • BCT: 19 đồng chí",
            "6 nhiệm vụ trọng tâm • 9 mối quan hệ lớn (tăng từ 8 ở ĐH XI) • 5 kinh nghiệm • 30 năm đổi mới",
            "HN TW 4 khóa XII: 27 biểu hiện 'tự diễn biến', 'tự chuyển hóa'; đến 2018 tỷ lệ hộ nghèo giảm từ 58% (1993) xuống còn ~6%, quan hệ ngoại giao với 188/193 nước LHQ",
        ],
        "pages": "187–196, 200–201, 213–215",
    },
]


# Carefully curated, zero-ambiguity match pairs strictly sourced from the textbook.
# Every pair includes a verbatim `quote` found on `page` of `textbook_pages.json`.
PAIRS = [
    # =========================================================================
    # 1. TIME & PLACE (14 pairs — 1 per congress/milestone, zero duplicate left)
    # =========================================================================
    {
        "id": "cm-001",
        "congressId": "hn-1930",
        "chapterId": "ch1",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Hội nghị thành lập Đảng",
        "right": "6/1 – 7/2/1930 tại Cửu Long (Hồng Kông, Trung Quốc)",
        "changeNote": "ĐH III (9/1960) quyết nghị lấy ngày 3/2 dương lịch hằng năm làm ngày kỷ niệm thành lập Đảng.",
        "citation": {
            "page": 27,
            "quote": "Thời gian Hội nghị từ ngày 6-1 đến ngày 7-2-1930. (Sau này Đảng quyết nghị lấy ngày 3 tháng 2 dương lịch làm ngày kỷ niệm thành lập Đảng)",
        },
    },
    {
        "id": "cm-002",
        "congressId": "dh-1",
        "chapterId": "ch1",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đại hội I của Đảng",
        "right": "Tháng 3/1935 tại Ma Cao (Trung Quốc)",
        "changeNote": "Là kỳ Đại hội duy nhất của Đảng tổ chức ở nước ngoài (Ma Cao, Trung Quốc).",
        "citation": {
            "page": 37,
            "quote": "Tháng 3-1935, Đại hội đại biểu lần thứ nhất của Đảng họp ở Ma Cao (Trung Quốc)",
        },
    },
    {
        "id": "cm-003",
        "congressId": "dh-2",
        "chapterId": "ch1",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đại hội II của Đảng",
        "right": "11 – 19/2/1951 tại Vinh Quang (Kim Bình), Chiêm Hóa, Tuyên Quang",
        "changeNote": "Đại hội đầu tiên họp ở trong nước (tại chiến khu Việt Bắc, tỉnh Tuyên Quang).",
        "citation": {
            "page": 77,
            "quote": "Đại hội đại biểu toàn quốc lần thứ II của Đảng họp từ ngày 11 đến ngày 19-2-1951, tại xã Vinh Quang (nay là Kim Bình), huyện Chiêm Hóa, tỉnh Tuyên Quang.",
        },
    },
    {
        "id": "cm-004",
        "congressId": "dh-3",
        "chapterId": "ch2",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Đại hội III của Đảng",
        "right": "Tháng 9/1960 tại Thủ đô Hà Nội",
        "changeNote": "Từ Đại hội III (9/1960) trở đi, tất cả các kỳ Đại hội đại biểu toàn quốc đều họp tại Hà Nội.",
        "citation": {
            "page": 93,
            "quote": "Tháng 9-1960, Đại hội đại biểu toàn quốc lần thứ III của Đảng họp tại Thủ đô",
        },
    },
    {
        "id": "cm-005",
        "congressId": "dh-4",
        "chapterId": "ch2",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Đại hội IV của Đảng",
        "right": "14 – 20/12/1976 tại Hà Nội",
        "changeNote": "Họp ngay sau khi hoàn thành thống nhất nước nhà về mặt nhà nước (kỳ họp thứ nhất Quốc hội khóa VI, 6–7/1976).",
        "citation": {
            "page": 119,
            "quote": "Đại hội lần thứ IV của Đảng họp từ ngày 14 đến ngày 20-12-1976, tại Hà Nội.",
        },
    },
    {
        "id": "cm-006",
        "congressId": "dh-5",
        "chapterId": "ch2",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Đại hội V của Đảng",
        "right": "27 – 31/3/1982 tại Hà Nội",
        "changeNote": "Họp sau hơn 5 năm thực hiện Nghị quyết ĐH IV trong bối cảnh khủng hoảng KT-XH ngày càng trầm trọng.",
        "citation": {
            "page": 124,
            "quote": "Đại hội Đảng lần thứ V họp từ ngày 27 đến ngày 31-3-1982",
        },
    },
    {
        "id": "cm-007",
        "congressId": "dh-6",
        "chapterId": "ch3",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Đại hội VI của Đảng",
        "right": "15 – 18/12/1986 tại Hà Nội",
        "changeNote": "Mốc mở đầu công cuộc Đổi mới toàn diện ở Việt Nam (12/1986).",
        "citation": {
            "page": 129,
            "quote": "Đại hội VI của Đảng diễn ra tại Hà Nội, từ ngày 15 đến ngày 18-12-1986",
        },
    },
    {
        "id": "cm-008",
        "congressId": "dh-7",
        "chapterId": "ch3",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đại hội VII của Đảng",
        "right": "24 – 27/6/1991 tại Hà Nội",
        "changeNote": "Từ ĐH VII (1991) trở đi, chu kỳ Đại hội Đảng ổn định đúng 5 năm một lần (1991 → 1996 → 2001 → 2006 → 2011 → 2016).",
        "citation": {
            "page": 135,
            "quote": "Đại hội lần thứ VII của Đảng họp tại Hà Nội, từ ngày 24 đến ngày 27-6-1991.",
        },
    },
    {
        "id": "cm-009",
        "congressId": "dh-7-mid",
        "chapterId": "ch3",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Hội nghị đại biểu toàn quốc giữa nhiệm kỳ khóa VII",
        "right": "Tháng 1/1994 (lần đầu tiên Đảng tổ chức Hội nghị giữa nhiệm kỳ)",
        "changeNote": "Rất hay bị nhầm mốc thời gian với ĐH VII (6/1991) hoặc ĐH VIII (6/1996).",
        "citation": {
            "page": 141,
            "quote": "lần đầu tiên Đảng tổ chức Hội nghị giữa nhiệm kỳ (1-1994).",
        },
    },
    {
        "id": "cm-010",
        "congressId": "dh-8",
        "chapterId": "ch3",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đại hội VIII của Đảng",
        "right": "28/6 – 1/7/1996 tại Hà Nội",
        "changeNote": "Đánh dấu 10 năm đổi mới (1986–1996) và nước ta ra khỏi khủng hoảng kinh tế–xã hội.",
        "citation": {
            "page": 142,
            "quote": "Đại hội VIII họp tại Hà Nội, từ ngày 28-6 đến ngày 1-7-1996",
        },
    },
    {
        "id": "cm-011",
        "congressId": "dh-9",
        "chapterId": "ch3",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đại hội IX của Đảng",
        "right": "19 – 22/4/2001 tại Hà Nội",
        "changeNote": "Đại hội mở đầu thế kỷ XXI (tháng 4/2001, dễ nhầm với ĐH X tháng 4/2006).",
        "citation": {
            "page": 148,
            "quote": "Đại hội IX của Đảng họp tại Hà Nội, từ ngày 19 đến ngày 22-4-2001, là Đại hội mở đầu thế kỷ XXI",
        },
    },
    {
        "id": "cm-012",
        "congressId": "dh-10",
        "chapterId": "ch3",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đại hội X của Đảng",
        "right": "18 – 25/4/2006 tại Hà Nội",
        "changeNote": "Đánh dấu 20 năm đổi mới (1986–2006).",
        "citation": {
            "page": 155,
            "quote": "Đại hội X của Đảng họp tại Hà Nội, họp từ ngày 18 đến ngày 25-4-2006, vào thời điểm đất nước đã trải qua 20 năm đổi mới",
        },
    },
    {
        "id": "cm-013",
        "congressId": "dh-11",
        "chapterId": "ch3",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đại hội XI của Đảng",
        "right": "12 – 19/1/2011 tại Hà Nội",
        "changeNote": "Bắt đầu từ ĐH XI (1/2011), thời điểm họp chuyển sang tháng 1 (cùng với ĐH XII tháng 1/2016).",
        "citation": {
            "page": 169,
            "quote": "Đại hội XI của Đảng họp tại Hà Nội họp từ ngày 12 đến ngày 19-1-2011",
        },
    },
    {
        "id": "cm-014",
        "congressId": "dh-12",
        "chapterId": "ch3",
        "category": "time_place",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đại hội XII của Đảng",
        "right": "21 – 28/1/2016 tại Hà Nội",
        "changeNote": "Kỳ Đại hội cuối cùng được trình bày trong Giáo trình LSĐ (tổng kết 30 năm đổi mới).",
        "citation": {
            "page": 187,
            "quote": "Đại hội XII của Đảng họp từ ngày 21 đến 28-1-2016",
        },
    },

    # =========================================================================
    # 2. PERSONNEL & SCALE (12 pairs — leaders, delegates, party members, BCH TW)
    # =========================================================================
    {
        "id": "cm-015",
        "congressId": "dh-1",
        "chapterId": "ch1",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nhân sự Đại hội I (3/1935)",
        "right": "Bầu Lê Hồng Phong làm Tổng Bí thư; cử Nguyễn Ái Quốc làm đại diện Đảng bên cạnh Quốc tế Cộng sản",
        "changeNote": "Phân biệt với Trần Phú (Tổng Bí thư đầu tiên, bầu tại HN TW lần 1 tháng 10/1930) và Hà Huy Tập (TBT từ 8/1936–3/1938).",
        "citation": {
            "page": 37,
            "quote": "Đại hội bầu Ban Chấp hành Trung ương mới do Lê Hồng Phong làm Tổng Bí thư, bầu đoàn đại biểu di dự Đại hội VII Quốc tế Cộng sản. Nguyễn Ái Quốc được cử làm đại diện của Đảng bên cạnh Quốc tế Cộng sản.",
        },
    },
    {
        "id": "cm-016",
        "congressId": "dh-2",
        "chapterId": "ch1",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nhân sự & quy mô Đại hội II (2/1951)",
        "right": "Hồ Chí Minh làm Chủ tịch Đảng, Trường Chinh làm Tổng Bí thư • 158 ĐB chính thức, 53 dự khuyết / hơn 766.000 đảng viên",
        "changeNote": "BCH TW gồm 19 chính thức, 10 dự khuyết; Bộ Chính trị gồm 7 chính thức, 1 dự khuyết.",
        "citation": {
            "page": 79,
            "quote": "Đại hội đã bầu Ban Chấp hành Trung ương gồm 19 ủy viên chính thức và 10 ủy viên dự khuyết. Ban Chấp hành đã bầu Bộ Chính trị gồm 7 ủy viên chính thức, 1 ủy viên dự khuyết và Ban Bí thư. Hồ Chí Minh được bầu làm Chủ tịch Đảng, Trường Chinh được bầu lại làm Tổng Bí thư.",
        },
    },
    {
        "id": "cm-017",
        "congressId": "dh-3",
        "chapterId": "ch2",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nhân sự & quy mô Đại hội III (9/1960)",
        "right": "Hồ Chí Minh làm Chủ tịch Đảng, Lê Duẩn làm Bí thư thứ nhất • BCH TW: 47 chính thức, 31 dự khuyết",
        "changeNote": "Chức danh đổi từ Tổng Bí thư sang Bí thư thứ nhất BCH TW (Bộ Chính trị gồm 11 chính thức, 2 dự khuyết).",
        "citation": {
            "page": 94,
            "quote": "Ban Chấp hành Trung ương mới gồm 47 ủy viên chính thức, 31 ủy viên dự khuyết. Bộ Chính trị gồm 11 ủy viên chính thức, 2 ủy viên dự khuyết. Hồ Chí Minh được bầu lại làm Chủ tịch Đảng, Lê Duẩn được bầu làm Bí thư thứ nhất Ban Chấp hành Trung ương Đảng.",
        },
    },
    {
        "id": "cm-018",
        "congressId": "dh-4",
        "chapterId": "ch2",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Nhân sự & quy mô Đại hội IV (12/1976)",
        "right": "Lê Duẩn làm Tổng Bí thư • 1.008 đại biểu / hơn 1,5 triệu đảng viên • BCH TW: 101 chính thức, 32 dự khuyết",
        "changeNote": "Chức danh lãnh đạo cao nhất trở lại là Tổng Bí thư (từ Bí thư thứ nhất ở ĐH III); số đảng viên vượt mốc 1,5 triệu.",
        "citation": {
            "page": 119,
            "quote": "Dự Đại hội có 1.008 đại biểu, thay mặt cho hơn 1,5 triệu đảng viên trên cả nước",
        },
    },
    {
        "id": "cm-019",
        "congressId": "dh-5",
        "chapterId": "ch2",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nhân sự & quy mô Đại hội V (3/1982)",
        "right": "Lê Duẩn bầu lại làm Tổng Bí thư • 1.033 đại biểu / hơn 1,7 triệu đảng viên • BCH TW: 116 chính thức",
        "changeNote": "Ngày 10/7/1986 TBT Lê Duẩn qua đời; ngày 14/7/1986 HN bất thường BCH TW bầu Trường Chinh giữ chức Tổng Bí thư.",
        "citation": {
            "page": 125,
            "quote": "Dự Đại hội có 1.033 đại biểu thay mặt cho hơn 1,7 triệu đảng viên cả nước, có 47 đoàn đại biểu của các đảng và tổ chức quốc tế.",
        },
    },
    {
        "id": "cm-020",
        "congressId": "dh-6",
        "chapterId": "ch3",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Nhân sự & quy mô Đại hội VI (12/1986)",
        "right": "Nguyễn Văn Linh làm Tổng Bí thư • 1.129 đại biểu / gần 2 triệu đảng viên • BCH TW: 124 chính thức",
        "changeNote": "Bộ Chính trị gồm 13 ủy viên chính thức; có 32 đoàn đại biểu quốc tế tham dự.",
        "citation": {
            "page": 129,
            "quote": "Dự Đại hội có 1.129 đại biểu thay mặt cho gần 2 triệu đảng viên cả nước và có 32 đoàn đại biểu quốc tế đến dự.",
        },
    },
    {
        "id": "cm-021",
        "congressId": "dh-7",
        "chapterId": "ch3",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nhân sự & quy mô Đại hội VII (6/1991)",
        "right": "Đỗ Mười làm Tổng Bí thư • 1.176 đại biểu / trên 2 triệu đảng viên • BCH TW: 146 ủy viên",
        "changeNote": "Cả ĐH VII (1991) và ĐH X (2006) đều có đúng 1.176 đại biểu, nhưng số đảng viên tăng từ trên 2 triệu lên hơn 3,1 triệu!",
        "citation": {
            "page": 135,
            "quote": "Dự Đại hội có 1.176 đại biểu thay mặt cho trên hai triệu đảng viên cả nước.",
        },
    },
    {
        "id": "cm-022",
        "congressId": "dh-8",
        "chapterId": "ch3",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nhân sự & quy mô Đại hội VIII (6/1996)",
        "right": "Đỗ Mười tiếp tục làm Tổng Bí thư (12/1997 HN TW 4 bầu Lê Khả Phiêu) • 1.198 đại biểu / hơn 2,1 triệu đảng viên",
        "changeNote": "Chú ý thay đổi giữa nhiệm kỳ: Hội nghị Trung ương 4 khóa VIII (12/1997) bầu đồng chí Lê Khả Phiêu làm Tổng Bí thư.",
        "citation": {
            "page": 142,
            "quote": "Dự Đại hội có 1.198 đại biểu thay mặt cho hơn 2,1 triệu đảng viên trong cả nước. Đại đã thông qua các văn kiện chính trị quan trọng và bầu đồng chí Đỗ Mười tiếp tục làm Tổng Bí thư.",
        },
    },
    {
        "id": "cm-023",
        "congressId": "dh-9",
        "chapterId": "ch3",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Nhân sự & quy mô Đại hội IX (4/2001)",
        "right": "Nông Đức Mạnh làm Tổng Bí thư • 1.168 đại biểu / hơn 2,2 triệu đảng viên • BCH TW: 150 ủy viên",
        "changeNote": "Bộ Chính trị gồm 15 đồng chí (tăng từ 13 đồng chí ở ĐH V, VI, VII).",
        "citation": {
            "page": 148,
            "quote": "Dự Đại hội IX có 1.168 đại biểu, thay mặt cho hơn 2,2 triệu đảng viên trong cả nước.",
        },
    },
    {
        "id": "cm-024",
        "congressId": "dh-10",
        "chapterId": "ch3",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nhân sự & quy mô Đại hội X (4/2006)",
        "right": "Nông Đức Mạnh bầu lại làm Tổng Bí thư • 1.176 đại biểu / hơn 3,1 triệu đảng viên • BCH TW: 160 chính thức, 21 dự khuyết",
        "changeNote": "Số đảng viên vượt mốc 3 triệu (từ hơn 2,2 triệu ở ĐH IX tăng vọt lên hơn 3,1 triệu ở ĐH X); Bộ Chính trị có 14 đồng chí.",
        "citation": {
            "page": 155,
            "quote": "Dự Đại hội có 1.176 đại biểu, thay mặt cho hơn 3,1 triệu đảng viên trong cả nước. Đại hội đã thông qua các Văn kiện chính trị và bầu Ban Chấp hành Trung ương mới gồm 160 ủy viên chính thức, 21 ủy viên dự khuyết, Bộ Chính trị 14 đồng chí; đồng chí Nông Đức Mạnh được bầu lại làm Tổng Bí thư của Đảng.",
        },
    },
    {
        "id": "cm-025",
        "congressId": "dh-11",
        "chapterId": "ch3",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Nhân sự & quy mô Đại hội XI (1/2011)",
        "right": "Nguyễn Phú Trọng làm Tổng Bí thư • 1.377 đại biểu / 3,6 triệu đảng viên • Bộ Chính trị: 14 người",
        "changeNote": "Số đại biểu tăng mạnh lên 1.377 người, đại diện cho 3,6 triệu đảng viên cả nước.",
        "citation": {
            "page": 169,
            "quote": "Dự Đại hội có 1.377 đại biểu thay mặt cho 3,6 triệu đảng viên cả nước.",
        },
    },
    {
        "id": "cm-026",
        "congressId": "dh-12",
        "chapterId": "ch3",
        "category": "personnel_scale",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Nhân sự & quy mô Đại hội XII (1/2016)",
        "right": "Nguyễn Phú Trọng bầu lại làm Tổng Bí thư • Hơn 1.510 đại biểu / 4,6 triệu đảng viên • BCH TW: 180 chính thức, 20 dự khuyết",
        "changeNote": "Bộ Chính trị tăng lên 19 đồng chí; ngày 23/10/2018 Quốc hội khóa XIV bầu TBT Nguyễn Phú Trọng kiêm Chủ tịch nước.",
        "citation": {
            "page": 188,
            "quote": "Dự Đại hội có hơn 1.510 đại biểu thay mặt cho 4,6 triệu đảng viên trong toàn Đảng. Đại hội đã tổng kết 30 năm đổi mới, bầu Ban Chấp hành Trung ương mới gồm 180 ủy viên Trung ương chính thức, 20 ủy viên dự khuyết; Bộ Chính trị có 19 đồng chí, đồng chí Nguyễn Phú Trọng được bầu lại làm Tổng Bí thư của Đảng.",
        },
    },

    # =========================================================================
    # 3. CORE CONTENT, DOCUMENTS & THEMES (14 pairs — 1 per congress/milestone)
    # =========================================================================
    {
        "id": "cm-027",
        "congressId": "hn-1930",
        "chapterId": "ch1",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Nội dung cốt lõi Hội nghị thành lập Đảng (1930)",
        "right": "Thông qua Cương lĩnh chính trị đầu tiên (Chánh cương vắn tắt & Sách lược vắn tắt), đặt giải phóng dân tộc lên hàng đầu",
        "changeNote": "Mục tiêu chiến lược: 'làm tư sản dân quyền cách mạng và thổ địa cách mạng để đi tới xã hội cộng sản'.",
        "citation": {
            "page": 28,
            "quote": "Vì vậy, hai văn kiện trên là Cương lĩnh chính trị đầu tiên của Đảng Cộng sản Việt Nam",
        },
    },
    {
        "id": "cm-028",
        "congressId": "dh-1",
        "chapterId": "ch1",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nội dung & ý nghĩa Đại hội I (3/1935)",
        "right": "Đánh dấu phục hồi hệ thống tổ chức Đảng; đề ra 3 nhiệm vụ trước mắt nhưng chưa đặt giải phóng dân tộc lên hàng đầu",
        "changeNote": "3 nhiệm vụ: củng cố phát triển Đảng; tập hợp quần chúng; tuyên truyền chống đế quốc, chống chiến tranh, ủng hộ Liên Xô và CM Trung Quốc.",
        "citation": {
            "page": 38,
            "quote": "Đại hội lần thứ nhất đánh dấu sự phục hồi hệ thống tổ chức của Đảng và phong trào cách mạng quần chúng, tạo điều kiện để bước vào một cao trào cách mạng mới.",
        },
    },
    {
        "id": "cm-029",
        "congressId": "dh-2",
        "chapterId": "ch1",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Tên gọi & văn kiện Đại hội II (2/1951)",
        "right": "'Đại hội kháng chiến kiến quốc'; thông qua Chính cương Đảng Lao động Việt Nam (3 tính chất XH, 4 giai cấp động lực, 15 chính sách lớn)",
        "changeNote": "Xác định 3 tính chất xã hội VN: dân chủ nhân dân, một phần thuộc địa và nửa phong kiến; Điều lệ mới có 13 chương, 71 điều.",
        "citation": {
            "page": 79,
            "quote": "Đại hội II thành công là một bước tiến mới của Đảng về mọi mặt, là “Đại hội kháng chiến kiến quốc”",
        },
    },
    {
        "id": "cm-030",
        "congressId": "dh-3",
        "chapterId": "ch2",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đường lối cốt lõi Đại hội III (9/1960)",
        "right": "Tiến hành đồng thời 2 chiến lược ở 2 miền (CM XHCN miền Bắc quyết định nhất; CM DTDCND miền Nam quyết định trực tiếp) & KH 5 năm lần thứ nhất",
        "changeNote": "Hồ Chí Minh gọi đây là 'Đại hội xây dựng chủ nghĩa xã hội ở miền Bắc và đấu tranh hòa bình thống nhất nước nhà'.",
        "citation": {
            "page": 94,
            "quote": "“Đại hội lần này là Đại hội xây dựng chủ nghĩa xã hội ở miền Bắc và đấu tranh hòa bình thống nhất nước nhà”",
        },
    },
    {
        "id": "cm-031",
        "congressId": "dh-4",
        "chapterId": "ch2",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Tên gọi & đường lối Đại hội IV (12/1976)",
        "right": "'Đại hội toàn thắng của sự nghiệp giải phóng dân tộc, thống nhất Tổ quốc'; nêu 3 đặc điểm lớn và tiến hành đồng thời 3 cuộc cách mạng (KH–KT là then chốt)",
        "changeNote": "Đưa cả nước quá độ lên CNXH với nhận thức 4 đặc trưng cơ bản và Kế hoạch 5 năm 1976–1980.",
        "citation": {
            "page": 121,
            "quote": "Đại hội lần thứ IV của Đảng là đại hội toàn thắng của sự nghiệp giải phóng dân tộc, thống nhất Tổ quốc, khẳng định và xác định đường lối đưa cả nước tiến lên chủ nghĩa xã hội.",
        },
    },
    {
        "id": "cm-032",
        "congressId": "dh-5",
        "chapterId": "ch2",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nội dung trọng tâm Đại hội V (3/1982)",
        "right": "Khẳng định nước ta đang ở chặng đường đầu tiên của thời kỳ quá độ; đề ra 2 nhiệm vụ chiến lược và coi nông nghiệp là mặt trận hàng đầu",
        "changeNote": "2 nhiệm vụ chiến lược: xây dựng CNXH (đặt lên hàng đầu) và bảo vệ vững chắc Tổ quốc XHCN.",
        "citation": {
            "page": 125,
            "quote": "Khẳng định nước ta đang ở chặng đường đầu tiên của thời kỳ quá độ lên chủ nghĩa xã hội",
        },
    },
    {
        "id": "cm-033",
        "congressId": "dh-6",
        "chapterId": "ch3",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Nội dung cốt lõi Đại hội VI (12/1986)",
        "right": "Khởi xướng đường lối đổi mới toàn diện; 4 bài học ('lấy dân làm gốc'); 3 chương trình kinh tế lớn; 'dân biết, dân bàn, dân làm, dân kiểm tra'",
        "changeNote": "3 chương trình kinh tế lớn: lương thực–thực phẩm, hàng tiêu dùng và hàng xuất khẩu (cụ thể hóa CNH chặng đường đầu).",
        "citation": {
            "page": 131,
            "quote": "Đại hội VI của Đảng là Đại hội khởi xướng đường lối đổi mới toàn diện, đánh dấu ngoặt phát triển mới trong thời kỳ quá độ lên chủ nghĩa xã hội.",
        },
    },
    {
        "id": "cm-034",
        "congressId": "dh-7",
        "chapterId": "ch3",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Tên gọi & 2 văn kiện lịch sử Đại hội VII (6/1991)",
        "right": "'Đại hội của trí tuệ–đổi mới, dân chủ–kỷ cương–đoàn kết'; thông qua Cương lĩnh năm 1991 và Chiến lược KT-XH đến năm 2000",
        "changeNote": "Dễ nhầm tên gọi với ĐH XII ('Đoàn kết–Dân chủ–Kỷ cương–Đổi mới'). Nhớ: ĐH VII có chữ 'Trí tuệ' đầu tiên!",
        "citation": {
            "page": 138,
            "quote": "Đại hội VII của Đảng là “Đại hội của trí tuệ-đổi mới, dân chủ-kỷ cương-đoàn kết”",
        },
    },
    {
        "id": "cm-035",
        "congressId": "dh-7-mid",
        "chapterId": "ch3",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nhận thức mới của Hội nghị giữa nhiệm kỳ khóa VII (1/1994)",
        "right": "Chỉ rõ 4 nguy cơ lớn (tụt hậu kinh tế, chệch hướng XHCN, tham nhũng–quan liêu, 'diễn biến hòa bình') và khẳng định xây dựng Nhà nước pháp quyền VN",
        "changeNote": "4 nguy cơ này tiếp tục được các Đại hội IX và XII nhắc lại vẫn tồn tại phức tạp.",
        "citation": {
            "page": 141,
            "quote": "Lần đầu tiên trong Văn kiện Hội nghị giữa nhiệm kỳ của Đảng khẳng định xây dựng Nhà nước pháp quyền Việt Nam của nhân dân, do nhân dân, vì nhân dân.",
        },
    },
    {
        "id": "cm-036",
        "congressId": "dh-8",
        "chapterId": "ch3",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Dấu mốc trọng tâm Đại hội VIII (6/1996)",
        "right": "Tổng kết 10 năm đổi mới: khẳng định nước ta đã ra khỏi khủng hoảng KT-XH, chuyển sang thời kỳ mới đẩy mạnh CNH–HĐH",
        "changeNote": "Đề ra 6 bài học qua 10 năm đổi mới và 6 quan điểm về CNH trong thời kỳ mới (coi xây dựng Đảng là nhiệm vụ then chốt).",
        "citation": {
            "page": 143,
            "quote": "Đại hội VIII đánh dấu bước ngoặt của Đảng, đưa đất nước sang thời kỳ mới đẩy mạnh công nghiệp hóa, hiện đại hóa",
        },
    },
    {
        "id": "cm-037",
        "congressId": "dh-9",
        "chapterId": "ch3",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Nội dung nổi bật Đại hội IX (4/2001)",
        "right": "Chiến lược 2001–2010 (mục tiêu 2020 cơ bản thành nước công nghiệp theo hướng hiện đại); xác định rõ Tư tưởng Hồ Chí Minh & mô hình KTTT định hướng XHCN",
        "changeNote": "Đồng thời khẳng định động lực chủ yếu phát triển đất nước là đại đoàn kết toàn dân trên cơ sở liên minh công–nông–trí thức.",
        "citation": {
            "page": 149,
            "quote": "tạo nền tảng để đến năm 2020 nước ta cơ bản trở thành một nước công nghiệp theo hướng hiện đại",
        },
    },
    {
        "id": "cm-038",
        "congressId": "dh-10",
        "chapterId": "ch3",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Chủ đề & tổng kết của Đại hội X (4/2006)",
        "right": "Tổng kết 20 năm đổi mới; chủ đề đặt 'Nâng cao năng lực lãnh đạo và sức chiến đấu của Đảng' lên đầu, 'sớm đưa nước ta ra khỏi tình trạng kém phát triển'",
        "changeNote": "Đẩy mạnh CNH–HĐH gắn với phát triển kinh tế tri thức; hoàn thiện thể chế KTTT định hướng XHCN.",
        "citation": {
            "page": 156,
            "quote": "chủ đề của Đại hội “Nâng cao năng lực lãnh đạo và sức chiến đấu của Ðảng, phát huy sức mạnh toàn dân tộc, đẩy mạnh toàn diện công cuộc đổi mới, sớm đưa nước ta ra khỏi tình trạng kém phát triển”.",
        },
    },
    {
        "id": "cm-039",
        "congressId": "dh-11",
        "chapterId": "ch3",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Văn kiện & chiến lược cốt lõi Đại hội XI (1/2011)",
        "right": "Thông qua Cương lĩnh năm 2011 (8 đặc trưng, 8 phương hướng, 8 mối quan hệ lớn) và Chiến lược 2011–2020 với 3 đột phá chiến lược",
        "changeNote": "3 đột phá chiến lược: Hoàn thiện thể chế KTTT ĐH XHCN; Phát triển nguồn nhân lực chất lượng cao; Xây dựng hệ thống kết cấu hạ tầng đồng bộ.",
        "citation": {
            "page": 169,
            "quote": "Nội dung nổi bật của Đại hội XI là thông qua Cương lĩnh xây dựng đất nước trong thời kỳ quá độ lên chủ nghĩa xã hội (bổ sung, phát triển năm 2011); Chiến lược, phát triển kinh tế-xã hội 2011-2020.",
        },
    },
    {
        "id": "cm-040",
        "congressId": "dh-12",
        "chapterId": "ch3",
        "category": "core_content",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Phương châm & trọng tâm Đại hội XII (1/2016)",
        "right": "Đại hội 'Đoàn kết–Dân chủ–Kỷ cương–Đổi mới'; tổng kết 30 năm đổi mới; đề ra 6 nhiệm vụ trọng tâm và nhấn mạnh 9 mối quan hệ lớn",
        "changeNote": "Chủ đề ĐH XII có mục tiêu 'phấn đấu sớm đưa nước ta cơ bản trở thành nước công nghiệp theo hướng hiện đại' (khác ĐH X: 'sớm đưa nước ta ra khỏi tình trạng kém phát triển').",
        "citation": {
            "page": 188,
            "quote": "Đại hội XII của Đảng là Đại hội “Đoàn kết-Dân chủ-Kỷ cương-Đổi mới”",
        },
    },

    # =========================================================================
    # 4. KEY CHANGES & TURNING POINTS (17 pairs — both congress_to_fact & before_after)
    # =========================================================================
    {
        "id": "cm-040b",
        "congressId": "hn-1930",
        "chapterId": "ch1",
        "category": "key_changes",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Đổi tên Đảng lần đầu: ĐCS Việt Nam (2/1930) → Hội nghị TW lần thứ nhất (10/1930)?",
        "right": "Đổi tên thành Đảng Cộng sản Đông Dương tại Hương Cảng (Hồng Kông), bầu Trần Phú làm Tổng Bí thư",
        "changeNote": "Họp từ 14 đến 31/10/1930, thông qua Luận cương chính trị tháng 10/1930.",
        "citation": {
            "page": 33,
            "quote": "Từ ngày 14 đến ngày 31-10-1930, Ban Chấp hành Trung ương họp Hội nghị lần thứ nhất tại Hương Cảng tức Hồng Kông (Trung Quốc), quyết định đổi tên Đảng Cộng sản Việt Nam thành Đảng Cộng sản Đông Dương. Đồng chí Trần Phú được bầu làm Tổng Bí thư của Đảng.",
        },
    },
    {
        "id": "cm-041",
        "congressId": "dh-2",
        "chapterId": "ch1",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đổi tên Đảng tại Đại hội II (2/1951)",
        "right": "Đảng Cộng sản Đông Dương tách thành 3 đảng riêng ở 3 nước; tại VN ra công khai lấy tên Đảng Lao động Việt Nam",
        "changeNote": "Chuỗi đổi tên Đảng: ĐCSVN (2/1930) → ĐCSĐD (10/1930) → Đảng Lao động VN (2/1951, ĐH II) → ĐCSVN (12/1976, ĐH IV).",
        "citation": {
            "page": 78,
            "quote": "Ở Việt Nam, Đảng ra hoạt động công khai, lấy tên là Đảng Lao động Việt Nam",
        },
    },
    {
        "id": "cm-042",
        "congressId": "dh-4",
        "chapterId": "ch2",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Đổi tên Đảng tại Đại hội IV (12/1976)",
        "right": "Đổi tên từ Đảng Lao động Việt Nam trở lại thành Đảng Cộng sản Việt Nam",
        "changeNote": "Đồng thời khôi phục chức danh Tổng Bí thư (từ Bí thư thứ nhất ở ĐH III).",
        "citation": {
            "page": 119,
            "quote": "quyết định đổi tên Đảng Lao động Việt Nam thành Đảng Cộng sản Việt Nam",
        },
    },
    {
        "id": "cm-043",
        "congressId": "dh-3",
        "chapterId": "ch2",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Thay đổi ngày kỷ niệm thành lập Đảng (Đại hội III, 9/1960)",
        "right": "Quyết nghị từ nay lấy ngày 3 tháng 2 dương lịch mỗi năm làm ngày kỷ niệm thành lập Đảng",
        "changeNote": "Thực tế Hội nghị thành lập Đảng diễn ra từ 6/1 đến 7/2/1930; đến ĐH III mới thống nhất lấy ngày 3/2.",
        "citation": {
            "page": 27,
            "quote": "đến Đại hội đại biểu toàn quốc lần thứ III của Đảng (9-1960) quyết nghị: “... từ nay sẽ lấy ngày 3 tháng 2 dương lịch mỗi năm làm ngày kỷ niệm thành lập Đảng”.",
        },
    },
    {
        "id": "cm-044",
        "congressId": "dh-5",
        "chapterId": "ch2",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Thay đổi trọng tâm CNH giữa Đại hội IV (1976) → Đại hội V (1982)",
        "right": "Từ ưu tiên công nghiệp nặng quy mô lớn (ĐH IV) → chuyển sang coi nông nghiệp là mặt trận hàng đầu trong chặng đường đầu (ĐH V)",
        "changeNote": "ĐH V nhận ra thời kỳ quá độ lâu dài nhiều chặng đường, sửa bớt tư duy nóng vội ~20 năm của ĐH IV.",
        "citation": {
            "page": 125,
            "quote": "tập trung sức phát triển mạnh nông nghiệp, coi nông nghiệp là",
        },
    },
    {
        "id": "cm-045",
        "congressId": "dh-6",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Bước ngoặt cơ chế quản lý kinh tế tại Đại hội VI (12/1986)",
        "right": "Xóa bỏ cơ chế tập trung quan liêu, bao cấp → chuyển sang hạch toán kinh doanh, kết hợp kế hoạch với thị trường, kinh tế nhiều thành phần",
        "changeNote": "Được chuẩn bị qua 3 bước đột phá trước ĐH VI: HN TW 6 (8/1979), HN TW 8 khóa V (6/1985), HN Bộ Chính trị khóa V (8/1986).",
        "citation": {
            "page": 130,
            "quote": "Đổi mới cơ chế quản lý, xóa bỏ cơ chế tập trung quan liêu, hành chính, bao cấp chuyển sang hạch toán, kinh doanh, kết hợp kế hoạch với thị trường.",
        },
    },
    {
        "id": "cm-046",
        "congressId": "dh-6",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Thay đổi khái niệm ở HN TW 6 khóa VI (3/1989): 'Hệ thống chuyên chính vô sản' → ?",
        "right": "Chính thức dùng khái niệm 'Hệ thống chính trị' (đồng thời nêu 6 nguyên tắc chỉ đạo đổi mới)",
        "changeNote": "Một mốc thay đổi thuật ngữ lý luận cực quan trọng trong nhiệm kỳ khóa VI (tr. 133–134).",
        "citation": {
            "page": 134,
            "quote": "Từ Hội nghị này, trong các văn kiện Đảng dùng khái niệm hệ thống chính trị thay việc dùng khái niệm hệ thống chuyên chính vô sản trước đây.",
        },
    },
    {
        "id": "cm-047",
        "congressId": "dh-7",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Bước ngoặt nền tảng tư tưởng tại Đại hội VII (6/1991)",
        "right": "Lần đầu khẳng định lấy chủ nghĩa Mác–Lênin và Tư tưởng Hồ Chí Minh làm nền tảng tư tưởng, kim chỉ nam cho hành động",
        "changeNote": "ĐH VII (1991) lần đầu giương cao ngọn cờ Tư tưởng HCM; đến ĐH IX (2001) mới định nghĩa hoàn chỉnh nội dung cơ bản của Tư tưởng HCM.",
        "citation": {
            "page": 138,
            "quote": "Tại Đại hội VII, lần đầu tiên Đảng giương cao ngọn cờ tư tưởng Hồ Chí Minh và khẳng định: “Đảng Cộng sản Việt Nam lấy chủ nghĩa Mác-Lênin và tư tưởng Hồ Chí Minh là nền tảng tư tưởng và kim chỉ nam cho hành động",
        },
    },
    {
        "id": "cm-048",
        "congressId": "dh-8",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Thay đổi mục tiêu tổng quát CNXH tại Đại hội VIII (6/1996)",
        "right": "Bổ sung đặc trưng tổng quát: 'Dân giàu, nước mạnh, xã hội công bằng, văn minh'",
        "changeNote": "Lộ trình diễn đạt mục tiêu tổng quát: ĐH VIII ('công bằng, văn minh') → ĐH X ('công bằng, dân chủ, văn minh') → ĐH XI ('dân chủ, công bằng, văn minh').",
        "citation": {
            "page": 142,
            "quote": "Báo cáo chính trị của Ban Chấp hành Trung ương tại Đại hội VIII đã bổ sung đặc trưng tổng quát về mục tiêu xây dựng chủ nghĩa xã hội ở Việt Nam là: Dân giàu, nước mạnh, xã hội công bằng, văn minh",
        },
    },
    {
        "id": "cm-049",
        "congressId": "dh-9",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Bước ngoặt mô hình kinh tế & nhận thức 'bỏ qua TBCN' tại Đại hội IX (4/2001)",
        "right": "Xác định 'kinh tế thị trường định hướng XHCN' là mô hình kinh tế tổng quát; bỏ qua vị trí thống trị của QHSX & KTTT TBCN nhưng kế thừa thành tựu KH–CN",
        "changeNote": "Trước ĐH IX (ở ĐH VII–VIII) gọi là 'nền kinh tế hàng hóa nhiều thành phần vận hành theo cơ chế thị trường có sự quản lý của Nhà nước'.",
        "citation": {
            "page": 150,
            "quote": "Đảng, Nhà nước chủ trương thực hiện nhất quán và lâu dài nền kinh tế thị trường định hướng xã hội chủ nghĩa; coi đây là mô hình kinh tế tổng quát của nước ta trong thời kỳ quá độ đi lên chủ nghĩa xã hội.",
        },
    },
    {
        "id": "cm-050",
        "congressId": "dh-10",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Thay đổi về bản chất Đảng & kinh tế đảng viên tại Đại hội X (4/2006)",
        "right": "Đảng là đội tiên phong của GCCN, đồng thời của nhân dân lao động và dân tộc VN; cho phép đảng viên làm kinh tế tư nhân (kể cả tư bản tư nhân)",
        "changeNote": "ĐH X cũng là kỳ đầu tiên đưa xây dựng, chỉnh đốn Đảng lên thành tố đầu tiên trong chủ đề Đại hội.",
        "citation": {
            "page": 157,
            "quote": "Quan điểm mới nổi bật của Đại hội X là đã cho phép đảng viên làm kinh tế tư nhân, kết cả tư bản tư nhân nhưng yêu cầu phải tuân thủ Điều lệ Đảng, nghị quyết của Đảng và quy định của pháp luật Nhà nước",
        },
    },
    {
        "id": "cm-051",
        "congressId": "dh-11",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Thay đổi trật tự mục tiêu CNXH: ĐH X ('công bằng, dân chủ, văn minh') → ĐH XI (Cương lĩnh 2011)?",
        "right": "Đổi thành 'Dân giàu, nước mạnh, dân chủ, công bằng, văn minh' (đặt 'dân chủ' lên trước 'công bằng')",
        "changeNote": "Đồng thời đặc trưng thứ 2 đổi từ 'do nhân dân lao động làm chủ' (1991) sang 'do nhân dân làm chủ' (ĐH X & 2011).",
        "citation": {
            "page": 171,
            "quote": "Cương lĩnh năm 2011 nêu rõ “Xã hội xã hội chủ nghĩa mà nhân dân ta xây dựng là một xã hội: Dân giàu, nước mạnh, dân chủ, công bằng, văn minh; do nhân dân làm chủ",
        },
    },
    {
        "id": "cm-052",
        "congressId": "dh-11",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Thay đổi từ ngữ bài học thứ 5 trong Cương lĩnh: 1991 ('bảo đảm thắng lợi') → 2011 (ĐH XI)?",
        "right": "Sửa từ 'bảo đảm' thành 'quyết định' ('Sự lãnh đạo đúng đắn của Đảng là nhân tố hàng đầu quyết định thắng lợi của CMVN')",
        "changeNote": "Cương lĩnh 2011 còn bổ sung vào bài học thứ 2 cảnh báo 'Quan liêu, tham nhũng, xa rời nhân dân...'.",
        "citation": {
            "page": 170,
            "quote": "Cương lĩnh năm 2011 có sửa đổi hai từ bảo đảm bằng từ quyết định ở bài học thứ 5",
        },
    },
    {
        "id": "cm-053",
        "congressId": "dh-11",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Thay đổi cơ chế quyền lực Nhà nước: HN TW 8 khóa VII ('phân công, phối hợp') → Cương lĩnh 2011 (ĐH XI)?",
        "right": "Bổ sung yếu tố 'kiểm soát': phân công, phối hợp và kiểm soát giữa lập pháp, hành pháp, tư pháp",
        "changeNote": "Chi tiết cực hay ra câu hỏi phân biệt nhận thức mới về Nhà nước pháp quyền XHCN tại Cương lĩnh 2011.",
        "citation": {
            "page": 175,
            "quote": "Quyền lực nhà nước là thống nhất; có sự phân công, phối hợp và kiểm soát giữa các cơ quan trong việc thực hiện các quyền lập pháp, hành pháp, tư pháp.",
        },
    },
    {
        "id": "cm-054",
        "congressId": "compare-foreign",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Lộ trình thay đổi phương châm đối ngoại: ĐH IX (2001) → ĐH X (2006) → ĐH XI (2011)",
        "right": "'Sẵn sàng là bạn, đối tác tin cậy' (ĐH IX) → 'Là bạn, đối tác tin cậy' (ĐH X) → 'Là bạn, đối tác tin cậy và thành viên có trách nhiệm' (ĐH XI)",
        "changeNote": "Trước đó là chủ trương 'muốn là bạn' (sau ĐH VII); và từ 'hội nhập kinh tế quốc tế' (ĐH IX–X) mở rộng thành 'hội nhập quốc tế' toàn diện (ĐH XI).",
        "citation": {
            "page": 201,
            "quote": "đến “sẵn sàng là bạn”, “là bạn, là đối tác tin cậy”, là “thành viên có trách nhiệm” của cộng đồng quốc tế.",
        },
    },
    {
        "id": "cm-055",
        "congressId": "dh-12",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Điểm mới về xây dựng Đảng tại Đại hội XII (1/2016)",
        "right": "Bổ sung xây dựng Đảng về 'đạo đức' (4 mặt: chính trị, tư tưởng, tổ chức, đạo đức); nhấn mạnh chống 'tự diễn biến', 'tự chuyển hóa' và tinh gọn bộ máy",
        "changeNote": "Ở Cương lĩnh 1991 & 2011 nêu 3 mặt (chính trị, tư tưởng, tổ chức); đến ĐH XII bổ sung mặt thứ 4 là 'đạo đức'.",
        "citation": {
            "page": 189,
            "quote": "ngăn chặn, đẩy lùi sự suy thoái về tư tưởng chính trị, đạo đức, lối sống, biểu hiện “tự diễn biến”, “tự chuyển hóa” trong nội bộ. Tập trung xây dựng đội ngũ cán bộ, nhất là đội ngũ cán bộ cấp chiến lược, đủ năng lực, phẩm chất và uy tín, ngang tầm nhiệm vụ. Chú trọng xây dựng Đảng về chính trị, tư tưởng, tổ chức và đạo đức.",
        },
    },
    {
        "id": "cm-056",
        "congressId": "dh-12",
        "chapterId": "ch3",
        "category": "key_changes",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Thay đổi vai trò kinh tế tư nhân: Cương lĩnh 2011 (ĐH XI) → HN TW 5 khóa XII (5/2017)?",
        "right": "Từ 'một trong những động lực của nền kinh tế' (ĐH XI) → 'một động lực quan trọng của nền kinh tế thị trường định hướng XHCN' (khóa XII)",
        "changeNote": "HN TW 5 khóa XII còn khẳng định: kinh tế nhà nước, kinh tế tập thể cùng với kinh tế tư nhân là nòng cốt để phát triển nền kinh tế độc lập, tự chủ.",
        "citation": {
            "page": 193,
            "quote": "Hội nghị Trung ương 5, khóa XII (5-2017) chủ trương phát triển kinh tế tư nhân trở thành một động lực quan trọng của nền kinh tế thị trường định hướng xã hội chủ nghĩa",
        },
    },

    # =========================================================================
    # 5. NUMBERS & METRICS EVOLUTION (14 pairs — quantitative changes in textbook)
    # =========================================================================
    {
        "id": "cm-057",
        "congressId": "compare-features",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Biến động số 'Đặc trưng của CNXH' qua các Đại hội (ĐH IV → ĐH VII → ĐH X & XI)",
        "right": "4 đặc trưng (ĐH IV, 1976) → 6 đặc trưng (Cương lĩnh 1991, ĐH VII) → 8 đặc trưng (bổ sung ở ĐH X & Cương lĩnh 2011, ĐH XI)",
        "changeNote": "2 đặc trưng được bổ sung: (1) Dân giàu, nước mạnh, dân chủ, công bằng, văn minh; (2) Có Nhà nước pháp quyền XHCN.",
        "citation": {
            "page": 156,
            "quote": "Đại hội X có sự tiếp thu, bổ sung hai đặc trưng mới của chủ nghĩa xã hội mà nhân dân ta xây dựng so với Cương lĩnh năm 1991",
        },
    },
    {
        "id": "cm-058",
        "congressId": "compare-directions",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Biến động số 'Phương hướng cơ bản xây dựng CNXH' (Cương lĩnh 1991 → Cương lĩnh 2011)",
        "right": "Tăng từ 7 phương hướng lớn (ĐH VII, 1991) lên 8 phương hướng cơ bản (ĐH XI, 2011)",
        "changeNote": "Cương lĩnh 2011 tách và bổ sung rõ phương hướng về đối ngoại, dân chủ/đại đoàn kết, Nhà nước pháp quyền và xây dựng Đảng.",
        "citation": {
            "page": 172,
            "quote": "Cương lĩnh năm 2011 chỉ rõ tám phương hướng cơ bản xây dựng chủ nghĩa xã hội ở nước ta",
        },
    },
    {
        "id": "cm-059",
        "congressId": "compare-relations",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Biến động số 'Mối quan hệ lớn' (Đại hội XI, 2011 → Đại hội XII, 2016)",
        "right": "Tăng từ 8 mối quan hệ lớn (Cương lĩnh 2011, ĐH XI) lên 9 mối quan hệ lớn (ĐH XII bổ sung quan hệ 'giữa nhà nước và thị trường')",
        "changeNote": "Ngoài ra ĐH XII chỉnh diễn đạt 'giữa kinh tế thị trường và định hướng XHCN' thành 'giữa tuân theo các quy luật thị trường và bảo đảm định hướng XHCN'.",
        "citation": {
            "page": 215,
            "quote": "giữa tuân theo các quy luật thị trường và bảo đảm định hướng xã hội chủ nghĩa; giữa phát triển lực lượng sản xuất và xây dựng, hoàn thiện từng bước quan hệ sản xuất; giữa nhà nước và thị trường",
        },
    },
    {
        "id": "cm-060",
        "congressId": "compare-lessons",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Số lượng bài học đổi mới tại ĐH VI (1986), ĐH VII (1991) và ĐH VIII (1996)",
        "right": "ĐH VI: 4 bài học quý báu • ĐH VII: 5 bài học lớn (Cương lĩnh 1991) & 5 bài học 5 năm đổi mới • ĐH VIII: 6 bài học qua 10 năm đổi mới",
        "changeNote": "Đến ĐH X (20 năm đổi mới), ĐH XI và ĐH XII (30 năm đổi mới) mỗi kỳ đều rút ra 5 bài học/kinh nghiệm lớn.",
        "citation": {
            "page": 143,
            "quote": "Đại hội nêu ra sáu bài học chủ yếu qua 10 năm đổi mới",
        },
    },
    {
        "id": "cm-061",
        "congressId": "dh-11",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Bộ số liệu nổi bật tại Đại hội XI (1/2011)",
        "right": "3 đột phá chiến lược • 2 vấn đề toàn cầu mới bổ sung (chống khủng bố, biến đổi khí hậu) • mục tiêu giữa thế kỷ XXI thành nước công nghiệp hiện đại",
        "changeNote": "Cương lĩnh 2011 cũng giữ kết cấu 4 phần cơ bản như Cương lĩnh 1991.",
        "citation": {
            "page": 171,
            "quote": "Ở đây bổ sung hai vấn đề là chống khủng bố và ứng phó với biến đổi khí hậu toàn cầu.",
        },
    },
    {
        "id": "cm-062",
        "congressId": "dh-12",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "congress_to_fact",
        "isTricky": False,
        "left": "Bộ số liệu nổi bật tại Đại hội XII & HN TW 4 khóa XII (2016)",
        "right": "6 nhiệm vụ trọng tâm nhiệm kỳ XII • 27 biểu hiện suy thoái, 'tự diễn biến', 'tự chuyển hóa' (HN TW 4 khóa XII, 10/2016)",
        "changeNote": "Khóa XII tiếp tục thực hiện 3 đột phá chiến lược đã đề ra từ ĐH XI.",
        "citation": {
            "page": 195,
            "quote": "Trung ương đã chỉ rõ 27 biểu hiện “tự diễn biến”, “tự chuyển hoá” trong nội bộ",
        },
    },
    {
        "id": "cm-063",
        "congressId": "compare-inflation",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Biến động lạm phát thời kỳ Đổi mới: 1985 → 1986 → 1991 → 1995",
        "right": "300% (1985) → 774,7% (1986) → giảm còn 67,1% (1991) → giảm mạnh xuống 12,7% (1995)",
        "changeNote": "Thể hiện rõ hiệu quả kiềm chế siêu lạm phát qua hai nhiệm kỳ ĐH VI (1986–1991) và ĐH VII (1991–1995).",
        "citation": {
            "page": 139,
            "quote": "Lạm phát từ mức 67,1% năm 1991 giảm xuống còn 12,7% năm 1995.",
        },
    },
    {
        "id": "cm-064",
        "congressId": "compare-members",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Quy mô đảng viên qua các cột mốc: ĐH II (1951) → ĐH IV (1976) → ĐH VI (1986) → ĐH XII (2016)",
        "right": "Hơn 766.000 (ĐH II) → hơn 1,5 triệu (ĐH IV) → gần 2 triệu (ĐH VI) → 4,6 triệu đảng viên (ĐH XII)",
        "changeNote": "Các mốc trung gian: ĐH V (>1,7tr) → ĐH VII (>2tr) → ĐH VIII (>2,1tr) → ĐH IX (>2,2tr) → ĐH X (>3,1tr) → ĐH XI (3,6tr).",
        "citation": {
            "page": 188,
            "quote": "Dự Đại hội có hơn 1.510 đại biểu thay mặt cho 4,6 triệu đảng viên trong toàn Đảng.",
        },
    },
    {
        "id": "cm-065",
        "congressId": "compare-bchtw",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Quy mô Ủy viên chính thức BCH Trung ương: ĐH II → ĐH III → ĐH IV → ĐH VI → ĐH X → ĐH XII",
        "right": "19 (ĐH II) → 47 (ĐH III) → 101 (ĐH IV) → 124 (ĐH VI) → 160 (ĐH X) → 180 ủy viên chính thức (ĐH XII)",
        "changeNote": "Bộ Chính trị cũng mở rộng từ 7 chính thức (ĐH II) → 11 (ĐH III) → 13 (ĐH V, VI, VII) → 15 (ĐH IX) → 14 (ĐH X, XI) → 19 đồng chí (ĐH XII).",
        "citation": {
            "page": 188,
            "quote": "bầu Ban Chấp hành Trung ương mới gồm 180 ủy viên Trung ương chính thức, 20 ủy viên dự khuyết; Bộ Chính trị có 19 đồng chí",
        },
    },
    {
        "id": "cm-066",
        "congressId": "compare-gdp-growth",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": True,
        "left": "Tăng trưởng GDP bình quân 5 năm qua các nhiệm kỳ: 1991–1995 → 1996–2000 → 2001–2005 → 2011–2015",
        "right": "8,2% (khóa VII) → 7% (khóa VIII) → 7,5% (khóa IX) → 7% (khóa X, 2006–2010) → 5,9% (khóa XI, 2011–2015)",
        "changeNote": "Tính chung 10 năm 2001–2010 tăng trưởng GDP đạt 7,26%/năm; đến năm 2018 đạt 7,08%.",
        "citation": {
            "page": 198,
            "quote": "Thời kỳ 2001-2005 đạt tốc độ tăng trưởng GDP bình quân năm là 7,5% và hai năm 2006-2010 tăng trưởng bình quân 5 năm đạt 7%/năm; trong 10 năm 2001-2010 tăng trưởng 7,26% /năm, đạt mục tiêu chiến lược đã đề ra; GDP 5 năm 2011-2015 bình quân 5,9%",
        },
    },
    {
        "id": "cm-067",
        "congressId": "compare-gdp-scale",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": False,
        "left": "Bước nhảy quy mô GDP & thu nhập bình quân đầu người: 1991 → 2000 → 2008 → 2010 → 2018",
        "right": "GDP: 15,5 tỷ USD (1991) → 101,6 tỷ USD (2010) • GDP/người: 1.047 USD (2008, thu nhập trung bình) → 1.168 USD (2010) → hơn 2.500 USD (2018)",
        "changeNote": "Năm 2008 đánh dấu Việt Nam ra khỏi tình trạng nước nghèo, kém phát triển, bước vào nhóm nước có thu nhập trung bình.",
        "citation": {
            "page": 198,
            "quote": "Năm 2010, GDP) đạt 101,6 tỷ USD, gấp 3,26 lần so với năm 2000 (31,2 tỷ USD). Năm 2008, GDP bình quân đầu người theo giá trị thực tế đã đạt 1.047 USD, năm 2010 đạt 1.168 USD",
        },
    },
    {
        "id": "cm-068",
        "congressId": "compare-poverty",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": False,
        "left": "Thành tựu giảm nghèo & nông thôn mới qua 30 năm đổi mới (1993 → 2018)",
        "right": "Tỷ lệ hộ nghèo giảm mạnh từ 58% (1993) xuống còn khoảng 6% (2018); hơn 40% số xã đạt chuẩn nông thôn mới (19 tiêu chí)",
        "changeNote": "Tỷ lệ hộ nghèo cả nước giảm bình quân 1,5–2%/năm; Việt Nam hoàn thành phần lớn mục tiêu Thiên niên kỷ 2015.",
        "citation": {
            "page": 200,
            "quote": "Tỷ lệ nghèo của cả nước năm 1993 là 58% đến năm 2018 còn khoảng 6%. Đến năm 2018, hơn 40% số xã đạt chuẩn nông thôn mới theo 19 tiêu chí Chính phủ đề ra.",
        },
    },
    {
        "id": "cm-069",
        "congressId": "compare-diplomacy",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "before_after",
        "isTricky": False,
        "left": "Mở rộng quan hệ ngoại giao & đối tác chiến lược (cuối 1995 → 2015 → 2018)",
        "right": "Quan hệ ngoại giao: 160 nước (cuối 1995) → 188/193 nước LHQ (2018) • Đối tác chiến lược: 15 nước (2015) → 16 nước & 11 đối tác toàn diện (2018)",
        "changeNote": "Ngày 7/6/2019 Việt Nam trúng cử Ủy viên không thường trực HĐBA LHQ nhiệm kỳ 2020–2021 với 192/193 phiếu.",
        "citation": {
            "page": 201,
            "quote": "Đến năm 2018, Việt Nam có quan hệ ngoại giao với 188 nước trong tổng số 193 nước thành viên Liên hợp quốc. Đã thiết lập quan hệ đối tác chiến lược với 16 nước, quan hệ đối tác toàn diện với 11 nước.",
        },
    },
    {
        "id": "cm-070",
        "congressId": "dh-6",
        "chapterId": "ch3",
        "category": "numbers_evolution",
        "pairMode": "congress_to_fact",
        "isTricky": True,
        "left": "Thay đổi lương thực & chính sách nông nghiệp sau Khoán 10 (4/1988, khóa VI)",
        "right": "Từ thiếu đói, nhập hơn 45 vạn tấn gạo (1988) → đáp ứng nhu cầu, có dự trữ và xuất khẩu (1989); giao khoán ổn định 15 năm, hưởng từ 40% sản lượng khoán trở lên",
        "changeNote": "Trước đó Chỉ thị 100 (1/1981) đưa sản lượng lương thực bình quân từ 13,4 triệu tấn/năm (1976–1980) lên 17 triệu tấn/năm (1981–1985).",
        "citation": {
            "page": 133,
            "quote": "Lương thực, từ chỗ thiếu triền miên, năm 1988 phải nhập hơn 45 vạn tấn gạo, đến năm 1989 đã đáp ứng được nhu cầu, có dự trữ và xuất khẩu.",
        },
    },
]


def verify_against_pdf(pages_by_num: dict[int, str]) -> dict:
    """Strictly verify every pair's citation quote & quantitative tokens against the textbook PDF."""
    errors: list[dict] = []
    verified_count = 0
    full_norm_text = " ".join(normalize_for_match(t) for t in pages_by_num.values())

    # Check ID uniqueness, per-category left uniqueness, and global left/right uniqueness
    seen_ids: set[str] = set()
    seen_cat_left: set[tuple[str, str]] = set()
    seen_global_left: set[str] = set()
    seen_global_right: set[str] = set()
    category_counts: dict[str, int] = {c["id"]: 0 for c in CATEGORIES}
    tricky_count = 0
    number_tokens_checked = 0

    for pair in PAIRS:
        pid = pair["id"]
        if pid in seen_ids:
            errors.append({"id": pid, "type": "duplicate_id", "detail": pid})
        seen_ids.add(pid)

        cat = pair["category"]
        if cat not in category_counts:
            errors.append({"id": pid, "type": "invalid_category", "detail": cat})
        else:
            category_counts[cat] += 1

        if pair["isTricky"]:
            tricky_count += 1

        left_key = pair["left"].strip().lower()
        right_key = pair["right"].strip().lower()
        key = (cat, left_key)
        if key in seen_cat_left:
            errors.append({"id": pid, "type": "duplicate_left_in_category", "detail": str(key)})
        seen_cat_left.add(key)

        if left_key in seen_global_left:
            errors.append({"id": pid, "type": "duplicate_global_left", "detail": left_key})
        seen_global_left.add(left_key)

        if right_key in seen_global_right:
            errors.append({"id": pid, "type": "duplicate_global_right", "detail": right_key})
        seen_global_right.add(right_key)

        # Verify large / decimal / percentage numbers in `right` exist in textbook text
        for num in re.findall(r"\b\d+[.,]\d+%?|\b\d{3,}%?|\b\d+%", pair["right"]):
            number_tokens_checked += 1
            if num.lower() not in full_norm_text:
                errors.append({"id": pid, "type": "number_not_in_pdf", "detail": num})

        cit = pair.get("citation") or {}
        page_num = cit.get("page")
        quote = cit.get("quote", "")

        if page_num not in pages_by_num:
            errors.append({"id": pid, "type": "missing_page", "detail": f"page={page_num}"})
            continue

        norm_page = normalize_for_match(pages_by_num[page_num])
        norm_quote = normalize_for_match(quote)

        if not norm_quote or norm_quote not in norm_page:
            # Also check boundary with next page in case quote spans a page break
            next_text = pages_by_num.get(page_num + 1, "")
            combined = normalize_for_match(pages_by_num[page_num] + " " + next_text)
            if norm_quote and norm_quote in combined:
                verified_count += 1
            else:
                errors.append(
                    {
                        "id": pid,
                        "type": "quote_not_found_on_page",
                        "page": page_num,
                        "quote": quote,
                    }
                )
        else:
            verified_count += 1

    return {
        "totalCongresses": len(CONGRESSES),
        "totalPairs": len(PAIRS),
        "verifiedCitations": verified_count,
        "numberTokensChecked": number_tokens_checked,
        "trickyPairs": tricky_count,
        "categoryCounts": category_counts,
        "errorCount": len(errors),
        "errors": errors,
    }


def main() -> int:
    try:
        raw_pages = load_or_build_textbook_pages()
    except Exception as exc:
        print(f"ERROR: Cannot load textbook pages: {exc}")
        return 1

    pages_by_num = {int(p["page"]): p["text"] for p in raw_pages}

    report = verify_against_pdf(pages_by_num)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"Congress Match QA: {report['verifiedCitations']}/{report['totalPairs']} citations verified, "
        f"{report['numberTokensChecked']} numbers checked, {report['errorCount']} errors"
    )
    if report["errorCount"] > 0:
        for err in report["errors"]:
            print("  ERROR:", err)
        return 1

    payload = {
        "meta": {
            "title": "Ghép cặp Đại hội Đảng (1930–2016) — Lọc chuẩn từ Giáo trình Lịch sử Đảng",
            "sourceFile": "data/raw/Giáo trình Lịch sử Đảng.pdf",
            "coverage": "Hội nghị thành lập Đảng (1930), Đại hội I (1935) → Đại hội XII (2016) và Hội nghị giữa nhiệm kỳ khóa VII (1994)",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "totalCongresses": len(CONGRESSES),
            "totalPairs": len(PAIRS),
            "trickyPairs": report["trickyPairs"],
            "categoryCounts": report["categoryCounts"],
        },
        "categories": CATEGORIES,
        "congresses": CONGRESSES,
        "pairs": PAIRS,
    }

    serialized = json.dumps(payload, ensure_ascii=False, indent=2)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(serialized, encoding="utf-8")

    WEB_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    WEB_OUT_PATH.write_text(serialized, encoding="utf-8")

    print(f"Wrote {OUT_PATH} & synced {WEB_OUT_PATH} ({len(CONGRESSES)} congresses, {len(PAIRS)} pairs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
