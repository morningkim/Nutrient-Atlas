"""
맞춤 추천 엔진 v2
- 점수 기반 순위 제거 → 증상별 표 형식
- Knowledge Graph 기반 추천 (경로 탐색으로 "왜 좋은지" 설명)
- 고갈위험(DepletionRisk), 흡수율(Absorption) → + ~ +++ 등급
- 위험한 천연물 제거하지 않고, 주의 컬럼에 표시
"""

from dataclasses import dataclass, field
from typing import Optional

from src.data.natural_products_db import (
    NATURAL_PRODUCTS,
    build_symptom_to_products_map,
    build_condition_to_products_map,
    get_product_by_id,
)
from src.engine.safety_filter import SafetyFilter, Severity
from src.graph.knowledge_graph import NutrientKnowledgeGraph


# ============================================================
# 사용자 프로필 (Input Layer)
# ============================================================

@dataclass
class UserProfile:
    """사용자 문진 정보"""
    symptoms: list[str] = field(default_factory=list)
    drugs: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    lifestyle: dict = field(default_factory=dict)
    budget_won: int = 0
    preferred_form: str = ""
    age: int = 0
    gender: str = ""


# ============================================================
# 생활습관 → 영양소 고갈 요인 매핑
# ============================================================

LIFESTYLE_DEPLETION_MAP = {
    "흡연": [
        {"product_id": "NP008", "reason": "흡연이 비타민 C를 대량 소모", "level": 3},
    ],
    "음주": [
        {"product_id": "NP011", "reason": "알코올이 B군 비타민 흡수 방해 및 소모", "level": 3},
        {"product_id": "NP005", "reason": "알코올이 마그네슘 배출 촉진", "level": 2},
        {"product_id": "NP012", "reason": "간 보호를 위한 밀크씨슬 필요", "level": 2},
    ],
    "스트레스 높음": [
        {"product_id": "NP005", "reason": "스트레스가 마그네슘 소모 촉진", "level": 3},
        {"product_id": "NP007", "reason": "아슈와간다의 코르티솔 감소 효과", "level": 2},
        {"product_id": "NP011", "reason": "스트레스가 B군 비타민 소모 촉진", "level": 2},
    ],
    "운동 많음": [
        {"product_id": "NP005", "reason": "운동 시 마그네슘 소비 증가", "level": 2},
        {"product_id": "NP019", "reason": "크레아틴이 운동 수행능력 향상", "level": 2},
        {"product_id": "NP010", "reason": "땀으로 아연 손실", "level": 1},
    ],
    "수면 부족": [
        {"product_id": "NP005", "reason": "마그네슘이 수면 질 개선", "level": 3},
        {"product_id": "NP016", "reason": "타트체리의 천연 멜라토닌", "level": 2},
        {"product_id": "NP015", "reason": "발레리안의 수면 유도 효과", "level": 2},
    ],
    "채식주의": [
        {"product_id": "NP011", "reason": "B12는 동물성 식품에만 존재", "level": 3},
        {"product_id": "NP020", "reason": "비헴철 흡수율이 낮아 보충 필요", "level": 3},
        {"product_id": "NP010", "reason": "아연은 식물성 식품에서 흡수율 저하", "level": 2},
    ],
    "실내 생활": [
        {"product_id": "NP004", "reason": "햇볕 노출 부족으로 비타민 D 합성 불가", "level": 3},
    ],
    "디지털 기기 과다 사용": [
        {"product_id": "NP024", "reason": "블루라이트 노출로 루테인/제아잔틴 필요", "level": 3},
    ],
}


# ============================================================
# 복용 타이밍
# ============================================================

