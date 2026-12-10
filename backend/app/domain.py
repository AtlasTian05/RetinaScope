"""UI-independent disease graph and screening vocabulary."""

DISEASE_NAMES = {
    "N": "Normal",
    "D": "Diabetes",
    "G": "Glaucoma",
    "C": "Cataract",
    "A": "AMD",
    "H": "Hypertension",
    "M": "Myopia",
    "O": "Other disease",
}

DISEASE_DETAILS = {
    "N": {
        "title": "Normal",
        "symptoms": "Often asymptomatic; screening confirms no obvious abnormal label.",
        "risk": "Low-risk reference state, but clinical history still matters.",
        "fundus": "No obvious disease-specific lesions on fundus review.",
        "tests": "Routine visual acuity and periodic fundus screening.",
    },
    "D": {
        "title": "Diabetic Retinopathy",
        "symptoms": "Blurred vision, floaters, reduced central vision, or no symptoms early.",
        "risk": "Diabetes duration, poor glycemic control, hypertension, renal disease.",
        "fundus": "Microaneurysms, hemorrhages, hard exudates, cotton wool spots, neovascular change.",
        "tests": "Dilated fundus exam, OCT, fluorescein angiography when indicated.",
    },
    "G": {
        "title": "Glaucoma",
        "symptoms": "Peripheral field loss, halos, eye pain in acute cases, often silent early.",
        "risk": "Age, high intraocular pressure, family history, high myopia.",
        "fundus": "Optic disc cupping, rim thinning, nerve fiber layer defects.",
        "tests": "IOP, OCT RNFL, visual field testing, gonioscopy.",
    },
    "C": {
        "title": "Cataract",
        "symptoms": "Progressive blur, glare, halos, poor night vision, contrast loss.",
        "risk": "Age, diabetes, steroid use, trauma, UV exposure.",
        "fundus": "Media opacity may reduce image clarity and retinal visibility.",
        "tests": "Slit-lamp exam, visual acuity, glare testing when needed.",
    },
    "A": {
        "title": "Age-related Macular Degeneration",
        "symptoms": "Central distortion, central blur, reading difficulty, scotoma.",
        "risk": "Age, smoking, family history, cardiovascular risk.",
        "fundus": "Drusen, pigment change, geographic atrophy, macular hemorrhage or exudation.",
        "tests": "Macular OCT, fundus autofluorescence, angiography for neovascular suspicion.",
    },
    "H": {
        "title": "Hypertensive Retinopathy",
        "symptoms": "Often asymptomatic; severe cases may cause blur or headache-associated visual symptoms.",
        "risk": "Longstanding or severe hypertension, vascular disease.",
        "fundus": "Arteriolar narrowing, AV nicking, hemorrhage, cotton wool spots, disc edema.",
        "tests": "Blood pressure assessment, dilated fundus exam, systemic vascular workup.",
    },
    "M": {
        "title": "Pathologic Myopia",
        "symptoms": "Reduced vision, distortion, floaters, flashes if retinal complication occurs.",
        "risk": "High axial myopia, long axial length, family history.",
        "fundus": "Tessellated fundus, peripapillary atrophy, lacquer cracks, posterior staphyloma.",
        "tests": "Dilated peripheral exam, OCT, axial length, retinal tear evaluation if symptomatic.",
    },
    "O": {
        "title": "Other disease",
        "symptoms": "Depends on the underlying abnormality.",
        "risk": "Case-specific; requires clinician review.",
        "fundus": "Findings outside the seven primary ODIR categories.",
        "tests": "Directed ophthalmic examination based on image findings and symptoms.",
    },
}

DISEASE_ACTIONS = {
    "N": "Confirm image quality and continue routine screening if the patient has no red-flag symptoms.",
    "D": "Check diabetes duration, HbA1c history, macular OCT, and refer according to retinopathy severity.",
    "G": "Review optic disc, IOP, OCT RNFL, and visual field testing. Escalate urgently if acute symptoms exist.",
    "C": "Correlate with visual acuity, glare symptoms, and slit-lamp findings before discussing cataract pathway.",
    "A": "Ask about central distortion and reading difficulty. Consider macular OCT and urgent review for wet AMD signs.",
    "H": "Measure blood pressure and look for systemic vascular risk. Severe findings require systemic assessment.",
    "M": "Assess peripheral retina and symptoms such as flashes or floaters. Consider OCT for macular complications.",
    "O": "Use clinician review to identify the likely abnormality and decide targeted follow-up testing.",
}

