"""어댑터 B(Text2Cypher) 학습 데이터 D1: 슬롯 추출 · 기본 문장 · 교사 시험 · 바꿔 쓰기(docs/finetune-data.md 잠금, AMENDMENTS 24).

    python scripts/ft_data.py slots  --mode paraphrase|template [--force]
    python scripts/ft_data.py base   --mode paraphrase|template [--force]
    python scripts/ft_data.py check-frames

설계 요약(자세한 것은 AMENDMENTS 24 초안 docs/amend-draft-ft-trial-20261208.md)
- 의도 · 틀 · 정답 Cypher는 configs/ft/train_intents.yaml. 정답 Cypher는 속성 조회형이고 uid를 반환한다.
- 슬롯은 평가 · 구어체 · 거절 문항 슬롯과 exclusion_ids.json(`fewshot_pool.eval_slot_values`)에 없고, 의료기기법 계열이
  아니다. 의료기기법 계열은 슬롯과 정답 조문의 법령 모두로 본다(PREREG 4-4).
- 목록형 결과 크기는 LIMIT 없는 count(DISTINCT …)로 따로 센다(1 ~ 200).
- 출력은 data/ft/(git 밖). 화면에는 건수 · 해시만 낸다(위반 문구 등 원문은 내지 않는다).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "scripts"))

import fewshot_pool as F  # noqa: E402

SPEC = ROOT / "configs" / "ft" / "train_intents.yaml"
OUT = ROOT / "data" / "ft"
DICT_TSV = ROOT / "data" / "aliases" / "ingredient_ko.tsv"
HELDOUT_LAW_PREFIX = F.HELDOUT_LAW_PREFIX
ROW_MAX = F.ROW_MAX
MODES = ("paraphrase", "template")

# 규모(AMENDMENTS 24)
TARGET = 40               # 바꿔 쓰기 경로: 의도당 원문 min(40, 조합 × 틀)
TARGET_M1_EACH = 20       # m1: 대통령령 20 + 총리령 20 조합
COMBO_MAX_PLUS = 2         # 성분 슬롯: 구성 성분 3개 이하 · 이름 60자 이하(11개 성분 복합제 같은 이름은 학습 질문으로 쓰기 어렵다)
COMBO_MAX_LEN = 60
KEYWORD_BAD_END = tuple("의에을를과와은는이가로및")  # 제목 낱말 끝이 조사면 뺀다(`식품의`)
TEMPLATE_COMBOS = 96      # 템플릿 경로: 의도당 조합 min(96, 후보), 조합마다 틀 전부
TEMPLATE_M1_EACH = 48
T2_NEG_RATIO = 0.25       # t2 음성 쌍이 t2 전체의 약 25%(양성 85 → 음성 28)
SPLIT_VAL = 0.10
SPLIT_MIN_COMBOS = 10     # 조합이 이보다 적은 의도는 모두 학습
NOQUERY_SHARE = 0.10      # 템플릿 경로 no_query 비율(허용 9 ~ 11%)
FORMS = ("en", "ko_en", "ko")
FORM_WEIGHTS = (0.5, 0.4, 0.1)
TRIAL_FORM_CYCLE = ("en", "ko_en", "ko", "en", "ko_en", "en", "ko_en")  # 시험 원문: 3 · 3 · 1에 가깝게


# ---------------------------------------------------------------- 공용


def load_spec(path: Path = SPEC) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def intents_by_name(spec: dict) -> dict[str, dict]:
    return {it["name"]: it for it in spec["intents"]}


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
                    encoding="utf-8", newline="\n")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def file_sha(path: Path) -> str:
    from prereg import sha256
    return sha256(path)


def ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def nospace(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def is_heldout_law(name: str | None) -> bool:
    return bool(name) and name.startswith(HELDOUT_LAW_PREFIX)


def show(p: Path) -> str:
    """출력용 경로: 저장소 안이면 상대 경로, 밖이면 전체 경로."""
    try:
        return str(Path(p).resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def guard_overwrite(path: Path, force: bool) -> None:
    """AMENDMENTS 24 기록 전에만 --force로 덮어쓴다(기록 뒤에는 쓰지 않는다)."""
    if path.exists() and not force:
        raise SystemExit(f"{show(path)} 이미 있음. 24 기록 전이면 --force로 다시 만든다")


# ---------------------------------------------------------------- 조사


_HANGUL0, _HANGUL1 = 0xAC00, 0xD7A3
DIGIT_FINAL = {"0": "ㅇ", "1": "ㄹ", "2": "", "3": "ㅁ", "4": "", "5": "", "6": "ㄱ", "7": "ㄹ", "8": "ㄹ", "9": ""}
_FINALS = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ",
           "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
# 영문 어미 → 읽는 소리의 받침(AMENDMENTS 24). 긴 어미부터 본다. 표에 없으면 사전 한글명 → 조사 없는 틀
EN_ENDINGS: dict[str, str] = {
    # 받침 있음
    "acid": "ㄴ", "ine": "ㄴ", "one": "ㄴ", "ole": "ㄹ", "ene": "ㄴ", "ane": "ㄴ", "in": "ㄴ", "on": "ㄴ", "en": "ㄴ",
    "an": "ㄴ", "ol": "ㄹ", "il": "ㄹ", "al": "ㄹ", "el": "ㄹ", "yl": "ㄹ", "am": "ㅁ", "um": "ㅁ", "im": "ㅁ", "em": "ㅁ",
    "mab": "ㅂ", "ib": "ㅂ", "ac": "ㄱ", "ng": "ㅇ",
    # 받침 없음
    "ide": "", "ate": "", "ite": "", "ase": "", "ose": "", "ir": "", "er": "", "or": "", "ar": "", "us": "", "is": "",
    "os": "", "ax": "", "ex": "", "ix": "", "ox": "", "a": "", "i": "", "o": "", "u": "", "y": "", "t": "", "d": "",
    "s": "", "x": "",
}
JOSA_PAIRS = [("이랑", "랑"), ("이나", "나"), ("으로", "로"), ("은", "는"), ("이", "가"), ("을", "를"), ("과", "와")]
_JOSA_ANY = sorted({x for p in JOSA_PAIRS for x in p}, key=len, reverse=True)
# 슬롯 바로 뒤에 와도 되는, 받침과 무관한 조사 · 어미
SAFE_AFTER = ("의", "에서", "에", "도", "만", "까지", "부터", "처럼", "보다")


def hangul_final(ch: str) -> str | None:
    o = ord(ch)
    if _HANGUL0 <= o <= _HANGUL1:
        return _FINALS[(o - _HANGUL0) % 28]
    return None


def strip_paren_tail(s: str) -> str:
    """끝의 괄호 덩어리를 뗀다: '와파린(warfarin)' → '와파린'."""
    s = s.rstrip()
    while s.endswith(")") and "(" in s:
        s = s[:s.rindex("(")].rstrip()
    return s


def en_final(word: str) -> str | None:
    w = word.lower().strip()
    tail = re.split(r"[\s+\-/]+", w)[-1] if w else w
    for end in sorted(EN_ENDINGS, key=len, reverse=True):
        if tail.endswith(end):
            return EN_ENDINGS[end]
    return None


def final_of(label: str, ko_hint: str | None = None) -> str | None:
    """값을 읽을 때 마지막 소리의 받침('' = 받침 없음). 정하지 못하면 None."""
    s = strip_paren_tail(label)
    if not s:
        return None
    ch = s[-1]
    f = hangul_final(ch)
    if f is not None:
        return f
    if ch.isdigit():
        return DIGIT_FINAL[ch]
    if re.match(r"[A-Za-z]", ch):
        f = en_final(s)
        if f is not None:
            return f
    # 어미 표에 없는 영문 · 그리스 문자 등: 사전 한글명의 받침, 없으면 None(조사 없는 틀로만 쓴다)
    if ko_hint:
        k = strip_paren_tail(ko_hint)
        return hangul_final(k[-1]) if k else None
    return None


def josa(final: str, pair: tuple[str, str]) -> str:
    with_b, without = pair
    if pair == ("으로", "로"):
        return without if final in ("", "ㄹ") else with_b
    return with_b if final else without


class JosaError(ValueError):
    pass


def render(frame: str, labels: dict[str, str], finals: dict[str, str | None]) -> str:
    """틀의 `{슬롯}`을 값으로 채우고 바로 뒤 조사를 받침에 맞춘다."""
    out, pos = [], 0
    for m in re.finditer(r"\{(\w+)\}", frame):
        out.append(frame[pos:m.start()])
        key = m.group(1)
        out.append(labels[key])
        pos = m.end()
        j = josa_after(frame[pos:])
        if j:
            f = finals.get(key)
            if f is None:
                raise JosaError(f"{key}: 받침을 정하지 못함")
            out.append(josa(f, next(p for p in JOSA_PAIRS if j in p)))
            pos += len(j)
    out.append(frame[pos:])
    return "".join(out)


def frame_slot_followers(frame: str) -> list[tuple[str, str]]:
    """(슬롯, 바로 뒤 글자들). 정적 테스트용."""
    return [(m.group(1), frame[m.end():m.end() + 3]) for m in re.finditer(r"\{(\w+)\}", frame)]


def josa_after(rest: str) -> str | None:
    """바로 뒤가 처리하는 조사면 그 조사(뒤 경계 확인)."""
    for j in _JOSA_ANY:
        if rest.startswith(j) and (len(rest) == len(j) or hangul_final(rest[len(j)]) is None):
            return j
    return None


# ---------------------------------------------------------------- 성분 한글명


@lru_cache(maxsize=1)
def ko_names(path: Path = DICT_TSV) -> dict[str, str]:
    """uid → 한글명. 한글명 칸에 영문만 든 항목은 빼고, 한글이 든 항목을 정렬해 첫 번째(AMENDMENTS 24)."""
    if not path.exists():
        return {}
    cand: dict[str, list[str]] = defaultdict(list)
    lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    for line in lines[1:]:
        uid, name = line.split("\t")[:2]
        name = unicodedata.normalize("NFC", name.strip())
        if re.search(r"[가-힣]", name):
            cand[uid].append(name)
    return {u: sorted(v)[0] for u, v in cand.items()}


@lru_cache(maxsize=1)
def ko_all(path: Path = DICT_TSV) -> dict[str, set[str]]:
    """uid → 사전의 모든 이름(슬롯 보존 검사용)."""
    out: dict[str, set[str]] = defaultdict(set)
    if not path.exists():
        return out
    lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    for line in lines[1:]:
        uid, name = line.split("\t")[:2]
        out[uid].add(unicodedata.normalize("NFC", name.strip()))
    return out


def ingredient_label(name: str, uid: str, form: str) -> str:
    ko = ko_names().get(uid)
    if form == "en" or not ko:
        return name
    return f"{ko}({name})" if form == "ko_en" else ko


# ---------------------------------------------------------------- Cypher 채우기


def lit(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    s = str(v).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{s}'"


def fill(cypher: str, slots: dict) -> str:
    def rep(m):
        slot, fld = m.group(1), m.group(2)
        return lit(slots[slot][fld])
    return re.sub(r"%(\w+)\.(\w+)%", rep, cypher)


_LIST_RETURN = re.compile(r"RETURN DISTINCT (\w+)\.uid AS uid\s+LIMIT 200\s*$")


def count_query(cypher: str) -> str:
    """목록형 정답 → LIMIT 없는 count(DISTINCT …)."""
    m = _LIST_RETURN.search(cypher)
    if not m:
        raise ValueError("목록형 RETURN 규칙과 다름")
    return cypher[:m.start()] + f"RETURN count(DISTINCT {m.group(1)}) AS n"


def anchor_query(anchor: dict) -> str:
    return f"MATCH {anchor['pattern']} RETURN {anchor['var']}.uid AS uid"


_WRITE = re.compile(r"\b(?:CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|FOREACH)\b|LOAD\s+CSV|apoc\.", re.I)
# 항 · 호 올림(AMENDMENTS 24): 의도마다 Cypher에 있어야 하는 표기. 모두 있어야 통과
PAR_UP: dict[str, tuple[str, ...]] = {
    "articles_cited_by_article": ("(s)-[:HAS_PARAGRAPH|HAS_ITEM*0..2]->(src)", "(up:Article)-[:HAS_PARAGRAPH]->(x)"),
    "cases_referencing_article": ("(t)-[:HAS_PARAGRAPH]->(x)",),
    "admin_rules_based_on_article": ("(t)-[:HAS_PARAGRAPH]->(x)",),
    "dispositions_by_article_list": ("(t)-[:HAS_PARAGRAPH]->(x)",),
    "t6_dispositions_by_article": ("(t)-[:HAS_PARAGRAPH]->(x)",),
    "m2_case_ref_delegated": ("(up:Article)-[:HAS_PARAGRAPH]->(x)",),
    "m2_disposition_basis_delegated": ("(up:Article)-[:HAS_PARAGRAPH]->(x)",),
}


def static_problems(it: dict) -> list[str]:
    """학습 Cypher 틀 정적 검사(AMENDMENTS 24): 반환 규칙 · 조문 패턴의 number + branch · 구법 제외 ·
    파라미터 · uid 리터럴 · 쓰기 구문 금지 · anchor 패턴 포함 · 항 · 호 올림."""
    cy = it["cypher"]
    out = []
    if it["kind"] == "none":
        return [] if cy.strip() == "NO_QUERY" else ["no_query_cypher"]
    if it["kind"] == "list" and not _LIST_RETURN.search(cy):
        out.append("return_list")
    if it["kind"] == "count" and not re.search(r"RETURN count\((DISTINCT )?\w+\) AS n\s*$", cy):
        out.append("return_count")
    if it["kind"] == "t2" and not all(x in cy for x in ("AS ing_a", "AS ing_b", "AS verdict", "rule_ids")):
        out.append("return_t2")
    if "$" in cy or re.search(r"\{\s*uid\s*:", cy):
        out.append("param_or_uid")
    if _WRITE.search(cy):
        out.append("write_clause")
    for m in re.finditer(r":Article\s*\{([^}]*)\}", cy):
        if "number" not in m.group(1) or "branch" not in m.group(1):
            out.append("article_number_branch")
    for rel in ("CITES", "REFERENCES"):
        for m in re.finditer(rf"\[(\w+):{rel}[^\]]*\]", cy):
            if f"coalesce({m.group(1)}.historical, false) = false" not in cy:
                out.append(f"historical_{rel}")
    for a in it.get("anchors", []):
        if a["pattern"] not in cy:
            out.append(f"anchor_{a['slot']}")
    if not all(x in cy for x in PAR_UP.get(it["name"], ())):
        out.append("paragraph_up")
    return out


# ---------------------------------------------------------------- 그래프 정보


@dataclass
class Graph:
    drv: object
    law_name: dict[str, str]          # law_id → name
    law_kind: dict[str, str]
    law_names: dict[str, set[str]]    # law_id → {name, abbr}
    ing: dict[str, dict]              # uid → {name, aliases, base}

    def q(self, cypher: str, **params) -> list[dict]:
        return F.q(self.drv, cypher, **params)


def load_graph() -> Graph:
    drv = F.driver()
    rows = F.q(drv, "MATCH (l:Law) RETURN l.law_id AS id, l.name AS name, l.abbr AS abbr, l.kind AS kind")
    law_name = {r["id"]: r["name"] for r in rows}
    law_kind = {r["id"]: r["kind"] for r in rows}
    law_names = {r["id"]: {x for x in (r["name"], r["abbr"]) if x} for r in rows}
    ing = {r["uid"]: {"name": r["name"], "aliases": r["aliases"] or [], "base": r["base"]}
           for r in F.q(drv, "MATCH (i:Ingredient) RETURN i.uid AS uid, i.name AS name, i.aliases AS aliases, i.base AS base")}
    return Graph(drv, law_name, law_kind, law_names, ing)


def law_id_of(uid: str) -> str | None:
    p = uid.split(":")
    if p[0] in ("art", "par", "item", "law") and len(p) > 1:
        return p[1]
    if p[0] == "anx" and len(p) > 1 and not p[1].startswith("adm"):
        return p[1]
    return None


def answer_law_names(g: Graph, uids: list[str]) -> list[str]:
    return sorted({g.law_name.get(law_id_of(u)) for u in uids if law_id_of(u)} - {None})


# ---------------------------------------------------------------- 슬롯 값 · 라벨


def art_label(law: str, number: int, branch: int) -> str:
    return f"{law} 제{number}조" + (f"의{branch}" if branch else "")


def art_slot(row: dict, p: str = "") -> dict:
    law, n, b = row[p + "law"], int(row[p + "number"]), int(row[p + "branch"])
    return {"type": "article", "uid": row[p + "uid"], "law": law, "number": n, "branch": b, "label": art_label(law, n, b)}


def slot_label(slot: dict) -> str:
    return slot["label"]


# ---------------------------------------------------------------- 후보


H = f"NOT l.name STARTS WITH '{HELDOUT_LAW_PREFIX}'"
ART_RET = "l.name AS law, a.number AS number, a.branch AS branch, a.uid AS uid"


def _arts(g: Graph, where_match: str) -> list[dict]:
    return g.q(f"MATCH (l:Law)-[:HAS_ARTICLE]->(a:Article) WHERE {H} {where_match} RETURN DISTINCT {ART_RET}")


def raw_candidates(g: Graph, intent: str, taken: set[str], pairs: set) -> list[dict]:
    """의도별 후보 슬롯(정렬 전, 제외 값 비교 전). 각 원소 = {슬롯 이름: 슬롯 dict}."""
    ing = g.ing

    def ing_slot(uid: str) -> dict:
        return {"type": "ingredient", "uid": uid, "name": ing[uid]["name"]}

    def ing_ok(uid: str) -> bool:
        n = ing[uid]["name"]
        return n.count("+") <= COMBO_MAX_PLUS and len(n) <= COMBO_MAX_LEN

    if intent == "t2_pair_contraindication":
        rows = g.q("""MATCH (a:Ingredient)<-[:INVOLVES]-(:DurRule {type:'pair'})-[:INVOLVES]->(b:Ingredient)
                      WHERE a.uid < b.uid AND NOT a.name CONTAINS '+' AND NOT b.name CONTAINS '+'
                      RETURN DISTINCT a.uid AS a, b.uid AS b""")
        return [{"ing_a": ing_slot(r["a"]), "ing_b": ing_slot(r["b"]), "_polarity": "pos"} for r in rows]
    if intent == "m1_delegated_articles":
        out = []
        for kind in ("대통령령", "총리령"):
            rows = g.q(f"""MATCH (l:Law {{kind:'법률'}})-[:HAS_ARTICLE]->(a:Article)-[:DELEGATES_TO]->(:Article)<-[:HAS_ARTICLE]-(:Law {{kind:'{kind}'}})
                           WHERE {H} RETURN DISTINCT {ART_RET}""")
            alt = "시행령" if kind == "대통령령" else "시행규칙"
            out += [{"article": art_slot(r), "target_kind": {"type": "literal", "value": kind, "label": kind, "alt": alt}}
                    for r in rows]
        return out
    if intent == "t6_delegated_count":
        rows = _arts(g, "AND l.kind = '법률' AND EXISTS { MATCH (a)-[:DELEGATES_TO]->(:Article) }")
        return [{"article": art_slot(r)} for r in rows]
    if intent == "m2_case_ref_delegated":
        rows = g.q("""MATCH (c:Case)-[ref:REFERENCES {source:'field'}]->(x)
                      WHERE coalesce(ref.historical,false)=false AND c.court IS NOT NULL AND c.case_no IS NOT NULL
                      RETURN DISTINCT c.uid AS uid, c.court AS court, c.case_no AS case_no""")
        return [{"case": {"type": "case", "uid": r["uid"], "court": r["court"], "case_no": r["case_no"],
                          "label": f"{r['court']} {r['case_no'].strip()} 판결"}} for r in rows]
    if intent == "m2_disposition_basis_delegated":
        return m2_disposition_candidates(g, taken)
    if intent == "t6_dispositions_by_article":
        rows = _arts(g, "AND EXISTS { MATCH (d:Disposition {source:'food'})-[:BASED_ON]->(x) WHERE x = a OR (a)-[:HAS_PARAGRAPH]->(x) }")
        return [{"article": art_slot(r)} for r in rows]
    if intent == "t6_dispositions_by_industry_type":
        return [{"industry": {"type": "literal", "value": c["slots"]["industry"], "label": c["slots"]["industry"]},
                 "disp_type": {"type": "literal", "value": c["slots"]["disp_type"], "label": c["slots"]["disp_type"]}}
                for c in F.candidates(g.drv, intent, taken, pairs)]
    if intent == "t6_pair_rules_by_ingredient":
        rows = g.q("""MATCH (x:Ingredient)<-[:INVOLVES]-(:DurRule {type:'pair'}) WHERE NOT x.name CONTAINS '+'
                      RETURN DISTINCT x.uid AS uid""")
        return [{"ingredient": ing_slot(r["uid"])} for r in rows]
    if intent == "article_text":
        return [{"article": art_slot(r)} for r in _arts(g, "")]
    if intent == "paragraph_text":
        rows = g.q(f"""MATCH (l:Law)-[:HAS_ARTICLE]->(a:Article)-[:HAS_PARAGRAPH]->(p:Paragraph)
                       WHERE {H} AND p.no > 0
                       RETURN l.name AS law, a.number AS number, a.branch AS branch, a.uid AS auid, p.uid AS uid, p.no AS no""")
        out = []
        for r in rows:
            lab = art_label(r["law"], r["number"], r["branch"]) + f" 제{r['no']}항"
            out.append({"paragraph": {"type": "paragraph", "uid": r["uid"], "parent": r["auid"], "law": r["law"],
                                      "number": int(r["number"]), "branch": int(r["branch"]), "no": int(r["no"]),
                                      "label": lab}})
        return out
    if intent == "articles_by_title_keyword":
        return title_keyword_candidates(g)
    if intent in ("law_decree_and_rule",):
        rows = g.q(f"MATCH (l:Law {{kind:'법률'}})<-[:SUBORDINATE_OF*1..2]-(:Law) WHERE {H} RETURN DISTINCT l.uid AS uid, l.name AS name")
        return [{"law": {"type": "law", "uid": r["uid"], "name": r["name"], "label": r["name"]}} for r in rows]
    if intent == "annex_of_law":
        rows = g.q(f"MATCH (l:Law)-[:HAS_ANNEX]->(:Annex) WHERE {H} RETURN DISTINCT l.uid AS uid, l.name AS name")
        return [{"law": {"type": "law", "uid": r["uid"], "name": r["name"], "label": r["name"]}} for r in rows]
    if intent == "parent_act_article":
        rows = _arts(g, "AND l.kind IN ['대통령령','총리령'] AND EXISTS { MATCH (a)<-[:DELEGATES_TO]-(:Article) }")
        return [{"article": art_slot(r)} for r in rows]
    if intent in ("dur_rules_of_ingredient", "age_limit_of_ingredient", "pregnancy_grade_of_ingredient"):
        t = {"dur_rules_of_ingredient": "", "age_limit_of_ingredient": " {type:'age'}",
             "pregnancy_grade_of_ingredient": " {type:'preg'}"}[intent]
        rows = g.q(f"MATCH (x:Ingredient)<-[:INVOLVES]-(:DurRule{t}) RETURN DISTINCT x.uid AS uid")
        return [{"ingredient": ing_slot(r["uid"])} for r in rows if ing_ok(r["uid"])]
    if intent == "combination_components":
        rows = g.q("MATCH (x:Ingredient)-[:HAS_COMPONENT]->(:Ingredient) RETURN DISTINCT x.uid AS uid")
        # 구성 성분 3개 이하 · 이름 60자 이하(성분 11개짜리 이름 같은 문장은 학습 질문으로 쓰기 어렵다)
        return [{"ingredient": ing_slot(r["uid"])} for r in rows if ing_ok(r["uid"])]
    if intent == "ingredient_by_alias":
        out = {}
        for uid, v in ing.items():
            for al in [*v["aliases"], *([v["base"]] if v["base"] else [])]:
                if al and al != v["name"]:
                    out[al] = {"alias": {"type": "literal", "value": al, "label": al}}
        return list(out.values())
    if intent == "admin_rules_based_on_article":
        rows = _arts(g, "AND EXISTS { MATCH (:AdminRule)-[:BASED_ON_LAW]->(x) WHERE x = a OR (a)-[:HAS_PARAGRAPH]->(x) }")
        return [{"article": art_slot(r)} for r in rows]
    if intent == "cases_referencing_article":
        rows = _arts(g, """AND EXISTS { MATCH (:Case)-[ref:REFERENCES {source:'field'}]->(x)
                                         WHERE coalesce(ref.historical,false)=false AND (x = a OR (a)-[:HAS_PARAGRAPH]->(x)) }""")
        return [{"article": art_slot(r)} for r in rows]
    if intent == "dispositions_by_article_list":
        rows = _arts(g, "AND EXISTS { MATCH (:Disposition)-[:BASED_ON]->(x) WHERE x = a OR (a)-[:HAS_PARAGRAPH]->(x) }")
        return [{"article": art_slot(r)} for r in rows]
    if intent == "dispositions_count_by_industry":
        rows = g.q("MATCH (d:Disposition {source:'food'}) WHERE d.industry IS NOT NULL RETURN DISTINCT d.industry AS v")
        return [{"industry": {"type": "literal", "value": r["v"], "label": r["v"]}} for r in rows]
    if intent == "articles_cited_by_article":
        rows = _arts(g, """AND EXISTS { MATCH (a)-[:HAS_PARAGRAPH|HAS_ITEM*0..2]->()-[c:CITES]->(x)
                                         WHERE coalesce(c.historical,false)=false }""")
        return [{"article": art_slot(r)} for r in rows]
    raise SystemExit(f"후보 쿼리 없는 의도: {intent}")


def m2_disposition_candidates(g: Graph, taken: set[str]) -> list[dict]:
    """평가셋 생성기와 같은 조건(build_evalset.py 537 ~ 548행): 제외 뒤 남은 식품 처분 + 의약품 문구 안에서 정규화 문구가
    유일, 가림 표시 · 조문 표기 없음. 80자 조건은 두지 않고, 줄바꿈이 든 문구는 뺀다(AMENDMENTS 24)."""
    from grouping import has_article_ref, normalize_violation
    from mfds.disposition import has_mask
    food = [r for r in g.q("MATCH (d:Disposition {source:'food'}) RETURN d.uid AS uid, d.violation_text AS v")
            if r["uid"] not in taken]
    drug = [r for r in g.q("MATCH (d:Disposition {source:'drug'}) RETURN d.uid AS uid, d.violation_text AS v")
            if r["uid"] not in taken]
    norm = Counter(normalize_violation(r["v"] or "") for r in food)
    norm.update(normalize_violation(r["v"] or "") for r in drug)
    out = []
    for r in food:
        v = r["v"]
        if not v or not v.strip() or "\n" in v or "\r" in v:
            continue
        if norm[normalize_violation(v)] > 1 or has_mask(v) or has_article_ref(v):
            continue
        out.append({"disposition": {"type": "disposition", "uid": r["uid"], "violation": v, "label": v}})
    return out


def title_keyword_candidates(g: Graph) -> list[dict]:
    """(법령, 제목 낱말). 낱말은 조문 제목을 한글 외 글자로 자른 2 ~ 6자 토막 중 그 법령 제목 2 ~ 15개에 나오는 것."""
    rows = g.q(f"MATCH (l:Law)-[:HAS_ARTICLE]->(a:Article) WHERE {H} AND a.title IS NOT NULL AND a.title <> '' "
               "RETURN l.uid AS uid, l.name AS name, collect(a.title) AS titles")
    out = []
    for r in rows:
        cnt = Counter()
        for t in set(r["titles"]):
            for w in set(re.findall(r"[가-힣]{2,6}", t)):
                if not w.endswith(KEYWORD_BAD_END) and w not in ("관한", "관하여", "따른", "대한"):
                    cnt[w] += 1
        for w, n in sorted(cnt.items()):
            if 2 <= n <= 15:
                out.append({"law": {"type": "law", "uid": r["uid"], "name": r["name"], "label": r["name"]},
                            "keyword": {"type": "literal", "value": w, "label": w}})
    return out


def combo_key(c: dict) -> str:
    parts = []
    for k in sorted(c):
        if k.startswith("_"):
            continue
        s = c[k]
        parts.append(f"{k}={s.get('uid') or s.get('value')}")
    return "|".join(parts)


def slot_excluded(c: dict, taken: set[str], g: Graph) -> str | None:
    """제외 값 · held-out 법(슬롯) 검사. 리터럴 target_kind · keyword는 비교하지 않는다."""
    for k, s in c.items():
        if k.startswith("_"):
            continue
        t = s["type"]
        if t in ("article", "paragraph", "law", "ingredient", "case", "disposition"):
            if s["uid"] in taken:
                return "taken"
            if t == "paragraph" and s["parent"] in taken:
                return "taken_parent"
            if t in ("article", "paragraph") and is_heldout_law(s["law"]):
                return "heldout_law"
            if t == "law" and is_heldout_law(s["name"]):
                return "heldout_law"
        elif k in ("industry", "disp_type"):
            if s["value"] in taken:
                return "taken"
        elif k == "alias":
            if s["value"] in taken:
                return "taken"
            uids = alias_uids(g, s["value"])
            if any(u in taken for u in uids):
                return "taken_alias"
    return None


def spec_excluded(c: dict, spec: dict) -> str | None:
    """train_intents.yaml `exclude_ingredient_uids`(원천 표기 오류 등)에 든 성분 슬롯이면 뺀다(1-e, 12-09)."""
    bad = set(spec.get("exclude_ingredient_uids") or [])
    for k, s in c.items():
        if not k.startswith("_") and s.get("type") == "ingredient" and s["uid"] in bad:
            return "spec_excluded"
    return None


def alias_uids(g: Graph, alias: str) -> list[str]:
    return sorted(u for u, v in g.ing.items() if alias in v["aliases"] or v["base"] == alias)


# ---------------------------------------------------------------- 정답 확인


def eval_rows(g: Graph, cypher: str) -> dict:
    import cypher_exec as C
    return C.execute(g.drv, cypher, None)


def check_answer(g: Graph, it: dict, c: dict) -> dict:
    """정답 Cypher를 돌려 결과 조건을 본다. 반환: {ok, reason, n, answer_laws, verdict}."""
    import cypher_exec as C
    cy = fill(it["cypher"], c)
    ex = eval_rows(g, cy)
    if ex["status"] != "ok":
        return {"ok": False, "reason": f"exec_{ex['status']}"}
    kind = it["kind"]
    res: dict = {"ok": True}
    if kind == "list":
        n = g.q(count_query(cy))[0]["n"]
        res["n"] = n
        if not 1 <= n <= ROW_MAX:
            return {"ok": False, "reason": "rows_0" if n == 0 else "rows_over_200", "n": n}
        uids = [x for x in C.leaves(ex["rows"]) if isinstance(x, str)]
        res["answer_laws"] = answer_law_names(g, uids)
    elif kind == "count":
        nums = [x for x in C.leaves(ex["rows"]) if isinstance(x, (int, float)) and not isinstance(x, bool)]
        n = nums[0] if len(nums) == 1 else None
        res["n"] = n
        if not n:
            return {"ok": False, "reason": "count_0", "n": n}
        laws = []
        if it.get("answer_articles"):
            laws = answer_law_names(g, [r["uid"] for r in g.q(fill(it["answer_articles"], c))])
        res["answer_laws"] = laws
    elif kind == "t2":
        got = C.extract(C.T2, ex["rows"])
        if got is None or len(got["ings"]) != 2:
            return {"ok": False, "reason": "t2_ings"}
        pol = c.get("_polarity", "pos")
        if pol == "pos" and not got["rules"]:
            return {"ok": False, "reason": "t2_no_rule"}
        if pol == "neg" and (got["rules"] or got["verdict"] != "해당없음"):
            return {"ok": False, "reason": "t2_neg_has_rule"}
        res.update(verdict=got["verdict"], n=len(got["rules"]), answer_laws=[])
    if any(is_heldout_law(x) for x in res.get("answer_laws", [])):
        return {"ok": False, "reason": "heldout_answer"}
    if it.get("eval_template"):
        want = C.extract(it["name"], F.run_template(g.drv, it["name"], template_params(it, c)))
        got = C.extract(it["name"], ex["rows"])
        if not C.same(it["name"], got, want):
            return {"ok": False, "reason": "eval_template_mismatch"}
    return res


def template_params(it: dict, c: dict) -> dict:
    p = {}
    for k, s in c.items():
        if k.startswith("_"):
            continue
        p[k] = s.get("uid") if s["type"] != "literal" else s["value"]
    return p


def check_anchors(g: Graph, it: dict, c: dict) -> str | None:
    for a in it.get("anchors", []):
        rows = g.q(fill(anchor_query(a), c))
        if len(rows) != 1 or rows[0]["uid"] != c[a["slot"]]["uid"]:
            return f"anchor_{a['slot']}_{len(rows)}"
    return None


# ---------------------------------------------------------------- slots


def t2_negatives(g: Graph, taken: set[str], n: int, rng: random.Random) -> list[dict]:
    rows = g.q("""MATCH (x:Ingredient)<-[:INVOLVES]-(:DurRule {type:'pair'}) WHERE NOT x.name CONTAINS '+'
                  RETURN DISTINCT x.uid AS uid""")
    pool = sorted(r["uid"] for r in rows if r["uid"] not in taken)
    pos = {(r["a"], r["b"]) for r in g.q("""MATCH (a:Ingredient)<-[:INVOLVES]-(:DurRule {type:'pair'})-[:INVOLVES]->(b:Ingredient)
                                             WHERE a.uid < b.uid RETURN DISTINCT a.uid AS a, b.uid AS b""")}
    out, seen = [], set()
    while len(out) < n:
        a, b = sorted(rng.sample(pool, 2))
        if (a, b) in pos or (a, b) in seen:
            continue
        seen.add((a, b))
        out.append({"ing_a": {"type": "ingredient", "uid": a, "name": g.ing[a]["name"]},
                    "ing_b": {"type": "ingredient", "uid": b, "name": g.ing[b]["name"]}, "_polarity": "neg"})
    return out


def cmd_slots(a) -> None:
    spec = load_spec()
    out = OUT / f"slots_{a.mode}.json"
    guard_overwrite(out, a.force)
    taken = F.eval_slot_values()
    pairs = F.eval_pairs()
    g = load_graph()
    result, stats = {}, {}
    for it in spec["intents"]:
        name = it["name"]
        if name == "no_query":
            continue
        rng = random.Random(f"{spec['seed']}:{name}:{a.mode}")
        raw = raw_candidates(g, name, taken, pairs)
        raw.sort(key=combo_key)
        excl = Counter()
        cands = []
        for c in raw:
            why = slot_excluded(c, taken, g) or spec_excluded(c, spec)
            if why:
                excl[why] += 1
            else:
                cands.append(c)
        rng.shuffle(cands)
        n_frames = len(it["frames"])
        groups = [cands]
        if name == "m1_delegated_articles":
            groups = [[c for c in cands if c["target_kind"]["value"] == k] for k in ("대통령령", "총리령")]
        chosen, checked, reasons = [], 0, Counter()
        for grp in groups:
            if name == "m1_delegated_articles":
                want = TARGET_M1_EACH if a.mode == "paraphrase" else TEMPLATE_M1_EACH
            elif name == "t2_pair_contraindication":
                want = None
            elif a.mode == "template":
                want = TEMPLATE_COMBOS
            else:
                want = TARGET
            got = []
            for c in grp:
                if want is not None and len(got) >= want:
                    break
                checked += 1
                r = check_answer(g, it, c)
                if not r["ok"]:
                    reasons[r["reason"]] += 1
                    continue
                anc = check_anchors(g, it, c)
                if anc:
                    reasons[anc.split("_")[0] + "_" + anc.split("_")[-1]] += 1
                    continue
                c["_answer"] = {k: v for k, v in r.items() if k in ("n", "answer_laws", "verdict")}
                got.append(c)
            chosen += got
        if name == "t2_pair_contraindication":
            n_neg = round(len(chosen) * T2_NEG_RATIO / (1 - T2_NEG_RATIO))  # 음성이 t2 전체의 약 25%
            negs = []
            for c in t2_negatives(g, taken, n_neg * 3, rng):
                if len(negs) >= n_neg:
                    break
                r = check_answer(g, it, c)
                if r["ok"] and not check_anchors(g, it, c):
                    c["_answer"] = {k: v for k, v in r.items() if k in ("n", "answer_laws", "verdict")}
                    negs.append(c)
            chosen += negs
        result[name] = chosen
        stats[name] = {"raw": len(raw), "excluded": dict(excl), "candidates": len(cands), "checked": checked,
                       "fail": dict(reasons), "chosen": len(chosen)}
        print(f"{name}: 후보 {len(raw)} → 제외 뒤 {len(cands)}, 확인 {checked}, 탈락 {dict(reasons)}, 선택 {len(chosen)}")
    g.drv.close()
    payload = {"mode": a.mode, "seed": spec["seed"], "excluded_values": len(taken), "stats": stats,
               "slots": {k: [{kk: vv for kk, vv in c.items()} for c in v] for k, v in result.items()}}
    guard(payload_samples(payload), spec, taken)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    print(f"→ {show(out)} sha256 {file_sha(out)[:12]}")


def payload_samples(payload: dict) -> list[dict]:
    return [{"intent": k, "slots": {kk: vv for kk, vv in c.items() if not kk.startswith("_")},
             "answer": c.get("_answer", {})} for k, v in payload["slots"].items() for c in v]


# ---------------------------------------------------------------- guard


def guard(samples: list[dict], spec: dict, taken: set[str] | None = None, g: Graph | None = None) -> None:
    """표본이 하나라도 제외 값 · held-out 법(슬롯 · 정답 조문의 법령) · held-out 의도에 걸리면 중단한다(PREREG 4-4)."""
    taken = F.eval_slot_values() if taken is None else taken
    heldout_intents = set(yaml.safe_load((ROOT / "schema" / "intents.yaml").read_text(encoding="utf-8"))["heldout_intents"])
    names = {it["name"] for it in spec["intents"]}
    bad = Counter()
    for s in samples:
        if s["intent"] in heldout_intents or s["intent"] not in names:
            bad["intent"] += 1
            continue
        for k, v in (s.get("slots") or {}).items():
            t = v.get("type")
            if t in ("article", "paragraph", "law", "ingredient", "case", "disposition"):
                if v["uid"] in taken or (t == "paragraph" and v.get("parent") in taken):
                    bad["taken"] += 1
                if t in ("article", "paragraph") and is_heldout_law(v.get("law")):
                    bad["heldout_law"] += 1
                if t == "law" and is_heldout_law(v.get("name")):
                    bad["heldout_law"] += 1
            elif k in ("industry", "disp_type", "alias") and v.get("value") in taken:
                bad["taken"] += 1
            if k == "alias" and g is not None and any(u in taken for u in alias_uids(g, v["value"])):
                bad["taken_alias"] += 1
        if any(is_heldout_law(x) for x in (s.get("answer") or {}).get("answer_laws", [])):
            bad["heldout_answer"] += 1
    if bad:
        raise SystemExit(f"guard 중단: {dict(bad)}")


# ---------------------------------------------------------------- base


def frame_ok_for(frame, c: dict) -> bool:
    if isinstance(frame, dict) and frame.get("only"):
        return all(c[k]["value"] == v for k, v in frame["only"].items())
    return True


def frame_text(frame) -> str:
    return frame["text"] if isinstance(frame, dict) else frame


def labels_for(it: dict, c: dict, forms: dict[str, str]) -> tuple[dict[str, str], dict[str, str | None]]:
    labels, finals = {}, {}
    for k, s in c.items():
        if k.startswith("_"):
            continue
        if s["type"] == "ingredient":
            lab = ingredient_label(s["name"], s["uid"], forms.get(k, "en"))
            fin = final_of(lab, ko_names().get(s["uid"]))
        else:
            lab = s["label"]
            fin = final_of(lab)
        labels[k], finals[k] = lab, fin
        if k == "target_kind":
            labels["target_kind_alt"], finals["target_kind_alt"] = s["alt"], final_of(s["alt"])
        if k == "disposition":
            labels["violation"], finals["violation"] = lab, fin
    if "ing_a" in labels:  # few-shot t2 틀의 {a} · {b}
        labels["a"], finals["a"] = labels["ing_a"], finals["ing_a"]
        labels["b"], finals["b"] = labels["ing_b"], finals["ing_b"]
    return labels, finals


def has_bare_josa(frame: str, key: str) -> bool:
    for m in re.finditer(r"\{" + key + r"\}", frame):
        if josa_after(frame[m.end():]):
            return True
    return False


def pick_frame(frames: list, c: dict, finals: dict, start: int) -> int | None:
    """start부터 돌며 이 조합에 쓸 수 있는 틀(only 조건 · 받침을 못 정한 슬롯 뒤 조사 없음)."""
    n = len(frames)
    for d in range(n):
        i = (start + d) % n
        f = frames[i]
        if not frame_ok_for(f, c):
            continue
        txt = frame_text(f)
        if any(fin is None and has_bare_josa(txt, k) for k, fin in finals.items()):
            continue
        return i
    return None


def originals_for_intent(it: dict, combos: list[dict], mode: str) -> list[tuple[dict, int]]:
    """(조합, 시작 틀 번호) 목록.
    - 템플릿 경로: 조합마다 틀 전부.
    - 바꿔 쓰기 경로: t2 · m1은 조합마다 틀 하나(돌아가며). 그 밖은 원문 min(40, 조합 × 틀): 조합이 40 이상이면
      조합 40개에 틀 하나씩, 40 미만이면 조합마다 틀을 돌아가며 40까지."""
    nf = len(it["frames"])
    if mode == "template":
        return [(c, j) for c in combos for j in range(nf)]
    if it["name"] in ("t2_pair_contraindication", "m1_delegated_articles"):
        return [(c, i) for i, c in enumerate(combos)]
    if len(combos) >= TARGET:
        return [(c, i) for i, c in enumerate(combos[:TARGET])]
    total = min(TARGET, len(combos) * nf)
    out: list[tuple[dict, int]] = []
    k = 0
    while len(out) < total:
        for ci, c in enumerate(combos):
            if len(out) >= total:
                break
            out.append((c, ci + k))
        k += 1
    return out


def assign_forms(intent: str, c: dict, spec: dict, rng: random.Random, trial_form: str | None) -> dict[str, str]:
    keys = [k for k, s in c.items() if not k.startswith("_") and s["type"] == "ingredient"]
    if not keys:
        return {}
    has_ko = all(ko_names().get(c[k]["uid"]) for k in keys)
    if trial_form is not None:
        form = trial_form if has_ko else "en"
    else:
        form = rng.choices(FORMS, weights=FORM_WEIGHTS)[0] if has_ko else "en"
    return {k: form for k in keys}


def split_combos(name: str, combos: list[dict], seed) -> dict[str, str]:
    keys = sorted({combo_key(c) for c in combos})
    if len(keys) < SPLIT_MIN_COMBOS:
        return {k: "train" for k in keys}
    r = random.Random(f"{seed}:split:{name}")
    r.shuffle(keys)
    n_val = max(1, round(len(keys) * SPLIT_VAL))
    return {k: ("val" if i < n_val else "train") for i, k in enumerate(keys)}


def cmd_base(a) -> None:
    spec = load_spec()
    slots_path = OUT / f"slots_{a.mode}.json"
    out = OUT / f"base_{a.mode}.jsonl"
    guard_overwrite(out, a.force)
    payload = json.loads(slots_path.read_text(encoding="utf-8"))
    length_excl = set()
    le = OUT / "length_exclude.json"
    if le.exists():
        length_excl = set(json.loads(le.read_text(encoding="utf-8"))["ids"])
    g = load_graph()
    taken = F.eval_slot_values()
    chk = SlotCheck(g)
    by = intents_by_name(spec)
    rows: list[dict] = []
    trial_pick: dict[str, int] = {}
    ing_intents = set(spec["ingredient_intents"])
    trial_form_i = 0
    stats = {}
    seen_ids: set[str] = set()
    for name, combos in payload["slots"].items():
        it = by[name]
        rng = random.Random(f"{spec['seed']}:{name}:{a.mode}:base")
        pairs_ = originals_for_intent(it, combos, a.mode)
        split = split_combos(name, combos, spec["seed"])
        trial_idx = None
        if a.mode == "paraphrase":
            pool = list(range(len(pairs_)))
            if name in ing_intents:
                ko_ok = [i for i, (c, _) in enumerate(pairs_) if all(ko_names().get(s["uid"]) for k, s in c.items()
                                                                     if not k.startswith("_") and s["type"] == "ingredient")]
                pool = ko_ok or pool
            trial_idx = pool[random.Random(f"{spec['seed']}:{name}:trial").randrange(len(pool))]
        n_fail = Counter()
        for i, (c, fi) in enumerate(pairs_):
            is_trial = trial_idx == i
            tf = None
            if is_trial and name in ing_intents and all(ko_names().get(s["uid"]) for k, s in c.items()
                                                        if not k.startswith("_") and s["type"] == "ingredient"):
                tf = TRIAL_FORM_CYCLE[trial_form_i % len(TRIAL_FORM_CYCLE)]
                trial_form_i += 1
            forms = assign_forms(name, c, spec, rng, tf)
            labels, finals = labels_for(it, c, forms)
            j = pick_frame(it["frames"], c, finals, fi % len(it["frames"]))
            if j is None:
                n_fail["no_frame"] += 1
                continue
            text = render(frame_text(it["frames"][j]), labels, finals)
            sid = f"{name}:{combo_key(c)}:f{j}"
            if sid in seen_ids:
                n_fail["dup_frame"] += 1
                continue
            seen_ids.add(sid)
            if sid in length_excl:
                n_fail["length_excluded"] += 1
                continue
            sl = {k: v for k, v in c.items() if not k.startswith("_")}
            cy = fill(it["cypher"], c)
            fails = chk.check(name, sl, forms, text)
            if fails:
                n_fail["self_check"] += 1
                print(f"  자가 검사 실패 {name} f{j}: {fails}")
            rows.append({"id": sid, "intent": name, "frame": j, "fewshot_frame": bool(isinstance(it["frames"][j], dict)
                                                                                   and it["frames"][j].get("fewshot")),
                         "question": text, "cypher": cy.strip(), "slots": sl, "forms": forms,
                         "answer": c.get("_answer", {}), "polarity": c.get("_polarity"),
                         "split": split[combo_key(c)], "trial": bool(is_trial), "self_check": fails})
        stats[name] = {"originals": sum(1 for r in rows if r["intent"] == name), **dict(n_fail)}
    # no_query
    nq = spec["no_query"]
    nq_rows = []
    r_split = random.Random(f"{spec['seed']}:split:no_query")
    sents = list(nq["sentences"])
    idx = list(range(len(sents)))
    r_split.shuffle(idx)
    n_val = round(len(sents) * SPLIT_VAL)
    val_ids = set(idx[:n_val])
    for i, s in enumerate(sents):
        nq_rows.append({"id": f"no_query:s{i:03d}", "intent": "no_query", "frame": None, "fewshot_frame": False,
                        "question": s, "cypher": "NO_QUERY", "slots": {}, "forms": {}, "answer": {}, "polarity": None,
                        "split": "val" if i in val_ids else "train", "trial": False, "self_check": []})
    if a.mode == "paraphrase":
        t = random.Random(f"{spec['seed']}:no_query:trial").randrange(len(nq_rows))
        nq_rows[t]["trial"] = True
    else:
        nq_rows += template_noquery(spec, len(rows), len(nq_rows))
    rows += nq_rows
    stats["no_query"] = {"originals": len(nq_rows)}
    g.drv.close()
    guard([{"intent": r["intent"], "slots": r["slots"], "answer": r["answer"]} for r in rows], spec, taken)
    bad = [r for r in rows if r["self_check"]]
    write_jsonl(out, rows)
    total = len(rows)
    print(f"원문 {total}(no_query {len(nq_rows)}, {len(nq_rows) / total:.1%}), 시험 {sum(r['trial'] for r in rows)}, "
          f"자가 검사 실패 {len(bad)}, 검증 split {sum(r['split'] == 'val' for r in rows)}")
    for k, v in stats.items():
        print(f"  {k}: {v}")
    if a.mode == "paraphrase":
        print(f"예상 문장 수(원문 + 바꿔 쓰기 5): {total * 6}")
    lens = sorted(len(r["question"]) for r in rows)
    print(f"가장 긴 원문 질문 {lens[-1]}자")
    print(f"→ {show(out)} sha256 {file_sha(out)[:12]}")
    if bad:
        raise SystemExit(f"원문 자가 검사 실패 {len(bad)}건: 틀이나 검사를 고친다")


def template_noquery(spec: dict, n_other: int, n_nq: int) -> list[dict]:
    """템플릿 경로: 직접 쓴 105에 범위 밖 틀 × 주제를 시드 순서로 더해 전체의 10%(9 ~ 11%)."""
    nq = spec["no_query"]
    combos = [(fi, ti) for fi in range(len(nq["frames"])) for ti in range(len(nq["topics"]))]
    random.Random(f"{spec['seed']}:no_query:template").shuffle(combos)
    need = max(0, round(NOQUERY_SHARE * n_other / (1 - NOQUERY_SHARE)) - n_nq)
    need = min(need, len(combos))
    topic_split = {}
    tidx = list(range(len(nq["topics"])))
    random.Random(f"{spec['seed']}:split:no_query_topic").shuffle(tidx)
    for i, t in enumerate(tidx):
        topic_split[t] = "val" if i < round(len(tidx) * SPLIT_VAL) else "train"
    out = []
    for fi, ti in combos[:need]:
        topic = nq["topics"][ti]
        text = render(nq["frames"][fi], {"topic": topic}, {"topic": final_of(topic)})
        out.append({"id": f"no_query:t{fi:02d}:{ti:02d}", "intent": "no_query", "frame": fi, "fewshot_frame": False,
                    "question": text, "cypher": "NO_QUERY", "slots": {}, "forms": {}, "answer": {}, "polarity": None,
                    "split": topic_split[ti], "trial": False, "self_check": []})
    return out


# ---------------------------------------------------------------- 슬롯 보존 검사


class SlotCheck:
    """슬롯 보존 검사(시험 판정의 '슬롯 보존' 탈락). colloquial.Checker보다 조인다(AMENDMENTS 24 7번)."""

    SUB_LAW_WORDS = ("시행령", "시행규칙")

    def __init__(self, g: Graph):
        self.g = g
        self.ko_all = ko_all()
        self.law_id_by_name = {n: lid for lid, n in g.law_name.items()}

    def law_names(self, law: str) -> set[str]:
        lid = self.law_id_by_name.get(law)
        return self.g.law_names.get(lid, {law}) if lid else {law}

    def ing_names(self, uid: str) -> set[str]:
        v = self.g.ing.get(uid) or {}
        return {x for x in (v.get("name"), *(v.get("aliases") or []), *self.ko_all.get(uid, set())) if x}

    def article_ok(self, s: str, law: str, number: int, branch: int) -> list[str]:
        """s는 공백을 뗀 문장. 번호 앞뒤 경계 + 번호 바로 앞 법령명."""
        num = rf"(?<![0-9]){number}조" + (rf"의{branch}(?![0-9])" if branch else r"(?!의[0-9])")
        hits = list(re.finditer(rf"(?:제)?{num}", s))
        if not hits:
            return ["slot_article_no"]
        names = sorted({nospace(n) for n in self.law_names(law)}, key=len, reverse=True)
        for m in hits:
            before = s[:m.start()]
            for conn in ("", "의", "에서", "에서의"):
                if conn and not before.endswith(conn):
                    continue
                b = before[:len(before) - len(conn)] if conn else before
                if any(b.endswith(n) for n in names):
                    return []
        return ["slot_article_law"]

    def check(self, intent: str, slots: dict, forms: dict, sentence: str) -> list[str]:
        s0 = ws(sentence)
        s = nospace(sentence)
        fails = []
        for k, v in slots.items():
            t = v["type"]
            if t == "article":
                fails += self.article_ok(s, v["law"], v["number"], v["branch"])
            elif t == "paragraph":
                fails += self.article_ok(s, v["law"], v["number"], v["branch"])
                if not re.search(rf"(?<![0-9]){v['no']}항", s):
                    fails.append("slot_paragraph_no")
            elif t == "law":
                if not any(nospace(n) in s for n in self.law_names(v["name"])):
                    fails.append("slot_law")
            elif t == "ingredient":
                low = s0.lower()
                names = self.ing_names(v["uid"])
                if not any(ws(n).lower() in low for n in names):
                    comps = [x.strip() for x in v["name"].split("+")] if "+" in v["name"] else []
                    comp_uids = [f"ing:{x}" for x in comps]
                    if not comps or not all(any(ws(n).lower() in low for n in self.ing_names(u) | {u[4:]})
                                            for u in comp_uids):
                        fails.append("slot_ingredient_ood")
            elif t == "case":
                if not (nospace(v["court"]) in s and nospace(v["case_no"]) in s):
                    fails.append("slot_case")
            elif t == "disposition":
                if ws(v["violation"]) not in s0:
                    fails.append("slot_literal")
            elif t == "literal":
                if k == "target_kind":
                    want = ("대통령령", "시행령") if v["value"] == "대통령령" else ("총리령", "시행규칙")
                    other = ("총리령", "시행규칙") if v["value"] == "대통령령" else ("대통령령", "시행령")
                    if not any(w in s for w in want) or any(w in s for w in other):
                        fails.append("slot_target_kind")
                elif nospace(v["value"]) not in s:
                    fails.append("slot_literal")
        return sorted(set(fails))


def form_of(sentence: str, name: str, ko: str | None) -> str | None:
    """문장 속 성분 표기: en · ko_en · ko · None(둘 다 없음)."""
    low = ws(sentence).lower()
    en = name.lower() in low
    if not ko:
        return "en" if en else None
    k = ko in sentence
    if k and re.search(re.escape(ko) + r"\s*\(\s*" + re.escape(name) + r"\s*\)", sentence, re.I):
        return "ko_en"
    if k and not en:
        return "ko"
    if en and not k:
        return "en"
    return "mixed" if (en and k) else None


# ---------------------------------------------------------------- 틀 점검


def eval_strings_recursive() -> list[str]:
    out = []

    def walk(x):
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            for y in x.values():
                walk(y)
    for f in sorted((ROOT / "schema" / "eval_questions").glob("*.yaml")):
        walk(yaml.safe_load(f.read_text(encoding="utf-8")))
    return out


def mask_slots(text: str) -> str:
    return re.sub(r"\{[^}]*\}", "<S>", text)


def eval_items_masked() -> list[str]:
    """평가 문항(dev · test · 거절 · 구어체)을 자기 슬롯 라벨 · 이름 · 별칭으로 가린 문장."""
    out = []
    for f in F.eval_files():
        for x in F.read_jsonl(f):
            labels = []
            for s in (x.get("slots") or {}).values():
                if isinstance(s, dict):
                    labels += [str(s.get(k)) for k in ("label", "uid", "name") if s.get(k)]
            for k in ("question", "question_unmasked", "question_law_masked"):
                q = x.get(k)
                if not q:
                    continue
                for lab in sorted(set(labels), key=len, reverse=True):
                    if len(lab) >= 2:
                        q = q.replace(lab, "<S>")
                out.append(q)
    sj = ROOT / "eval" / "evalset" / "v1-r1" / "colloquial" / "strings.json"
    if sj.exists():
        js = json.loads(sj.read_text(encoding="utf-8"))
        vals = js.values() if isinstance(js, dict) else js
        for v in vals:
            if isinstance(v, str):
                out.append(v)
            elif isinstance(v, dict):
                out += [x for x in v.values() if isinstance(x, str)]
    return out


def cmd_check_frames(a) -> None:
    from grouping import grams, jaccard
    spec = load_spec()
    targets = []
    for it in spec["intents"]:
        for f in it["frames"]:
            targets.append((it["name"], mask_slots(frame_text(f))))
    targets += [("no_query", s) for s in spec["no_query"]["sentences"]]
    targets += [("no_query_frame", mask_slots(f)) for f in spec["no_query"]["frames"]]
    targets += [("no_query_topic", t) for t in spec["no_query"]["topics"]]
    refs = [mask_slots(s) for s in eval_strings_recursive()] + eval_items_masked()
    ref_g = [grams(r) for r in refs if r]
    worst = 0.0
    bad = 0
    per = defaultdict(float)
    for name, t in targets:
        gt = grams(t)
        m = max((jaccard(gt, r) for r in ref_g), default=0.0)
        per[name] = max(per[name], m)
        worst = max(worst, m)
        bad += m >= 0.8
    print(f"틀 점검: 대상 {len(targets)}, 비교 {len(ref_g)}, 최대 겹침 {worst:.3f}, 0.8 이상 {bad}")
    for k, v in sorted(per.items(), key=lambda x: -x[1])[:8]:
        print(f"  {k}: {v:.3f}")
    if bad:
        raise SystemExit(f"평가 문장과 겹치는 틀 {bad}개")


# ---------------------------------------------------------------- 교사(DeepSeek) 호출


TEACHER_CFG = ROOT / "configs" / "ft" / "paraphrase.yaml"
TRIAL_ATTEMPTS = OUT / "trial_attempts.jsonl"
PARA_ATTEMPTS = OUT / "paraphrase_attempts.jsonl"
TRIAL_SHEET = OUT / "trial_sheet.csv"
JUDGMENTS = ROOT / "eval" / "ft_trial_judgments.csv"
SLOT_FAIL_MAX, AWKWARD_MAX, DIVERSITY_MAX = 0.20, 0.20, 0.30
FORM_MISMATCH_ACT = 0.30
# config_sha는 출력에 영향을 주는 값만 본다(재시도 간격 · 단가 · 주석은 바뀌어도 같은 값). AMENDMENTS의 파일 해시는 파일 전체.
CFG_OUTPUT_KEYS = ("base_url", "path", "model", "per_original", "request")
# 기록하는 응답: 200이고 finish_reason이 stop · content_filter. 그 밖은 멈춘다(DeepSeek Chat Completions 문서:
# stop · length · content_filter · tool_calls · insufficient_system_resource · aborted).
RECORD_FINISH = ("stop", "content_filter")
# 400 중 이 문구만 content_filter처럼 문장 0개로 기록한다(DeepSeek 안전 문서, safety_check 입력 검사 실패).
RISK_400 = "content exists risk"
ACCEPT_MIN = 12


def teacher_cfg() -> dict:
    return yaml.safe_load(TEACHER_CFG.read_text(encoding="utf-8"))


def config_sha(cfg: dict) -> str:
    blob = json.dumps({k: cfg[k] for k in CFG_OUTPUT_KEYS}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


# 생각 끄기 확인 모드(paraphrase.yaml `reasoning_field`, 코드 기본값 없음). required: 응답에 추론 토큰 필드가 있어야 한다.
# absent_ok: 필드 없음 = 생각 없음으로 본다(형식 확인 "판단 필요" 뒤 사용자 판단으로만 바꿈, AMENDMENTS 24 항목 5).
REASONING_MODES = ("required", "absent_ok")


def reasoning_mode(cfg: dict) -> str:
    """모드는 이 함수로만 읽는다(format-check · run_calls · 24 초안 g0). 가짜 설정도 같은 검사를 거친다."""
    v = cfg.get("reasoning_field") if isinstance(cfg, dict) else None
    if v not in REASONING_MODES:
        raise SystemExit(f"설정의 reasoning_field가 {REASONING_MODES} 중 하나가 아니다: {v!r}")
    return v


def reasoning_info(js: dict) -> dict:
    """추론 토큰(필드가 없으면 None, 0으로 읽지 않음)과 message.reasoning_content 글자 수(본문은 꺼내지 않음)."""
    js = js if isinstance(js, dict) else {}
    choices = js.get("choices")
    ch = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
    msg = ch.get("message") if isinstance(ch.get("message"), dict) else {}
    rc = msg.get("reasoning_content")
    usage = js.get("usage") if isinstance(js.get("usage"), dict) else {}
    det = usage.get("completion_tokens_details")
    rt = det.get("reasoning_tokens") if isinstance(det, dict) else None
    return {"reasoning_tokens": rt if isinstance(rt, int) else None,
            "reasoning_chars": len(rc) if isinstance(rc, str) else 0}


def reasoning_problem(ri: dict, mode: str) -> str | None:
    """stop으로 끝난 200 응답에만 쓴다. 생각이 켜졌거나(reasoning_on) required에서 확인할 수 없으면(reasoning_field_missing)."""
    if ri["reasoning_chars"] > 0 or (ri["reasoning_tokens"] or 0) > 0:
        return "reasoning_on"
    if ri["reasoning_tokens"] is None and mode == "required":
        return "reasoning_field_missing"
    return None


def prompt_parts(path: Path) -> tuple[str, str]:
    """`## system` · `## user` 두 절."""
    t = path.read_text(encoding="utf-8")
    sys_part = t.split("## system", 1)[1].split("## user", 1)[0].strip()
    user_part = t.split("## user", 1)[1].strip()
    return sys_part, user_part


def keep_lines(row: dict, g: Graph | None = None) -> list[str]:
    """교사에게 넘길 '반드시 그대로 남길 표기'. 법령은 정식 이름 · 약칭, 성분은 원문 표기(+ 사전 한글명은 음차 방지용)."""
    out = []
    for k, v in row["slots"].items():
        t = v["type"]
        if t in ("article", "paragraph"):
            num = f"제{v['number']}조" + (f"의{v['branch']}" if v["branch"] else "") + (f" 제{v['no']}항" if t == "paragraph" else "")
            names = sorted(SlotCheck(g).law_names(v["law"])) if g else [v["law"]]
            out.append(f"{v['law']} {num}" + (f" (법령명은 {' · '.join(n for n in names if n != v['law'])}로 써도 됨)"
                                              if len(names) > 1 else ""))
        elif t == "law":
            names = sorted(SlotCheck(g).law_names(v["name"])) if g else [v["name"]]
            out.append(v["name"] + (f" (약칭 {' · '.join(n for n in names if n != v['name'])}도 됨)" if len(names) > 1 else ""))
        elif t == "ingredient":
            lab = ingredient_label(v["name"], v["uid"], row["forms"].get(k, "en"))
            out.append(f"{lab} (성분 이름, 이 표기 그대로)")
        elif t == "case":
            out.append(f"{v['court']} {v['case_no']}")
        elif t == "disposition":
            out.append(f"'{v['violation']}' (위반 문구, 글자 그대로)")
        elif k == "target_kind":
            out.append(f"{v['value']} 또는 {v['alt']} (둘 중 하나로 쓰고 다른 쪽으로 바꾸지 않음)")
        else:
            out.append(v["value"])
    return out or ["(없음)"]


def input_sha(row: dict, spec: dict, g: Graph | None) -> str:
    """원문별 입력 해시(질문 · teacher_note · 남길 표기). 기록 id에는 성분 표기가 없고 기록에 질문도 없으므로,
    base를 다시 만들거나 teacher_note를 고치면 이 값으로 옛 출력을 가려낸다. --accept-sha로 넘길 수 없다."""
    it = intents_by_name(spec)[row["intent"]]
    blob = json.dumps({"question": row["question"], "note": it.get("teacher_note", ""), "keep": keep_lines(row, g)},
                      ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def request_body(row: dict, spec: dict, cfg: dict, prompt: Path, g: Graph | None = None) -> dict:
    sys_part, user_tpl = prompt_parts(prompt)
    it = intents_by_name(spec)[row["intent"]]
    user = user_tpl.format(question=row["question"], note=it.get("teacher_note", ""),
                           keep="\n".join(f"- {x}" for x in keep_lines(row, g)), n=cfg["per_original"])
    return {"model": cfg["model"], "messages": [{"role": "system", "content": sys_part}, {"role": "user", "content": user}],
            **cfg["request"]}


def api_key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("DEEPSEEK_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(".env에 DEEPSEEK_API_KEY가 없다")


def http_post(url: str, body: dict, timeout: int = 300) -> tuple[int, dict]:
    """(상태, 본문). 네트워크 오류 · 본문을 읽다 끊김 · 200인데 JSON이 아닌 본문은 상태 0(재시도 대상)."""
    import http.client
    import urllib.error
    import urllib.request
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Authorization": f"Bearer {api_key()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            st, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            raw = e.read()
        except (http.client.HTTPException, OSError):
            return e.code, {"raw": ""}
        try:
            return e.code, json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return e.code, {"raw": raw[:300].decode("utf-8", "replace")}
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        return 0, {"raw": f"{type(e).__name__}: {str(e)[:200]}"}
    try:
        return st, json.loads(raw or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return 0, {"raw": "JSON이 아닌 본문"}


def generate(body: dict, cfg: dict) -> tuple[int, dict]:
    """재시도 대상이면 첫 호출 포함 최대 tries회. 끝까지 200이 아니면 (상태, 본문)을 돌려주고 호출한 쪽이 멈춘다."""
    import time
    r = cfg["retry"]
    st, js = 0, {}
    for i in range(r["tries"]):
        st, js = http_post(cfg["base_url"] + cfg["path"], body)
        if st == 200 or st not in r["retryable_status"]:
            return st, js
        if i < r["tries"] - 1:
            time.sleep(r["backoff_s"][min(i, len(r["backoff_s"]) - 1)])
    return st, js


def parse_questions(js: dict, n: int) -> tuple[list[str], str | None, dict]:
    """(문장들, 문제 코드, 정보).
    멈춤 코드(기록하지 않음): truncated(finish_reason=length) · halt:<finish_reason>(없음 · 모르는 값 · 시스템 중단).
    기록 코드: content_filter(문장 0개) · broken(JSON 깨짐) · short(n 미만)."""
    js = js if isinstance(js, dict) else {}
    choices = js.get("choices")
    ch = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
    fr = ch.get("finish_reason")
    info = {"usage": js.get("usage") or {}, "finish_reason": fr, "model": js.get("model")}
    if fr == "length":
        return [], "truncated", info
    if fr not in RECORD_FINISH:
        return [], f"halt:{fr}", info
    if fr == "content_filter":
        return [], "content_filter", info
    try:
        qs = json.loads((ch.get("message") or {}).get("content") or "")["questions"]
        if not isinstance(qs, list):
            raise TypeError("questions가 리스트가 아님")
        qs = [ws(x) for x in qs if isinstance(x, str) and ws(x)]
    except (json.JSONDecodeError, KeyError, TypeError):
        return [], "broken", info
    if len(qs) > n:
        qs = qs[:n]
    return qs, ("short" if len(qs) < n else None), info


def is_halt(problem: str | None) -> bool:
    return problem == "truncated" or (problem or "").startswith("halt:")


def error_message(js: dict) -> str:
    if not isinstance(js, dict):
        return ""
    e = js.get("error")
    if isinstance(e, dict):
        return str(e.get("message") or "")
    return str(e or js.get("raw") or "")


def append_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def done_ids(path: Path) -> dict[str, dict]:
    return {r["id"]: r for r in (read_jsonl(path) if path.exists() else []) if r.get("status") == 200}


def halted_path(attempts: Path) -> Path:
    return attempts.with_name(attempts.stem + "_halted.jsonl")


def cost(usage: dict, cfg: dict) -> float:
    pr = cfg["price_per_mtok"]
    hit = usage.get("prompt_cache_hit_tokens", 0) or 0
    miss = usage.get("prompt_cache_miss_tokens", (usage.get("prompt_tokens", 0) or 0) - hit) or 0
    return (miss * pr["input"] + hit * pr["cached_input"] + (usage.get("completion_tokens", 0) or 0) * pr["output"]) / 1e6


def check_accept(accept: list[str] | tuple = ()) -> tuple[str, ...]:
    bad = [a for a in accept if len(a) < ACCEPT_MIN or not re.fullmatch(r"[0-9a-f]+", a)]
    if bad:
        raise SystemExit(f"--accept-sha는 {ACCEPT_MIN}자리 이상의 소문자 16진수(해시 앞부분)만: {bad}")
    return tuple(accept)


def sha_ok(have: str | None, want: str, accept: tuple = ()) -> bool:
    have = have or ""
    return have == want or any(len(a) >= ACCEPT_MIN and have.startswith(a) for a in accept)


def as_sample(row: dict) -> dict:
    return {"intent": row["intent"], "slots": row["slots"], "answer": row.get("answer") or {}}


def check_recorded(recs: list[tuple[dict, dict]], spec: dict, g: Graph | None, prompt_sha: str | None, cfg_sha: str,
                   accept: tuple = ()) -> None:
    """이미 받은 기록(원문, 기록)이 지금 설정 · 원문과 같은지. 다르면 멈춘다. prompt_sha가 None이면 지시문은 보지 않는다
    (시험분 재사용: 표기 조치의 두 번째 지시문은 시험 지시문과 달라도 된다). input_sha는 --accept-sha로 넘길 수 없다."""
    bad_prompt, bad_cfg, bad_input = Counter(), Counter(), 0
    for row, rec in recs:
        if rec.get("input_sha") != input_sha(row, spec, g):
            bad_input += 1
        if prompt_sha is not None and not sha_ok(rec.get("prompt_sha"), prompt_sha, accept):
            bad_prompt[(rec.get("prompt_sha") or "없음")[:ACCEPT_MIN]] += 1
        if not sha_ok(rec.get("config_sha"), cfg_sha, accept):
            bad_cfg[(rec.get("config_sha") or "없음")[:ACCEPT_MIN]] += 1
    msgs = []
    if bad_input:
        msgs.append(f"원문 입력(질문 · teacher_note · 남길 표기)이 바뀐 기록 {bad_input}건(--accept-sha로 넘길 수 없다)")
    if bad_prompt:
        msgs.append(f"지시문 해시가 다른 기록 {dict(bad_prompt)}(지금 {prompt_sha[:ACCEPT_MIN]})")
    if bad_cfg:
        msgs.append(f"설정 해시가 다른 기록 {dict(bad_cfg)}(지금 {cfg_sha[:ACCEPT_MIN]})")
    if msgs:
        raise SystemExit("이미 받은 기록이 지금과 다르다: " + "; ".join(msgs)
                         + ". 이전 해시를 살리려면 새 AMENDMENTS에 적은 뒤 --accept-sha로 넘긴다")


def run_calls(rows: list[dict], attempts: Path, prompt: Path, workers: int, group: str = "all", accept: tuple = (),
              g: Graph | None = None) -> None:
    """원문마다 한 번 호출해 기록한다. 동시 호출 수만큼만 제출하고, 멈출 일이 생기면 새 제출을 그만둔다(이미 보낸 것은
    받아서 기록할 것만 기록). 끊기면 같은 설정으로 못 받은 원문부터 이어서 돌린다."""
    import concurrent.futures as cf
    spec, cfg = load_spec(), teacher_cfg()
    mode = reasoning_mode(cfg)
    own_graph = g is None
    g = load_graph() if own_graph else g
    try:
        guard([as_sample(r) for r in rows], spec, None, g)   # 이미 받은 원문 포함 전체
        prompt_sha, cfg_sha = file_sha(prompt), config_sha(cfg)
        done = done_ids(attempts)
        check_recorded([(r, done[r["id"]]) for r in rows if r["id"] in done], spec, g, prompt_sha, cfg_sha, accept)
        todo = [r for r in rows if r["id"] not in done]
        print(f"추론 모드 {mode} · 대상 {len(rows)}, 이미 받음 {len(rows) - len(todo)}, 이번 호출 {len(todo)} "
              f"(지시문 {prompt_sha[:12]}, 설정 {cfg_sha[:12]})")
        n_per = cfg["per_original"]
        stops = Counter()
        tok = Counter()
        total_cost, n_rec = 0.0, 0
        warned = False

        def add_usage(js: dict) -> None:
            nonlocal total_cost
            u = (js.get("usage") if isinstance(js, dict) else None) or {}
            for k in ("prompt_tokens", "prompt_cache_hit_tokens", "completion_tokens"):
                tok[k] += u.get(k, 0) or 0
            rt = reasoning_info(js)["reasoning_tokens"]
            tok["reasoning_tokens"] += rt or 0
            total_cost += cost(u, cfg)

        def halt(r: dict, reason: str, info: dict, extra: dict | None = None) -> None:
            append_jsonl(halted_path(attempts), [{"id": r["id"], "reason": reason, "finish_reason": info["finish_reason"],
                                                  "usage": info["usage"], "prompt_sha": prompt_sha, "config_sha": cfg_sha,
                                                  **(extra or {})}])
            stops[reason] += 1

        def record(r: dict, qs: list[str], problem: str | None, info: dict) -> None:
            nonlocal n_rec
            append_jsonl(attempts, [{"id": r["id"], "intent": r["intent"], "status": 200, "questions": qs,
                                     "problem": problem, "info": info, "prompt_sha": prompt_sha, "config_sha": cfg_sha,
                                     "input_sha": input_sha(r, spec, g), "group": group}])
            n_rec += 1

        with cf.ThreadPoolExecutor(max_workers=workers) as ex:
            queue = iter(todo)
            pending: dict = {}

            def fill() -> None:
                while not stops and len(pending) < workers:
                    r = next(queue, None)
                    if r is None:
                        return
                    pending[ex.submit(generate, request_body(r, spec, cfg, prompt, g), cfg)] = r

            fill()
            while pending:
                finished, _ = cf.wait(pending, return_when=cf.FIRST_COMPLETED)
                for fu in finished:
                    r = pending.pop(fu)
                    try:
                        st, js = fu.result()
                    except Exception as e:  # noqa: BLE001 — 예외도 멈춤(받은 것은 이미 기록됨)
                        stops[f"exception {type(e).__name__}"] += 1
                        continue
                    add_usage(js)
                    if st == 400 and RISK_400 in error_message(js).lower():
                        record(r, [], "content_risk_400", {"usage": (js or {}).get("usage") or {}, "status": 400})
                        continue
                    if st != 200:
                        stops[f"status {st}"] += 1
                        continue
                    qs, problem, info = parse_questions(js, n_per)
                    if is_halt(problem):
                        halt(r, problem, info)
                        continue
                    if info["finish_reason"] == "stop":   # content_filter · 400 위험 응답은 추론 검사를 하지 않는다(12-08)
                        ri = reasoning_info(js)
                        if ri["reasoning_tokens"] is None:
                            tok["reasoning_field_missing"] += 1
                        why = reasoning_problem(ri, mode)
                        if why:
                            if not warned:
                                print(f"경고: {why} 응답이 처음 나왔다({r['id']}) — 새 제출을 멈춘다")
                                warned = True
                            halt(r, why, info, {"reasoning_chars": ri["reasoning_chars"]})
                            continue
                    record(r, qs, problem, info)
                fill()
    finally:
        if own_graph:
            g.drv.close()
    print(f"기록 {n_rec}, 토큰 입력 {tok['prompt_tokens']}(캐시 {tok['prompt_cache_hit_tokens']}) · "
          f"출력 {tok['completion_tokens']} · 추론 {tok['reasoning_tokens']}, 추론 필드 없는 stop 응답 "
          f"{tok['reasoning_field_missing']}, 추정 비용 {total_cost:.4f}달러(할인 시간대 단가, 멈춘 응답 포함)")
    if stops:
        raise SystemExit(f"멈춤: {dict(stops)} — 원인을 해결한 뒤 같은 명령으로 이어서 돌린다(받은 원문은 건너뜀)")


def cmd_trial(a) -> None:
    base = read_jsonl(OUT / "base_paraphrase.jsonl")
    rows = [r for r in base if r["trial"]]
    if len(rows) != 25:
        raise SystemExit(f"시험 원문이 25개가 아님: {len(rows)}")
    run_calls(rows, TRIAL_ATTEMPTS, ROOT / teacher_cfg()["prompt_file"], workers=5, accept=check_accept(a.accept_sha))


def received(attempts: Path) -> dict[str, dict]:
    return done_ids(attempts)


def _flex(s: str) -> str:
    """글자 사이 공백을 허용하는 정규식(슬롯 검사가 공백을 떼고 비교하는 것과 맞춘다)."""
    return r"\s*".join(re.escape(c) for c in s if not c.isspace())


def mask_sentence(sentence: str, row: dict, g: Graph | None = None) -> str:
    """다양성 측정용 가림. 슬롯 검사(SlotCheck)가 인정하는 표기를 같은 범위로 <S>로 바꾼다.
    조문 · 항: (법령명|약칭)(의 · 에서 · 에서의)?(제)?N조(의B)?((제)?M항)?, 판례: 법원명 (의)? 사건번호 · 각각,
    target_kind: 값과 다른 표기 각각, 성분: 원문 표기 · 영문 · 별칭 · 사전 한글명 각각."""
    chk = SlotCheck(g) if g is not None else None
    law_names = (lambda law: chk.law_names(law)) if chk else (lambda law: {law})
    structured, terms = [], set()
    for k, v in row["slots"].items():
        t = v["type"]
        if t in ("article", "paragraph"):
            laws = "|".join(_flex(n) for n in sorted(law_names(v["law"]), key=len, reverse=True))
            branch = rf"\s*의\s*{v['branch']}(?![0-9])" if v["branch"] else r"(?!\s*의\s*[0-9])"
            para = rf"(?:\s*(?:제\s*)?(?<![0-9]){v['no']}\s*항)?" if t == "paragraph" else ""
            structured.append(rf"(?:(?:{laws})\s*(?:에서의|에서|의)?\s*)?(?:제\s*)?(?<![0-9]){v['number']}\s*조{branch}{para}")
            terms |= set(law_names(v["law"]))
        elif t == "law":
            terms |= set(law_names(v["name"]))
        elif t == "case":
            structured.append(rf"{_flex(v['court'])}\s*(?:의\s*)?{_flex(v['case_no'])}")
            terms |= {v["court"], v["case_no"]}
        elif t == "ingredient":
            names = chk.ing_names(v["uid"]) if chk else {v["name"]}
            ko = ko_names().get(v["uid"])
            terms |= set(names) | {v["name"], ingredient_label(v["name"], v["uid"], row["forms"].get(k, "en"))}
            if ko:
                terms.add(ko)
        elif t == "disposition":
            terms.add(v["violation"])
        elif k == "target_kind":
            terms |= {v["value"], v["alt"]}
        elif v.get("value"):
            terms.add(v["value"])
    s = ws(sentence)
    for p in structured:
        s = re.sub(p, "<S>", s, flags=re.I)
    for x in sorted((x for x in terms if x and len(x.strip()) >= 2), key=len, reverse=True):
        s = re.sub(_flex(x), "<S>", s, flags=re.I)
    return re.sub(r"<S>(?:\s*<S>)+", "<S>", s)


def masked_grams(sentence: str, row: dict, g: Graph | None = None):
    from grouping import grams
    return grams(mask_sentence(sentence, row, g))


def length_bad(q: str, orig: str) -> bool:
    lo, hi = len(ws(orig)) / 3, max(len(ws(orig)) * 2, len(ws(orig)) + 40)
    return not lo <= len(ws(q)) <= hi


def sentence_codes(chk: SlotCheck, row: dict, q: str) -> dict:
    """한 문장의 코드: 탈락(slot) · 따로 세는 것(length · same · mask · form)."""
    from mfds.disposition import has_mask
    from grouping import ARTICLE_MASK, LAW_MASK
    out = {"slot": [], "other": []}
    if row["intent"] != "no_query":
        out["slot"] = chk.check(row["intent"], row["slots"], row["forms"], q)
    if length_bad(q, row["question"]):
        out["other"].append("length")
    if ws(q) == ws(row["question"]):
        out["other"].append("same")
    if has_mask(q) or ARTICLE_MASK in q or LAW_MASK in q:
        out["other"].append("mask")
    for k, v in row["slots"].items():
        if v["type"] == "ingredient":
            want = row["forms"].get(k, "en")
            got = form_of(q, v["name"], ko_names().get(v["uid"]))
            if got != want:
                out["other"].append(f"form_{want}")
                break
    return out


def cmd_trial_report(a) -> None:
    import csv
    spec = load_spec()
    base = {r["id"]: r for r in read_jsonl(OUT / "base_paraphrase.jsonl") if r["trial"]}
    rec = received(TRIAL_ATTEMPTS)
    missing = [sid for sid in base if sid not in rec]
    if missing:
        raise SystemExit(f"시험 원문 {len(missing)}/{len(base)}개를 아직 받지 못했다 — trial을 같은 명령으로 이어서 끝낸다"
                         "(200이 아닌 응답은 탈락이 아니라 이어 돌릴 대상)")
    n_per = teacher_cfg()["per_original"]
    g = load_graph()
    try:
        stale = [sid for sid, row in base.items() if rec[sid].get("input_sha") != input_sha(row, spec, g)]
        if stale:
            raise SystemExit(f"원문 입력이 바뀐 시험 기록 {len(stale)}건 — 옛 출력을 새 원문에 대고 채점하지 않는다")
        chk = SlotCheck(g)
    finally:
        g.drv.close()
    sents = []   # (id, row, k, 문장)
    slot_den, slot_fail = 0, 0
    other = Counter()
    form_den, form_bad = Counter(), Counter()
    problems = Counter(rec[sid].get("problem") for sid in base if rec[sid].get("problem"))
    for sid, row in base.items():
        qs = rec[sid]["questions"]
        missing_n = n_per - len(qs)
        if row["intent"] != "no_query":
            slot_den += n_per
            slot_fail += missing_n   # 깨짐 · 부족 · 검열(content_filter · content_risk_400) → 모자란 문장을 슬롯 탈락으로
        for k, q in enumerate(qs):
            sents.append((sid, row, k, q))
            c = sentence_codes(chk, row, q)
            if row["intent"] != "no_query" and c["slot"]:
                slot_fail += 1
            for o in c["other"]:
                other[o.split("_")[0]] += 1
            ing_keys = [kk for kk, v in row["slots"].items() if v["type"] == "ingredient"]
            if ing_keys:
                f = row["forms"].get(ing_keys[0], "en")
                form_den[f] += 1
                if any(o.startswith("form_") for o in c["other"]):
                    form_bad[f] += 1
    # 다양성: 받은 바꿔 쓰기 2개 이상인 원문의 문장 중, 같은 원문의 다른 문장과 가린 5-gram Jaccard ≥ 0.8
    from grouping import jaccard
    by_orig = defaultdict(list)
    for sid, row, k, q in sents:
        by_orig[sid].append((row, q))
    div_den, div_dup = 0, 0
    for sid, lst in by_orig.items():
        if len(lst) < 2:
            continue
        gs = [masked_grams(q, row, g) for row, q in lst]
        for i in range(len(gs)):
            div_den += 1
            if any(jaccard(gs[i], gs[j]) >= 0.8 for j in range(len(gs)) if j != i):
                div_dup += 1
    slot_rate = slot_fail / slot_den if slot_den else 1.0
    div_rate = div_dup / div_den if div_den else 1.0
    fm_total = sum(form_bad.values()) / sum(form_den.values()) if sum(form_den.values()) else 0.0
    print(f"받은 원문 {len(base)}/{len(base)}, 문장 {len(sents)}")
    print(f"문제 코드별 원문 수(판정 기준과 별개): {dict(sorted(problems.items()))}")
    print(f"슬롯 보존 탈락 {slot_fail}/{slot_den} = {slot_rate:.1%} (기준 > {SLOT_FAIL_MAX:.0%} 이면 전환)")
    print(f"다양성(근접 중복) {div_dup}/{div_den} = {div_rate:.1%} (기준 > {DIVERSITY_MAX:.0%} 이면 전환)")
    print(f"따로 세는 것(탈락 아님): {dict(other)}")
    print(f"성분 표기 불일치 {sum(form_bad.values())}/{sum(form_den.values())} = {fm_total:.1%}, 표기별 "
          + ", ".join(f"{f} {form_bad[f]}/{form_den[f]}" for f in FORMS)
          + (f" → {FORM_MISMATCH_ACT:.0%} 초과: 본 생성 전에 미리 정한 조치" if fm_total > FORM_MISMATCH_ACT else ""))
    # 판정 시트: 125문장에서 시드로 의도마다 2개, 모자라면 다른 의도에서 시드 순서로 채워 50
    if not TRIAL_SHEET.exists():
        rng = random.Random(f"{spec['seed']}:trial_sheet")
        by_int = defaultdict(list)
        for sid, row, k, q in sorted(sents, key=lambda x: (x[0], x[2])):
            by_int[row["intent"]].append((sid, k, row, q))
        pick, rest = [], []
        for name in sorted(by_int):
            lst = by_int[name][:]
            rng.shuffle(lst)
            pick += lst[:2]
            rest += lst[2:]
        rng.shuffle(rest)
        pick += rest[:max(0, 50 - len(pick))]
        TRIAL_SHEET.parent.mkdir(parents=True, exist_ok=True)
        with TRIAL_SHEET.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["sheet_id", "의도", "원문", "바꿔 쓴 문장", "판정(자연/어색)"])
            for i, (sid, k, row, q) in enumerate(pick[:50]):
                w.writerow([f"t{i:02d}", row["intent"], row["question"], q, ""])
        print(f"판정 시트 {min(50, len(pick))}문장 → {show(TRIAL_SHEET)} (git 밖)")
    verdicts = {"slot": slot_rate <= SLOT_FAIL_MAX, "diversity": div_rate <= DIVERSITY_MAX}
    print(f"자동 기준 통과: {verdicts} (자연스러움은 판정 뒤 trial-extract)")


def cmd_trial_extract(a) -> None:
    """판정 시트에서 id와 판정만 eval/ft_trial_judgments.csv로 내보내고 어색 비율을 낸다."""
    import csv
    rows = list(csv.DictReader(TRIAL_SHEET.open(encoding="utf-8-sig")))
    vals = [(r["sheet_id"], (r["판정(자연/어색)"] or "").strip()) for r in rows]
    bad = [v for _, v in vals if v not in ("자연", "어색")]
    if bad:
        raise SystemExit(f"판정이 비었거나 '자연/어색'이 아닌 칸 {len(bad)}개")
    with JUDGMENTS.open("w", encoding="utf-8", newline="\n") as f:
        f.write("sheet_id,판정\n")
        for i, v in vals:
            f.write(f"{i},{v}\n")
    awk = sum(v == "어색" for _, v in vals)
    rate = awk / len(vals)
    print(f"어색한 한국어 {awk}/{len(vals)} = {rate:.1%} (기준 > {AWKWARD_MAX:.0%} 이면 전환) → {show(JUDGMENTS)}")


def cmd_paraphrase(a) -> None:
    spec, cfg = load_spec(), teacher_cfg()
    accept = check_accept(a.accept_sha)
    all_base = read_jsonl(OUT / "base_paraphrase.jsonl")
    ing = set(spec["ingredient_intents"])
    if a.group == "ingredient":
        base = [r for r in all_base if r["intent"] in ing]
    elif a.group == "other":
        base = [r for r in all_base if r["intent"] not in ing]
    else:
        base = all_base
    prompt = ROOT / (a.prompt or cfg["prompt_file"])
    g = load_graph()
    try:
        guard([as_sample(r) for r in base], spec, None, g)   # 시험분을 옮겨 쓰기 전에, 시험 원문 포함 그룹 전체
        trial = received(TRIAL_ATTEMPTS)
        reuse = [r for r in base if r["trial"]]
        if any(r["id"] not in trial for r in reuse):
            raise SystemExit("시험 출력이 없는 시험 원문이 있다(trial을 먼저 끝낸다)")
        done = done_ids(PARA_ATTEMPTS)
        # 시험과 같은 설정인지(지시문은 표기 조치 때문에 달라도 된다), 원문이 그대로인지
        check_recorded([(r, done.get(r["id"]) or trial[r["id"]]) for r in reuse], spec, g, None, config_sha(cfg), accept)
        carry = [dict(trial[r["id"]], reused_from_trial=True) for r in reuse if r["id"] not in done]
        if carry:
            append_jsonl(PARA_ATTEMPTS, carry)   # 시험분은 다시 보내지 않고 시험 출력을 가져온다
        rows = [r for r in base if not r["trial"]]
        run_calls(rows, PARA_ATTEMPTS, prompt, workers=a.workers, group=a.group, accept=accept, g=g)
    finally:
        g.drv.close()
    got = done_ids(PARA_ATTEMPTS)
    n_sent = sum(len(got[r["id"]]["questions"]) for r in all_base if r["id"] in got)
    print(f"바꿔 쓰기 받은 원문 {len(got)}, 문장 {n_sent} → {show(PARA_ATTEMPTS)} sha256 {file_sha(PARA_ATTEMPTS)[:12]}")


# ---------------------------------------------------------------- 형식 확인(24 기록 직전 1회, D1 플랜 2단계 1번)


FORMAT_CHECK_Q = "주말에 집에서 만들기 쉬운 파스타 요리법을 알려 주세요."
# 장부용 한 줄(AMENDMENTS 24 항목 5에 그대로 붙임). 24 초안 g0가 이 정규식으로 찾고 해시 넷을 다시 계산한다.
LEDGER_RE = re.compile(
    r"형식 확인: 모드 (?P<mode>required|absent_ok) · 호출 (?P<calls>\d+)회 · 상태 200 · 종료 stop · 문장 (?P<n>\d+) · "
    r"(?P<rt>추론 토큰 0|추론 토큰 필드 없음\(사용자 판단 채택\)) · reasoning_content 없음 · "
    r"입력 (?P<inp>\d+)\(캐시 (?P<hit>\d+)\) · 출력 (?P<out>\d+) · 비용 \$(?P<cost>[0-9.]+) · "
    r"ft_data\.py sha256 (?P<code>[0-9a-f]{12}) · 지시문 파일 sha256 (?P<prompt>[0-9a-f]{12}) · "
    r"설정 파일 sha256 (?P<cfgfile>[0-9a-f]{12}) · 설정 config_sha (?P<cfgsha>[0-9a-f]{12})")


def format_check_overlap(q: str) -> str | None:
    """고정 문장이 base 원문 · train_intents.yaml 문장 · 평가 문장과 겹치면(같은 문장 또는 5-gram Jaccard ≥ 0.8) 이유."""
    from grouping import grams, jaccard
    spec = load_spec()
    texts = [r["question"] for m in MODES for r in (read_jsonl(OUT / f"base_{m}.jsonl")
                                                    if (OUT / f"base_{m}.jsonl").exists() else [])]
    texts += list((spec.get("no_query") or {}).get("sentences") or [])
    texts += eval_strings_recursive() + eval_items_masked()
    gq = grams(ws(q))
    for t in texts:
        if not isinstance(t, str):
            continue
        if ws(t) == ws(q) or jaccard(gq, grams(ws(t))) >= 0.8:
            return "고정 문장이 기존 문장과 겹친다"
    return None


def cmd_format_check(a) -> None:
    spec, cfg = load_spec(), teacher_cfg()
    mode = reasoning_mode(cfg)
    prompt = ROOT / cfg["prompt_file"]
    hashes = {"code": file_sha(Path(__file__))[:12], "prompt": file_sha(prompt)[:12],
              "cfgfile": file_sha(TEACHER_CFG)[:12], "cfgsha": config_sha(cfg)[:12]}
    why = format_check_overlap(FORMAT_CHECK_Q)
    if why:
        raise SystemExit(f"형식 확인 중단: {why}(호출 0회)")
    row = {"id": "format_check", "intent": "no_query", "question": FORMAT_CHECK_Q, "slots": {}, "forms": {}}
    body = request_body(row, spec, cfg, prompt)
    print(f"형식 확인 대상: 모델 {body['model']} · 요청 키 {sorted(cfg['request'])} · 모드 {mode} · "
          f"질문 {len(FORMAT_CHECK_Q)}자 · 해시 {hashes}")
    if not a.yes:
        print("호출하지 않음(--yes를 주면 1회 보낸다. 429 · 5xx는 최대 재시도 횟수까지 더 나갈 수 있다)")
        return
    calls = [0]
    real = globals()["http_post"]

    def counted(url, b, *args, **kw):
        calls[0] += 1
        return real(url, b, *args, **kw)
    globals()["http_post"] = counted
    try:
        st, js = generate(body, cfg)
    finally:
        globals()["http_post"] = real
    js = js if isinstance(js, dict) else {}
    usage = js.get("usage") if isinstance(js.get("usage"), dict) else {}
    print(f"호출 {calls[0]}회 · 상태 {st}")
    if st != 200:
        raise SystemExit(f"형식 확인 불통과: 상태 {st} — {error_message(js)[:200]}")
    qs, problem, info = parse_questions(js, cfg["per_original"])
    ri = reasoning_info(js)
    print(f"종료 {info['finish_reason']} · 문장 {len(qs)} · 문제 {problem} · 추론 토큰 {ri['reasoning_tokens']} · "
          f"reasoning_content {ri['reasoning_chars']}자 · usage {json.dumps(usage, ensure_ascii=False)}")
    if info["finish_reason"] != "stop":
        raise SystemExit(f"형식 확인 불통과: 종료 {info['finish_reason']}")
    if problem:
        raise SystemExit(f"형식 확인 불통과: 응답 문제 {problem}")
    if ri["reasoning_chars"] > 0:
        raise SystemExit("형식 확인 불통과: 생각 내용(reasoning_content)이 왔다")
    if (ri["reasoning_tokens"] or 0) > 0:
        raise SystemExit("형식 확인 불통과: 생각 끄기가 무시됐다(추론 토큰 > 0)")
    if ri["reasoning_tokens"] is None:
        if mode == "required":
            ch = (js.get("choices") or [{}])[0]
            msg = ch.get("message") or {}
            print(f"판단용: message 키 {sorted(msg)} · usage 키 {sorted(usage)} · completion_tokens "
                  f"{usage.get('completion_tokens')} · message.content {len(msg.get('content') or '')}자(JSON 구문 포함)")
            raise SystemExit("형식 확인 판단 필요: 추론 토큰 필드가 없다(0으로 읽지 않음). 사용자 판단 뒤 "
                             "reasoning_field를 absent_ok로 바꾸고 다시 확인한다")
        rt = "추론 토큰 필드 없음(사용자 판단 채택)"
    else:
        rt = "추론 토큰 0"
    hit = usage.get("prompt_cache_hit_tokens", 0) or 0
    line = (f"형식 확인: 모드 {mode} · 호출 {calls[0]}회 · 상태 200 · 종료 stop · 문장 {len(qs)} · {rt} · "
            f"reasoning_content 없음 · 입력 {usage.get('prompt_tokens', 0) or 0}(캐시 {hit}) · "
            f"출력 {usage.get('completion_tokens', 0) or 0} · 비용 ${cost(usage, cfg):.6f} · "
            f"ft_data.py sha256 {hashes['code']} · 지시문 파일 sha256 {hashes['prompt']} · "
            f"설정 파일 sha256 {hashes['cfgfile']} · 설정 config_sha {hashes['cfgsha']}")
    assert LEDGER_RE.fullmatch(line), line
    print(line)


# ---------------------------------------------------------------- main


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("slots", "base"):
        p = sub.add_parser(name)
        p.add_argument("--mode", choices=MODES, required=True)
        p.add_argument("--force", action="store_true")
    sub.add_parser("check-frames")
    accept_help = "받아 줄 이전 지시문 · 설정 해시(앞 12자리 이상). 새 AMENDMENTS에 먼저 적은 것만 쓴다(운영 규칙)"
    p = sub.add_parser("trial")
    p.add_argument("--accept-sha", action="append", default=[], help=accept_help)
    sub.add_parser("trial-report")
    sub.add_parser("trial-extract")
    p = sub.add_parser("format-check")
    p.add_argument("--yes", action="store_true", help="실제로 1회 보낸다(없으면 요약만)")
    p = sub.add_parser("paraphrase")
    p.add_argument("--group", choices=("all", "ingredient", "other"), default="all")
    p.add_argument("--prompt", help="교사 지시문(표기 불일치 30% 초과 조치 때만 두 번째 지시문)")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--accept-sha", action="append", default=[], help=accept_help)
    a = ap.parse_args()
    {"slots": cmd_slots, "base": cmd_base, "check-frames": cmd_check_frames, "trial": cmd_trial,
     "trial-report": cmd_trial_report, "trial-extract": cmd_trial_extract, "paraphrase": cmd_paraphrase,
     "format-check": cmd_format_check}[a.cmd](a)


if __name__ == "__main__":
    main()
