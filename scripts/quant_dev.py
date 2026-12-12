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

test 판정(3주차 D5, PREREG 360 · 361행, AMENDMENTS 26):
- check: TEST_ROWS의 모든 기록이 다 있는지(기대 id = eval/run.py select와 같은 인자, 건수 상수로 한 번 더 대조), meta(split · set ·
  input · task · system · 설정 경로 · 설정 해시 · partial · stopped · 커밋 · dirty)를 본다. 하나라도 다르면 멈춘다.
  score.py는 기록이 없는 문항을 오류로 채점하므로(219 ~ 220행) 빠진 줄이 조용히 오답이 되는 것을 여기서 막는다.
- noninf: check 뒤, (후보 − Q8) 짝 차이 95% 신뢰구간 하한. 답변 주 지표 = cite_hit를 T7(NO_TEST)을 뺀 유형에서 문항 단위로
  합친 것(> −2%p), Text2Cypher 주 지표 = score_cypher "전체"(> −3%p). dev 선별 후보에만 고정 순서 앞부터 적용, 앞 후보가
  통과해야 뒤 후보를 주장한다. 운영점 = 마지막으로 주장한 후보, 없으면 대체 구성. 대체 구성은 차이 · 구간만 보고한다.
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
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs" / "quant"
SELECTION = ROOT / "eval" / "quant_dev_selection.json"
TEST_RESULT = ROOT / "eval" / "quant_test_result.json"
TABLE = ROOT / "eval" / "quant_test_table.json"     # 양자화 표(report, 3주차 D5 결과 동결용)
TEST_SCORES = ("answers_test_score", "answers_test_colloquial_score", "t2c_test_score", "t2c_test_colloquial_score")
COLLOQUIAL_JUDGMENTS = "eval/colloquial_judgments.csv"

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

# ---- test 판정(AMENDMENTS 26)
NONINF_ANSWER_LO = -0.02                          # PREREG 360행: 답변 주 지표 하한 > −2%p
NONINF_T2C_LO = -0.03                             # PREREG 360행: Text2Cypher 주 지표 하한 > −3%p(score_cypher.NONINF_LO)
ANSWER_EXCLUDE = ("T7",)                          # 사용자 결정(12-11): 답변 주 지표 전체에서 T7을 뺌(score.NO_TEST)
EVALSET = "eval/evalset/v1-r1"
M4_ANSWERS = "eval/evalset/v1-r1/m4_resolved_retrieval.json"
JUDGMENTS = "eval/label_audit_judgments.csv"
T2C_GOLD = "data/runs/gold/t2c_gold_v1-r1.json"
ROW_SUFFIX = {"main": "", "refusal": "_refusal", "colloquial": "_colloquial"}
TASK_PREFIX = {"answer": "answer", "cypher": "t2c"}
EXPECTED_N = {("answer", "main"): 986, ("answer", "refusal"): 150, ("answer", "colloquial"): 1102,
              ("cypher", "main"): 450, ("cypher", "refusal"): 150, ("cypher", "colloquial"): 600}
# 구성별로 돌리는 행(PREREG 358 · 362행, 사용자 결정 2): 이 목록 밖 행은 돌리지 않는다. q4 Text2Cypher는 2주차 기록 재사용.
TEST_ROWS = {
    "q8": {"answer": ("main", "refusal", "colloquial"), "cypher": ("main", "refusal", "colloquial")},
    "q4": {"answer": ("main", "refusal", "colloquial"), "cypher": ("main", "refusal", "colloquial")},
    "iq4": {"answer": ("main", "refusal", "colloquial"), "cypher": ("main", "refusal", "colloquial")},
    "q5": {"answer": ("main", "refusal"), "cypher": ("main", "refusal")},
}
REUSED = {("q4", "cypher")}                       # 2주차 기록 재사용(AMENDMENTS 23 동결 해시)
REUSED_CONFIG = "configs/run/t2c_4b_test.yaml"
REUSED_COMMIT = "1d616e0"
REUSED_SHA = {"main": "eca711396884", "refusal": "080942a3ac3b", "colloquial": "855707d39544"}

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


# ---------------------------------------------------------------- test 판정

