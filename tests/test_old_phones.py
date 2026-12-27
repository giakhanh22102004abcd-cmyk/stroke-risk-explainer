"""Điện thoại cũ vẫn xem được 3D: iPhone 6s, 7 dừng ở iOS 15, WebView cũ. Ở đó không có DecompressionStream, structuredClone, at(), svh."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from stroke_advisor.demo_page import MECHANISM_DIR

PAGE_DIR = MECHANISM_DIR.parent / "page"
OURS = [*(MECHANISM_DIR / f"{name}.js" for name in ("vessel", "mechanism", "player", "take", "review")), *PAGE_DIR.glob("*.js"), MECHANISM_DIR.parent / "app.js"]
# Mở lưới giải phẫu hai lần, một lần bằng máy nén có sẵn, một lần bằng inflate() của dự án, rồi so từng byte.
RUN = r"""global.window = global; const {readFileSync} = require('fs'), {createHash} = require('crypto'), [dir] = process.argv.slice(1);
const native = global.DecompressionStream; for (const f of ['vessel.js', 'anatomy.js', 'body.js']) (0, eval)(readFileSync(dir + '/' + f, 'utf8'));
const print = it => { const h = createHash('sha256'); let n = 0; for (const g of Object.values(it.groups)) for (const a of [g.position, g.index, ...Object.values(g.fields || {})]) { h.update(Buffer.from(a.buffer, a.byteOffset, a.byteLength)); n += a.byteLength; } return [h.digest('hex'), n, JSON.stringify([it.lines, it.stop]).length]; };
(async () => { const out = []; for (const pack of [STROKE_ANATOMY, STROKE_BODY]) { global.DecompressionStream = native; const a = print(await StrokeMechanismParts.unpack(pack)); global.DecompressionStream = undefined; global.structuredClone = undefined; const b = print(await StrokeMechanismParts.unpack(pack)); out.push(a.join() === b.join() && a[1] > 1e6); }
process.stdout.write(JSON.stringify(out)); })();"""


@pytest.mark.skipif(shutil.which("node") is None, reason="cần Node.js")
def test_the_anatomy_opens_the_same_without_the_new_browser_feature():
    done = subprocess.run(["node", "-e", RUN, str(MECHANISM_DIR)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0 and done.stdout == "[true,true]", done.stdout + done.stderr[-2000:]


@pytest.mark.parametrize("path", OURS, ids=lambda path: path.name)
def test_no_call_an_old_phone_does_not_know(path):
    """Chỉ một chỗ được nhắc DecompressionStream, và ở đó có đường khác. Tìm lùi trong biểu thức chính quy làm hỏng cả tệp trên Safari trước 16.4."""
    code = path.read_text(encoding="utf-8")
    for new in ("structuredClone", ".at(", "(?<=", "(?<!", ".replaceAll(", ".findLast(", "Object.groupBy", "Object.hasOwn", ".toSorted(", "OffscreenCanvas", "static {"):
        assert new not in code, new
    uses = re.findall(r".{0,24}DecompressionStream.{0,3}", code)
    assert not uses or path.name == "vessel.js" and "root.DecompressionStream ? new Uint8Array(" in code and ": inflate(zipped)" in code
    assert not re.search(r"(?<!\.)\broundRect\(", code)


def test_the_stage_has_a_height_where_svh_is_unknown():
    css = (MECHANISM_DIR / "mechanism.css").read_text(encoding="utf-8")
    backup = css[css.index("@supports not (height: 1svh)"):].split("\n", 1)[0]
    assert "--m-tall:" in backup and ".m3__stage { height:" in backup and "svh" not in backup.split("{", 1)[1].split("/*")[0]
    assert css.index(".m3__stage { position: relative;") < css.index("@supports not (height: 1svh)") < css.index(".m3__stage { height: var(--m-tall); }")
