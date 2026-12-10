"""어댑터 B 내부 검증(학습 데이터의 val split, 평가 문장 아님). D1 플랜 899 ~ 903 · 913행, D2 플랜 4절.

mfds-graphrag 환경(neo4j 있음, torch 없음). 생성은 llama-server(기준 Q4 + LoRA GGUF, scripts/serve_llama_lora.ps1)를
HTTP로 부르고, 정답 · 모델 쿼리 실행과 비교는 이 환경에서 한다.

- 생성 설정은 평가 도구와 같다: system = configs/prompts/text2cypher_head.md(read_text 그대로), temperature 0,
  enable_thinking false, 한도는 eval/run.py의 DEFAULT_LIMITS["local"].
- 비교는 cypher_exec.extract의 규칙(정규 ID 집합 · 숫자 하나 · T2 세 값)을 학습 의도로 넓힌 것이다. 200행 초과는
  평가 채점(score_cypher.score_item)과 같이 앞 200행으로 판정하고 건수만 센다.
- 설정 선택에 쓰는 값은 전체 정확 일치 비율 하나다(docs/week3-notes.md 4절).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))

import cypher_exec as C  # noqa: E402
import ft_data as D  # noqa: E402
import run as R  # noqa: E402

HEAD = ROOT / "configs" / "prompts" / "text2cypher_head.md"
DATA = D.OUT / "train_final.jsonl"
BASE = D.OUT / "base_paraphrase.jsonl"
LIMITS = R.DEFAULT_LIMITS["local"]
TRACKED_TAGS = ("a", "b")          # 요약을 eval/에(git 추적). 나머지(smoke · base_only)는 data/ft/(git 밖)
DEFAULT_SERVER = "http://127.0.0.1:8082"

# 의도 → 반환 종류(고정 표, train_intents.yaml의 kind · base 정답 Cypher 반환 형태와 같은지 테스트로 확인)
RETURN_KIND = {
    "t2_pair_contraindication": "t2",
    "t6_dispositions_by_article": "count", "t6_dispositions_by_industry_type": "count",
    "t6_pair_rules_by_ingredient": "count", "t6_delegated_count": "count", "dispositions_count_by_industry": "count",
    "m1_delegated_articles": "list", "m2_case_ref_delegated": "list", "m2_disposition_basis_delegated": "list",
    "article_text": "list", "paragraph_text": "list", "articles_by_title_keyword": "list", "law_decree_and_rule": "list",
    "parent_act_article": "list", "dur_rules_of_ingredient": "list", "age_limit_of_ingredient": "list",
    "pregnancy_grade_of_ingredient": "list", "combination_components": "list", "ingredient_by_alias": "list",
    "annex_of_law": "list", "admin_rules_based_on_article": "list", "cases_referencing_article": "list",
    "dispositions_by_article_list": "list", "articles_cited_by_article": "list",
    "no_query": "none",
}
REASONS = ("match", "wrong_result", "no_answer", "truncated", "false_no_query", "missed_no_query")


def sha(p: Path) -> str:
    return D.file_sha(p)


# ---------------------------------------------------------------- 정규형 · 일치


def _strings(rows):
    return [x for x in C.leaves(rows) if isinstance(x, str)]


def _numbers(rows):
    return [x for x in C.leaves(rows) if isinstance(x, (int, float)) and not isinstance(x, bool)]


def prefixes(intent: str, gold_rows: list[dict]) -> tuple[str, ...]:
    """목록형의 uid 종류. 평가 의도는 cypher_exec.KIND, 학습 의도는 정답 uid의 접두어."""
    if intent in C.KIND:
        return C.KIND[intent]
    return tuple(sorted({u.split(":", 1)[0] + ":" for u in _strings(gold_rows) if ":" in u}))


def norm(intent: str, rows: list[dict], pref: tuple[str, ...] = ()):
    """결과 행 → 정규형. 목록: 정렬한 uid 목록, 집계: 숫자 또는 None, t2: {ings, verdict, rules} 또는 None."""
    k = RETURN_KIND[intent]
    if k == "list":
        return sorted({s for s in _strings(rows) if pref and s.startswith(pref)})
    if k == "count":
        nums = _numbers(rows)
        return nums[0] if len(nums) == 1 else None
    if k == "t2":
        ss = _strings(rows)
        rules = sorted({s for s in ss if s.startswith("dur:")})
        verdicts = {s for s in ss if s in C.VERDICTS}
        if len(verdicts) > 1:
            return None
        verdict = verdicts.pop() if verdicts else ("금기" if rules else "해당없음")
        return {"ings": sorted({s for s in ss if s.startswith("ing:")}), "verdict": verdict, "rules": rules}
    raise ValueError(f"반환 종류 없음: {intent}")


def same(intent: str, got, want) -> bool:
    if got is None or want is None:
        return False
    if RETURN_KIND[intent] == "count":
        return float(got) == float(want)
    return got == want


def check_gold(intent: str, ex: dict, answer: dict, rid: str) -> None:
    """정답 실행 결과가 원문에 적힌 답(base answer)과 같은지. 다르면 그래프가 바뀐 것으로 보고 멈춘다.
    목록: 행 수 = n, 집계: 값 = n, t2: verdict 같고 규칙 uid 수 = n(ft_data.check_answer: n = len(rules))."""
    if ex["status"] != "ok":
        raise SystemExit(f"정답 실행 실패({ex['status']}): {rid}")
    k = RETURN_KIND[intent]
    if k == "list":
        ok = ex["n_rows"] == answer.get("n")
    elif k == "count":
        nums = _numbers(ex["rows"])
        ok = len(nums) == 1 and float(nums[0]) == float(answer.get("n"))
    else:
        got = norm(intent, ex["rows"])
        ok = got is not None and got["verdict"] == answer.get("verdict") and len(got["rules"]) == answer.get("n")
    if not ok:
        raise SystemExit(f"정답이 원문의 답과 다름(그래프 변동?): {rid}")


def judge(intent: str, gold_target: str, gold_rows: list[dict] | None, output: str, finish: str | None,
          model_ex: dict | None) -> dict:
    """한 행 판정. 반환: {reason, query, over_limit}."""
    if finish == "length":
        return {"reason": "truncated", "query": None, "over_limit": False}
    q = C.parse_output(output)
    if gold_target == C.NO_QUERY:
        return {"reason": "match" if q == C.NO_QUERY else "missed_no_query", "query": q, "over_limit": False}
    if q == C.NO_QUERY:
        return {"reason": "false_no_query", "query": q, "over_limit": False}
    if model_ex["status"] != "ok":
        return {"reason": f"exec_{model_ex['status']}", "query": q, "over_limit": False}
    pref = prefixes(intent, gold_rows)
    got, want = norm(intent, model_ex["rows"], pref), norm(intent, gold_rows, pref)
    reason = "no_answer" if got is None else ("match" if same(intent, got, want) else "wrong_result")
    return {"reason": reason, "query": q, "over_limit": bool(model_ex.get("over_limit"))}


# ---------------------------------------------------------------- 서버


def system_prompt() -> str:
    return HEAD.read_text(encoding="utf-8")   # strip 없음(ft_train.system_prompt · eval/run.py와 같은 바이트)


def _get(server: str, path: str):
    import requests
    r = requests.get(server.rstrip("/") + path, timeout=30)
    r.raise_for_status()
    return r.json()


def norm_path(p: str) -> str:
    return os.path.normcase(os.path.abspath(p))


def check_adapters(adapters: list[dict], lora: Path | None) -> dict:
    """/lora-adapters 확인: LoRA면 정확히 하나 · 경로 같음 · scale 1, --no-lora면 0개. 다르면 멈춘다."""
    if lora is None:
        if adapters:
            raise SystemExit(f"--no-lora인데 서버에 어댑터 {len(adapters)}개")
        return {"mode": "base_only", "adapters": 0}
    if len(adapters) != 1:
        raise SystemExit(f"어댑터가 정확히 하나가 아님: {len(adapters)}개")
    a = adapters[0]
    if norm_path(a.get("path", "")) != norm_path(str(lora)):
        raise SystemExit(f"어댑터 경로 다름: 서버 {a.get('path')} · 설정 {lora}")
    if float(a.get("scale", 0)) != 1.0:
        raise SystemExit(f"어댑터 scale이 1이 아님: {a.get('scale')}")
    return {"mode": "lora", "path": a.get("path"), "scale": float(a["scale"])}


def chat(server: str, system: str, user: str) -> dict:
    """평가 도구(eval/run.py chat)와 같은 요청. 서버 오류 · 타임아웃은 재시도 횟수만큼 다시 보낸 뒤 멈춘다."""
    import requests
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0, "max_tokens": LIMITS["max_tokens"], "chat_template_kwargs": {"enable_thinking": False}}
    last = None
    for _ in range(LIMITS["retries"] + 1):
        try:
            r = requests.post(server.rstrip("/") + "/v1/chat/completions", json=body, timeout=LIMITS["timeout_s"])
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            last = type(e).__name__
    raise SystemExit(f"생성 실패({last}) — 받은 행은 남았으니 같은 명령으로 이어서 돌린다")


def graph_hash() -> str:
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "graph_hash.py"), "--evalset",
                          str(ROOT / "eval" / "evalset" / "v1-r1")], capture_output=True, text=True, encoding="utf-8",
                         env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    m = re.search(r"## 결과 해시 ([0-9a-f]+)", out.stdout)
    if not m:
        raise SystemExit("그래프 해시를 잴 수 없음(Neo4j 확인)")
    return m.group(1)


# ---------------------------------------------------------------- 실행


def out_paths(tag: str) -> tuple[Path, Path]:
    rows = D.OUT / f"val_{tag}.jsonl"
    summ = (ROOT / "eval" if tag in TRACKED_TAGS else D.OUT) / f"ft_val_{tag}.json"
    return rows, summ


def load_done(path: Path, hashes: dict) -> dict[str, dict]:
    """이어 돌리기: 기록된 세 해시가 지금 값과 하나라도 다르면 멈춘다."""
    if not path.exists():
        return {}
    done = {}
    for r in D.read_jsonl(path):
        if r.get("hashes") != hashes:
            raise SystemExit(f"{D.show(path)}의 해시(train_final · LoRA · ft_val)가 지금과 다름 — 옛 결과를 섞지 않는다. "
                             "다른 tag를 쓰거나 파일을 치운 뒤 다시 돌린다")
        done[r["id"]] = r
    return done


def summarize(rows: list[dict], meta: dict) -> dict:
    n = len(rows)
    m = sum(r["reason"] == "match" for r in rows)
    by_int, by_src = defaultdict(Counter), defaultdict(Counter)
    for r in rows:
        src = "typo" if r.get("typo") else r["source"]
        for d, k in ((by_int, r["intent"]), (by_src, src)):
            d[k]["n"] += 1
            d[k]["match"] += r["reason"] == "match"
    return {**meta, "n": n, "match": m, "exact_match": round(m / n, 4) if n else None,
            "reasons": dict(sorted(Counter(r["reason"] for r in rows).items())),
            "over_limit": sum(bool(r.get("over_limit")) for r in rows),
            "by_intent": {k: dict(v) for k, v in sorted(by_int.items())},
            "by_source": {k: dict(v) for k, v in sorted(by_src.items())}}


def cmd_run(a) -> None:
    data = Path(a.data) if a.data else DATA
    lora = None if a.no_lora else Path(a.lora).resolve()
    if lora is None and not a.no_lora:
        raise SystemExit("--lora 또는 --no-lora가 필요하다")
    if lora is not None and not lora.exists():
        raise SystemExit(f"LoRA 없음: {lora}")
    if a.no_lora and a.tag in TRACKED_TAGS:
        raise SystemExit("--no-lora 결과는 설정 선택에 쓰지 않으므로 a · b tag를 쓸 수 없다")
    rows_path, summ_path = out_paths(a.tag)
    hashes = {"train_final": sha(data), "lora": sha(lora) if lora else "none", "ft_val": sha(Path(__file__))}
    done = load_done(rows_path, hashes)
    base = {r["id"]: r for r in D.read_jsonl(BASE)}
    val = sorted((r for r in D.read_jsonl(data) if r["split"] == "val"), key=lambda r: r["id"])
    if a.limit:
        val = val[:a.limit]
    adapter = check_adapters(_get(a.server, "/lora-adapters"), lora)
    model_name = (_get(a.server, "/v1/models").get("data") or [{}])[0].get("id")
    system = system_prompt()
    drv = D.F.driver()
    todo = [r for r in val if r["id"] not in done]
    try:
        for i, r in enumerate(todo, 1):
            gold_rows = None
            if r["target"] != C.NO_QUERY:
                gex = C.execute(drv, r["target"], None, LIMITS["exec_timeout_s"], LIMITS["exec_rows"])
                check_gold(r["intent"], gex, base[r["orig_id"]].get("answer") or {}, r["id"])
                gold_rows = gex["rows"]
            res = chat(a.server, system, r["question"])
            ch = res["choices"][0]
            out = ch["message"].get("content") or ""
            q = C.parse_output(out)
            mex = None
            if ch.get("finish_reason") != "length" and q != C.NO_QUERY and r["target"] != C.NO_QUERY:
                mex = C.execute(drv, q, None, LIMITS["exec_timeout_s"], LIMITS["exec_rows"])
            j = judge(r["intent"], r["target"], gold_rows, out, ch.get("finish_reason"), mex)
            usage = res.get("usage") or {}
            D.append_jsonl(rows_path, [{"id": r["id"], "intent": r["intent"], "source": r["source"],
                                        "typo": bool(r.get("typo")), "reason": j["reason"], "over_limit": j["over_limit"],
                                        "tokens": {"prompt": usage.get("prompt_tokens"),
                                                   "completion": usage.get("completion_tokens")},
                                        "output": out, "hashes": hashes}])
            if i % 50 == 0:
                print(f"  {i}/{len(todo)}")
    finally:
        drv.close()
    got = load_done(rows_path, hashes)
    rows = [got[r["id"]] for r in val if r["id"] in got]
    meta = {"tag": a.tag, "adapter": adapter, "lora": D.show(lora) if lora else None, "hashes": hashes,
            "data": D.show(data), "server_model": model_name, "graph_hash": graph_hash(),
            "limits": {k: LIMITS[k] for k in ("timeout_s", "max_tokens", "retries")}, "limit": a.limit}
    s = summarize(rows, meta)
    summ_path.parent.mkdir(parents=True, exist_ok=True)
    summ_path.write_text(json.dumps(s, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"내부 검증 {a.tag}: 정확 일치 {s['match']}/{s['n']} = {s['exact_match']} · 이유 {s['reasons']} · "
          f"200행 초과 {s['over_limit']} → {D.show(summ_path)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--tag", required=True, help="a · b(설정 선택용, 요약을 eval/에) 또는 smoke · base_only(도구 시험)")
    p.add_argument("--lora", help="서버가 올린 LoRA GGUF(예: models/ft/adapter_b_a/lora-f16.gguf)")
    p.add_argument("--no-lora", action="store_true", help="기준 Q4만(도구 시험, 설정 선택에 쓰지 않음)")
    p.add_argument("--server", default=DEFAULT_SERVER)
    p.add_argument("--data", help="기본 data/ft/train_final.jsonl")
    p.add_argument("--limit", type=int)
    a = ap.parse_args()
    {"run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
