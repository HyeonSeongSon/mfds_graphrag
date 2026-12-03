"""`eval/run.py`가 호출 시점에 import하는 시스템 함수: `fn(item, text, ctx, task) -> dict`.

- 검색(`vector` · `graph` · `hybrid`): `{"ranked": [uid, ...]}`(+ 추가 키).
- `answer`: 답변 파이프라인(P3).
`cfg["query_normalizer"]`가 있으면 같은 `normalize.apply`로 질의를 바꾸고 레코드에 `input_text`를 남긴다(PREREG 4-5). 예외를
`ExecError`로 바꾸는 일은 `run.py`의 `lazy_system`이 한다(여기서는 `run.py`를 import하지 않는다).
"""

from __future__ import annotations

from mfds.pipeline import retrieve
from mfds.pipeline.embed_client import embed_query


RANKED_MAX = 100  # 기록에 남기는 순위 길이(채점은 조문 단위 앞 5개만 본다)


def _input(item: dict, text: str, ctx) -> tuple[str, dict]:
    if ctx.cfg.get("query_normalizer"):
        from mfds.pipeline import normalize
        text = normalize.apply(ctx.cfg, item, text, ctx)
        return text, {"input_text": text}
    return text, {}


def _pipeline(ctx) -> dict:
    return ctx.cache.setdefault("pipeline", retrieve.load_pipeline())


def _index(ctx):
    if "vindex" not in ctx.cache:
        from mfds.pipeline.vector import VectorIndex
        ctx.cache["vindex"] = VectorIndex.load()
    return ctx.cache["vindex"]


def vector_ranked(text: str, ctx, all_kinds: bool = False) -> list[tuple[str, float, str]]:
    p, idx = _pipeline(ctx), _index(ctx)
    q = embed_query(text, prefix=idx.query_prefix, revision=idx.revision,
                    server=ctx.cfg.get("embed_server") or p["embed_server"])
    return idx.top(q, p["vector"]["k"], all_kinds=all_kinds)


def vector(item: dict, text: str, ctx, task: str) -> dict:
    text, extra = _input(item, text, ctx)
    return {"ranked": [u for u, _, _ in vector_ranked(text, ctx)], **extra}


# ---------------------------------------------------------------- 그래프 · 하이브리드


def _graph(ctx):
    if "gdata" not in ctx.cache:
        from mfds.pipeline.graph import GraphData, read_ko_dict
        ctx.cache["gdata"] = GraphData.load(ctx.driver, read_ko_dict())
    return ctx.cache["gdata"]


def _resolver(ctx):
    if "resolver" not in ctx.cache:
        from mfds.refs import LawDict, Resolver
        p = _pipeline(ctx)
        laws = LawDict.from_snapshot(retrieve.ROOT / p["snapshot"])
        arts = {u for u, lab in _graph(ctx).labels.items() if lab == "Article"}
        ctx.cache["resolver"] = Resolver(laws, arts)
    return ctx.cache["resolver"]


def _start_kind(label: str) -> str:
    from mfds.pipeline.graph import CASE_DISP
    return "case_disposition" if label in CASE_DISP else "vector_other"


def graph_ranked(text: str, ctx) -> tuple[list[str], dict]:
    """그래프 검색 순위(근거 종류 uid)와 귀속 정보(`attr`: 앞 5개 조문 단위별 가장 크게 기여한 시작 노드 종류)."""
    p, g = _pipeline(ctx)["graph"], _graph(ctx)
    w = p["weights"]
    starts: list[tuple[str, str, float]] = []
    for u, kind in g.law_article_starts(text, _resolver(ctx)):
        starts.append((u, kind, w[kind]))
    starts += [(u, "ingredient", w["ingredient"]) for u in g.ingredient_starts(text)]
    decay = p.get("vector_rank_decay", 1.0)       # 벡터 시작 노드 가중치 = 코사인 × decay^순위(순위 0부터). 1.0 = 감쇠 없음
    for rank, (u, sc, lab) in enumerate(vector_ranked(text, ctx, all_kinds=True)[:p["vector_starts"]]):
        starts.append((u, _start_kind(lab), max(sc, 0.0) * decay ** rank))
    hits, _ = g.expand(starts, hops=p["hops"], no_expand_labels=frozenset(p["no_expand_labels"]),
                       expand_law_start=p["expand_law_start"], hub_exponent=p.get("hub_exponent", 0.0))
    attr, seen = [], set()
    for u, _s, kind in hits:
        a = retrieve.article_unit(u)
        if a not in seen:
            seen.add(a)
            attr.append({"unit": a, "start": kind})
        if len(attr) == 5:
            break
    return [u for u, _, _ in hits], {"attr": attr, "start_kinds": sorted({k for _, k, _ in starts})}


def graph(item: dict, text: str, ctx, task: str) -> dict:
    text, extra = _input(item, text, ctx)
    ranked, info = graph_ranked(text, ctx)
    return {"ranked": ranked[:RANKED_MAX], **info, **extra}


