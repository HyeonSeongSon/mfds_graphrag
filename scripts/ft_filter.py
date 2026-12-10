"""어댑터 B 학습 데이터 D2 도구: 의도 표현 규칙 · 필터 · 코드 오타 · 근접 중복 · no_query 비율 · 표본 100 · 카드.

AMENDMENTS 24 (6): D2 코드는 이 파일에 따로 두어 24가 고정한 도구 해시(ft_data.py 등)가 바뀌지 않는다.
ft_data.py는 import만 한다. D2 규칙은 전환 판정에 쓰지 않으므로 AMENDMENTS 대상이 아니며, 고치면
docs/week3-notes.md와 data/ft/card.md에 적는다(24 (9), D1 플랜 558 · 599행).

순서(D1 플랜 881행 + D2 플랜): selfcheck → fp-test → run(filter → typo → dedup → no_query 비율) → sample → card.
mfds-graphrag 환경, Neo4j 켬. 화면 · 카드 · notes에는 건수만 낸다(처분 위반 문구는 git 밖 파일에만).
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))

import ft_data as D  # noqa: E402

OUT = D.OUT
FINAL = OUT / "train_final.jsonl"
STATS = OUT / "d2_stats.json"
SAMPLE_SHEET = OUT / "d2_sample.csv"
SAMPLE_IDS = OUT / "d2_sample_ids.json"
SAMPLE_JUDGMENTS = ROOT / "eval" / "ft_d2_sample_judgments.csv"
CARD = OUT / "card.md"
COLLOQUIAL_DEV = ROOT / "eval" / "evalset" / "v1-r1" / "colloquial" / "dev.jsonl"
COLLOQUIAL_STRINGS = ROOT / "eval" / "evalset" / "v1" / "colloquial" / "strings.json"  # 잠긴 finetune-data 4절 경로

TYPO_SHARE = 0.15          # 24 (2) "통과 문장 약 15%"
NQ_HI, NQ_LO, NQ_TARGET = 0.11, 0.09, 0.10   # 24 (2) no_query 비율
INTENT_DROP_WARN = 0.30    # D1 플랜 599행: 의도별 intent_* 탈락률 30% 초과면 규칙 재검토
SAMPLE_PER_INTENT, SAMPLE_N = 4, 100
SAMPLE_COLS = ("sample_id", "의도", "원문", "문장", "슬롯 보존(O/X)", "뜻 달라짐(O/X)", "메모")

# ---------------------------------------------------------------- 의도 표현 규칙(D1 플랜 572 ~ 594행)

COUNT_INTENTS = frozenset({"t6_dispositions_by_article", "t6_dispositions_by_industry_type", "t6_pair_rules_by_ingredient",
                           "t6_delegated_count", "dispositions_count_by_industry"})
COUNT_WORDS = ("몇건", "몇개", "몇가지", "몇번", "몇차례", "세어", "건수", "개수", "조문수", "규칙수", "얼마나")
LIST_BAD_WORDS = ("몇건", "몇개", "몇가지", "건수", "개수")

# DUR 유형: 필수(넓은 목록) · 금지(좁은 목록)
DUR_BROAD = {"병용": ("병용", "함께", "같이", "동시에", "섞어"),
             "임부": ("임신", "임부", "임산부"),
             "연령": ("연령", "나이", "몇살", "소아", "어린이", "아이", "아기")}
DUR_NARROW = {"병용": ("병용",), "임부": ("임부", "임신", "임산부"), "연령": ("연령", "소아", "어린이")}
DUR_TYPE = {"t6_pair_rules_by_ingredient": "병용", "age_limit_of_ingredient": "연령",
            "pregnancy_grade_of_ingredient": "임부", "t2_pair_contraindication": "병용"}
DUR_FORBID_ONLY = frozenset({"t2_pair_contraindication"})   # 동결 few-shot 틀에 병용 필수어가 없음(D1 플랜 576행)
AGE_NUM = re.compile(r"[0-9]\s*세")                         # "세"는 숫자 뒤에서만(‘자세히’ 오탐 방지)

# 하위 법령 범위
SUB_A, SUB_B = re.compile(r"시행령|대통령령"), re.compile(r"시행규칙|총리령")
BOTH_INTENTS = frozenset({"m2_disposition_basis_delegated", "t6_delegated_count", "law_decree_and_rule"})
DECREE_ONLY = frozenset({"m2_case_ref_delegated"})

# 방향 규칙
CITED_BAD = re.compile(r"어디|곳|데가")
CITED_OK = (re.compile(r"<S>\s*(?:이|가|은|는|에서는|에서)\s.*?(?:(?:인용|참조|언급)\s*(?:하|한|해|했|합|함)|(?:가져다|끌어다)\s*(?:쓰|쓴|썼|써))"),
            re.compile(r"<S>\s*에서?\s*(?:인용|언급)\s*(?:된|되)"))
PARENT_BAD = (re.compile(r"<S>\s*(?:이|가|은|는|에서|의)?\s*(?:위임한|위임하는|위임하고|위임해|위임했|맡긴|맡기는|넘긴|넘기는)"),
              re.compile(r"<S>\s*에서\s*정한"),
              re.compile(r"하위\s*(?:법령|조문|규정|규칙)"))
COMBO_BAD = re.compile(r"<S>\s*(?:이|가|을|를)?\s*(?:들어간|들어가는|들어\s*있는|포함된|포함되는|포함한|포함하는|함유된|섞인)\s*"
                       r"(?:복합제|제품|약|의약품)")


def _has(ns: str, words) -> bool:
    return any(w in ns for w in words)


def _dur_hit(masked: str, ns: str, words) -> bool:
    return _has(ns, words) or ("몇살" in words and AGE_NUM.search(masked) is not None)


def intent_codes(intent: str, masked: str) -> list[str]:
    """슬롯을 <S>로 가린 문장에 의도 표현 규칙을 적용한다. 돌려주는 코드: intent_return · intent_dur ·
    intent_direction · intent_scope. no_query는 적용하지 않는다."""
    if intent == "no_query":
        return []
    ns = D.nospace(masked)
    out = []
    # 반환 종류
    if intent in COUNT_INTENTS:
        if not _has(ns, COUNT_WORDS):
            out.append("intent_return")
    elif _has(ns, LIST_BAD_WORDS):
        out.append("intent_return")
    # DUR 유형
    t = DUR_TYPE.get(intent)
    if t:
        need = intent not in DUR_FORBID_ONLY and not _dur_hit(masked, ns, DUR_BROAD[t])
        bad = any(_has(ns, DUR_NARROW[o]) for o in DUR_NARROW if o != t)
        if need or bad:
            out.append("intent_dur")
    elif intent == "dur_rules_of_ingredient":
        k = sum(_has(ns, w) for w in DUR_NARROW.values())
        if k in (1, 2):
            out.append("intent_dur")
    # 방향 규칙
    if intent == "articles_cited_by_article":
        if CITED_BAD.search(masked) or not any(p.search(masked) for p in CITED_OK):
            out.append("intent_direction")
    elif intent == "parent_act_article":
        if any(p.search(masked) for p in PARENT_BAD):
            out.append("intent_direction")
    elif intent == "combination_components":
        if COMBO_BAD.search(masked):
            out.append("intent_direction")
    # 하위 법령 범위
    a, b = bool(SUB_A.search(masked)), bool(SUB_B.search(masked))
    if intent in BOTH_INTENTS and a != b:
        out.append("intent_scope")
    elif intent in DECREE_ONLY and (not a or b):
        out.append("intent_scope")
    return out


# ---------------------------------------------------------------- 공용


def sha12(p: Path) -> str:
    return D.file_sha(p)[:12]


def sentence_all_codes(chk: D.SlotCheck, row: dict, q: str, g) -> list[str]:
    """바꿔 쓰기 문장 한 개의 탈락 코드 전부(24 (9) 목록: 슬롯 · 길이 · 원문 동일 · mask · 의도 표현 다섯 가지)."""
    c = D.sentence_codes(chk, row, q)
    return sorted(set(c["slot"] + c["other"] + intent_codes(row["intent"], D.mask_sentence(q, row, g))))


def selfcheck_rows(base: list[dict], g) -> dict[str, list[str]]:
    """원문 자가 검사: 원문(기본 문장)에 의도 표현 규칙을 돌린 실패 {id: codes}."""
    fails = {}
    for r in base:
        c = intent_codes(r["intent"], D.mask_sentence(r["question"], r, g))
        if c:
            fails[r["id"]] = c
    return fails


# ---------------------------------------------------------------- 오타(PLAN C1 756행, 24 (2), 슬롯 밖만: 12-10 사용자 결정)

H0, H1 = 0xAC00, 0xD7A3
VOWEL_SWAP = {1: 5, 5: 1, 3: 7, 7: 3, 11: 10, 10: 15, 15: 10}   # ㅐ↔ㅔ · ㅒ↔ㅖ · ㅚ→ㅙ · ㅙ↔ㅞ
JONG_SS, JONG_S = 20, 19                                       # ㅆ → ㅅ


def is_hangul(c: str) -> bool:
    return H0 <= ord(c) <= H1


def syl_parts(c: str) -> tuple[int, int, int]:
    x = ord(c) - H0
    return x // 588, (x % 588) // 28, x % 28


def syl(cho: int, jung: int, jong: int) -> str:
    return chr(H0 + cho * 588 + jung * 28 + jong)


def typo_candidates(s: str) -> list[tuple[int, str, str]]:
    """(위치, 연산, 새 글자; 삭제면 '') 후보. 한글 음절만, 편집 거리 1."""
    out = []
    for i, c in enumerate(s):
        if not is_hangul(c):
            continue
        cho, jung, jong = syl_parts(c)
        word_len = 1
        j = i - 1
        while j >= 0 and is_hangul(s[j]):
            word_len += 1
            j -= 1
        j = i + 1
        while j < len(s) and is_hangul(s[j]):
            word_len += 1
            j += 1
        if word_len >= 2:
            out.append((i, "drop", ""))
        if jong:
            out.append((i, "jong_drop", syl(cho, jung, 0)))
        if jong == JONG_SS:
            out.append((i, "jong_swap", syl(cho, jung, JONG_S)))
        if jung in VOWEL_SWAP:
            out.append((i, "vowel", syl(cho, VOWEL_SWAP[jung], jong)))
    return out


def apply_typo(s: str, pos: int, new: str) -> str:
    return s[:pos] + new + s[pos + 1:]


def make_typo(s: str, row: dict, chk: D.SlotCheck | None, g, rng: random.Random) -> dict | None:
    """슬롯 밖 한글 음절 하나에 오타. 확인: 가린 문장의 <S> 수가 같고 가린 문장이 바뀌었으며(오타가 가림 밖),
    슬롯 검사 결과가 그대로다. 맞는 후보가 없으면 None."""
    cands = typo_candidates(s)
    rng.shuffle(cands)
    m0 = D.mask_sentence(s, row, g)
    slot0 = chk.check(row["intent"], row["slots"], row["forms"], s) if chk and row["intent"] != "no_query" else []
    for pos, op, new in cands[:60]:
        t = apply_typo(s, pos, new)
        m1 = D.mask_sentence(t, row, g)
        if m1.count("<S>") != m0.count("<S>") or m1 == m0:
            continue
        if chk and row["intent"] != "no_query" and chk.check(row["intent"], row["slots"], row["forms"], t) != slot0:
            continue
        return {"question": t, "typo": {"pos": pos, "orig": s[pos], "new": new, "op": op}}
    return None


# ---------------------------------------------------------------- 근접 중복(PREREG 4-4, finetune-data 4절)


def eval_targets() -> tuple[dict[str, str], dict]:
    """비교 대상 {키: 가린 문장}과 출처별 건수. 구어체 strings.json(v1)은 v1-r1 구어체 jsonl 문장과 같은 집합이라
    jsonl 쪽 슬롯으로 가린 문장을 쓰고, jsonl에 없는 문장만 가리지 않은 채 더한다."""
    items = D.eval_items_masked()
    targets = {f"e{i}": t for i, t in enumerate(items)}
    info = {"eval_items": len(items)}
    raw_colloquial = set()
    for f in sorted((ROOT / "eval" / "evalset" / "v1-r1" / "colloquial").glob("*.jsonl")):
        raw_colloquial |= {x["question"] for x in D.read_jsonl(f) if x.get("question")}
    extra = 0
    if COLLOQUIAL_STRINGS.exists():
        js = json.loads(COLLOQUIAL_STRINGS.read_text(encoding="utf-8"))
        texts = [x["text"] if isinstance(x, dict) else x for x in (js.values() if isinstance(js, dict) else js)]
        for t in texts:
            if isinstance(t, str) and t not in raw_colloquial:
                targets[f"s{extra}"] = t
                extra += 1
        info["strings_json"] = len(texts)
        info["strings_json_not_in_jsonl"] = extra
    else:
        info["strings_json"] = 0
    tmpl = [D.mask_slots(s) for s in D.eval_strings_recursive()]
    for i, t in enumerate(tmpl):
        targets[f"q{i}"] = t
    info["eval_question_templates"] = len(tmpl)
    return targets, info


def near_dup_ids(train_masked: dict[str, list[str]], targets: dict[str, str]) -> set[str]:
    """train_masked: {학습 행 id: [가린 문장(오타 전), 가린 문장(오타 뒤)…]}. 하나라도 평가 쪽과 Jaccard ≥ 0.8이면 그 id."""
    from grouping import NearDup
    texts = dict(targets)
    keys = {}
    for rid, ms in train_masked.items():
        for k, m in enumerate(ms):
            key = f"T{k}|{rid}"
            texts[key] = m
            keys[key] = rid
    nd = NearDup(texts)
    hit = set()
    for key, rid in keys.items():
        if rid in hit:
            continue
        if any(not j.startswith("T") for j in nd.similar(key)):
            hit.add(rid)
    return hit


# ---------------------------------------------------------------- 파이프라인


def build_rows(base: list[dict], got: dict[str, dict], chk, g, per: int) -> tuple[list[dict], dict]:
    """filter: 원문은 남기고, 바꿔 쓰기 문장에만 24 (9) 목록을 적용한다."""
    rows, st = [], {"originals": 0, "received_originals": 0, "paraphrases_received": 0, "short_originals": 0,
                    "zero_originals": 0, "not_received": 0, "drop_by_code": Counter(), "drop_sentences": 0,
                    "per_intent": defaultdict(Counter)}
    for r in sorted(base, key=lambda x: x["id"]):
        st["originals"] += 1
        pi = st["per_intent"][r["intent"]]
        pi["originals"] += 1
        rows.append({"id": r["id"], "intent": r["intent"], "question": r["question"], "target": r["cypher"],
                     "split": r["split"], "source": "original", "orig_id": r["id"], "typo": None})
        rec = got.get(r["id"])
        if rec is None:
            st["not_received"] += 1
            continue
        st["received_originals"] += 1
        qs = [q for q in (rec.get("questions") or [])[:per] if isinstance(q, str)]
        if not qs:
            st["zero_originals"] += 1
        elif len(qs) < per:
            st["short_originals"] += 1
        for j, q in enumerate(qs):
            st["paraphrases_received"] += 1
            pi["received"] += 1
            codes = sentence_all_codes(chk, r, q, g)
            if codes:
                st["drop_sentences"] += 1
                pi["dropped"] += 1
                if any(c.startswith("intent_") for c in codes):
                    pi["intent_dropped"] += 1
                for c in codes:
                    st["drop_by_code"][c] += 1
                    pi[f"code:{c}"] += 1
                continue
            pi["kept"] += 1
            rows.append({"id": f"{r['id']}#p{j}", "intent": r["intent"], "question": q, "target": r["cypher"],
                         "split": r["split"], "source": "paraphrase", "orig_id": r["id"], "typo": None})
    return rows, st


def apply_typos(rows: list[dict], by_id: dict[str, dict], chk, g, seed) -> dict:
    """필터를 통과한 학습 문장 전체에서 약 15%를 시드로 골라 슬롯 밖에 오타 하나. 문장 수는 늘리지 않는다."""
    rng = random.Random(f"{seed}:typo")
    ids = sorted(r["id"] for r in rows)
    pick = set(rng.sample(ids, round(len(ids) * TYPO_SHARE))) if ids else set()
    done, none = 0, 0
    for r in rows:
        if r["id"] not in pick:
            continue
        res = make_typo(r["question"], by_id[r["orig_id"]], chk, g, random.Random(f"{seed}:typo:{r['id']}"))
        if res is None:
            none += 1
            continue
        r["question_before_typo"] = r["question"]
        r["question"], r["typo"] = res["question"], res["typo"]
        done += 1
    return {"picked": len(pick), "applied": done, "no_position": none}


def dedup(rows: list[dict], by_id: dict[str, dict], g, targets: dict[str, str]) -> tuple[list[dict], dict]:
    """평가 문항과 근접 중복인 학습 문장을 문장 단위로 뺀다. 오타 전 · 뒤 둘 다 비교."""
    tm = {}
    for r in rows:
        base_row = by_id[r["orig_id"]]
        qs = [r["question"]] + ([r["question_before_typo"]] if r.get("question_before_typo") else [])
        tm[r["id"]] = [D.mask_sentence(q, base_row, g) for q in qs]
    hit = near_dup_ids(tm, targets)
    kept = [r for r in rows if r["id"] not in hit]
    removed = [r for r in rows if r["id"] in hit]
    orig_removed = {r["orig_id"] for r in removed if r["source"] == "original"}
    para_left = {r["orig_id"] for r in kept if r["source"] == "paraphrase"}
    return kept, {"removed": len(removed), "removed_original": len(orig_removed),
                  "removed_paraphrase": sum(r["source"] == "paraphrase" for r in removed),
                  "originals_removed_paraphrases_kept": len(orig_removed & para_left),
                  "by_intent": dict(Counter(r["intent"] for r in removed))}


def trim_no_query(rows: list[dict], seed) -> tuple[list[dict], dict]:
    """24 (2): 근접 중복 뒤 no_query가 11% 초과면 no_query 바꿔 쓰기를 시드 순서로 줄여 10%로(원문은 남김),
    9% 미만이면 그대로 두고 카드에 적는다."""
    nq = [r for r in rows if r["intent"] == "no_query"]
    other = len(rows) - len(nq)
    share = len(nq) / len(rows) if rows else 0.0
    info = {"before": len(nq), "share_before": round(share, 4), "removed": 0}
    if share > NQ_HI:
        keep_n = int(NQ_TARGET * other / (1 - NQ_TARGET))
        paras = sorted(r["id"] for r in nq if r["source"] == "paraphrase")
        n_orig = len(nq) - len(paras)
        k = max(0, len(nq) - max(keep_n, n_orig))
        random.Random(f"{seed}:noquery_trim").shuffle(paras)
        drop = set(paras[:k])
        rows = [r for r in rows if r["id"] not in drop]
        info["removed"] = len(drop)
    elif share < NQ_LO:
        info["below_low"] = True
    nq2 = sum(r["intent"] == "no_query" for r in rows)
    info["after"] = nq2
    info["share_after"] = round(nq2 / len(rows), 4) if rows else 0.0
    return rows, info


def link_check(rows: list[dict], by_id: dict[str, dict]) -> None:
    """최종 행마다 intent · target · split이 base[orig_id]와 같아야 한다(orig_id를 잘못 이으면 멈춤)."""
    bad = Counter()
    for r in rows:
        b = by_id.get(r["orig_id"])
        if b is None:
            bad["missing_orig"] += 1
        elif (r["intent"], r["target"], r["split"]) != (b["intent"], b["cypher"], b["split"]):
            bad["mismatch"] += 1
    if bad:
        raise SystemExit(f"연결 검사 중단: {dict(bad)}")


def pipeline(base: list[dict], got: dict[str, dict], g, per: int, seed, targets: dict[str, str], spec: dict | None = None,
             do_guard: bool = True) -> tuple[list[dict], dict]:
    """filter → typo → dedup → no_query 비율(이 순서 고정, D2 플랜). 원문 자가 검사가 100%가 아니면 멈춘다."""
    by_id = {r["id"]: r for r in base}
    fails = selfcheck_rows(base, g)
    if fails:
        raise SystemExit(f"원문 자가 검사 실패 {len(fails)}건 — selfcheck로 원인을 본 뒤 규칙을 고친다: "
                         f"{dict(Counter(c for v in fails.values() for c in v))}")
    chk = D.SlotCheck(g)
    stages = []
    rows, st = build_rows(base, got, chk, g, per)
    stages.append("filter")
    st["typo"] = apply_typos(rows, by_id, chk, g, seed)
    stages.append("typo")
    rows, st["dedup"] = dedup(rows, by_id, g, targets)
    stages.append("dedup")
    rows, st["no_query"] = trim_no_query(rows, seed)
    stages.append("no_query")
    link_check(rows, by_id)
    if do_guard:
        D.guard([D.as_sample(by_id[o]) for o in sorted({r["orig_id"] for r in rows})], spec or D.load_spec(), None, g)
    st["stages"] = stages
    st["final"] = {"total": len(rows), "train": sum(r["split"] == "train" for r in rows),
                   "val": sum(r["split"] == "val" for r in rows),
                   "original": sum(r["source"] == "original" for r in rows),
                   "paraphrase": sum(r["source"] == "paraphrase" for r in rows),
                   "typo": sum(r["typo"] is not None for r in rows),
                   "by_intent": dict(sorted(Counter(r["intent"] for r in rows).items()))}
    return rows, st


def intent_rates(st: dict) -> dict[str, float]:
    return {k: round(v["intent_dropped"] / v["received"], 4) for k, v in sorted(st["per_intent"].items()) if v["received"]}


def jsonable(st: dict) -> dict:
    out = json.loads(json.dumps(st, default=lambda x: dict(x)))
    out["per_intent"] = {k: dict(v) for k, v in st["per_intent"].items()}
    return out


# ---------------------------------------------------------------- 명령


def cmd_selfcheck(a) -> None:
    base = D.read_jsonl(OUT / "base_paraphrase.jsonl")
    g = D.load_graph()
    try:
        fails = selfcheck_rows(base, g)
    finally:
        g.drv.close()
    by = Counter(r["intent"] for r in base if r["id"] in fails)
    print(f"원문 자가 검사: 통과 {len(base) - len(fails)}/{len(base)}" + (f", 실패 의도별 {dict(by)}" if fails else ""))
    if fails:
        print("실패 코드:", dict(Counter(c for v in fails.values() for c in v)))
        print("실패 id(앞 20):", sorted(fails)[:20])
        raise SystemExit(1)


def colloquial_masked(x: dict) -> str:
    q = x["question"]
    labels = set()
    ko = D.ko_all()
    for s in (x.get("slots") or {}).values():
        if isinstance(s, dict):
            labels |= {str(s.get(k)) for k in ("label", "uid", "name") if s.get(k)}
            u = s.get("uid") or ""
            if u.startswith("ing:"):
                labels |= {u[4:]} | ko.get(u, set())
    for lab in sorted(labels, key=len, reverse=True):
        if len(lab) >= 2:
            q = re.sub(D._flex(lab), "<S>", q, flags=re.I)
    return re.sub(r"<S>(?:\s*<S>)+", "<S>", q)


def cmd_fp_test(a) -> None:
    """구어체 dev의 held-out이 아닌 평가 의도 문장에 의도 표현 규칙을 적용한다. 정상 문장이므로 탈락 수가 오탐 수.
    화면에는 건수만 낸다(D1 플랜 597 · 598행)."""
    import yaml
    held = set(yaml.safe_load((ROOT / "schema" / "intents.yaml").read_text(encoding="utf-8"))["heldout_intents"])
    names = {it["name"] for it in D.load_spec()["intents"]}
    rows = [x for x in D.read_jsonl(COLLOQUIAL_DEV) if x.get("intent") in names and x["intent"] not in held]
    per = defaultdict(Counter)
    for x in rows:
        c = intent_codes(x["intent"], colloquial_masked(x))
        per[x["intent"]]["n"] += 1
        if c:
            per[x["intent"]]["fail"] += 1
            for k in c:
                per[x["intent"]][k] += 1
    tot = sum(v["n"] for v in per.values())
    fail = sum(v["fail"] for v in per.values())
    print(f"오탐 시험(구어체 dev, 평가 의도 {len(per)}개): 탈락 {fail}/{tot}")
    for k, v in sorted(per.items()):
        print(f"  {k}: {v['fail']}/{v['n']} " + str({c: n for c, n in v.items() if c.startswith('intent_')}))


def cmd_run(a) -> None:
    spec = D.load_spec()
    base = D.read_jsonl(OUT / "base_paraphrase.jsonl")
    attempts = Path(a.attempts) if a.attempts else D.PARA_ATTEMPTS
    got = D.done_ids(attempts)
    if a.trial_only:
        base = [r for r in base if r["trial"]]
    out_dir = Path(a.out_dir) if a.out_dir else OUT
    final, stats = out_dir / FINAL.name, out_dir / STATS.name
    if out_dir == OUT and final.exists() and not a.force:
        raise SystemExit(f"{D.show(final)} 이미 있음 — 다시 만들 때는 --force(규칙을 고친 뒤 다시 돌릴 때)")
    if not a.trial_only:
        missing = [r["id"] for r in base if r["id"] not in got]
        if missing:
            raise SystemExit(f"바꿔 쓰기를 받지 못한 원문 {len(missing)}개 — paraphrase를 같은 명령으로 이어서 끝낸다")
    g = D.load_graph()
    try:
        targets, tinfo = eval_targets()
        rows, st = pipeline(base, got, g, D.teacher_cfg()["per_original"], spec["seed"], targets, spec)
    finally:
        g.drv.close()
    st["targets"] = tinfo
    st["inputs"] = {"base_paraphrase": sha12(OUT / "base_paraphrase.jsonl"), "attempts": sha12(attempts),
                    "attempts_path": D.show(attempts), "ft_filter": sha12(Path(__file__))}
    out_dir.mkdir(parents=True, exist_ok=True)
    D.write_jsonl(final, rows)
    st["output_sha"] = sha12(final)
    stats.write_text(json.dumps(jsonable(st), ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    rates = intent_rates(st)
    print(f"원문 {st['originals']} · 받은 바꿔 쓰기 {st['paraphrases_received']} · 탈락 {st['drop_sentences']} "
          f"(코드별 {dict(sorted(st['drop_by_code'].items()))})")
    print(f"짧은 응답 원문 {st['short_originals']} · 0개 원문 {st['zero_originals']}")
    print(f"오타 {st['typo']} · 근접 중복 제거 {st['dedup']['removed']}(원문 {st['dedup']['removed_original']}) · "
          f"no_query {st['no_query']}")
    print(f"비교 대상 {tinfo}")
    print(f"최종 {st['final']['total']} (train {st['final']['train']} · val {st['final']['val']} · "
          f"원문 {st['final']['original']} · 바꿔 쓰기 {st['final']['paraphrase']} · 오타 {st['final']['typo']})"
          f" → {D.show(final)} sha256 {st['output_sha']}")
    warn = {k: v for k, v in rates.items() if v > INTENT_DROP_WARN}
    print("의도별 intent_* 탈락률:", rates)
    if warn:
        print(f"!! 30% 초과 의도: {warn} — 탈락 문장을 보고 규칙을 고친 뒤 다시 돌리고 전후 수치를 notes에 적는다")


def pick_sample(rows: list[dict], seed) -> list[str]:
    """최종 바꿔 쓰기 문장(no_query 제외)에서 의도마다 4개, 나머지는 시드로 채워 100개."""
    rng = random.Random(f"{seed}:d2_sample")
    by = defaultdict(list)
    for r in rows:
        if r["source"] == "paraphrase" and r["intent"] != "no_query":
            by[r["intent"]].append(r["id"])
    chosen = []
    for k in sorted(by):
        ids = sorted(by[k])
        chosen += rng.sample(ids, min(SAMPLE_PER_INTENT, len(ids)))
    rest = sorted(set(i for v in by.values() for i in v) - set(chosen))
    chosen += rng.sample(rest, min(SAMPLE_N - len(chosen), len(rest))) if len(chosen) < SAMPLE_N else []
    return chosen[:SAMPLE_N]


def cmd_sample(a) -> None:
    """표본 시트를 만든다. 이미 표본 id가 있으면 다시 뽑지 않는다(검수 뒤 처리 규칙): 같은 sample_id를 쓰고,
    최종 집합에서 빠진 표본은 건수만 낸다."""
    spec = D.load_spec()
    rows = D.read_jsonl(FINAL)
    by_row = {r["id"]: r for r in rows}
    base = {r["id"]: r for r in D.read_jsonl(OUT / "base_paraphrase.jsonl")}
    if SAMPLE_IDS.exists():
        ids = json.loads(SAMPLE_IDS.read_text(encoding="utf-8"))
        gone = [i for i in ids.values() if i not in by_row]
        print(f"표본 id 유지({len(ids)}개) · 최종 집합에서 빠진 표본 {len(gone)}")
        return
    chosen = pick_sample(rows, spec["seed"])
    ids = {f"s{k:03d}": rid for k, rid in enumerate(chosen)}
    SAMPLE_IDS.write_text(json.dumps(ids, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    with SAMPLE_SHEET.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(SAMPLE_COLS)
        for sid, rid in ids.items():
            r = by_row[rid]
            w.writerow([sid, r["intent"], base[r["orig_id"]]["question"], r["question"], "", "", ""])
    print(f"표본 {len(ids)}개(의도 {len({by_row[i]['intent'] for i in ids.values()})}개) → {D.show(SAMPLE_SHEET)}(git 밖)")


def cmd_sample_extract(a) -> None:
    with SAMPLE_SHEET.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    keys = (SAMPLE_COLS[4], SAMPLE_COLS[5])
    bad = [r["sample_id"] for r in rows if any((r.get(k) or "").strip().upper() not in ("O", "X") for k in keys)]
    if bad:
        raise SystemExit(f"판정이 비었거나 O/X가 아닌 행 {len(bad)}개: {bad[:10]}")
    SAMPLE_JUDGMENTS.parent.mkdir(parents=True, exist_ok=True)
    with SAMPLE_JUDGMENTS.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["sample_id", "slot_ok", "meaning_changed"])
        for r in rows:
            w.writerow([r["sample_id"], r[keys[0]].strip().upper(), r[keys[1]].strip().upper()])
    slot_x = sum(r[keys[0]].strip().upper() == "X" for r in rows)
    mean_x = sum(r[keys[1]].strip().upper() == "O" for r in rows)
    print(f"표본 {len(rows)}: 슬롯 보존 X {slot_x} · 뜻 달라짐 {mean_x} → {D.show(SAMPLE_JUDGMENTS)}")


LIMITS = [
    "코드 오타는 슬롯 밖 한글에만 넣었다(12-10 사용자 결정). PLAN C1 756행은 슬롯 오타도 허용하는 문장이라 이와 다르며, "
    "법령명 · 성분명 같은 슬롯 오타에는 강해지지 않는다.",
    "교사 요청 문구의 사소한 점 2가지(약칭 안내 줄의 조사, 영문 성분 원문에 한글명 미전달)는 고치려면 새 AMENDMENTS가 "
    "필요해 그대로 보냈다. 시험의 성분 표기 불일치는 0/30이었다.",
    "자연스러움 판정에서 어색 3/50 가운데 2건이 위반 문구를 그대로 품은 처분 의도(m2_disposition_basis_delegated)였다(시트의 "
    "이 의도 2/2). 본 생성에서도 이 의도의 어색 비율이 높을 수 있다.",
    "뜻이 달라지는 바꿔 쓰기는 슬롯 검사와 의도 표현 규칙이 막고, 표본 100은 놓친 비율을 잰다(문장을 빼지 않음).",
    "admin_rules_based_on_article은 잠긴 의도 정의가 '조문을 근거로 한 고시'인데 정답 Cypher는 종류를 거르지 않아 "
    "행정규칙 전체(고시 · 예규 · 훈령)를 돌려준다. 원문도 '고시' · '행정규칙'이 반반이라, '고시'로 물어도 예규 · 훈령까지 "
    "답하도록 학습된다(원문 단계의 문제라 D2에서 고치지 않음).",
    "D2 표본 판정 5건은 판정 뒤 정정했다(정정 전 슬롯 보존 X 2 · 뜻 달라짐 4). 약칭 2건은 그래프 등록 약칭, "
    "뜻 3건은 원문과 같은 범위이거나 위 고시 · 행정규칙 건이다. 정정 이유는 docs/week3-notes.md 3-6절.",
]


def cmd_card(a) -> None:
    st = json.loads(STATS.read_text(encoding="utf-8"))
    cfg = D.teacher_cfg()
    sj = {}
    if SAMPLE_JUDGMENTS.exists():
        with SAMPLE_JUDGMENTS.open(encoding="utf-8") as f:
            rr = list(csv.DictReader(f))
        sj = {"n": len(rr), "slot_x": sum(r["slot_ok"] == "X" for r in rr),
              "meaning_changed": sum(r["meaning_changed"] == "O" for r in rr)}
    tj = []
    if D.JUDGMENTS.exists():
        with D.JUDGMENTS.open(encoding="utf-8-sig") as f:
            tj = [r for r in csv.DictReader(f)]
    awk = sum((r.get("판정") or "") == "어색" for r in tj)
    fin = st["final"]
    rates = {k: round(v.get("intent_dropped", 0) / v["received"], 4) for k, v in st["per_intent"].items() if v.get("received")}
    L = ["# 어댑터 B 학습 데이터 카드 (바꿔 쓰기 경로)", "",
         "이 파일은 `scripts/ft_filter.py card`가 `data/ft/d2_stats.json`에서 만든다. 건수 · 해시만 담고 문장은 담지 않는다.", "",
         "## 원천 → 생성 → 필터 → 최종", "",
         f"- 원문(기본 문장): {st['originals']} (`data/ft/base_paraphrase.jsonl`, sha256 {st['inputs']['base_paraphrase']})",
         f"- 교사 바꿔 쓰기 받은 문장: {st['paraphrases_received']} (원문당 최대 {cfg['per_original']}, 짧은 응답 원문 "
         f"{st['short_originals']} · 0개 원문 {st['zero_originals']}; 입력 `{st['inputs']['attempts_path']}` sha256 "
         f"{st['inputs']['attempts']})",
         f"- 필터 탈락 문장: {st['drop_sentences']} (코드별, 한 문장이 여러 코드에 걸릴 수 있음: "
         + ", ".join(f"{k} {v}" for k, v in sorted(st['drop_by_code'].items())) + ")",
         f"- 코드 오타: 고른 {st['typo']['picked']} · 넣음 {st['typo']['applied']} · 자리 없음 {st['typo']['no_position']}",
         f"- 평가 문항과 근접 중복 제거: {st['dedup']['removed']} (원문 {st['dedup']['removed_original']} · 바꿔 쓰기 "
         f"{st['dedup']['removed_paraphrase']}, 원문이 빠지고 바꿔 쓰기만 남은 원문 {st['dedup']['originals_removed_paraphrases_kept']})",
         f"- no_query: 맞추기 전 {st['no_query']['before']} ({st['no_query']['share_before']:.1%}) → 뺀 바꿔 쓰기 "
         f"{st['no_query']['removed']} → {st['no_query']['after']} ({st['no_query']['share_after']:.1%})",
         f"- **최종 {fin['total']}** (train {fin['train']} · val {fin['val']}; 원문 {fin['original']} · 바꿔 쓰기 "
         f"{fin['paraphrase']}; 오타 든 문장 {fin['typo']}) → `data/ft/train_final.jsonl` sha256 {st['output_sha']}", "",
         "## 교사 · 설정", "",
         f"- 교사: {cfg['provider']} `{cfg['model']}`, temperature {cfg['request']['temperature']}, 원문당 {cfg['per_original']}",
         f"- 지시문 `{cfg['prompt_file']}` sha256 {sha12(ROOT / cfg['prompt_file'])} · 설정 `configs/ft/paraphrase.yaml` "
         f"sha256 {sha12(D.TEACHER_CFG)} · config_sha {D.config_sha(cfg)[:12]}",
         f"- D2 도구 `scripts/ft_filter.py` sha256 {st['inputs']['ft_filter']}(실행 시점)", "",
         "## 검수", "",
         f"- 교사 시험 자연스러움 판정(사용자): 어색 {awk}/{len(tj)} (`eval/ft_trial_judgments.csv`)",
         (f"- D2 표본 {sj['n']}(사용자): 슬롯 보존 X {sj['slot_x']} · 뜻 달라짐 {sj['meaning_changed']} "
          "(`eval/ft_d2_sample_judgments.csv`, 뜻 달라짐은 보고만)") if sj else "- D2 표본 100: 아직 없음", "",
         "## 의도별", "",
         "| 의도 | 원문 | 받은 바꿔 쓰기 | 남은 바꿔 쓰기 | intent_* 탈락률 | 최종 |", "|---|---|---|---|---|---|"]
    for k, v in sorted(st["per_intent"].items()):
        L.append(f"| {k} | {v.get('originals', 0)} | {v.get('received', 0)} | {v.get('kept', 0)} | "
                 f"{rates.get(k, 0):.1%} | {fin['by_intent'].get(k, 0)} |")
    t = st["targets"]
    L += ["", "## 근접 중복 비교 대상", "",
          f"- 평가 문항(dev · test · 거절 · 구어체 jsonl, 자기 슬롯으로 가림) {t['eval_items']}, 평가 틀 문자열 "
          f"{t['eval_question_templates']}",
          f"- 구어체 `eval/evalset/v1/colloquial/strings.json` {t['strings_json']}문장: v1-r1 구어체 jsonl 문장과 같은 집합이라 "
          f"jsonl 쪽 슬롯으로 가린 문장을 썼다(jsonl에 없는 문장 {t.get('strings_json_not_in_jsonl', 0)}).",
          "", "## 한계", ""] + [f"- {x}" for x in LIMITS]
    CARD.write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print(f"카드 → {D.show(CARD)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selfcheck")
    sub.add_parser("fp-test")
    p = sub.add_parser("run")
    p.add_argument("--attempts", help="기본 data/ft/paraphrase_attempts.jsonl. 시험 운전은 trial_attempts.jsonl")
    p.add_argument("--trial-only", action="store_true", help="시험 원문 25개만(시험 운전)")
    p.add_argument("--out-dir", help="시험 운전은 git 밖 임시 폴더")
    p.add_argument("--force", action="store_true")
    sub.add_parser("sample")
    sub.add_parser("sample-extract")
    sub.add_parser("card")
    a = ap.parse_args()
    {"selfcheck": cmd_selfcheck, "fp-test": cmd_fp_test, "run": cmd_run, "sample": cmd_sample,
     "sample-extract": cmd_sample_extract, "card": cmd_card}[a.cmd](a)


if __name__ == "__main__":
    main()
