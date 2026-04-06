"""
약물 상호작용 Safety Filter (Safety Firewall)
- 전략서 Phase 2 Processing Layer ① Safety Firewall
- 약물-천연물 상호작용 데이터베이스
- Drug Mugger (약물이 고갈시키는 영양소) 보정
- CYP450 효소 기반 상호작용 감지
"""

from dataclasses import dataclass, field
from enum import Enum


class Severity(Enum):
    """상호작용 심각도"""
    BANNED = "BANNED"       # 절대 금기 (빨간색)
    CAUTION = "CAUTION"     # 주의 필요 (노란색)
    MONITOR = "MONITOR"     # 모니터링 권장 (파란색)


class InteractionType(Enum):
    """상호작용 유형"""
    DRUG_HERB = "약물-천연물 상호작용"
    DISEASE_CONTRA = "질환 금기"
    DRUG_MUGGER = "약물에 의한 영양소 고갈"
    NUTRIENT_OVERLAP = "영양소 과잉 (UL 초과)"


@dataclass
class SafetyAlert:
    """안전성 경고 하나를 표현"""
    severity: Severity
    interaction_type: InteractionType
    drug_or_condition: str
    supplement: str
    description: str
    recommendation: str
    evidence_source: str = ""


# ============================================================
# 약물-천연물 상호작용 데이터베이스
# 4대 약물군(혈압/당뇨/고지혈증/항응고제) + 주요 약물
# ============================================================

