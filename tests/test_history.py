"""Cột "Tiền sử bệnh" viết tự do: đọc đúng bệnh ghi rõ, không nhận nhầm câu phủ định, bệnh của người nhà, hay chỗ còn nghi ngờ."""

from __future__ import annotations

import pandas as pd
import pytest
from test_web import as_csv, upload
from test_web_patient import admin, app  # noqa: F401

from stroke_advisor import batch, history

HEAD = {"Họ tên": "An", "Tuổi": 55, "Giới tính": "Nam"}


def told(text: str) -> dict[str, str]:
    return {name: state for name, (state, _, _) in history.read({"Tiền sử bệnh": text}, ["Tiền sử bệnh"]).items()}


@pytest.mark.parametrize("text, found", [
    ("THA 5 năm, ĐTĐ type 2", {"hypertension", "diabetes"}), ("Tăng huyết áp độ 1 đang điều trị; Rối loạn lipid máu", {"hypertension", "high_cholesterol"}),
    ("tang huyet ap, tieu duong", {"hypertension", "diabetes"}), ("NMCT 2020 đặt stent, suy thận độ 2", {"heart_attack", "kidney_disease"}),
    ("COPD + trầm cảm", {"copd", "depression"}), ("TBMMN cũ 2019, THA", {"prior_stroke", "hypertension"}), ("THA không điều trị", {"hypertension"}),
    ("Loại II - Cao huyết áp", {"hypertension"}), ("Tiền đái tháo đường", {"prediabetes"}), ("Bản thân: THA. Mẹ: ĐTĐ", {"hypertension"}),
    ("Gãy tay bó bột, THA", {"hypertension"}), ("Bệnh mạch vành\nmỡ máu cao", {"coronary_disease", "high_cholesterol"}), ("Không mắc bệnh gì. Có THA", {"hypertension"}),
    ("Không hút thuốc, có THA", {"hypertension"}), ("THA: có; ĐTĐ: có", {"hypertension", "diabetes"}), ("THA chưa uống thuốc, ĐTĐ đang điều trị", {"hypertension", "diabetes"}),
    ("THA(+), ĐTĐ(-)", {"hypertension"}), ("THA/ĐTĐ", {"hypertension", "diabetes"}), ("Đau thắt ngực không ổn định", {"coronary_disease"}), ("THA: không, ĐTĐ type 2", {"diabetes"}),
])
def test_clear_words_are_read(text, found):
    assert told(text) == dict.fromkeys(found, history.YES)


@pytest.mark.parametrize("text", [
    "", "Không", "Khỏe mạnh", "Bình thường", "Không THA", "Chưa phát hiện tăng huyết áp", "Bố THA, mẹ ĐTĐ", "Mẹ bị đột quỵ", "me bi dot quy, tha", "Gia đình có người THA",
    "ĐTĐ: nhịp xoang", "ĐTĐ nhịp xoang đều 75 l/p", "Đái tháo đường thai kỳ", "Mỡ máu bình thường", "Gan nhiễm mỡ", "Tai biến sản khoa", "Thalassemia", "Đau thắt lưng",
    "THA(-), ĐTĐ ( - )", "THA: không; ĐTĐ: chưa", "ĐTĐ: bình thường", "Viêm dạ dày HP (+)", "Rối loạn tiền đình", "K vú đã mổ", "Hạ huyết áp tư thế",
])
def test_other_words_are_left_alone(text):
    assert told(text) == {}


@pytest.mark.parametrize("text, name", [("Theo dõi THA", "hypertension"), ("Nghi đái tháo đường", "diabetes"), ("Không THA, ĐTĐ", "diabetes"), ("Không hút thuốc, THA", "hypertension"),
                                        ("TD tai biến mạch máu não", "prior_stroke"), ("THA?", "hypertension"), ("Nguy cơ THA", "hypertension"), ("T/d THA", "hypertension"),
                                        ("THA nhưng không chắc lắm", "hypertension")])
def test_unsure_words_are_never_counted(text, name):
    assert told(text)[name] == history.DOUBT


