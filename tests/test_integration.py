"""
Nutrient Atlas 통합 테스트 v2
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data.natural_products_db import (
    NATURAL_PRODUCTS,
    build_symptom_to_products_map,
    build_condition_to_products_map,
    build_mechanism_map,
    get_product_by_id,
    get_product_by_name,
    CONDITIONS_SET,
    SYMPTOMS_SET,
)
from src.data.pubmed_collector import search_pubmed, fetch_articles
from src.engine.safety_filter import SafetyFilter, Severity
from src.engine.recommendation_engine import RecommendationEngine, UserProfile
from src.graph.knowledge_graph import NutrientKnowledgeGraph


def test_natural_products_db():
    print("=== Test: Natural Products DB ===")
    assert len(NATURAL_PRODUCTS) == 30

    # 증상/질환 분리 확인
    symptom_map = build_symptom_to_products_map()
    condition_map = build_condition_to_products_map()
    assert len(symptom_map) > 30, f"Symptoms: {len(symptom_map)}"
    assert len(condition_map) > 15, f"Conditions: {len(condition_map)}"

    # 증상 맵에 질환이 없는지 확인
    for key in symptom_map:
        assert key not in CONDITIONS_SET, f"'{key}' is a condition but in symptom_map"
    # 질환 맵에 증상이 없는지 확인
    for key in condition_map:
        assert key not in SYMPTOMS_SET, f"'{key}' is a symptom but in condition_map"

    assert "불면증" in symptom_map
    assert "피로" in symptom_map
    assert "제2형 당뇨" in condition_map
    assert "골관절염" in condition_map

    product = get_product_by_id("NP001")
    assert product is not None and product["name_ko"] == "강황"
    print(f"  PASSED: symptoms={len(symptom_map)}, conditions={len(condition_map)}, no overlap")
    return True


def test_pubmed_collector():
    print("=== Test: PubMed Collector ===")
    pmids = search_pubmed('"curcumin" AND supplement', max_results=3)
    assert len(pmids) > 0
    articles = fetch_articles(pmids[:2])
    assert len(articles) > 0
    assert "pmid" in articles[0]
    print(f"  PASSED: {len(articles)} articles fetched")
    return True


def test_safety_filter():
    print("=== Test: Safety Filter ===")
    sf = SafetyFilter()

    # 와파린 + 은행잎 = BANNED
    r = sf.run_full_check(["와파린"], [], ["NP030"])
    assert "NP030" in r["banned_supplement_ids"]

    # 메트포르민 → B12 Drug Mugger
    mugger = sf.get_drug_mugger_recommendations(["메트포르민"])
    assert any("B12" in a.supplement for a in mugger)

    # 신장 질환 + 마그네슘 = BANNED
    r = sf.run_full_check([], ["신장 질환"], ["NP005"])
    assert "NP005" in r["banned_supplement_ids"]

    # 임신 + 아슈와간다 = BANNED
    r = sf.run_full_check([], ["임신/수유"], ["NP007"])
    assert "NP007" in r["banned_supplement_ids"]

    # SSRI + SAMe = BANNED
    r = sf.run_full_check(["SSRI (항우울제)"], [], ["NP025"])
    assert "NP025" in r["banned_supplement_ids"]

    print("  PASSED: 5 safety scenarios")
    return True


def test_recommendation_engine_v2():
    print("=== Test: Recommendation Engine v2 ===")
    engine = RecommendationEngine()

    # 시나리오 1: 기본 추천 (표 형식 확인)
    profile = UserProfile(
        symptoms=["불면증", "피로"],
        drugs=[],
        conditions=[],
        lifestyle={"factors": ["스트레스 높음"]},
    )
    result = engine.recommend(profile)

    assert "symptom_tables" in result
    assert "불면증" in result["symptom_tables"]
    assert "피로" in result["symptom_tables"]
    assert len(result["symptom_tables"]["불면증"]) > 0

    # 표 행에 필수 필드가 있는지 확인
    row = result["symptom_tables"]["불면증"][0]
    assert hasattr(row, "absorption_grade")
    assert hasattr(row, "depletion_grade")
    assert hasattr(row, "caution_level")
    assert hasattr(row, "kg_paths")
    assert row.absorption_grade in ("+", "++", "+++", "-")

    # 시나리오 2: 금기 천연물이 제거되지 않고 표시되는지 확인
    profile2 = UserProfile(
        symptoms=["불면증"],
        drugs=["와파린"],
        conditions=["신장 질환"],
        lifestyle={"factors": []},
    )
    result2 = engine.recommend(profile2)
    rows = result2["symptom_tables"]["불면증"]
    product_ids = [r.product_id for r in rows]

    # 마그네슘(NP005)이 금기이지만 여전히 표에 존재해야 함
    assert "NP005" in product_ids, "Banned products should NOT be removed, just marked"
    mg_row = [r for r in rows if r.product_id == "NP005"][0]
    assert mg_row.caution_level == "금기", "Should be marked as 금기"

    # 시나리오 3: KG 경로가 포함되는지 확인
    has_kg = any(len(r.kg_paths) > 0 for r in rows)
    assert has_kg, "At least some rows should have KG paths"

    # 시나리오 4: 생활습관 추천
    profile3 = UserProfile(
        symptoms=[],
        drugs=[],
        conditions=[],
        lifestyle={"factors": ["채식주의", "실내 생활"]},
    )
    result3 = engine.recommend(profile3)
    assert len(result3["lifestyle_table"]) > 0

    # 시나리오 5: Drug Mugger
    profile4 = UserProfile(
        symptoms=["피로"],
        drugs=["메트포르민"],
        conditions=[],
        lifestyle={"factors": []},
    )
    result4 = engine.recommend(profile4)
    assert len(result4["mugger_table"]) > 0

    # 시나리오 6: 질환별 추천 (condition_tables)
    profile5 = UserProfile(
        symptoms=[],
        drugs=[],
        conditions=[],  # safety conditions
        lifestyle={"factors": []},
    )
    # condition_map에서 직접 조회
    cond_rows = engine._build_target_table("제2형 당뇨", profile5, engine.condition_map)
    assert len(cond_rows) > 0, "Should find products for 제2형 당뇨"

    # 시나리오 7: 근거 수준 A가 B보다 먼저 정렬되는지
    rows_sorted = result["symptom_tables"]["불면증"]
    levels = [r.evidence_level for r in rows_sorted]
    a_indices = [i for i, l in enumerate(levels) if l == "A"]
    b_indices = [i for i, l in enumerate(levels) if l == "B"]
    if a_indices and b_indices:
        assert max(a_indices) < min(b_indices), "Level A should come before Level B"

    print("  PASSED: table format, caution display, KG paths, lifestyle, drug mugger, conditions, sorting")
    return True


def test_knowledge_graph():
    print("=== Test: Knowledge Graph ===")
    kg = NutrientKnowledgeGraph()
    stats = kg.get_stats()
    assert stats["total_nodes"] > 100
    assert stats["node_types"]["product"] == 30

    # 경로 탐색
    paths = kg.find_path("불면증")
    assert len(paths) > 0

    # 서브그래프
    sub = kg.get_subgraph_for_symptom("관절염")
    assert sub.number_of_nodes() > 0

    print(f"  PASSED: {stats['total_nodes']} nodes, {stats['total_edges']} edges")
    return True


def run_all_tests():
    print("\n" + "=" * 60)
    print("  Nutrient Atlas v2 - Integration Test Suite")
    print("=" * 60 + "\n")

    tests = [
        ("Natural Products DB", test_natural_products_db),
        ("PubMed Collector", test_pubmed_collector),
        ("Safety Filter", test_safety_filter),
        ("Recommendation Engine v2", test_recommendation_engine_v2),
        ("Knowledge Graph", test_knowledge_graph),
    ]

    results = []
    for name, test_func in tests:
        try:
            passed = test_func()
            results.append((name, "PASSED"))
        except Exception as e:
            print(f"  FAILED: {e}")
            results.append((name, f"FAILED: {e}"))

    print("\n" + "=" * 60)
    print("  Test Results")
    print("=" * 60)
    all_passed = True
    for name, status in results:
        icon = "[OK]" if "PASSED" in status else "[FAIL]"
        print(f"  {icon} {name}: {status}")
        if "FAILED" in status:
            all_passed = False

    print("=" * 60)
    print("  ALL TESTS PASSED" if all_passed else "  SOME TESTS FAILED")
    print("=" * 60 + "\n")
    return all_passed


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