TIMING_RULES = {
    "NP001": "식후 (지용성, 식사와 함께)",
    "NP002": "식후 (지방과 함께 흡수율 3배)",
    "NP003": "아침 공복 (NAD+ 일주기 리듬)",
    "NP004": "식후 (지용성, 지방과 함께)",
    "NP005": "취침 전 (GABA → 수면 질 개선)",
    "NP006": "아침 공복 (위산 적을 때 생존율 최대)",
    "NP007": "취침 전 (코르티솔 감소 → 이완)",
    "NP008": "아침 (빈속 가능, 철분과 시너지)",
    "NP009": "식후 (지용성)",
    "NP010": "식후 (빈속 시 구역감)",
    "NP011": "아침 (에너지 대사 활성화)",
    "NP012": "식전 (빈속 시 흡수율 향상)",
    "NP013": "아침 (대사 활성화)",
    "NP014": "식간 (철분 흡수 방해 방지)",
    "NP015": "취침 30분 전 (수면 유도)",
    "NP016": "취침 전 (멜라토닌 함유)",
    "NP017": "식전 (혈당 조절 극대화)",
    "NP018": "식후 (위장 자극 최소화)",
    "NP019": "아무 때나 (꾸준함이 핵심)",
    "NP020": "아침 공복 (비타민C와 함께)",
    "NP021": "식후 (지용성, D3와 함께)",
    "NP022": "식간 (빈속 시 흡수율 향상)",
    "NP023": "식후 (지용성 지방산)",
    "NP024": "식후 (지용성, 지방과 함께)",
    "NP025": "아침 공복 (빈속 시 흡수율 최대)",
    "NP026": "식전 (혈당 조절)",
    "NP027": "아무 때나",
    "NP028": "식후 (위장 자극 방지)",
    "NP029": "아침 (메틸화 대사 활성화)",
    "NP030": "식후 (지방과 함께 흡수율 향상)",
}


# ============================================================
# 등급 변환 유틸리티
# ============================================================

def _bioavailability_grade(value: Optional[float]) -> str:
    """흡수율을 +/++/+++ 등급으로 변환한다."""
    if value is None:
        return "-"
    if value >= 0.40:
        return "+++"
    elif value >= 0.15:
        return "++"
    else:
        return "+"


def _depletion_grade(level: int) -> str:
    """고갈 위험도를 +/++/+++ 등급으로 변환한다."""
    return "+" * max(1, min(3, level))


def _evidence_grade(level: str) -> str:
    """근거 수준을 표시한다."""
    return {"A": "A (임상)", "B": "B (초기임상)", "C": "C (전임상)"}.get(level, level)


# ============================================================
# 추천 결과 데이터 구조
# ============================================================

@dataclass
class RecommendationRow:
    """추천 표의 한 행"""
    product_id: str
    product_name_ko: str
    product_name_en: str
    compound: str
    category: str
    evidence_level: str       # A/B/C
    evidence_display: str     # A (임상) 등
    absorption_grade: str     # +/++/+++
    absorption_pct: str       # 55% 등
    depletion_grade: str      # +/++/+++ 또는 "-"
    depletion_reason: str     # 고갈 이유
    caution_level: str        # "안전" / "주의" / "금기"
    caution_details: list[str]  # 주의사항 상세
    kg_paths: list[str]       # Knowledge Graph 경로 설명
    timing: str               # 복용 타이밍
    dosage_display: str       # 용량 표시
    source: str               # 매칭 출처 (증상/생활습관/Drug Mugger)


# ============================================================
# 추천 엔진 v2
# ============================================================

