"""
천연물 30개 기초 데이터베이스
- 증상 ↔ 기전 ↔ 화합물 ↔ 천연물 매핑
- 안전성 정보, 흡수율(ADME), 용량 정보 포함
- 전략서 Phase 1 핵심 데이터
"""

import json
from pathlib import Path
from typing import Optional

# ============================================================
# 천연물 30개 마스터 DB
# 구조: 천연물 → 활성성분 → 기전(mechanism) → 효능(증상)
#       + 안전성, ADME, 용량, 표준화 정보
# ============================================================

NATURAL_PRODUCTS = [
    {
        "id": "NP001",
        "name_ko": "강황",
        "name_en": "Turmeric",
        "scientific_name": "Curcuma longa",
        "category": "항염/항산화",
        "active_compounds": [
            {
                "name": "Curcumin",
                "cas": "458-37-7",
                "mechanism": ["NF-kB 억제", "COX-2 억제", "항산화"],
                "targets": ["관절염", "만성 염증", "소화 불량"],
                "oral_bioavailability": 0.03,  # 3% (낮음)
                "enhancement": "피페린(Piperine) 병용 시 2000% 증가",
            }
        ],
        "dosage": {"min_effective_mg": 500, "max_safe_mg": 8000, "typical_mg": 1000},
        "standardization": "Curcuminoids 95%",
        "evidence_level": "A",  # 임상 데이터 풍부
        "cautions": ["담도 폐색", "담석", "항응고제 병용 주의"],
    },
    {
        "id": "NP002",
        "name_ko": "오메가-3",
        "name_en": "Omega-3 Fatty Acids",
        "scientific_name": "EPA/DHA",
        "category": "심혈관/항염",
        "active_compounds": [
            {
                "name": "EPA (Eicosapentaenoic acid)",
                "cas": "10417-94-4",
                "mechanism": ["프로스타글란딘 조절", "트리글리세라이드 감소", "항염"],
                "targets": ["고지혈증", "심혈관 질환", "우울증"],
                "oral_bioavailability": 0.20,
                "enhancement": "식사와 함께 복용 시 흡수율 3배 증가",
            },
            {
                "name": "DHA (Docosahexaenoic acid)",
                "cas": "6217-54-5",
                "mechanism": ["신경세포막 구성", "시냅스 기능 지원", "항염"],
                "targets": ["인지 기능 저하", "안구 건조", "태아 두뇌 발달"],
                "oral_bioavailability": 0.25,
                "enhancement": "인지질 형태(크릴오일) 시 흡수율 향상",
            },
        ],
        "dosage": {"min_effective_mg": 500, "max_safe_mg": 5000, "typical_mg": 1000},
        "standardization": "EPA+DHA 함량 기준",
        "evidence_level": "A",
        "cautions": ["고용량 시 출혈 위험", "항응고제 병용 주의", "수술 전 중단"],
    },
    {
        "id": "NP003",
        "name_ko": "NMN",
        "name_en": "Nicotinamide Mononucleotide",
        "scientific_name": "NMN (β-NMN)",
        "category": "항노화",
        "active_compounds": [
            {
                "name": "β-Nicotinamide Mononucleotide",
                "cas": "1094-61-7",
                "mechanism": ["NAD+ 전구체", "시르투인 활성화", "미토콘드리아 기능 개선"],
                "targets": ["노화", "피로", "대사 저하", "인지 기능"],
                "oral_bioavailability": 0.30,
                "enhancement": "설하(Sublingual) 투여 시 흡수율 향상",
            }
        ],
        "dosage": {"min_effective_mg": 250, "max_safe_mg": 1200, "typical_mg": 500},
        "standardization": "β-NMN 순도 99%+",
        "evidence_level": "B",  # 동물/초기 임상
        "cautions": ["활성 암 환자 주의 (NAD+가 종양 성장 촉진 가능)", "메틸화 고갈 → TMG 병용 권장"],
    },
    {
        "id": "NP004",
        "name_ko": "비타민 D",
        "name_en": "Vitamin D3",
        "scientific_name": "Cholecalciferol",
        "category": "면역/골격",
        "active_compounds": [
            {
                "name": "Cholecalciferol (D3)",
                "cas": "67-97-0",
                "mechanism": ["칼슘 흡수 촉진", "면역 조절 (T세포)", "유전자 발현 조절"],
                "targets": ["골다공증", "면역 저하", "우울증", "근력 약화"],
                "oral_bioavailability": 0.55,
                "enhancement": "지방과 함께 복용 시 흡수율 50% 증가",
            }
        ],
        "dosage": {"min_effective_mg": 0.025, "max_safe_mg": 0.25, "typical_mg": 0.05},  # IU 환산: 1000, 10000, 2000
        "dosage_iu": {"min_effective": 1000, "max_safe": 10000, "typical": 2000},
        "standardization": "D3 (Cholecalciferol) 형태 권장",
        "evidence_level": "A",
        "cautions": ["고칼슘혈증 위험 (과량)", "신장 질환 시 주의", "K2와 병용 권장"],
    },
    {
        "id": "NP005",
        "name_ko": "마그네슘",
        "name_en": "Magnesium",
        "scientific_name": "Mg",
        "category": "근골격/신경",
        "active_compounds": [
            {
                "name": "Magnesium Glycinate",
                "cas": "14783-68-7",
                "mechanism": ["GABA 수용체 작용", "근이완", "300+ 효소 보조인자"],
                "targets": ["불면증", "근육 경련", "두통", "스트레스"],
                "oral_bioavailability": 0.24,
                "enhancement": "글리시네이트/트레오네이트 형태가 산화물 대비 4배 흡수",
            }
        ],
        "dosage": {"min_effective_mg": 200, "max_safe_mg": 800, "typical_mg": 400},
        "standardization": "원소 마그네슘(Elemental Mg) 기준",
        "evidence_level": "A",
        "cautions": ["산화마그네슘(MgO) 흡수율 4% 매우 낮음", "신장 질환 시 축적 위험", "설사 가능"],
    },
    {
        "id": "NP006",
        "name_ko": "프로바이오틱스",
        "name_en": "Probiotics",
        "scientific_name": "Lactobacillus/Bifidobacterium spp.",
        "category": "장건강/면역",
        "active_compounds": [
            {
                "name": "Lactobacillus rhamnosus GG",
                "cas": "N/A",
                "mechanism": ["장내 미생물 균형", "장벽 강화", "면역 조절"],
                "targets": ["과민성 대장 증후군", "항생제 관련 설사", "아토피"],
                "oral_bioavailability": None,  # 생존율로 측정
                "enhancement": "장용성 코팅 캡슐 사용 시 위산 생존율 향상",
            }
        ],
        "dosage": {"min_effective_cfu": 1e9, "max_safe_cfu": 1e11, "typical_cfu": 1e10},
        "standardization": "CFU (Colony Forming Unit) 보장",
        "evidence_level": "A",
        "cautions": ["면역 억제 환자 주의", "균주별 효능 상이", "냉장 보관 필요 (일부)"],
    },
    {
        "id": "NP007",
        "name_ko": "아슈와간다",
        "name_en": "Ashwagandha",
        "scientific_name": "Withania somnifera",
        "category": "적응성/스트레스",
        "active_compounds": [
            {
                "name": "Withanolides",
                "cas": "N/A",
                "mechanism": ["코르티솔 감소", "GABA 유사 작용", "항산화"],
                "targets": ["스트레스", "불안", "불면증", "근력 향상"],
                "oral_bioavailability": 0.15,
                "enhancement": "KSM-66 추출물이 가장 많은 임상 근거 보유",
            }
        ],
        "dosage": {"min_effective_mg": 300, "max_safe_mg": 1200, "typical_mg": 600},
        "standardization": "Withanolides 5% (KSM-66)",
        "evidence_level": "B",
        "cautions": ["갑상선 기능 항진 주의", "자가면역 질환 주의", "임신 중 금기"],
    },
    {
        "id": "NP008",
        "name_ko": "비타민 C",
        "name_en": "Vitamin C",
        "scientific_name": "Ascorbic acid",
        "category": "항산화/면역",
        "active_compounds": [
            {
                "name": "Ascorbic acid",
                "cas": "50-81-7",
                "mechanism": ["콜라겐 합성", "항산화", "철분 흡수 촉진", "면역 세포 활성"],
                "targets": ["면역 저하", "피부 노화", "철분 결핍", "피로"],
                "oral_bioavailability": 0.70,
                "enhancement": "리포좀(Liposomal) 형태 시 흡수율 극대화",
            }
        ],
        "dosage": {"min_effective_mg": 200, "max_safe_mg": 2000, "typical_mg": 1000},
        "standardization": "순수 아스코르브산 또는 에스터-C",
        "evidence_level": "A",
        "cautions": ["신장 결석 위험 (과량)", "고용량 시 설사", "철분 과잉 환자 주의"],
    },
    {
        "id": "NP009",
        "name_ko": "코엔자임 Q10",
        "name_en": "Coenzyme Q10",
        "scientific_name": "Ubiquinone / Ubiquinol",
        "category": "심혈관/에너지",
        "active_compounds": [
            {
                "name": "Ubiquinol",
                "cas": "992-78-9",
                "mechanism": ["미토콘드리아 전자전달계", "항산화", "ATP 생산"],
                "targets": ["심부전", "피로", "스타틴 부작용", "편두통"],
                "oral_bioavailability": 0.08,
                "enhancement": "유비퀴놀(환원형)이 유비퀴논 대비 흡수율 8배",
            }
        ],
        "dosage": {"min_effective_mg": 100, "max_safe_mg": 600, "typical_mg": 200},
        "standardization": "Ubiquinol (환원형) 권장",
        "evidence_level": "A",
        "cautions": ["항응고제(와파린) 효과 감소 가능", "혈압 약 병용 시 저혈압 주의"],
    },
    {
        "id": "NP010",
        "name_ko": "아연",
        "name_en": "Zinc",
        "scientific_name": "Zn",
        "category": "면역/피부",
        "active_compounds": [
            {
                "name": "Zinc Picolinate",
                "cas": "17949-65-4",
                "mechanism": ["면역 세포 발달", "상처 치유", "300+ 효소 보조인자"],
                "targets": ["면역 저하", "여드름", "미각 상실", "상처 치유 지연"],
                "oral_bioavailability": 0.30,
                "enhancement": "피콜리네이트/시트레이트 형태가 산화물 대비 흡수율 2배",
            }
        ],
        "dosage": {"min_effective_mg": 15, "max_safe_mg": 40, "typical_mg": 25},
        "standardization": "원소 아연(Elemental Zinc) 기준",
        "evidence_level": "A",
        "cautions": ["장기 복용 시 구리 결핍", "빈속 복용 시 구역감", "철분과 동시 복용 금지"],
    },
    {
        "id": "NP011",
        "name_ko": "비타민 B군",
        "name_en": "Vitamin B Complex",
        "scientific_name": "B1/B2/B3/B5/B6/B7/B9/B12",
        "category": "에너지/신경",
        "active_compounds": [
            {
                "name": "Methylcobalamin (B12)",
                "cas": "13422-55-4",
                "mechanism": ["메틸화 반응", "신경 수초 형성", "적혈구 생성"],
                "targets": ["빈혈", "신경병증", "피로", "인지 저하"],
                "oral_bioavailability": 0.50,
                "enhancement": "설하(Sublingual) 투여 권장 (위산에 의한 분해 방지)",
            },
            {
                "name": "5-MTHF (활성 엽산)",
                "cas": "31690-09-2",
                "mechanism": ["메틸화", "DNA 합성", "호모시스테인 대사"],
                "targets": ["임신 준비", "MTHFR 유전자 변이", "우울증"],
                "oral_bioavailability": 0.85,
                "enhancement": "MTHFR 변이 보유자는 일반 엽산 대신 활성형 필수",
            },
        ],
        "dosage": {"min_effective_mg": None, "max_safe_mg": None, "typical_mg": None},
        "standardization": "활성형(Methylated) B군 권장",
        "evidence_level": "A",
        "cautions": ["B6 과량 시 말초신경병증", "B12는 채식주의자 필수 보충"],
    },
    {
        "id": "NP012",
        "name_ko": "밀크씨슬",
        "name_en": "Milk Thistle",
        "scientific_name": "Silybum marianum",
        "category": "간건강",
        "active_compounds": [
            {
                "name": "Silymarin",
                "cas": "65666-07-1",
                "mechanism": ["간세포 재생 촉진", "항산화 (글루타치온 증가)", "항염"],
                "targets": ["간 손상", "지방간", "독성 물질 해독"],
                "oral_bioavailability": 0.05,
                "enhancement": "인지질 복합체(Phytosome) 시 흡수율 5~10배 증가",
            }
        ],
        "dosage": {"min_effective_mg": 200, "max_safe_mg": 800, "typical_mg": 420},
        "standardization": "Silymarin 80%",
        "evidence_level": "B",
        "cautions": ["에스트로겐 유사 작용 → 호르몬 민감 암 주의", "혈당 강하 효과 → 당뇨약 병용 주의"],
    },
    {
        "id": "NP013",
        "name_ko": "레스베라트롤",
        "name_en": "Resveratrol",
        "scientific_name": "trans-Resveratrol",
        "category": "항노화/심혈관",
        "active_compounds": [
            {
                "name": "trans-Resveratrol",
                "cas": "501-36-0",
                "mechanism": ["시르투인(SIRT1) 활성화", "AMPK 활성화", "항산화"],
                "targets": ["노화", "심혈관 보호", "혈당 조절", "인지 기능"],
                "oral_bioavailability": 0.01,
                "enhancement": "마이크로캡슐화 또는 피페린 병용",
            }
        ],
        "dosage": {"min_effective_mg": 150, "max_safe_mg": 1500, "typical_mg": 500},
        "standardization": "trans-Resveratrol 98%",
        "evidence_level": "B",
        "cautions": ["항응고제 병용 주의", "에스트로겐 수용체 작용", "고용량 시 위장 장애"],
    },
    {
        "id": "NP014",
        "name_ko": "녹차 추출물",
        "name_en": "Green Tea Extract",
        "scientific_name": "Camellia sinensis",
        "category": "항산화/대사",
        "active_compounds": [
            {
                "name": "EGCG (Epigallocatechin gallate)",
                "cas": "989-51-5",
                "mechanism": ["항산화", "지방 산화 촉진", "AMPK 활성화"],
                "targets": ["체중 관리", "항산화", "인지 기능", "암 예방"],
                "oral_bioavailability": 0.05,
                "enhancement": "빈속 복용 시 흡수율 증가 (단, 간독성 위험도 증가)",
            }
        ],
        "dosage": {"min_effective_mg": 250, "max_safe_mg": 800, "typical_mg": 500},
        "standardization": "EGCG 50% 이상",
        "evidence_level": "B",
        "cautions": ["공복 시 간독성 보고", "카페인 민감 환자 주의", "철분 흡수 방해"],
    },
    {
        "id": "NP015",
        "name_ko": "발레리안",
        "name_en": "Valerian Root",
        "scientific_name": "Valeriana officinalis",
        "category": "수면/이완",
        "active_compounds": [
            {
                "name": "Valerenic acid",
                "cas": "3569-10-6",
                "mechanism": ["GABA-A 수용체 양성 조절", "세로토닌 수용체 작용"],
                "targets": ["불면증", "불안", "스트레스"],
                "oral_bioavailability": 0.15,
                "enhancement": "취침 30~60분 전 복용",
            }
        ],
        "dosage": {"min_effective_mg": 300, "max_safe_mg": 900, "typical_mg": 600},
        "standardization": "Valerenic acid 0.8%",
        "evidence_level": "B",
        "cautions": ["진정제/수면제 병용 시 과진정", "간대사 약물 주의 (CYP3A4)"],
    },
    {
        "id": "NP016",
        "name_ko": "타트체리",
        "name_en": "Tart Cherry",
        "scientific_name": "Prunus cerasus",
        "category": "수면/항염",
        "active_compounds": [
            {
                "name": "Melatonin (천연)",
                "cas": "73-31-4",
                "mechanism": ["멜라토닌 공급", "안토시아닌 항산화", "COX-2 억제"],
                "targets": ["불면증", "운동 후 회복", "통풍", "근육통"],
                "oral_bioavailability": 0.15,
                "enhancement": "주스 또는 농축액 형태가 가장 연구 많음",
            }
        ],
        "dosage": {"min_effective_mg": 480, "max_safe_mg": 1500, "typical_mg": 960},
        "standardization": "몽모랑시(Montmorency) 품종 농축액",
        "evidence_level": "B",
        "cautions": ["당뇨 환자 당분 주의 (주스 형태)", "약물 상호작용 적음"],
    },
    {
        "id": "NP017",
        "name_ko": "베르베린",
        "name_en": "Berberine",
        "scientific_name": "Berberine HCl",
        "category": "대사/혈당",
        "active_compounds": [
            {
                "name": "Berberine",
                "cas": "2086-83-1",
                "mechanism": ["AMPK 활성화", "인슐린 감수성 개선", "장내 미생물 조절"],
                "targets": ["제2형 당뇨", "고지혈증", "비만", "PCOS"],
                "oral_bioavailability": 0.05,
                "enhancement": "실리마린 또는 피페린 병용 시 흡수율 증가",
            }
        ],
        "dosage": {"min_effective_mg": 500, "max_safe_mg": 1500, "typical_mg": 1000},
        "standardization": "Berberine HCl 97%+",
        "evidence_level": "A",
        "cautions": ["메트포르민 병용 시 저혈당 위험", "CYP 효소 억제 → 다수 약물 상호작용", "임신 중 금기"],
    },
    {
        "id": "NP018",
        "name_ko": "글루코사민",
        "name_en": "Glucosamine",
        "scientific_name": "Glucosamine sulfate",
        "category": "관절",
        "active_compounds": [
            {
                "name": "Glucosamine sulfate",
                "cas": "14999-43-0",
                "mechanism": ["연골 기질 합성 촉진", "MMP 억제", "항염"],
                "targets": ["골관절염", "관절 통증", "관절 기능 개선"],
                "oral_bioavailability": 0.25,
                "enhancement": "콘드로이틴 + MSM 병용 시 시너지 효과",
            }
        ],
        "dosage": {"min_effective_mg": 1500, "max_safe_mg": 3000, "typical_mg": 1500},
        "standardization": "Glucosamine sulfate 2KCl",
        "evidence_level": "A",
        "cautions": ["갑각류 알레르기 주의", "와파린 효과 증강 가능", "당뇨 환자 혈당 모니터링"],
    },
    {
        "id": "NP019",
        "name_ko": "크레아틴",
        "name_en": "Creatine",
        "scientific_name": "Creatine monohydrate",
        "category": "근력/인지",
        "active_compounds": [
            {
                "name": "Creatine monohydrate",
                "cas": "6020-87-7",
                "mechanism": ["ATP 재합성 (포스포크레아틴 시스템)", "세포 수분 저류"],
                "targets": ["근력 향상", "운동 수행능력", "인지 기능 (수면 부족 시)"],
                "oral_bioavailability": 0.99,
                "enhancement": "로딩 불필요, 꾸준한 복용이 핵심",
            }
        ],
        "dosage": {"min_effective_mg": 3000, "max_safe_mg": 10000, "typical_mg": 5000},
        "standardization": "Creapure (독일산 순도 인증)",
        "evidence_level": "A",
        "cautions": ["신장 질환 시 주의 (크레아티닌 수치 상승)", "탈수 방지 위해 수분 섭취 필수"],
    },
    {
        "id": "NP020",
        "name_ko": "철분",
        "name_en": "Iron",
        "scientific_name": "Fe",
        "category": "혈액",
        "active_compounds": [
            {
                "name": "Iron bisglycinate",
                "cas": "20150-34-9",
                "mechanism": ["헤모글로빈 합성", "산소 운반", "에너지 대사"],
                "targets": ["철분 결핍성 빈혈", "피로", "집중력 저하"],
                "oral_bioavailability": 0.45,
                "enhancement": "비스글리시네이트 형태가 위장 부작용 최소",
            }
        ],
        "dosage": {"min_effective_mg": 18, "max_safe_mg": 45, "typical_mg": 25},
        "standardization": "원소 철(Elemental Iron) 기준",
        "evidence_level": "A",
        "cautions": ["과잉 시 장기 손상 (간, 심장)", "아연/칼슘과 동시 복용 금지", "헤모크로마토시스 금기"],
    },
    {
        "id": "NP021",
        "name_ko": "비타민 K2",
        "name_en": "Vitamin K2",
        "scientific_name": "Menaquinone-7 (MK-7)",
        "category": "골격/심혈관",
        "active_compounds": [
            {
                "name": "MK-7 (Menaquinone-7)",
                "cas": "2124-57-4",
                "mechanism": ["오스테오칼신 활성화", "MGP 활성화 → 혈관 석회화 방지"],
                "targets": ["골다공증", "혈관 석회화", "비타민 D 시너지"],
                "oral_bioavailability": 0.60,
                "enhancement": "비타민 D3와 병용 필수 (상호 보완)",
            }
        ],
        "dosage": {"min_effective_mcg": 90, "max_safe_mcg": 600, "typical_mcg": 200},
        "standardization": "MK-7 (trans form)",
        "evidence_level": "B",
        "cautions": ["와파린 복용자 금기 (비타민 K가 와파린 효과 상쇄)", "DOAC 항응고제는 비교적 안전"],
    },
    {
        "id": "NP022",
        "name_ko": "퀘르세틴",
        "name_en": "Quercetin",
        "scientific_name": "Quercetin",
        "category": "항염/항알레르기",
        "active_compounds": [
            {
                "name": "Quercetin",
                "cas": "117-39-5",
                "mechanism": ["비만세포 안정화 (히스타민 억제)", "NF-kB 억제", "항산화"],
                "targets": ["알레르기", "만성 염증", "전립선염", "면역 조절"],
                "oral_bioavailability": 0.02,
                "enhancement": "피토솜(Phytosome) 형태 시 흡수율 20배 증가",
            }
        ],
        "dosage": {"min_effective_mg": 500, "max_safe_mg": 2000, "typical_mg": 1000},
        "standardization": "Quercetin Phytosome (Quercefit)",
        "evidence_level": "B",
        "cautions": ["갑상선 기능 억제 가능 (고용량)", "CYP3A4 억제 → 약물 대사 영향"],
    },
    {
        "id": "NP023",
        "name_ko": "감마리놀렌산 (GLA)",
        "name_en": "Evening Primrose Oil",
        "scientific_name": "Oenothera biennis",
        "category": "호르몬/피부",
        "active_compounds": [
            {
                "name": "GLA (Gamma-Linolenic Acid)",
                "cas": "506-26-3",
                "mechanism": ["프로스타글란딘 E1 전구체", "항염", "피부 장벽 강화"],
                "targets": ["PMS", "아토피 피부염", "건조 피부", "류마티스 관절염"],
                "oral_bioavailability": 0.20,
                "enhancement": "달맞이꽃유 또는 보라지유 형태",
            }
        ],
        "dosage": {"min_effective_mg": 500, "max_safe_mg": 3000, "typical_mg": 1000},
        "standardization": "GLA 10% (달맞이꽃유 기준)",
        "evidence_level": "B",
        "cautions": ["항응고제 병용 주의", "간질 약 효과 감소 가능", "수술 전 2주 중단"],
    },
    {
        "id": "NP024",
        "name_ko": "루테인",
        "name_en": "Lutein",
        "scientific_name": "Lutein / Zeaxanthin",
        "category": "안구건강",
        "active_compounds": [
            {
                "name": "Lutein",
                "cas": "127-40-2",
                "mechanism": ["황반색소 구성", "블루라이트 필터링", "망막 항산화"],
                "targets": ["황반변성", "안구 피로", "블루라이트 보호"],
                "oral_bioavailability": 0.15,
                "enhancement": "지방과 함께 복용, 루테인:제아잔틴 = 5:1 비율 권장",
            }
        ],
        "dosage": {"min_effective_mg": 10, "max_safe_mg": 40, "typical_mg": 20},
        "standardization": "FloraGLO Lutein (마리골드 추출)",
        "evidence_level": "A",
        "cautions": ["베타카로틴과 흡수 경쟁 → 동시 복용 피할 것"],
    },
    {
        "id": "NP025",
        "name_ko": "SAMe",
        "name_en": "S-Adenosylmethionine",
        "scientific_name": "SAMe",
        "category": "정신건강/간",
        "active_compounds": [
            {
                "name": "SAMe (S-Adenosylmethionine)",
                "cas": "29908-03-0",
                "mechanism": ["메틸기 공여체", "세로토닌/도파민 합성 촉진", "간세포 보호"],
                "targets": ["우울증", "관절염", "간 질환", "섬유근육통"],
                "oral_bioavailability": 0.05,
                "enhancement": "장용성 코팅 필수, 빈속 복용",
            }
        ],
        "dosage": {"min_effective_mg": 400, "max_safe_mg": 1600, "typical_mg": 800},
        "standardization": "장용성 코팅 정제 (enteric-coated)",
        "evidence_level": "A",
        "cautions": ["조증/양극성장애 환자 금기", "세로토닌 증후군 위험 (SSRI 병용)", "파킨슨병 약 레보도파 효과 감소"],
    },
    {
        "id": "NP026",
        "name_ko": "여주",
        "name_en": "Bitter Melon",
        "scientific_name": "Momordica charantia",
        "category": "혈당조절",
        "active_compounds": [
            {
                "name": "Charantin",
                "cas": "57126-62-2",
                "mechanism": ["인슐린 유사 작용", "AMPK 활성화", "포도당 흡수 촉진"],
                "targets": ["제2형 당뇨", "혈당 조절", "비만"],
                "oral_bioavailability": 0.10,
                "enhancement": "분말 또는 표준화 추출물",
            }
        ],
        "dosage": {"min_effective_mg": 500, "max_safe_mg": 3000, "typical_mg": 1500},
        "standardization": "Charantin 함량 표준화",
        "evidence_level": "B",
        "cautions": ["혈당 강하제 병용 시 저혈당 위험", "임신 중 금기 (자궁 수축)", "G6PD 결핍 시 용혈 위험"],
    },
    {
        "id": "NP027",
        "name_ko": "엘더베리",
        "name_en": "Elderberry",
        "scientific_name": "Sambucus nigra",
        "category": "면역/항바이러스",
        "active_compounds": [
            {
                "name": "Anthocyanins (Cyanidin-3-glucoside)",
                "cas": "N/A",
                "mechanism": ["바이러스 부착 억제", "사이토카인 조절", "항산화"],
                "targets": ["감기", "인플루엔자", "상기도 감염", "면역 강화"],
                "oral_bioavailability": 0.12,
                "enhancement": "표준화 추출물 (Sambucol)",
            }
        ],
        "dosage": {"min_effective_mg": 300, "max_safe_mg": 1200, "typical_mg": 600},
        "standardization": "안토시아닌 함량 기준",
        "evidence_level": "B",
        "cautions": ["자가면역 질환 주의 (면역 자극)", "생(익지 않은) 열매 독성 (시안화물)", "면역억제제 병용 주의"],
    },
    {
        "id": "NP028",
        "name_ko": "보스웰리아",
        "name_en": "Boswellia",
        "scientific_name": "Boswellia serrata",
        "category": "항염/관절",
        "active_compounds": [
            {
                "name": "AKBA (Acetyl-11-keto-β-boswellic acid)",
                "cas": "67416-61-9",
                "mechanism": ["5-LOX 억제", "NF-kB 억제", "항염"],
                "targets": ["관절염", "크론병", "천식", "만성 염증"],
                "oral_bioavailability": 0.06,
                "enhancement": "인지질 복합체(Phytosome) 또는 레시틴 병용",
            }
        ],
        "dosage": {"min_effective_mg": 300, "max_safe_mg": 1200, "typical_mg": 600},
        "standardization": "AKBA 30% (AprèsFlex)",
        "evidence_level": "B",
        "cautions": ["위장 장애 가능", "면역억제제 병용 주의"],
    },
    {
        "id": "NP029",
        "name_ko": "TMG (트리메틸글리신)",
        "name_en": "Trimethylglycine",
        "scientific_name": "Betaine anhydrous",
        "category": "메틸화/대사",
        "active_compounds": [
            {
                "name": "Betaine (TMG)",
                "cas": "107-43-7",
                "mechanism": ["메틸기 공여 → 호모시스테인 대사", "간 지방 대사 촉진"],
                "targets": ["호모시스테인 상승", "NMN 병용 (메틸화 보전)", "지방간"],
                "oral_bioavailability": 0.95,
                "enhancement": "NMN/NAD+ 부스터 복용 시 필수 병용 권장",
            }
        ],
        "dosage": {"min_effective_mg": 500, "max_safe_mg": 6000, "typical_mg": 1500},
        "standardization": "Betaine anhydrous",
        "evidence_level": "B",
        "cautions": ["신장 질환 시 주의", "위산 과다 가능"],
    },
    {
        "id": "NP030",
        "name_ko": "은행잎 추출물",
        "name_en": "Ginkgo Biloba",
        "scientific_name": "Ginkgo biloba",
        "category": "인지/혈행",
        "active_compounds": [
            {
                "name": "Ginkgolides / Bilobalide",
                "cas": "N/A",
                "mechanism": ["PAF 길항 → 혈소판 응집 억제", "항산화", "혈류 개선"],
                "targets": ["인지 기능 저하", "이명", "말초 혈행 장애", "치매 초기"],
                "oral_bioavailability": 0.60,
                "enhancement": "EGb 761 표준화 추출물이 가장 임상 근거 풍부",
            }
        ],
        "dosage": {"min_effective_mg": 120, "max_safe_mg": 600, "typical_mg": 240},
        "standardization": "EGb 761 (플라보노이드 24%, 테르페노이드 6%)",
        "evidence_level": "A",
        "cautions": ["항응고제/항혈소판제 병용 금기", "수술 전 2주 중단", "MAO 억제제 병용 주의"],
    },
]


