"""Bác sĩ duyệt xong thì dán kết quả vào ứng dụng: câu họ sửa lên trang của bệnh nhân, và tên họ chỉ hiện khi đã đọc đúng những câu đang dùng."""

from __future__ import annotations

import re
import shutil
import unicodedata

import pytest

from stroke_advisor import config, doctor, home_pressure, mechanism

OLD = "Hỏi bác sĩ về thuốc chống đông. Đang uống thì đừng tự ngưng."
NEW = "Uống thuốc chống đông đúng giờ mỗi ngày, đừng tự ngưng."


def letter(*fixes: tuple[str, str], named: str = "có", content: str = "", left: int = 107, urgent_read: int = 34, who: str = "BS. Trần Thị Mai", general: str = "") -> str:
    """Kết quả như bác sĩ gửi qua Zalo, cùng dạng với hàm ``report`` của review.js."""
    listed = "".join(f'\n{n}. Rung nhĩ, Cách chặn: "{said}"\n   Nên sửa: {note}' for n, (said, note) in enumerate(fixes, 1))
    return (f"{doctor.HEAD}, Stroke Risk Explainer bản 2.51.0\nMã nội dung: {content or doctor.content_id()}\nNgười duyệt: {who}\nChuyên khoa, nơi làm việc: Thần kinh, Bệnh viện A\n"
            f"Ngày: 3/1/2027\nCho ghi tên trên trang của bệnh nhân: {named}\nĐúng: {141 - left - len(fixes)} câu. Cần sửa: {len(fixes)} câu. Chưa xem: {left} câu.\n"
            f"Riêng 34 câu mà sai thì nguy hiểm: đã xem {urgent_read} câu.\n" + (f"\nCẦN SỬA{listed}\n" if fixes else "") + (f"\nÝ KIẾN CHUNG\n{general}\n" if general else "") + "\nCHƯA XEM\n- Tăng huyết áp: 8 câu")


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy mã của phiếu")
def test_the_app_reads_exactly_what_the_sheet_copies():
    from test_review import run

    text, said, good = run("""
        const units = list.flatMap(card => card.units.map(unit => ({card, unit}))), marks = {}, wrong = units.find(it => it.unit.say === input.old).unit;
        for (const {card, unit} of units) if (R.vital(card, unit)) marks[R.idOf(unit)] = {ok: true};
        marks[R.idOf(wrong)] = {ok: false, fix: 'Nói rõ là uống mỗi ngày.\\n1. Kèm ví dụ'}; marks[R.idOf(units[0].unit)] = {ok: false, fix: ''};
        const person = {who: 'BS. A', field: 'Thần kinh, Bệnh viện B', day: '3/1/2027', general: 'Thiếu rung nhĩ.\\nCòn lại tốt.', named: true};
        out = [R.report(list, marks, person, '2.51.0', input.content), R.idOf(wrong), R.tally(list, marks).good.length]""", old=OLD, content=doctor.content_id())
    result = doctor.read(text)
    assert [(fix["said"], fix["note"]) for fix in result["fixes"]][1] == (said, "Nói rõ là uống mỗi ngày.\n1. Kèm ví dụ") and result["fixes"][0]["note"] == ""
    assert (result["name"], result["field"], result["day"], result["version"], result["named"]) == ("BS. A", "Thần kinh, Bệnh viện B", "3/1/2027", "2.51.0", True)
    assert result["good"] == good and result["general"] == "Thiếu rung nhĩ.\nCòn lại tốt." and result["content"] == doctor.content_id() and 0 < result["urgent"]
    # Zalo và email làm xáo khoảng trắng, xuống dòng kiểu Windows, tách dấu khỏi chữ; người dán chép dư lời chào
    assert doctor.read("Chào anh,\r\n" + unicodedata.normalize("NFD", text).replace("\n", " \r\n").replace(": ", ":\u00a0")) == result


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node để chạy mã của phiếu")
def test_every_line_on_the_sheet_can_be_changed_here():
    """Trừ câu có chỗ điền số: những câu đó phải sửa trong mã, và ứng dụng nói ra như vậy."""
    from test_review import run

    whole = run("out = list.flatMap(card => card.units.map(unit => [card.key, R.idOf(unit)]))")
    fixed = [said for _, said in whole if not doctor.parts(said)]
    assert len(fixed) == 1 and fixed[0].startswith("Cả 3 điều")
    for key, said in whole:
        rest = said
        for _, now in doctor.parts(said):
            rest = rest.replace(now, "", 1)
        assert key == "recall" or said in fixed or not re.sub(r"[ .;()]", "", rest), said
    page = (config.PROJECT_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert all(line in page for line in doctor.sentences())                                    # có nguyên văn trong trang thì mới thay được


def test_a_result_that_is_cut_short_or_from_somewhere_else_is_refused():
    whole = letter((OLD, NEW), ("Mỗi phút não mất 2 triệu tế bào.", "Khoảng 2 triệu."))
    with pytest.raises(doctor.NotAResult, match="PHIẾU DUYỆT"):
        doctor.read("Cảm ơn em, chị xem rồi, ổn.")
    with pytest.raises(doctor.NotAResult, match="chỉ thấy 1"):
        doctor.read(whole[:whole.index("\n2. ")])
    with pytest.raises(doctor.NotAResult, match="bản cũ"):
        doctor.read(re.sub(r"Mã nội dung: \w+\n", "", whole))
    assert len(doctor.read(whole)["fixes"]) == 2 and doctor.read("dán nhầm\n" + letter() + "\n\n" + whole)["fixes"][0]["said"] == OLD


def test_a_changed_word_needs_a_new_review(monkeypatch):
    before = doctor.content_id()
    assert re.fullmatch(r"[0-9a-f]{8}", before) and f'data-content="{before}"' in (config.PROJECT_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    result = doctor.read(letter())
    assert doctor.standing(result) == "" and doctor.approval([result]) is result
    monkeypatch.setitem(home_pressure.WORDS, "danger", "Đau ngực thì nghỉ một lát.")
    doctor.content_id.cache_clear()
    try:
        assert doctor.content_id() != before and doctor.standing(result) == "khac-ban" and doctor.approval([result]) is None
    finally:
        monkeypatch.undo()
        doctor.content_id.cache_clear()
    assert doctor.content_id() == before


def test_a_name_is_shown_only_for_what_was_read_and_with_leave():
    short, full = doctor.read(letter()), doctor.read(letter(left=0))
    assert doctor.said_by(short) == "Những câu quan trọng nhất trên trang này đã được BS. Trần Thị Mai (Thần kinh, Bệnh viện A, 3/1/2027) đọc duyệt."
    assert doctor.said_by(full).startswith("Chữ và hình của trang này đã được BS. Trần Thị Mai")
    assert doctor.said_by(doctor.read(letter(named="không"))) == doctor.said_by(doctor.read(letter(who="(chưa ghi tên)"))) == doctor.said_by(None) == ""
    assert doctor.standing(doctor.read(letter(urgent_read=33))) == "chua-du" and doctor.standing(doctor.read(letter((OLD, NEW)))) == "con-sua"


def test_new_words_are_made_safe_and_short():
    assert doctor.tidy('  Nói  "đừng tự ngưng" ngay  ', OLD) == "Nói “đừng tự ngưng” ngay."
    for bad, why in (("", "trống"), ("<b>Uống thuốc</b>", "dấu"), ("Uống {n} viên", "dấu"), ("Uống thuốc. " * 20, "ngắn lại")):
        with pytest.raises(ValueError, match=why):
            doctor.tidy(bad, OLD)
    assert all(doctor.tidy(line, line) == line.replace("'", "’") for line in doctor.sentences())          # câu đang dùng nào cũng qua được chính phép kiểm này


fastapi = pytest.importorskip("fastapi")

from test_web import admin, app, create_staff, csrf  # noqa: E402, F401
from test_web_patient import give_link, person_of, save  # noqa: E402

URL = "/quan-tri/duyet"


def paste(client, text: str):
    return client.post(URL, data={"csrf": csrf(client), "ket_qua": text})


def settle(client, how: str, *lines: str, review: int = 1, n: int = 0, agreed: str = "1"):
    return client.post(f"{URL}/{review}/cau/{n}", data={"csrf": csrf(client), "cach": how, "dong_y": agreed, "cau": list(lines)})


def test_a_doctors_words_reach_the_patient(admin):
    person = person_of(save(admin, co=["atrial_fibrillation"]))
    own = f"/nguoi/{person}/trang-benh-nhan"

    def given() -> str:
        """Lúc nhân viên mở trang cho bệnh nhân: phần mềm nhắc khi chưa có bác sĩ duyệt."""
        return admin.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(admin), "viec": "gui"}).text

    assert OLD in admin.get(own).text and "Chưa có bác sĩ nào duyệt." in admin.get(URL).text and "chưa có bác sĩ duyệt" in given() and f'href="{URL}"' in given()
    link = give_link(admin, person)
    page = paste(admin, letter((OLD, NEW))).text
    assert "Còn 1 câu bác sĩ muốn sửa." in page and page.count(OLD) == 1 and f">{NEW}</textarea>" in page
    assert "đọc duyệt" not in admin.get(own).text and OLD in admin.get(own).text                  # chưa xử lý thì trang của bệnh nhân chưa đổi gì
    assert "đánh dấu là bác sĩ đồng ý" in settle(admin, "moi", NEW, agreed="").text and OLD in admin.get(own).text
    assert "BS. Trần Thị Mai đã duyệt." in settle(admin, "moi", NEW).text
    for page in (admin.get(link).text, admin.get(own).text, admin.get("/co-che").text):
        assert NEW in page and OLD not in page
    assert "Những câu quan trọng nhất trên trang này đã được BS. Trần Thị Mai" in admin.get(link).text and "chưa có bác sĩ duyệt" not in given()
    link = give_link(admin, person)
    # Bác sĩ đọc lại phiếu rồi gửi lần nữa: câu đã xử lý thì khỏi làm lại
    assert "Bác sĩ muốn sửa" not in paste(admin, letter((OLD, NEW), left=0)).text and "Chữ và hình của trang này đã được" in admin.get(link).text
    # Mở ra sửa tiếp, rồi bác sĩ đồng ý giữ câu cũ
    settle(admin, "lai", review=2), settle(admin, "giu", review=2)
    log = admin.get("/quan-tri/nhat-ky").text
    assert "Ghi kết quả bác sĩ duyệt" in log and "giữ câu cũ" in log and NEW in admin.get(link).text               # lần duyệt thứ nhất vẫn còn câu mới
    for review in (1, 2):
        admin.post(f"{URL}/{review}/bo", data={"csrf": csrf(admin)})
    page = admin.get(link).text
    assert OLD in page and NEW not in page and "đọc duyệt" not in page and "Chưa có bác sĩ nào duyệt." in admin.get(URL).text


