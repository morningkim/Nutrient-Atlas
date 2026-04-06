"""
PubMed API 논문 자동 수집 파이프라인
- NCBI E-utilities를 사용하여 천연물/영양소 관련 논문을 자동 수집
- 논문 제목, 초록, 키워드, PMID 등을 추출하여 JSON으로 저장
"""

import json
import time
from pathlib import Path
from typing import Optional
from xml.etree import ElementTree

import requests

EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
SEARCH_URL = f"{EUTILS_BASE}/esearch.fcgi"
FETCH_URL = f"{EUTILS_BASE}/efetch.fcgi"

# NCBI 권장: 키 없이 초당 3회 이하
REQUEST_DELAY = 0.4


def search_pubmed(query: str, max_results: int = 50) -> list[str]:
    """PubMed에서 검색어로 PMID 리스트를 가져온다."""
    params = {
        "db": "pubmed",
        "term": query,
        "retmax": max_results,
        "retmode": "json",
        "sort": "relevance",
    }
    resp = requests.get(SEARCH_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data.get("esearchresult", {}).get("idlist", [])


def fetch_articles(pmids: list[str]) -> list[dict]:
    """PMID 리스트로 논문 상세 정보를 가져온다."""
    if not pmids:
        return []

    articles = []
    # NCBI는 한 번에 200개까지 권장
    batch_size = 100
    for i in range(0, len(pmids), batch_size):
        batch = pmids[i : i + batch_size]
        params = {
            "db": "pubmed",
            "id": ",".join(batch),
            "retmode": "xml",
        }
        resp = requests.get(FETCH_URL, params=params, timeout=60)
        resp.raise_for_status()

        root = ElementTree.fromstring(resp.text)
        for article_elem in root.findall(".//PubmedArticle"):
            parsed = _parse_article(article_elem)
            if parsed:
                articles.append(parsed)

        time.sleep(REQUEST_DELAY)

    return articles


def _parse_article(article_elem) -> Optional[dict]:
    """XML에서 논문 정보를 파싱한다."""
    medline = article_elem.find(".//MedlineCitation")
    if medline is None:
        return None

    pmid_elem = medline.find("PMID")
    pmid = pmid_elem.text if pmid_elem is not None else ""

    article = medline.find("Article")
    if article is None:
        return None

    # 제목
    title_elem = article.find("ArticleTitle")
    title = title_elem.text if title_elem is not None else ""

    # 초록
    abstract_parts = []
    abstract_elem = article.find("Abstract")
    if abstract_elem is not None:
        for text_elem in abstract_elem.findall("AbstractText"):
            label = text_elem.get("Label", "")
            text = text_elem.text or ""
            # 혼합 콘텐츠 처리
            tail_parts = [text]
            for child in text_elem:
                if child.text:
                    tail_parts.append(child.text)
                if child.tail:
                    tail_parts.append(child.tail)
            full_text = "".join(tail_parts)
            if label:
                abstract_parts.append(f"{label}: {full_text}")
            else:
                abstract_parts.append(full_text)
    abstract = " ".join(abstract_parts)

    # 저널
    journal_elem = article.find(".//Journal/Title")
    journal = journal_elem.text if journal_elem is not None else ""

    # 발행연도
    year_elem = article.find(".//PubDate/Year")
    year = year_elem.text if year_elem is not None else ""

    # MeSH 키워드
    mesh_terms = []
    for mesh in medline.findall(".//MeshHeading/DescriptorName"):
        if mesh.text:
            mesh_terms.append(mesh.text)

    # 일반 키워드
    keywords = []
    for kw in medline.findall(".//KeywordList/Keyword"):
        if kw.text:
            keywords.append(kw.text)

    # 저자
    authors = []
    for author in article.findall(".//AuthorList/Author"):
        last = author.find("LastName")
        first = author.find("ForeName")
        if last is not None and last.text:
            name = last.text
            if first is not None and first.text:
                name = f"{last.text} {first.text}"
            authors.append(name)

    return {
        "pmid": pmid,
        "title": title,
        "abstract": abstract,
        "journal": journal,
        "year": year,
        "authors": authors,
        "mesh_terms": mesh_terms,
        "keywords": keywords,
    }


def collect_for_natural_product(
    product_name: str,
    product_name_en: str,
    max_results: int = 50,
) -> list[dict]:
    """특정 천연물에 대한 PubMed 논문을 수집한다.

    여러 검색 쿼리를 조합하여 효능, 안전성, 약물 상호작용 논문을 수집.
    """
    queries = [
        f'"{product_name_en}" AND (efficacy OR therapeutic OR clinical trial)',
        f'"{product_name_en}" AND (safety OR toxicity OR adverse effect)',
        f'"{product_name_en}" AND (drug interaction OR pharmacokinetics)',
        f'"{product_name_en}" AND (bioavailability OR absorption OR metabolism)',
        f'"{product_name_en}" AND (supplement OR nutraceutical)',
    ]

    all_pmids = set()
    for query in queries:
        pmids = search_pubmed(query, max_results=max_results // len(queries))
        all_pmids.update(pmids)
        time.sleep(REQUEST_DELAY)

    articles = fetch_articles(list(all_pmids))
    return articles


def collect_all_products(
    products: list[dict],
    output_dir: str = "data/raw",
    max_per_product: int = 50,
) -> dict[str, int]:
    """모든 천연물에 대해 논문을 수집하고 저장한다.

    Args:
        products: [{"name_ko": "강황", "name_en": "Curcumin"}, ...]
        output_dir: 저장 경로
        max_per_product: 천연물당 최대 논문 수

    Returns:
        {천연물명: 수집 논문 수} 딕셔너리
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    results = {}
    for product in products:
        name_ko = product["name_ko"]
        name_en = product["name_en"]
        print(f"[수집 중] {name_ko} ({name_en})...")

        articles = collect_for_natural_product(name_ko, name_en, max_per_product)

        # JSON 저장
        filename = output_path / f"pubmed_{name_en.lower().replace(' ', '_')}.json"
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(articles, f, ensure_ascii=False, indent=2)

        results[name_ko] = len(articles)
        print(f"  → {len(articles)}편 수집 완료 → {filename}")
        time.sleep(1)  # 천연물 간 딜레이

    return results


if __name__ == "__main__":
    # 테스트: NMN 논문 5편 수집
    print("=== PubMed 수집 테스트: NMN ===")
    pmids = search_pubmed('"NMN" AND (nicotinamide mononucleotide) AND supplement', 5)
    print(f"검색된 PMID: {pmids}")

    if pmids:
        articles = fetch_articles(pmids)
        for a in articles:
            print(f"\n[{a['pmid']}] {a['title']}")
            print(f"  저널: {a['journal']} ({a['year']})")
            print(f"  MeSH: {', '.join(a['mesh_terms'][:5])}")
            print(f"  초록: {a['abstract'][:150]}...")
