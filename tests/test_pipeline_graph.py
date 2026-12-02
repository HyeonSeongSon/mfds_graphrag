"""mfds/pipeline/graph.py: 시작 노드 · 확장 · 근거 종류 필터 · 귀속. 합성 그래프만 쓴다."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mfds.pipeline.graph import GraphData, read_ko_dict  # noqa: E402


def make():
    labels = {"law:1": "Law", "art:1:1": "Article", "art:1:2": "Article", "art:2:1": "Article", "par:2:1:1": "Paragraph",
              "case:1": "Case", "disp:food:1": "Disposition", "ing:a": "Ingredient", "ing:b": "Ingredient",
              "dur:pair:a:b": "DurRule", "anx:1:1": "Annex", "art:9:9": "Article"}
    edges = [("law:1", "HAS_ARTICLE", "art:1:1"), ("law:1", "HAS_ARTICLE", "art:1:2"),
             ("art:1:1", "DELEGATES_TO", "art:2:1"), ("art:2:1", "HAS_PARAGRAPH", "par:2:1:1"),
             ("case:1", "REFERENCES", "art:1:1"), ("disp:food:1", "BASED_ON", "art:1:1"),
             ("dur:pair:a:b", "INVOLVES", "ing:a"), ("dur:pair:a:b", "INVOLVES", "ing:b"),
             ("art:1:2", "CITES", "art:9:9")]
    ing = {"ing:a": {"methotrexate", "mtx"}, "ing:b": {"acemetacin"}}
    return GraphData(labels, edges, {"law:1": ("약사법", "")}, ing, {"ing:a": {"메토트렉세이트"}})


def test_expand_keeps_evidence_kinds_only_and_scores_by_distance() -> None:
    g = make()
    hits, _ = g.expand([("art:1:1", "article", 1.0)], hops=2)
    uids = [u for u, _, _ in hits]
    assert uids[0] == "art:1:1"                                   # 거리 0
    assert "case:1" not in uids and "disp:food:1" not in uids and "law:1" not in uids  # 근거 종류 아님
    assert uids.index("art:2:1") < uids.index("par:2:1:1")        # 거리 1 → 2
    hits1, _ = g.expand([("art:1:1", "article", 1.0)], hops=1)
    assert "par:2:1:1" not in [u for u, _, _ in hits1]


def test_law_is_not_expanded_through_but_hub_start_option() -> None:
    g = make()
    h = [u for u, _, _ in g.expand([("art:1:1", "article", 1.0)], hops=2)[0]]
    assert "art:1:2" not in h   # Law를 거쳐 형제 조문으로 넘치지 않는다
    h2 = [u for u, _, _ in g.expand([("law:1", "law", 0.5)], hops=1)[0]]
    assert h2 == []             # 법령 시작 노드는 기본적으로 확장하지 않음
    h3 = [u for u, _, _ in g.expand([("law:1", "law", 0.5)], hops=1, expand_law_start=True)[0]]
    assert set(h3) == {"art:1:1", "art:1:2"}


def test_attribution_and_multiple_starts() -> None:
    g = make()
    hits, info = g.expand([("case:1", "case_disposition", 1.2), ("art:2:1", "article", 1.0)], hops=1)
    kinds = {u: k for u, _, k in hits}
    assert kinds["art:1:1"] == "case_disposition"   # 판례에서 한 홉
    assert kinds["art:2:1"] == "article"            # 자기 자신(거리 0)이 가장 크게 기여
    assert info["starts"] == 2


def test_ingredient_starts_and_ko_names() -> None:
    g = make()
    assert g.ingredient_starts("Methotrexate와 acemetacin을 같이 써도 되나요?") == ["ing:a", "ing:b"]
    assert g.ingredient_starts("메토트렉세이트 복용 중입니다") == ["ing:a"]
    assert g.ingredient_starts("mtx") == []   # 4자 미만 이름은 오탐 방지로 쓰지 않는다
    assert g.ingredient_starts("아무 성분도 없음") == []


def test_unknown_start_ignored_and_ko_dict_reader(tmp_path) -> None:
    g = make()
    assert g.expand([("art:없음", "article", 1.0)])[0] == []
    p = tmp_path / "ko.tsv"
    p.write_text("# 주석\nuid\tko_name\tsource_en\ning:a\t메토트렉세이트\tmtx\ning:a\t엠티엑스\tmtx\n", encoding="utf-8")
    assert read_ko_dict(p) == {"ing:a": {"메토트렉세이트", "엠티엑스"}}
    assert read_ko_dict(tmp_path / "없음.tsv") == {}


# ---- D 시도용 새 키(hub_exponent · vector_rank_decay): 키가 없거나 기본값이면 변경 전과 같아야 한다(D0 기준선 행이 유효하도록)

def test_default_hub_exponent_keeps_scores_identical_to_before() -> None:
    g = make()
    starts = [("case:1", "case_disposition", 1.2), ("art:2:1", "article", 1.0)]
    base, _ = g.expand(starts, hops=2)
    assert g.expand(starts, hops=2, hub_exponent=0.0)[0] == base
    assert dict((u, s) for u, s, _ in base)["art:1:1"] == 1.2 / 2 + 1.0 / 2     # 변경 전 식: Σ w / (1 + 거리)


def test_degree_excludes_structural_edges_and_counts_distinct_neighbors() -> None:
    g = make()
    assert g.degree("art:1:1") == 3        # art:2:1 · case:1 · disp:food:1 (HAS_ARTICLE 제외)
    assert g.degree("art:2:1") == 1        # art:1:1 (HAS_PARAGRAPH 제외)
    assert g.degree("law:1") == 0          # 구조 엣지뿐
    assert g.degree("없는노드") == 0
    g2 = GraphData({"a": "Article", "b": "Article"}, [("a", "CITES", "b"), ("a", "DELEGATES_TO", "b")])
    assert g2.degree("a") == 1             # 같은 이웃이 다른 엣지 유형이어도 1


def test_hub_exponent_penalizes_reached_hubs_but_not_start_nodes() -> None:
    g = make()
    d1 = dict((u, s) for u, s, _ in g.expand([("case:1", "case_disposition", 1.2)], hops=1, hub_exponent=0.5)[0])
    assert abs(d1["art:1:1"] - (1.2 / 2) / 3 ** 0.5) < 1e-12              # 도달한 허브(차수 3)는 감점
    d2 = dict((u, s) for u, s, _ in g.expand([("art:1:1", "article", 1.0)], hops=1, hub_exponent=0.5)[0])
    assert d2["art:1:1"] == 1.0                                            # 시작 노드 자신(거리 0)은 감점 없음
    assert abs(d2["art:2:1"] - (1.0 / 2) / 1.0) < 1e-12                    # 차수 1은 그대로


def test_vector_rank_decay_default_is_identity_and_decays_by_rank(monkeypatch) -> None:
    from mfds.pipeline import systems

    g = make()
    seen: list = []
    orig = g.expand

    def spy(starts, **kw):
        seen.append(list(starts))
        return orig(starts, **kw)

    g.expand = spy

    class R:                                     # 질문에 법령 · 조문이 없는 상황
        pattern = __import__("re").compile("(?!x)x")

        def resolve(self, text):
            return type("Res", (), {"article_uids": []})()

    monkeypatch.setattr(systems, "vector_ranked", lambda text, ctx, all_kinds=False: [("art:1:1", 0.8, "Article"), ("art:2:1", 0.8, "Article"), ("case:1", 0.5, "Case")])
    base = {"weights": {"article": 1.0, "law": 0.5, "ingredient": 1.0}, "vector_starts": 3, "hops": 1,
            "no_expand_labels": ["Law"], "expand_law_start": False}

    def ctx(**extra):
        return type("C", (), {"cache": {"pipeline": {"graph": {**base, **extra}}, "gdata": g, "resolver": R()}, "cfg": {}})()

    systems.graph_ranked("질문", ctx())
    assert [w for _, _, w in seen[-1]] == [0.8, 0.8, 0.5]                      # 키 없음 = 감쇠 없음
    systems.graph_ranked("질문", ctx(vector_rank_decay=1.0, hub_exponent=0.0))
    assert [w for _, _, w in seen[-1]] == [0.8, 0.8, 0.5]
    systems.graph_ranked("질문", ctx(vector_rank_decay=0.5))
    assert [w for _, _, w in seen[-1]] == [0.8, 0.4, 0.125]