DRUG_HERB_INTERACTIONS: list[dict] = [
    # === 항응고제 (Warfarin) ===
    {
        "drug": "와파린",
        "drug_en": "Warfarin",
        "drug_class": "항응고제",
        "banned_supplements": [
            {"name": "은행잎 추출물", "id": "NP030", "reason": "혈소판 응집 억제 → 출혈 위험 배가"},
            {"name": "비타민 K2", "id": "NP021", "reason": "비타민 K가 와파린 효과 직접 상쇄"},
        ],
        "caution_supplements": [
            {"name": "오메가-3", "id": "NP002", "reason": "고용량(>3g) 시 출혈 위험 증가"},
            {"name": "강황", "id": "NP001", "reason": "항혈소판 작용 → 출혈 위험"},
            {"name": "레스베라트롤", "id": "NP013", "reason": "CYP 효소 영향 → 약물 농도 변화"},
            {"name": "글루코사민", "id": "NP018", "reason": "INR 수치 상승 보고"},
            {"name": "코엔자임 Q10", "id": "NP009", "reason": "비타민 K 유사 구조 → 와파린 효과 감소"},
            {"name": "감마리놀렌산", "id": "NP023", "reason": "항혈소판 작용"},
        ],
    },
    # === 혈압약 (ACE 억제제/ARB/칼슘채널차단제) ===
    {
        "drug": "혈압약 (ACE억제제/ARB)",
        "drug_en": "Antihypertensives",
        "drug_class": "혈압강하제",
        "banned_supplements": [],
        "caution_supplements": [
            {"name": "코엔자임 Q10", "id": "NP009", "reason": "추가 혈압 강하 → 저혈압 위험"},
            {"name": "마그네슘", "id": "NP005", "reason": "추가 혈압 강하 효과"},
            {"name": "오메가-3", "id": "NP002", "reason": "고용량 시 혈압 추가 감소"},
        ],
    },
    # === 당뇨약 (메트포르민/설폰요소제/인슐린) ===
    {
        "drug": "메트포르민",
        "drug_en": "Metformin",
        "drug_class": "당뇨약",
        "banned_supplements": [],
        "caution_supplements": [
            {"name": "베르베린", "id": "NP017", "reason": "메트포르민과 유사 기전 → 저혈당 위험"},
            {"name": "여주", "id": "NP026", "reason": "추가 혈당 강하 → 저혈당"},
            {"name": "밀크씨슬", "id": "NP012", "reason": "혈당 강하 효과 → 용량 조절 필요"},
        ],
        "drug_mugger": [
            {"nutrient": "비타민 B12", "id": "NP011", "reason": "메트포르민이 B12 흡수를 장기적으로 억제"},
            {"nutrient": "코엔자임 Q10", "id": "NP009", "reason": "미토콘드리아 기능 감소 가능"},
        ],
    },
    {
        "drug": "인슐린",
        "drug_en": "Insulin",
        "drug_class": "당뇨약",
        "banned_supplements": [],
        "caution_supplements": [
            {"name": "베르베린", "id": "NP017", "reason": "인슐린 감수성 증가 → 심한 저혈당"},
            {"name": "여주", "id": "NP026", "reason": "추가 혈당 강하"},
            {"name": "크레아틴", "id": "NP019", "reason": "크레아티닌 수치 변화 → 신기능 혼동"},
        ],
    },
    # === 고지혈증약 (스타틴) ===
    {
        "drug": "스타틴",
        "drug_en": "Statins",
        "drug_class": "고지혈증약",
        "banned_supplements": [],
        "caution_supplements": [
            {"name": "녹차 추출물", "id": "NP014", "reason": "간독성 중복 위험"},
            {"name": "베르베린", "id": "NP017", "reason": "CYP3A4 억제 → 스타틴 혈중 농도 상승"},
        ],
        "drug_mugger": [
            {"nutrient": "코엔자임 Q10", "id": "NP009", "reason": "스타틴이 CoQ10 합성 경로(메발론산)를 차단"},
        ],
    },
    # === 항우울제 (SSRI) ===
    {
        "drug": "SSRI (항우울제)",
        "drug_en": "SSRIs",
        "drug_class": "항우울제",
        "banned_supplements": [
            {"name": "SAMe", "id": "NP025", "reason": "세로토닌 증후군 위험 (세로토닌 과잉)"},
        ],
        "caution_supplements": [
            {"name": "오메가-3", "id": "NP002", "reason": "세로토닌 경로 영향 (대부분 안전하나 모니터링)"},
        ],
    },
    # === 갑상선약 (레보티록신) ===
    {
        "drug": "레보티록신",
        "drug_en": "Levothyroxine",
        "drug_class": "갑상선약",
        "banned_supplements": [],
        "caution_supplements": [
            {"name": "철분", "id": "NP020", "reason": "흡수 방해 → 최소 4시간 간격"},
            {"name": "마그네슘", "id": "NP005", "reason": "흡수 방해 → 최소 4시간 간격"},
            {"name": "아슈와간다", "id": "NP007", "reason": "갑상선 기능 항진 가능"},
        ],
    },
    # === 면역억제제 ===
    {
        "drug": "면역억제제",
        "drug_en": "Immunosuppressants",
        "drug_class": "면역억제제",
        "banned_supplements": [
            {"name": "엘더베리", "id": "NP027", "reason": "면역 자극 → 면역억제제 효과 상쇄"},
        ],
        "caution_supplements": [
            {"name": "프로바이오틱스", "id": "NP006", "reason": "면역 저하 환자 감염 위험"},
            {"name": "아슈와간다", "id": "NP007", "reason": "면역 자극 가능"},
        ],
    },
    # === 진정제/수면제 ===
    {
        "drug": "벤조디아제핀 (수면제/항불안제)",
        "drug_en": "Benzodiazepines",
        "drug_class": "진정제",
        "banned_supplements": [],
        "caution_supplements": [
            {"name": "발레리안", "id": "NP015", "reason": "GABA 작용 중복 → 과진정"},
            {"name": "마그네슘", "id": "NP005", "reason": "GABA 수용체 작용 → 과진정 위험"},
            {"name": "아슈와간다", "id": "NP007", "reason": "진정 효과 합산"},
        ],
    },
]


# ============================================================
# 질환 금기 데이터베이스
# ============================================================

