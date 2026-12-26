"""Dựng lưới giải phẫu của phần 3D "Bệnh này dẫn tới đột quỵ thế nào" từ bộ Z-Anatomy.

Hai tệp trong web/static/mechanism: anatomy.js (não, sọ, tim và các động mạch lên não) và body.js (phổi, gan, tụy, thận, tuyến
thượng thận, mạch lớn trong bụng, đường thần kinh vận động tới bàn tay và khoé miệng, và lớp da từ đầu tới hông, có cả hai tay).

Không cần chạy để dùng dự án: tệp kết quả đã có sẵn trong repo. Script này để ai cũng xem được lưới từ đâu ra và đã bị sửa
những gì, và để dựng lại khi muốn thêm bộ phận.

    git clone --depth 1 https://github.com/LluisV/Z-Anatomy
    pip install "bpy==4.2.0" scipy trimesh embreex fast-simplification meshoptimizer pymeshlab     # Python 3.11
    python scripts/09_anatomy.py Z-Anatomy/Resources/Models/FBX            # cả hai tệp
    python scripts/09_anatomy.py Z-Anatomy/Resources/Models/FBX body       # chỉ body.js

Nguồn: Z-Anatomy (CC BY-SA 4.0), dựng trên BodyParts3D của The Database Center for Life Science (CC BY-SA 2.1 JP). Tệp sinh ra
mang cùng giấy phép CC BY-SA 4.0; xem web/static/mechanism/GIAY-PHEP.md.

Các bước: chọn bộ phận -> hàn đỉnh trùng -> giảm số tam giác -> tính thêm cho mỗi đỉnh những thứ hình 3D cần:
  * bóng tiếp xúc (phần bầu trời bị che, rọi tia), để rãnh não và khe tim sẫm lại như thật;
  * khoảng cách theo dòng máu từ tim, để nhịp máu chạy đúng chiều và để biết đoạn nào nằm sau chỗ tắc;
  * vùng vỏ não do động mạch não giữa trái nuôi, và phần nào hỏng trước khi mạch đó tắc.
Đường tâm và bán kính của trục động mạch cảnh trái được đo từ chính lưới, để mở lòng mạch đúng chỗ và đúng cỡ.

Hai chỗ lưới gốc lệch so với người thật và được chỉnh lại:
  * động mạch cảnh chung (đường kính 8,4 mm) và cảnh ngoài (5,8 mm, to hơn cả cảnh trong) quá lớn; thu về cỡ đo bằng siêu âm;
  * lớp da gồm nhiều mảnh rời, hở ở nách; dựng lại thành một mặt liền, chỉ lưu nửa trái vì hai nửa là ảnh gương của nhau.
Bộ dữ liệu không có bó vỏ gai trong não. Khúc đó nối qua những mốc đo trên lưới: hồi trước trung tâm, khe giữa đồi thị và nhân đậu
(bao trong), cuống não, tháp hành não, chỗ bắt chéo; từ tuỷ sống trở đi là đường giữa của chính bó vỏ gai bên và các dây thần kinh.
"""
from __future__ import annotations

import base64
import gzip
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parents[1] / "src/stroke_advisor/web/static/mechanism"
FILES = {"cardio": "CardioVascular41.fbx", "nervous": "NervousSystem100.fbx", "skeletal": "SkeletalSystem100.fbx"}
BODY_FILES = {"cardio": FILES["cardio"], "regions": "Regions of human body100.fbx", "visceral": "VisceralSystem100.fbx", "nervous": FILES["nervous"]}
STARTED = time.time()

# --- Chọn và đặt tên --------------------------------------------------------------------------------------------------
# tên trong bộ dữ liệu (bỏ .l/.r) -> (tên tiếng Việt, số tam giác tối đa mỗi bên)
ARTERIES = {
    "Ascending aorta": ("Động mạch chủ lên", 900), "Aortic arch": ("Cung động mạch chủ", 900), "Thoracic aorta": ("Động mạch chủ ngực", 500),
    "Brachiocephalic trunk": ("Thân cánh tay đầu", 400),
    "Left common carotid artery": ("Động mạch cảnh chung trái", 900), "Right common carotid artery": ("Động mạch cảnh chung phải", 900),
    "Left subclavian artery": ("Động mạch dưới đòn trái", 600), "Right subclavian artery": ("Động mạch dưới đòn phải", 600),
    "Vertebral artery": ("Động mạch đốt sống", 1500), "Basilar artery": ("Động mạch nền", 600),
    "Internal carotid artery": ("Động mạch cảnh trong", 1180), "External carotid artery": ("Động mạch cảnh ngoài", 700),
    "Middle cerebral artery (M1-segment)": ("Động mạch não giữa, đoạn M1", 700),
    "Insular branches of middle cerebral artery (M2)": ("Động mạch não giữa, đoạn M2", 800),
    "Middle cerebral artery (M3-segment)": ("Động mạch não giữa, đoạn M3", 1534),
    "Anterior temporal branch": ("Nhánh thái dương trước", 1000), "Posterior temporal branch": ("Nhánh thái dương sau", 700),
    "Temporal branches of middle cerebral artery": ("Các nhánh thái dương", 800), "Temporo-occipital branch": ("Nhánh thái dương chẩm", 1100),
    "Branch to angular gyrus": ("Nhánh tới hồi góc", 240), "Artery of precentral sulcus": ("Động mạch rãnh trước trung tâm", 1300),
    "Artery of central sulcus": ("Động mạch rãnh trung tâm", 900), "Postcentral arterial branch": ("Động mạch rãnh sau trung tâm", 900),
    "Parietal branches of middle cerebral artery": ("Các nhánh đỉnh", 800), "Posterior parietal artery": ("Động mạch đỉnh sau", 1200),
    "Prefrontal artery": ("Động mạch trước trán", 1000), "Lateral frontobasal artery": ("Động mạch trán nền ngoài", 800),
    "Proximal lateral striate branches": ("Các động mạch đậu vân", 1100), "Distal lateral striate branches": ("Các động mạch đậu vân", 1200),
    "Anterior cerebral artery": ("Động mạch não trước", 354), "Callosomarginal artery": ("Động mạch viền thể chai", 1500),
    "Pericallosal artery": ("Động mạch quanh thể chai", 2200), "Orbitofrontal branches of anterior cerebral artery": ("Các nhánh trán ổ mắt", 600),
    "Anterior communicating artery": ("Động mạch thông trước", 100), "Posterior communicating artery": ("Động mạch thông sau", 354),
    "Posterior cerebral artery": ("Động mạch não sau", 2600), "Medial occipital artery": ("Động mạch chẩm trong", 700),
    "Lateral occipital artery": ("Động mạch chẩm ngoài", 600), "Parieto-occipital artery": ("Động mạch đỉnh chẩm", 900),
    "Superior cerebellar artery": ("Động mạch tiểu não trên", 1200), "Anterior inferior cerebellar artery": ("Động mạch tiểu não trước dưới", 600),
    "Posterior inferior cerebellar artery": ("Động mạch tiểu não sau dưới", 1700),
    "Ophthalmic artery": ("Động mạch mắt", 300), "Facial artery": ("Động mạch mặt", 500), "Angular artery": ("Động mạch góc", 500),
    "Superficial temporal artery": ("Động mạch thái dương nông", 1500), "Frontal branch of superficial temporal artery": ("Nhánh trán của động mạch thái dương nông", 500),
    "Occipital artery": ("Động mạch chẩm", 900), "Maxillary artery": ("Động mạch hàm", 700), "Middle meningeal artery": ("Động mạch màng não giữa", 300),
}
ENGLISH = {
    "Insula (Subcentral gyrus and ant. and post. sulci*)": "Subcentral gyrus", "Lat_Fis-ant-Horizont": "Lateral sulcus", "Lat_Fis-ant-Vertical": "Lateral sulcus", "Lat_Fis-post": "Lateral sulcus",
    "Sulcus interm_prim-Jensen": "Intermediate sulcus of Jensen", "Orbital gyri (Frontomarginal gyrus and sulcus*)": "Frontomarginal gyrus", "Orbital sulci (H-shaped orbital sulci*)": "Orbital sulci",
    "Orbital sulci (Lateral Orbital sulcus*)": "Lateral orbital sulcus", "Temporal plane": "Planum temporale", "Superior temporal gyrus (Lateral part)": "Superior temporal gyrus",
    "Lateral occipital gyrus (Middle occipital gyrus*)": "Middle occipital gyrus", "Medial occipitotemporal gyrus (Parahippocampal*)": "Parahippocampal gyrus", "Lateral occipitotemporal gyrus": "Fusiform gyrus",
    "Insular branches of middle cerebral artery (M2)": "Middle cerebral artery, M2", "Middle cerebral artery (M3-segment)": "Middle cerebral artery, M3", "Middle cerebral artery (M1-segment)": "Middle cerebral artery, M1",
    "Proximal lateral striate branches": "Lenticulostriate arteries", "Distal lateral striate branches": "Lenticulostriate arteries",
    "Anterior interventricular artery": "Left anterior descending artery (LAD)", "Circumflex artery of heart": "Left circumflex artery (LCx)", "Bifurcation of pulmonary trunk": "Pulmonary trunk",
    # Bộ dữ liệu ghi nhầm: rãnh này nằm trên mặt ngoài thuỳ trán (S_front_middle của atlas Destrieux), không phải rãnh cạnh trung tâm.
    "Paracentral sulcus": "Middle frontal sulcus",
    "Atlas (C1)": "Atlas (C1)", "Axis (C2)": "Axis (C2)",
}
VARIANT = {"Insular branches of middle cerebral artery (M2-segment)": "Insular branches of middle cerebral artery (M2)",
           "Middle cerebral artery (M3 segment)": "Middle cerebral artery (M3-segment)"}
