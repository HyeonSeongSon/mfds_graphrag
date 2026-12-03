"""답변 파이프라인(PLAN B3 · B2 질의 경로): 경로 분류 → (cypher면 Text2Cypher 결과를 앞에) 검색 → 서브그래프 → 답변 JSON.

- 만드는 실행(4B): `run()`. 경로 분류는 `normalize_position`에 따라 원문 또는 정규화 문장을 보고, 검색 · Text2Cypher는 정규화 문장
  (정규화를 끄면 원문)을, 답변 프롬프트는 **원래 질문**(구어체면 구어체, PREREG 4-5 344행)을 쓴다.
  - `refuse`: 검색 없이 빈 서브그래프(`text` "")로 답변 모델을 부른다(거절도 모델의 답).
  - `search`: 기본 검색(`pipeline.yaml answer.retrieval`, config `retrieval`이 덮어씀) 상위 5 조문 단위.
  - `cypher`: D4에 동결한 Text2Cypher 프롬프트로 쿼리 → 읽기 전용 실행 → 결과 해석(`cypher_exec.extract`, 의도 이름이 다르면
    같은 규칙의 일반 해석) → 근거 종류 uid를 조문 단위로 맨 앞에 두고 기본 검색으로 채운다. 숫자 · 판정은 ID 없는
    `(질의 결과)` 줄. 쿼리 없음 · 실행 오류 · 잘림 · 빈 결과면 search와 같다.
  - 경로 분류 출력이 형식 오류면 서브그래프를 만들지 않는다(`doc_status: route_format_error`, status `format_error`).
- 파일 모드(8B · 양자화 · API): `run_from_file()`. 서브그래프 파일의 문서로 답만 만든다. `doc_status`가 ok가 아니면 모델을 부르지
  않고 `format_error`를 물려받는다(`inherited: true`). 4B 답변 단계의 실패(`answer_status_4b`)는 물려받지 않는다.
- 메시지는 두 모드 모두 `messages()` 한 함수로 만든다(같은 입력 보장, API 배치도 이 함수를 쓴다).
- 한도: 답변 · Text2Cypher 호출은 `ctx.limits`의 `max_tokens` · `timeout_s`, 경로 분류는 출력 128 · `timeout_s`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from mfds.pipeline import llm, retrieve, route
from mfds.pipeline import subgraph as SG

ROOT = Path(__file__).resolve().parents[2]
K = 5
VERDICTS = ("금기", "해당없음")   # eval/cypher_exec.py VERDICTS, 평가셋 answer.verdict 값과 같다
SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
        "verdict": {"type": ["string", "null"], "enum": [*VERDICTS, None]},
        "number": {"type": ["integer", "null"]},
        "refuse": {"type": "boolean"},
    },
    "required": ["answer", "citations", "verdict", "number", "refuse"],
    "additionalProperties": False,
}   # 2026-12-03 OpenAI strict(gpt-6.1-sol) · llama.cpp json_schema 둘 다 통과 확인
EVIDENCE_PREFIX = ("art:", "par:", "item:", "anx:", "admart:", "dur:")
SETS = ("main", "refusal", "colloquial")
INPUT_KEYS = ("headline", "unmasked", "law_masked")


def _cx():
    if str(ROOT / "eval") not in sys.path:
        sys.path.insert(0, str(ROOT / "eval"))
    import cypher_exec
    return cypher_exec


# ---------------------------------------------------------------- 답변 생성


def user_text(question: str, doc: dict) -> str:
    return f"질문: {question}\n\n근거:\n{doc.get('text') or ''}"


def messages(prompt: str, question: str, doc: dict) -> list[dict]:
    """답변 요청 메시지(로컬 · API 공통)."""
    return [{"role": "system", "content": prompt}, {"role": "user", "content": user_text(question, doc)}]


def parse(content: str) -> dict | None:
    """모델 출력 → 답변 사전 또는 None(JSON 아님 · 스키마 위반 = 형식 오류)."""
    try:
        d = json.loads(content)
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict) or set(d) != set(SCHEMA["required"]):
        return None
    if not isinstance(d["answer"], str) or not isinstance(d["refuse"], bool):
        return None
    if not isinstance(d["citations"], list) or not all(isinstance(c, str) for c in d["citations"]):
        return None
    if d["verdict"] is not None and d["verdict"] not in VERDICTS:
        return None
    n = d["number"]
    if n is not None and (isinstance(n, bool) or not isinstance(n, int)):
        return None
    return {k: d[k] for k in SCHEMA["required"]}


def generate(server: str, prompt: str, question: str, doc: dict, limits: dict) -> tuple[str, dict | None, dict]:
    """(status ok | truncated | format_error, 답변 또는 None, 호출 정보). HTTP 오류는 llm.LLMError(infra)."""
    m = messages(prompt, question, doc)
    res = llm.chat(server, m[0]["content"], m[1]["content"], schema=SCHEMA, max_tokens=limits["max_tokens"],
                   timeout=limits["timeout_s"])
    info = {"usage": res["usage"], "timings": res["timings"], "finish_reason": res["finish_reason"], "output": res["content"]}
    if res["finish_reason"] == "length":
        return "truncated", None, info
    a = parse(res["content"])
    return ("ok" if a is not None else "format_error"), a, info


def _tokens(info: dict | None) -> dict | None:
    if not info:
        return None
    u = info.get("usage") or {}
    return {"prompt": u.get("prompt_tokens"), "completion": u.get("completion_tokens")}


# ---------------------------------------------------------------- cypher 경로


def known_intent(intent: str | None) -> bool:
    C = _cx()
    return bool(intent) and (intent in C.KIND or intent.startswith("t6_") or intent == C.T2)


def interpret(intent: str | None, rows: list[dict]) -> dict:
    """Text2Cypher 결과 행 → {parse, uids(근거 종류만, 순서 유지), number, verdict}.
    의도 이름이 `extract`가 받는 것이면 `cypher_exec.extract`(AMENDMENTS의 결과 해석 결정)를, 아니면 같은 규칙을 일반화한다:
    근거 종류 접두 문자열, 숫자가 정확히 1개일 때만 숫자, 판정 문자열이 정확히 1개일 때만 판정."""
    C = _cx()
    out = {"parse": "generic", "uids": [], "number": None, "verdict": None}
    if known_intent(intent):
        out["parse"] = "extract"
        v = C.extract(intent, rows)
        if intent in C.KIND:
            out["uids"] = [u for u in (v or []) if u.startswith(EVIDENCE_PREFIX)]
        elif intent.startswith("t6_"):
            out["number"] = v
        elif v is not None:   # T2
            out["uids"] = [u for u in v["rules"] if u.startswith(EVIDENCE_PREFIX)]
            out["verdict"] = v["verdict"]
    else:
        leaves = list(C.leaves(rows))
        seen: list[str] = []
        for s in leaves:
            if isinstance(s, str) and s.startswith(EVIDENCE_PREFIX) and s not in seen:
                seen.append(s)
        out["uids"] = seen
        nums = [x for x in leaves if isinstance(x, (int, float)) and not isinstance(x, bool)]
        out["number"] = nums[0] if len(nums) == 1 else None
        vs = {x for x in leaves if isinstance(x, str) and x in VERDICTS}
        out["verdict"] = vs.pop() if len(vs) == 1 else None
    if isinstance(out["number"], float) and out["number"].is_integer():
        out["number"] = int(out["number"])
    return out


def extra_lines(info: dict | None) -> list[str]:
    if not info:
        return []
    out = []
    if info.get("number") is not None:
        out.append(f"(질의 결과) 개수: {info['number']}")
    if info.get("verdict") is not None:
        out.append(f"(질의 결과) 판정: {info['verdict']}")
    return out


def cypher_front(ctx, prompt: str, question: str, intent: str | None) -> dict:
    """Text2Cypher 한 번(D4 동결 Text2Cypher와 같은 요청: 스키마 없음 · temperature 0 · thinking 끔 · ctx.limits) → 해석.
    반환: {query, status, parse, uids, number, verdict, tokens}. 쓸 수 있는 결과가 없으면 uids 빈 목록 · 숫자 · 판정 None."""
    C = _cx()
    res = llm.chat(ctx.cfg["server"], prompt, question, max_tokens=ctx.limits["max_tokens"], timeout=ctx.limits["timeout_s"])
    out = {"query": None, "status": None, "parse": None, "uids": [], "number": None, "verdict": None, "tokens": _tokens(res)}
    if res["finish_reason"] == "length":
        out["status"] = "truncated"
        return out
    q = C.parse_output(res["content"])
    out["query"] = q
    if q == C.NO_QUERY:
        out["status"] = "no_query"
        return out
    ex = C.execute(ctx.driver, q, None, ctx.limits["exec_timeout_s"], ctx.limits["exec_rows"])
    out["status"] = ex["status"]
    if ex["status"] != "ok" or C.is_empty(ex["rows"]):
        out["status"] = ex["status"] if ex["status"] != "ok" else "empty"
        return out
    out.update(interpret(intent, ex["rows"]))
    out["n_rows"] = ex["n_rows"]
    return out


def merge(front: list[str], ranked_units: list[str], k: int = K) -> list[str]:
    out: list[str] = []
    for u in [*retrieve.to_units(front), *ranked_units]:
        if u not in out:
            out.append(u)
    return out[:k]


# ---------------------------------------------------------------- 만드는 실행


def run(item: dict, raw: str, normalized: str, ctx, retrieve_fn, prompts: dict, pcfg: dict, chunk_pick=None,
        build=SG.build) -> dict:
    """raw: 원래 질문, normalized: 정규화 문장(정규화를 끄면 raw). prompts: {route, answer, cypher}. retrieve_fn(text) → 순위 uid."""
    pos = pcfg.get("normalize_position", "none")
    route_text = raw if pos == "after_route" else normalized
    r, rinfo = route.classify(ctx.cfg["server"], prompts["route"], route_text, timeout=ctx.limits["timeout_s"])
    base = {"route": r, "route_output": rinfo["output"]}
    if r is None:
        return {**base, "status": "format_error", "stage": "route", "answer": None, "subgraph": [],
                "subgraph_doc": None, "doc_status": "route_format_error", "tokens": {"route": _tokens(rinfo)}}
    cy = None
    if r["route"] == "refuse":
        doc = SG.empty()
    else:
        if r["route"] == "cypher":
            cy = cypher_front(ctx, prompts["cypher"], normalized, r.get("intent"))
        units = merge(cy["uids"] if cy else [], retrieve.to_units(retrieve_fn(normalized)))
        doc = build(ctx.driver, units, pcfg, chunk_pick, extra_lines(cy))
    status, ans, ainfo = generate(ctx.cfg["server"], prompts["answer"], raw, doc, ctx.limits)
    return {**base, "status": status, "stage": "answer", "answer": ans, "output": ainfo["output"] if ans is None else None,
            "subgraph": list(doc["ids"]), "subgraph_doc": doc, "doc_status": "ok",
            "cypher": ({k: v for k, v in cy.items() if k != "tokens"} if cy else None),
            "tokens": {"route": _tokens(rinfo), "cypher": (cy or {}).get("tokens"), "answer": _tokens(ainfo),
                       "prompt": (ainfo["usage"] or {}).get("prompt_tokens"),
                       "completion": (ainfo["usage"] or {}).get("completion_tokens")},
            "timings": ainfo["timings"]}


# ---------------------------------------------------------------- 서브그래프 파일(파일 모드 · API 배치 공용)


def item_set(item: dict) -> str:
    """문항의 원천: 구어체(`orig_id` 있음) · 거절(id 둘째 칸 `refusal`) · 주 평가."""
    if item.get("orig_id"):
        return "colloquial"
    parts = str(item.get("id", "")).split(":")
    return "refusal" if len(parts) > 1 and parts[1] == "refusal" else "main"


def file_key(split: str, src: str, inp: str = "headline") -> str:
    return f"{split}_{src}" if inp == "headline" else f"{split}_{src}_{inp}"


def load_subgraph_file(path: str | Path) -> dict[str, dict]:
    p = Path(path)
    p = p if p.is_absolute() else ROOT / p
    out: dict[str, dict] = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            if e["id"] in out:
                raise ValueError(f"{p.name}: id 중복 {e['id']}")
            out[e["id"]] = e
    return out


def check_entry(entry: dict | None, item: dict, question: str, src: str, key: str) -> None:
    """파일 줄이 이 실행의 문항과 맞는지. 어긋나면 ValueError(infra 아님: 실행이 터져서 고친다)."""
    if entry is None:
        raise ValueError(f"서브그래프 파일 {key}에 {item['id']}가 없다")
    if entry.get("set") != src:
        raise ValueError(f"{item['id']}: 파일 set {entry.get('set')} ≠ 실행 {src}")
    if entry.get("question") != question:
        raise ValueError(f"{item['id']}: 파일 question이 이 실행의 질문과 다르다({key})")
    if entry.get("doc_status") not in ("ok", "route_format_error"):
        raise ValueError(f"{item['id']}: 모르는 doc_status {entry.get('doc_status')}")
    if entry["doc_status"] == "ok" and entry.get("subgraph_doc") is None:
        raise ValueError(f"{item['id']}: doc_status ok인데 subgraph_doc이 없다")


def inherited_record(entry: dict, backend: str) -> dict | None:
    """문서가 없는 줄(경로 분류 형식 오류)은 모델을 부르지 않고 형식 오류를 물려받는다. 문서가 있으면 None."""
    if entry["doc_status"] == "ok":
        return None
    return {"status": "format_error", "inherited": True, "backend": backend, "answer": None, "subgraph": [],
            "doc_status": entry["doc_status"]}


def resolve_entry(files: dict, item: dict, question: str, cache: dict) -> tuple[str, dict]:
    """config `subgraph_files`(키 `<split>_<set>[_<input>]` → 경로)에서 이 문항의 줄을 고른다. 입력 종류는 run.py가 넘긴 질문과
    파일 question이 같은 키로 정한다(headline → unmasked → law_masked 순)."""
    split, src = item["split"], item_set(item)
    keys = [file_key(split, src, i) for i in INPUT_KEYS if file_key(split, src, i) in files]
    if not keys:
        raise ValueError(f"subgraph_files에 {file_key(split, src)} 키가 없다")
    last = None
    for key in keys:
        ck = ("subgraph_file", files[key])
        if ck not in cache:
            cache[ck] = load_subgraph_file(files[key])
        entry = cache[ck].get(item["id"])
        try:
            check_entry(entry, item, question, src, key)
            return key, entry
        except ValueError as e:
            last = e
    raise last


def run_from_file(item: dict, question: str, ctx, prompt: str) -> dict:
    key, entry = resolve_entry(ctx.cfg["subgraph_files"], item, question, ctx.cache)
    backend = ctx.cfg.get("backend", "local")
    inh = inherited_record(entry, backend)
    if inh is not None:
        return {**inh, "file_key": key}
    doc = entry["subgraph_doc"]
    status, ans, ainfo = generate(ctx.cfg["server"], prompt, question, doc, ctx.limits)
    return {"status": status, "answer": ans, "output": ainfo["output"] if ans is None else None,
            "subgraph": list(doc["ids"]), "doc_status": "ok", "file_key": key,
            "tokens": {"answer": _tokens(ainfo), "prompt": (ainfo["usage"] or {}).get("prompt_tokens"),
                       "completion": (ainfo["usage"] or {}).get("completion_tokens")},
            "timings": ainfo["timings"]}
