"""Áp phích treo tường: một tờ A4, bốn dấu hiệu gọi 115 với hình 3D. Người lướt qua đọc rồi làm theo, nên không được có câu nào mà phiếu duyệt
của bác sĩ chưa hỏi, và không có hồ sơ của ai."""
import hashlib
import json
import re
import shutil
import subprocess

import pytest

from stroke_advisor import config, mechanism
from stroke_advisor.demo_page import MECHANISM_DIR

CODE, STYLE, SCENE = ((MECHANISM_DIR / name).read_text(encoding="utf-8") for name in ("take.js", "take.css", "mechanism.js"))
SHEET = CODE[CODE.index("async function wall("):CODE.index("// Ảnh dọc để gửi người nhà")]


@pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js để chạy phần 3D")
def test_one_picture_for_each_sign_and_one_for_the_headache():
    done = subprocess.run(["node", "-e", "global.window = global; global.document = {}; require('vm').runInThisContext(require('fs').readFileSync(process.argv[1], 'utf8')); console.log(JSON.stringify(StrokeTake.WALL))",
                           str(MECHANISM_DIR / "take.js")], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-1500:]
    shots = json.loads(done.stdout)
    assert len(shots) == len(mechanism.SIGNS) + 1 and shots[-1][:2] == ["mau-quanh-nao", "headache"]
    for scene, disease, at, (left, top, part) in shots:
        assert f"{{key: '{scene}'" in SCENE and disease in {**mechanism.STORIES, **mechanism.EXTRAS} and at >= 0
        assert min(left, top) >= 0 and .5 < part and left + part <= 1 and top + part <= 1.0001, scene          # phần lấy lại gần vẫn nằm trong khung


def test_the_poster_only_repeats_what_the_page_already_says():
    page = mechanism.signs_html()
    for selector, needed in ((".signs li", 'class="signs"'), (".signs__more b", f"signs__more\"><b>{mechanism.WORST}</b>"), (".signs__go span", '<p class="signs__go">'), (".signs__go ~ .signs__gone b", "<b>Tự hết rồi cũng phải đi ngay.</b>"), (".wait ul", '<div class="wait"><h3>')):
        assert f"querySelector('{selector}')" in SHEET or f"querySelectorAll('{selector}')" in SHEET, selector
        assert needed in page, selector
    own = [text.strip() for text in re.findall(r">([^<>${}`]+)<", SHEET) if re.search(r"[a-zà-ỹ]{2}", text)]          # chữ gõ thẳng trong tờ áp phích
    assert own == ["Gọi 115 ngay", "khi đột ngột có một trong bốn dấu hiệu này", "Hình 3D là hình minh hoạ. Nhờ bác sĩ nơi bạn đọc lại trước khi treo."] and len(mechanism.SIGNS) == 4


def test_the_ready_made_pdf_was_drawn_from_todays_words():
    """Tệp PDF vẽ sẵn mang dấu của đúng những câu nó in. Đổi một câu mà quên vẽ lại thì tờ treo trên tường nói khác trang của bệnh nhân."""
    words = [*(f"{name}|{how}" for name, how, *_ in mechanism.SIGNS), mechanism.WORST, *(line for _, line in mechanism.WAITING)]
    made = (config.PROJECT_ROOT / "docs" / "ap-phich-goi-115.pdf").read_bytes()
    assert made.startswith(b"%PDF-1.4") and b"/MediaBox[0 0 595.28 841.89]" in made and b"/Count 1>>" in made and len(made) < 1_500_000
    assert re.search(rb"/Keywords\((\w{8})\)", made).group(1).decode() == hashlib.sha256("\n".join(words).encode()).hexdigest()[:8]
    for page in ("README.md", "README.en.md", "docs/03_web_va_quy_trinh.md"):
        assert "ap-phich-goi-115.pdf)" in (config.PROJECT_ROOT / page).read_text(encoding="utf-8"), page


def test_it_stays_on_one_page_and_only_pages_of_nobody_offer_it():
    assert "paper.offsetHeight > TALLEST" in SHEET and ".wall.is-snug" in STYLE and ".wall.is-tight" in STYLE
    assert 'href="#ap-phich"' in mechanism.section_html("/3d/", lobby=True) and "ap-phich" not in mechanism.section_html("/3d/", [("smoking", 1.0)])
    assert (config.PROJECT_ROOT / "docs" / "index.html").read_text(encoding="utf-8").count('href="#ap-phich"') == 1