PARENTS = {"Aortic arch": "Ascending aorta", "Thoracic aorta": "Aortic arch", "Brachiocephalic trunk": "Aortic arch",
           "Left common carotid artery": "Aortic arch", "Left subclavian artery": "Aortic arch",
           "Right common carotid artery": "Brachiocephalic trunk", "Right subclavian artery": "Brachiocephalic trunk",
           "Anterior cerebral artery.l": "Internal carotid artery.l", "Posterior communicating artery.l": "Posterior cerebral artery.l",
           "Posterior communicating artery.r": "Posterior cerebral artery.r", "Anterior communicating artery": "Anterior cerebral artery.l"}
GYRI = {
    "Posterior transverse collateral sulcus": "Rãnh bên phụ", "Collateral sulcus": "Rãnh bên phụ", "Angular gyrus": "Hồi góc",
    "Anterior occipital sulcus*": "Rãnh chẩm trước", "Calcarine sulcus": "Rãnh cựa", "Central sulcus": "Rãnh trung tâm",
    "Cingulate gyrus (Posteroventral part*)": "Hồi đai", "Cingulate gyrus and sulcus (Middle anterior part)": "Hồi đai",
    "Cingulate gyrus and sulcus (Middle posterior part)": "Hồi đai", "Cingulate gyrus and sulcus (Posterior dorsal part)": "Hồi đai",
    "Cingulate sulcus (Marginal part*)": "Rãnh đai", "Circular sulcus of insula": "Rãnh vòng của thùy đảo", "Cuneus": "Hồi chêm",
    "Inferior frontal sulcus": "Rãnh trán dưới", "Inferior occipital gyrus and sulcus*": "Hồi chẩm dưới",
    "Inferior temporal gyrus": "Hồi thái dương dưới", "Inferior temporal sulcus": "Rãnh thái dương dưới",
    "Insula (Subcentral gyrus and ant. and post. sulci*)": "Hồi dưới trung tâm", "Intraparietal sulcus": "Rãnh gian đỉnh",
    "Lat_Fis-ant-Horizont": "Rãnh bên (Sylvius)", "Lat_Fis-ant-Vertical": "Rãnh bên (Sylvius)", "Lat_Fis-post": "Rãnh bên (Sylvius)",
    "Lateral occipital gyrus (Middle occipital gyrus*)": "Hồi chẩm ngoài", "Lateral occipitotemporal gyrus": "Hồi chẩm thái dương ngoài",
    "Lingual gyrus": "Hồi lưỡi", "Lunate sulcus": "Rãnh nguyệt", "Medial occipitotemporal gyrus (Parahippocampal*)": "Hồi cạnh hải mã",
    "Middle frontal gyrus": "Hồi trán giữa", "Middle temporal gyrus": "Hồi thái dương giữa", "Occipital pole": "Cực chẩm",
    "Occipitotemporal sulcus (Lateral part*)": "Rãnh chẩm thái dương", "Olfactory sulcus": "Rãnh khứu",
    "Opercular part of inferior frontal gyrus": "Hồi trán dưới, phần nắp (vùng Broca)",
    "Orbital gyri (Frontomarginal gyrus and sulcus*)": "Hồi trán viền", "Orbital gyri": "Các hồi ổ mắt",
    "Orbital part of  inferior frontal gyrus": "Hồi trán dưới, phần ổ mắt", "Orbital sulci (H-shaped orbital sulci*)": "Các rãnh ổ mắt",
    "Orbital sulci (Lateral Orbital sulcus*)": "Các rãnh ổ mắt", "Paracentral gyrus and sulcus*": "Tiểu thùy cạnh trung tâm",
    "Paracentral sulcus": "Rãnh trán giữa", "Parieto-occipital sulcus": "Rãnh đỉnh chẩm",
    "Postcentral gyrus": "Hồi sau trung tâm (vỏ cảm giác)", "Postcentral sulcus": "Rãnh sau trung tâm",
    "Precentral gyrus": "Hồi trước trung tâm (vỏ vận động)", "Precentral sulcus (Superior part)*": "Rãnh trước trung tâm",
    "Precentral sulcus (inferior part)*": "Rãnh trước trung tâm", "Precuneus": "Hồi trước chêm", "Straight gyrus (Gyrus rectus)": "Hồi thẳng",
    "Subparietal sulcus": "Rãnh dưới đỉnh", "Sulcus interm_prim-Jensen": "Rãnh trung gian", "Superior frontal gyrus": "Hồi trán trên",
    "Superior frontal sulcus": "Rãnh trán trên", "Superior occipital gyri": "Hồi chẩm trên", "Superior parietal lobule": "Tiểu thùy đỉnh trên",
    "Superior temporal gyrus (Lateral part)": "Hồi thái dương trên (có vùng Wernicke)", "Superior temporal sulcus": "Rãnh thái dương trên",
    "Supramarginal gyrus": "Hồi trên viền", "Temporal plane": "Bình diện thái dương (vùng Wernicke)", "Temporal pole": "Cực thái dương",
    "Transverse frontopolar gyrus and sulcus*": "Cực trán", "Transverse occipital sulcus": "Rãnh chẩm ngang",
    "Transverse temporal gyri": "Hồi thái dương ngang (vỏ thính giác)", "Triangular part of inferior frontal gyrus": "Hồi trán dưới, phần tam giác (vùng Broca)",
}
REGION = {"Precentral gyrus": 1, "Opercular part of inferior frontal gyrus": 2, "Triangular part of inferior frontal gyrus": 2,
          "Superior temporal gyrus (Lateral part)": 3, "Temporal plane": 3}      # 1 vận động, 2 Broca, 3 Wernicke
LOBES = {"Frontal lobe.g", "Parietal lobe.g", "Temporal lobe.g", "Occipital lobe.g", "Insula.g", "Limbic lobe.g", "Interlobar sulci.g"}
STEM = {"Pons": "Cầu não", "Medulla oblongata": "Hành não", "Midbrain": "Trung não", "Flocculus": "Nhung tiểu não"}
VERMIS = {"Central lobule", "Culmen", "Declive", "Folium of vermis", "Lingula of cerebellum", "Nodule of vermis", "Pyramis of vermis",
          "Tuber of vermis", "Uvula of vermis"}
