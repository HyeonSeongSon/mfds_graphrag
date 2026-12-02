"""답변 파이프라인(최소판, 2주차 D3): 경로 분류 → (거절이 아니면) 검색 상위 5개 조문 단위를 인용으로 낸다. 답변 생성 · 서브그래프 본문은 후속(P3).

최소판의 출력은 채점이 되도록 비어 있지 않게 채운다: `citations` = 거절이 아니면 선택한 검색 방식의 상위 5개 조문 단위, 거절이면 빈 목록,
`refuse` = `route == refuse`, `subgraph` = `citations`와 같은 uid(그래서 `n_unsupported`는 항상 0), `verdict` · `number` = None.
`normalize_position`(configs/pipeline.yaml): `none`(정규화 끔) · `before_route`(경로 분류도 정규화 문장을 봄) · `after_route`(경로 분류는 원문, 검색은 정규화 문장).
"""

from __future__ import annotations

from mfds.pipeline import retrieve, route

K = 5


def build(route_info: dict | None, units: list[str]) -> tuple[str, dict]:
    """(status, answer 사전). 경로 분류 형식 오류면 format_error."""
    if route_info is None:
        return "format_error", {}
    refuse = route_info["route"] == "refuse"
    cits = [] if refuse else units[:K]
    return "ok", {"answer": "", "citations": cits, "verdict": None, "number": None, "refuse": refuse}


def run(item: dict, raw: str, normalized: str, ctx, retrieve_fn, prompt: str, pcfg: dict) -> dict:
    """raw: 원문 질의, normalized: 정규화 문장(정규화를 끄면 raw와 같음). retrieve_fn(text) → 순위 uid 목록."""
    pos = pcfg.get("normalize_position", "none")
    route_text = raw if pos == "after_route" else normalized
    r, info = route.classify(ctx.cfg["server"], prompt, route_text)
    ranked = [] if (r and r["route"] == "refuse") else retrieve_fn(normalized)
    status, ans = build(r, retrieve.to_units(ranked))
    return {"status": status, "answer": ans or None, "subgraph": list(ans.get("citations", [])) if ans else [],
            "route": r, "route_output": info["output"], "tokens": {"prompt": info["usage"].get("prompt_tokens"),
                                                                   "completion": info["usage"].get("completion_tokens")}}
