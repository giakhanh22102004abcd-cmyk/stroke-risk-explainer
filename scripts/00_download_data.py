"""Tải dữ liệu gốc cho bản 2.0: CDC SMART BRFSS (cá nhân) + EPA AQS (môi trường).

    python scripts/00_download_data.py

Nguồn đều là cơ quan liên bang Hoa Kỳ, dữ liệu công khai, không cần tài khoản:
  - CDC SMART BRFSS: khảo sát sức khỏe theo vùng đô thị (MMSA), năm lẻ có câu hỏi huyết áp + cholesterol.
  - EPA AQS AirData: nồng độ trung bình năm theo trạm đo và chỉ số AQI theo vùng đô thị (CBSA).
Tệp đã có thì bỏ qua; mỗi tệp ghi kích thước và SHA-256 vào data/raw/MANIFEST.json để truy vết.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

BRFSS_YEARS = (2019, 2021, 2023, 2025)
EPA_YEARS = tuple(range(2016, 2025))

FILES: list[tuple[str, str]] = []
for y in BRFSS_YEARS:
    FILES.append((f"brfss/MMSA{y}_XPT.zip", f"https://www.cdc.gov/brfss/annual_data/{y}/files/MMSA{y}_XPT.zip"))
for y in EPA_YEARS:
    FILES.append((f"epa/annual_conc_by_monitor_{y}.zip", f"https://aqs.epa.gov/aqsweb/airdata/annual_conc_by_monitor_{y}.zip"))
    FILES.append((f"epa/annual_aqi_by_cbsa_{y}.zip", f"https://aqs.epa.gov/aqsweb/airdata/annual_aqi_by_cbsa_{y}.zip"))

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url: str, dest: Path) -> None:
    """Tải một tệp. Ưu tiên `curl` có sẵn trên hệ điều hành (Windows 10+, macOS, Linux) với tên client
    mặc định của nó; nếu máy không có curl thì dùng urllib của Python. Không giả danh trình duyệt."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    curl = shutil.which("curl")
    if curl:
        subprocess.run([curl, "-fsSL", "--retry", "3", "--max-time", "900", "-o", str(tmp), url], check=True)
    else:
        with urllib.request.urlopen(url, timeout=120) as r, tmp.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    head = tmp.open("rb").read(8)
    if dest.suffix == ".zip" and not head.startswith(b"PK"):
        tmp.unlink()
        raise RuntimeError(f"{url} không trả về tệp zip (có thể đường dẫn đã đổi)")
    tmp.replace(dest)


def main() -> int:
    manifest: dict[str, dict] = {}
    failed = []
    for rel, url in FILES:
        dest = RAW / rel
        try:
            if not dest.exists():
                print(f"[tải] {url}", flush=True)
                fetch(url, dest)
            manifest[rel] = {"url": url, "bytes": dest.stat().st_size, "sha256": sha256(dest)}
            print(f"[ok ] {rel}  {dest.stat().st_size / 1e6:.1f} MB", flush=True)
        except Exception as exc:  # noqa: BLE001 - báo hết lỗi rồi mới thoát
            failed.append(rel)
            print(f"[LỖI] {rel}: {exc}", flush=True)
    (RAW / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if failed:
        print("Chưa tải được:", ", ".join(failed))
        return 1
    print(f"Xong {len(manifest)} tệp → {RAW}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