# --- Chữ thật ---------------------------------------------------------------------------------------
# Cụm chữ người bệnh viết khi hỏi bác sĩ, lấy từ hai bộ dữ liệu công khai của VinBrain (ViHealthBERT, ViMQ), và chữ viết tắt trong luận văn,
# tài liệu của Bộ Y tế. Bản 2.17 im lặng bỏ qua hoặc đọc nhầm mọi dòng dưới đây.
@pytest.mark.parametrize("text, found", [
    ("NMN cũ 2019", {"prior_stroke"}), ("XHN 2018, THA", {"prior_stroke", "hypertension"}), ("ĐQN", {"prior_stroke"}), ("TBMN cũ", {"prior_stroke"}),
    ("nghẽn mạch não", {"prior_stroke"}), ("tắc mạch máu não giữa", {"prior_stroke"}), ("xuất huyết thân não", {"prior_stroke"}), ("đứt mạch máu não", {"prior_stroke"}),
    ("tai biến mạch máu não và đã được chữa trị", {"prior_stroke"}), ("Đang chữa tiểu đường", {"diabetes"}), ("THA đã chữa 5 năm", {"hypertension"}), ("dang chua tri dtd", {"diabetes"}),
    ("ĐTĐ2, RLLM", {"diabetes", "high_cholesterol"}), ("RLLPM", {"high_cholesterol"}), ("Mỡ trong máu cao", {"high_cholesterol"}), ("Cholesterol cao", {"high_cholesterol"}),
    ("BĐMV", {"coronary_disease"}), ("Thiếu máu cục bộ cơ tim", {"coronary_disease"}), ("Suy vành", {"coronary_disease"}),
    ("nhân ghép thận được 7 tháng", {"kidney_disease"}), ("Suy giảm chức năng thận", {"kidney_disease"}), ("Lọc máu chu kỳ", {"kidney_disease"}),
    ("BPTNMT", {"copd"}), ("tắc nghẽn phổi mãn tính", {"copd"}), ("Tiền mắc ĐTĐ", {"prediabetes"}), ("ĐTĐ type 2 từ trước khi mang thai", {"diabetes"}),
    ("Nhồi máu cơ tim, đã đặt stent", {"heart_attack"}), ("bệnh tim, nhồi máu cơ tim cũ", {"heart_attack"}),
])
def test_words_people_really_write_are_read(text, found):
    assert told(text) == dict.fromkeys(found, history.YES)


@pytest.mark.parametrize("text, name", [
    ("Bệnh huyết áp", "hypertension"), ("Huyết áp, tiểu đường", "hypertension"), ("huyết áp không ổn định", "hypertension"), ("hay bị lên huyết áp", "hypertension"),
    ("tăng huyết áp áo choàng trắng", "hypertension"), ("Tiền tăng huyết áp", "hypertension"), ("đường huyết cao", "diabetes"), ("Tăng đường huyết", "diabetes"),
    ("đặt stent được 4 năm", "coronary_disease"), ("Bệnh tim", "coronary_disease"), ("bệnh lý tim mạch", "coronary_disease"), ("cầu cơ mạch vành", "coronary_disease"),
    ("bệnh thận", "kidney_disease"), ("viêm cầu thận", "kidney_disease"), ("Hội chứng thận hư", "kidney_disease"), ("STM", "kidney_disease"),
    ("liệt nửa người", "prior_stroke"), ("Yếu 1/2 người phải", "prior_stroke"), ("TIA 2021", "prior_stroke"), ("rối loạn nhịp tim", "atrial_fibrillation"), ("LNHT", "atrial_fibrillation"),
])
def test_half_said_words_ask_the_doctor(text, name):
    """Chữ thật hay gặp nhưng chưa nói đủ: không tính là có bệnh, mà cũng không im lặng bỏ qua."""
    assert told(text)[name] == history.DOUBT


@pytest.mark.parametrize("text", [
    "bệnh tiểu đường thai kì", "THA khi mang thai", "huyết áp thấp", "tụt huyết áp", "hạ đường huyết", "tim bẩm sinh", "bệnh tim bẩm sinh", "sỏi thận", "nang thận phải", "thận ứ nước độ 2",
    "đặt stent đường mật", "stent niệu quản", "phình động mạch não", "dị dạng mạch máu não", "viêm dây thần kinh số 7", "viêm thần kinh ngoại biên", "bệnh thần kinh", "suy nhược thần kinh",
    "xạ trị tia X", "hen phế quản mãn tính", "loạn nhịp thở", "thiếu máu", "suy dinh dưỡng", "Khám nội tim mạch", "Không có bệnh tim mạch", "rụng tóc vành khăn",
])
def test_words_that_only_look_alike_are_left_alone(text):
    assert told(text) == {}


