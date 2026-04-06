"""
Knowledge Graph 데이터 모델 및 시각화
- 전략서 Phase 4: 4계층 구조의 네비게이션 지도
- NetworkX 기반 그래프 구축
- Plotly 기반 인터랙티브 시각화
"""

import json
from pathlib import Path
from typing import Optional

import networkx as nx
import plotly.graph_objects as go

from src.data.natural_products_db import NATURAL_PRODUCTS


# ============================================================
# 노드 타입 정의 (4계층)
# ============================================================

class NodeType:
    SYMPTOM = "symptom"           # 증상/질환
    MECHANISM = "mechanism"       # Target Mechanism (기전)
    COMPOUND = "compound"         # Bio-Active Compound (활성성분)
    PRODUCT = "product"           # Natural Source (천연물)


class EdgeType:
    TARGETS = "targets"           # 증상 → 기전
    ACTS_VIA = "acts_via"         # 성분 → 기전
    CONTAINS = "contains"         # 천연물 → 성분
    TREATS = "treats"             # 천연물 → 증상 (간접 관계)
    INTERACTS = "interacts_with"  # 약물 상호작용
    PAIRS_WITH = "pairs_with"     # 시너지 병용


# ============================================================
# Knowledge Graph 빌더
# ============================================================

class NutrientKnowledgeGraph:
    """천연물 지식 그래프"""

    def __init__(self):
        self.graph = nx.DiGraph()
        self._build_from_db()

    def _build_from_db(self):
        """NATURAL_PRODUCTS DB에서 그래프를 자동 구축한다."""
        for product in NATURAL_PRODUCTS:
            # 천연물 노드
            product_node = f"product:{product['id']}"
            self.graph.add_node(
                product_node,
                type=NodeType.PRODUCT,
                label=product["name_ko"],
                label_en=product["name_en"],
                category=product["category"],
                evidence_level=product["evidence_level"],
                standardization=product.get("standardization", ""),
            )

            for compound_data in product["active_compounds"]:
                # 성분 노드
                compound_name = compound_data["name"]
                compound_node = f"compound:{compound_name}"
                if not self.graph.has_node(compound_node):
                    self.graph.add_node(
                        compound_node,
                        type=NodeType.COMPOUND,
                        label=compound_name,
                        bioavailability=compound_data.get("oral_bioavailability"),
                    )

                # 천연물 → 성분 (contains)
                self.graph.add_edge(
                    product_node, compound_node,
                    type=EdgeType.CONTAINS,
                )

                # 기전 노드들
                for mechanism in compound_data["mechanism"]:
                    mech_node = f"mechanism:{mechanism}"
                    if not self.graph.has_node(mech_node):
                        self.graph.add_node(
                            mech_node,
                            type=NodeType.MECHANISM,
                            label=mechanism,
                        )

                    # 성분 → 기전 (acts_via)
                    self.graph.add_edge(
                        compound_node, mech_node,
                        type=EdgeType.ACTS_VIA,
                    )

                # 증상/타겟 노드들
                for target in compound_data["targets"]:
                    symptom_node = f"symptom:{target}"
                    if not self.graph.has_node(symptom_node):
                        self.graph.add_node(
                            symptom_node,
                            type=NodeType.SYMPTOM,
                            label=target,
                        )

                    # 기전 → 증상 (targets) - 각 기전에서 증상으로
                    for mechanism in compound_data["mechanism"]:
                        mech_node = f"mechanism:{mechanism}"
                        if not self.graph.has_edge(mech_node, symptom_node):
                            self.graph.add_edge(
                                mech_node, symptom_node,
                                type=EdgeType.TARGETS,
                            )

        # 시너지 병용 관계 추가
        self._add_synergy_edges()

    def _add_synergy_edges(self):
        """알려진 시너지 병용 관계를 추가한다."""
        synergies = [
            ("product:NP004", "product:NP021", "비타민 D3 + K2: 칼슘 대사 최적화"),
            ("product:NP003", "product:NP029", "NMN + TMG: 메틸화 균형 유지"),
            ("product:NP001", "compound:Curcumin", "강황 + 피페린: 흡수율 2000% 증가"),
            ("product:NP008", "product:NP020", "비타민 C + 철분: 철분 흡수 촉진"),
            ("product:NP018", "compound:Glucosamine sulfate", "글루코사민 + 콘드로이틴 + MSM: 관절 시너지"),
        ]
        for src, tgt, desc in synergies:
            if self.graph.has_node(src) and self.graph.has_node(tgt):
                self.graph.add_edge(src, tgt, type=EdgeType.PAIRS_WITH, description=desc)

    def get_stats(self) -> dict:
        """그래프 통계를 반환한다."""
        node_types = {}
        for _, data in self.graph.nodes(data=True):
            ntype = data.get("type", "unknown")
            node_types[ntype] = node_types.get(ntype, 0) + 1

        edge_types = {}
        for _, _, data in self.graph.edges(data=True):
            etype = data.get("type", "unknown")
            edge_types[etype] = edge_types.get(etype, 0) + 1

        return {
            "total_nodes": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            "node_types": node_types,
            "edge_types": edge_types,
        }

    def find_path(self, symptom: str, max_depth: int = 4) -> list[list[str]]:
        """증상에서 천연물까지의 경로를 찾는다 (역추적)."""
        symptom_node = f"symptom:{symptom}"
        if not self.graph.has_node(symptom_node):
            return []

        paths = []
        # 역방향 탐색: 증상 ← 기전 ← 성분 ← 천연물
        reverse_graph = self.graph.reverse()
        for node in self.graph.nodes():
            if self.graph.nodes[node].get("type") == NodeType.PRODUCT:
                try:
                    for path in nx.all_simple_paths(reverse_graph, symptom_node, node, cutoff=max_depth):
                        labeled_path = []
                        for n in path:
                            label = self.graph.nodes[n].get("label", n)
                            ntype = self.graph.nodes[n].get("type", "")
                            labeled_path.append(f"[{ntype}] {label}")
                        paths.append(labeled_path)
                except nx.NetworkXNoPath:
                    continue

        return paths

    def get_subgraph_for_symptom(self, symptom: str) -> nx.DiGraph:
        """특정 증상에 관련된 서브그래프를 추출한다."""
        symptom_node = f"symptom:{symptom}"
        if not self.graph.has_node(symptom_node):
            return nx.DiGraph()

        related_nodes = set()
        related_nodes.add(symptom_node)

        # 증상과 연결된 기전들
        for pred in self.graph.predecessors(symptom_node):
            related_nodes.add(pred)
            # 기전과 연결된 성분들
            for pred2 in self.graph.predecessors(pred):
                related_nodes.add(pred2)
                # 성분과 연결된 천연물
                for pred3 in self.graph.predecessors(pred2):
                    related_nodes.add(pred3)

        return self.graph.subgraph(related_nodes).copy()

    def build_interactive_kg_html(self, target: str) -> Optional[str]:
        """증상에 연결된 모든 천연물을 spring layout으로 보여주고,
        천연물 노드에 마우스를 올리면 해당 경로만 빨간색으로 하이라이트되는
        인터랙티브 HTML을 생성한다.
        """
        import json as _json

        sub = self.get_subgraph_for_symptom(target)
        if sub.number_of_nodes() < 2:
            return None

        all_product_nodes = [
            n for n, d in sub.nodes(data=True)
            if d.get("type") == NodeType.PRODUCT
        ]
        if not all_product_nodes:
            return None

        # Spring layout
        pos = nx.spring_layout(sub, k=2, iterations=50, seed=42)

        # 각 천연물별 경로 엣지 인덱스를 사전 계산
        symptom_node = f"symptom:{target}"
        reverse_graph = sub.reverse()

        # 엣지 리스트 (순서 보존)
        edge_list = list(sub.edges())
        # 천연물별 → 해당 경로에 포함되는 엣지 인덱스
        product_edge_map: dict[str, list[int]] = {}  # node_id → [edge_idx, ...]
        product_node_map: dict[str, list[int]] = {}  # node_id → [node global indices]

        # 노드 리스트 (타입별 순서)
        node_order = list(sub.nodes())
        node_idx_map = {n: i for i, n in enumerate(node_order)}

        for pnode in all_product_nodes:
            path_edges = set()
            path_nodes = set()
            try:
                for path in nx.all_simple_paths(reverse_graph, symptom_node, pnode, cutoff=4):
                    for i, node in enumerate(path):
                        path_nodes.add(node)
                        if i > 0:
                            edge = (path[i], path[i - 1])
                            path_edges.add(edge)
            except nx.NetworkXNoPath:
                continue

            edge_indices = []
            for ei, (src, tgt) in enumerate(edge_list):
                if (src, tgt) in path_edges:
                    edge_indices.append(ei)
            product_edge_map[pnode] = edge_indices
            product_node_map[pnode] = [node_idx_map[n] for n in path_nodes if n in node_idx_map]

        # 노드 데이터 (타입별)
        color_map = {
            NodeType.SYMPTOM: "#FF6B6B",
            NodeType.MECHANISM: "#4ECDC4",
            NodeType.COMPOUND: "#45B7D1",
            NodeType.PRODUCT: "#96CEB4",
        }
        size_map = {NodeType.SYMPTOM: 20, NodeType.MECHANISM: 15, NodeType.COMPOUND: 18, NodeType.PRODUCT: 25}

        # 엣지 좌표 (개별 엣지별로 분리)
        edges_data = []
        for src, tgt in edge_list:
            x0, y0 = pos[src]
            x1, y1 = pos[tgt]
            edges_data.append({"x": [x0, x1, None], "y": [y0, y1, None]})

        # 노드 데이터 (타입별 그룹)
        type_groups = {}
        for ntype in [NodeType.SYMPTOM, NodeType.MECHANISM, NodeType.COMPOUND, NodeType.PRODUCT]:
            nodes = [n for n in sub.nodes() if sub.nodes[n].get("type") == ntype]
            if not nodes:
                continue
            group = {
                "x": [pos[n][0] for n in nodes],
                "y": [pos[n][1] for n in nodes],
                "labels": [sub.nodes[n].get("label", n) for n in nodes],
                "colors": [color_map.get(ntype, "#999")] * len(nodes),
                "sizes": [size_map.get(ntype, 15)] * len(nodes),
                "ids": nodes,
                "type": ntype,
                "hovers": [],
            }
            for n in nodes:
                d = sub.nodes[n]
                h = f"<b>{d.get('label', n)}</b><br>Type: {ntype}"
                if d.get("evidence_level"):
                    h += f"<br>Evidence: Level {d['evidence_level']}"
                if d.get("bioavailability"):
                    h += f"<br>Bioavailability: {d['bioavailability']*100:.0f}%"
                if d.get("category"):
                    h += f"<br>Category: {d['category']}"
                group["hovers"].append(h)
            type_groups[ntype] = group

        type_names = {
            NodeType.SYMPTOM: "증상",
            NodeType.MECHANISM: "기전",
            NodeType.COMPOUND: "성분",
            NodeType.PRODUCT: "천연물",
        }

        # product 노드의 인덱스 → 경로 엣지 매핑 (JS용)
        product_group = type_groups.get(NodeType.PRODUCT)
        hover_map = {}  # product group 내 index → edge indices
        if product_group:
            for pi, pid in enumerate(product_group["ids"]):
                hover_map[pi] = {
                    "edges": product_edge_map.get(pid, []),
                }

        # Plotly traces를 JSON으로 구성
        traces = []

        # 엣지 traces (개별 엣지마다 하나의 trace)
        for ei, ed in enumerate(edges_data):
            traces.append({
                "x": ed["x"], "y": ed["y"],
                "mode": "lines",
                "line": {"width": 0.8, "color": "#888"},
                "hoverinfo": "none",
                "showlegend": False,
                "type": "scatter",
            })
        num_edge_traces = len(traces)

        # 노드 traces (타입별)
        trace_type_order = [NodeType.SYMPTOM, NodeType.MECHANISM, NodeType.COMPOUND, NodeType.PRODUCT]
        product_trace_idx = None
        for ntype in trace_type_order:
            if ntype not in type_groups:
                continue
            g = type_groups[ntype]
            trace_idx = len(traces)
            if ntype == NodeType.PRODUCT:
                product_trace_idx = trace_idx
            traces.append({
                "x": g["x"], "y": g["y"],
                "mode": "markers+text",
                "text": g["labels"],
                "textposition": "top center",
                "textfont": {"size": 9},
                "hoverinfo": "text",
                "hovertext": g["hovers"],
                "name": type_names.get(ntype, ntype),
                "marker": {
                    "size": g["sizes"],
                    "color": g["colors"],
                    "line": {"width": 1, "color": "white"},
                },
                "type": "scatter",
            })

        layout = {
            "title": {"text": f"'{target}' Knowledge Graph ({len(all_product_nodes)}종 천연물) — 천연물에 마우스를 올리면 경로가 하이라이트됩니다", "font": {"size": 14}},
            "showlegend": False,
            "hovermode": "closest",
            "xaxis": {"showgrid": False, "zeroline": False, "showticklabels": False},
            "yaxis": {"showgrid": False, "zeroline": False, "showticklabels": False},
            "plot_bgcolor": "white",
            "margin": {"l": 10, "r": 10, "t": 50, "b": 10},
            "autosize": True,
        }

        # 범례를 HTML div로 직접 그린다 (Plotly 범례 대신)
        legend_html = """
<div style="position:absolute; top:60px; right:15px; background:rgba(255,255,255,0.95);
            border:1px solid #ccc; border-radius:6px; padding:10px 14px; font-size:13px;
            font-family:sans-serif; line-height:1.8; z-index:100;">
  <span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#FF6B6B;vertical-align:middle;margin-right:6px;"></span>증상<br>
  <span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#4ECDC4;vertical-align:middle;margin-right:6px;"></span>기전<br>
  <span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#45B7D1;vertical-align:middle;margin-right:6px;"></span>성분<br>
  <span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:#96CEB4;vertical-align:middle;margin-right:6px;"></span>천연물
</div>"""

        traces_json = _json.dumps(traces, ensure_ascii=False)
        layout_json = _json.dumps(layout, ensure_ascii=False)
        hover_map_json = _json.dumps(hover_map)

        html = f"""
<!DOCTYPE html>
<html>
<head>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>html,body{{margin:0;padding:0;width:100%;height:100%;overflow:hidden}}#graph{{width:100%;height:100%}}</style>
</head>
<body>
<div style="position:relative;width:100%;height:100%">
<div id="graph" style="width:100%;height:100%"></div>
{legend_html}
</div>
<script>
var traces = {traces_json};
var layout = {layout_json};
var hoverMap = {hover_map_json};
var numEdgeTraces = {num_edge_traces};
var productTraceIdx = {product_trace_idx if product_trace_idx is not None else 'null'};

// 원래 엣지 색상/너비 저장
var origEdgeColors = [];
var origEdgeWidths = [];
for (var i = 0; i < numEdgeTraces; i++) {{
    origEdgeColors.push(traces[i].line.color);
    origEdgeWidths.push(traces[i].line.width);
}}

Plotly.newPlot('graph', traces, layout, {{responsive: true}}).then(function(gd) {{

    // 천연물 노드에 hover 시 경로 하이라이트
    gd.on('plotly_hover', function(data) {{
        if (productTraceIdx === null) return;
        var pt = data.points[0];
        if (pt.curveNumber !== productTraceIdx) return;

        var pi = pt.pointIndex;
        var info = hoverMap[pi];
        if (!info) return;

        var hlEdges = new Set(info.edges);

        // 모든 엣지 업데이트
        var update = {{}};
        for (var i = 0; i < numEdgeTraces; i++) {{
            if (hlEdges.has(i)) {{
                update[i] = {{'line.color': '#FF4444', 'line.width': 4}};
            }} else {{
                update[i] = {{'line.color': '#e0e0e0', 'line.width': 0.4}};
            }}
        }}
        // Plotly restyle (batch)
        var traceIndices = [];
        var colors = [];
        var widths = [];
        for (var i = 0; i < numEdgeTraces; i++) {{
            traceIndices.push(i);
            if (hlEdges.has(i)) {{
                colors.push('#FF4444');
                widths.push(4);
            }} else {{
                colors.push('#e0e0e0');
                widths.push(0.4);
            }}
        }}
        Plotly.restyle(gd, {{'line.color': colors, 'line.width': widths}}, traceIndices);
    }});

    // 마우스 떠나면 원래 색상 복원
    gd.on('plotly_unhover', function(data) {{
        var traceIndices = [];
        var colors = [];
        var widths = [];
        for (var i = 0; i < numEdgeTraces; i++) {{
            traceIndices.push(i);
            colors.push(origEdgeColors[i]);
            widths.push(origEdgeWidths[i]);
        }}
        Plotly.restyle(gd, {{'line.color': colors, 'line.width': widths}}, traceIndices);
    }});
}});
</script>
</body>
</html>"""
        return html

    def visualize(
        self,
        subgraph: Optional[nx.DiGraph] = None,
        title: str = "Nutrient Atlas Knowledge Graph",
        output_path: Optional[str] = None,
    ) -> go.Figure:
        """Plotly로 인터랙티브 그래프를 시각화한다."""
        G = subgraph if subgraph is not None else self.graph

        # 레이아웃 계산
        pos = nx.spring_layout(G, k=2, iterations=50, seed=42)

        # 노드 타입별 색상
        color_map = {
            NodeType.SYMPTOM: "#FF6B6B",     # 빨강
            NodeType.MECHANISM: "#4ECDC4",   # 청록
            NodeType.COMPOUND: "#45B7D1",    # 파랑
            NodeType.PRODUCT: "#96CEB4",     # 초록
        }

        size_map = {
            NodeType.SYMPTOM: 20,
            NodeType.MECHANISM: 15,
            NodeType.COMPOUND: 18,
            NodeType.PRODUCT: 25,
        }

        # 엣지 트레이스
        edge_x, edge_y = [], []
        for src, tgt in G.edges():
            x0, y0 = pos[src]
            x1, y1 = pos[tgt]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])

        edge_trace = go.Scatter(
            x=edge_x, y=edge_y,
            line=dict(width=0.8, color="#888"),
            hoverinfo="none",
            mode="lines",
        )

        # 노드 트레이스 (타입별)
        node_traces = []
        for ntype, color in color_map.items():
            nodes = [n for n, d in G.nodes(data=True) if d.get("type") == ntype]
            if not nodes:
                continue

            node_x = [pos[n][0] for n in nodes]
            node_y = [pos[n][1] for n in nodes]
            labels = [G.nodes[n].get("label", n) for n in nodes]
            hover_texts = []
            for n in nodes:
                data = G.nodes[n]
                text = f"<b>{data.get('label', n)}</b><br>Type: {ntype}"
                if "evidence_level" in data:
                    text += f"<br>Evidence: Level {data['evidence_level']}"
                if "bioavailability" in data and data["bioavailability"]:
                    text += f"<br>Bioavailability: {data['bioavailability']*100:.0f}%"
                if "category" in data:
                    text += f"<br>Category: {data['category']}"
                hover_texts.append(text)

            type_label_map = {
                NodeType.SYMPTOM: "Symptom",
                NodeType.MECHANISM: "Mechanism",
                NodeType.COMPOUND: "Compound",
                NodeType.PRODUCT: "Natural Product",
            }

            node_traces.append(go.Scatter(
                x=node_x, y=node_y,
                mode="markers+text",
                hoverinfo="text",
                hovertext=hover_texts,
                text=labels,
                textposition="top center",
                textfont=dict(size=9),
                name=type_label_map.get(ntype, ntype),
                marker=dict(
                    size=size_map.get(ntype, 15),
                    color=color,
                    line=dict(width=1, color="white"),
                ),
            ))

        fig = go.Figure(
            data=[edge_trace] + node_traces,
            layout=go.Layout(
                title=dict(text=title, font=dict(size=16)),
                showlegend=True,
                hovermode="closest",
                xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                plot_bgcolor="white",
                width=1200,
                height=800,
            ),
        )

        if output_path:
            fig.write_html(output_path)
            print(f"Graph saved: {output_path}")

        return fig

    def export_graph_data(self, output_path: str = "data/processed/knowledge_graph.json"):
        """그래프 데이터를 JSON으로 내보낸다."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        nodes = []
        for node_id, data in self.graph.nodes(data=True):
            nodes.append({"id": node_id, **data})

        edges = []
        for src, tgt, data in self.graph.edges(data=True):
            edges.append({"source": src, "target": tgt, **data})

        export_data = {
            "stats": self.get_stats(),
            "nodes": nodes,
            "edges": edges,
        }

        with open(path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

        print(f"Graph data exported: {path}")
        return export_data


if __name__ == "__main__":
    kg = NutrientKnowledgeGraph()
    stats = kg.get_stats()

    print("=== Nutrient Atlas Knowledge Graph ===")
    print(f"Total nodes: {stats['total_nodes']}")
    print(f"Total edges: {stats['total_edges']}")
    print(f"\nNode types:")
    for ntype, count in stats["node_types"].items():
        print(f"  {ntype}: {count}")
    print(f"\nEdge types:")
    for etype, count in stats["edge_types"].items():
        print(f"  {etype}: {count}")

    # 경로 탐색 테스트
    print("\n=== Path: Insomnia ===")
    paths = kg.find_path("불면증")
    for path in paths[:5]:
        print("  " + " -> ".join(path))

    # 서브그래프 시각화
    sub = kg.get_subgraph_for_symptom("불면증")
    print(f"\nSubgraph for insomnia: {sub.number_of_nodes()} nodes, {sub.number_of_edges()} edges")

    # 전체 그래프 시각화 저장
    kg.visualize(output_path="data/processed/knowledge_graph_full.html", title="Nutrient Atlas - Full Knowledge Graph")

    # 불면증 서브그래프 시각화
    kg.visualize(subgraph=sub, output_path="data/processed/knowledge_graph_insomnia.html", title="Nutrient Atlas - Insomnia Subgraph")

    # 데이터 내보내기
    kg.export_graph_data()