class RecommendationEngine:
    """Knowledge Graph 기반 맞춤 추천 엔진"""

    def __init__(self):
        self.symptom_map = build_symptom_to_products_map()
        self.condition_map = build_condition_to_products_map()
        self.safety_filter = SafetyFilter()
        self.kg = NutrientKnowledgeGraph()

    def recommend(self, profile: UserProfile) -> dict:
        """사용자 프로필 기반 추천 표를 생성한다."""

        # Step 1: 증상별 천연물 후보 수집 (KG 경로 탐색 포함)
        symptom_tables = {}
        for symptom in profile.symptoms:
            rows = self._build_target_table(symptom, profile, self.symptom_map)
            if rows:
                symptom_tables[symptom] = rows

        # Step 1b: 질환별 천연물 후보 수집
        condition_tables = {}
        for condition in profile.conditions:
            rows = self._build_target_table(condition, profile, self.condition_map)
            if rows:
                condition_tables[condition] = rows

        # Step 2: 생활습관 기반 추가 추천
        lifestyle_rows = self._build_lifestyle_table(profile)

        # Step 3: Drug Mugger 추천
        mugger_rows = self._build_mugger_table(profile)

        return {
            "symptom_tables": symptom_tables,
            "condition_tables": condition_tables,
            "lifestyle_table": lifestyle_rows,
            "mugger_table": mugger_rows,
            "summary": {
                "symptoms_count": len(symptom_tables),
                "conditions_count": len(condition_tables),
                "total_products": len({
                    r.product_id
                    for tables in [symptom_tables, condition_tables]
                    for rows in tables.values() for r in rows
                }),
                "lifestyle_products": len(lifestyle_rows),
                "mugger_products": len(mugger_rows),
            },
        }

    def _build_target_table(
        self, target: str, profile: UserProfile, target_map: dict
    ) -> list[RecommendationRow]:
        """증상 또는 질환 하나에 대한 추천 표를 생성한다."""
        matches = target_map.get(target, [])
        if not matches:
            return []

        # Safety 정보 사전 조회
        all_ids = [m["product_id"] for m in matches]
        safety_result = self.safety_filter.run_full_check(
            drugs=profile.drugs,
            conditions=profile.conditions,
            supplement_ids=all_ids,
        )

        # 경고를 product_id별로 정리
        alerts_by_supplement = {}
        for alert in safety_result["alerts"]:
            name = alert.supplement
            if name not in alerts_by_supplement:
                alerts_by_supplement[name] = []
            alerts_by_supplement[name].append(alert)

        rows = []
        seen_ids = set()
        for match in matches:
            pid = match["product_id"]
            if pid in seen_ids:
                continue
            seen_ids.add(pid)

            product = get_product_by_id(pid)
            if not product:
                continue

            # 흡수율 등급
            bioavail = match.get("bioavailability")
            absorption_grade = _bioavailability_grade(bioavail)
            absorption_pct = f"{bioavail*100:.0f}%" if bioavail else "-"

            # 고갈 위험 (생활습관 기반)
            dep_grade, dep_reason = self._get_depletion_info(pid, profile)

            # Safety 주의 정보 (제거하지 않고 표시만)
            caution_level, caution_details = self._get_caution_info(
                product["name_ko"], alerts_by_supplement, product.get("cautions", [])
            )

            # Knowledge Graph 경로 탐색
            kg_paths = self._get_kg_paths(target, pid)

            # 용량 표시
            dosage = product.get("dosage", {})
            typical = dosage.get("typical_mg")
            dosage_display = f"{typical}mg/일" if typical else "-"

            rows.append(RecommendationRow(
                product_id=pid,
                product_name_ko=product["name_ko"],
                product_name_en=product["name_en"],
                compound=match["compound"],
                category=product["category"],
                evidence_level=product["evidence_level"],
                evidence_display=_evidence_grade(product["evidence_level"]),
                absorption_grade=absorption_grade,
                absorption_pct=absorption_pct,
                depletion_grade=dep_grade,
                depletion_reason=dep_reason,
                caution_level=caution_level,
                caution_details=caution_details,
                kg_paths=kg_paths,
                timing=TIMING_RULES.get(pid, "-"),
                dosage_display=dosage_display,
                source="증상",
            ))

        # 근거 수준 A → B → C 순 정렬
        level_order = {"A": 0, "B": 1, "C": 2}
        rows.sort(key=lambda r: level_order.get(r.evidence_level, 9))

        return rows

    def _build_lifestyle_table(self, profile: UserProfile) -> list[RecommendationRow]:
        """생활습관 기반 추천 표를 생성한다."""
        rows = []
        seen_ids = set()
        factors = profile.lifestyle.get("factors", [])

        for factor in factors:
            items = LIFESTYLE_DEPLETION_MAP.get(factor, [])
            for item in items:
                pid = item["product_id"]
                if pid in seen_ids:
                    continue
                seen_ids.add(pid)

                product = get_product_by_id(pid)
                if not product:
                    continue

                compound_data = product["active_compounds"][0]
                bioavail = compound_data.get("oral_bioavailability")

                # Safety 정보
                safety_result = self.safety_filter.run_full_check(
                    drugs=profile.drugs,
                    conditions=profile.conditions,
                    supplement_ids=[pid],
                )
                alerts_by_supplement = {}
                for alert in safety_result["alerts"]:
                    if alert.supplement not in alerts_by_supplement:
                        alerts_by_supplement[alert.supplement] = []
                    alerts_by_supplement[alert.supplement].append(alert)

                caution_level, caution_details = self._get_caution_info(
                    product["name_ko"], alerts_by_supplement, product.get("cautions", [])
                )

                dosage = product.get("dosage", {})
                typical = dosage.get("typical_mg")

                rows.append(RecommendationRow(
                    product_id=pid,
                    product_name_ko=product["name_ko"],
                    product_name_en=product["name_en"],
                    compound=compound_data["name"],
                    category=product["category"],
                    evidence_level=product["evidence_level"],
                    evidence_display=_evidence_grade(product["evidence_level"]),
                    absorption_grade=_bioavailability_grade(bioavail),
                    absorption_pct=f"{bioavail*100:.0f}%" if bioavail else "-",
                    depletion_grade=_depletion_grade(item["level"]),
                    depletion_reason=f"{factor}: {item['reason']}",
                    caution_level=caution_level,
                    caution_details=caution_details,
                    kg_paths=[],
                    timing=TIMING_RULES.get(pid, "-"),
                    dosage_display=f"{typical}mg/일" if typical else "-",
                    source=f"생활습관({factor})",
                ))

        return rows

    def _build_mugger_table(self, profile: UserProfile) -> list[RecommendationRow]:
        """Drug Mugger 추천 표를 생성한다."""
        mugger_alerts = self.safety_filter.get_drug_mugger_recommendations(profile.drugs)
        rows = []

        for alert in mugger_alerts:
            # supplement 이름으로 product 찾기
            for product in NATURAL_PRODUCTS:
                if product["name_ko"] in alert.supplement or alert.supplement in product["name_ko"]:
                    compound_data = product["active_compounds"][0]
                    bioavail = compound_data.get("oral_bioavailability")
                    dosage = product.get("dosage", {})
                    typical = dosage.get("typical_mg")

                    rows.append(RecommendationRow(
                        product_id=product["id"],
                        product_name_ko=product["name_ko"],
                        product_name_en=product["name_en"],
                        compound=compound_data["name"],
                        category=product["category"],
                        evidence_level=product["evidence_level"],
                        evidence_display=_evidence_grade(product["evidence_level"]),
                        absorption_grade=_bioavailability_grade(bioavail),
                        absorption_pct=f"{bioavail*100:.0f}%" if bioavail else "-",
                        depletion_grade="+++",
                        depletion_reason=f"{alert.drug_or_condition}이(가) {alert.supplement} 고갈시킴",
                        caution_level="안전",
                        caution_details=[],
                        kg_paths=[],
                        timing=TIMING_RULES.get(product["id"], "-"),
                        dosage_display=f"{typical}mg/일" if typical else "-",
                        source=f"Drug Mugger ({alert.drug_or_condition})",
                    ))
                    break

        return rows

    def _get_depletion_info(self, product_id: str, profile: UserProfile) -> tuple[str, str]:
        """생활습관 기반 고갈 위험 정보를 반환한다."""
        factors = profile.lifestyle.get("factors", [])
        max_level = 0
        reasons = []

        for factor in factors:
            items = LIFESTYLE_DEPLETION_MAP.get(factor, [])
            for item in items:
                if item["product_id"] == product_id:
                    if item["level"] > max_level:
                        max_level = item["level"]
                    reasons.append(f"{factor}: {item['reason']}")

        if max_level == 0:
            return "-", ""

        return _depletion_grade(max_level), "; ".join(reasons)

    def _get_caution_info(
        self,
        product_name: str,
        alerts_by_supplement: dict,
        general_cautions: list[str],
    ) -> tuple[str, list[str]]:
        """주의사항 정보를 반환한다. 제거하지 않고 표시만."""
        details = []
        max_severity = "안전"

        # Safety Filter 경고
        if product_name in alerts_by_supplement:
            for alert in alerts_by_supplement[product_name]:
                if alert.severity == Severity.BANNED:
                    max_severity = "금기"
                    details.append(f"[금기] {alert.drug_or_condition}: {alert.description}")
                elif alert.severity == Severity.CAUTION:
                    if max_severity != "금기":
                        max_severity = "주의"
                    details.append(f"[주의] {alert.drug_or_condition}: {alert.description}")

        # 일반 주의사항 (약물/질환 무관한 기본 주의사항)
        for caution in general_cautions:
            details.append(f"[참고] {caution}")

        return max_severity, details

    def _get_kg_paths(self, symptom: str, product_id: str) -> list[str]:
        """Knowledge Graph에서 증상→천연물 경로를 찾아 설명 문자열로 반환한다."""
        # KG 내부 노드 ID로 직접 서브그래프 기반 탐색
        symptom_node = f"symptom:{symptom}"
        product_node = f"product:{product_id}"
        G = self.kg.graph

        if not G.has_node(symptom_node) or not G.has_node(product_node):
            return []

        import networkx as nx
        reverse_graph = G.reverse()
        result = []
        try:
            for path in nx.all_simple_paths(reverse_graph, symptom_node, product_node, cutoff=4):
                clean_path = []
                for node_id in path:
                    label = G.nodes[node_id].get("label", node_id)
                    clean_path.append(label)
                result.append(" → ".join(clean_path))
                if len(result) >= 3:
                    break
        except nx.NetworkXNoPath:
            pass

        return result


