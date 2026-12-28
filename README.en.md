[![Stroke Risk Explainer · Đặng Gia Khánh](docs/images/portfolio-cover.jpg)](https://giakhanh22102004abcd-cmyk.github.io/#du-an-health)

[Tiếng Việt](README.md)

# Few screening slots: who should be invited first?

<!-- ket-qua:bat-dau -->
**With 50 slots for 1,000 people, this software finds 33 of every 100 people who have had a stroke. Inviting the oldest first finds 17.**
<!-- ket-qua:ket-thuc -->

![A hundred small figures for each way of choosing. Ranking by the software finds the most people who have had a stroke, then counting risk factors, then inviting the oldest first](reports/figures/24_hundred_people_en.svg)

> **Research software, not a doctor.** The model learned from adults in the United States. It does not diagnose, and it does not predict who will have a stroke.

## Patients watch their own illness on a 3D body

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/anh/18_phim_3d.jpg">
  <img src="docs/anh/18_phim_3d.webp" width="100%" alt="Short film. The heart pumps against high pressure; inside the neck artery wall, bad cholesterol slips in and white cells swallow it; plaque grows, a cross-section beside it shows the channel narrowing, then the plaque tears; close up, platelets stick to the tear and fibrin weaves a clot; a piece drifts up and blocks a brain artery; brain cells without blood fall silent, then die; the brain cut open shows how deep the damage goes; the right side of the mouth droops and the right arm falls. It ends on the same neck artery years later: left untreated on one side, blood pressure lowered on the other.">
</picture>

A nurse enters a record and sends a private link. Patients see how their own conditions lead to a stroke, then pick one thing to do this week. Someone who already had one sees the old scar first. The app speaks Vietnamese.

## No phone? There is a sheet to take home

![Three A4 sheets printed for three patients, in Vietnamese: 3D pictures of their own body, the road from the illness to the brain, how to stop it, what to start with, and when to call an ambulance. On the right, a wall poster: the four signs that mean call 115, and what to do while waiting](docs/anh/19_to_mang_ve.jpg)

One A4 page for each person: 3D pictures of their own body, what to start with, and when to call 115, Vietnam's ambulance number. One click prints the whole invited list. There is a [wall poster](docs/ap-phich-goi-115.pdf) too. The employer gets [one page, with no names](docs/anh/41_trang_gui_cong_ty.jpg).

## Four strokes people often wait on

![Four scenes, labelled in Vietnamese. Top left: the mouth drooped and the arm fell, then it all passed within minutes. Top right: someone asleep at night while a brain artery is blocked and the starved area spreads. Bottom left: the person leans to one side, yet the mouth is straight and both arms still lift. Bottom right: a sudden, violent headache, with blood spreading around the brain](docs/anh/38_ba_ca_de_bo_qua.jpg)

A droop that goes away by itself, weakness found on waking, a sudden loss of balance, a sudden violent headache: each has its own short film and its own sources. All four mean call 115 now. Even hours late, some can still be treated.

## What is checked, and what is not

<!-- da-kiem:bat-dau -->
| | |
| --- | --- |
| **Checked** | Tested on 83,382 working adults surveyed in 2025, a year the model never saw |
| **Checked** | Still ahead of inviting by age on a second survey, done in person, and among Asian Americans: 56 against 25 of every 100, with 10% invited |
| **Checked** | 41,306 people with no stroke, followed for up to 20 years: at the same age, those ranked in the upper half died of stroke 1.7 times as often; across all ages, inviting the oldest first still finds more of them |
| **Checked** | Every published number is worked out again on each change to the code |
| **Checked** | The 3D scenes draw in Chrome, Firefox and Safari's engine |
| **Not yet** | Nothing has been measured on people in Vietnam |
| **Not yet** | No doctor has reviewed the medical text |
<!-- da-kiem:ket-thuc -->

## Try it, nothing to install

1. [Download the project](https://github.com/giakhanh22102004abcd-cmyk/stroke-risk-explainer/archive/refs/heads/main.zip) (29 MB) and unzip it.
2. Open `docs/index.html`. The model runs in your browser and sends nothing anywhere.

The full app, for a clinic, needs Python 3.10 to 3.13. On Windows, double-click `mo-ung-dung.cmd`. Elsewhere:

```bash
pip install -e ".[web]"
stroke-advisor app --demo
```

## Read more, in Vietnamese

[Results](reports/goal_report.md) · [Data](docs/01_du_lieu_va_dac_trung.md) · [Training and testing](docs/02_huan_luyen_va_kiem_dinh.md) · [The app](docs/03_web_va_quy_trinh.md) · [Medical sources](docs/04_tai_lieu_tham_khao.md) · [Licences](docs/3d/GIAY-PHEP.md)

---

**[Đặng Gia Khánh](https://giakhanh22102004abcd-cmyk.github.io/)** · Version 2.63
