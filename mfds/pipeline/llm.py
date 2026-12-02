"""llama-server(OpenAI 호환) 호출: `response_format` JSON 스키마 · `finish_reason` · `timings` 반환. `eval/run.py`의 `chat()`은 그대로 두고
(테스트가 3인자로 monkeypatch함) 파이프라인은 이 모듈을 쓴다."""

from __future__ import annotations


class LLMError(Exception):
    infra = True  # HTTP 오류 응답(run.py `_is_infra`)


def chat(server: str, system: str, user: str, *, schema: dict | None = None, max_tokens: int = 2048,
         timeout: float = 300.0, temperature: float = 0.0) -> dict:
    """한 번 호출. 반환: {content, finish_reason, usage, timings}. `schema`가 있으면 JSON 스키마로 출력을 제한한다."""
    import requests
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": temperature, "max_tokens": max_tokens, "chat_template_kwargs": {"enable_thinking": False}}
    if schema is not None:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "strict": True, "schema": schema}}
    r = requests.post(f"{server.rstrip('/')}/v1/chat/completions", json=body, timeout=timeout)
    if r.status_code != 200:
        raise LLMError(f"HTTP {r.status_code}")
    d = r.json()
    ch = d["choices"][0]
    return {"content": ch["message"].get("content") or "", "finish_reason": ch.get("finish_reason"),
            "usage": d.get("usage") or {}, "timings": d.get("timings") or {}}