BONE_GROUPS = {"Bones of cranium.g", "Extracranial bones of head.g", "Cervical vertebrae.g", "Anterior teeth.g", "Posterior teeth.g"}
BONES = {"Frontal bone": "Xương trán", "Parietal bone": "Xương đỉnh", "Occipital bone": "Xương chẩm", "Temporal bone": "Xương thái dương",
         "Sphenoid bone": "Xương bướm", "Ethmoid bone": "Xương sàng", "Maxilla": "Xương hàm trên", "Zygomatic bone": "Xương gò má",
         "Nasal bone": "Xương mũi", "Lacrimal bone": "Xương lệ", "Vomer": "Xương lá mía", "Palatine bone": "Xương khẩu cái",
         "Inferior nasal concha bone": "Xương cuốn mũi dưới", "Mandible": "Xương hàm dưới", "Hyoid bone": "Xương móng",
         "Atlas (C1)": "Đốt sống cổ 1 (đốt đội)", "Axis (C2)": "Đốt sống cổ 2 (đốt trục)",
         **{f"Vertebra C{i}": f"Đốt sống cổ {i}" for i in range(3, 8)}}
HEART = {"Left ventricle": "Tâm thất trái", "Right ventricle": "Tâm thất phải", "Left atrium": "Tâm nhĩ trái", "Right atrium": "Tâm nhĩ phải",
         "Pulmonary trunk": "Thân động mạch phổi", "Bifurcation of pulmonary trunk": "Thân động mạch phổi",
         "Left coronary artery": "Động mạch vành trái", "Right coronary artery": "Động mạch vành phải",
         "Anterior interventricular artery": "Nhánh gian thất trước", "Circumflex artery of heart": "Nhánh mũ"}
# Phần của mỗi hồi, rãnh não do động mạch não giữa nuôi: gần hết mặt ngoài bán cầu, thùy đảo và cực thái dương; trừ dải sát đường
# giữa và cực trán (động mạch não trước), cực chẩm và mặt dưới thùy thái dương (động mạch não sau). Hồi không có tên ở đây là 0.
# Ranh giới này ở mỗi người mỗi khác (van der Zwan và cộng sự, J Neurosurg 1992;77:927-940).
MCA_SHARE = {
    "Circular sulcus of insula": 1, "Insula (Subcentral gyrus and ant. and post. sulci*)": 1, "Lat_Fis-ant-Horizont": 1, "Lat_Fis-ant-Vertical": 1, "Lat_Fis-post": 1,
    "Opercular part of inferior frontal gyrus": 1, "Triangular part of inferior frontal gyrus": 1, "Orbital part of  inferior frontal gyrus": .95, "Inferior frontal sulcus": 1,
    "Middle frontal gyrus": .88, "Paracentral sulcus": .75, "Superior frontal sulcus": .4, "Superior frontal gyrus": .05, "Transverse frontopolar gyrus and sulcus*": .15,
    "Orbital gyri (Frontomarginal gyrus and sulcus*)": .4, "Orbital gyri": .5, "Orbital sulci (H-shaped orbital sulci*)": .5, "Orbital sulci (Lateral Orbital sulcus*)": .8,
    "Precentral gyrus": .86, "Precentral sulcus (Superior part)*": .8, "Precentral sulcus (inferior part)*": 1, "Central sulcus": .88, "Postcentral gyrus": .86, "Postcentral sulcus": .85,
    "Supramarginal gyrus": 1, "Angular gyrus": .95, "Sulcus interm_prim-Jensen": 1, "Intraparietal sulcus": .7, "Superior parietal lobule": .14,
    "Superior temporal gyrus (Lateral part)": 1, "Temporal plane": 1, "Transverse temporal gyri": 1, "Superior temporal sulcus": .97, "Middle temporal gyrus": .95, "Temporal pole": .9,
    "Inferior temporal sulcus": .6, "Inferior temporal gyrus": .35, "Anterior occipital sulcus*": .55, "Lateral occipital gyrus (Middle occipital gyrus*)": .4, "Lunate sulcus": .25,
    "Transverse occipital sulcus": .15, "Inferior occipital gyrus and sulcus*": .06, "Superior occipital gyri": .04, "Occipitotemporal sulcus (Lateral part*)": .08,
}
DEEP = {"Lentiform nucleus.l": "Nhân bèo trái", "Caudate nucleus.l": "Nhân đuôi trái", "Thalamus.l": "Đồi thị trái"}
# Lông, tóc, móng, quầng vú và vùng kín không cần cho hình này.
SKIN_DROP = re.compile("Hair|hair|Nail|Eyebrow|Eyelash|Areola|Nipple|[Pp]erin|[Gg]enital|[Pp]enis|[Ss]crot|[Aa]nal")

# --- Thân người (body.js): tên -> (tên tiếng Việt, số tam giác tối đa) ------------------------------------------------------
LUNGS = {"Superior lobe of left lung": ("Thùy trên phổi trái", 2600), "Inferior lobe of left lung": ("Thùy dưới phổi trái", 2600),
         "Superior lobe of right lung": ("Thùy trên phổi phải", 2400), "Middle lobe of right lung": ("Thùy giữa phổi phải", 1700),
         "Inferior lobe of right lung": ("Thùy dưới phổi phải", 2600)}
AIRWAY = {"Trachea": ("Khí quản", 1500), "Left main bronchus": ("Phế quản chính trái", 260), "Right main bronchus": ("Phế quản chính phải", 200),
          "Intermediate bronchus.r": ("Phế quản trung gian", 160), "Left superior lobar bronchus": ("Phế quản thùy trên trái", 260),
          "Left inferior lobar bronchus": ("Phế quản thùy dưới trái", 260), "Right superior lobar bronchus": ("Phế quản thùy trên phải", 160),
          "Middle lobar bronchus.r": ("Phế quản thùy giữa", 160), "Right inferior lobar bronchus": ("Phế quản thùy dưới phải", 260)}
SEGMENTAL = re.compile(r"segmental bronchus of (left|right) lung")
LIVER = {"Liver": ("Gan", 4200), "Gallbladder": ("Túi mật", 400)}
PANCREAS = {"Pancreas": ("Tụy", 2600)}
KIDNEYS = {"Kidney.l": ("Thận trái", 1700), "Kidney.r": ("Thận phải", 1700), "Renal pelvis.l": ("Bể thận trái", 500), "Renal pelvis.r": ("Bể thận phải", 500),
           "Suprarenal gland.l": ("Tuyến thượng thận trái", 800), "Suprarenal gland.r": ("Tuyến thượng thận phải", 800)}
VEINS = {"Inferior vena cava (abdominal part)": ("Tĩnh mạch chủ dưới", 236), "Inferior vena cava (thoracic part)": ("Tĩnh mạch chủ dưới", 354),
         "Superior vena cava": ("Tĩnh mạch chủ trên", 118), "Left brachiocephalic vein": ("Tĩnh mạch cánh tay đầu trái", 354),
         "Right brachiocephalic vein": ("Tĩnh mạch cánh tay đầu phải", 236), "Hepatic veins": ("Tĩnh mạch gan", 236),
         "Hepatic portal vein": ("Tĩnh mạch cửa", 236), "Splenic vein": ("Tĩnh mạch lách", 900), "Superior mesenteric vein": ("Tĩnh mạch mạc treo tràng trên", 700),
         "Left renal vein": ("Tĩnh mạch thận trái", 420), "Right renal vein": ("Tĩnh mạch thận phải", 354),
         "Common iliac vein.l": ("Tĩnh mạch chậu chung trái", 236), "Common iliac vein.r": ("Tĩnh mạch chậu chung phải", 118),
         "Left superior pulmonary vein": ("Tĩnh mạch phổi trên trái", 354), "Left inferior pulmonary vein": ("Tĩnh mạch phổi dưới trái", 354),
         "Right superior pulmonary vein": ("Tĩnh mạch phổi trên phải", 500), "Right inferior pulmonary vein": ("Tĩnh mạch phổi dưới phải", 236)}
BELLY = {"Abdominal aorta": ("Động mạch chủ bụng", 826), "Coeliac trunk": ("Động mạch thân tạng", 236), "Common hepatic artery": ("Động mạch gan chung", 235),
         "Proper hepatic artery": ("Động mạch gan riêng", 700), "Splenic artery": ("Động mạch lách", 1100), "Superior mesenteric artery": ("Động mạch mạc treo tràng trên", 900),
         "Left renal artery": ("Động mạch thận trái", 118), "Right renal artery": ("Động mạch thận phải", 354),
         "Common iliac artery.l": ("Động mạch chậu chung trái", 118), "Common iliac artery.r": ("Động mạch chậu chung phải", 236)}