def test_paths(q: str, task: str, row: str, base: Path = RUNS) -> tuple[Path, str]:
    """(기록 경로, 설정 경로 문자열 = meta의 config_path와 같은 꼴)."""
    if (q, task) in REUSED:
        return ROOT / "data" / "runs" / "t2c_4b" / f"test{ROW_SUFFIX[row]}.jsonl", REUSED_CONFIG
    p = TASK_PREFIX[task]
    return base / q / f"{p}_test{ROW_SUFFIX[row]}.jsonl", f"configs/run/quant/{p}_{q}_test.yaml"


def record_problems(recs: list[dict], meta: dict | None, *, row: str, task: str, system: str, config_path: str,
                    config_sha: str, expected_ids: set[str], n_expected: int) -> list[str]:
    """한 행 기록의 문제 목록(빈 목록이면 통과). 기대 id는 run.py select 결과."""
    bad = []
    if meta is None:
        return ["meta 없음"]
    want = {"split": "test", "set": row, "input": "headline", "task": task, "system": system,
            "config_path": config_path, "config_sha256": config_sha}
    for k, v in want.items():
        if meta.get(k) != v:
            bad.append(f"meta {k} 다름")
    if meta.get("partial"):
        bad.append("partial 실행")
    if meta.get("stopped"):
        bad.append("연속 오류로 멈춘 실행")
    if len(expected_ids) != n_expected:
        bad.append(f"select 결과 {len(expected_ids)} ≠ 건수 상수 {n_expected}")
    ids = [r.get("id") for r in recs]
    dup = sum(1 for n in Counter(ids).values() if n > 1)
    if dup:
        bad.append(f"중복 id {dup}개")
    got = set(ids)
    if expected_ids - got:
        bad.append(f"빠진 id {len(expected_ids - got)}개")
    if got - expected_ids:
        bad.append(f"기대 밖 id {len(got - expected_ids)}개")
    return bad


def commit_problems(metas: dict[str, dict], reused: set[str], commit: str | None) -> list[str]:
    """이번 기록은 모두 같은 커밋(주면 그 커밋) · dirty 0, 재사용 기록은 REUSED_COMMIT · dirty 0."""
    bad, new = [], {}
    for k, m in metas.items():
        c, d = str(m.get("git_commit") or ""), m.get("git_dirty")
        if d != 0:
            bad.append(f"{k}: git_dirty {d}")
        if k in reused:
            if not c.startswith(REUSED_COMMIT):
                bad.append(f"{k}: 재사용 기록 커밋 다름")
        else:
            new[k] = c
            if commit and not c.startswith(commit):
                bad.append(f"{k}: 커밋이 {commit}이 아님")
    if len(set(new.values())) > 1:
        bad.append(f"이번 기록의 커밋이 하나가 아님 {sorted(set(v[:12] for v in new.values()))}")
    return bad


def pooled_main(main: dict[str, dict[str, int]], exclude: tuple[str, ...] = ANSWER_EXCLUDE) -> dict[str, int]:
    """유형 → id → 주 지표를 문항 단위로 합친다(exclude 유형은 뺌)."""
    out: dict[str, int] = {}
    for t, m in main.items():
        if t in exclude:
            continue
        for i, v in m.items():
            if i in out:
                raise ValueError(f"같은 id가 두 유형에 있음: {t}")
            out[i] = v
    return out


def test_order(selection: dict) -> tuple[list[str], str | None]:
    """(dev 선별 후보를 고정 순서 앞 → 뒤로, 대체 구성). 선별이 확정되지 않았으면 멈춘다."""
    if not selection.get("final"):
        raise ValueError("dev 선별이 확정되지 않았다")
    cands = selection.get("candidates") or []
    return [q for q in ORDER if q in cands], selection.get("fallback")


def decide(order: list[str], fallback: str | None, res: dict) -> dict:
    """res = {q: {"answer": {"lo": ..}, "t2c": {"lo": ..}}}. 앞 후보가 통과해야 뒤 후보를 주장한다(PREREG 360 · 361행)."""
    steps, claimed, chain = {}, [], True
    for q in order:
        ok_a = res[q]["answer"]["lo"] > NONINF_ANSWER_LO
        ok_t = res[q]["t2c"]["lo"] > NONINF_T2C_LO
        passed = bool(ok_a and ok_t)
        claim = chain and passed
        steps[q] = {"answer_pass": bool(ok_a), "t2c_pass": bool(ok_t), "passed": passed, "claimable": claim}
        if claim:
            claimed.append(q)
        else:
            chain = False
    return {"order": order, "steps": steps, "claimed": claimed,
            "operating_point": claimed[-1] if claimed else fallback, "by_fallback": not claimed,
            "fallback": fallback, "fallback_descriptive_only": fallback not in order}


