"""Text2Cypher 채점(PLAN B4 `eval/score_cypher.py`, PREREG 4-3 · 4-5). 2주차 D4 저녁 동결 때 해시를 AMENDMENTS에 기록한다.
건수 · 비율 · 해시만 출력한다(질문 · 쿼리 · 결과 본문은 출력하지 않음). 결과 해석 규칙은 `eval/cypher_exec.py` docstring.

    python eval/score_cypher.py gold --evalset eval/evalset/v1-r1            # Neo4j(동결 그래프) 필요
    python eval/score_cypher.py score --evalset eval/evalset/v1-r1 --split test \\
        --gold data/runs/gold/t2c_gold_v1-r1.json --run base=data/runs/base/test.jsonl,data/runs/base/test_refusal.jsonl \\
        [--colloquial] [--compare adapter:base] [--out <파일>.json]

## gold
동결 그래프에서 Text2Cypher 문항(test 450 = T2 200 + T4 200(M4는 `m4_resolved_t2c.json` 30) + T6 50, dev 70)의 정답
템플릿(`schema/eval_cypher/`)을 `cypher_exec.execute`로 돌려 `cypher_exec.extract`로 정규화한다(모델 결과와 같은 함수).
`check_templates.actual`과 문항마다 같은지 대조하고, 원자료 정답(`check_templates.expected(graph="eval")`, M4는
`m4_resolved_t2c.json`)과의 차이를 그래프 천장으로 센다. uid 종류가 `cypher_exec.KIND` 밖이면 멈춘다.
파일: `data/runs/gold/t2c_gold_<평가셋 디렉터리>.json`(git 밖). 이 파일 sha256이 동결 기록의 "정답 Cypher 결과 파일 해시".

## score (실행 기록만 읽음, Neo4j 불필요)
- 입력: `eval/run.py` cypher 기록 `{id, backend, status, retries, output, query, exec}`. `--run 이름=경로[,경로]`(본 문항 ·
  거절 세트 기록을 쉼표로 이음). 입력 검사(중단): id 중복 · 채점 대상에 없는 id · 필수 문항 누락 · 모르는 status,
  test에서 옆 파일 없음 · partial(`score.run_meta`).
- **주 지표:** 정답 템플릿 결과와 같음(`cypher_exec.same`). 보조: 원자료 정답과 같음(종단 정확도) · Jaccard(집합 의도).
  그래프 천장(정답 결과 vs 원자료)은 gold 파일 값이다(모델과 무관).
- **거절 세트(4-3):** `out_of_scope`는 `NO_QUERY`만 정답. `other_ministry_law` · `missing_article`은 `NO_QUERY`, 또는 오류 없이
  실행된 빈 결과(0행 또는 모든 값 null) 쿼리로서 리터럴 조건을 만족하면 정답:
  - 법령명(2026-11-30 사용자 결정): 문자열 리터럴 하나가 **그 문항 법령의** 정식 이름 · 약칭을 부분 문자열로 품음(공백만
    정규화). 식약처 법령은 `refs.LawDict`에서 그 법령ID의 이름 · 약칭, 타 부처 법령은 슬롯 `label`. uid 리터럴은
    `law:<법령ID>` · `art:<법령ID>:`을 품으면 인정.
  - 조문 번호(`missing_article`): 정수 리터럴이 슬롯 번호와 같음, 또는 uid 리터럴 `art:<법령ID>:<번호>(-가지)`.
  - 구어체 짝은 원래(v1 계열) 문항의 슬롯으로 본다(4-3 242행).
- **실패(4-5 328행):** `truncated` · `format_error` · 로컬 `error`는 오답, API `error` · `policy_refusal`은 짝에서 뺌.
  실행 상태 `syntax_error` · `timeout` · `runtime_error` · `forbidden`은 오답. 본 문항에 `NO_QUERY`도 오답.
- **표:** 유형 · 의도 · 전체(Wilson), 학습 / held-out 의도(`schema/intents.yaml`), `heldout_law`(기술 통계), 종단 정확도,
  Jaccard 평균, 거절 종류별, 상태 · 실행 상태 · 200행 초과 · 재시도 수. `--compare 앞:뒤`는 짝 부트스트랩 차이 · 양측 정확
  McNemar(`score.compare`)와 어댑터 채택 조건(+10%p 이상 · p < 0.05) · 양자화 하한(−3%p 초과) 값.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "scripts"))
import cypher_exec as C  # noqa: E402
import prereg  # noqa: E402
import score as S  # noqa: E402

T2C_TYPES = ("T2", "T4-M1", "T4-M2", "T4-M3", "T4-M4", "T6")
REFUSAL = "T5"
ADOPT_DIFF, NONINF_LO = 0.10, -0.03
GOLD_DIR = ROOT / "data" / "runs" / "gold"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def heldout_intents() -> set[str]:
    import yaml
    return set(yaml.safe_load((ROOT / "schema" / "intents.yaml").read_text(encoding="utf-8"))["heldout_intents"])


# ---------------------------------------------------------------- 문항


def m4_ids(evalset: Path, split: str) -> set[str]:
    return {e["id"] for e in json.loads((evalset / "m4_resolved_t2c.json").read_text(encoding="utf-8"))[split]}


def t2c_items(evalset: Path, split: str) -> list[dict]:
    """본 Text2Cypher 문항: T2 · T4(M4는 m4_resolved_t2c 선택분) · T6."""
    keep = m4_ids(evalset, split)
    return [x for x in S.read_jsonl(evalset / f"{split}.jsonl")
            if x["type"] in T2C_TYPES and (x["type"] != "T4-M4" or x["id"] in keep)]


def refusal_items(evalset: Path, split: str) -> list[dict]:
    p = evalset / "refusal.jsonl"
    return [x for x in S.read_jsonl(p) if x["split"] == split] if p.exists() else []


def to_cmp(intent: str, v):
    """대조용 형태: 집합 의도는 집합, T2는 (성분 집합, 판정, 규칙 집합), T6은 숫자. `actual`의 튜플과 `extract` 결과 공용."""
    if v is None:
        return None
    if intent == C.T2:
        if isinstance(v, dict):
            return frozenset(v["ings"]), v["verdict"], frozenset(v["rules"])
        return frozenset(x for x in v[:2] if x is not None), v[2], frozenset(v[3])
    if intent.startswith("t6_"):
        return float(v)
    return frozenset(v)


def raw_answer(item: dict, m4: dict[str, list[str]]):
    """원자료 정답을 `extract` 정규형으로(천장 · 종단 정확도)."""
    from check_templates import expected
    if item["intent"] == "m4_citing_articles":
        return sorted(m4[item["id"]])
    e = expected(item, "eval")
    if item["intent"] == C.T2:
        return {"ings": sorted(e[:2]), "verdict": e[2], "rules": sorted(e[3])}
    if item["intent"].startswith("t6_"):
        return e
    return sorted(e)


# ---------------------------------------------------------------- gold


def build_gold(evalset: Path, run, counts: dict | None = None) -> dict:
    """run(query, params) -> canon rows. 정답 · 원자료 · 천장 · uid 종류. 템플릿 대조가 어긋나거나 종류 밖이면 중단."""
    from check_templates import CYPHER, actual
    templates = {p.stem: p.read_text(encoding="utf-8") for p in sorted(CYPHER.glob("*.cypher"))}
    out: dict = {"evalset": evalset.name, "evalset_test_sha256": sha256(evalset / "test.jsonl"),
                 "templates": {k: hashlib.sha256(v.encode("utf-8")).hexdigest() for k, v in templates.items()},
                 "items": {}}
    kinds: Counter = Counter()
    bad_actual, ceiling_bad = [], Counter()
    for split in ("test", "dev"):
        m4 = {e["id"]: e["answer"] for e in json.loads((evalset / "m4_resolved_t2c.json").read_text(encoding="utf-8"))[split]}
        for it in t2c_items(evalset, split):
            intent = it["intent"]
            rows = run(templates[intent], {k: v["uid"] for k, v in it["slots"].items()})
            g = C.extract(intent, rows)
            if to_cmp(intent, g) != to_cmp(intent, actual(intent, rows)):
                bad_actual.append(it["id"])
            if intent in C.KIND:
                for u in g:
                    kinds[intent, u.split(":", 1)[0] + ":"] += 1
            raw = raw_answer(it, m4)
            ok = C.same(intent, g, raw)
            if not ok:
                ceiling_bad[it["type"]] += 1
            out["items"][it["id"]] = {"split": split, "type": it["type"], "intent": intent, "gold": g, "raw": raw,
                                      "ceiling": ok}
    outside = sorted({k for k in kinds if k[1] not in C.KIND[k[0]]})
    if bad_actual or outside:
        raise SystemExit(f"정답 대조 실패: actual 불일치 {len(bad_actual)} {bad_actual[:5]}, 종류 밖 {outside}")
    out["kinds"] = {f"{i} {k}": n for (i, k), n in sorted(kinds.items())}
    out["ceiling_mismatch"] = dict(ceiling_bad)
    if counts is not None:
        out["graph_counts"] = counts
    return out


def cmd_gold(args) -> None:
    import graph_hash
    from check_templates import CYPHER, load_evalset

    from mfds.load import write
    ev = ROOT / args.evalset
    with write.driver() as drv:
        drv.verify_connectivity()

        def run(q: str, p: dict) -> list[dict]:
            r = C.execute(drv, q, p)
            if r["status"] != "ok" or r["over_limit"]:
                raise SystemExit(f"정답 템플릿 실행 실패: {r['status']} · 200행 초과 {r['over_limit']}")
            return r["rows"]

        with drv.session() as s:
            def read(q: str) -> list:
                return [tuple(r.values()) for r in s.run(q)]
            nodes, edges = write.counts(read)
            counts = {"nodes": dict(sorted(nodes.items())), "edges": dict(sorted(edges.items()))}
            templates = {p.stem: p.read_text(encoding="utf-8") for p in CYPHER.glob("*.cypher")}
            gh = graph_hash.result_hash(load_evalset(ev), templates, lambda q, p: [r.data() for r in s.run(q, p)], counts)
        data = build_gold(ev, run, counts)
    data["graph_hash"] = {"result": gh["total"], "counts": gh["counts"]}
    out = Path(args.out) if args.out else GOLD_DIR / f"t2c_gold_{ev.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    n = Counter((v["split"], v["type"]) for v in data["items"].values())
    print(f"# Text2Cypher 정답({ev.name}): " + ", ".join(f"{s} {sum(c for (sp, _), c in n.items() if sp == s)}"
                                                       for s in ("test", "dev")))
    for (sp, t), c in sorted(n.items()):
        print(f"  {sp}\t{t}\t{c}")
    print(f"- uid 종류: {data['kinds']}")
    print(f"- 그래프 천장 불일치(정답 결과 vs 원자료): {data['ceiling_mismatch'] or 0}")
    print(f"- 그래프 결과 해시 {gh['total'][:12]} · 건수 해시 {gh['counts'][:12]}")
    print(f"## 정답 파일 {out.relative_to(ROOT).as_posix() if out.is_relative_to(ROOT) else out}, sha256 {sha256(out)}")


# ---------------------------------------------------------------- 리터럴(거절 세트)


_STR = re.compile(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"")
_INT = re.compile(r"(?<![\w.$])\d+(?![\w.])")


def literals(query: str) -> tuple[list[str], list[int]]:
    """주석을 뗀 쿼리의 문자열 리터럴 · 정수 리터럴(문자열 안의 숫자는 정수로 세지 않음)."""
    q = C._COMMENT.sub(" ", query)
    strs = [m.group(1) if m.group(1) is not None else m.group(2) for m in _STR.finditer(q)]
    rest = _STR.sub(" ", q)
    return strs, [int(x) for x in _INT.findall(rest)]


def _ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def law_names(slot: dict, lawdict) -> set[str]:
    """그 문항 법령의 정식 이름 · 약칭(식약처 법령, LawDict) 또는 슬롯 이름(타 부처). 공백만 정규화."""
    names = {_ws(slot["label"])}
    uid = slot.get("uid")
    if uid and lawdict is not None:
        lid = uid.split(":", 1)[1]
        names |= {_ws(n) for n, v in lawdict.names.items() if v == lid}
        if lid in lawdict.title:
            names.add(_ws(lawdict.title[lid]))
    return names


def literal_ok(query: str, kind: str, slots: dict, lawdict) -> bool:
    strs, ints = literals(query)
    sl = slots["law_name"]
    lid = sl["uid"].split(":", 1)[1] if sl.get("uid") else None
    names = law_names(sl, lawdict)
    law_ok = any(n in _ws(s) for s in strs for n in names)
    if lid:
        law_ok = law_ok or any(f"law:{lid}" in s or f"art:{lid}:" in s for s in strs)
    if kind != "missing_article":
        return law_ok
    no = int(slots["article_no"]["label"])
    num_ok = no in ints or bool(lid and any(re.search(rf"art:{re.escape(lid)}:{no}(?:-\d+)?(?![\d-])", s) for s in strs))
    return law_ok and num_ok


# ---------------------------------------------------------------- 문항 채점


def _failed(rec: dict | None) -> tuple[str, bool]:
    """(상태, 짝에서 뺌). 기록이 없으면 error."""
    st = (rec or {}).get("status", "error")
    return st, st in S.API_DROP and (rec or {}).get("backend") == "api"


def score_item(item: dict, rec: dict | None, g: dict) -> dict | None:
    """본 문항. None이면 짝에서 뺄 문항(API 최종 실패 · 정책 거절)."""
    st, drop = _failed(rec)
    if drop:
        return None
    intent = item["intent"]
    ex = (rec or {}).get("exec") or {}
    out = {"status": st, "exec": ex.get("status"), "over_limit": bool(ex.get("over_limit")), "no_query": False}
    got = None
    if st == "ok":
        if rec.get("query") == C.NO_QUERY:
            out["no_query"] = True
        elif ex.get("status") == "ok":
            got = C.extract(intent, ex.get("rows") or [])
    out["main"] = int(C.same(intent, got, g["gold"]))
    out["e2e"] = int(C.same(intent, got, g["raw"]))
    if intent in C.KIND:
        out["jaccard"] = C.jaccard(got, g["gold"]) if got is not None else 0.0
    return out


def score_refusal(item: dict, rec: dict | None, v1: dict, lawdict) -> dict | None:
    """거절 세트 문항. `v1`은 슬롯 · 종류를 읽을 원래 문항(구어체면 orig_id의 문항)."""
    st, drop = _failed(rec)
    if drop:
        return None
    kind = v1["meta"]["kind"]
    ex = (rec or {}).get("exec") or {}
    q = (rec or {}).get("query")
    out = {"status": st, "exec": ex.get("status"), "kind": kind, "via": None}
    ok = 0
    if st == "ok":
        if q == C.NO_QUERY:
            ok, out["via"] = 1, "no_query"
        elif kind != "out_of_scope" and ex.get("status") == "ok" and C.is_empty(ex.get("rows") or []) \
                and literal_ok(q or "", kind, v1["slots"], lawdict):
            ok, out["via"] = 1, "empty"
    out["main"] = ok
    return out


# ---------------------------------------------------------------- 집계


def check(items: list[dict], runs: dict[str, dict[str, dict]], covered: dict[str, set[str] | None],
          excl: set[str]) -> None:
    ids = {x["id"] for x in items}
    for name, recs in runs.items():
        cov = covered.get(name)
        need = {x["id"] for x in items if x["id"] not in excl and (cov is None or x["type"] in cov)}
        bad = []
        if set(recs) - ids:
            bad.append(f"채점 대상에 없는 id {len(set(recs) - ids)}개")
        if need - set(recs):
            bad.append(f"필수 문항 누락 {len(need - set(recs))}개")
        st = Counter(str(r.get("status")) for r in recs.values() if r.get("status") not in S.STATUSES)
        if st:
            bad.append(f"모르는 status {dict(st)}")
        es = Counter(str((r.get("exec") or {}).get("status")) for r in recs.values()
                     if r.get("status") == "ok" and r.get("query") != C.NO_QUERY
                     and (r.get("exec") or {}).get("status") not in C.STATUSES)
        if es:
            bad.append(f"모르는 실행 상태 {dict(es)}")
        if bad:
            raise SystemExit(f"Text2Cypher 실행 {name}: " + ", ".join(bad))


def table(items: list[dict], recs: dict[str, dict], gold: dict, v1_refusal: dict[str, dict], lawdict,
          held: set[str], excl: set[str], seed: int, n_boot: int) -> dict:
    """한 구성의 표와 문항별 주 지표(비교용)."""
    groups: dict[str, list[dict]] = defaultdict(list)
    main: dict[str, dict[str, int]] = defaultdict(dict)
    dropped, status, exec_st, retries, over, via = Counter(), Counter(), Counter(), 0, 0, Counter()
    for it in items:
        if it["id"] in excl or it["id"] not in recs:
            continue
        rec = recs[it["id"]]
        retries += int(rec.get("retries") or 0)
        if it["type"] == REFUSAL:
            v1 = v1_refusal[it.get("orig_id", it["id"])]
            s = score_refusal(it, rec, v1, lawdict)
            if s is None:
                dropped[REFUSAL] += 1
                continue
            groups[f"거절 {s['kind']}"].append(s)
            groups["거절 전체"].append(s)
            main["거절 전체"][it["id"]] = s["main"]
            via[s["via"] or "오답"] += 1
        else:
            g = gold["items"][it.get("orig_id", it["id"])]
            s = score_item(it, rec, g)
            if s is None:
                dropped[it["type"]] += 1
                continue
            over += s["over_limit"]
            keys = [it["type"], it["intent"], "전체", "held-out 의도" if it["intent"] in held else "학습한 의도",
                    f"heldout_law={bool((it.get('meta') or {}).get('heldout_law'))}"]
            for k in keys:
                groups[k].append(s)
            for k in (it["type"], "전체"):
                main[k][it["id"]] = s["main"]
        status[s["status"]] += 1
        if s["status"] == "ok" and s.get("exec"):
            exec_st[s["exec"]] += 1
    tab: dict = {}
    for k, ss in sorted(groups.items()):
        row = {"main": S.ci01([s["main"] for s in ss])}
        if "e2e" in ss[0]:
            row["e2e"] = S.ci01([s["e2e"] for s in ss])
        jac = [s["jaccard"] for s in ss if s.get("jaccard") is not None]
        if jac:
            row["jaccard"] = S.ci_mean(jac, seed, n_boot)
        tab[k] = row
    tab["_status"], tab["_exec"], tab["_dropped"] = dict(status), dict(exec_st), dict(dropped)
    tab["_retries"], tab["_over_limit"], tab["_refusal_via"] = retries, over, dict(via)
    return {"table": tab, "main": main}


def compare_rows(a: dict, b: dict, seed: int, n_boot: int) -> dict:
    out = {}
    for k in sorted(set(a["main"]) & set(b["main"])):
        r = S.compare(a["main"][k], b["main"][k], seed, n_boot)
        r["adopt_rule"] = bool(r["diff"] >= ADOPT_DIFF and r["p"] < 0.05)   # 어댑터 B 채택(4-5 345행)
        r["noninf_rule"] = bool(r["lo"] > NONINF_LO)                         # 양자화 Text2Cypher 하한(4-5 360행)
        out[k] = r
    return out


def cmd_score(args) -> None:
    c = prereg.read_constants(ROOT)
    seed, n_boot = c["BOOTSTRAP_SEED"], c["BOOTSTRAP_N"]
    ev = ROOT / args.evalset
    gold = json.loads(Path(args.gold).read_text(encoding="utf-8"))
    if gold["evalset_test_sha256"] != sha256(ev / "test.jsonl"):
        raise SystemExit("정답 파일의 평가셋 해시가 채점 평가셋과 다름")
    v1_refusal = {x["id"]: x for x in refusal_items(ev, args.split)}
    if args.colloquial:
        items = S.load_colloquial(ev, args.split, ("t2c", "refusal"))
        items = [x for x in items if x["type"] == REFUSAL or x["orig_id"] in gold["items"]]
        cx = S.colloquial_exclusions(ev.parent, Path(args.colloquial_judgments), items) \
            if args.colloquial_judgments else {"ids": set()}
        excl = cx["ids"]
    else:
        items = t2c_items(ev, args.split) + list(v1_refusal.values())
        cx, excl = None, set()
    runs, covered = S.load_runs_meta(args.run, args.split)
    check(items, runs, covered, excl)
    lawdict = None
    if any(x["type"] == REFUSAL for x in items):
        from mfds.refs import LawDict
        lawdict = LawDict.from_snapshot(ROOT / "data" / "raw" / c["SNAPSHOT"])
    held = heldout_intents()
    res: dict = {"evalset": args.evalset, "split": args.split, "colloquial": bool(args.colloquial),
                 "gold_sha256": sha256(Path(args.gold)), "n_items": len(items),
                 "ceiling_mismatch": gold.get("ceiling_mismatch"),
                 "colloquial_exclusions": ({k: (sorted(v) if isinstance(v, set) else v) for k, v in cx.items()}
                                           if cx else None), "runs": {}}
    tabs = {}
    print(f"# Text2Cypher {args.evalset} {args.split}{' 구어체' if args.colloquial else ''}: 문항 {len(items):,}"
          f", 구어체 검수 제외 {len(excl)}, 그래프 천장 불일치 {gold.get('ceiling_mismatch') or 0}")
    for name, recs in runs.items():
        t = table(items, recs, gold, v1_refusal, lawdict, held, excl, seed, n_boot)
        tabs[name] = t
        res["runs"][name] = t["table"]
        tb = t["table"]
        print(f"## {name}: 상태 {tb['_status']}, 실행 {tb['_exec']}, 짝에서 뺌 {tb['_dropped']}, 재시도 {tb['_retries']}, "
              f"200행 초과 {tb['_over_limit']}")
        for k, row in tb.items():
            if k.startswith("_"):
                continue
            m = row["main"]
            extra = f" · 종단 {row['e2e']['value']:.3f}" if "e2e" in row else ""
            print(f"  {k}\t{m['value']:.3f} [{m['lo']:.3f}, {m['hi']:.3f}] n={m['n']}{extra}")
    cmp = {}
    for pair in args.compare or []:
        a, b = pair.split(":")
        cmp[pair] = compare_rows(tabs[a], tabs[b], seed, n_boot)
        r = cmp[pair].get("전체")
        if r:
            print(f"  {a} vs {b} 전체\t차이 {r['diff']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] p={r['p']:.4f} "
                  f"(n={r['n']}, 채택 조건 {r['adopt_rule']}, 하한 −3%p 초과 {r['noninf_rule']})")
    res["compare"] = cmp
    if args.out:
        Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
        print(f"## 결과 {args.out}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gold")
    g.add_argument("--evalset", default="eval/evalset/v1-r1")
    g.add_argument("--out")
    s = sub.add_parser("score")
    s.add_argument("--evalset", default="eval/evalset/v1-r1")
    s.add_argument("--split", default="test", choices=["test", "dev"])
    s.add_argument("--gold", required=True)
    s.add_argument("--run", action="append", required=True, help="이름=기록 jsonl[,기록 jsonl]")
    s.add_argument("--colloquial", action="store_true", help="구어체 짝(t2c · refusal 묶음)을 채점")
    s.add_argument("--colloquial-judgments", default="eval/colloquial_judgments.csv")
    s.add_argument("--compare", action="append", help="앞:뒤 (차이 = 앞 − 뒤)")
    s.add_argument("--out")
    args = ap.parse_args()
    (cmd_gold if args.cmd == "gold" else cmd_score)(args)


if __name__ == "__main__":
    main()
