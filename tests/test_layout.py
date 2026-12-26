"""Danh sách đúng như phòng nhân sự và bệnh viện vẫn gửi: tải lên là chạy, và không ai bị bỏ sót mà không ai biết."""

from __future__ import annotations

import io
import unicodedata
import zipfile
from datetime import date

import pytest
from openpyxl import Workbook
from test_web import csrf, upload
from test_web_patient import admin, app  # noqa: F401

from stroke_advisor import batch, layout

TOP = [["CÔNG TY CỔ PHẦN MAY SÔNG HỒNG", None, None, None, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"], ["Phòng Nhân sự", None, None, None, "Độc lập - Tự do - Hạnh phúc"],
       [], ["DANH SÁCH KHÁM SỨC KHỎE ĐỊNH KỲ NĂM 2026"], ["(Khám ngày 12 tháng 12 năm 2026)"]]
END = [[], ["Tổng cộng: 3 người"], [], [None, "Người lập danh sách", None, None, "Giám đốc"], [None, "(Ký, ghi rõ họ tên)", None, None, "(Ký tên, đóng dấu)"]]
HEAD = ["TT", "Mã NV", "Họ và tên", "Năm sinh", "Giới tính", "Tăng huyết áp", "Hút thuốc lá"]
PEOPLE = [[1, "001", "Nguyễn Thị Lan", 1975, "Nữ", "Có", "Không"], [2, "002", "Trần Văn Bình", 1968, "Nam", "Không", "Có"], [3, "003", "Lê Văn Tám", 1990, "Nam", None, "Không"]]


def excel(*sheets: list, names: tuple[str, ...] = ()) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for at, rows in enumerate(sheets):
        sheet = book.create_sheet(names[at] if names else f"Sheet{at + 1}")
        for row in rows:
            sheet.append(row)
    data = io.BytesIO()
    book.save(data)
    return data.getvalue()


def said(frame) -> str:
    return " ".join(frame.attrs.get("layout", []))


def test_a_list_with_a_letterhead_and_signatures(engine):
    plain = batch.score_frame(engine, batch.read_table(excel([HEAD, *PEOPLE]), "a.xlsx"), explain=False)
    dressed = batch.score_frame(engine, batch.read_table(excel([*TOP, HEAD, *PEOPLE, *END]), "a.xlsx"), explain=False)
    assert plain.n_scored == dressed.n_scored == 3 and dressed.n_errors == 0
    assert list(dressed.table["risk_percent"]) == list(plain.table["risk_percent"]) and list(dressed.table["Mã NV"]) == ["001", "002", "003"]
    assert list(plain.table["row"]) == [2, 3, 4] and list(dressed.table["row"]) == [7, 8, 9]                 # số dòng thật trong Excel
    assert dressed.notices[0] == "Tiêu đề bảng ở dòng 6 của tệp."
    assert dressed.notices[1] == 'Bỏ qua 3 dòng không phải một người: dòng 11 "Tổng cộng: 3 người", dòng 13 "Người lập danh sách", dòng 14 "(Ký, ghi rõ họ tên)".'
    assert dressed.notices[2:] == plain.notices and not plain.notices[0].startswith(("Tiêu đề", "Bỏ qua"))


def test_two_tier_header_with_birth_years_under_men_and_women(engine):
    """Mẫu của nhiều bệnh viện: năm sinh viết vào cột Nam hoặc cột Nữ, huyết áp tách hai ô, dưới tiêu đề có dòng đánh số cột."""
    head = [["TT", "Họ và tên", "Năm sinh", None, "Thể lực", None, "Huyết áp", None, "Kết luận"],
            [None, None, "Nam", "Nữ", "Chiều cao", "Cân nặng", "Tâm thu", "Tâm trương", None], ["(1)", "(2)", "(3)", "(4)", "(5)", "(6)", "(7)", "(8)", "(9)"]]
    rows = [["I", "PHÂN XƯỞNG CẮT"], [1, "Nguyễn Thị Lan", None, 1975, 158, 60, 150, 95, "Loại II"], [2, "Trần Văn Bình", 1968, None, 170, 80, 120, 75, "Loại I"], ["PHÂN XƯỞNG MAY"],
            [3, "Lê Văn Tám", 1990, 1991, 165, 55, 118, 70, "Loại I"], [4, "Người chưa ghi gì", None, None, 160, 50, 110, 70, "Loại I"]]
    frame = batch.read_table(excel([*TOP, *head, *rows, *END]), "benh-vien.xlsx")
    assert {"TT", "Họ và tên", "Chiều cao", "Cân nặng", "Tâm thu", "Tâm trương", "Kết luận", "Giới tính", "Năm sinh"} == set(frame.columns)
    assert list(frame["Giới tính"])[:2] == ["Nữ", "Nam"] and [float(year) for year in frame["Năm sinh"][:2]] == [1975, 1968]
    result = batch.score_frame(engine, frame, explain=False)
    assert (result.n_scored, result.n_errors) == (2, 2)                                                    # điền cả hai cột, hay bỏ trống cả hai: báo lỗi, không đoán
    assert list(result.table["row"]) == [10, 11, 13, 14] and list(result.errors["Dòng"]) == [13, 14]
    assert 'dòng 9 "I PHÂN XƯỞNG CẮT", dòng 12 "PHÂN XƯỞNG MAY"' in said(frame)
    assert result.table["hypertension"].iloc[0] == 1 and result.table["age"].iloc[0] == date.today().year - 1975


def test_gender_ticked_in_one_of_two_columns(engine):
    rows = [["Họ tên", "Tuổi", "Nam", "Nữ"], ["An", 40, "x", None], ["Bình", 41, None, "X"], ["Chi", 42, 0, 1], ["Dung", 43, None, None]]
    result = batch.score_frame(engine, batch.read_table(excel(rows), "a.xlsx"), explain=False)
    assert list(result.table["gender"])[:3] == ["Male", "Female", "Female"] and list(result.errors["Dòng"]) == [5]
    assert layout.find([["Năm", "Nữ"], ["Tuổi", "Năm"]], batch._column_kind) is None                        # "Năm" bỏ dấu cũng thành "nam"


def test_a_person_is_never_mistaken_for_a_signature():
    rows = [*PEOPLE, [4, "004", "Không ghi tuổi", None, None, "Có", "Không"], [], [5, "005", "Sau dòng trống", 1980, "Nam", None, None], [6, "006", "Chỉ có tên và mã"],
            [7, "007", "Tổng Văn Ký", 1981, "Nam", None, None], [8, "008", "Gõ nhầm giới", None, "Nmae", "Có", None]]
    frame = batch.read_table(excel([HEAD, *rows]), "a.xlsx")
    assert list(frame["Mã NV"]) == ["001", "002", "003", "004", "005", "006", "007", "008"] and list(frame.index) == [2, 3, 4, 5, 7, 8, 9, 10]
    assert said(frame) == ""


def test_the_list_may_sit_on_another_sheet():
    cover = [["Kính gửi: Phòng khám"], ["Công ty gửi danh sách ở trang sau."]]
    frame = batch.read_table(excel(cover, [*TOP, HEAD, *PEOPLE], names=("Bìa", "Danh sách")), "a.xlsx")
    assert len(frame) == 3 and said(frame) == 'Đọc trang tính "Danh sách", tiêu đề bảng ở dòng 6.'
    two = batch.read_table(excel([HEAD, *PEOPLE], [HEAD, *PEOPLE[:1]], names=("Văn phòng", "Xưởng")), "a.xlsx")
    assert len(two) == 3 and 'Chỉ đọc trang tính "Văn phòng". Trang "Xưởng" cũng có danh sách' in said(two)


@pytest.mark.parametrize("separator", [",", ";", "\t"])
def test_a_csv_with_title_lines(separator):
    line = lambda row: separator.join("" if cell is None else str(cell) for cell in row)  # noqa: E731
    body = [line(HEAD), *map(line, PEOPLE), "", line(["Người lập", None, "Giám đốc"])]
    for top in (["DANH SÁCH KHÁM SỨC KHỎE", "Năm 2026"], [line(["DANH SÁCH KHÁM", *[None] * 6]), line([None] * 7)]):
        frame = batch.read_table("\r\n".join([*top, *body]).encode("utf-8-sig"), "a.csv")
        assert list(frame["Mã NV"]) == ["001", "002", "003"] and list(frame.index) == [4, 5, 6] and "tiêu đề bảng ở dòng 3" in said(frame).lower()


def test_old_vietnamese_code_page_reads_with_whole_letters():
    marks = {"\u0300", "\u0309", "\u0303", "\u0301", "\u0323"}                                       # huyền, hỏi, ngã, sắc, nặng
    apart = "".join(unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", letter) if c not in marks))
                    + "".join(c for c in unicodedata.normalize("NFD", letter) if c in marks) for letter in "Họ tên,Tuổi,Giới tính\r\nNguyễn Thị Hường,45,Nữ")
    frame = batch.read_table(apart.encode("cp1258"), "a.csv")
    assert list(frame.columns) == ["Họ tên", "Tuổi", "Giới tính"] and frame.iloc[0, 0] == "Nguyễn Thị Hường"


def test_files_that_cannot_be_read_say_what_to_do(engine):
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 600
    for name, words in (("cu.xls", "Lưu thành, kiểu .xlsx"), ("khoa.xlsx", "bỏ mật khẩu")):
        with pytest.raises(batch.BatchError, match=words):
            batch.read_table(ole, name)
    lost = batch.read_table("H? tên,Tu?i,Gi?i tính\nLan,45,N?".encode(), "a.csv")
    with pytest.raises(batch.BatchError, match="mất chữ có dấu"):
        batch.score_frame(engine, lost, explain=False)
    with pytest.raises(batch.BatchError, match="Tệp thiếu cột"):
        batch.score_frame(engine, batch.read_table("a,b\n1,2".encode(), "a.csv"), explain=False)


@pytest.mark.parametrize("ending", ["\r", "\r\r\n", "\n"])
def test_any_line_ending_is_read(ending):
    """Excel trên máy Mac đời cũ xuống dòng bằng một mình \\r; tệp chép qua vài máy có khi thành \\r\\r\\n."""
    frame = batch.read_table(ending.join(["Họ tên;Tuổi;Giới tính", "Lan;45;Nữ", "Bình;52;Nam", ""]).encode("utf-8-sig"), "a.csv")
    assert list(frame["Họ tên"]) == ["Lan", "Bình"] and list(frame["Tuổi"]) == [45, 52]


def test_an_excel_file_is_known_by_its_content():
    """Đuôi tệp bị đổi tay thì vẫn đọc đúng; tệp chữ hay trang web đội đuôi .xls thì được chỉ cách lưu lại."""
    for name in ("a.xlsx", "a.csv", "a.txt", "a"):
        assert len(batch.read_table(excel([HEAD, *PEOPLE]), name)) == len(PEOPLE)
    for name, data in (("a.xls", b"<html><table></table></html>"), ("a.xlsx", b"Tuoi,Gioi tinh"), ("a.xlsx", b"")):
        with pytest.raises(batch.BatchError, match="Lưu thành, kiểu .xlsx"):
            batch.read_table(data, name)


def test_a_broken_file_always_gets_a_sentence():
    """Tệp hỏng kiểu gì cũng phải ra một câu chỉ cách sửa, không bao giờ là trang báo lỗi của máy chủ."""
    whole, cut = excel([HEAD, *PEOPLE]), io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(whole)) as source, zipfile.ZipFile(cut, "w") as target:
        for item in source.namelist():
            target.writestr(item, source.read(item)[:-9] if item.endswith("sheet1.xml") else source.read(item))
    broken = {"cụt.xlsx": whole[:-200], "hỏng ruột.xlsx": cut.getvalue(), "trống.csv": b"", "một nửa.txt": "Tuổi".encode("utf-16")[:-1],
              "ô quá dài.csv": b"Tuoi,Gioi tinh\n45," + b"x" * 200_000, "ngoặc không đóng.csv": b'Tuoi,Gioi tinh\n45,"Nu\n46,Nam\n'}
    for name, data in broken.items():
        with pytest.raises(batch.BatchError, match="tệp hỏng hoặc sai kiểu. Mở bằng Excel"):
            batch.read_table(data, name)


