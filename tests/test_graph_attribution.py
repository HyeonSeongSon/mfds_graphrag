"""scripts/graph_attribution.py: 최소 홉 귀속 · 동률 복수 귀속 · 분류(AMENDMENTS 21)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import graph_attribution as GA  # noqa: E402
from mfds.pipeline.graph import GraphData  # noqa: E402

L = "001805"
P = {"graph": {"hops": 2, "no_expand_labels": ["Law", "AdminRule"], "expand_law_start": False}}


def ctx(labels: dict, edges: list) -> GA.Ctx:
    c = GA.Ctx()
    c.cache["gdata"] = GraphData(labels, edges)
    c.cache["pipeline"] = P
    return c


A44, P44, A75 = f"art:{L}:44", f"par:{L}:44:1", f"art:{L}:75"
LABELS = {"disp:1": "Disposition", "case:1": "Case", A44: "Article", P44: "Paragraph", A75: "Article",
          f"law:{L}": "Law", "ing:1": "Ingredient"}
EDGES = [("disp:1", "BASED_ON", P44), (A44, "HAS_PARAGRAPH", P44), ("case:1", "REFERENCES", A75),
         (A75, "CITES", A44), (f"law:{L}", "HAS_ARTICLE", A44), (f"law:{L}", "HAS_ARTICLE", A75)]


def test_category_mapping() -> None:
    assert GA.category("article", None) == "조문" and GA.category("law", None) == "법령"
    assert GA.category("ingredient", None) == "기타"
    assert GA.category("vector", "Disposition") == "처분 · 판례" and GA.category("vector", "Case") == "처분 · 판례"
    assert GA.category("vector", "Paragraph") == "조문"
    for lab in ("Annex", "AdminArticle", "DurRule", "AdminAppeal", "Interpretation"):
        assert GA.category("vector", lab) == "기타"
    assert GA.category("vector", "Law") == "기타"   # 법령은 질문의 법령명으로 잡힌 Law만(PREREG 306행)


def test_law_start_weight_does_not_change_ranking() -> None:
    c = ctx(LABELS, EDGES)
    base = [("disp:1", "case_disposition", 1.0, "처분 · 판례", "Disposition")]
    with_law = GA.graph_rank(base + [(f"law:{L}", "law", 0.5, "법령", None)], c)
    law_off = GA.graph_rank(base + [(f"law:{L}", "law", 0.0, "법령", None)], c)
    assert with_law == law_off == GA.graph_rank(base, c)   # expand_law_start false: 법령(가중 끔)은 구조상 0


def test_summary_counts_hop_distance() -> None:
    rows = [{"hit": True, "type": "T1", "cats": ["조문"], "detail": ["article"], "d": 0, "law_weight_drop": False},
            {"hit": True, "type": "T3", "cats": ["처분 · 판례", "조문"], "detail": ["Case", "article"], "d": 1,
             "law_weight_drop": False},
            {"hit": True, "type": "T3", "cats": ["벡터 순위만"], "detail": ["vector_rank"], "d": None, "law_weight_drop": False},
            {"hit": False, "type": "T1"}]
    s = GA.summarize(rows)["T1+T3"]
    assert s["hits"] == 3 and s["items"] == 4
    assert s["홉 거리"] == {"0": 1, "1": 1, "2": 0, "닿지 않음": 1}
    assert s["포함"]["조문"][0] == 2 and s["하나로만"]["조문"][0] == 1 and s["벡터 순위만"] == 1


def test_minimum_hop_wins_and_paragraph_counts_for_its_article() -> None:
    c = ctx(LABELS, EDGES)
    starts = [("disp:1", "case_disposition", 1.0, "처분 · 판례", "Disposition"),   # disp → par44: 1홉
              ("case:1", "case_disposition", 1.0, "처분 · 판례", "Case")]           # case → a75 → a44: 2홉
    d, cats, _ = GA.attribute(A44, starts, c)
    assert d == 1 and cats == ["처분 · 판례"]


def test_ties_record_all_categories() -> None:
    c = ctx(LABELS, EDGES)
    starts = [(A75, "article", 1.0, "조문", None), ("disp:1", "case_disposition", 0.5, "처분 · 판례", "Disposition")]
    d, cats, detail = GA.attribute(A44, starts, c)   # a75 → a44 1홉, disp → par44 1홉
    assert d == 1 and cats == ["처분 · 판례", "조문"] and set(detail) == {"article", "Disposition"}


def test_law_start_does_not_expand() -> None:
    c = ctx(LABELS, EDGES)
    d, cats, _ = GA.attribute(A44, [(f"law:{L}", "law", 0.5, "법령", None)], c)
    assert d is None and cats == []   # expand_law_start false: 법령 시작 노드는 넓히지 않는다


def test_start_on_target_itself_is_distance_zero() -> None:
    c = ctx(LABELS, EDGES)
    d, cats, _ = GA.attribute(A44, [(P44, "vector_other", 0.9, "조문", "Paragraph")], c)
    assert d == 0 and cats == ["조문"]


def test_first_gold_uses_article_units_top5() -> None:
    ranked = [P44, A44, f"art:{L}:1", f"art:{L}:2", f"art:{L}:3", f"art:{L}:4", A75]
    assert GA.first_gold(ranked, {A44}) == A44
    assert GA.first_gold(ranked, {A75}) is None   # 6번째 단위
