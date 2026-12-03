"""mfds/pipeline: 벡터 검색(근거 종류 필터 · 별표 청크 합침) · 조문 단위 변환 · RRF · 질의 임베딩 캐시. 합성 색인만 쓴다."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mfds.pipeline import embed_client, retrieve  # noqa: E402
from mfds.pipeline.vector import VectorIndex  # noqa: E402


def unit(*v):
    a = np.array(v, dtype=np.float32)
    return a / np.linalg.norm(a)


def make_index():
    rows = [
        ("disp:food:1", "Disposition", unit(1, 0, 0)),       # 가장 가깝지만 근거 종류가 아님
        ("art:1:5", "Article", unit(0.9, 0.1, 0)),
        ("anx:1:1", "Annex", unit(0.8, 0.2, 0)),             # 별표 청크 두 개가 같은 별표 uid
        ("anx:1:1", "Annex", unit(0.85, 0.15, 0)),
        ("par:1:5:2", "Paragraph", unit(0.5, 0.5, 0)),
        ("case:9", "Case", unit(0.95, 0.05, 0)),             # 판례도 제외
        ("dur:pair:a:b", "DurRule", unit(0, 1, 0)),
    ]
    return VectorIndex(np.stack([r[2] for r in rows]), [r[0] for r in rows], [r[1] for r in rows],
                       {"query_prefix": "query: ", "revision": "rev"})


def test_vector_top_filters_evidence_kinds_and_folds_chunks() -> None:
    idx = make_index()
    got = idx.top(unit(1, 0, 0), k=10)
    assert [u for u, _, _ in got] == ["art:1:5", "anx:1:1", "par:1:5:2", "dur:pair:a:b"]  # 처분 · 판례 없음, 별표는 한 번
    assert got[1][1] == pytest.approx(float(unit(0.85, 0.15, 0) @ unit(1, 0, 0)))          # 높은 쪽 청크의 점수
    assert [u for u, _, _ in idx.top(unit(1, 0, 0), k=10, all_kinds=True)][:2] == ["disp:food:1", "case:9"]
    assert [u for u, _, _ in idx.top(unit(1, 0, 0), k=2)] == ["art:1:5", "anx:1:1"]
    assert idx.query_prefix == "query: " and idx.revision == "rev"


def test_chunk_ids_keep_top_and_score_chunks(tmp_path) -> None:
    """`ids`(별표 청크 `uid#순번`)를 읽어도 top() 결과는 같고, chunk_scores가 청크 번호별 점수를 낸다."""
    import json
    base = make_index()
    ids = ["disp:food:1", "art:1:5", "anx:1:1#0", "anx:1:1#1", "par:1:5:2", "case:9", "dur:pair:a:b"]
    with_ids = VectorIndex(base.vectors, base.uids, base.labels, base.meta, ids=ids)
    q = unit(1, 0, 0)
    assert with_ids.top(q, k=10) == base.top(q, k=10)
    got = with_ids.chunk_scores(q, "anx:1:1")
    assert [n for n, _ in got] == [1, 0] and got[0][1] == pytest.approx(float(unit(0.85, 0.15, 0) @ q))
    assert with_ids.chunk_scores(q, "anx:없음") == []
    assert [n for n, _ in base.chunk_scores(q, "anx:1:1")] == [0, 0]  # ids 없는 메타: 청크 번호 0으로 대신
    np.save(tmp_path / "t_index.npy", base.vectors)
    (tmp_path / "t_index.json").write_text(json.dumps({"ids": ids, "uids": base.uids, "labels": base.labels,
                                                       "query_prefix": "query: ", "revision": "rev"}), encoding="utf-8")
    loaded = VectorIndex.load("t", tmp_path)
    assert loaded.ids == ids and "ids" not in loaded.meta and loaded.top(q, k=10) == base.top(q, k=10)
    with pytest.raises(ValueError):
        VectorIndex(base.vectors, base.uids, base.labels, ids=ids[:2])


def test_vector_top_k_larger_than_evidence_rows() -> None:
    idx = make_index()
    assert len(idx.top(unit(0, 1, 0), k=100)) == 4


def test_vector_index_shape_mismatch_rejected() -> None:
    with pytest.raises(ValueError):
        VectorIndex(np.zeros((2, 3), dtype=np.float32), ["a"], ["Article", "Article"])


def test_units_and_rrf() -> None:
    assert retrieve.to_units(["par:1:5:2", "art:1:5", "anx:1:1#3", "anx:1:1", "item:1:5:1:2"]) == ["art:1:5", "anx:1:1"]
    assert retrieve.to_units(["item:1:5:1:2", "par:1:6:1"]) == ["art:1:5", "art:1:6"]
    fused = retrieve.rrf([["a", "b", "c"], ["c", "b", "d"]], k=60)
    assert fused[:2] == ["c", "b"] and set(fused) == {"a", "b", "c", "d"}  # c: 1/63+1/61 > b: 1/62+1/62
    assert retrieve.rrf([["x", "y"], ["y", "x"]]) == ["x", "y"]  # 동점은 앞 목록의 순위
    assert retrieve.rrf([]) == []


def test_embed_query_cache(tmp_path, monkeypatch) -> None:
    calls = []

    rev = {"v": "rev"}

    class R:
        status_code = 200

        def json(self):
            return {"vectors": [[1.0, 0.0]], "revision": rev["v"]}

    import requests
    monkeypatch.setattr(requests, "post", lambda url, json, timeout: calls.append(json) or R())
    v1 = embed_client.embed_query("질의", prefix="query: ", revision="rev", cache=tmp_path)
    v2 = embed_client.embed_query("질의", prefix="query: ", revision="rev", cache=tmp_path)  # 적중: 서버 안 부름
    assert len(calls) == 1 and calls[0]["texts"] == ["query: 질의"] and np.array_equal(v1, v2)
    rev["v"] = "rev2"
    embed_client.embed_query("질의", prefix="query: ", revision="rev2", cache=tmp_path)  # 리비전이 다르면 다른 키
    assert len(calls) == 2
    with pytest.raises(embed_client.EmbedError, match="revision_mismatch"):  # 서버 리비전이 다르면 거부
        embed_client.embed_query("또", prefix="query: ", revision="rev", cache=tmp_path)
    monkeypatch.setattr(requests, "post", lambda url, json, timeout: type("X", (), {"status_code": 500})())
    with pytest.raises(embed_client.EmbedError):
        embed_client.embed_query("다른", prefix="", revision="rev", cache=tmp_path)