SKIN_LOW, HAND_LOW, ARM_OUT = -7.4, -9.3, 2.05    # thân người cắt ở hông; cánh tay (xa trục giữa hơn 20,5 cm) giữ tới đầu ngón

M1 = "Middle cerebral artery (M1-segment).l"
CAROTID = ("Left common carotid artery", "Internal carotid artery.l")
BLOCK = .55         # cục máu đông kẹt ở 55% chiều dài đoạn M1 bên trái
MCA = re.compile(r"M2|M3|temporal branch|Temporal branches of middle|Temporo-occ|angular gyrus|central sulcus|precentral|Postcentral|"
                 r"Parietal branches|Posterior parietal|Prefrontal|frontobasal")
ACA = re.compile(r"Anterior cerebral|Callosomarginal|Pericallosal|Orbitofrontal")
PCA = re.compile(r"Posterior cerebral|(Medial|Lateral) occipital artery|Parieto-occipital")


def say(*parts) -> None:
    print(f"[{time.time() - STARTED:5.1f} s]", *parts, flush=True)


def bare(name: str) -> str:
    name = re.sub(r"\.[lr]$", "", name).strip()
    return VARIANT.get(name, name)


def side(name: str) -> str:
    return " trái" if name.endswith(".l") else " phải" if name.endswith(".r") else ""


def english(name: str) -> str:
    """Tên chuyên môn (tiếng Anh) của một bộ phận, đã bỏ các ký hiệu riêng của bộ dữ liệu."""
    plain = ENGLISH.get(bare(name)) or re.sub(r"\s+", " ", bare(name).replace("*", "")).strip()
    plain = plain[1:-1] if plain.startswith("(") and plain.endswith(")") else plain
    return plain + (", left" if name.endswith(".l") else ", right" if name.endswith(".r") else "")


