"""
Nutrient Atlas - MVP Web Interface v2 (Streamlit)
- 표 형식 추천 (점수 제거)
- Knowledge Graph 기반 경로 설명 + 시각화 통합
- 증상 / 질환 분리
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))

from src.data.natural_products_db import (
    NATURAL_PRODUCTS,
    build_symptom_to_products_map,
    build_condition_to_products_map,
)
from src.engine.recommendation_engine import RecommendationEngine, UserProfile
from src.graph.knowledge_graph import NutrientKnowledgeGraph
from src.data.pubmed_collector import search_pubmed, fetch_articles

# ============================================================
# 페이지 설정
# ============================================================

st.set_page_config(
    page_title="Nutrient Atlas",
    page_icon="NA",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# 세션 상태 초기화
# ============================================================

if "engine" not in st.session_state:
    st.session_state.engine = RecommendationEngine()
if "kg" not in st.session_state:
    st.session_state.kg = NutrientKnowledgeGraph()

# ============================================================
# 사이드바
# ============================================================

st.sidebar.title("Nutrient Atlas")
st.sidebar.markdown("**PubMed 기반 개인 맞춤 영양제 추천**")
st.sidebar.divider()

page = st.sidebar.radio(
    "메뉴",
    ["맞춤 추천", "천연물 사전", "PubMed 검색"],
)


# ============================================================
# 스타일링 함수
# ============================================================

def color_caution(val):
    if val == "금기":
        return "background-color: #ffcccc; color: #cc0000; font-weight: bold"
    elif val == "주의":
        return "background-color: #fff3cd; color: #856404; font-weight: bold"
    return ""


def color_evidence(val):
    if "A" in str(val):
        return "background-color: #d4edda"
    elif "B" in str(val):
        return "background-color: #fff3cd"
    return "background-color: #f8d7da"


def render_recommendation_table(title: str, rows: list, table_key: str):
    """추천 표 + KG 경로 하이라이트 시각화를 렌더링한다."""
    st.subheader(title)

    # 표 데이터
    table_data = []
    for r in rows:
        table_data.append({
            "천연물": f"{r.product_name_ko} ({r.product_name_en})",
            "활성 성분": r.compound,
            "근거": r.evidence_display,
            "흡수율": r.absorption_grade,
            "고갈위험": r.depletion_grade,
            "주의": r.caution_level,
            "복용시간": r.timing,
            "용량": r.dosage_display,
        })

    df = pd.DataFrame(table_data)
    styled = df.style.map(color_caution, subset=["주의"]).map(color_evidence, subset=["근거"])
    st.dataframe(styled, use_container_width=True, hide_index=True)

    # 주의사항 상세 (펼침)
    for r in rows:
        if r.caution_details:
            parts = [r.product_name_ko]
            if r.caution_level == "금기":
                parts.append("[금기]")
            elif r.caution_level == "주의":
                parts.append("[주의]")

            with st.expander(" ".join(parts) + " - 주의사항 상세"):
                for detail in r.caution_details:
                    if "[금기]" in detail:
                        st.error(detail)
                    elif "[주의]" in detail:
                        st.warning(detail)
                    else:
                        st.info(detail)

    # KG 인터랙티브 시각화 (마우스 호버 시 경로 하이라이트)
    target_name = title.split("]")[0].replace("[", "").strip()
    kg = st.session_state.kg

    import streamlit.components.v1 as components

    kg_html = kg.build_interactive_kg_html(target_name)
    if kg_html:
        with st.expander(f"Knowledge Graph: {target_name} (천연물에 마우스를 올리면 경로 하이라이트)", expanded=False):
            components.html(kg_html, height=700, scrolling=False)

    st.divider()


# ============================================================
# 페이지 1: 맞춤 추천
# ============================================================

if page == "맞춤 추천":
    st.title("맞춤 영양제 추천")
    st.markdown(
        "증상, 질환, 약물, 생활습관을 입력하면 "
        "**근거 수준, 흡수율, 고갈위험, 주의사항**을 표로 보여줍니다."
    )

    # --- Input ---
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("1. 증상 (체감)")
        symptom_map = build_symptom_to_products_map()
        all_symptoms = sorted(symptom_map.keys())
        selected_symptoms = st.multiselect(
            "현재 느끼는 증상을 선택하세요",
            options=all_symptoms,
            default=[],
            help="직접 체감하는 불편함: 피로, 불면증, 근육통 등",
        )

        st.subheader("2. 질환 (진단)")
        condition_map = build_condition_to_products_map()
        all_conditions = sorted(condition_map.keys())
        selected_conditions_benefit = st.multiselect(
            "진단받은 질환을 선택하세요 (해당 질환에 도움되는 천연물 추천)",
            options=all_conditions,
            default=[],
            help="의사에게 진단받은 질환: 제2형 당뇨, 골관절염, 고지혈증 등",
        )

    with col2:
        st.subheader("3. 복용 약물")
        drug_options = [
            "와파린", "메트포르민", "인슐린", "스타틴",
            "혈압약 (ACE억제제/ARB)", "SSRI (항우울제)",
            "레보티록신", "면역억제제", "벤조디아제핀 (수면제/항불안제)",
        ]
        selected_drugs = st.multiselect("현재 복용 중인 약물", options=drug_options)

        st.subheader("4. 생활습관")
        lifestyle_options = [
            "흡연", "음주", "스트레스 높음", "운동 많음",
            "수면 부족", "채식주의", "실내 생활", "디지털 기기 과다 사용",
        ]
        selected_lifestyle = st.multiselect("해당하는 생활습관", options=lifestyle_options)

    st.divider()

    # --- 추천 실행 ---
    if st.button("추천 받기", type="primary", use_container_width=True):
        if not selected_symptoms and not selected_conditions_benefit and not selected_lifestyle:
            st.warning("증상, 질환, 생활습관 중 최소 1개를 선택하세요.")
        else:
            # 선택된 질환 → Safety Filter 조건 자동 매핑
            # DB 질환명을 Safety Filter 질환명으로 변환
            CONDITION_TO_SAFETY = {
                # 암 관련
                "활성 암 (치료 중)": "활성 암 (치료 중)",
                # 신장 관련
                "신장 질환": "신장 질환",
                # 간 관련
                "간 손상": "간 질환", "간 질환": "간 질환", "지방간": "간 질환",
                # 자가면역
                "자가면역 질환": "자가면역 질환",
                "류마티스 관절염": "자가면역 질환",
                "크론병": "자가면역 질환",
                "아토피": "자가면역 질환",
                "아토피 피부염": "자가면역 질환",
                # 임신
                "임신/수유": "임신/수유",
                "태아 두뇌 발달": "임신/수유",
                # 담석
                "담석/담도 질환": "담석/담도 질환",
                # 혈색소침착증
                "혈색소침착증 (헤모크로마토시스)": "혈색소침착증 (헤모크로마토시스)",
                "철분 결핍성 빈혈": "혈색소침착증 (헤모크로마토시스)",
            }

            # 선택된 질환에서 Safety 조건 자동 추출 (중복 제거)
            auto_safety_conditions = list({
                CONDITION_TO_SAFETY[cond]
                for cond in selected_conditions_benefit
                if cond in CONDITION_TO_SAFETY
            })

            profile = UserProfile(
                symptoms=selected_symptoms,
                drugs=selected_drugs,
                conditions=auto_safety_conditions,
                lifestyle={"factors": selected_lifestyle},
            )

            with st.spinner("분석 중..."):
                result = st.session_state.engine.recommend(profile)

                # 질환별 추천도 추가 (conditions_benefit → condition_map 직접 조회)
                for cond in selected_conditions_benefit:
                    if cond not in result.get("condition_tables", {}):
                        from src.engine.recommendation_engine import RecommendationEngine
                        rows = st.session_state.engine._build_target_table(
                            cond, profile, st.session_state.engine.condition_map
                        )
                        if rows:
                            result.setdefault("condition_tables", {})[cond] = rows

            # === 증상별 추천 ===
            for i, (symptom, rows) in enumerate(result["symptom_tables"].items()):
                render_recommendation_table(f"[{symptom}] 관련 천연물", rows, f"sym_{i}")

            # === 질환별 추천 ===
            for i, (condition, rows) in enumerate(result.get("condition_tables", {}).items()):
                render_recommendation_table(f"[{condition}] 관련 천연물", rows, f"cond_{i}")

            # === 생활습관 ===
            if result["lifestyle_table"]:
                st.subheader("[생활습관] 영양소 고갈 보충")
                life_data = []
                for r in result["lifestyle_table"]:
                    life_data.append({
                        "천연물": f"{r.product_name_ko} ({r.product_name_en})",
                        "고갈위험": r.depletion_grade,
                        "이유": r.depletion_reason,
                        "흡수율": r.absorption_grade,
                        "주의": r.caution_level,
                        "복용시간": r.timing,
                    })
                df_life = pd.DataFrame(life_data)
                styled_life = df_life.style.map(color_caution, subset=["주의"])
                st.dataframe(styled_life, use_container_width=True, hide_index=True)

                for r in result["lifestyle_table"]:
                    if r.caution_level != "안전" and r.caution_details:
                        with st.expander(f"{r.product_name_ko} - 주의사항"):
                            for detail in r.caution_details:
                                if "[금기]" in detail:
                                    st.error(detail)
                                elif "[주의]" in detail:
                                    st.warning(detail)
                                else:
                                    st.info(detail)
                st.divider()

            # === Drug Mugger ===
            if result["mugger_table"]:
                st.subheader("[Drug Mugger] 약물에 의한 영양소 고갈")
                mugger_data = []
                for r in result["mugger_table"]:
                    mugger_data.append({
                        "보충 필요": f"{r.product_name_ko} ({r.product_name_en})",
                        "고갈위험": r.depletion_grade,
                        "이유": r.depletion_reason,
                        "복용시간": r.timing,
                    })
                df_mugger = pd.DataFrame(mugger_data)
                st.dataframe(df_mugger, use_container_width=True, hide_index=True)


# ============================================================
# 페이지 2: 천연물 사전
# ============================================================

elif page == "천연물 사전":
    st.title("천연물 사전 (30종)")

    categories = sorted(set(p["category"] for p in NATURAL_PRODUCTS))
    selected_category = st.selectbox("카테고리", ["전체"] + categories)

    products = NATURAL_PRODUCTS
    if selected_category != "전체":
        products = [p for p in products if p["category"] == selected_category]

    evidence_filter = st.multiselect(
        "근거 수준",
        ["A (임상)", "B (동물/초기임상)", "C (전임상)"],
        default=["A (임상)", "B (동물/초기임상)", "C (전임상)"],
    )
    level_map = {"A (임상)": "A", "B (동물/초기임상)": "B", "C (전임상)": "C"}
    selected_levels = {level_map[e] for e in evidence_filter}
    products = [p for p in products if p["evidence_level"] in selected_levels]

    st.markdown(f"**{len(products)}개 천연물**")
    st.divider()

    for product in products:
        ev = product["evidence_level"]
        ev_icon = {"A": ":green[A]", "B": ":orange[B]", "C": ":red[C]"}.get(ev, ev)
        with st.expander(f"[{ev_icon}] **{product['name_ko']}** ({product['name_en']}) - {product['category']}"):
            col1, col2 = st.columns(2)

            with col1:
                st.markdown(f"**학명:** {product['scientific_name']}")
                st.markdown(f"**근거 수준:** Level {ev}")
                st.markdown(f"**표준화:** {product.get('standardization', 'N/A')}")
                if product.get("dosage"):
                    d = product["dosage"]
                    typical = d.get("typical_mg")
                    if typical:
                        st.markdown(f"**일일 권장량:** {typical}mg")
                    min_d = d.get("min_effective_mg")
                    max_d = d.get("max_safe_mg")
                    if min_d and max_d:
                        st.markdown(f"**유효 범위:** {min_d} ~ {max_d}mg")

            with col2:
                for compound in product["active_compounds"]:
                    st.markdown(f"**활성 성분:** {compound['name']}")
                    st.markdown(f"**기전:** {', '.join(compound['mechanism'])}")
                    st.markdown(f"**효능:** {', '.join(compound['targets'])}")
                    if compound.get("oral_bioavailability"):
                        st.markdown(f"**흡수율:** {compound['oral_bioavailability']*100:.0f}%")
                    if compound.get("enhancement"):
                        st.markdown(f"**흡수율 향상:** {compound['enhancement']}")

            if product.get("cautions"):
                st.markdown("**주의사항:**")
                for caution in product["cautions"]:
                    st.markdown(f"- {caution}")


# ============================================================
# 페이지 3: PubMed 검색
# ============================================================

elif page == "PubMed 검색":
    st.title("PubMed 논문 검색")

    col1, col2 = st.columns([3, 1])
    with col1:
        query = st.text_input("검색어", placeholder='"Curcumin" AND clinical trial')
    with col2:
        max_results = st.number_input("최대 결과", min_value=5, max_value=50, value=10)

    if st.button("검색", type="primary"):
        if query:
            with st.spinner("PubMed 검색 중..."):
                pmids = search_pubmed(query, max_results=max_results)
                articles = fetch_articles(pmids)

            st.markdown(f"**{len(articles)}편 검색 완료**")

            for article in articles:
                with st.expander(f"[{article['pmid']}] {article['title']}"):
                    st.markdown(f"**저널:** {article['journal']} ({article['year']})")
                    st.markdown(f"**저자:** {', '.join(article['authors'][:5])}")
                    if article["abstract"]:
                        st.markdown(f"**초록:** {article['abstract'][:500]}...")
                    if article["mesh_terms"]:
                        st.markdown(f"**MeSH:** {', '.join(article['mesh_terms'][:10])}")
                    st.markdown(f"[PubMed Link](https://pubmed.ncbi.nlm.nih.gov/{article['pmid']}/)")