def hybrid(item: dict, text: str, ctx, task: str) -> dict:
    """벡터 + 그래프 순위를 조문 단위로 바꾼 뒤 RRF(k=60)로 결합. `sources`: 앞 5개 단위가 어느 쪽에서 왔는지."""
    text, extra = _input(item, text, ctx)
    v = retrieve.to_units([u for u, _, _ in vector_ranked(text, ctx)])
    g_ranked, info = graph_ranked(text, ctx)
    g = retrieve.to_units(g_ranked)
    fused = retrieve.rrf([v, g], _pipeline(ctx)["hybrid"]["rrf_k"])
    sources = [{"unit": u, "from": ("both" if u in v and u in g else "vector" if u in v else "graph")} for u in fused[:5]]
    return {"ranked": fused[:RANKED_MAX], "sources": sources, **info, **extra}


# ---------------------------------------------------------------- 답변(PLAN B3)


def _retrieve_fn(ctx):
    """기본 검색 방식: config `retrieval`(D5 "검색 3종 × 4B 답변" 행)이 `pipeline.yaml answer.retrieval`보다 먼저다."""
    kind = ctx.cfg.get("retrieval") or _pipeline(ctx)["answer"]["retrieval"]
    if kind not in ("vector", "graph", "hybrid"):
        raise ValueError(f"retrieval {kind!r}은 vector · graph · hybrid 중 하나여야 한다")
    if kind == "vector":
        return lambda t: [u for u, _, _ in vector_ranked(t, ctx)]
    if kind == "graph":
        return lambda t: graph_ranked(t, ctx)[0]
    p = _pipeline(ctx)
    return lambda t: retrieve.rrf([retrieve.to_units([u for u, _, _ in vector_ranked(t, ctx)]),
                                   retrieve.to_units(graph_ranked(t, ctx)[0])], p["hybrid"]["rrf_k"])


POSITIONS = ("none", "before_route", "after_route")


def effective_position(cfg: dict, pcfg: dict) -> str:
    """정규화 위치: config의 `normalize_position`(비교용 · 보조 raw 행)이 `configs/pipeline.yaml` 값보다 먼저다."""
    return cfg.get("normalize_position", pcfg.get("normalize_position", "none"))


def check_normalization(cfg: dict, pcfg: dict) -> str:
    """`normalize_position`과 `query_normalizer`는 독립 설정이라 어긋날 수 있다(위치가 `none`인데 정규화가 켜져 있으면 조용히
    `before_route`처럼 동작한다). 위치가 `none`이면 `query_normalizer`가 없어야 하고, 아니면 있어야 한다. 어긋나면 `ValueError`
    (`infra` 아님 → 실행이 터져서 고친다). 유효한 위치를 돌려준다."""
    pos = effective_position(cfg, pcfg)
    if pos not in POSITIONS:
        raise ValueError(f"normalize_position {pos!r}은 {POSITIONS} 중 하나여야 한다")
    has = bool(cfg.get("query_normalizer"))
    if (pos == "none") == has:
        raise ValueError(f"normalize_position={pos}인데 query_normalizer가 {'있다' if has else '없다'}"
                         " (none이면 없어야 하고 before_route · after_route이면 있어야 한다)")
    return pos


def _prompt(ctx, key: str) -> str:
    path = ctx.cfg.get(key)
    if not path:
        raise ValueError(f"답변 config에 {key}가 없다")
    return ctx.cache.setdefault(("prompt", path), (retrieve.ROOT / path).read_text(encoding="utf-8"))


def _chunk_pick(ctx, text: str):
    """별표 청크 선택: 검색과 같은 질의 텍스트의 벡터(embed_query 디스크 캐시)로 그 별표의 청크 중 가장 가까운 번호."""
    def pick(uid: str, n_chunks: int) -> int:
        p, idx = _pipeline(ctx), _index(ctx)
        q = embed_query(text, prefix=idx.query_prefix, revision=idx.revision,
                        server=ctx.cfg.get("embed_server") or p["embed_server"])
        for no, _sc in idx.chunk_scores(q, uid):
            if 0 <= no < n_chunks:
                return no
        return 0
    return pick


def answer(item: dict, text: str, ctx, task: str) -> dict:
    """`subgraph_files`가 있으면 파일 모드(정규화 · 경로 분류 · 검색 없음), 없으면 만드는 실행."""
    from mfds.pipeline import answer as A
    if ctx.cfg.get("subgraph_files"):
        if ctx.cfg.get("query_normalizer"):
            raise ValueError("파일 모드(subgraph_files) config에는 query_normalizer를 두지 않는다(정규화는 만드는 실행에서 끝남)")
        return A.run_from_file(item, text, ctx, _prompt(ctx, "answer_prompt_file"))
    pcfg = {**_pipeline(ctx), "normalize_position": check_normalization(ctx.cfg, _pipeline(ctx))}
    prompts = {"route": _prompt(ctx, "prompt_file"), "answer": _prompt(ctx, "answer_prompt_file"),
               "cypher": _prompt(ctx, "cypher_prompt_file")}
    normalized, extra = _input(item, text, ctx)
    rec = A.run(item, text, normalized, ctx, _retrieve_fn(ctx), prompts, pcfg, chunk_pick=_chunk_pick(ctx, normalized))
    return {**rec, **extra}