# --- Đọc FBX bằng Blender ------------------------------------------------------------------------------------------------
def read_fbx(path: Path) -> tuple[dict, dict]:
    """(tên -> lưới tam giác, tên -> tên nhóm chứa nó). Toạ độ đổi sang đơn vị của cảnh: 1 = 10 cm, x trái, y lên, z trước."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="io_scene_fbx")
    bpy.ops.import_scene.fbx(filepath=str(path))
    meshes, parents = {}, {}
    for item in bpy.data.objects:
        parents[item.name] = item.parent.name if item.parent else ""
        if item.type != "MESH" or len(item.data.vertices) < 11:
            continue
        data, matrix = item.data, np.array(item.matrix_world)
        v = np.empty(len(data.vertices) * 3)
        data.vertices.foreach_get("co", v)
        v = (v.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]).astype(np.float32).astype(float)
        data.calc_loop_triangles()
        f = np.empty(len(data.loop_triangles) * 3, dtype=np.int32)
        data.loop_triangles.foreach_get("vertices", f)
        f = f.reshape(-1, 3).astype(np.int64)
        if np.linalg.det(matrix[:3, :3]) < 0:
            f = f[:, ::-1]
        meshes[item.name] = (np.stack([v[:, 0] * 10, (v[:, 2] - 1.6) * 10, -v[:, 1] * 10], axis=1), f)
    return meshes, parents


# --- Xử lý lưới ------------------------------------------------------------------------------------------------------------
def weld(v, f, tolerance):
    _, first, inverse = np.unique(np.round(v / tolerance).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    f = inverse.ravel()[f]
    return v[first], f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]


def compact(v, f):
    """Bỏ những đỉnh không còn tam giác nào dùng."""
    used, inverse = np.unique(f, return_inverse=True)
    return v[used], inverse.reshape(f.shape)


def merge(items):
    vertices, faces, at = [], [], 0
    for v, f in items:
        vertices.append(v)
        faces.append(f + at)
        at += len(v)
    return np.concatenate(vertices), np.concatenate(faces)


def edges(f):
    return np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])


def simplify(v, f, target, agg=5):
    import fast_simplification

    if len(f) <= target:
        return v, f
    a, b = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=int(target), agg=agg)
    return a.astype(float), b.astype(np.int64)


def smooth(f, value, rounds):
    e = edges(f)
    e = np.concatenate([e, e[:, ::-1]])
    n = np.maximum(np.bincount(e[:, 0], minlength=len(value)), 1)
    for _ in range(rounds):
        value = .5 * value + .5 * np.bincount(e[:, 0], value[e[:, 1]], len(value)) / n
    return value


def occlusion(v, f, occluder, reach, rays=96):
    """Phần bầu trời bị che quanh mỗi đỉnh (0 thoáng, 1 kín): rọi 96 tia theo phân bố cosine, vật ở xa che ít hơn."""
    import trimesh

    n = np.zeros_like(v)
    normal = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for i in range(3):
        np.add.at(n, f[:, i], normal)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    u, turn = (np.arange(rays) + .5) / rays, 2 * np.pi * ((np.arange(rays) * 0.6180339887) % 1)
    local = np.stack([np.sqrt(u) * np.cos(turn), np.sqrt(u) * np.sin(turn), np.sqrt(1 - u)], axis=1)
    t = np.cross(n, np.where(np.abs(n[:, :1]) > .9, [[0, 1, 0]], [[1, 0, 0]]))
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    b = np.cross(n, t)
    spin = np.random.default_rng(1).random(len(v)) * 2 * np.pi
    cos, sin = np.cos(spin)[:, None], np.sin(spin)[:, None]
    t, b = t * cos + b * sin, b * cos - t * sin
    engine, hidden = trimesh.ray.ray_pyembree.RayMeshIntersector(trimesh.Trimesh(*occluder, process=False)), np.zeros(len(v))
    start = v + n * .006
    for k in range(rays):
        point, ray, _ = engine.intersects_location(start, t * local[k, 0] + b * local[k, 1] + n * local[k, 2], multiple_hits=False)
        far = np.full(len(v), np.inf)
        far[ray] = np.linalg.norm(point - start[ray], axis=1)
        hidden += np.clip(1 - far / reach, 0, 1) ** .5 * (far < reach)
    return hidden / rays


def assemble(meshes, names, title, share=None, least=120, tolerance=1e-4):
    """Ghép nhiều bộ phận thành một lưới liền, vẫn nhớ tam giác nào thuộc bộ phận nào (để bấm vào là biết tên)."""
    items, parts, at = [], [], 0
    for name in names:
        v, f = weld(*meshes[name], 1e-4)
        if share:
            v, f = simplify(v, f, max(least, int(len(f) * share)))
        items.append((v, f))
        parts.append([title(name), at, len(f), english(name)])
        at += len(f)
    v, f = weld(*merge(items), tolerance)
    assert len(f) == at, "hàn đỉnh làm mất tam giác: giảm tolerance"
    return v, f, parts


# --- Cây động mạch -----------------------------------------------------------------------------------------------------------
class Tree:
    """Các động mạch được chọn, xếp từ tim ra, kèm khoảng cách theo dòng máu của từng đỉnh."""

    def __init__(self, meshes, parents):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components, dijkstra
        from scipy.spatial import cKDTree

        names = [k for k in sorted(meshes) if bare(k) in ARTERIES]
        assert not set(ARTERIES) - {bare(k) for k in names}, set(ARTERIES) - {bare(k) for k in names}
        up = lambda k: PARENTS.get(k, parents.get(k, ""))  # noqa: E731
        self.parent = {}
        for k in names:
            p = up(k)
            while p and p not in names:
                p = up(p)
            self.parent[k] = p
        self.order, left = [], set(names)
        while left:
            ready = [k for k in sorted(left) if not self.parent[k] or self.parent[k] in self.order]
            assert ready, left
            self.order += ready
            left -= set(ready)
        self.mesh, self.flow = {}, {}
        for k in self.order:
            v, f = weld(*meshes[k], 1e-4)
            e = edges(f)
            w = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) + 1e-9
            graph = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(len(v), len(v))).tocsr()
            count, label = connected_components(graph)
            dist, todo, p = np.full(len(v), np.inf), set(range(count)), self.parent[k]
            pv, pd = (self.mesh[p][0], self.flow[p]) if p else (v[[np.argmin(v[:, 1])]], np.zeros(1))
            while todo:          # bám vào chỗ gần nhất của mạch mẹ; mảnh rời thì bám vào mảnh đã tính
                tree, best = cKDTree(pv), None
                for part in todo:
                    own = np.flatnonzero(label == part)
                    gap, at = tree.query(v[own])
                    i = int(np.argmin(gap))
                    if best is None or gap[i] < best[0]:
                        best = (gap[i], at[i], own[i], part)
                gap, at, start, part = best
                own = label == part
                dist[own] = pd[at] + gap + dijkstra(graph, indices=start)[own]
                todo.discard(part)
                pv, pd = np.concatenate([pv, v[own]]), np.concatenate([pd, dist[own]])
            self.mesh[k], self.flow[k] = (v, f), dist
        self.stop = self.flow[M1].min() + BLOCK * (self.flow[M1].max() - self.flow[M1].min())

    def resize(self) -> None:
        """Thu động mạch cảnh chung và cảnh ngoài về cỡ thường gặp ở nam: 6,5 mm (Krejza và cộng sự, Stroke 2006;37:1103-1105) và
        khoảng 4 mm. Các nhánh gắn vào chúng được kéo theo để không hở."""
        from scipy.spatial import cKDTree

        for name, factor in (("Left common carotid artery", .79), ("Right common carotid artery", .79),
                             ("External carotid artery.l", .69), ("External carotid artery.r", .69)):
            line, radius, _ = self.centreline([name])
            fine = np.linspace(0, len(line) - 1, 400)
            line = np.stack([np.interp(fine, np.arange(len(line)), line[:, i]) for i in range(3)], axis=1)
            radius = np.interp(fine, np.arange(len(radius)), radius)
            ends = np.minimum(np.linspace(0, 1, 400), np.linspace(1, 0, 400))          # hai đầu nối với mạch khác thì giữ nguyên
            shrink = (1 - factor) * np.clip(ends / .09, 0, 1)
            where = cKDTree(line)
            for k in self.order:
                v, f = self.mesh[k]
                gap, near = where.query(v)
                r = radius[near]
                reach = np.where(k == name, 1, np.clip(1 - (gap - r) / (1.4 * r), 0, 1)) if k == name or self.parent[k] == name else np.zeros(len(v))
                pull = shrink[near] * np.minimum(gap, r) * reach
                self.mesh[k] = (v + (line[near] - v) / np.maximum(gap, 1e-9)[:, None] * pull[:, None], f)
            say(f"{name}: bán kính giữa mạch {np.median(radius) * 100:.2f} mm -> {np.median(self.centreline([name])[1]) * 100:.2f} mm")

    def under(self, name, root) -> bool:
        while name and not name.startswith(root):
            name = self.parent.get(name, "")
        return bool(name)

    def kind(self, name) -> int:
        """0 thường, 1 nuôi mặt và da đầu, 2 trục cảnh trái, 3 đoạn M1 trái, 4 nằm sau chỗ tắc, 5 chủ ngực."""
        if name in CAROTID:
            return 2
        if name == M1:
            return 3
        if self.under(name, M1):
            return 4
        if self.under(name, "External carotid"):
            return 1
        return 5 if name == "Thoracic aorta" else 0

    def centreline(self, names, step=.02):
        """Rải điểm trên thành mạch, gom theo khoảng cách dòng máu, lấy trung bình: ra đường tâm và bán kính."""
        from scipy.spatial import cKDTree

        points, at, rng = [], [], np.random.default_rng(3)
        for k in names:
            (v, f), d = self.mesh[k], smooth(self.mesh[k][1], self.flow[k], 6)
            area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
            pick, w = rng.choice(len(f), 60_000, p=area / area.sum()), rng.dirichlet([1, 1, 1], 60_000)
            points.append(np.einsum("ij,ijk->ik", w, v[f[pick]]))
            at.append((w * d[f[pick]]).sum(1))
        points, at = np.concatenate(points), np.concatenate(at)
        rank = np.argsort(at)
        points, at, line = points[rank], at[rank], []
        for s in np.arange(at[0] + step, at[-1] - step, step):
            a, b = np.searchsorted(at, [s - step, s + step])
            if b - a > 40:
                line.append(points[a:b].mean(0))
        line = np.array(line)
        for _ in range(12):
            line[1:-1] = .25 * line[:-2] + .5 * line[1:-1] + .25 * line[2:]
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        n = max(8, int(along[-1] / .05))
        line = np.stack([np.interp(np.linspace(0, along[-1], n), along, line[:, i]) for i in range(3)], axis=1)
        gap, near = cKDTree(line).query(points)
        radius = np.array([np.median(gap[near == i]) if (near == i).any() else np.nan for i in range(n)])
        known = ~np.isnan(radius)
        radius = np.interp(np.arange(n), np.flatnonzero(known), radius[known])
        v = np.concatenate([self.mesh[k][0] for k in names])
        d = np.concatenate([smooth(self.mesh[k][1], self.flow[k], 8) for k in names])
        flow = np.maximum.accumulate(d[cKDTree(v).query(line, k=12)[1]].mean(1))
        return line, radius, flow


def damage(cv, cf, tree: Tree, end, names, parts):
    """Vỏ não do động mạch não giữa trái nuôi: gần 1 ở chỗ hỏng trước (quanh thùy đảo), về 0 ở rìa vùng cấp máu.

    Mỗi hồi não góp một phần đã định (MCA_SHARE); trong hồi nằm ở ranh giới thì lấy phía gần các nhánh của động mạch não giữa hơn.
    """
    from scipy.spatial import cKDTree

    near = [cKDTree(np.concatenate([tree.mesh[k][0] for k in tree.order if k.endswith(".l") and rule.search(k)])).query(cv)[0]
            for rule in (MCA, ACA, PCA)]
    lead = (np.minimum(near[1], near[2]) - near[0])[cf].mean(1)
    size = np.linalg.norm(np.cross(cv[cf[:, 1]] - cv[cf[:, 0]], cv[cf[:, 2]] - cv[cf[:, 0]]), axis=1)
    inside = np.zeros(len(cf))
    for k, (_, start, n, _) in zip(names, parts):
        share = MCA_SHARE.get(bare(k), 0) if k.endswith(".l") else 0
        order = start + np.argsort(-lead[start:start + n])
        inside[order[np.cumsum(size[order]) <= share * size[order].sum() * 1.0001]] = 1
    total, own = np.zeros(len(cv)), np.zeros(len(cv))
    for i in range(3):
        np.add.at(total, cf[:, i], size)
        np.add.at(own, cf[:, i], size * inside)
    own = smooth(cf, own / np.maximum(total, 1e-12), 40)
    far = np.linalg.norm(cv - (end + np.array([.06, .12, -.05])), axis=1)
    harm = np.clip(own * (1 - .82 * np.clip(far / np.quantile(far[own > .5], .98), 0, 1)), 0, 1)
    return smooth(cf, np.where(own < .08, 0, harm), 30)


# --- Đóng gói ------------------------------------------------------------------------------------------------------------------
class Pack:
    """Lượng tử hoá toạ độ, lưu sai phân giữa các đỉnh liền nhau rồi nén gzip. vessel.js đọc ngược lại đúng thứ tự này."""

    def __init__(self):
        self.chunks, self.groups = [], {}

    def add(self, name, v, f, fields=(), parts=None, bits=12, mirror=False):
        import meshoptimizer

        pieces = [f[at:at + n] for _, at, n, _ in parts] if parts else [f]
        ordered = []
        for piece in pieces:
            flat = np.ascontiguousarray(piece.astype(np.uint32)).ravel()
            best = np.empty_like(flat)
            meshoptimizer.optimize_vertex_cache(best, flat, len(flat), len(v))
            ordered.append(best)
        index = np.concatenate(ordered)
        used, first = np.unique(index, return_index=True)
        old = used[np.argsort(first)]
        new = np.zeros(len(v), np.int64)
        new[old] = np.arange(len(old))
        index, v = new[index], v[old]
        low = v.min(0)
        size = float((v.max(0) - low).max())
        delta = np.diff(np.round((v - low) / size * (2 ** bits - 1)).astype(np.int64), axis=0, prepend=np.zeros((1, 3), np.int64))
        code = ((delta << 1) ^ (delta >> 31)).astype(np.uint32)
        for axis in range(3):
            self.chunks += [(code[:, axis] >> 8).astype(np.uint8), (code[:, axis] & 255).astype(np.uint8)]
        top = np.maximum.accumulate(np.r_[-1, index])[:-1] + 1
        back = (top - index).astype(np.uint32)
        self.chunks += [(back >> 16).astype(np.uint8), ((back >> 8) & 255).astype(np.uint8), (back & 255).astype(np.uint8)]
        info = {"v": len(v), "t": len(index) // 3, "lo": [round(float(x), 5) for x in low], "size": round(size, 6), "bits": bits, "fields": [], **({"mirror": 1} if mirror else {})}
        for key, value, scale in fields:
            level = np.clip(np.round(np.asarray(value)[old] / scale * 255), 0, 255).astype(np.int64)
            self.chunks.append((np.diff(level, prepend=0) & 255).astype(np.uint8))
            info["fields"].append([key, round(float(scale), 5)])
        if parts:
            info["parts"] = []
            for title, _, n, name_en in parts:        # bộ phận liền nhau cùng tên thì gộp lại
                if info["parts"] and info["parts"][-1][0] == title and info["parts"][-1][2] == name_en:
                    info["parts"][-1][1] += n
                else:
                    info["parts"].append([title, n, name_en])
        self.groups[name] = info
        say(f"{name}: {len(v)} đỉnh, {len(index) // 3} tam giác")

    def write(self, path: Path, name: str, **meta) -> None:
        packed = gzip.compress(b"".join(chunk.tobytes() for chunk in self.chunks), 9, mtime=0)
        body = json.dumps({"meta": {"groups": self.groups, **meta}, "data": base64.b64encode(packed).decode()},
                          ensure_ascii=False, separators=(",", ":"))
        path.write_text(f"window.{name}={body};\n", encoding="utf-8")
        say(f"đã ghi {path.name}, {path.stat().st_size // 1024} KB")


def main(folder: Path) -> None:
    from scipy.spatial import cKDTree

    data = {key: read_fbx(folder / name) for key, name in FILES.items()}
    say("đã đọc", {key: len(meshes) for key, (meshes, _) in data.items()})
    (cardio, c_up), (nervous, n_up), (skeletal, s_up) = (data[key] for key in FILES)

    def above(parents, name):
        while parents.get(name):
            name = parents[name]
            yield name

    tree, pack = Tree(cardio, c_up), Pack()
    tree.resize()
    items, parts, flow, kind, at = [], [], [], [], 0
    for k in tree.order:
        v, f = tree.mesh[k]
        w, g = simplify(v, f, ARTERIES[bare(k)][1], agg=3)
        flow.append(smooth(f, tree.flow[k], 8)[cKDTree(v).query(w)[1]])
        kind.append(np.full(len(w), float(tree.kind(k))))
        items.append((w, g))
        parts.append([ARTERIES[bare(k)][0] + side(k), at, len(g), english(k)])
        at += len(g)
    flow = np.concatenate(flow)
    pack.add("artery", *merge(items), [("flow", flow, flow.max()), ("kind", np.concatenate(kind), 5)], parts, bits=14)
    lines = {key: tree.centreline(names) for key, names in
             {"aorta": ["Ascending aorta", "Aortic arch"], "cca": [CAROTID[0]], "ica": [CAROTID[1]], "m1": [M1], "eca": ["External carotid artery.l"]}.items()}

    cortex = [k for k in sorted(nervous) if not k.endswith(".j") and not re.search("Hippocampus|Amygd|fornix", k, re.I)
              and any(p in LOBES for p in above(n_up, k))]
    def title(k: str) -> str:
        """Vùng Broca và Wernicke nằm ở bán cầu ưu thế, gần như luôn là bên trái: bên phải chỉ ghi tên hồi não."""
        name = GYRI[bare(k)] if k.endswith(".l") else re.sub(r" \((?:có )?vùng (?:Broca|Wernicke)\)", "", GYRI[bare(k)])
        return name + ("," if "(" in name else "") + side(k)

    cv, cf, c_parts = assemble(nervous, cortex, title, tolerance=2e-5)
    region = np.zeros(len(cv))
    for k, (_, start, n, _) in zip(cortex, c_parts):
        if k.endswith(".l") and bare(k) in REGION:
            region[np.unique(cf[start:start + n])] = REGION[bare(k)]
    stem = [k for k in sorted(nervous) if (n_up[k] == "Cerebellum.g" and "peduncle" not in k.lower()) or re.match(r"(Pons|Medulla oblongata|Midbrain)\.[lr]$", k)]
    sv, sf, s_parts = assemble(nervous, stem, lambda k: (STEM[bare(k)] + (side(k) if bare(k) == "Flocculus" else "")) if bare(k) in STEM else ("Thùy nhộng tiểu não" if bare(k) in VERMIS else "Bán cầu tiểu não" + side(k)), .17, 500)
    brain = merge([(cv, cf), (sv, sf)])
    pack.add("cortex", cv, cf, [("ao", occlusion(cv, cf, brain, .22), 1), ("harm", damage(cv, cf, tree, lines["m1"][0][-1], cortex, c_parts), 1), ("region", region, 3)], c_parts)
    pack.add("stem", sv, sf, [("ao", occlusion(sv, sf, brain, .22), 1)], s_parts)

    bones = [k for k in sorted(skeletal) if s_up[k] in BONE_GROUPS and (bare(k) in BONES or re.search("tooth|canine|incisor|molar", k))]
    kv, kf, k_parts = assemble(skeletal, bones, lambda k: BONES[bare(k)] + side(k) if bare(k) in BONES else "Răng", .2)
    pack.add("skull", kv, kf, [("ao", occlusion(kv, kf, (kv, kf), .35), 1)], k_parts)

    hv, hf, h_parts = assemble(cardio, list(HEART), HEART.get, .42, 100)
    h_kind = np.zeros(len(hv))      # 1 mạch vành, 2 động mạch phổi, 3 nhĩ trái
    for k, (_, start, n, _) in zip(HEART, h_parts):
        h_kind[np.unique(hf[start:start + n])] = 1 if re.search("coronary|interventricular artery|Circumflex", k) else 2 if "ulmonary" in k else 3 if k == "Left atrium" else 0
    pack.add("heart", hv, hf, [("ao", occlusion(hv, hf, (hv, hf), .5), 1), ("kind", h_kind, 3)], h_parts)
    gv, gf, g_parts = assemble(nervous, list(DEEP), DEEP.get, .5, 300)
    pack.add("deep", gv, gf, [("ao", occlusion(gv, gf, (gv, gf), .2), 1)], g_parts)

    number = lambda values, digits: [round(float(x), digits) for x in values]  # noqa: E731
    pack.write(FOLDER / "anatomy.js", "STROKE_ANATOMY", stop=round(float(tree.stop), 4), lines={
        key: {"p": [number(p, 4) for p in line], "r": number(radius, 5), "f": number(along, 4)} for key, (line, radius, along) in lines.items()})


# --- Thân người ----------------------------------------------------------------------------------------------------------------
def organ(meshes, names, agg=4):
    """Ghép các bộ phận, mỗi bộ phận giảm tới số tam giác đã định; vẫn nhớ tam giác nào thuộc bộ phận nào."""
    items, parts, at = [], [], 0
    for name, (title, most) in names.items():
        v, f = weld(*meshes[name], 1e-4)
        v, f = simplify(v, f, most, agg)
        items.append((v, f))
        parts.append([title, at, len(f), english(name)])
        at += len(f)
    return (*merge(items), parts)


def axis(meshes, names, start, count=14):
    """Đường tâm của một mạch (hoặc vài mạch nối nhau) đi từ đầu gần ``start``: gom đỉnh theo khoảng cách dọc mạch rồi lấy trung bình."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    from scipy.spatial import cKDTree

    line, start = [], np.asarray(start, dtype=float)
    for name in names:
        v, f = weld(*meshes[name], 1e-4)
        e = np.unique(np.sort(edges(f), axis=1), axis=0)
        pairs = cKDTree(v).query_pairs(.02, output_type="ndarray")          # các mảnh rời của cùng một mạch
        e = np.concatenate([e, pairs])
        w = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) + 1e-6
        graph = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(len(v), len(v))).tocsr()
        far = dijkstra(graph, indices=int(np.argmin(np.linalg.norm(v - start, axis=1))))
        keep = np.isfinite(far)
        v, far = v[keep], far[keep]
        cut = np.linspace(0, far.max(), count + 1)
        part = [v[(far >= a) & (far <= b)].mean(0) for a, b in zip(cut, cut[1:]) if ((far >= a) & (far <= b)).any()]
        line += part
        start = part[-1]
    return np.array(line)


