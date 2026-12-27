"""Nhân viên dùng ứng dụng trên điện thoại: thực đơn ngắn, bảng không phải kéo ngang, không trang nào tràn khỏi màn hình."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
import pytest
from test_access import new_list
from test_web import person_ids
from test_web_patient import admin, app  # noqa: F401

from stroke_advisor.web import tables

CSS = Path(tables.__file__).parent / "static" / "app.css"


class Tables(HTMLParser):
    """Đọc các bảng của một trang: kiểu bảng, tên cột, và từng dòng gồm (nhãn cột, chữ, có gộp cột không)."""

    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=True)
        self.found: list[dict] = []
        self.cell: list[str] | None = None
        self.hidden = 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            self.found.append({"class": (attrs.get("class") or "").split(), "names": [], "rows": []})
        elif tag == "tr" and self.found:
            self.found[-1]["rows"].append([])
        elif tag in ("th", "td") and self.found and self.found[-1]["rows"]:
            self.cell = [tag, attrs.get("data-label"), "", "colspan" in attrs]
        elif self.cell and tag == "span" and "sr-only" in (attrs.get("class") or ""):
            self.hidden = 1

    def handle_data(self, text):
        if self.cell and not self.hidden:
            self.cell[2] += text

    def handle_endtag(self, tag):
        if tag == "span":
            self.hidden = 0
        elif tag in ("th", "td") and self.cell:
            kind, label, text, merged = self.cell
            text, self.cell = " ".join(text.split()), None
            (self.found[-1]["names"] if kind == "th" else self.found[-1]["rows"][-1]).append(text if kind == "th" else (label, text, merged))


@pytest.fixture()
def pages(admin) -> dict[str, str]:  # noqa: F811
    """Mọi trang có bảng mà nhân viên mở được, sau khi đã có một đợt khám."""
    url = new_list(admin)
    person = person_ids(admin.get(url).text)[0]
    paths = ["/tong-quan", "/dot-kham/moi", url, f"{url}/phan-tich", f"{url}/kham", f"/nguoi/{person}", f"/kham/{person}", "/kham", "/hoi-tham",
             "/cham-nhanh", "/tai-khoan", "/quan-tri/nguoi-dung", "/quan-tri/nhat-ky", "/quan-tri/du-lieu", "/quan-tri/duyet", "/tieu-chi", "/tai-lieu-api"]
    return {path: admin.get(path).text for path in paths}


def test_every_wide_table_tells_the_column_in_each_cell(pages):
    seen = 0
    for path, html in pages.items():
        for table in Tables(html).found:
            own = [name for name in table["class"] if name.startswith("table--")]
            if table["class"][:1] != ["table"] or not set(own) <= {"table--cards", "table--goal", "table--short", "table--log", "table--text"}:
                continue                                                                      # bảng có kiểu riêng trên điện thoại
            if len(table["names"]) >= tables.COLUMNS:
                assert "table--cards" in table["class"], f"{path}: bảng {table['names']} phải kéo ngang trên điện thoại"
            if "table--cards" not in table["class"]:
                continue
            for row in filter(None, table["rows"]):
                if not any(merged for *_, merged in row):
                    assert [label or "" for label, *_ in row] == table["names"][:len(row)], f"{path}: {row}"
                    seen += 1
    assert seen > 40


def test_labels_survive_quotes_hidden_headers_and_merged_rows():
    head = '<tr><th>Tên</th><th class="col-num">Số "suất"</th><th>A &amp; B</th><th><span class="sr-only">Mở</span></th></tr>'
    html = f'<p>x</p><table class="table"><thead>{head}</thead><tbody><tr class="a"><td>An</td><td class="col-num">3</td><td>4</td><td><a>Mở</a></td></tr>' \
           '<tr><td colspan="4">Ghi chú</td></tr></tbody></table>'
    out = str(tables.label_cells(html))
    assert out.startswith('<p>x</p><table class="table table--cards">')
    assert '<td data-label="Tên">An</td><td data-label="Số &#34;suất&#34;" class="col-num">3</td><td data-label="A &amp; B">4</td><td><a>Mở</a></td>' in out
    assert '<tr><td colspan="4">Ghi chú</td></tr>' in out and head in out
    narrow = '<table class="table"><thead><tr><th>A</th><th>B</th><th>C</th></tr></thead><tbody><tr><td>1</td></tr></tbody></table>'
    assert str(tables.label_cells(narrow)) == narrow                                          # ba cột: vẫn là bảng
    assert 'data-label="B"' in tables.label_cells(narrow.replace('"table"', '"table table--text"').replace("<td>1</td>", "<td>1</td><td>2</td>"))
    other = narrow.replace('"table"', '"table table--people"')
    assert str(tables.label_cells(other)) == other


def test_the_phone_menu_keeps_three_items_in_front(pages):
    for path, html in pages.items():
        nav = re.search(r'<nav class="mainnav".*?</nav>', html, re.S)[0]
        front, rest = nav.split('<span class="mainnav__rest" id="muc-khac">')
        assert re.findall(r'href="([^"]+)"', front) == ["/tong-quan", "/kham", "/hoi-tham"]
        assert re.findall(r'href="([^"]+)"', rest) == ["/dot-kham/moi", "/cham-nhanh", "/tieu-chi", "/co-che", "/quan-tri/nguoi-dung", "/tai-khoan"]
        button = re.search(r"<button[^>]*data-menu>[^<]+</button>", html)[0]
        assert 'aria-expanded="false" aria-controls="muc-khac"' in button and html.index(button) < html.index(nav)
        assert ("is-here" in button) == ('aria-current="page"' in rest) and nav.count('aria-current="page"') == 1, path


def test_the_five_steps_name_only_the_one_being_done(pages):
    """Điện thoại xếp năm bước trên một hàng: đúng một bước được hiện tên, các bước khác vẫn đọc được bằng trình đọc màn hình."""
    strips = {path: re.search(r'<nav class="flow".*?</nav>', html, re.S) for path, html in pages.items()}
    shown = {path: strip[0] for path, strip in strips.items() if strip}
    assert len(shown) == 3 and "/dot-kham/moi" in shown
    for path, strip in shown.items():
        assert strip.count("is-last") == 1 and strip.count('class="flow__t"') == 5, path
        assert strip.count('aria-current="step"') == (2 if path == "/dot-kham/moi" else 1), path


def test_without_javascript_nothing_in_the_menu_is_hidden():
    css = CSS.read_text(encoding="utf-8")
    query = re.search(r"@media \(max-width: 860px\) and \(scripting: enabled\) \{\n(.*?)\n\}", css, re.S)[1]
    assert ".topbar:not(.is-open) :is(.mainnav__rest, .who) { display: none; }" in query
    assert "mainnav__rest" not in css.replace(query, "").replace(".mainnav__rest { display: contents; }", "")


def test_a_hidden_header_cannot_push_the_page_sideways():
    """Chữ chỉ dành cho trình đọc màn hình nằm ở cột cuối: khung bảng phải là gốc toạ độ của nó, nếu không cả trang rộng ra theo."""
    css = CSS.read_text(encoding="utf-8")
    assert re.search(r"\.sr-only \{ position: absolute;", css) and re.search(r"\.table-wrap \{ position: relative; overflow-x: auto;", css)


def test_big_numbers_carry_the_thousands_dot(admin):  # noqa: F811
    rows = [{"Mã": f"N{i}", "Tuổi": 30 + i % 50, "Giới tính": "Nam" if i % 2 else "Nữ", "Hút thuốc": "Có" if i % 3 else "Không"} for i in range(1200)]
    url = new_list(admin, "Danh sách dài", pd.DataFrame(rows).to_dict("records"), so_suat="1100")
    for path in ("/tong-quan", "/kham", url, f"{url}/phan-tich"):
        page = admin.get(path).text.split("<main", 1)[1].split("<footer", 1)[0]
        text = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"<option.*?</option>", "", page, flags=re.S)).split())
        assert "1.100" in text and not (found := re.findall(r".{0,30}(?<![\w/.#:])1[012]\d\d(?![\d.]).{0,30}", text)), (path, found)
