"""scripts/system_row.py: 기록된 파이프라인 검색 순위 · 재구성 대조(AMENDMENTS 21)."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import system_row as S  # noqa: E402

L = "001805"


def ans(route: str | None, uids: list[str] | None = None) -> dict:
    return {"id": "x", "route": ({"route": route} if route else None), "cypher": ({"uids": uids} if uids is not None else None)}


def test_search_route_uses_default_ranking_units() -> None:
    ranked = [f"par:{L}:44:2", f"art:{L}:44", f"par:{L}:75:1", f"art:{L}:36", f"art:{L}:37", f"art:{L}:38", f"art:{L}:39"]
    units, r = S.system_units(ans("search"), ranked)
    assert r == "search" and units == [f"art:{L}:44", f"art:{L}:75", f"art:{L}:36", f"art:{L}:37", f"art:{L}:38"]


def test_cypher_route_puts_cypher_uids_first() -> None:
    units, r = S.system_units(ans("cypher", [f"par:{L}:2:1", f"art:{L}:44"]), [f"art:{L}:44", f"art:{L}:75"])
    assert r == "cypher" and units == [f"art:{L}:2", f"art:{L}:44", f"art:{L}:75"]


def test_cypher_route_without_result_falls_back_to_ranking() -> None:
    units, _ = S.system_units(ans("cypher", []), [f"art:{L}:44"])
    assert units == [f"art:{L}:44"]


def test_refuse_and_format_error_give_empty_list() -> None:
    assert S.system_units(ans("refuse"), [f"art:{L}:44"]) == ([], "refuse")
    assert S.system_units(ans(None), [f"art:{L}:44"]) == ([], "format_error")


def test_missing_answer_record_is_an_error() -> None:
    with pytest.raises(ValueError):
        S.build([], [{"id": "y", "ranked": []}])


def test_build_uses_recorded_units_and_checks_rebuild() -> None:
    a = {**ans("search"), "subgraph_doc": {"units": [f"art:{L}:44"]}}
    out, routes = S.build([a], [{"id": "x", "ranked": [f"par:{L}:44:1"]}])
    assert out[0]["ranked"] == [f"art:{L}:44"] and routes == {"search": 1}
    fe = {**ans(None), "subgraph_doc": None}   # 경로 분류 형식 오류: 문서 없음
    assert S.build([fe], [{"id": "x", "ranked": [f"art:{L}:44"]}])[0][0]["ranked"] == []


def test_build_stops_when_recorded_units_differ_from_rebuild() -> None:
    a = {**ans("search"), "subgraph_doc": {"units": [f"art:{L}:75"]}}
    with pytest.raises(ValueError):
        S.build([a], [{"id": "x", "ranked": [f"art:{L}:44"]}])
    with pytest.raises(ValueError):   # subgraph_doc 칸 자체가 없는 기록(파일 읽기 실행)은 쓰지 않는다
        S.build([ans("search")], [{"id": "x", "ranked": [f"art:{L}:44"]}])
