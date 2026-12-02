"""평가 실행 · 기록(PLAN B5 `eval/run.py`). 문항별 결과(jsonl) · 시간 · 토큰을 남기고 이어서 실행할 수 있다.
2주차 D4 저녁 동결 때 채점 코드와 함께 해시를 기록한다. 화면에는 건수 · 상태 · 해시만 출력한다.

    python eval/run.py --config configs/run/<이름>.yaml --split dev --set main --out data/runs/<이름>/dev.jsonl
    python eval/run.py --config configs/run/<이름>.yaml --split dev --set main --input law_masked --out …/dev_law_masked.jsonl
    python eval/run.py --config configs/run/<이름>.yaml --freeze-hashes        # 동결 기록용 해시(설정 · 프롬프트 · 코드)

## 설정(yaml)
`task: retrieval | answer | cypher`, `system`(아래 `SYSTEMS`), `backend: local | api`, `server`(llama-server URL),
`model_file` · `prompt_file`(있으면 sha256 기록), `limits`(없으면 PREREG 4-5 331 ~ 333행 기본값, 적용한 값을 옆 파일에 남김),
`m4_answers`(T4-M4 검색 · 답변 정답 JSON, 없으면 oracle의 M4는 빈 목록), `frozen_amendment`(test 실행 가드, 아래),
`hash_files`(있으면 그 파일들도 동결 해시에 더함, 키 `file:<경로>`), `query_normalizer`(있으면 구어체 질문을
`mfds.pipeline.normalize.apply`로 정규화한 문장을 입력으로 쓰고 기록의 `input_text`에 남김. D3 정규화 훅).

## 문항 고르기
- `--split`은 split만 거른다(거절 파일의 test 150 · dev 20도). `--set`이 원천을 고른다. 거절 문항은 `--set refusal`과
  구어체 `refusal` 묶음에서만 나온다(`--set main`은 거절을 넣지 않음).
  - `main` · 검색: 정답이 있는 유형(T1 · T3 · T7 · T2 양성 · T4), 답변: 전부, cypher: T2 · T4(M4는 `m4_resolved_t2c`) · T6
  - `refusal`: cypher · 답변만
  - `colloquial` 묶음 → task: `t1t3t7` 검색 · 답변, `t2c` cypher · 검색(T2 양성 · T4) · 답변, `refusal` cypher · 답변
- `--input headline | unmasked | law_masked`(`question` / `question_unmasked` / `question_law_masked`)는 `--set main`에서만
  받는다. headline이 아니면 그 칸이 있는 T1 · T3 · T7만 고른다.
- 시스템이 다루는 유형(`SYSTEMS[..].types`, 예: 최빈 조문 T1 · T3 · T7)으로 더 거른다. 옆 파일의 `types`는 이 정의와
  위 규칙에서만 나온다(실제로 돈 문항에서 뽑지 않음). `--ids` · `--limit` 실행은 `partial: true`이고 test 채점이 거부한다.

## 실패 · 이어서 실행
- 실행 오류(서버 오류 · 타임아웃 · 네트워크)는 같은 요청을 최대 `retries`(2)회 다시 보내고, 그래도 실패하면 `error`로
  남긴다(PREREG 4-5 329행). 응답이 최대 출력에 걸리면 `truncated`(모델의 답, 오답).
- 이어서 실행: 출력에 이미 있는 id는 건너뛴다. `error`도 최종 기록이라 다시 돌리지 않는다. 연속 3문항이 `error`면 멈춘다.
- `--redo-errors --redo-reason "<사유>"`: `error` 기록만 다시 돌린다. **PREREG "최대 2회 재시도" 밖이라 쓸지는 사용자가
  정한다**(서버 장애처럼 원인이 확인된 경우만). 이전 기록은 `<출력>.redo-<시각>.jsonl`로 보존하고, 출력은 id마다 마지막
  기록 하나만 남도록 다시 쓴다(채점의 id 중복 중단에 걸리지 않게). 옆 파일 `redo`에 시각 · 수 · 사유를 남긴다.

## test 가드
모델이 없는 확인용 시스템(`NO_MODEL`) 밖의 시스템은 `--split test`를 거부한다. 풀리는 조건: 설정의
`frozen_amendment: N` 항목 본문(AMENDMENTS JSON)에 설정 해시(`frozen_amendment` 줄을 뺀 내용, `config_sha256`) ·
프롬프트 파일 해시 · 실행 · 채점 코드(`CODE_FILES`) 해시가 모두(앞 12자 이상) 들어 있고, 미커밋 변경이 0일 때
(PREREG 386행). `--freeze-hashes`가 같은 함수로 기록할 값을 낸다.

## 기록 형식
- 검색: `{id, input, ranked, t_sec}`(`eval/score.py` 입력)
- 답변: `{id, input, backend, status, retries, answer, subgraph, t_sec, tokens}`
- cypher: `{id, input, backend, status, retries, output, query, params?, exec, t_sec, tokens}`(`eval/score_cypher.py` 입력)
- 옆 파일 `<출력>.meta.json`: 설정 사본 · `config_sha256` · 적용 한도 · 프롬프트 · 모델 파일 sha256 · git 커밋 · 미커밋 수 ·
  평가셋 test.jsonl sha256 · split · set · input · types · partial · redo · 시작 · 끝 · 상태 · 재시도 합계 · 멈춤 여부
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
import cypher_exec as C  # noqa: E402
import prereg  # noqa: E402
import score as S  # noqa: E402

CASE = ("T1", "T3", "T7")
T4 = ("T4-M1", "T4-M2", "T4-M3", "T4-M4")
T2C = ("T2", *T4, "T6")
REFUSAL = "T5"
INPUTS = {"headline": "question", "unmasked": "question_unmasked", "law_masked": "question_law_masked"}
GROUP_TASKS = {"t1t3t7": {"retrieval", "answer"}, "t2c": {"cypher", "retrieval", "answer"}, "refusal": {"cypher", "answer"}}
NO_MODEL = {"oracle", "oracle_literal"}
CODE_FILES = ("eval/run.py", "eval/score.py", "eval/score_cypher.py", "eval/cypher_exec.py", "eval/stats.py")
MAX_CONSEC_ERRORS = 3
DEFAULT_LIMITS = {
    "local": {"timeout_s": 300, "max_tokens": 2048, "retries": 2, "exec_timeout_s": C.TIMEOUT_S, "exec_rows": C.LIMIT},
    "api": {"timeout_s": 600, "max_tokens": 16000, "retries": 2, "exec_timeout_s": C.TIMEOUT_S, "exec_rows": C.LIMIT},
}


class ExecError(Exception):
    """다시 보낼 실행 오류(서버 오류 · 타임아웃 · 네트워크)."""


# ---------------------------------------------------------------- 해시 · 설정


def config_sha256(path: Path) -> str:
    """설정 해시: `frozen_amendment` 줄을 뺀 내용(줄 끝 LF). 그 줄을 적어도 해시가 바뀌지 않게(순환 방지)."""
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    kept = [ln for ln in text.split("\n") if not re.match(r"\s*frozen_amendment\s*:", ln)]
    return hashlib.sha256("\n".join(kept).encode("utf-8")).hexdigest()


def freeze_hashes(cfg_path: Path, cfg: dict) -> dict[str, str]:
    """동결 기록 · 가드 대조에 쓰는 해시(한 함수)."""
    out = {"config": config_sha256(cfg_path)}
    if cfg.get("prompt_file"):
        out["prompt"] = prereg.sha256(ROOT / cfg["prompt_file"])
    for f in CODE_FILES:
        out[f] = prereg.sha256(ROOT / f)
    for f in sorted(cfg.get("hash_files") or []):  # config가 지정한 파일만(글롭 없음, 경로 정렬로 순서 고정)
        out[f"file:{f}"] = prereg.sha256(ROOT / f)
    return out


def git_state() -> tuple[str | None, int | None]:
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        return head, len([ln for ln in dirty.splitlines() if ln.strip()])
    except Exception:  # noqa: BLE001
        return None, None


def test_guard(system: str, cfg_path: Path, cfg: dict, dirty: int | None,
               entries: Callable[[], list[dict]] = prereg.amendments_entries) -> None:
    """test 실행 가드(docstring). 통과하지 못하면 중단."""
    if system in NO_MODEL:
        return
    n = cfg.get("frozen_amendment")
    if n is None:
        raise SystemExit(f"{system}: 동결 기록(frozen_amendment) 없이 test를 돌리지 않는다(사전 등록 보호)")
    entry = next((e for e in entries() if e.get("id") == int(n)), None)
    if entry is None:
        raise SystemExit(f"AMENDMENTS 항목 {n}이 없다")
    body = json.dumps(entry, ensure_ascii=False)
    missing = [k for k, h in freeze_hashes(cfg_path, cfg).items() if h[:12] not in body]
    if missing:
        raise SystemExit(f"AMENDMENTS 항목 {n}에 지금 해시가 없음: {missing} (동결 뒤 바뀌었거나 다른 항목)")
    if dirty:
        raise SystemExit(f"미커밋 변경 {dirty}개: test 실행은 커밋한 상태에서만(PREREG 386행)")


def file_sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


# ---------------------------------------------------------------- 문항


def t2c_items(evalset: Path, split: str) -> list[dict]:
    keep = {e["id"] for e in json.loads((evalset / "m4_resolved_t2c.json").read_text(encoding="utf-8"))[split]}
    return [x for x in S.read_jsonl(evalset / f"{split}.jsonl")
            if x["type"] in T2C and (x["type"] != "T4-M4" or x["id"] in keep)]


def task_types(task: str, src: str) -> set[str]:
    """task · 원천에서 정해지는 유형(데이터가 아니라 규칙에서)."""
    if src == "refusal":
        return {REFUSAL} if task in ("cypher", "answer") else set()
    if task == "retrieval":
        return {*CASE, "T2", *T4}
    if task == "cypher":
        return set(T2C) | ({REFUSAL} if src == "colloquial" else set())
    return {*CASE, *T2C} | ({REFUSAL} if src == "colloquial" else set())


def retrieval_ok(x: dict) -> bool:
    return x["type"] != "T2" or (x.get("meta") or {}).get("polarity") == "pos"


def select(evalset: Path, split: str, task: str, src: str, inp: str, sys_types: set[str] | None) -> tuple[list[dict], set[str]]:
    """(문항, 다룬 유형)."""
    if inp != "headline" and src != "main":
        raise SystemExit("--input은 --set main에서만 쓴다(구어체 · 거절 세트는 질문 칸이 하나)")
    types = task_types(task, src)
    if not types:
        raise SystemExit(f"--set {src}는 task {task}를 받지 않는다")
    if src == "main":
        items = t2c_items(evalset, split) if task == "cypher" else S.read_jsonl(evalset / f"{split}.jsonl")
    elif src == "refusal":
        items = [x for x in S.read_jsonl(evalset / "refusal.jsonl") if x["split"] == split]
    else:
        groups = tuple(g for g, ts in GROUP_TASKS.items() if task in ts)
        items = S.load_colloquial(evalset, split, groups)
        if task == "cypher":
            keep = {e["id"] for e in json.loads((evalset / "m4_resolved_t2c.json").read_text(encoding="utf-8"))[split]}
            items = [x for x in items if x["type"] != "T4-M4" or x["orig_id"] in keep]
    if inp != "headline":
        types &= set(CASE)
    if sys_types is not None:
        types &= sys_types
    items = [x for x in items if x["type"] in types and (task != "retrieval" or retrieval_ok(x))]
    if inp != "headline":
        miss = [x["id"] for x in items if INPUTS[inp] not in x]
        if miss:
            raise SystemExit(f"--input {inp}: 칸이 없는 문항 {len(miss)}개")
    return items, types


def question(item: dict, inp: str) -> str:
    return item[INPUTS[inp]]


# ---------------------------------------------------------------- 시스템


@dataclass
class Ctx:
    cfg: dict
    limits: dict
    evalset: Path
    m4: dict | None = None
    _driver: Any = None
    cache: dict = field(default_factory=dict)

    @property
    def driver(self):
        if self._driver is None:
            from mfds.load import write
            self._driver = write.driver()
            self._driver.verify_connectivity()
        return self._driver

    def close(self) -> None:
        if self._driver is not None:
            self._driver.close()


@dataclass
class System:
    tasks: set[str]
    types: set[str] | None          # None = task · 원천 규칙 그대로
    run: Callable[[dict, str, Ctx, str], dict]


def _templates() -> dict[str, str]:
    return {p.stem: p.read_text(encoding="utf-8") for p in (ROOT / "schema" / "eval_cypher").glob("*.cypher")}


def oracle(item: dict, text: str, ctx: Ctx, task: str) -> dict:
    """정답을 그대로 낸다(도구 끝까지 확인용). cypher는 정답 템플릿 + 슬롯 파라미터, 거절은 NO_QUERY."""
    if task == "cypher":
        if item["type"] == REFUSAL:
            return {"status": "ok", "output": C.NO_QUERY, "query": C.NO_QUERY, "exec": None}
        tpl = ctx.cache.setdefault("tpl", _templates())[item["intent"]]
        params = {k: v["uid"] for k, v in item["slots"].items()}
        return {"status": "ok", "output": tpl, "query": tpl, "params": params,
                "exec": C.execute(ctx.driver, tpl, params, ctx.limits["exec_timeout_s"], ctx.limits["exec_rows"])}
    g = S.gold(item, ctx.m4) if item["type"] != REFUSAL else None
    units = sorted((g.orig if g.status == "all_deleted" else g.cur) if g else [])
    if task == "retrieval":
        return {"ranked": units}
    a = item.get("answer") or {}
    ans = {"answer": "", "citations": units[:S.K], "verdict": a.get("verdict") if item["type"] == "T2" else None,
           "number": a.get("n") if item["type"] == "T6" else None, "refuse": item["type"] == REFUSAL}
    return {"status": "ok", "answer": ans, "subgraph": units[:S.K]}


def _q(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


def oracle_literal(item: dict, text: str, ctx: Ctx, task: str) -> dict:
    """거절 세트: 법령명 · 조 번호를 리터럴로 쓴 빈 결과 쿼리(범위 밖은 NO_QUERY). 채점의 빈 결과 경로 확인용."""
    kind = item["meta"]["kind"] if "kind" in (item.get("meta") or {}) else None
    sl = item["slots"]
    if kind == "other_ministry_law":
        q = f"MATCH (l:Law {{name: '{_q(sl['law_name']['label'])}'}}) RETURN l.uid AS uid"
    elif kind == "missing_article":
        q = (f"MATCH (l:Law {{name: '{_q(sl['law_name']['label'])}'}})-[:HAS_ARTICLE]->"
             f"(a:Article {{number: {int(sl['article_no']['label'])}, branch: 0}}) RETURN a.uid AS uid")
    else:
        return {"status": "ok", "output": C.NO_QUERY, "query": C.NO_QUERY, "exec": None}
    return {"status": "ok", "output": q, "query": q,
            "exec": C.execute(ctx.driver, q, None, ctx.limits["exec_timeout_s"], ctx.limits["exec_rows"])}


MOST_FREQUENT_Q = {
    # 내 해석(2026-11-30): 조문 단위로 올려 서로 다른 문서 수, T3는 구법 제외 · 모든 source, 동률은 uid 순
    "T1": "MATCH (d:Disposition {source: 'food'})-[:BASED_ON]->(x)",
    "T7": "MATCH (d:Disposition {source: 'drug'})-[:BASED_ON]->(x)",
    "T3": "MATCH (d:Case)-[r:REFERENCES]->(x) WHERE coalesce(r.historical, false) = false",
}
MOST_FREQUENT_TAIL = """
OPTIONAL MATCH (up:Article)-[:HAS_PARAGRAPH]->(x)
WITH d, coalesce(up, x) AS a
WHERE a:Article
RETURN a.uid AS uid, count(DISTINCT d) AS n
ORDER BY n DESC, uid ASC
LIMIT 5
"""


def most_frequent(item: dict, text: str, ctx: Ctx, task: str) -> dict:
    """최빈 조문 기준선(PREREG 4-5 300행): 평가용 그래프에서 근거가 가장 많이 된 조문 5개를 고정 순위로."""
    t = item["type"]
    if t not in ctx.cache.setdefault("mf", {}):
        with ctx.driver.session() as s:
            ctx.cache["mf"][t] = [r["uid"] for r in s.run(MOST_FREQUENT_Q[t] + MOST_FREQUENT_TAIL)]
    return {"ranked": list(ctx.cache["mf"][t])}


def chat(ctx: Ctx, system: str, user: str) -> dict:
    """llama-server(OpenAI 호환) 한 번. 서버 오류 · 타임아웃 · 네트워크는 ExecError."""
    import requests
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0, "max_tokens": ctx.limits["max_tokens"],
            "chat_template_kwargs": {"enable_thinking": False}}
    try:
        r = requests.post(f"{ctx.cfg['server'].rstrip('/')}/v1/chat/completions", json=body,
                          timeout=ctx.limits["timeout_s"])
    except requests.RequestException as e:
        raise ExecError(type(e).__name__) from e
    if r.status_code != 200:
        raise ExecError(f"HTTP {r.status_code}")
    return r.json()


INFRA_MODULES = ("requests", "urllib3")
INFRA_NEO4J = ("ServiceUnavailable", "SessionExpired", "TransientError")


def _is_infra(e: BaseException) -> bool:
    """다시 보낼 만한 인프라 예외(서버 · 네트워크 · DB 연결 · 캐시 미스)인가. 코드 버그(KeyError 등) · 파일 없음 · 권한 ·
    Cypher 문법 오류(neo4j.ClientError)는 아니다(`error`는 최종 기록이라 조용히 오답이 되지 않게 터뜨려 고친 뒤 이어서 실행한다).
    `mfds.pipeline`의 예외는 `infra = True` 속성으로 표시한다."""
    if getattr(e, "infra", False) is True or isinstance(e, (ConnectionError, TimeoutError)):
        return True
    mod = type(e).__module__.split(".")[0]
    return mod in INFRA_MODULES or (mod == "neo4j" and type(e).__name__ in INFRA_NEO4J)


def _normalize_input(item: dict, text: str, ctx: Ctx) -> str:
    """`query_normalizer`가 설정에 있으면 정규화한 문장(호출 시점에 import). 인프라 예외만 ExecError로 바꾼다."""
    if not ctx.cfg.get("query_normalizer"):
        return text
    from mfds.pipeline import normalize
    try:
        return normalize.apply(ctx.cfg, item, text, ctx)
    except Exception as e:  # noqa: BLE001
        if _is_infra(e):
            raise ExecError(f"normalize:{type(e).__name__}") from e
        raise


def lazy_system(name: str) -> Callable[[dict, str, Ctx, str], dict]:
    """`mfds.pipeline.systems.<name>`을 호출 시점에 import해 부른다(torch · neo4j 없는 환경에서도 run.py가 import됨).
    인프라 예외만 ExecError(`<시스템>:<예외 이름>`)로 바꾼다(`systems.py`는 `__main__` 이중 클래스 문제로 ExecError를 못 쓴다)."""
    def run(item: dict, text: str, ctx: Ctx, task: str) -> dict:
        from mfds.pipeline import systems
        try:
            return getattr(systems, name)(item, text, ctx, task)
        except Exception as e:  # noqa: BLE001
            if _is_infra(e):
                raise ExecError(f"{name}:{type(e).__name__}") from e
            raise
    return run


def text2cypher(item: dict, text: str, ctx: Ctx, task: str) -> dict:
    """질문 → Cypher 또는 NO_QUERY → 읽기 전용 실행. 프롬프트(스키마 요약 + few-shot)는 D3에 `prompt_file`로 넣는다.
    결과 해석(정규 ID 집합)이 맞으려면 프롬프트에 "속성으로 찾고 `.uid`를 반환하라"가 들어가야 한다(PLAN B4)."""
    prompt = ctx.cache.setdefault("prompt", (ROOT / ctx.cfg["prompt_file"]).read_text(encoding="utf-8"))
    text = _normalize_input(item, text, ctx)
    extra = {"input_text": text} if ctx.cfg.get("query_normalizer") else {}
    res = chat(ctx, prompt, text)
    ch = res["choices"][0]
    usage = res.get("usage") or {}
    tokens = {"prompt": usage.get("prompt_tokens"), "completion": usage.get("completion_tokens")}
    out = ch["message"].get("content") or ""
    if ch.get("finish_reason") == "length":
        return {"status": "truncated", "output": out, "query": None, "exec": None, "tokens": tokens, **extra}
    q = C.parse_output(out)
    ex = None if q == C.NO_QUERY else C.execute(ctx.driver, q, None, ctx.limits["exec_timeout_s"], ctx.limits["exec_rows"])
    return {"status": "ok", "output": out, "query": q, "exec": ex, "tokens": tokens, **extra}


SYSTEMS: dict[str, System] = {
    "oracle": System({"retrieval", "answer", "cypher"}, None, oracle),
    "oracle_literal": System({"cypher"}, {REFUSAL}, oracle_literal),
    "most_frequent": System({"retrieval"}, set(CASE), most_frequent),
    "text2cypher": System({"cypher"}, None, text2cypher),
    # D3: 검색 3종(graph는 귀속 경로 정보 포함) · 답변. 구현은 mfds/pipeline/systems.py(호출 시점에 import)
    "vector": System({"retrieval"}, None, lazy_system("vector")),
    "graph": System({"retrieval"}, None, lazy_system("graph")),
    "hybrid": System({"retrieval"}, None, lazy_system("hybrid")),
    "answer": System({"answer"}, None, lazy_system("answer")),
}


# ---------------------------------------------------------------- 실행


def run_one(item: dict, text: str, sysdef: System, ctx: Ctx, task: str) -> dict:
    """재시도 포함 한 문항. ExecError가 retries번 넘게 나면 status error."""
    t0 = time.perf_counter()
    retries, rec = 0, None
    while True:
        try:
            rec = sysdef.run(item, text, ctx, task)
            break
        except ExecError as e:
            if retries >= ctx.limits["retries"]:
                rec = {"status": "error", "error": str(e)}
                break
            retries += 1
    out = {"id": item["id"], **rec, "t_sec": round(time.perf_counter() - t0, 3)}
    if task != "retrieval":
        out.setdefault("status", "ok")
        out["backend"] = ctx.cfg.get("backend", "local")
        out["retries"] = retries
        if task == "cypher":
            out.setdefault("output", None)
            out.setdefault("query", None)
            out.setdefault("exec", None)
        else:
            out.setdefault("answer", None)
            out.setdefault("subgraph", [])
    return out


def write_meta(path: Path, meta: dict) -> None:
    path.write_text(json.dumps(meta, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--split", choices=["dev", "test"])
    ap.add_argument("--set", dest="src", default="main", choices=["main", "refusal", "colloquial"])
    ap.add_argument("--input", default="headline", choices=sorted(INPUTS))
    ap.add_argument("--evalset", default="eval/evalset/v1-r1")
    ap.add_argument("--out")
    ap.add_argument("--ids", nargs="+")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--redo-errors", action="store_true")
    ap.add_argument("--redo-reason")
    ap.add_argument("--freeze-hashes", action="store_true")
    args = ap.parse_args(argv)
    import yaml
    cfg_path = Path(args.config)
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if args.freeze_hashes:
        for k, v in freeze_hashes(cfg_path, cfg).items():
            print(f"{k}\t{v}")
        return
    if not (args.split and args.out):
        ap.error("--split · --out이 필요하다")
    task, system = cfg["task"], cfg["system"]
    if system not in SYSTEMS or task not in SYSTEMS[system].tasks:
        raise SystemExit(f"시스템 {system}은 task {task}를 하지 않는다")
    if args.redo_errors and not args.redo_reason:
        raise SystemExit("--redo-errors에는 --redo-reason(원인)이 필요하다(PREREG 재시도 규칙 밖, 사용자 결정)")
    sysdef = SYSTEMS[system]
    backend = cfg.get("backend", "local")
    limits = {**DEFAULT_LIMITS[backend], **(cfg.get("limits") or {})}
    head, dirty = git_state()
    if args.split == "test":
        test_guard(system, cfg_path, cfg, dirty)
    ev = ROOT / args.evalset if not Path(args.evalset).is_absolute() else Path(args.evalset)
    items, types = select(ev, args.split, task, args.src, args.input, sysdef.types)
    if args.ids:
        want = set(args.ids)
        items = [x for x in items if x["id"] in want]
    if args.limit is not None:
        items = items[:args.limit]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    mpath = S.meta_path(out)
    old = S.read_jsonl(out) if out.exists() else []
    old_meta = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else None
    csha = config_sha256(cfg_path)
    if old and (old_meta is None or old_meta.get("config_sha256") != csha or old_meta.get("input") != args.input
                or old_meta.get("set") != args.src):
        raise SystemExit(f"{out.name}: 다른 설정 · 입력의 기록이 이미 있다(이어서 실행은 같은 설정만)")
    m4 = json.loads((ROOT / cfg["m4_answers"]).read_text(encoding="utf-8")) if cfg.get("m4_answers") else None
    ctx = Ctx(cfg, limits, ev, m4)
    now = datetime.now(timezone.utc).isoformat()
    meta = old_meta or {"started": now, "redo": []}
    meta.update({
        "config": cfg, "config_path": cfg_path.as_posix(), "config_sha256": csha, "task": task, "system": system,
        "backend": backend, "limits": limits, "split": args.split, "set": args.src, "input": args.input,
        "types": sorted(types), "evalset": args.evalset, "evalset_test_sha256": file_sha(ev / "test.jsonl"),
        "prompt_sha256": prereg.sha256(ROOT / cfg["prompt_file"]) if cfg.get("prompt_file") else None,
        "model_file_sha256": file_sha(ROOT / cfg["model_file"]) if cfg.get("model_file") else None,
        "hash_files": {f: prereg.sha256(ROOT / f) for f in sorted(cfg.get("hash_files") or [])} or None,
        "git_commit": head, "git_dirty": dirty,
        "partial": bool(meta.get("partial") or args.ids or args.limit is not None),
        "stopped": False,
    })
    by_id = {r["id"]: r for r in old}
    if args.redo_errors:
        targets = [x for x in items if by_id.get(x["id"], {}).get("status") == "error"]
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        backup = out.with_name(f"{out.stem}.redo-{stamp}.jsonl")
        backup.write_bytes(out.read_bytes())
        meta["redo"].append({"at": now, "n": len(targets), "reason": args.redo_reason, "backup": backup.name})
    else:
        targets = [x for x in items if x["id"] not in by_id]
    write_meta(mpath, meta)
    print(f"# {system} · {task} · {args.split} · {args.src} · {args.input}: 대상 {len(items):,}, 기존 {len(old):,}, "
          f"이번 {len(targets):,}{' (redo)' if args.redo_errors else ''}")
    consec, new = 0, {}
    try:
        with out.open("a", encoding="utf-8", newline="\n") as f:
            for x in targets:
                rec = run_one(x, question(x, args.input), sysdef, ctx, task)
                rec["input"] = args.input
                if args.redo_errors:
                    new[x["id"]] = rec
                else:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    f.flush()
                consec = consec + 1 if rec.get("status") == "error" else 0
                if consec >= MAX_CONSEC_ERRORS:
                    meta["stopped"] = True
                    break
    finally:
        ctx.close()
    if args.redo_errors:
        recs = [new.get(r["id"], r) for r in old]
        tmp = out.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
        os.replace(tmp, out)
    recs = S.read_jsonl(out)
    meta["finished"] = datetime.now(timezone.utc).isoformat()
    meta["n_records"] = len(recs)
    meta["status_counts"] = dict(Counter(str(r.get("status", "-")) for r in recs))
    meta["retries_total"] = sum(int(r.get("retries") or 0) for r in recs)
    write_meta(mpath, meta)
    print(f"- 기록 {len(recs):,}, 상태 {meta['status_counts']}, 재시도 {meta['retries_total']}, partial {meta['partial']}")
    if meta["stopped"]:
        raise SystemExit(f"연속 {MAX_CONSEC_ERRORS}문항 error로 멈춤(서버 확인). 다시 돌릴지는 사용자가 정한다(--redo-errors)")


if __name__ == "__main__":
    main()
