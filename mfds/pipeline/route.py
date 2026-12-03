"""경로 분류: 질문 → `{route: cypher | search | refuse, intent}`. 4B(thinking 끔) + JSON 스키마. 형식이 틀리면 `None`(status format_error)."""

from __future__ import annotations

import json

from mfds.pipeline import llm

ROUTES = ("cypher", "search", "refuse")
SCHEMA = {"type": "object", "properties": {"route": {"type": "string", "enum": list(ROUTES)}, "intent": {"type": "string"}},
          "required": ["route", "intent"], "additionalProperties": False}


def parse(text: str) -> dict | None:
    """모델 출력 → {route, intent} 또는 None(JSON 아님 · 모르는 경로)."""
    try:
        d = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict) or d.get("route") not in ROUTES:
        return None
    return {"route": d["route"], "intent": str(d.get("intent") or "none")}


def classify(server: str, prompt: str, question: str, max_tokens: int = 128,
             timeout: float = 300.0) -> tuple[dict | None, dict]:
    """(경로 또는 None, 호출 정보{usage, timings, finish_reason, output}). 출력 상한 128은 12-02 위치 비교 결정 때의 값이다.
    timeout은 호출 쪽이 `ctx.limits["timeout_s"]`를 넘긴다(기본 300 = 이전 동작)."""
    res = llm.chat(server, prompt, question, schema=SCHEMA, max_tokens=max_tokens, timeout=timeout)
    return parse(res["content"]), {"usage": res["usage"], "timings": res["timings"],
                                   "finish_reason": res["finish_reason"], "output": res["content"]}