DISEASE_CONTRAINDICATIONS: list[dict] = [
    {
        "condition": "활성 암 (치료 중)",
        "condition_en": "Active cancer",
        "banned_supplements": [
            {"name": "NMN", "id": "NP003", "reason": "NAD+ 증가가 종양 세포 성장 촉진 가능"},
        ],
        "caution_supplements": [
            {"name": "엘더베리", "id": "NP027", "reason": "면역 자극이 특정 암에서 양날의 검"},
        ],
    },
    {
        "condition": "신장 질환",
        "condition_en": "Kidney disease",
        "banned_supplements": [
            {"name": "마그네슘", "id": "NP005", "reason": "신장 배출 불가 → 고마그네슘혈증"},
        ],
        "caution_supplements": [
            {"name": "크레아틴", "id": "NP019", "reason": "크레아티닌 상승 → 신기능 모니터링 필수"},
            {"name": "비타민 D", "id": "NP004", "reason": "칼슘 대사 이상 → 전문의 감독 하에만"},
            {"name": "TMG", "id": "NP029", "reason": "신장 배출 부담"},
        ],
    },
    {
        "condition": "간 질환",
        "condition_en": "Liver disease",
        "banned_supplements": [
            {"name": "녹차 추출물", "id": "NP014", "reason": "고용량 EGCG 간독성 보고"},
        ],
        "caution_supplements": [
            {"name": "철분", "id": "NP020", "reason": "간 축적 위험"},
            {"name": "비타민 A", "id": None, "reason": "지용성 → 간 축적 독성"},
        ],
    },
    {
        "condition": "자가면역 질환",
        "condition_en": "Autoimmune disease",
        "banned_supplements": [],
        "caution_supplements": [
            {"name": "엘더베리", "id": "NP027", "reason": "면역 자극 → 자가면역 악화 가능"},
            {"name": "아슈와간다", "id": "NP007", "reason": "면역 조절 효과 → 예측 불가"},
            {"name": "프로바이오틱스", "id": "NP006", "reason": "면역 조절 → 전문의 상담 권장"},
        ],
    },
    {
        "condition": "임신/수유",
        "condition_en": "Pregnancy/Lactation",
        "banned_supplements": [
            {"name": "아슈와간다", "id": "NP007", "reason": "자궁 수축 유발 가능"},
            {"name": "여주", "id": "NP026", "reason": "자궁 수축 유발 가능"},
            {"name": "베르베린", "id": "NP017", "reason": "태반 통과 → 태아 독성 우려"},
        ],
        "caution_supplements": [
            {"name": "비타민 A", "id": None, "reason": "과량 시 기형 유발"},
        ],
    },
    {
        "condition": "담석/담도 질환",
        "condition_en": "Gallbladder disease",
        "banned_supplements": [
            {"name": "강황", "id": "NP001", "reason": "담즙 분비 촉진 → 담석 이동 유발"},
        ],
        "caution_supplements": [],
    },
    {
        "condition": "혈색소침착증 (헤모크로마토시스)",
        "condition_en": "Hemochromatosis",
        "banned_supplements": [
            {"name": "철분", "id": "NP020", "reason": "철분 과잉 축적 → 장기 손상"},
            {"name": "비타민 C", "id": "NP008", "reason": "철분 흡수 촉진 → 철분 과잉 악화"},
        ],
        "caution_supplements": [],
    },
]


# ============================================================
# Safety Filter 엔진
# ============================================================