def test_the_front_page_names_the_doctor_too(admin):
    front = admin.get("/").text
    paste(admin, letter())
    after = admin.get("/").text
    if "Chưa bác sĩ nào duyệt." in front:                                                           # chỉ trang có bằng chứng mới có câu này
        assert "Chưa bác sĩ nào duyệt." not in after and "BS. Trần Thị Mai" in after
    assert "BS. Trần Thị Mai đã duyệt." in admin.get(URL).text


def test_only_an_admin_can_change_the_words_and_nothing_slips_into_the_page(admin, app):
    from fastapi.testclient import TestClient

    from test_web import login

    paste(admin, letter((OLD, "x"), who="<script>alert(1)</script>", general="<img src=x>"))
    page = admin.get(URL).text
    assert "<script>alert(1)" not in page and "<img src=x>" not in page and "&lt;script&gt;" in page
    assert settle(admin, "moi", "<script>alert(1)</script>").status_code == 400 and "không dùng được các dấu" in settle(admin, "moi", "Uống <b>thuốc</b>").text
    assert settle(admin, "moi", OLD).status_code == 400 and settle(admin, "gi-do", NEW).status_code == 404 and settle(admin, "moi", NEW, n=5).status_code == 404
    assert settle(admin, "moi", NEW, NEW).status_code == 400                                       # thừa ô so với câu trên phiếu
    assert admin.post(URL, data={"csrf": "sai", "ket_qua": letter()}).status_code == 400
    password, staff = create_staff(admin), TestClient(app)
    login(staff, "ytecongty", password)
    staff.post("/tai-khoan/mat-khau", data={"csrf": csrf(staff), "current": password, "new": "Mat-khau-moi-2027", "again": "Mat-khau-moi-2027"})
    assert staff.get(URL).status_code == 403 and paste(staff, letter()).status_code == 403 and settle(staff, "giu").status_code == 403


def test_the_sentence_list_covers_what_patients_read():
    for story in (*mechanism.STORIES.values(), *mechanism.EXTRAS.values()):
        for beat in story.beats:
            assert beat.say in doctor.sentences() and (not beat.then or beat.then in doctor.sentences())
