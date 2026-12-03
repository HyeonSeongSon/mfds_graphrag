"""API 답변(OpenAI Batch API, PREREG 4-5 · 4-6, AMENDMENTS 16 (4) 실행 한도): 서브그래프 파일로 답만 만든다. 결과는 `eval/run.py` 답변 기록
형식 + 옆 파일(meta)이라 `eval/score.py --answers`가 그대로 읽는다.

    python scripts/api_answer_batch.py prepare --config configs/run/<api>.yaml --split test --set main --out data/runs/<이름>/test_main.jsonl
    python scripts/api_answer_batch.py submit --out …        # 지금 차례(처음 또는 재시도)의 요청을 올려 배치 하나 생성
    python scripts/api_answer_batch.py status --out …
    python scripts/api_answer_batch.py fetch --out …         # 끝난 배치 결과를 받아 정리. 오류 · 만료 문항이 남으면 다음 submit이 재시도
    python scripts/api_answer_batch.py finish --out …        # 기록 jsonl + meta 쓰기(재시도를 다 썼거나 남은 실패가 없을 때)

- 요청(로컬과 같은 메시지 · 스키마): `mfds.pipeline.answer.messages` · `SCHEMA`, `/v1/chat/completions`, 모델 · 생각 수준 · 최대 출력은 아래 상수
  (temperature는 보내지 않음: 이 모델은 값 0을 받지 않음, 2026-12-03 확인). 처리 기한 24h.
- 문항 줄 고르기 · 상속은 파일 모드 run과 같은 함수(`answer.resolve_entry` · `inherited_record`): `doc_status`가 ok가 아니면 요청하지 않고
  `format_error`(`inherited: true`)를 만든다. refuse 경로의 빈 문서("")는 ok라 요청한다.
- 상태: 200 + 정상 JSON → ok, finish_reason length → truncated, JSON · 스키마 위반 → format_error, 벤더 거절(`message.refusal` 또는
  finish_reason content_filter) → policy_refusal, 그 밖의 오류 응답 · 만료 → 같은 요청으로 다음 배치에서 다시(최대 2회), 그 뒤에도 실패면 error.
- test면 `eval/run.py`의 test 가드(`test_guard`)를 그대로 부른다(config `frozen_amendment` 항목에 해시가 있고 미커밋 0).
- 상태 폴더 `<출력>.batch/`: `state.json`(설정 · 차례별 배치 id · 받은 결과), `requests.jsonl`(전체 요청, sha256 기록), `round<N>.jsonl`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
import prereg  # noqa: E402
import run as R  # noqa: E402
import score as S  # noqa: E402
from mfds.pipeline import answer as A  # noqa: E402

API = "https://api.openai.com/v1"
MODEL = "gpt-6.1-sol"          # 요청 모델 ID(AMENDMENTS 16 (4), GET /v1/models 확인)
EFFORT = "low"                 # 생각 수준(사용자 결정 2026-12-03)
MAX_OUT = 16000                # 최대 출력(생각 포함), PREREG 4-5 333행
WINDOW = "24h"                 # 배치 처리 기한(벤더 기본)
RETRIES = 2                    # 오류 · 만료 문항만 같은 요청으로 새 배치(PREREG 4-5 329행)


def body(prompt: str, question: str, doc: dict) -> dict:
    return {"model": MODEL, "reasoning_effort": EFFORT, "max_completion_tokens": MAX_OUT,
            "messages": A.messages(prompt, question, doc),
            "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": A.SCHEMA}}}


def api_key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("OPENAI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(".env에 OPENAI_API_KEY가 없다")


def call(method: str, path: str, data: bytes | None = None, ctype: str = "application/json",
         timeout: int = 600) -> tuple[int, bytes]:
    req = urllib.request.Request(f"{API}{path}", data=data, method=method,
                                 headers={"Authorization": f"Bearer {api_key()}", "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, TimeoutError) as e:
        return 0, str(e).encode()


# ---------------------------------------------------------------- 응답 → 기록


def parse_result(line: dict) -> tuple[str, dict | None, dict]:
    """배치 결과 · 오류 줄 → (status, 답변, 정보{usage, model, error}). status `retry`는 다시 보낼 실행 오류."""
    resp = line.get("response") or {}
    js = resp.get("body") or {}
    info = {"usage": js.get("usage") or {}, "model": js.get("model"), "error": None}
    if line.get("error") or resp.get("status_code") != 200:
        info["error"] = line.get("error") or {"status_code": resp.get("status_code"), "body": str(js)[:300]}
        return "retry", None, info
    ch = (js.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    if msg.get("refusal") or ch.get("finish_reason") == "content_filter":
        return "policy_refusal", None, info
    if ch.get("finish_reason") == "length":
        return "truncated", None, info
    a = A.parse(msg.get("content") or "")
    return ("ok" if a is not None else "format_error"), a, info


def record(id_: str, inp: str, status: str, ans: dict | None, doc: dict, info: dict, retries: int, key: str) -> dict:
    u = info.get("usage") or {}
    return {"id": id_, "input": inp, "backend": "api", "status": status, "retries": retries, "answer": ans,
            "subgraph": list(doc.get("ids") or []), "doc_status": "ok", "file_key": key, "t_sec": None,
            "response_model": info.get("model"),
            "tokens": {"prompt": u.get("prompt_tokens"), "completion": u.get("completion_tokens"),
                       "reasoning": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                       "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens")},
            **({"error": info["error"]} if status == "error" else {})}


# ---------------------------------------------------------------- 상태 폴더


def state_dir(out: Path) -> Path:
    return out.with_name(out.name + ".batch")


def load_state(out: Path) -> dict:
    p = state_dir(out) / "state.json"
    if not p.exists():
        raise SystemExit(f"{p.as_posix()}가 없다(prepare 먼저)")
    return json.loads(p.read_text(encoding="utf-8"))


def save_state(out: Path, st: dict) -> None:
    (state_dir(out) / "state.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def write_lines(p: Path, rows: list[dict]) -> str:
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode("utf-8")
    p.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- 명령


def prepare(config: Path, split: str, src: str, inp: str, out: Path, evalset: str = "eval/evalset/v1-r1",
            git=R.git_state, guard=R.test_guard) -> dict:
    import yaml
    d = state_dir(out)
    if d.exists() or out.exists():
        raise SystemExit(f"{out.as_posix()} 또는 상태 폴더가 이미 있다(덮어쓰지 않음)")
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    if cfg.get("task") != "answer" or cfg.get("system") != "answer" or cfg.get("backend") != "api":
        raise SystemExit("API 답변 config가 아니다(task answer · system answer · backend api)")
    if not cfg.get("subgraph_files") or cfg.get("query_normalizer"):
        raise SystemExit("API 답변은 파일 모드다(subgraph_files 필요, query_normalizer 없음)")
    head, dirty = git()
    if split == "test":
        guard("answer", config, cfg, dirty)
    ev = Path(evalset) if Path(evalset).is_absolute() else ROOT / evalset
    items, types = R.select(ev, split, "answer", src, inp, None)
    prompt = (ROOT / cfg["answer_prompt_file"]).read_text(encoding="utf-8")
    cache: dict = {}
    reqs, inherited, keys = [], {}, {}
    for x in sorted(items, key=lambda y: y["id"]):
        q = x[R.INPUTS[inp]]
        key, entry = A.resolve_entry(cfg["subgraph_files"], x, q, cache)
        keys[x["id"]] = key
        inh = A.inherited_record(entry, "api")
        if inh is not None:
            inherited[x["id"]] = {"id": x["id"], "input": inp, **inh, "retries": 0, "file_key": key, "t_sec": None}
            continue
        reqs.append({"custom_id": x["id"], "method": "POST", "url": "/v1/chat/completions",
                     "body": body(prompt, q, entry["subgraph_doc"])})
    d.mkdir(parents=True)
    sha = write_lines(d / "requests.jsonl", reqs)
    st = {"config": cfg, "config_path": config.as_posix(), "config_sha256": R.config_sha256(config), "split": split,
          "set": src, "input": inp, "evalset": evalset, "types": sorted(types), "git_commit": head, "git_dirty": dirty,
          "api": {"model": MODEL, "reasoning_effort": EFFORT, "max_completion_tokens": MAX_OUT, "completion_window": WINDOW,
                  "temperature": "지정 안 함(값 0 불허)"},
          "requests_sha256": sha, "n_requests": len(reqs), "inherited": inherited, "keys": keys,
          "prepared": datetime.now(timezone.utc).isoformat(), "rounds": [], "results": {}}
    save_state(out, st)
    return st


def request_lines(out: Path) -> list[dict]:
    return [json.loads(x) for x in (state_dir(out) / "requests.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


def pending(st: dict, out: Path) -> list[str]:
    """다음 차례에 보낼 id: 아직 결과가 없거나 마지막 결과가 retry인 요청(재시도 한도 안)."""
    res = []
    for line in request_lines(out):
        r = st["results"].get(line["custom_id"])
        if r is None or (r["status"] == "retry" and r["attempts"] <= RETRIES):
            res.append(line["custom_id"])
    return res


def submit(out: Path, http=call) -> dict:
    st = load_state(out)
    if st["rounds"] and st["rounds"][-1].get("fetched") is None:
        raise SystemExit("앞 배치를 아직 받지 않았다(fetch 먼저)")
    ids = set(pending(st, out))
    if not ids:
        raise SystemExit("보낼 요청이 없다(finish)")
    n = len(st["rounds"])
    path = state_dir(out) / f"round{n}.jsonl"
    sha = write_lines(path, [x for x in request_lines(out) if x["custom_id"] in ids])
    boundary = uuid.uuid4().hex
    data = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"purpose\"\r\n\r\nbatch\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
            f"Content-Type: application/jsonl\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    code, raw = http("POST", "/files", data, f"multipart/form-data; boundary={boundary}")
    if code != 200:
        raise SystemExit(f"업로드 실패 {code}: {raw[:300]!r}")
    fid = json.loads(raw)["id"]
    code, raw = http("POST", "/batches", json.dumps({"input_file_id": fid, "endpoint": "/v1/chat/completions",
                                                     "completion_window": WINDOW}).encode())
    if code != 200:
        raise SystemExit(f"배치 생성 실패 {code}: {raw[:300]!r}")
    b = json.loads(raw)
    st["rounds"].append({"round": n, "batch_id": b["id"], "input_file_id": fid, "sha256": sha, "n": len(ids),
                         "submitted": datetime.now(timezone.utc).isoformat(), "fetched": None})
    save_state(out, st)
    return st


def fetch(out: Path, http=call) -> dict:
    st = load_state(out)
    if not st["rounds"] or st["rounds"][-1].get("fetched") is not None:
        raise SystemExit("받을 배치가 없다")
    rnd = st["rounds"][-1]
    code, raw = http("GET", f"/batches/{rnd['batch_id']}")
    if code != 200:
        raise SystemExit(f"조회 실패 {code}")
    b = json.loads(raw)
    if b["status"] not in ("completed", "expired", "failed", "cancelled"):
        raise SystemExit(f"아직 {b['status']} {b.get('request_counts')}")
    got: dict[str, dict] = {}
    for key in ("output_file_id", "error_file_id"):
        if b.get(key):
            code, raw = http("GET", f"/files/{b[key]}/content")
            if code != 200:
                raise SystemExit(f"결과 파일 받기 실패 {code}")
            for x in raw.decode("utf-8").splitlines():
                if x.strip():
                    line = json.loads(x)
                    got[line["custom_id"]] = line
    sent = [json.loads(x)["custom_id"] for x in (state_dir(out) / f"round{rnd['round']}.jsonl").read_text(encoding="utf-8").splitlines()]
    for cid in sent:
        line = got.get(cid) or {"custom_id": cid, "error": {"code": f"no_result_{b['status']}"}}   # 만료 · 실패로 결과 없음
        status, ans, info = parse_result(line)
        prev = st["results"].get(cid) or {"attempts": 0}
        st["results"][cid] = {"status": status, "answer": ans, "info": info, "attempts": prev["attempts"] + 1}
    rnd["fetched"] = datetime.now(timezone.utc).isoformat()
    rnd["batch_status"] = b["status"]
    save_state(out, st)
    return st


def finish(out: Path) -> dict:
    st = load_state(out)
    if st["rounds"] and st["rounds"][-1].get("fetched") is None:
        raise SystemExit("앞 배치를 아직 받지 않았다(fetch 먼저)")
    left = pending(st, out)
    if any(cid not in st["results"] for cid in left):
        raise SystemExit(f"아직 한 번도 보내지 않은 요청 {sum(c not in st['results'] for c in left)}개(submit 먼저)")
    if left:
        raise SystemExit(f"재시도할 요청 {len(left)}개가 남았다(submit → fetch 먼저)")
    reqs = {x["custom_id"]: x for x in request_lines(out)}
    cache: dict = {}
    recs = list(st["inherited"].values())
    ev = Path(st["evalset"]) if Path(st["evalset"]).is_absolute() else ROOT / st["evalset"]
    items = {x["id"]: x for x in R.select(ev, st["split"], "answer", st["set"], st["input"], None)[0]}
    models = Counter()
    for cid in reqs:
        r = st["results"][cid]
        status = "error" if r["status"] == "retry" else r["status"]
        x = items[cid]
        _, entry = A.resolve_entry(st["config"]["subgraph_files"], x, x[R.INPUTS[st["input"]]], cache)
        rec = record(cid, st["input"], status, r["answer"], entry["subgraph_doc"], r["info"], r["attempts"] - 1, st["keys"][cid])
        models[str(r["info"].get("model"))] += 1
        recs.append(rec)
    recs.sort(key=lambda y: y["id"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8", newline="\n")
    cfg = st["config"]
    meta = {"config": cfg, "config_path": st["config_path"], "config_sha256": st["config_sha256"], "task": "answer",
            "system": "answer", "backend": "api", "limits": {"timeout_s": None, "max_tokens": MAX_OUT, "retries": RETRIES},
            "split": st["split"], "set": st["set"], "input": st["input"], "types": st["types"], "evalset": st["evalset"],
            "evalset_test_sha256": R.file_sha(ev / "test.jsonl"),
            "prompt_sha256": prereg.sha256(ROOT / cfg["prompt_file"]) if cfg.get("prompt_file") else None,
            "model_file_sha256": None,
            "hash_files": {f: prereg.sha256(ROOT / f) for f in sorted(cfg.get("hash_files") or [])} or None,
            "git_commit": st["git_commit"], "git_dirty": st["git_dirty"], "partial": False, "stopped": False,
            "started": st["prepared"], "redo": [], "api": {**st["api"], "rounds": st["rounds"], "requests_sha256": st["requests_sha256"],
                                                           "response_models": dict(models)},
            "finished": datetime.now(timezone.utc).isoformat(), "n_records": len(recs),
            "status_counts": dict(Counter(r["status"] for r in recs)), "retries_total": sum(r["retries"] for r in recs)}
    R.write_meta(S.meta_path(out), meta)
    return meta


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--config", required=True)
    p.add_argument("--split", required=True, choices=["dev", "test"])
    p.add_argument("--set", dest="src", default="main", choices=list(A.SETS))
    p.add_argument("--input", default="headline", choices=list(A.INPUT_KEYS))
    p.add_argument("--evalset", default="eval/evalset/v1-r1")
    p.add_argument("--out", required=True)
    for c in ("submit", "status", "fetch", "finish"):
        sub.add_parser(c).add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if a.cmd == "prepare":
        st = prepare(Path(a.config), a.split, a.src, a.input, out, a.evalset)
        print(f"# 요청 {st['n_requests']:,} · 상속 {len(st['inherited'])} · requests sha256 {st['requests_sha256'][:12]}")
    elif a.cmd == "submit":
        st = submit(out)
        print(f"# 배치 {len(st['rounds']) - 1}차 제출: {st['rounds'][-1]['n']:,}건")
    elif a.cmd == "status":
        st = load_state(out)
        code, raw = call("GET", f"/batches/{st['rounds'][-1]['batch_id']}")
        b = json.loads(raw) if code == 200 else {}
        print(f"상태 {b.get('status')} {b.get('request_counts')}")
    elif a.cmd == "fetch":
        st = fetch(out)
        print(f"# 받음: {dict(Counter(r['status'] for r in st['results'].values()))}")
    else:
        meta = finish(out)
        print(f"# 기록 {meta['n_records']:,}, 상태 {meta['status_counts']}, 재시도 {meta['retries_total']}, "
              f"응답 모델 {meta['api']['response_models']}")


if __name__ == "__main__":
    main()