def test_only_the_persons_own_history_columns_are_read():
    read = ["Tiền sử bệnh", "Tiền sử bệnh (nếu có)", "Các bệnh, tật (nếu có)", "BỆNH NỀN", "Chẩn đoán:", "Kết luận"]
    other = ["Tiền sử gia đình", "Tiền sử đột quỵ", "Tiền sử dị ứng", "Ghi chú", "Tiền sử hút thuốc"]
    assert all(map(history.is_history, read)) and not any(map(history.is_history, other))


def test_a_list_with_one_history_column_scores_like_a_list_with_a_column_per_disease(engine):
    free = pd.DataFrame([{**HEAD, "Tiền sử bệnh": "THA 5 năm, ĐTĐ type 2"}, {**HEAD, "Tiền sử bệnh": "Không"}, {**HEAD, "Tiền sử bệnh": "Theo dõi THA"}, {**HEAD, "Tiền sử bệnh": "TBMMN 2019"}])
    split = pd.DataFrame([{**HEAD, "Tăng huyết áp": "Có", "Đái tháo đường": "Có"}, *[{**HEAD, "Tăng huyết áp": "Không", "Đái tháo đường": "Không"}] * 3])
    result, same = batch.score_frame(engine, free, explain=False), batch.score_frame(engine, split, explain=False)
    assert list(result.table["risk_percent"]) == list(same.table["risk_percent"]) and result.table["risk_percent"][0] > result.table["risk_percent"][1]
    notes = list(result.table["note"])
    assert 'Tăng huyết áp: ghi là Có theo chữ "THA 5 năm" ở cột Tiền sử bệnh.' in notes[0] and 'theo chữ "ĐTĐ type 2"' in notes[0]
    assert 'Cột Tiền sử bệnh ghi "Theo dõi THA" nên chưa coi là Tăng huyết áp: nhờ bác sĩ xem lại.' in notes[2] and "THA" not in notes[1]
    assert list(result.table["prior_stroke"]) == [False, False, False, True] and batch.STROKE_NOTE in notes[3]
    line = next(text for text in result.notices if text.startswith("Đọc từ cột viết tự do"))
    assert "(Tiền sử bệnh): Tăng huyết áp (1 hồ sơ), Đái tháo đường (1 hồ sơ)." in line and "1 hồ sơ có chỗ viết chưa chắc" in line


def test_the_disease_column_wins_and_a_contradiction_is_said(engine):
    rows = [{**HEAD, "Tăng huyết áp": "Không", "Tiền sử bệnh": "THA"}, {**HEAD, "Tăng huyết áp": None, "Tiền sử bệnh": "THA"}, {**HEAD, "Tăng huyết áp": "Có", "Tiền sử bệnh": "Theo dõi THA"}]
    table = batch.score_frame(engine, pd.DataFrame(rows), explain=False).table
    assert list(table["hypertension"]) == [0, 1, 1]
    assert 'Cột Tiền sử bệnh ghi "THA" nhưng cột Tăng huyết áp ghi Không: nhờ bác sĩ xem lại.' in table["note"][0] and "xem lại" not in table["note"][2]


def test_measured_pressure_still_counts_when_the_history_is_unsure(engine):
    table = batch.score_frame(engine, pd.DataFrame([{**HEAD, "Tiền sử bệnh": "Theo dõi THA", "Huyết áp": "165/100"}]), explain=False).table
    assert table["hypertension"][0] == 1 and "165/100" in table["note"][0] and "chưa coi là" not in table["note"][0]


def test_the_person_page_quotes_the_file(admin):  # noqa: F811
    url = upload(admin, "/dot-kham/moi", as_csv(pd.DataFrame([{**HEAD, "Bệnh nền": "Rung nhĩ, THA"}])), name="Một cột bệnh nền").headers["location"].split("?")[0]
    page = admin.get(url).text
    assert "Mời trước" in page and "có rung nhĩ" in page
    person = admin.get("/nguoi/" + page.split('name="ids" value="')[1].split('"')[0]).text
    assert "ghi là Có theo chữ &#34;THA&#34; ở cột Bệnh nền" in person