# ============================================================
# 증상 → 천연물 역매핑 테이블
# ============================================================

# ============================================================
# 증상 vs 질환 분류
# targets에 있는 항목을 "증상(체감)"과 "질환(진단명)"으로 분리
# ============================================================

# 질환(의사 진단이 필요한 것)
CONDITIONS_SET = {
    "골관절염", "관절염", "제2형 당뇨", "고지혈증", "심혈관 질환",
    "심부전", "류마티스 관절염", "크론병", "천식", "지방간",
    "간 손상", "간 질환", "전립선염", "PCOS", "섬유근육통",
    "황반변성", "골다공증", "혈관 석회화", "신경병증",
    "과민성 대장 증후군", "아토피", "아토피 피부염",
    "항생제 관련 설사", "인플루엔자", "상기도 감염",
    "치매 초기", "말초 혈행 장애",
    "MTHFR 유전자 변이", "태아 두뇌 발달",
    "빈혈", "철분 결핍성 빈혈", "통풍",
}

# 증상(사용자가 직접 느끼는 것)
SYMPTOMS_SET = {
    "피로", "불면증", "불안", "스트레스", "두통", "편두통",
    "근육 경련", "근육통", "근력 약화", "근력 향상",
    "관절 통증", "관절 기능 개선",
    "소화 불량", "만성 염증",
    "우울증", "인지 기능 저하", "인지 기능", "집중력 저하",
    "면역 저하", "면역 강화", "면역 조절",
    "피부 노화", "건조 피부", "여드름", "상처 치유 지연",
    "안구 건조", "안구 피로", "블루라이트 보호",
    "체중 관리", "비만", "대사 저하",
    "혈당 조절", "노화", "항산화",
    "출혈 위험", "미각 상실",
    "PMS", "임신 준비",
    "운동 수행능력", "운동 후 회복",
    "이명", "감기",
    "수면 부족", "스타틴 부작용",
    "독성 물질 해독",
    "호모시스테인 상승", "NMN 병용 (메틸화 보전)",
}


