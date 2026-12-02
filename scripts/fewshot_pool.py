"""기준선 few-shot(PREREG 4-6)의 학습 슬롯 풀과 예시 점검. 2주차 D3 초안, 정의는 `docs/finetune-data.md` 잠금 때 확정한다.

    python scripts/fewshot_pool.py pool   [--seed 20261202] [--out data/cache/fewshot/pool.json]
    python scripts/fewshot_pool.py verify [--examples configs/prompts/fewshot_examples.yaml]
    python scripts/fewshot_pool.py render [--examples ...] [--head configs/prompts/text2cypher_head.md] [--out configs/prompts/text2cypher.md]
    python scripts/fewshot_pool.py check-overlap [--examples ...] [--threshold 0.5]

## 학습 슬롯 풀(작업용 정의)
평가 · 구어체 · 거절 문항의 슬롯(dev · test 모두, `eval/evalset/v1-r1`), `eval/exclusion_ids.json`의 `slots` · `case` · `disposition` ·
`drug_disposition`에 없고, 의료기기법 계열(held-out 법, `Law.name`이 '의료기기법'으로 시작)이 아닌 노드다. dev 슬롯이 예시에 들어가면
dev 정확도가 부풀려지므로 dev도 뺀다. 의도마다 슬롯 하나를 시드 순서로 고르고, 정답 Cypher 템플릿 결과가 비지 않고 200행 이하인 것만 쓴다.

## 점검
- `verify`: 예시마다 프롬프트에 넣을 Cypher(속성 조회)와 정답 템플릿(`schema/eval_cypher/`, uid 파라미터)을 실제 그래프에 돌려
  `cypher_exec.extract` 결과가 같은지 본다(둘 다 비어 있지 않아야 함).
- `check-overlap`: 예시 문장의 문자 3-gram이 평가 문장(`schema/eval_questions/` 틀 · dev · test · 구어체 · 거절 문항)과 겹치는 비율의
  최댓값(예시 3-gram 중 한 평가 문장에 있는 비율의 최댓값). 슬롯 자리(`{…}`)는 빼고 계산한다. 임계값 이상이면 실패(문장을 다시 쓴다).
화면에는 건수 · 비율 · 예시 문장(학습용 문장이라 공개 가능)만 낸다.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

EVALSET = ROOT / "eval" / "evalset" / "v1-r1"
EXCL = ROOT / "eval" / "exclusion_ids.json"
TEMPLATES = ROOT / "schema" / "eval_cypher"
QUESTIONS = ROOT / "schema" / "eval_questions"
EX_DEFAULT = ROOT / "configs" / "prompts" / "fewshot_examples.yaml"
HEAD_DEFAULT = ROOT / "configs" / "prompts" / "text2cypher_head.md"
PROMPT_DEFAULT = ROOT / "configs" / "prompts" / "text2cypher.md"
POOL_DEFAULT = ROOT / "data" / "cache" / "fewshot" / "pool.json"

# 기준선 few-shot에 쓰는 평가 의도 8개(held-out m3 · m4 제외, PREREG 4-6)
INTENTS = ["t2_pair_contraindication", "m1_delegated_articles", "m2_case_ref_delegated", "m2_disposition_basis_delegated",
           "t6_dispositions_by_article", "t6_dispositions_by_industry_type", "t6_pair_rules_by_ingredient", "t6_delegated_count"]
HELDOUT_LAW_PREFIX = "의료기기법"
ROW_MAX = 200


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def eval_files() -> list[Path]:
    fs = [EVALSET / "dev.jsonl", EVALSET / "test.jsonl", EVALSET / "refusal.jsonl"]
    fs += sorted((EVALSET / "colloquial").glob("*.jsonl"))
    return [f for f in fs if f.exists()]


def eval_slot_values() -> set[str]:
    """모든 평가 · 구어체 · 거절 문항의 슬롯 uid · 값 + 제외 목록."""
    vals: set[str] = set()
    for f in eval_files():
        for x in read_jsonl(f):
            for s in (x.get("slots") or {}).values():
                if isinstance(s, dict) and s.get("uid") is not None:
                    vals.add(str(s["uid"]))
    ex = json.loads(EXCL.read_text(encoding="utf-8"))
    for e in ex.get("slots", []):
        vals.update(str(v) for v in e["slots"].values())
    vals.update("case:" + str(c) for c in ex.get("case", []))
    vals.update("disp:food:" + str(c) for c in ex.get("disposition", []))
    vals.update(str(c) for c in ex.get("drug_disposition", []))
    return vals


def eval_pairs() -> set[tuple[str, str]]:
    """(업종, 처분 유형) 값 쌍."""
    out = set()
    for f in eval_files():
        for x in read_jsonl(f):
            s = x.get("slots") or {}
            if "industry" in s and "disp_type" in s:
                out.add((str(s["industry"]["uid"]), str(s["disp_type"]["uid"])))
    return out


def eval_sentences() -> list[str]:
    s = []
    for f in eval_files():
        for x in read_jsonl(f):
            for k in ("question", "question_unmasked", "question_law_masked"):
                if x.get(k):
                    s.append(x[k])
    for f in QUESTIONS.glob("*.yaml"):
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        for it in d.get("intents", []):
            s += it.get("templates", [])
        for k, v in d.items():  # 다른 구조(거절 주제 등)의 문자열도 모은다
            if isinstance(v, list):
                s += [x for x in v if isinstance(x, str)]
    return s


# ---------------------------------------------------------------- 학습 슬롯 풀


def driver():
    from mfds.load import write
    return write.driver()


def q(drv, cypher: str, **params) -> list[dict]:
    with drv.session() as s:
        return [dict(r) for r in s.run(cypher, **params)]


def run_template(drv, intent: str, params: dict) -> list[dict]:
    import cypher_exec as C
    ex = C.execute(drv, (TEMPLATES / f"{intent}.cypher").read_text(encoding="utf-8"), params)
    if ex["status"] != "ok":
        raise SystemExit(f"{intent} 템플릿 실행 실패: {ex['status']} {ex['error']}")
    return ex["rows"]


def template_ok(drv, intent: str, params: dict) -> bool:
    import cypher_exec as C
    rows = run_template(drv, intent, params)
    got = C.extract(intent, rows)
    if intent.startswith("t6_"):
        return got is not None and got > 0
    if intent == C.T2:
        return bool(got["rules"])
    return 0 < len(got) <= ROW_MAX


def label_article(a: dict) -> str:
    n = f"제{a['number']}조" + (f"의{a['branch']}" if a["branch"] else "")
    return f"{a['law']} {n}"


def candidates(drv, intent: str, taken: set[str], pairs: set[tuple[str, str]]) -> list[dict]:
    """의도별 후보 슬롯(순서는 시드로 섞기 전). taken = 제외할 값."""
    heldout = f"NOT l.name STARTS WITH '{HELDOUT_LAW_PREFIX}'"
    if intent == "t2_pair_contraindication":
        rows = q(drv, """MATCH (a:Ingredient)<-[:INVOLVES]-(:DurRule {type:'pair'})-[:INVOLVES]->(b:Ingredient)
                         WHERE a.uid < b.uid AND NOT a.name CONTAINS '+' AND NOT b.name CONTAINS '+'
                         RETURN DISTINCT a.uid AS a, b.uid AS b, a.name AS an, b.name AS bn""")
        return [{"slots": {"ing_a": r["a"], "ing_b": r["b"]}, "names": {"ing_a": r["an"], "ing_b": r["bn"]}}
                for r in rows if r["a"] not in taken and r["b"] not in taken]
    if intent in ("m1_delegated_articles", "t6_delegated_count"):
        rows = q(drv, f"""MATCH (l:Law {{kind:'법률'}})-[:HAS_ARTICLE]->(s:Article)-[:DELEGATES_TO]->(:Article)<-[:HAS_ARTICLE]-(:Law {{kind:'대통령령'}})
                          WHERE {heldout}
                          RETURN DISTINCT s.uid AS uid, l.name AS law, s.number AS number, s.branch AS branch""")
        return [{"slots": {"article": r["uid"], **({"target_kind": "대통령령"} if intent.startswith("m1") else {})},
                 "article": r} for r in rows if r["uid"] not in taken]
    if intent == "m2_case_ref_delegated":
        rows = q(drv, """MATCH (c:Case)-[ref:REFERENCES {source:'field'}]->(x)
                         WHERE coalesce(ref.historical,false)=false AND c.court IS NOT NULL AND c.case_no IS NOT NULL
                         RETURN DISTINCT c.uid AS uid, c.court AS court, c.case_no AS case_no""")
        return [{"slots": {"case": r["uid"]}, "case": r} for r in rows if r["uid"] not in taken]
    if intent == "m2_disposition_basis_delegated":
        rows = q(drv, """MATCH (d:Disposition {source:'food'})
                         WITH d.violation_text AS v, collect(d.uid) AS uids
                         WHERE size(uids)=1 AND v IS NOT NULL AND size(v) <= 80 AND NOT v CONTAINS '\\n' AND NOT v CONTAINS "'"
                         RETURN uids[0] AS uid, v""")
        return [{"slots": {"disposition": r["uid"]}, "text": r["v"]} for r in rows if r["uid"] not in taken]
    if intent == "t6_dispositions_by_article":
        rows = q(drv, f"""MATCH (l:Law)-[:HAS_ARTICLE]->(t:Article)
                          WHERE {heldout} AND EXISTS {{ MATCH (:Disposition {{source:'food'}})-[:BASED_ON]->(t) }}
                          RETURN DISTINCT t.uid AS uid, l.name AS law, t.number AS number, t.branch AS branch""")
        return [{"slots": {"article": r["uid"]}, "article": r} for r in rows if r["uid"] not in taken]
    if intent == "t6_dispositions_by_industry_type":
        rows = q(drv, """MATCH (d:Disposition {source:'food'}) WHERE d.industry IS NOT NULL AND d.type IS NOT NULL
                         RETURN d.industry AS industry, d.type AS disp_type, count(d) AS n""")
        return [{"slots": {"industry": r["industry"], "disp_type": r["disp_type"]}}
                for r in rows if (r["industry"], r["disp_type"]) not in pairs
                and r["industry"] not in taken and r["disp_type"] not in taken]
    if intent == "t6_pair_rules_by_ingredient":
        rows = q(drv, """MATCH (x:Ingredient)<-[:INVOLVES]-(:DurRule {type:'pair'}) WHERE NOT x.name CONTAINS '+'
                         RETURN DISTINCT x.uid AS uid, x.name AS name""")
        return [{"slots": {"ingredient": r["uid"]}, "names": {"ingredient": r["name"]}} for r in rows if r["uid"] not in taken]
    raise SystemExit(f"모르는 의도 {intent}")


def template_params(intent: str, slots: dict) -> dict:
    return dict(slots)


def cmd_pool(a) -> None:
    taken = eval_slot_values()
    pairs = eval_pairs()
    rng = random.Random(a.seed)
    drv = driver()
    chosen, used = {}, set(taken)
    for intent in INTENTS:
        cands = candidates(drv, intent, used, pairs)
        n0 = len(cands)
        rng.shuffle(cands)
        pick = None
        for c in cands:
            if any(v in used for v in c["slots"].values() if isinstance(v, str) and v != "대통령령"):
                continue
            if template_ok(drv, intent, template_params(intent, c["slots"])):
                pick = c
                break
        if pick is None:
            raise SystemExit(f"{intent}: 조건에 맞는 학습 슬롯 없음(후보 {n0})")
        chosen[intent] = {**pick, "candidates": n0}
        used.update(v for v in pick["slots"].values() if isinstance(v, str))
        print(f"{intent}: 후보 {n0}, 선택 {json.dumps(pick['slots'], ensure_ascii=False)}")
    drv.close()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"seed": a.seed, "excluded_values": len(taken), "slots": chosen}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="\n")
    print(f"제외 값 {len(taken)}개, 풀 선택 {len(chosen)}개 → {out}")


# ---------------------------------------------------------------- 예시 점검 · 프롬프트 만들기


def load_examples(p: Path) -> list[dict]:
    return yaml.safe_load(p.read_text(encoding="utf-8"))["examples"]


def cmd_verify(a) -> None:
    import cypher_exec as C
    drv = driver()
    bad = 0
    for ex in load_examples(Path(a.examples)):
        intent = ex["intent"]
        want = C.extract(intent, run_template(drv, intent, ex["template_params"]))
        got_ex = C.execute(drv, ex["cypher"], None)
        got = C.extract(intent, got_ex["rows"]) if got_ex["status"] == "ok" else None
        empty = want in (None, [], 0) if not isinstance(want, dict) else not want["rules"]
        ok = got_ex["status"] == "ok" and C.same(intent, got, want) and not empty
        bad += not ok
        n = (len(want) if isinstance(want, list) else want if not isinstance(want, dict) else len(want["rules"]))
        print(f"{'OK ' if ok else 'BAD'} {intent}: 상태 {got_ex['status']}, 정답 크기 {n}")
    drv.close()
    if bad:
        raise SystemExit(f"{bad}개 예시가 정답 템플릿과 다름")


def cmd_render(a) -> None:
    head = Path(a.head).read_text(encoding="utf-8").rstrip("\n")
    parts = [head, "", "## 예시"]
    for i, ex in enumerate(load_examples(Path(a.examples)), 1):
        question = ex["question_frame"].format(**ex["fill"]).strip()
        parts += ["", f"질문: {question}", "```cypher", ex["cypher"].strip(), "```"]
    out = Path(a.out)
    out.write_text("\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    print(f"예시 {i}개 → {out}")


def grams(s: str, n: int = 3) -> set[str]:
    s = re.sub(r"\s+", "", s)
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def cmd_overlap(a) -> None:
    sents = [(s, grams(s)) for s in eval_sentences()]
    bad = 0
    for ex in load_examples(Path(a.examples)):
        frame = re.sub(r"\{[^}]*\}", "", ex["question_frame"])  # 슬롯 자리를 뺀 틀
        g = grams(frame)
        if not g:
            continue
        best, who = 0.0, ""
        for s, gs in sents:
            r = len(g & gs) / len(g)
            if r > best:
                best, who = r, s
        flag = best >= a.threshold
        bad += flag
        print(f"{'BAD' if flag else 'OK '} {ex['intent']}: 최대 겹침 {best:.2f}")
    if bad:
        raise SystemExit(f"{bad}개 예시 문장이 평가 문장과 {a.threshold} 이상 겹침")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pool")
    p.add_argument("--seed", type=int, default=20261202)
    p.add_argument("--out", default=str(POOL_DEFAULT))
    for name in ("verify", "render", "check-overlap"):
        s = sub.add_parser(name)
        s.add_argument("--examples", default=str(EX_DEFAULT))
        if name == "render":
            s.add_argument("--head", default=str(HEAD_DEFAULT))
            s.add_argument("--out", default=str(PROMPT_DEFAULT))
        if name == "check-overlap":
            s.add_argument("--threshold", type=float, default=0.5)
    a = ap.parse_args()
    {"pool": cmd_pool, "verify": cmd_verify, "render": cmd_render, "check-overlap": cmd_overlap}[a.cmd](a)


if __name__ == "__main__":
    main()