def _eval_imports():
    for p in (ROOT, ROOT / "eval"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import prereg
    import run as R
    import score as S
    import score_cypher as SC
    return prereg, R, S, SC


def check_all(commit: str | None = None, base: Path = RUNS) -> dict:
    """TEST_ROWS의 모든 기록을 확인한다. 문제가 있으면 SystemExit."""
    import yaml
    _, R, S, _ = _eval_imports()
    ev = ROOT / EVALSET
    out, problems, metas, reused = {}, [], {}, set()
    for q, tasks in TEST_ROWS.items():
        for task, rows in tasks.items():
            for row in rows:
                path, cfg_rel = test_paths(q, task, row, base)
                key = f"{q} {task} {row}"
                if not path.exists():
                    problems.append(f"{key}: 기록 없음")
                    continue
                cfg = yaml.safe_load((ROOT / cfg_rel).read_text(encoding="utf-8"))
                mp = S.meta_path(path)
                meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else None
                items, _ = R.select(ev, "test", cfg["task"], row, "headline", R.SYSTEMS[cfg["system"]].types)
                recs = read_jsonl(path)
                bad = record_problems(recs, meta, row=row, task=cfg["task"], system=cfg["system"], config_path=cfg_rel,
                                      config_sha=R.config_sha256(ROOT / cfg_rel), expected_ids={x["id"] for x in items},
                                      n_expected=EXPECTED_N[(cfg["task"], row)])
                if (q, task) in REUSED:
                    reused.add(key)
                    if not R.file_sha(path).startswith(REUSED_SHA[row]):
                        bad.append("재사용 파일 해시가 AMENDMENTS 23 기록과 다름")
                problems += [f"{key}: {b}" for b in bad]
                if meta is not None:
                    metas[key] = meta
                out[key] = {"n": len(recs), "status": dict(Counter(str(r.get("status")) for r in recs)),
                            "sha256": R.file_sha(path)[:12]}
    problems += commit_problems(metas, reused, commit)
    for k, v in out.items():
        print(f"{k}\tn={v['n']}\t{v['status']}\t{v['sha256']}")
    if problems:
        raise SystemExit("기록 확인 실패:\n  " + "\n  ".join(problems))
    print("기록 확인 통과")
    return out


def score_both(split: str, ans_specs: dict[str, str], t2c_specs: dict[str, str]) -> tuple[dict, dict, int, int]:
    """(답변 문항별 주 지표 {q: {id: 0/1}}(T7 뺌), Text2Cypher 표 {q: table 결과}, seed, n_boot). score.py · score_cypher와 같은
    입력 · 함수로 계산한다."""
    prereg, _, S, SC = _eval_imports()
    c = prereg.read_constants(ROOT)
    seed, n_boot = c["BOOTSTRAP_SEED"], c["BOOTSTRAP_N"]
    ev = ROOT / EVALSET
    items = S.load_items(ev, split)
    deleted, known = S.article_index(ROOT, c["SNAPSHOT"])
    m4 = json.loads((ROOT / M4_ANSWERS).read_text(encoding="utf-8"))
    ex = S.audit_exclusions(ev.parent, ROOT / JUDGMENTS, items)
    excl = ex["ids"] | S.empty_answer_ids(items)
    runs, covered = S.load_runs_meta([f"{q}={p}" for q, p in ans_specs.items()], split)
    S.check_runs(items, runs, "답변", excl, m4, covered)
    at = S.answer_table(items, runs, deleted, excl, m4, seed, n_boot, known)
    ans = {q: pooled_main(v["main"]) for q, v in at.items()}
    gold = json.loads((ROOT / T2C_GOLD).read_text(encoding="utf-8"))
    if gold["evalset_test_sha256"] != SC.sha256(ev / "test.jsonl"):
        raise SystemExit("정답 파일의 평가셋 해시가 채점 평가셋과 다름")
    v1_refusal = {x["id"]: x for x in SC.refusal_items(ev, split)}
    t_items = SC.t2c_items(ev, split) + list(v1_refusal.values())
    t_runs, t_cov = S.load_runs_meta([f"{q}={p}" for q, p in t2c_specs.items()], split)
    SC.check(t_items, t_runs, t_cov, set())
    from mfds.refs import LawDict
    lawdict = LawDict.from_snapshot(ROOT / "data" / "raw" / c["SNAPSHOT"])
    held = SC.heldout_intents()
    tabs = {q: SC.table(t_items, r, gold, v1_refusal, lawdict, held, set(), seed, n_boot) for q, r in t_runs.items()}
    return ans, tabs, seed, n_boot


def noninf(split: str, ans_specs: dict, t2c_specs: dict, order: list[str], fallback: str | None) -> dict:
    _, _, S, SC = _eval_imports()
    ans, tabs, seed, n_boot = score_both(split, ans_specs, t2c_specs)
    res = {}
    for q in [*order, *([fallback] if fallback and fallback not in order else [])]:
        a = S.compare(ans[q], ans[REF], seed, n_boot)
        t = SC.compare_rows(tabs[q], tabs[REF], seed, n_boot)["전체"]
        res[q] = {"answer": {k: a[k] for k in ("n", "diff", "lo", "hi", "p", "b", "c")},
                  "t2c": {k: t[k] for k in ("n", "diff", "lo", "hi", "p", "b", "c")},
                  "n_answer_items": {"q": len(ans[q]), "ref": len(ans[REF])}}
    dec = decide(order, fallback, res)
    return {"split": split, "results": res, "decision": dec,
            "answer_main_value": {q: (sum(v.values()) / len(v)) if v else None for q, v in ans.items()},
            "t2c_main_value": {q: t["table"]["전체"]["main"]["value"] for q, t in tabs.items()},
            "rules": {"answer_lo": NONINF_ANSWER_LO, "t2c_lo": NONINF_T2C_LO, "answer_exclude": list(ANSWER_EXCLUDE),
                      "seed": seed, "n_boot": n_boot}}


def colloquial_answers(ans_specs: dict[str, str]) -> tuple[dict, dict, int, int]:
    """구어체 답변 행(PREREG 362행, 기술 통계)의 (문항별 주 지표 {q: {id: 0/1}}(T7 뺌), 유형별 cite_hit {q: {t: (k, n)}}, seed, n_boot).
    score.py --colloquial --colloquial-judgments와 같은 입력 · 제외 규칙으로 계산한다."""
    prereg, _, S, _ = _eval_imports()
    c = prereg.read_constants(ROOT)
    seed, n_boot = c["BOOTSTRAP_SEED"], c["BOOTSTRAP_N"]
    ev = ROOT / EVALSET
    main_items = S.load_items(ev, "test")
    items = S.load_colloquial(ev, "test")
    deleted, known = S.article_index(ROOT, c["SNAPSHOT"])
    m4 = json.loads((ROOT / M4_ANSWERS).read_text(encoding="utf-8"))
    ex = S.audit_exclusions(ev.parent, ROOT / JUDGMENTS, main_items)
    cx = S.colloquial_exclusions(ev.parent, ROOT / COLLOQUIAL_JUDGMENTS, items)
    excl = ex["ids"] | S.empty_answer_ids(main_items) | cx["ids"]
    runs, covered = S.load_runs_meta([f"{q}={p}" for q, p in ans_specs.items()], "test")
    S.check_runs(items, runs, "답변", excl, m4, covered)
    at = S.answer_table(items, runs, deleted, excl, m4, seed, n_boot, known)
    kn = {q: {t: (v["cite_hit"]["k"], v["cite_hit"]["n"]) for t, v in at[q]["table"].items()
              if isinstance(v, dict) and "cite_hit" in v} for q in at}
    return {q: pooled_main(v["main"]) for q, v in at.items()}, kn, seed, n_boot


def build_table(selection: dict, result: dict, ans_s: dict, t2c_s: dict, ans_col: dict, t2c_col: dict,
                col_cmp: dict) -> dict:
    """양자화 표(PREREG 363 ~ 368행): 구성마다 적재 · VRAM(기준값 · 최대 · 차이) · 속도(dev 165) · dev 차이 · test 주 지표와
    (− Q8) 차이 · 구간 · 판정, 거절 세트, 구어체 행(기술 통계). 값은 모두 이미 만든 결과 파일에서 옮기거나(col_cmp만 계산값) 합친다.
    ans_s · t2c_s · t2c_col = score.py · score_cypher 결과 JSON, ans_col = 같은 꼴의 구어체 답변 JSON, col_cmp = {q: compare 결과}."""
    dec = result["decision"]
    rows = {}
    for q in [REF, *ORDER]:
        m, sp = selection["memory_all"][q], selection["speed"][q]
        r = {"layers": f"{m['layers_gpu']}/{m['layers_total']}", "vram_base_mib": m["vram_base_mib"],
             "vram_max_mib": m["vram_max_mib"], "vram_delta_mib": round(m["vram_max_mib"] - m["vram_base_mib"], 1),
             "adapter_shared_delta_mib": round(m["adapter_shared_delta_mib"], 1), "gen_tok_s": round(sp["gen_tok_s"], 1),
             "prompt_tok_s": round(sp["prompt_tok_s"]), "n_timed": sp["n_timed"], "eligibility": selection["status"].get(q, "ref"),
             "dev_diff": selection["diffs"].get(q) if q != REF else None}
        if q in result["answer_main_value"]:
            r["test"] = {"answer": result["answer_main_value"][q], "t2c": result["t2c_main_value"][q],
                         "vs_q8": result["results"].get(q), "step": dec["steps"].get(q)}
            r["refusal"] = {"answer_refuse_ok": ans_s["answers"][q]["T5"]["refuse_ok"]["value"],
                            "t2c": t2c_s["runs"][q]["거절 전체"]["main"]["value"]}
        if q in ans_col["answers"]:
            k = sum(x[0] for t, x in ans_col["answers"][q].items() if t not in ANSWER_EXCLUDE)
            n = sum(x[1] for t, x in ans_col["answers"][q].items() if t not in ANSWER_EXCLUDE)
            r["colloquial"] = {"answer": {"k": k, "n": n, "value": k / n}, "answer_vs_q8": col_cmp.get(q),
                               "t2c": t2c_col["runs"][q]["전체"]["main"]["value"],
                               "t2c_vs_q8": (t2c_col["compare"].get(f"{q}:{REF}") or {}).get("전체")}
        rows[q] = r
    return {"rows": rows, "operating_point": dec["operating_point"], "by_fallback": dec["by_fallback"],
            "claimed": dec["claimed"], "order": dec["order"], "fallback": dec["fallback"]}


def vram_table(summaries: dict[str, dict]) -> list[str]:
    """notes 5-4 표용 VRAM 세 칸(PREREG 365행: 기준값 · 최대 · 차이)."""
    lines = ["| 구성 | VRAM 기준값(MiB) | VRAM 최대(MiB) | 차이(MiB) |", "|---|---|---|---|"]
    for q in [REF, *ORDER]:
        s = summaries[q]
        lines.append(f"| {q} | {s['vram_base_mib']:,.1f} | {s['vram_max_mib']:,.0f} | {s['vram_delta_mib']:,.1f} |")
    return lines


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


def cmd_check(a) -> int:
    check_all(a.commit)
    return 0


def cmd_noninf(a) -> int:
    order, fallback = test_order(json.loads(SELECTION.read_text(encoding="utf-8")))
    names = [REF, *order, *([fallback] if fallback and fallback not in order else [])]
    if a.split == "dev":   # 로직 시험(dev 기록): 기록 확인 없이, 결과는 eval/ 밖에만 쓴다
        if not a.out or Path(a.out).resolve() == TEST_RESULT.resolve():
            raise SystemExit("--split dev는 --out(eval/ 밖)이 필요하다")
        ans = {q: str(RUNS / q / "answer_dev.jsonl") for q in names}
        t2c = {q: str(RUNS / q / "t2c_dev.jsonl") for q in names}
        checked = None
    else:
        checked = check_all(a.commit)
        ans = {q: ",".join(str(test_paths(q, "answer", r)[0]) for r in ("main", "refusal")) for q in names}
        t2c = {q: ",".join(str(test_paths(q, "cypher", r)[0]) for r in ("main", "refusal")) for q in names}
    res = noninf(a.split, ans, t2c, order, fallback)
    res.update({"records": checked, "at": datetime.now(timezone.utc).isoformat()})
    out = Path(a.out) if a.out else TEST_RESULT
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    d = res["decision"]
    print(json.dumps({"operating_point": d["operating_point"], "claimed": d["claimed"], "by_fallback": d["by_fallback"]},
                     ensure_ascii=False))
    return 0


def cmd_table(a) -> int:
    sums = {q: json.loads((paths_for(q)["memory"] / "summary.json").read_text(encoding="utf-8")) for q in [REF, *ORDER]}
    print("\n".join(vram_table(sums)))
    return 0


def cmd_report(a) -> int:
    """양자화 표 JSON(eval/quant_test_table.json, 문장 없음). check를 다시 돌린 뒤 결과 파일에서 옮기고 구어체 답변 짝 구간만 계산한다."""
    _, R, S, _ = _eval_imports()
    check_all(a.commit)
    read = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
    selection, result = read(SELECTION.relative_to(ROOT)), read(TEST_RESULT.relative_to(ROOT))
    inputs = {SELECTION.relative_to(ROOT).as_posix(): None, TEST_RESULT.relative_to(ROOT).as_posix(): None,
              **{f"data/runs/quant/{n}.json": None for n in TEST_SCORES}}
    ans_s, t2c_s, t2c_col = (read(f"data/runs/quant/{n}.json") for n in
                             ("answers_test_score", "t2c_test_score", "t2c_test_colloquial_score"))
    col_names = [q for q in TEST_ROWS if "colloquial" in TEST_ROWS[q]["answer"]]
    col, kn, seed, n_boot = colloquial_answers({q: str(test_paths(q, "answer", "colloquial")[0]) for q in col_names})
    ref_json = read("data/runs/quant/answers_test_colloquial_score.json")["answers"]
    for q in col_names:   # 같은 입력으로 만든 score.py 결과와 유형별 k · n이 같아야 한다
        want = {t: (v["cite_hit"]["k"], v["cite_hit"]["n"]) for t, v in ref_json[q].items() if isinstance(v, dict) and "cite_hit" in v}
        if want != kn[q]:
            raise SystemExit(f"{q}: 구어체 답변 재계산이 answers_test_colloquial_score.json과 다름")
    col_cmp = {q: {k: v for k, v in S.compare(col[q], col[REF], seed, n_boot).items() if k in ("n", "diff", "lo", "hi", "p", "b", "c")}
               for q in col_names if q != REF}
    out = build_table(selection, result, ans_s, t2c_s, {"answers": kn}, t2c_col, col_cmp)
    out.update({"inputs": {p: R.file_sha(ROOT / p)[:12] for p in inputs}, "seed": seed, "n_boot": n_boot,
                "at": datetime.now(timezone.utc).isoformat()})
    TABLE.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    for q, r in out["rows"].items():
        c = r.get("colloquial")
        if c and c["answer_vs_q8"]:
            v = c["answer_vs_q8"]
            print(f"{q} 구어체 답변 {c['answer']['value']:.3f} ({c['answer']['k']}/{c['answer']['n']}) "
                  f"{v['diff']:+.3f} [{v['lo']:+.3f}, {v['hi']:+.3f}] p={v['p']:.4f}")
    print(f"운영점 {out['operating_point']} → {TABLE.relative_to(ROOT).as_posix()}")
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
    ck = sub.add_parser("check")
    ck.add_argument("--commit", help="이번 test 기록의 커밋(앞부분)")
    ni = sub.add_parser("noninf")
    ni.add_argument("--split", default="test", choices=["test", "dev"])
    ni.add_argument("--commit")
    ni.add_argument("--out")
    sub.add_parser("table")
    rp = sub.add_parser("report")
    rp.add_argument("--commit", help="이번 test 기록의 커밋(앞부분)")
    a = ap.parse_args(argv)
    return {"warmup": cmd_warmup, "vram": cmd_vram, "summary": cmd_summary, "select": cmd_select,
            "check": cmd_check, "noninf": cmd_noninf, "table": cmd_table, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