def classify_target(target: str) -> str:
    """target을 'symptom' 또는 'condition'으로 분류한다."""
    if target in CONDITIONS_SET:
        return "condition"
    if target in SYMPTOMS_SET:
        return "symptom"
    # 미분류: 기본적으로 증상으로 취급
    return "symptom"


def build_symptom_to_products_map() -> dict[str, list[dict]]:
    """증상(체감)별 추천 천연물 목록을 생성한다. 질환은 제외."""
    return _build_target_map(target_type="symptom")


def build_condition_to_products_map() -> dict[str, list[dict]]:
    """질환(진단명)별 추천 천연물 목록을 생성한다."""
    return _build_target_map(target_type="condition")


def build_all_targets_map() -> dict[str, list[dict]]:
    """모든 target(증상+질환)의 추천 천연물 목록을 생성한다."""
    return _build_target_map(target_type=None)


def _build_target_map(target_type: Optional[str] = None) -> dict[str, list[dict]]:
    """target_type으로 필터링된 추천 매핑을 생성한다."""
    result_map: dict[str, list[dict]] = {}

    for product in NATURAL_PRODUCTS:
        for compound in product["active_compounds"]:
            for target in compound["targets"]:
                target_clean = target.strip()
                # 타입 필터링
                if target_type is not None and classify_target(target_clean) != target_type:
                    continue

                if target_clean not in result_map:
                    result_map[target_clean] = []
                result_map[target_clean].append({
                    "product_id": product["id"],
                    "product_name_ko": product["name_ko"],
                    "product_name_en": product["name_en"],
                    "compound": compound["name"],
                    "mechanism": compound["mechanism"],
                    "evidence_level": product["evidence_level"],
                    "dosage": product.get("dosage", {}),
                    "bioavailability": compound.get("oral_bioavailability"),
                })

    return result_map


