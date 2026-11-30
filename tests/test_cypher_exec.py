"""Text2Cypher 실행 · 결과 해석(eval/cypher_exec.py). Neo4j가 없으면 실행 테스트는 건너뛴다."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT))
import cypher_exec as C  # noqa: E402

M1, M3, M4, T6 = "m1_delegated_articles", "m3_pair_and_age", "m4_citing_articles", "t6_delegated_count"


def test_fences_and_no_query() -> None:
    assert C.strip_fences("```cypher\nMATCH (n) RETURN n\n```") == "MATCH (n) RETURN n"
    assert C.parse_output("  ```\nNO_QUERY\n```  ") == C.NO_QUERY
    assert C.parse_output("NO_QUERY") == C.NO_QUERY
    assert C.parse_output("NO_QUERY: 범위 밖") == "NO_QUERY: 범위 밖"  # 다른 글과 섞이면 쿼리로 본다
    assert C.parse_output("no_query") == "no_query"


def test_forbidden_case_backtick_comment() -> None:
    assert C.forbidden("LOAD CSV FROM 'x' AS r RETURN r")
    assert C.forbidden("load\n  csv from 'x' as r return r")
    assert C.forbidden("CALL `apoc`.`load`.json('x')")
    assert C.forbidden("CALL APOC.help('x')")
    assert not C.forbidden("// LOAD CSV 아님\nMATCH (n) RETURN n")
    assert not C.forbidden("MATCH (n:Article) RETURN n.uid")


def test_set_extract_nodes_maps_lists_and_kind() -> None:
    rows = [{"t": {"uid": "art:1:2", "labels": ["Article"]}, "title": "제목", "n": 3},
            {"t": {"uid": "art:1:3", "labels": ["Article"]}, "m": {"x": ["art:1:2"]}, "law": "law:1"}]
    assert C.extract(M1, rows) == ["art:1:2", "art:1:3"]  # 순서 · 중복 무시, 다른 종류(law:) · 이름 · 번호 무시
    assert C.extract(M1, [{"uid": "admart:9:1"}]) == []  # M1에 고시 조문은 종류 밖
    assert C.extract(M4, [{"uid": "admart:9:1"}, {"uid": "art:1:2"}]) == ["admart:9:1", "art:1:2"]
    assert C.extract(M3, [{"y": "ing:a b", "r": "dur:pair:x"}]) == ["ing:a b"]
    want = ["art:1:3"]
    assert not C.same(M1, C.extract(M1, [{"s": "art:1:2", "t": "art:1:3"}]), want)  # 같은 종류 추가 → 오답
    assert C.same(M1, C.extract(M1, [{"t": "art:1:3"}, {"t": "art:1:3"}]), want)  # DISTINCT 없는 중복 → 정답
    assert C.extract(M1, [{"t.number": 3}]) == []


def test_t6_single_number() -> None:
    assert C.extract(T6, [{"n": 4}]) == 4
    assert C.extract(T6, [{"n": 4, "m": 5}]) is None
    assert C.extract(T6, [{"n": 4}, {"n": 4}]) is None
    assert C.extract(T6, [{"uid": "art:1:2"}]) is None
    assert C.extract(T6, [{"n": True}]) is None  # bool은 숫자가 아님
    assert C.same(T6, 4.0, 4) and not C.same(T6, None, 4)


def test_t2_verdict_rules() -> None:
    gold = C.extract(C.T2, [{"ing_a": "ing:a", "ing_b": "ing:b", "verdict": "금기", "rule_ids": ["dur:pair:1"]}])
    assert gold == {"ings": ["ing:a", "ing:b"], "verdict": "금기", "rules": ["dur:pair:1"]}
    # 판정 칸 없이 규칙만, 성분 순서 바뀜 → 정답
    assert C.same(C.T2, C.extract(C.T2, [{"b": "ing:b", "a": "ing:a", "r": "dur:pair:1"}]), gold)
    # 판정 칸 모순(규칙은 있는데 해당없음) → 오답
    assert not C.same(C.T2, C.extract(C.T2, [{"a": "ing:a", "b": "ing:b", "v": "해당없음", "r": "dur:pair:1"}]), gold)
    # 두 판정이 함께 → 답 없음
    assert C.extract(C.T2, [{"v": "금기"}, {"v": "해당없음"}]) is None
    neg = C.extract(C.T2, [{"ing_a": "ing:a", "ing_b": "ing:c", "verdict": "해당없음", "rule_ids": []}])
    assert C.same(C.T2, C.extract(C.T2, [{"a": "ing:a", "c": "ing:c"}]), neg)
    assert not C.same(C.T2, C.extract(C.T2, []), neg)  # 빈 결과는 음성에서도 오답
    assert not C.same(C.T2, C.extract(C.T2, [{"ing_a": None, "ing_b": "ing:c", "verdict": "해당없음"}]), neg)


def test_jaccard_and_empty() -> None:
    assert C.jaccard(["a", "b"], ["b", "c"]) == pytest.approx(1 / 3)
    assert C.jaccard([], []) == 1.0
    assert C.is_empty([]) and C.is_empty([{"a": None, "b": None}])
    assert not C.is_empty([{"a": None, "b": 0}])


# ---------------------------------------------------------------- 실제 Neo4j(있을 때만)


@pytest.fixture(scope="module")
def driver():
    try:
        from mfds.load import write
        d = write.driver()
        d.verify_connectivity()
    except Exception:  # noqa: BLE001
        pytest.skip("Neo4j 없음")
    yield d
    d.close()


def test_execute_readonly_rollback_limit(driver) -> None:
    n0 = driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"]
    r = C.execute(driver, "CREATE (x:TmpTest {uid: 'tmp:test'}) RETURN x")
    assert r["status"] == "forbidden" and r["rows"] == []
    assert driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"] == n0
    assert C.execute(driver, "MATCH (a RETURN a")["status"] == "syntax_error"
    r = C.execute(driver, "UNWIND range(1, 250) AS i RETURN i")
    assert r["status"] == "ok" and r["n_rows"] == 200 and r["over_limit"]
    r = C.execute(driver, "UNWIND range(1, 200) AS i RETURN i")
    assert r["n_rows"] == 200 and not r["over_limit"]
    assert C.execute(driver, "RETURN $p AS p")["status"] == "runtime_error"
    assert C.execute(driver, "LOAD CSV FROM 'file:///x' AS r RETURN r")["status"] == "forbidden"
