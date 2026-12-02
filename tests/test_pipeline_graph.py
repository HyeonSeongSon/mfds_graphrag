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
