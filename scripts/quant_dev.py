"""양자화 dev 선별(3주차 D4 밤, PREREG 4-5 양자화 운영점 355 ~ 366행): 워밍업 · VRAM/공유 메모리 기록 · 요약 · 선별.

- 후보 고정 순서 Q5 → Q4 → imatrix Q4 → Q3, Q8은 기준점(후보 아님).
- 자격(둘 다): 로그상 전 층 GPU 적재, 어댑터 공유 메모리 증가량(측정 구간 최대 − 첫 기동 전 5초 기준값) ≤ ADAPTER_SHARED_TOL_MIB.
  RTX 2060은 6,144MiB라 nvidia-smi memory.used로는 넘침을 못 잡는다(시스템 메모리 대체가 켜져 있으면 공유 메모리로 넘어감).
- 다른 앱 때문에 어댑터만 늘고 llama-server 프로세스 공유 메모리는 평소값(PROC_SHARED_NORMAL_MIB + PROC_MARGIN_MIB 이하)이면
  remeasure. 재측정은 remeasure/ 경로에서 자격 · 속도 · VRAM만 다시 읽고, 품질 점수는 첫 실행(또는 rerun/) 것으로 고정한다.
  재측정에서도 같으면 pending(보류): 선별 결과를 내지 않고, 사용자가 메모리 기록만 보고 정한 --eligibility-override로 확정한다.
- 선별: 자격이 있고 두 주 지표(답변 cite_hit 전체 · Text2Cypher 주 지표 전체) 각각에서 (후보 − Q8) 점 추정 ≥ −5%p인 후보 중
  고정 순서 뒤쪽부터 최대 2개. 대체 구성 = 자격이 있는 후보 중 고정 순서의 첫 후보.
- 속도(4-5 366행): Σ(predicted_n − 1) ÷ Σpredicted_ms, Σprompt_n ÷ Σprompt_ms, Σcache_n. 워밍업은 기록 밖이라 빠진다.

경로(구성 q마다): data/runs/quant/<q>/{answer_dev.jsonl, t2c_dev.jsonl, vram.csv, server.log, summary.json}
  중단 뒤 다시 돌림: <q>/rerun/(품질 · 속도 모두 이것 기준), 재측정: <q>/remeasure/(자격 · 속도 · VRAM만).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs" / "quant"
SELECTION = ROOT / "eval" / "quant_dev_selection.json"

REF = "q8"
ORDER = ["q5", "q4", "iq4", "q3"]                 # PREREG 356행 고정 순서(앞 → 뒤)
DIFF_MIN = -0.05                                  # PREREG 357행 dev 선별 −5%p
MAX_PICK = 2
BASELINE_S = 5.0
ADAPTER_SHARED_TOL_MIB = 177.0                    # 12-11 낮 시험: 넘침 없는 기준 Q4의 어댑터 증가 112.6MiB → 올림 113 + 64(notes 5절)
PROC_SHARED_NORMAL_MIB = 110.0                    # 12-11 낮 시험: 넘침 없는 기준 Q4 · Q8(-ngl 99)의 llama-server 공유 메모리 최대 110.0MiB(notes 5절)
PROC_MARGIN_MIB = 16.0
EPS = 1e-9
WARMUP_TEXT = "다음 문장을 한 줄로 다시 써 주세요: 오늘 회의는 오후 세 시에 시작합니다."   # 평가 밖 고정 문장

PS_LOOP = r"""
$ErrorActionPreference = 'SilentlyContinue'
$paths = @('\GPU Adapter Memory(*)\Shared Usage', '\GPU Adapter Memory(*)\Dedicated Usage', '\GPU Process Memory(*)\Shared Usage')
$out = $env:QUANT_VRAM_OUT   # -Command 뒤 인자는 $args로 오지 않으므로 환경 변수로 받는다
while ($true) {
  $t = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0
  $smi = (& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | Select-Object -First 1).Trim()
  $lines = @("$t,smi_used,gpu0,$smi")
  foreach ($s in (Get-Counter -Counter $paths).CounterSamples) {
    $kind = if ($s.Path -like '*adapter memory*shared*') { 'adapter_shared' } elseif ($s.Path -like '*adapter memory*dedicated*') { 'adapter_dedicated' } else { 'proc_shared' }
    $lines += ("{0},{1},{2},{3}" -f $t, $kind, $s.InstanceName, [math]::Round($s.CookedValue / 1MB, 3))
  }
  Add-Content -Path $out -Value $lines -Encoding utf8
  $wait = 1000 - (([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()) - [long]($t * 1000))
  if ($wait -gt 0) { Start-Sleep -Milliseconds $wait }
}
"""


# ---------------------------------------------------------------- 기록 읽기 · 계산

def read_vram(path: Path) -> list[tuple[float, str, str, float]]:
    rows = []
    with Path(path).open(encoding="utf-8-sig") as f:
        for r in csv.reader(f):
            if len(r) == 4 and not r[0].startswith("#"):
                try:
                    rows.append((float(r[0]), r[1], r[2], float(r[3])))
                except ValueError:
                    continue
    return rows


def pick_adapter(rows, t0: float, t_base_end: float) -> str:
    """기준 구간에서 전용 메모리가 nvidia-smi memory.used와 가장 가까운 어댑터 인스턴스(RTX)."""
    smi = [v for t, k, _, v in rows if k == "smi_used" and t0 <= t < t_base_end]
    ded: dict[str, list[float]] = {}
    for t, k, inst, v in rows:
        if k == "adapter_dedicated" and t0 <= t < t_base_end:
            ded.setdefault(inst, []).append(v)
    if not smi or not ded:
        raise ValueError("기준 구간에 nvidia-smi · 어댑터 전용 메모리 기록이 없다")
    s = sum(smi) / len(smi)
    return min(ded, key=lambda i: (abs(sum(ded[i]) / len(ded[i]) - s), i))


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def memory_summary(rows, pid: int, t_start: float, t_end: float) -> dict:
    """기준값 = CSV 첫 BASELINE_S초(첫 기동 전). 최대 = 측정 서버 구간 [t_start, t_end]만."""
    if not rows:
        raise ValueError("빈 VRAM 기록")
    t0 = min(r[0] for r in rows)
    tb = t0 + BASELINE_S
    if tb > t_start:
        raise ValueError("기준 구간(첫 5초)이 측정 서버 기동과 겹친다")
    luid = pick_adapter(rows, t0, tb)
    base_smi = mean([v for t, k, _, v in rows if k == "smi_used" and t < tb])
    base_ad = mean([v for t, k, i, v in rows if k == "adapter_shared" and i == luid and t < tb])
    win = [r for r in rows if t_start <= r[0] <= t_end]
    max_smi = max((v for _, k, _, v in win if k == "smi_used"), default=None)
    max_ad = max((v for _, k, i, v in win if k == "adapter_shared" and i == luid), default=None)
    tag = f"pid_{pid}_"
    max_proc = max((v for _, k, i, v in win if k == "proc_shared" and i.startswith(tag)), default=None)
    return {"adapter_luid": luid, "vram_base_mib": base_smi, "vram_max_mib": max_smi,
            "vram_delta_mib": None if max_smi is None else max_smi - base_smi,
            "adapter_shared_base_mib": base_ad, "adapter_shared_max_mib": max_ad,
            "adapter_shared_delta_mib": None if max_ad is None else max_ad - base_ad,
            "proc_shared_max_mib": max_proc}


def layers_from_log(text: str) -> dict:
    m = re.findall(r"offloaded (\d+)/(\d+) layers to GPU", text)
    starts = len(re.findall(r"load_model: loading model", text))
    if not m:
        return {"layers_gpu": None, "layers_total": None, "server_starts": starts}
    g, n = m[-1]
    return {"layers_gpu": int(g), "layers_total": int(n), "server_starts": starts}


def speed(records: list[dict]) -> dict:
    pn = pm = qn = qm = cn = 0.0
    n = 0
    for r in records:
        t = r.get("timings") or {}
        if not t or t.get("predicted_n") is None:
            continue
        n += 1
        pn += t["predicted_n"] - 1
        pm += t["predicted_ms"]
        qn += t.get("prompt_n", 0)
        qm += t.get("prompt_ms", 0)
        cn += t.get("cache_n", 0)
    return {"n_timed": n, "gen_tok_s": pn / pm * 1000 if pm else None,
            "prompt_tok_s": qn / qm * 1000 if qm else None, "cache_n": int(cn)}


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


# ---------------------------------------------------------------- 자격 · 선별

def eligibility(summ: dict) -> str:
    """eligible | ineligible | remeasure."""
    full = summ.get("layers_gpu") is not None and summ.get("layers_gpu") == summ.get("layers_total")
    if not full:
        return "ineligible"
    d = summ.get("adapter_shared_delta_mib")
    if d is None:
        return "ineligible"
    if d <= ADAPTER_SHARED_TOL_MIB + EPS:
        return "eligible"
    p = summ.get("proc_shared_max_mib")
    if p is not None and p <= PROC_SHARED_NORMAL_MIB + PROC_MARGIN_MIB + EPS:
        return "remeasure"
    return "ineligible"


def answer_main(score: dict, name: str) -> float:
    """답변 주 지표 전체 = cite_hit Σk/Σn(유형별 행을 합침, API 대비 비율 '전체'와 같은 문항 단위 합산)."""
    run = score["answers"][name]
    k = n = 0
    for t, v in run.items():
        if t.startswith("_") or not isinstance(v, dict) or "cite_hit" not in v:
            continue
        k += v["cite_hit"]["k"]
        n += v["cite_hit"]["n"]
    if not n:
        raise ValueError(f"{name}: cite_hit 없음")
    return k / n


def t2c_main(score: dict, name: str) -> float:
    return score["runs"][name]["전체"]["main"]["value"]


def paths_for(q: str, base: Path = RUNS) -> dict:
    """품질은 rerun/이 있으면 rerun/, 아니면 첫 실행. 자격 · 속도 · VRAM은 remeasure/ > rerun/ > 첫 실행."""
    d = base / q
    qual = d / "rerun" if (d / "rerun" / "summary.json").exists() else d
    mem = d / "remeasure" if (d / "remeasure" / "summary.json").exists() else qual
    if mem == d / "remeasure" and mem.resolve() == qual.resolve():
        raise ValueError("재측정 경로가 품질 경로와 같다")
    return {"quality": qual, "memory": mem, "remeasured": mem.name == "remeasure"}


def select(scores: dict, summaries: dict, prior: dict | None = None, override: dict | None = None,
           now: str | None = None) -> dict:
    """scores = {q: {"answer": float, "t2c": float}}, summaries = {q: 자격 · 속도 요약}, prior = 첫 select 결과(재측정 판단용).
    override = {q: bool}(pending 구성에만)."""
    override = override or {}
    status = {q: eligibility(summaries[q]) for q in ORDER}
    if prior:   # 재측정 뒤에도 remeasure면 pending
        for q in ORDER:
            if status[q] == "remeasure" and prior.get("status", {}).get(q) == "remeasure" and summaries[q].get("remeasured"):
                status[q] = "pending"
    for q, v in override.items():
        if status.get(q) != "pending":
            raise ValueError(f"{q}: pending이 아닌 구성의 자격은 덮어쓸 수 없다(지금 {status.get(q)})")
        status[q] = "eligible" if v else "ineligible"
    out = {"status": status, "overrides": {q: {"eligible": v, "at": now or datetime.now(timezone.utc).isoformat()}
                                           for q, v in override.items()}}
    if any(s in ("remeasure", "pending") for s in status.values()):
        out.update({"final": False, "candidates": None, "fallback": None,
                    "memory": {q: {k: summaries[q].get(k) for k in ("layers_gpu", "layers_total", "adapter_shared_delta_mib",
                                                                    "proc_shared_max_mib")} for q in ORDER
                               if status[q] in ("remeasure", "pending")}})
        return out
    eligible = [q for q in ORDER if status[q] == "eligible"]
    diffs = {q: {"answer": scores[q]["answer"] - scores[REF]["answer"], "t2c": scores[q]["t2c"] - scores[REF]["t2c"]}
             for q in ORDER}
    passed = [q for q in eligible if diffs[q]["answer"] >= DIFF_MIN - EPS and diffs[q]["t2c"] >= DIFF_MIN - EPS]
    cands = [q for q in reversed(ORDER) if q in passed][:MAX_PICK]
    out.update({"final": True, "diffs": diffs, "passed": passed, "candidates": cands,
                "fallback": eligible[0] if eligible else None,
                "no_full_gpu_operating_point": not eligible})
    return out


# ---------------------------------------------------------------- 명령

def cmd_warmup(a) -> int:
    import requests
    body = {"messages": [{"role": "user", "content": WARMUP_TEXT}], "temperature": 0, "max_tokens": 32,
            "chat_template_kwargs": {"enable_thinking": False}}
    r = requests.post(f"{a.server.rstrip('/')}/v1/chat/completions", json=body, timeout=300)
    r.raise_for_status()
    print("warmup ok", (r.json().get("timings") or {}).get("predicted_n"))
    return 0


def cmd_vram(a) -> int:
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# t,kind,instance,mib\n", encoding="utf-8")
    p = subprocess.Popen(["powershell", "-NoProfile", "-Command", PS_LOOP], env={**os.environ, "QUANT_VRAM_OUT": str(out.resolve())})
    print(f"vram 기록 pid {p.pid} → {out}", flush=True)
    try:
        p.wait()
    except KeyboardInterrupt:
        p.terminate()
    return 0


def cmd_summary(a) -> int:
    d = Path(a.dir)
    rows = read_vram(d / "vram.csv")
    mem = memory_summary(rows, a.pid, a.t_start, a.t_end)
    lay = layers_from_log((d / "server.log").read_text(encoding="utf-8", errors="replace"))
    if a.layer_log:
        lay2 = layers_from_log(Path(a.layer_log).read_text(encoding="utf-8", errors="replace"))
        lay.update({"layers_gpu": lay2["layers_gpu"], "layers_total": lay2["layers_total"], "layer_log": str(a.layer_log)})
    sp = speed(read_jsonl(d / "answer_dev.jsonl"))
    s = {"name": a.name, "pid": a.pid, "t_start": a.t_start, "t_end": a.t_end, "ngl": a.ngl, "lv": a.lv,
         **mem, **lay, **sp, "remeasured": d.name == "remeasure", "flag_restart": lay["server_starts"] != 1}
    (d / "summary.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: s[k] for k in ("name", "layers_gpu", "layers_total", "adapter_shared_delta_mib", "proc_shared_max_mib",
                                        "vram_max_mib", "gen_tok_s", "prompt_tok_s", "flag_restart")}, ensure_ascii=False))
    return 0


def cmd_select(a) -> int:
    ans = json.loads(Path(a.answers_score).read_text(encoding="utf-8"))
    t2c = json.loads(Path(a.t2c_score).read_text(encoding="utf-8"))
    names = [REF, *ORDER]
    scores = {q: {"answer": answer_main(ans, q), "t2c": t2c_main(t2c, q)} for q in names}
    summaries, used = {}, {}
    for q in names:
        p = paths_for(q)
        summaries[q] = {**json.loads((p["memory"] / "summary.json").read_text(encoding="utf-8")), "remeasured": p["remeasured"]}
        used[q] = {k: str(v) for k, v in p.items()}
    prior = json.loads(SELECTION.read_text(encoding="utf-8")) if SELECTION.exists() else None
    ov = {}
    for x in a.eligibility_override or []:
        q, v = x.split("=")
        ov[q] = v.lower() in ("yes", "true", "1")
    res = select(scores, summaries, prior, ov)
    if ov:
        for q in ov:
            res["overrides"][q]["note"] = a.note
    res.update({"paths": used, "speed": {q: {k: summaries[q].get(k) for k in ("gen_tok_s", "prompt_tok_s", "cache_n", "n_timed")}
                                         for q in names},
                "memory_all": {q: {k: summaries[q].get(k) for k in ("layers_gpu", "layers_total", "vram_base_mib", "vram_max_mib",
                                                                     "adapter_shared_delta_mib", "proc_shared_max_mib", "ngl")}
                               for q in names},
                "rules": {"order": ORDER, "diff_min": DIFF_MIN, "max_pick": MAX_PICK, "adapter_tol_mib": ADAPTER_SHARED_TOL_MIB,
                          "proc_normal_mib": PROC_SHARED_NORMAL_MIB, "proc_margin_mib": PROC_MARGIN_MIB}})
    if res["final"]:
        res["scores"] = scores
    SELECTION.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"final": res["final"], "status": res["status"]}, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("warmup")
    w.add_argument("--server", default="http://127.0.0.1:8082")
    v = sub.add_parser("vram")
    v.add_argument("--out", required=True)
    s = sub.add_parser("summary")
    s.add_argument("--name", required=True)
    s.add_argument("--dir", required=True)
    s.add_argument("--pid", type=int, required=True)
    s.add_argument("--t-start", type=float, required=True)
    s.add_argument("--t-end", type=float, required=True)
    s.add_argument("--ngl", type=int)
    s.add_argument("--lv", type=int)
    s.add_argument("--layer-log", help="-lv 3 측정일 때 층 수를 읽은 확인용 -lv 4 기동 로그")
    se = sub.add_parser("select")
    se.add_argument("--answers-score", required=True)
    se.add_argument("--t2c-score", required=True)
    se.add_argument("--eligibility-override", nargs="*")
    se.add_argument("--note", default="")
    a = ap.parse_args(argv)
    return {"warmup": cmd_warmup, "vram": cmd_vram, "summary": cmd_summary, "select": cmd_select}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