GRAPH_NODES = [
    {"id": "RetinaScope", "label": "RetinaScope", "kind": "core", "x": 520, "y": 330, "r": 18},
    {"id": "Fundus Image", "label": "Fundus Image", "kind": "source", "x": 420, "y": 300, "r": 11},
    {"id": "Risk Factors", "label": "Risk Factors", "kind": "domain", "x": 330, "y": 210, "r": 10},
    {"id": "Symptoms", "label": "Symptoms", "kind": "domain", "x": 345, "y": 430, "r": 10},
    {
        "id": "Clinical Tests",
        "label": "Clinical Tests",
        "kind": "domain",
        "x": 690,
        "y": 210,
        "r": 10,
    },
    {"id": "ODIR Labels", "label": "ODIR Labels", "kind": "domain", "x": 700, "y": 430, "r": 10},
    {
        "id": "Normal",
        "label": "Normal",
        "kind": "disease",
        "label_code": "N",
        "x": 865,
        "y": 355,
        "r": 12,
    },
    {
        "id": "Diabetic Retinopathy",
        "label": "Diabetic Retinopathy",
        "kind": "disease",
        "label_code": "D",
        "x": 790,
        "y": 505,
        "r": 13,
    },
    {
        "id": "Glaucoma",
        "label": "Glaucoma",
        "kind": "disease",
        "label_code": "G",
        "x": 790,
        "y": 155,
        "r": 13,
    },
    {
        "id": "Cataract",
        "label": "Cataract",
        "kind": "disease",
        "label_code": "C",
        "x": 585,
        "y": 95,
        "r": 12,
    },
    {
        "id": "AMD",
        "label": "AMD",
        "kind": "disease",
        "label_code": "A",
        "x": 935,
        "y": 230,
        "r": 12,
    },
    {
        "id": "Hypertensive Retinopathy",
        "label": "Hypertensive Retinopathy",
        "kind": "disease",
        "label_code": "H",
        "x": 590,
        "y": 565,
        "r": 13,
    },
    {
        "id": "Pathologic Myopia",
        "label": "Pathologic Myopia",
        "kind": "disease",
        "label_code": "M",
        "x": 410,
        "y": 570,
        "r": 12,
    },
    {
        "id": "Other Disease",
        "label": "Other Disease",
        "kind": "disease",
        "label_code": "O",
        "x": 925,
        "y": 455,
        "r": 11,
    },
    {"id": "Diabetes", "label": "Diabetes", "kind": "risk", "x": 170, "y": 120, "r": 7},
    {"id": "High BP", "label": "High BP", "kind": "risk", "x": 205, "y": 205, "r": 7},
    {"id": "Age", "label": "Age", "kind": "risk", "x": 255, "y": 120, "r": 7},
    {"id": "Smoking", "label": "Smoking", "kind": "risk", "x": 255, "y": 285, "r": 7},
    {"id": "Family History", "label": "Family History", "kind": "risk", "x": 140, "y": 275, "r": 7},
    {"id": "High Myopia", "label": "High Myopia", "kind": "risk", "x": 265, "y": 515, "r": 7},
    {
        "id": "Blurred Vision",
        "label": "Blurred Vision",
        "kind": "symptom",
        "x": 160,
        "y": 395,
        "r": 7,
    },
    {"id": "Floaters", "label": "Floaters", "kind": "symptom", "x": 205, "y": 480, "r": 7},
    {"id": "Field Loss", "label": "Field Loss", "kind": "symptom", "x": 250, "y": 365, "r": 7},
    {
        "id": "Central Distortion",
        "label": "Central Distortion",
        "kind": "symptom",
        "x": 150,
        "y": 560,
        "r": 7,
    },
    {"id": "Glare", "label": "Glare", "kind": "symptom", "x": 295, "y": 440, "r": 7},
    {"id": "OCT", "label": "OCT", "kind": "test", "x": 835, "y": 95, "r": 7},
    {"id": "IOP", "label": "IOP", "kind": "test", "x": 650, "y": 85, "r": 7},
    {"id": "Visual Field", "label": "Visual Field", "kind": "test", "x": 735, "y": 80, "r": 7},
    {"id": "Slit Lamp", "label": "Slit Lamp", "kind": "test", "x": 535, "y": 165, "r": 7},
    {"id": "Fundus Exam", "label": "Fundus Exam", "kind": "test", "x": 935, "y": 125, "r": 7},
    {"id": "Macular OCT", "label": "Macular OCT", "kind": "test", "x": 990, "y": 305, "r": 7},
    {"id": "RNFL OCT", "label": "RNFL OCT", "kind": "test", "x": 700, "y": 145, "r": 7},
    {"id": "Amsler Grid", "label": "Amsler Grid", "kind": "test", "x": 1000, "y": 220, "r": 7},
]