if __name__ == "__main__":
    profile = UserProfile(
        symptoms=["불면증", "피로", "관절염"],
        drugs=["메트포르민"],
        conditions=[],
        lifestyle={"factors": ["스트레스 높음", "실내 생활"]},
        age=45,
        gender="남성",
    )

    engine = RecommendationEngine()
    result = engine.recommend(profile)

    print("=== Nutrient Atlas v2 ===")
    print(f"Profile: {profile.age}세 {profile.gender}")
    print(f"Symptoms: {', '.join(profile.symptoms)}")
    print(f"Drugs: {', '.join(profile.drugs)}")
    print(f"Lifestyle: {', '.join(profile.lifestyle.get('factors', []))}")
    print()

    for symptom, rows in result["symptom_tables"].items():
        print(f"\n--- [{symptom}] ---")
        print(f"{'천연물':<12} {'성분':<25} {'근거':<12} {'흡수율':<8} {'고갈위험':<8} {'주의':<6}")
        print("-" * 80)
        for r in rows:
            print(f"{r.product_name_ko:<12} {r.compound:<25} {r.evidence_display:<12} {r.absorption_grade:<8} {r.depletion_grade:<8} {r.caution_level:<6}")
            if r.kg_paths:
                for path in r.kg_paths[:1]:
                    print(f"  KG: {path}")
            if r.caution_details:
                for detail in r.caution_details[:1]:
                    print(f"  {detail}")

    if result["lifestyle_table"]:
        print(f"\n--- [생활습관 기반] ---")
        for r in result["lifestyle_table"]:
            print(f"{r.product_name_ko:<12} {r.depletion_grade:<8} {r.depletion_reason}")

    if result["mugger_table"]:
        print(f"\n--- [Drug Mugger] ---")
        for r in result["mugger_table"]:
            print(f"{r.product_name_ko:<12} {r.depletion_reason}")
