"""Đập phá có hạt giống cố định: giá trị oái oăm vào mọi địa chỉ, mọi ô, mọi lần gọi API, và tệp hỏng ngẫu nhiên.

Người dùng có thể gõ nhầm, tệp có thể hỏng, nhưng không thứ gì được thành trang báo lỗi của máy chủ (500).
"""

from __future__ import annotations

import html
import json
import random
import re
from collections import Counter, defaultdict

import pytest
from fastapi.testclient import TestClient
from test_web import csrf, person_ids, upload
from test_web_patient import admin, app  # noqa: F401

from stroke_advisor import batch
from stroke_advisor.schema import FEATURE_NAMES
from stroke_advisor.web import real_list

ODD = ["", " ", "0", "-1", "1", "3", "1e999", "nan", "inf", "9" * 25, "9" * 400, "\x00", "a\x00b", "\U0001F600" * 30, "a" * 21_000, "<script>alert(1)</script>", "' OR 1=1 --",
       "2026-02-30", "31/02/2026", "2026-12-27", "0000-00-00", "9999-12-31", "12:99", "²", "½", "٣", "1_000", "1,5", "1.234,5", "true", "None", "[]", "{}", "%", "\\", "..",
       "../../etc/passwd", "=1+1", "Có", "Không", "120/80", "999/1", "//evil.com", "\r\nX: 1", "\u202e", "\ufeff", "&", "-0", "0x10"]
CODES = ["0", "-1", "9" * 25, "9223372036854775808", "abc", "²", "1.5", "%00"]
# Đăng xuất hay khoá tài khoản thì các lượt sau không thử được gì; xoá thì hết dữ liệu để thử.
LEFT_OUT = ("/dang-nhap", "/dang-xuat", "/mat-khau", "/khoa", "/dat-lai", "/xoa", "/het-han")


def shape(url: str) -> str:
    return re.sub(r"/\d+", "/{id}", re.sub(r"/toi/[\w-]+", "/toi/{token}", url.split("?")[0]))


@pytest.mark.parametrize("seed", [1, 2])
def test_no_page_and_no_form_breaks_on_odd_values(admin, app, seed):  # noqa: F811
    rng, answers = random.Random(seed), Counter()
    campaign = upload(admin, "/dot-kham/moi", real_list.workbook_bytes(), "a.xlsx", name="Thử").headers["location"].rsplit("/", 1)[1]
    people = person_ids(admin.get(f"/dot-kham/{campaign}").text)
    tokens = [re.search(r"/toi/([\w-]+)", admin.post(f"/nguoi/{person}/trang-rieng", data={"csrf": csrf(admin)}).text).group(1) for person in people[:3]]
    fields = defaultdict(set)                                                    # tên ô lấy từ biểu mẫu thật trên trang
    for page in (f"/dot-kham/{campaign}", f"/dot-kham/{campaign}/quyen", f"/nguoi/{people[0]}", f"/nguoi/{people[0]}/sua", f"/kham/{people[0]}", "/dot-kham/moi", "/hoi-tham",
                 "/cham-nhanh", "/tai-khoan", "/quan-tri/nguoi-dung", "/quan-tri/du-lieu", "/quan-tri/duyet", f"/toi/{tokens[0]}"):
        for tag, body in re.findall(r"<form([^>]*)>(.*?)</form>", admin.get(page).text, flags=re.S):
            action = html.unescape((re.findall(r'action="([^"]*)"', tag) or [page])[0])
            fields[shape(action)] |= set(re.findall(r'name="([^"]+)"', body))
    real = {"campaign_id": [campaign], "person_id": people, "token": tokens}
    routes = [route for route in app.routes if hasattr(route, "dependant") and not route.path.startswith("/api/") and not route.path.endswith(LEFT_OUT)]
    assert len(routes) > 40 and len(fields) > 12
    for _ in range(450):
        route = rng.choice(routes)
        url = re.sub(r"\{(\w+)[^}]*\}", lambda part: rng.choice(real[part[1]] if part[1] in real and rng.random() < 0.85 else CODES), route.path)
        names = {item.alias for item in route.dependant.body_params} | fields[shape(url)]
        data = {name: rng.choice(ODD) for name in sorted(names) if rng.random() < 0.7} | {"csrf": csrf(admin)}
        if "POST" in route.methods:
            answer = admin.post(url, data=data, files={"file": ("a.csv", rng.choice([b"", b"PK\x03\x04", b"Tuoi\n45"]))} if "file" in names else None, follow_redirects=False)
        else:
            answer = admin.get(url, params={item.alias: rng.choice(ODD) for item in route.dependant.query_params if rng.random() < 0.6}, follow_redirects=False)
        assert answer.status_code < 500 or route.path == "/cham-nhanh/anh", (route.path, data)          # chưa có khoá đọc ảnh thì trang đó trả 503
        answers[answer.status_code] += 1
    assert answers[200] > 100 and answers[400] > 20 and answers[404] > 5, answers


def test_the_api_answers_any_json(admin, app):  # noqa: F811
    key = re.search(r'id="new-key">([^<]+)<', admin.post("/tai-khoan/khoa-api", data={"csrf": csrf(admin), "label": "Thử"}).text).group(1)
    api, rng, answers = TestClient(app, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}), random.Random(3), Counter()
    odd = [None, True, 0, -1, 45, 1e308, 10**30, float("inf"), float("nan"), [], {}, [1], {"a": 1}, *ODD]
    for _ in range(300):
        one = {"age": 60, "gender": "Nam"} | {rng.choice([*FEATURE_NAMES, "Tuổi", "Huyết áp", "lạ"]): rng.choice(odd) for _ in range(rng.randint(0, 4))}
        body = rng.choice([{"profiles": [one]}, {"profiles": [one] * 3}, {"profiles": [one], "environment": rng.choice(odd)}, {"profiles": rng.choice(odd)}, one, rng.choice(odd)])
        answer = api.post("/api/v1/score", content=json.dumps(body).encode())
        assert answer.status_code < 500, body
        json.loads(answer.text, parse_constant=lambda word: pytest.fail(f"{word} trong câu trả lời: {body}"))
        answers[answer.status_code] += 1
    for body in (b"", b"{", b"\xff", b"[" * 50_000):
        assert api.post("/api/v1/score", content=body).status_code in (400, 422)
    assert answers[200] > 60 and answers[422] > 60, answers


def test_a_randomly_damaged_file_is_read_or_refused_with_a_sentence():
    rng, answers = random.Random(5), Counter()
    whole = "Họ tên;Năm sinh;Giới tính;HA;Tiền sử bệnh\nLan;1975;Nữ;152/95;THA 5 năm\nBình;1968;Nam;128/78;TBMMN\n".encode("utf-8-sig")
    scraps = [b'"', b"\r", b"\n", b";", b",", b"\t", b"\x00", b"\x1a", b"\\", b"\xef\xbb\xbf", "Tuổi".encode(), b"1e999", b"\x0c", b"\x85"]
    for _ in range(1500):
        data = bytearray(whole)
        for _ in range(rng.randint(1, 12)):
            at = rng.randrange(len(data) + 1)
            data[at:at + rng.choice([0, 0, 1, 9])] = rng.choice([*scraps, bytes([rng.randrange(256)])])
        try:
            batch.read_table(bytes(data), rng.choice(["a.csv", "a.txt", "a", "a.tsv"]))
            answers["đọc được"] += 1
        except batch.BatchError as error:
            assert str(error).endswith(".") or "Chi tiết" in str(error)
            answers["từ chối"] += 1
    assert answers["đọc được"] > 500 and answers["từ chối"] > 20, answers