GRAPH_EDGES = [
    ("RetinaScope", "Fundus Image"),
    ("RetinaScope", "Risk Factors"),
    ("RetinaScope", "Symptoms"),
    ("RetinaScope", "Clinical Tests"),
    ("RetinaScope", "ODIR Labels"),
    ("ODIR Labels", "Normal"),
    ("ODIR Labels", "Diabetic Retinopathy"),
    ("ODIR Labels", "Glaucoma"),
    ("ODIR Labels", "Cataract"),
    ("ODIR Labels", "AMD"),
    ("ODIR Labels", "Hypertensive Retinopathy"),
    ("ODIR Labels", "Pathologic Myopia"),
    ("ODIR Labels", "Other Disease"),
    ("Diabetes", "Diabetic Retinopathy"),
    ("High BP", "Hypertensive Retinopathy"),
    ("High BP", "Diabetic Retinopathy"),
    ("Age", "Cataract"),
    ("Age", "AMD"),
    ("Age", "Glaucoma"),
    ("Smoking", "AMD"),
    ("Family History", "Glaucoma"),
    ("High Myopia", "Pathologic Myopia"),
    ("High Myopia", "Glaucoma"),
    ("Blurred Vision", "Cataract"),
    ("Blurred Vision", "Diabetic Retinopathy"),
    ("Floaters", "Pathologic Myopia"),
    ("Field Loss", "Glaucoma"),
    ("Central Distortion", "AMD"),
    ("Glare", "Cataract"),
    ("OCT", "Diabetic Retinopathy"),
    ("OCT", "AMD"),
    ("IOP", "Glaucoma"),
    ("Visual Field", "Glaucoma"),
    ("Slit Lamp", "Cataract"),
    ("Fundus Exam", "Hypertensive Retinopathy"),
    ("Fundus Exam", "Diabetic Retinopathy"),
    ("Macular OCT", "AMD"),
    ("Macular OCT", "Diabetic Retinopathy"),
    ("RNFL OCT", "Glaucoma"),
    ("Amsler Grid", "AMD"),
]

GRAPH_NODE_LABELS = {node["id"]: node["label"] for node in GRAPH_NODES}
GRAPH_DISEASE_IDS = {
    node["label_code"]: node["id"] for node in GRAPH_NODES if node.get("label_code")
}
DISEASE_QUERY_TERMS = {
    "N": "正常眼底 无明显异常 常规筛查",
    "D": "糖尿病视网膜病变 糖网 黄斑水肿 飞蚊 眼底出血",
    "G": "青光眼 眼压升高 视野缺损 RNFL OCT",
    "C": "白内障 晶状体混浊 眩光 视物模糊 裂隙灯",
    "A": "AMD 年龄相关性黄斑变性 黄斑 视物变形 Amsler OCT",
    "H": "高血压视网膜病变 高血压 眼底出血 视盘水肿",
    "M": "病理性近视 高度近视 飞蚊 闪光 CNV OCT",
    "O": "其他眼病 眼底异常 转诊 复查",
}


def graph_neighbors(label: str) -> list[str]:
    disease_id = GRAPH_DISEASE_IDS.get(label)
    if not disease_id:
        return []
    neighbors = []
    for left, right in GRAPH_EDGES:
        if left == disease_id and right != "ODIR Labels":
            neighbors.append(GRAPH_NODE_LABELS.get(right, right))
        elif right == disease_id and left != "ODIR Labels":
            neighbors.append(GRAPH_NODE_LABELS.get(left, left))
    return neighbors


LABELS = ["N", "D", "G", "C", "A", "H", "M", "O"]
DISEASE_NAMES_ZH = dict(
    zip(
        LABELS,
        [
            "未见特定异常",
            "糖尿病视网膜病变",
            "青光眼",
            "白内障",
            "黄斑变性",
            "高血压视网膜病变",
            "病理性近视",
            "其他异常",
        ],
        strict=True,
    )
)

GRAPH_LABELS_ZH = {
    "Fundus Image": "眼底影像",
    "Risk Factors": "风险因素",
    "Symptoms": "症状",
    "Clinical Tests": "临床检查",
    "ODIR Labels": "疾病标签",
    "Diabetes": "糖尿病",
    "High BP": "高血压",
    "Age": "年龄",
    "Smoking": "吸烟",
    "Family History": "家族史",
    "High Myopia": "高度近视",
    "Blurred Vision": "视物模糊",
    "Floaters": "飞蚊",
    "Field Loss": "视野缺损",
    "Central Distortion": "视物变形",
    "Glare": "眩光",
    "IOP": "眼压",
    "Visual Field": "视野检查",
    "Slit Lamp": "裂隙灯",
    "Fundus Exam": "眼底检查",
    "Macular OCT": "黄斑 OCT",
    "RNFL OCT": "神经纤维 OCT",
    "Amsler Grid": "阿姆斯勒方格",
}