def thread(meshes, name, start, end, step=.12, gap=.012, reach=.035):
    """Đường giữa của một dây thần kinh từ ``start`` tới ``end``: theo đường ngắn nhất trên lưới (nên bỏ qua các nhánh khác), rồi lấy
    tâm của những đỉnh quanh đó. ``gap``: nối các mảnh rời cách nhau không quá chừng này."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    from scipy.spatial import cKDTree

    v, f = weld(*meshes[name], 1e-4)
    tree = cKDTree(v)
    e = np.concatenate([np.unique(np.sort(edges(f), axis=1), axis=0), tree.query_pairs(gap, output_type="ndarray")])
    w = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) + 1e-6
    graph = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(len(v), len(v))).tocsr()
    first, last = (int(tree.query(point)[1]) for point in (start, end))
    far, back = dijkstra(graph, indices=first, return_predecessors=True)
    if not np.isfinite(far[last]):
        raise ValueError(f"{name}: hai đầu không nối liền")
    way = [last]
    while way[-1] != first:
        way.append(back[way[-1]])
    way = v[way[::-1]]
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]
    line = np.stack([np.interp(np.linspace(0, along[-1], max(2, round(along[-1] / step) + 1)), along, way[:, k]) for k in range(3)], axis=1)
    return np.array([v[tree.query_ball_point(p, reach)].mean(0) for p in line])


def join(*parts):
    line = []
    for point in np.concatenate([np.atleast_2d(part) for part in parts]):
        if not line or np.linalg.norm(point - line[-1]) > .05:
            line.append(point)
    return np.array(line)


def motor(meshes):
    """Đường vận động của bàn tay TRÁI và khoé miệng TRÁI, xuất phát từ vỏ não PHẢI. Bên kia là ảnh gương (bộ dữ liệu đối xứng).

    drive: vỏ não -> bao trong -> cuống não -> cầu não -> tháp hành não -> bắt chéo -> bó vỏ gai bên tới đốt C7;
    median, ulnar, radial: từ tuỷ cổ qua đám rối cánh tay tới ngón tay; smile: vỏ não -> gối bao trong -> nhân dây VII bên kia -> miệng.
    """
    points = lambda *names: np.concatenate([weld(*meshes[name], 1e-4)[0] for name in names])  # noqa: E731
    gyrus, thalamus, lentiform = points("Precentral gyrus.r"), points("Thalamus.r"), points("Putamen.r", "Globus pallidus.r")
    tract, medulla, pons = points("Lateral corticospinal tract"), points("Medulla oblongata.r"), points("Pons.r")

    def crest(part):                                    # mặt ngoài hồi trước trung tâm: 0 là chân hồi, 1 là đỉnh đầu
        low, high = gyrus[:, 1].min(), gyrus[:, 1].max()
        near = gyrus[np.abs(gyrus[:, 1] - low - part * (high - low)) < .04]
        return near[np.argsort(-np.hypot(near[:, 0], near[:, 1] - .2))[:12]].mean(0)

    def capsule(z):                                     # giữa khe đồi thị và nhân đậu
        a, b = (p[np.abs(p[:, 2] - z) < .025] for p in (thalamus, lentiform))
        gap = np.linalg.norm(a[:, None] - b[None], axis=2)
        i, j = np.unravel_index(gap.argmin(), gap.shape)
        return (a[i] + b[j]) / 2

    def front(y, x):                                    # mặt trước hành não, nơi có tháp
        near = medulla[np.abs(medulla[:, 1] - y) < .03]
        return np.array([x, y, near[:, 2].max() - .03])

    cord = lambda y: tract[(np.abs(tract[:, 1] - y) < .06) & (tract[:, 0] > 0)].mean(0)  # noqa: E731
    peduncle, pyramid = points("Base of peduncle.r").mean(0), points("Pyramid of medulla oblongata.r").mean(0)
    bridge = lambda y: np.array([-.055, y, np.quantile(pons[:, 2], .75)])  # noqa: E731
    hand, inner = crest(.62), capsule(-.07)
    drive = join(hand, (hand + inner) / 2, inner, peduncle, bridge(-.03), bridge(-.16), pyramid, front(-.43, -.024), front(-.53, .004),
                 cord(-.64), *(cord(y) for y in (-.8, -.95, -1.1, -1.25, -1.36)))
    mouth, genu = crest(.28), capsule(.07)
    smile = join(mouth, (mouth + genu) / 2, genu, peduncle + [.02, 0, .03], bridge(-.05), [0, -.14, -.05],
                 thread(meshes, "Facial nerve (VII).l", points("Motor nucleus of facial nerve.l").mean(0), [.25, -.65, .87], .1, .02, .03))
    plexus = lambda part, start, end: thread(meshes, f"{part} of brachial plexus.l", start, end)  # noqa: E731
    median = join(plexus("Roots", [.15, -1.42, -.23], [.53, -1.57, -.26]), plexus("Middle trunk", [.52, -1.59, -.26], [.85, -1.8, -.24]),
                  plexus("Anterior division of middle trunk", [.84, -1.81, -.23], [1.11, -2, -.15]), thread(meshes, "Median nerve.l", [1.11, -2.11, -.26], [2.64, -7.64, .34], .3),
                  thread(meshes, "Common palmar digital branches of median nerve.l", [2.64, -7.64, .34], [2.86, -8.15, .41]),
                  thread(meshes, "Proper palmar digital branches of median nerve.l", [2.86, -8.15, .41], [3.14, -8.89, .86], .2))
    ulnar = join(plexus("Roots", [.14, -1.52, -.28], [.56, -1.63, -.13]), plexus("Inferior trunk", [.55, -1.65, -.13], [.84, -1.82, -.16]),
                 plexus("Anterior division of inferior trunk", [.83, -1.84, -.16], [1.01, -2.01, -.1]), thread(meshes, "Ulnar nerve.l", [1, -2.01, -.1], [2.37, -7.17, .19], .3),
                 thread(meshes, "Superficial branch of ulnar nerve.l", [2.37, -7.17, .19], [2.5, -7.56, .35]),
                 thread(meshes, "Proper palmar digital branches of ulnar nerve.l", [2.5, -7.58, .35], [2.26, -8.72, .81], .2))
    radial = join(plexus("Roots", [.13, -1.11, -.16], [.55, -1.46, -.13]), plexus("Superior trunk", [.53, -1.47, -.13], [.88, -1.81, -.27]),
                  plexus("Posterior division of superior trunk", [.87, -1.82, -.27], [1.01, -2, -.26]), plexus("Posterior cord", [1, -2.01, -.26], [1.22, -2.2, -.26]),
                  thread(meshes, "Radial nerve.l", [1.21, -2.21, -.26], [2.34, -5.08, -.17], .3), thread(meshes, "Superficial branch of radial nerve.l", [2.33, -5.09, -.16], [3.02, -7.63, .45], .3))
    white = points("White matter of spinal cord")
    spine = np.array([white[np.abs(white[:, 1] - y) < .08].mean(0) for y in np.arange(-.6, -5.45, -.3)])
    return {"drive": drive, "median": median, "ulnar": ulnar, "radial": radial, "smile": smile, "spine": spine}


def one_skin(regions, target):
    """Lớp da liền một mảnh từ đầu tới hông, có hai bàn tay: rải điểm trên mọi mảnh da rồi dựng lại mặt (screened Poisson)."""
    import pymeshlab
    import trimesh

    v, f = merge([regions[k] for k in sorted(regions) if not SKIN_DROP.search(k)])
    a, b, c = (v[f[:, i]] for i in range(3))
    cross = np.cross(b - a, c - a)
    area = np.linalg.norm(cross, axis=1)
    use = np.flatnonzero((area > 1e-12) & (a[:, 1] > HAND_LOW - .5))
    rng = np.random.default_rng(5)
    # Mỗi mảnh da trong bộ dữ liệu dày hai mặt. Chỉ giữ mặt ngoài: tam giác mà từ đó còn nhìn thấy khoảng không quanh người.
    body_ray, sky = trimesh.ray.ray_pyembree.RayMeshIntersector(trimesh.Trimesh(v, f, process=False)), np.zeros(len(use))
    normal, spot = cross[use] / area[use, None], (a + b + c)[use] / 3
    for _ in range(40):
        ray = rng.normal(size=(len(use), 3))
        ray /= np.linalg.norm(ray, axis=1, keepdims=True)
        ray *= np.sign((ray * normal).sum(1, keepdims=True))
        sky += ~body_ray.intersects_any(spot + normal * 1e-3, ray)
    use = use[sky >= 3]
    say(f"da: giữ {len(use)} trên {len(sky)} tam giác, là mặt ngoài")
    pick, w = rng.choice(use, 1_100_000, p=area[use] / area[use].sum()), rng.dirichlet([1, 1, 1], 1_100_000)
    points = w[:, :1] * a[pick] + w[:, 1:2] * b[pick] + w[:, 2:] * c[pick]
    cloud = pymeshlab.MeshSet(verbose=False)
    cloud.add_mesh(pymeshlab.Mesh(vertex_matrix=points, v_normals_matrix=cross[pick] / area[pick, None]))
    cloud.generate_surface_reconstruction_screened_poisson(depth=9, samplespernode=4, pointweight=2, preclean=True)
    v, f = cloud.current_mesh().vertex_matrix(), cloud.current_mesh().face_matrix().astype(np.int64)
    whole = max(trimesh.Trimesh(v, f, process=False).split(only_watertight=False), key=lambda part: len(part.faces))
    v, f = np.asarray(whole.vertices), np.asarray(whole.faces, dtype=np.int64)
    say(f"da: {len(f)} tam giác trước khi giảm")
    low, out = v[f][:, :, 1].min(1), np.abs(v[f][:, :, 0]).min(1)
    v, f = compact(v, f[(low > SKIN_LOW) | ((out > ARM_OUT) & (low > HAND_LOW))])
    # Da của Z-Anatomy là ảnh gương qua mặt phẳng giữa người (lệch trung vị dưới 1 mm), nên chỉ giữ nửa trái; vessel.js soi gương ra nửa kia.
    v, f = left_half(v, f)
    face = lambda p: (np.abs(p[:, 1] + .55) < .70) & (p[:, 2] > .35) & (np.abs(p[:, 0]) < .62)  # noqa: E731
    here = int(face(v[f].mean(1)).sum())
    v, f = shrink_wrap(v, f, len(f) - here + 2400, face)                    # khuôn mặt giữ nhiều chi tiết hơn, để thấy miệng méo
    v, f = shrink_wrap(v, f, target, lambda p: ~face(p))
    a, b = np.unique(np.sort(edges(f), axis=1), axis=0, return_counts=True)
    rim = np.unique(a[b == 1])                                              # mép cắt giữa người: đặt đúng lên mặt phẳng, để hai nửa khít nhau
    rim = rim[v[rim, 0] < .02]
    say(f"da: {len(rim)} đỉnh trên đường giữa, lệch nhiều nhất {v[rim, 0].max() * 100:.2f} mm trước khi đặt lại")
    v[rim, 0] = 0
    v[:, 0] = np.maximum(v[:, 0], 0)
    return compact(v, f[(v[f][:, :, 0] > 0).any(1)])


def left_half(v, f):
    """Cắt lưới bằng mặt phẳng giữa người (x = 0), giữ nửa trái."""
    import bmesh

    cut = bmesh.new()
    corners = [cut.verts.new(p) for p in v.tolist()]
    for a, b, c in f.tolist():
        cut.faces.new((corners[a], corners[b], corners[c]))
    bmesh.ops.bisect_plane(cut, geom=[*cut.verts, *cut.edges, *cut.faces], dist=1e-5, plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True)
    bmesh.ops.triangulate(cut, faces=cut.faces)
    cut.verts.index_update()
    return np.array([p.co[:] for p in cut.verts], dtype=float), np.array([[p.index for p in face.verts] for face in cut.faces], dtype=np.int64)


def shrink_wrap(v, f, target, where):
    """Giảm tam giác bằng Blender: chậm hơn nhưng mặt da mỏng không bị thủng. Chỉ giảm ở những đỉnh mà ``where`` chọn."""
    import bpy

    mesh = bpy.data.meshes.new("da")
    mesh.from_pydata(v.tolist(), [], f.tolist())
    thing = bpy.data.objects.new("da", mesh)
    bpy.context.scene.collection.objects.link(thing)
    thing.vertex_groups.new(name="giam").add(np.flatnonzero(where(v)).tolist(), 1., "REPLACE")
    less = thing.modifiers.new("giam", "DECIMATE")
    less.ratio, less.vertex_group = target / len(f), "giam"
    out = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    out.calc_loop_triangles()
    return (np.array([p.co[:] for p in out.vertices], dtype=float), np.array([t.vertices[:] for t in out.loop_triangles], dtype=np.int64))


def body(folder: Path) -> None:
    data = {key: read_fbx(folder / name) for key, name in BODY_FILES.items()}
    say("đã đọc", {key: len(meshes) for key, (meshes, _) in data.items()})
    (cardio, _), (regions, _), (visceral, _), (nervous, _) = (data[key] for key in BODY_FILES)
    pack = Pack()

    pack.add("skin", *one_skin(regions, 15_600), mirror=True)

    bronchi = {**AIRWAY, **{k: ("Phế quản " + ("trái" if "left lung" in k else "phải"), 300) for k in sorted(visceral) if SEGMENTAL.search(k)}}
    built = {"lung": organ(visceral, LUNGS), "airway": organ(visceral, bronchi, 3), "liver": organ(visceral, LIVER), "pancreas": organ(visceral, PANCREAS),
             "kidney": organ(visceral, KIDNEYS), "vein": organ(cardio, VEINS, 3), "belly": organ(cardio, BELLY, 3)}
    everything = merge([(v, f) for v, f, _ in built.values()])
    for name, (v, f, parts) in built.items():
        fields = [("ao", occlusion(v, f, (v, f) if name in ("airway", "lung") else everything, .4), 1)]
        if name in ("kidney", "vein"):          # 1: tuyến thượng thận, tĩnh mạch phổi (mang máu đỏ tươi)
            kind = np.zeros(len(v))
            for title, start, n, _ in parts:
                kind[np.unique(f[start:start + n])] = 1 if title.startswith("Tuyến thượng thận") or title.startswith("Tĩnh mạch phổi") else 0
            fields.append(("kind", kind, 1))
        pack.add(name, v, f, fields, parts)

    middle = lambda meshes, name: weld(*meshes[name], 1e-4)[0].mean(0)  # noqa: E731
    lines = {
        "cava": axis(cardio, ["Inferior vena cava (abdominal part)", "Inferior vena cava (thoracic part)"], [-.05, -5.69, .2]),
        "renal": axis(cardio, ["Left renal vein"], middle(visceral, "Kidney.l")),
        "hepatic": axis(cardio, ["Hepatic veins"], middle(visceral, "Liver"), 6),
        "portal": axis(cardio, ["Splenic vein", "Hepatic portal vein"], [1, -4.35, 0], 10),
        "lungvein": axis(cardio, ["Left superior pulmonary vein"], [.9, -2.7, -.1], 6),
        "lungartery": axis(cardio, ["Pulmonary trunk", "Left pulmonary artery"], [.2, -2.76, .5], 8),
        "belly": axis(cardio, ["Abdominal aorta"], [.1, -3.89, -.1]),
        **motor(nervous),
    }
    pack.write(FOLDER / "body.js", "STROKE_BODY", lines={key: [[round(float(x), 4) for x in p] for p in line] for key, line in lines.items()})


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    if len(sys.argv) == 2:
        main(Path(sys.argv[1]))
    body(Path(sys.argv[1]))