class SafetyFilter:
    """약물 상호작용 및 질환 금기 필터링 엔진"""

    def __init__(self):
        self.drug_interactions = DRUG_HERB_INTERACTIONS
        self.disease_contraindications = DISEASE_CONTRAINDICATIONS

    def check_drug_interactions(
        self,
        drugs: list[str],
        supplement_ids: list[str],
    ) -> list[SafetyAlert]:
        """복용 약물과 추천 보충제 간 상호작용을 검사한다."""
        alerts = []

        for drug_entry in self.drug_interactions:
            drug_name = drug_entry["drug"]
            drug_name_en = drug_entry["drug_en"].lower()
            drug_class = drug_entry["drug_class"]

            # 사용자 약물 목록에 해당 약물이 있는지 확인
            drug_matched = False
            for user_drug in drugs:
                user_drug_lower = user_drug.lower()
                if (drug_name in user_drug or
                    drug_name_en in user_drug_lower or
                    drug_class in user_drug):
                    drug_matched = True
                    break

            if not drug_matched:
                continue

            # BANNED 체크
            for banned in drug_entry.get("banned_supplements", []):
                if banned["id"] in supplement_ids:
                    alerts.append(SafetyAlert(
                        severity=Severity.BANNED,
                        interaction_type=InteractionType.DRUG_HERB,
                        drug_or_condition=drug_name,
                        supplement=banned["name"],
                        description=banned["reason"],
                        recommendation=f"{banned['name']}을(를) 추천 목록에서 제거하세요.",
                    ))

            # CAUTION 체크
            for caution in drug_entry.get("caution_supplements", []):
                if caution["id"] in supplement_ids:
                    alerts.append(SafetyAlert(
                        severity=Severity.CAUTION,
                        interaction_type=InteractionType.DRUG_HERB,
                        drug_or_condition=drug_name,
                        supplement=caution["name"],
                        description=caution["reason"],
                        recommendation=f"{caution['name']} 복용 시 의사와 상담하세요.",
                    ))

        return alerts

    def check_disease_contraindications(
        self,
        conditions: list[str],
        supplement_ids: list[str],
    ) -> list[SafetyAlert]:
        """기저질환과 추천 보충제 간 금기를 검사한다."""
        alerts = []

        for disease_entry in self.disease_contraindications:
            condition_name = disease_entry["condition"]
            condition_en = disease_entry["condition_en"].lower()

            # 사용자 질환 매칭
            condition_matched = False
            for user_cond in conditions:
                user_cond_lower = user_cond.lower()
                if (condition_name in user_cond or
                    condition_en in user_cond_lower):
                    condition_matched = True
                    break

            if not condition_matched:
                continue

            # BANNED
            for banned in disease_entry.get("banned_supplements", []):
                if banned["id"] and banned["id"] in supplement_ids:
                    alerts.append(SafetyAlert(
                        severity=Severity.BANNED,
                        interaction_type=InteractionType.DISEASE_CONTRA,
                        drug_or_condition=condition_name,
                        supplement=banned["name"],
                        description=banned["reason"],
                        recommendation=f"{banned['name']}은(는) {condition_name} 환자에게 금기입니다.",
                    ))

            # CAUTION
            for caution in disease_entry.get("caution_supplements", []):
                if caution["id"] and caution["id"] in supplement_ids:
                    alerts.append(SafetyAlert(
                        severity=Severity.CAUTION,
                        interaction_type=InteractionType.DISEASE_CONTRA,
                        drug_or_condition=condition_name,
                        supplement=caution["name"],
                        description=caution["reason"],
                        recommendation=f"{caution['name']} 복용 전 전문의 상담 필요.",
                    ))

        return alerts

    def get_drug_mugger_recommendations(
        self,
        drugs: list[str],
    ) -> list[SafetyAlert]:
        """약물이 고갈시키는 영양소를 추가 추천한다."""
        alerts = []

        for drug_entry in self.drug_interactions:
            drug_name = drug_entry["drug"]
            drug_name_en = drug_entry["drug_en"].lower()
            drug_class = drug_entry["drug_class"]

            drug_matched = False
            for user_drug in drugs:
                user_drug_lower = user_drug.lower()
                if (drug_name in user_drug or
                    drug_name_en in user_drug_lower or
                    drug_class in user_drug):
                    drug_matched = True
                    break

            if not drug_matched:
                continue

            for mugger in drug_entry.get("drug_mugger", []):
                alerts.append(SafetyAlert(
                    severity=Severity.MONITOR,
                    interaction_type=InteractionType.DRUG_MUGGER,
                    drug_or_condition=drug_name,
                    supplement=mugger["nutrient"],
                    description=mugger["reason"],
                    recommendation=f"{drug_name} 복용 중이므로 {mugger['nutrient']} 보충을 고려하세요.",
                ))

        return alerts

    def run_full_check(
        self,
        drugs: list[str],
        conditions: list[str],
        supplement_ids: list[str],
    ) -> dict:
        """전체 안전성 검사를 실행한다."""
        drug_alerts = self.check_drug_interactions(drugs, supplement_ids)
        disease_alerts = self.check_disease_contraindications(conditions, supplement_ids)
        mugger_alerts = self.get_drug_mugger_recommendations(drugs)

        # BANNED인 보충제 ID 수집
        banned_ids = set()
        for alert in drug_alerts + disease_alerts:
            if alert.severity == Severity.BANNED:
                # 보충제 이름으로 ID 역조회
                for drug_entry in self.drug_interactions:
                    for banned in drug_entry.get("banned_supplements", []):
                        if banned["name"] == alert.supplement:
                            banned_ids.add(banned["id"])
                for disease_entry in self.disease_contraindications:
                    for banned in disease_entry.get("banned_supplements", []):
                        if banned.get("id") and banned["name"] == alert.supplement:
                            banned_ids.add(banned["id"])

        # 안전한 보충제 목록 (BANNED 제거)
        safe_supplement_ids = [sid for sid in supplement_ids if sid not in banned_ids]

        return {
            "alerts": drug_alerts + disease_alerts,
            "drug_mugger_recommendations": mugger_alerts,
            "banned_supplement_ids": list(banned_ids),
            "safe_supplement_ids": safe_supplement_ids,
            "summary": {
                "total_alerts": len(drug_alerts) + len(disease_alerts),
                "banned_count": len(banned_ids),
                "caution_count": sum(
                    1 for a in drug_alerts + disease_alerts
                    if a.severity == Severity.CAUTION
                ),
                "mugger_recommendations": len(mugger_alerts),
            },
        }