def test_nobody_is_cut_off_at_the_limit(monkeypatch):
    """Dòng trống và dòng phòng ban không tính vào giới hạn; còn dòng chưa đọc thì từ chối cả tệp, không lặng lẽ đọc một phần."""
    monkeypatch.setattr(batch, "MAX_ROWS", 6)
    monkeypatch.setattr(batch, "SPARE_ROWS", 3)
    line = lambda n: [n, f"{n:03d}", f"Người {n}", 1980, "Nam", None, None]  # noqa: E731
    assert len(batch.read_table(excel([HEAD, *map(line, range(3)), ["XƯỞNG 2"], [], *map(line, range(3, 6))]), "a.xlsx")) == 6
    with pytest.raises(batch.BatchError, match="Hãy tách thành nhiều tệp"):
        batch.read_table(excel([HEAD, *map(line, range(3)), ["XƯỞNG 2"], [], *map(line, range(3, 9))]), "a.xlsx")


def test_a_second_sheet_with_a_list_is_announced_at_the_top(admin):  # noqa: F811
    data = excel([HEAD, *PEOPLE], [HEAD, *PEOPLE[:1]], names=("Văn phòng", "Xưởng"))
    page = admin.get(upload(admin, "/dot-kham/moi", data, "hai trang.xlsx", name="Hai trang tính").headers["location"]).text
    warning = f'<p class="notice notice--warn">{batch.ONE_SHEET} &#34;Văn phòng&#34;. Trang &#34;Xưởng&#34; cũng có danh sách'
    assert warning in page and page.index(warning) < page.index('id="suat-kham"')


def test_the_campaign_page_tells_what_was_read_and_what_was_left_out(admin):  # noqa: F811
    response = upload(admin, "/dot-kham/moi", excel([*TOP, HEAD, *PEOPLE, [4, "004", "Thiếu tuổi", None, "Nam", None, None], *END]), "danh sách.xlsx", name="Có tiêu ngữ")
    page = admin.get(response.headers["location"]).text
    assert response.status_code == 303 and "Tiêu đề bảng ở dòng 6 của tệp." in page and "Bỏ qua 3 dòng không phải một người" in page
    assert "Dòng 10 trong tệp" in page and "1 dòng không chấm được" in page and csrf(admin)
