"""도메인 imatrix 보정 텍스트(PREREG 4-6 379행, PLAN C3 774행): 법령 · 고시 본문 약 30만 자, 평가 문항 · 평가 원천 제외.

규칙(12-11 플랜, 사용자 결정 포함)
- 법령 조문: (:Law)-[:HAS_ARTICLE]->(a:Article), 현행(a.effective_to IS NULL)만.
- 고시 조문: (r:AdminRule {kind: '고시'})-[:HAS_ARTICLE]->(:AdminArticle). 예규 · 훈령은 쓰지 않는다.
- 묶음 = 법령(law_id) 87개 + 근거 없는 고시 1. 고시는 BASED_ON_LAW(AdminRule → Article | Paragraph) 대상 uid에서
  law_id를 뽑아 링크가 가장 많은 law_id(같으면 작은 쪽)에 묶는다. 묶음 안에서는 법령 조문과 고시 조문을 번갈아 둔다.
- 누수 검사는 라운드로빈 전에 전체 후보에 적용한다. 평가 문항(가리지 않은 원문) 가운데 공백을 뺀 길이 20자 이상인 문장에 대해
  포함 계수 |G(Q) ∩ G(A)| / |G(Q)| ≥ 0.8(문자 5-gram, eval/grouping.grams) 또는 그대로 포함이면 그 조문을 뺀다.
  범위 밖 법령명(exclusion_ids.json refusal.law_names)이 든 조문도 뺀다.
- 멈춤: 누수 검사로 뺀 조문이 전체 후보의 1% 초과이거나, 어느 묶음이든 후보의 50% 이상이 빠지면 출력 없이 종료 코드 3.
- 라운드로빈: 묶음 순서는 law_id 정렬(근거 없는 고시 묶음은 마지막), 묶음 안 순서는 시드로 섞은 뒤 법령 · 고시를 번갈아.
  조문을 하나씩 더해 다음 조문이 상한을 넘기면 그 묶음은 끝낸 것으로 보고 다른 묶음을 계속 돈다.

사용(mfds-graphrag 환경, Neo4j 켬):
  python scripts/imatrix_calib.py build [--out data/imatrix] [--chars 300000] [--seed 20261211]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from grouping import grams  # noqa: E402

SEED = 20261211
TARGET_CHARS = 300_000
MIN_Q_CHARS = 20
CONTAIN_MIN = 0.8
STOP_TOTAL = 0.01
STOP_BUNDLE = 0.5
NO_LAW = "_no_law"
SEP = "\n\n"
STOP_EXIT = 3
SOURCE_PREFIX = ("art:", "admart:")   # 법령 조문 · 행정규칙 조문만(판례 · 처분 노드는 읽지 않음)

EXCLUSION = ROOT / "eval" / "exclusion_ids.json"
STRINGS = ROOT / "eval" / "evalset" / "v1" / "colloquial" / "strings.json"   # ft_filter.py 36행과 같은 경로
EVAL_DIR = ROOT / "eval" / "evalset" / "v1-r1"
EVAL_FILES = ["dev.jsonl", "test.jsonl", "refusal.jsonl", "colloquial/dev.jsonl", "colloquial/test.jsonl"]
Q_FIELDS = ("question", "question_unmasked")      # 가리지 않은 원문(헤드라인 question은 조문 가림, unmasked가 원문)

Q_LAW = """MATCH (l:Law)-[:HAS_ARTICLE]->(a:Article)
WHERE a.effective_to IS NULL AND a.text IS NOT NULL AND a.text <> ''
RETURN l.law_id AS law_id, a.uid AS uid, a.text AS text"""
Q_NOTICE = """MATCH (r:AdminRule {kind: '고시'})-[:HAS_ARTICLE]->(a:AdminArticle)
WHERE a.text IS NOT NULL AND a.text <> ''
RETURN r.uid AS rule, a.uid AS uid, a.text AS text"""
Q_LINK = "MATCH (r:AdminRule {kind: '고시'})-[:BASED_ON_LAW]->(t) RETURN r.uid AS rule, t.uid AS target"
Q_LAWS = "MATCH (l:Law) RETURN l.law_id AS law_id"


@dataclass
class Unit:
    uid: str
    text: str
    kind: str          # law | notice
    bundle: str


@dataclass
class Result:
    units: list[Unit] = field(default_factory=list)
    excluded: dict[str, str] = field(default_factory=dict)       # uid → 사유
    by_bundle: dict[str, dict] = field(default_factory=dict)
    stop: list[str] = field(default_factory=list)


def law_id_of(uid: str) -> str | None:
    """`art:{law_id}:…` · `par:{law_id}:…` → law_id. 다른 모양이면 None."""
    m = re.match(r"^(?:art|par):([^:]+):", uid or "")
    return m.group(1) if m else None


def notice_bundles(links: list[tuple[str, str]], rules: set[str], law_ids: set[str]) -> dict[str, str]:
    """고시 uid → 묶음(law_id 또는 NO_LAW). 링크가 가장 많은 law_id, 같으면 작은 쪽. 87개 밖 law_id는 세지 않는다."""
    cnt: dict[str, Counter] = defaultdict(Counter)
    for rule, target in links:
        lid = law_id_of(target)
        if lid and lid in law_ids:
            cnt[rule][lid] += 1
    out = {}
    for r in rules:
        c = cnt.get(r)
        out[r] = min(c, key=lambda k: (-c[k], k)) if c else NO_LAW
    return out


def eval_questions() -> list[str]:
    """평가 문항 문장(가리지 않은 원문). 중복 제거, 순서 고정."""
    qs = list(json.loads(EXCLUSION.read_text(encoding="utf-8"))["questions"])
    for x in json.loads(STRINGS.read_text(encoding="utf-8")):
        qs.append(x["text"] if isinstance(x, dict) else x)
    for f in EVAL_FILES:
        for line in (EVAL_DIR / f).read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                qs.extend(row[k] for k in Q_FIELDS if isinstance(row.get(k), str))
    return sorted(set(qs))


def squash(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


class LeakIndex:
    """20자 이상 문항의 5-gram 역색인. `hit(text)` → 걸린 사유(contain | exact) 또는 None."""

    def __init__(self, questions: list[str]):
        self.qs = [q for q in (squash(x) for x in questions) if len(q) >= MIN_Q_CHARS]
        self.g = [grams(q) for q in self.qs]
        self.inv: dict[str, list[int]] = defaultdict(list)
        for i, gs in enumerate(self.g):
            for x in gs:
                self.inv[x].append(i)

    def hit(self, text: str) -> str | None:
        s = squash(text)
        hits: Counter = Counter()
        for x in grams(s):
            for i in self.inv.get(x, ()):
                hits[i] += 1
        for i, k in hits.items():
            if self.qs[i] in s:
                return "exact"
            if k / len(self.g[i]) >= CONTAIN_MIN:
                return "contain"
        return None


def check(units: list[Unit], leak: LeakIndex, out_of_scope: list[str]) -> tuple[list[Unit], dict[str, str], dict[str, dict], list[str]]:
    """전체 후보에 누수 검사. (남은 조문, 뺀 uid → 사유, 묶음별 {후보, 제외}, 멈춤 사유)."""
    keep, excl = [], {}
    per: dict[str, dict] = defaultdict(lambda: {"candidates": 0, "excluded": 0})
    for u in units:
        per[u.bundle]["candidates"] += 1
        why = leak.hit(u.text)
        if why is None and any(n and n in u.text for n in out_of_scope):
            why = "out_of_scope_law"
        if why:
            excl[u.uid] = why
            per[u.bundle]["excluded"] += 1
        else:
            keep.append(u)
    stop = []
    if units and len(excl) / len(units) > STOP_TOTAL:
        stop.append(f"전체 제외 {len(excl)}/{len(units)} > {STOP_TOTAL:.0%}")
    for b, v in sorted(per.items()):
        if v["candidates"] and v["excluded"] / v["candidates"] >= STOP_BUNDLE:
            stop.append(f"묶음 {b} 제외 {v['excluded']}/{v['candidates']} ≥ {STOP_BUNDLE:.0%}")
    return keep, excl, dict(per), stop


def interleave(units: list[Unit], seed: int, bundle: str) -> list[Unit]:
    """묶음 안 순서: 법령 · 고시를 각각 시드로 섞은 뒤 번갈아(법령 먼저)."""
    rng = random.Random(f"{seed}:{bundle}")
    law = sorted((u for u in units if u.kind == "law"), key=lambda u: u.uid)
    noti = sorted((u for u in units if u.kind == "notice"), key=lambda u: u.uid)
    rng.shuffle(law)
    rng.shuffle(noti)
    out = []
    for i in range(max(len(law), len(noti))):
        if i < len(law):
            out.append(law[i])
        if i < len(noti):
            out.append(noti[i])
    return out


def round_robin(units: list[Unit], seed: int, target: int) -> list[Unit]:
    """묶음을 law_id 순(NO_LAW 마지막)으로 돌며 하나씩 더한다. 다음 조문이 상한을 넘기면 그 묶음을 닫는다."""
    by: dict[str, list[Unit]] = defaultdict(list)
    for u in units:
        by[u.bundle].append(u)
    order = sorted(by, key=lambda b: (b == NO_LAW, b))
    queues = {b: interleave(by[b], seed, b) for b in order}
    pos = {b: 0 for b in order}
    open_ = list(order)
    picked, total = [], 0
    while open_:
        nxt = []
        for b in open_:
            if pos[b] >= len(queues[b]):
                continue
            u = queues[b][pos[b]]
            add = len(u.text) + (len(SEP) if picked else 0)
            if total + add > target:
                continue
            picked.append(u)
            total += add
            pos[b] += 1
            nxt.append(b)
        open_ = nxt
    return picked


def build(law_rows, notice_rows, link_rows, law_ids: set[str], questions: list[str], out_of_scope: list[str],
          seed: int = SEED, target: int = TARGET_CHARS) -> Result:
    rules = {r["rule"] for r in notice_rows}
    nb = notice_bundles([(r["rule"], r["target"]) for r in link_rows], rules, law_ids)
    units = [Unit(r["uid"], r["text"], "law", r["law_id"]) for r in law_rows if r["law_id"] in law_ids]
    units += [Unit(r["uid"], r["text"], "notice", nb[r["rule"]]) for r in notice_rows]
    bad = [u.uid for u in units if not u.uid.startswith(SOURCE_PREFIX)]
    if bad:   # 평가 원천(판례 · 처분 등) 노드가 섞이면 멈춘다
        raise ValueError(f"법령 · 고시 조문이 아닌 출처: {bad[:3]}")
    keep, excl, per, stop = check(units, LeakIndex(questions), out_of_scope)
    res = Result(excluded=excl, stop=stop)
    if stop:
        res.by_bundle = per
        return res
    res.units = round_robin(keep, seed, target)
    got = Counter(u.bundle for u in res.units)
    chars = Counter()
    for u in res.units:
        chars[u.bundle] += len(u.text)
    res.by_bundle = {b: {**v, "picked": got.get(b, 0), "chars": chars.get(b, 0)} for b, v in per.items()}
    return res


def file_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git_state() -> dict:
    def run(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    try:
        return {"head": run("rev-parse", "HEAD").strip(), "dirty": len([x for x in run("status", "--porcelain").splitlines() if x.strip()])}
    except Exception:  # noqa: BLE001
        return {"head": None, "dirty": None}


def graph_hash() -> str | None:
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "graph_hash.py"), "--evalset", "eval/evalset/v1-r1"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"결과 해시 ([0-9a-f]{64})", r.stdout)
    return m.group(1) if m else None


def cmd_build(a) -> int:
    sys.path.insert(0, str(ROOT))
    from mfds.load.write import driver
    ex = json.loads(EXCLUSION.read_text(encoding="utf-8"))
    oos = sorted(ex.get("refusal", {}).get("law_names", []))
    d = driver()
    try:
        with d.session() as s:
            q = lambda c: [r.data() for r in s.run(c)]  # noqa: E731
            law_ids = {r["law_id"] for r in q(Q_LAWS)}
            res = build(q(Q_LAW), q(Q_NOTICE), q(Q_LINK), law_ids, eval_questions(), oos, a.seed, a.chars)
    finally:
        d.close()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    reasons = Counter(res.excluded.values())
    n_cand = sum(v["candidates"] for v in res.by_bundle.values())
    report = {
        "seed": a.seed, "target_chars": a.chars, "candidates": n_cand, "excluded": len(res.excluded),
        "excluded_by_reason": dict(sorted(reasons.items())), "bundles": res.by_bundle, "stop": res.stop,
        "rules": {"min_q_chars": MIN_Q_CHARS, "contain_min": CONTAIN_MIN, "stop_total": STOP_TOTAL, "stop_bundle": STOP_BUNDLE,
                  "notice_kind": "고시", "law_filter": "effective_to IS NULL"},
        "script_sha256": file_sha(Path(__file__)), "git": git_state(), "graph_hash": graph_hash(),
    }
    if res.stop:
        (out / "calib_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print("STOP:", *res.stop, sep="\n  ")
        return STOP_EXIT
    text = SEP.join(u.text for u in res.units)
    (out / "calib.txt").write_text(text, encoding="utf-8", newline="\n")
    report.update({"picked": len(res.units), "chars": len(text), "calib_sha256": file_sha(out / "calib.txt"),
                   "picked_by_kind": dict(Counter(u.kind for u in res.units))})
    (out / "calib_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"보정 텍스트 {len(text):,}자 · 조문 {len(res.units):,}(법령 {report['picked_by_kind'].get('law', 0)} · "
          f"고시 {report['picked_by_kind'].get('notice', 0)}) · 후보 {n_cand:,} · 제외 {len(res.excluded)} {dict(reasons)} "
          f"· sha256 {report['calib_sha256'][:12]}")
    return 0


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", default=str(ROOT / "data" / "imatrix"))
    b.add_argument("--chars", type=int, default=TARGET_CHARS)
    b.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args(argv)
    return {"build": cmd_build}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