if __name__ == "__main__":
    sf = SafetyFilter()

    # 테스트 시나리오: 와파린 복용 + 신장 질환 환자
    print("=== Safety Filter 테스트 ===")
    print("시나리오: 와파린 복용 + 신장 질환 환자")
    print("추천 후보: 오메가-3, 은행잎, 마그네슘, 비타민K2, 코엔자임Q10, NMN\n")

    result = sf.run_full_check(
        drugs=["와파린"],
        conditions=["신장 질환"],
        supplement_ids=["NP002", "NP030", "NP005", "NP021", "NP009", "NP003"],
    )

    print(f"[요약] 총 경고: {result['summary']['total_alerts']}건")
    print(f"  - 금기(BANNED): {result['summary']['banned_count']}건")
    print(f"  - 주의(CAUTION): {result['summary']['caution_count']}건")
    print(f"  - Drug Mugger 추천: {result['summary']['mugger_recommendations']}건")

    print(f"\n[금기 보충제]: {result['banned_supplement_ids']}")
    print(f"[안전한 보충제]: {result['safe_supplement_ids']}")

    print("\n--- 상세 경고 ---")
    for alert in result["alerts"]:
        icon = "[X]" if alert.severity == Severity.BANNED else "[!]"
        print(f"{icon} [{alert.severity.value}] {alert.supplement}")
        print(f"   원인: {alert.drug_or_condition} - {alert.description}")
        print(f"   권고: {alert.recommendation}")
        print()

    print("--- Drug Mugger 추천 ---")
    for alert in result["drug_mugger_recommendations"]:
        print(f"[+] {alert.supplement}: {alert.description}")
        print(f"   -> {alert.recommendation}")