def build_mechanism_map() -> dict[str, list[dict]]:
    """기전(mechanism)별 천연물 매핑을 생성한다."""
    mech_map: dict[str, list[dict]] = {}

    for product in NATURAL_PRODUCTS:
        for compound in product["active_compounds"]:
            for mechanism in compound["mechanism"]:
                if mechanism not in mech_map:
                    mech_map[mechanism] = []
                mech_map[mechanism].append({
                    "product_id": product["id"],
                    "product_name_ko": product["name_ko"],
                    "compound": compound["name"],
                    "targets": compound["targets"],
                })

    return mech_map


def get_product_by_id(product_id: str) -> Optional[dict]:
    """ID로 천연물 정보를 조회한다."""
    for product in NATURAL_PRODUCTS:
        if product["id"] == product_id:
            return product
    return None


def get_product_by_name(name: str) -> Optional[dict]:
    """한글명 또는 영문명으로 천연물을 검색한다."""
    name_lower = name.lower()
    for product in NATURAL_PRODUCTS:
        if (product["name_ko"] == name or
            product["name_en"].lower() == name_lower or
            product["scientific_name"].lower() == name_lower):
            return product
    return None


def export_database(output_path: str = "data/processed/natural_products_db.json"):
    """전체 DB를 JSON으로 내보낸다."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    export_data = {
        "version": "1.0.0",
        "total_products": len(NATURAL_PRODUCTS),
        "products": NATURAL_PRODUCTS,
        "symptom_map": build_symptom_to_products_map(),
        "mechanism_map": build_mechanism_map(),
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(export_data, f, ensure_ascii=False, indent=2)

    print(f"DB 내보내기 완료: {path} ({len(NATURAL_PRODUCTS)}개 천연물)")
    return export_data


if __name__ == "__main__":
    # DB 통계 출력
    symptom_map = build_symptom_to_products_map()
    mech_map = build_mechanism_map()

    print(f"=== Nutrient Atlas 기초 DB ===")
    print(f"천연물: {len(NATURAL_PRODUCTS)}개")
    print(f"매핑된 증상: {len(symptom_map)}개")
    print(f"매핑된 기전: {len(mech_map)}개")

    print(f"\n=== 증상별 추천 (불면증) ===")
    for item in symptom_map.get("불면증", []):
        print(f"  {item['product_name_ko']} ({item['compound']}) - Level {item['evidence_level']}")

    print(f"\n=== 기전별 매핑 (AMPK 활성화) ===")
    for item in mech_map.get("AMPK 활성화", []):
        print(f"  {item['product_name_ko']} ({item['compound']})")

    # JSON 내보내기
    export_database()
