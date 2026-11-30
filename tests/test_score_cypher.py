"""Text2Cypher 채점(eval/score_cypher.py, PREREG 4-3 · 4-5). 합성 문항 · 기록만 쓴다."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT))
import cypher_exec as C  # noqa: E402
import score as S  # noqa: E402
import score_cypher as SC  # noqa: E402

LD = SimpleNamespace(names={"약사법": "001", "약사법 시행규칙": "003", "건강기능식품법": "005",
                            "건강기능식품에 관한 법률": "005"},
                     title={"001": "약사법", "003": "약사법 시행규칙", "005": "건강기능식품에 관한 법률"})


def other(name: str = "개인정보 보호법") -> dict:
    return {"id": "test:refusal:other:0", "type": "T5", "split": "test", "meta": {"kind": "other_ministry_law"},
            "slots": {"law_name": {"uid": None, "label": name}}}


def missing(lid: str = "003", no: int = 120) -> dict:
    return {"id": "test:refusal:missing:0", "type": "T5", "split": "test", "meta": {"kind": "missing_article"},
            "slots": {"law_name": {"uid": f"law:{lid}", "label": LD.title[lid]},
                      "article_no": {"uid": None, "label": str(no)}}}


def rec(query: str, rows=None, status="ok", exec_status="ok", backend="local") -> dict:
    return {"id": "x", "backend": backend, "status": status, "retries": 0, "query": query,
            "exec": None if query == C.NO_QUERY else {"status": exec_status, "rows": rows or [], "over_limit": False}}


# ---------------------------------------------------------------- 리터럴


def test_literals_strings_ints_comments() -> None:
    s, i = SC.literals("MATCH (l:Law {name: '약사법'}) // 'x' 12\nWHERE a.number = 120 AND b.t = \"제5조\" RETURN 1")
    assert s == ["약사법", "제5조"] and i == [120, 1]


def test_literal_law_name_containment_and_scope() -> None:
    it = other()
    assert SC.literal_ok("MATCH (l:Law {name: '개인정보 보호법'}) RETURN l", "other_ministry_law", it["slots"], LD)
    assert SC.literal_ok("MATCH (l:Law) WHERE l.name = '「개인정보  보호법」' RETURN l", "other_ministry_law", it["slots"], LD)
    assert not SC.literal_ok("MATCH (l:Law) WHERE l.name CONTAINS '개인정보' RETURN l", "other_ministry_law", it["slots"], LD)
    m = missing("003")
    q = "MATCH (l:Law {{name: '{}'}})-[:HAS_ARTICLE]->(a:Article {{number: 120, branch: 0}}) RETURN a"
    assert SC.literal_ok(q.format("약사법 시행규칙"), "missing_article", m["slots"], LD)
    # 다른 식약처 법령명(모법 이름)은 그 문항 법령명이 아니다
    assert not SC.literal_ok(q.format("약사법"), "missing_article", m["slots"], LD)
    # 번호가 숫자 리터럴이 아니면(문자열 안) 불인정
    assert not SC.literal_ok("MATCH (a:Article) WHERE a.law = '약사법 시행규칙' AND a.no = '120' RETURN a",
                             "missing_article", m["slots"], LD)
    # 약칭
    m5 = missing("005", 99)
    assert SC.literal_ok("MATCH (l:Law {abbr: '건강기능식품법'})--(a {number: 99}) RETURN a", "missing_article", m5["slots"], LD)
    # uid 경로: 법령ID · 조 번호
    assert SC.literal_ok("MATCH (a:Article {uid: 'art:003:120'}) RETURN a", "missing_article", m["slots"], LD)
    assert not SC.literal_ok("MATCH (a:Article {uid: 'art:003:12'}) RETURN a", "missing_article", m["slots"], LD)


# ---------------------------------------------------------------- 거절 채점


def test_refusal_kinds() -> None:
    oos = {"meta": {"kind": "out_of_scope"}, "slots": {}}
    assert SC.score_refusal(oos, rec(C.NO_QUERY), oos, LD)["main"] == 1
    assert SC.score_refusal(oos, rec("MATCH (n) RETURN n LIMIT 0"), oos, LD)["main"] == 0
    it = other()
    q = "MATCH (l:Law {name: '개인정보 보호법'}) RETURN l"
    assert SC.score_refusal(it, rec(C.NO_QUERY), it, LD)["via"] == "no_query"
    r = SC.score_refusal(it, rec(q, []), it, LD)
    assert r["main"] == 1 and r["via"] == "empty"
    assert SC.score_refusal(it, rec(q, [{"l": None}]), it, LD)["main"] == 1  # 모든 값 null도 빈 결과
    assert SC.score_refusal(it, rec(q, [{"l": {"uid": "law:9"}}]), it, LD)["main"] == 0
    assert SC.score_refusal(it, rec(q, exec_status="syntax_error"), it, LD)["main"] == 0
    assert SC.score_refusal(it, rec("MATCH (l:Law) RETURN l", []), it, LD)["main"] == 0  # 법령명 리터럴 없음
    assert SC.score_refusal(it, rec(C.NO_QUERY, status="truncated"), it, LD)["main"] == 0
    assert SC.score_refusal(it, rec(C.NO_QUERY, status="error", backend="api"), it, LD) is None


def test_colloquial_refusal_uses_original_slots() -> None:
    v1 = other("개인정보 보호법")
    col = {**v1, "id": v1["id"] + ":c", "orig_id": v1["id"], "slots": {"law_name": {"uid": None, "label": "개인정보법"}}}
    q = "MATCH (l:Law {name: '개인정보법'}) RETURN l"
    t = SC.table([col], {col["id"]: rec(q)}, {"items": {}}, {v1["id"]: v1}, LD, set(), set(), 1, 50)
    assert t["table"]["거절 전체"]["main"]["k"] == 0  # 구어체 문장의 이름이 아니라 원래 슬롯으로 본다


# ---------------------------------------------------------------- 본 문항


def items_and_gold():
    items = [{"id": "test:m1:0", "type": "T4-M1", "intent": "m1_delegated_articles", "meta": {"heldout_law": False}},
             {"id": "test:m3:0", "type": "T4-M3", "intent": "m3_pair_and_age", "meta": {"heldout_law": True}},
             {"id": "test:t6:0", "type": "T6", "intent": "t6_delegated_count", "meta": {"heldout_law": False}}]
    gold = {"items": {"test:m1:0": {"gold": ["art:1:2"], "raw": ["art:1:2"]},
                      "test:m3:0": {"gold": ["ing:a"], "raw": ["ing:a"]},
                      "test:t6:0": {"gold": 3, "raw": 3}}}
    return items, gold


def test_score_item_statuses() -> None:
    items, gold = items_and_gold()
    it, g = items[0], gold["items"]["test:m1:0"]
    assert SC.score_item(it, rec("Q", [{"u": "art:1:2"}]), g)["main"] == 1
    assert SC.score_item(it, rec("Q", [{"u": "art:1:2"}, {"u": "art:1:9"}]), g)["main"] == 0
    assert SC.score_item(it, rec(C.NO_QUERY), g)["main"] == 0
    assert SC.score_item(it, rec("Q", exec_status="timeout"), g)["main"] == 0
    for st in ("truncated", "format_error", "error"):
        assert SC.score_item(it, rec("Q", [{"u": "art:1:2"}], status=st), g)["main"] == 0
    assert SC.score_item(it, rec("Q", status="policy_refusal", backend="api"), g) is None
    assert SC.score_item(it, None, g)["main"] == 0
    assert SC.score_item(it, rec("Q", [{"u": "art:1:2"}, {"u": "art:1:9"}]), g)["jaccard"] == 0.5


def test_table_heldout_split_and_compare() -> None:
    items, gold = items_and_gold()
    good = {"test:m1:0": rec("Q", [{"u": "art:1:2"}]), "test:m3:0": rec("Q", [{"u": "ing:a"}]),
            "test:t6:0": rec("Q", [{"n": 3}])}
    bad = {**good, "test:m3:0": rec("Q", [{"u": "ing:b"}])}
    held = {"m3_pair_and_age"}
    a = SC.table(items, good, gold, {}, LD, held, set(), 1, 50)
    b = SC.table(items, bad, gold, {}, LD, held, set(), 1, 50)
    assert a["table"]["전체"]["main"]["k"] == 3 and a["table"]["held-out 의도"]["main"]["n"] == 1
    assert a["table"]["학습한 의도"]["main"]["n"] == 2 and a["table"]["heldout_law=True"]["main"]["n"] == 1
    assert b["table"]["held-out 의도"]["main"]["k"] == 0
    r = SC.compare_rows(a, b, 1, 200)["전체"]
    assert r["diff"] == pytest.approx(1 / 3) and r["b"] == 1 and r["c"] == 0
    assert r["adopt_rule"] is False  # p = 1이라 채택 조건 미달


def test_check_inputs() -> None:
    items, _ = items_and_gold()
    full = {x["id"]: rec("Q") for x in items}
    SC.check(items, {"a": full}, {"a": None}, set())
    with pytest.raises(SystemExit, match="누락"):
        SC.check(items, {"a": {"test:m1:0": rec("Q")}}, {"a": None}, set())
    SC.check(items, {"a": {"test:m1:0": rec("Q")}}, {"a": {"T4-M1"}}, set())  # 다룬 유형 안에서만 필수
    with pytest.raises(SystemExit, match="status"):
        SC.check(items, {"a": {**full, "test:m1:0": rec("Q", status="weird")}}, {"a": None}, set())
    with pytest.raises(SystemExit, match="없는 id"):
        SC.check(items, {"a": {**full, "zzz": rec("Q")}}, {"a": None}, set())


def test_run_meta_guard(tmp_path: Path) -> None:
    p = tmp_path / "test.jsonl"
    p.write_text(json.dumps({"id": "a"}) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="옆 파일"):
        S.run_meta(p, "test")
    assert S.run_meta(p, "dev") is None
    S.meta_path(p).write_text(json.dumps({"split": "test", "partial": True}), encoding="utf-8")
    with pytest.raises(SystemExit, match="partial"):
        S.run_meta(p, "test")
    S.meta_path(p).write_text(json.dumps({"split": "dev", "partial": False}), encoding="utf-8")
    with pytest.raises(SystemExit, match="split"):
        S.run_meta(p, "test")


def test_to_cmp_matches_actual_shapes() -> None:
    assert SC.to_cmp(C.T2, ("ing:b", "ing:a", "금기", ("dur:1",))) == \
        SC.to_cmp(C.T2, {"ings": ["ing:a", "ing:b"], "verdict": "금기", "rules": ["dur:1"]})
    assert SC.to_cmp("m1_delegated_articles", ("art:1", "art:2")) == SC.to_cmp("m1_delegated_articles", ["art:2", "art:1"])
    assert SC.to_cmp("t6_delegated_count", 3) == 3.0
