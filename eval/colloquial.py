"""구어체 평가 세트 생성(PREREG 4-2-1, 2026-11-10 사용자 결정): v1 문항마다 일반인 말투 짝 하나.

- 대상: T1 · T3 · T7(정답이 전부 삭제 조문인 문항 제외, 입력은 "조문 + 법령명 가림" `question_law_masked`),
  Text2Cypher 출처 T2 · T4(M4는 `m4_resolved_t2c.json` 목록만) · T6, 거절 세트(T5). 입력은 v1 `question`
- 바꿔 쓰는 모델: Google Gemini 4 Argon(답변 천장 OpenAI · 학습 교사 DeepSeek · 평가 Qwen과 다른 벤더),
  temperature 0, 생각 수준 low(끌 수 없음, 최저). 정답과 성분 한글명 사전은 보여 주지 않는다
- 자동 검사(PREREG 216~221): 실패하면 고정 재시도 프롬프트로 한 번 더, 두 번 실패하면 뺀다. 문항당 생성은 최대 2회.
  실행 오류(네트워크 · 5xx · 한도)는 생성 시도로 세지 않는다. 응답이 왔는데 JSON이 깨졌거나 잘렸으면 1회로 센다
- 성분 슬롯은 영문 이름 · aliases · 사전 한글명 중 하나가 있으면 통과, 없으면 "사전 밖 이름"(빼지 않고 사람 확인).
  복합 성분 `A + B`(2026-11-28 사용자 결정, PREREG 218 해석): 라벨 전체(또는 그 노드 aliases)가 있거나,
  구성 성분 하나하나가 영문 이름 · aliases · 사전 한글명 중 하나로 있으면 통과. 로마자 이름은 대소문자를 가리지 않는다
- 출력: `eval/evalset/v1/colloquial/`(git 제외). 시도 기록 `{split}_attempts.jsonl`(추가만), 결과 `{split}.jsonl`,
  학습 데이터 근접 중복 검사용 `strings.json`. 화면에는 건수 · 해시 · 토큰 · 비용만 낸다(문장 · 키는 출력하지 않음).
  산출물은 LF로 쓰고, 파일 해시는 `eval/prereg.py` `sha256`(텍스트는 LF 정규화)으로 잰다(AMENDMENTS 값과 같게)

    python eval/colloquial.py inputs [--split dev|test]
    python eval/colloquial.py run --split dev [--group t1t3t7|refusal|t2c] [--workers 4]   # 표준 API
    python eval/colloquial.py batch-submit --split test --group t1t3t7 --round 1            # Gemini 배치
    python eval/colloquial.py batch-submit --trial 5 --tag full                             # 시험(결과는 trial 파일)
    python eval/colloquial.py batch-status|batch-fetch|batch-cancel --split test --group t1t3t7 --round 1
    python eval/colloquial.py check --split dev                                             # 보고 · 2회차 대상
    python eval/colloquial.py finalize --split dev

사전 밖 이름 확인(PREREG 218): 사람 판정은 커밋된 `eval/colloquial_judgments.csv`(`scripts/colloquial_review.py --extract`)에서
읽는다. `안 보존`인 1회차 문장은 같은 설정의 재시도 프롬프트로 한 번 더 만들고(이유 줄 없음), 2회차 문장이면 뺀다.
"""

import argparse
import concurrent.futures as cf
import csv
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))

from grouping import ARTICLE_MASK, LAW_MASK  # noqa: E402
from prereg import sha256 as file_sha  # noqa: E402  파일 해시는 LF 정규화(AMENDMENTS와 같은 규칙). 산출물은 LF로 쓴다
from mfds.disposition import has_mask  # noqa: E402
from mfds.ingredients import normalize  # noqa: E402

V1 = ROOT / "eval" / "evalset" / "v1"
OUT = V1 / "colloquial"
M4_RESOLVED = V1 / "m4_resolved_t2c.json"
DICT_TSV = ROOT / "data" / "aliases" / "ingredient_ko.tsv"
JUDGMENTS = ROOT / "eval" / "colloquial_judgments.csv"  # 구어체 검수 판정(커밋, PREREG 228)
API = "https://generativelanguage.googleapis.com/v1beta"
MODEL = "gemini-4-argon"
THINKING = "low"
TEMPERATURE = 0
MAX_OUT = 16384
# USD / 1M 토큰(docs/api-cost.md, 2026-11-30까지): 입력 · 출력(생각 포함)
PRICE_STD = (2.0, 10.0)
PRICE_BATCH = (1.0, 5.0)
RETRYABLE = (0, 429, 500, 502, 503, 504)

GROUPS = {"t1t3t7": ("T1", "T3", "T7"), "refusal": ("T5",),
          "t2c": ("T2", "T4-M1", "T4-M2", "T4-M3", "T4-M4", "T6")}
GROUP_OF = {t: g for g, ts in GROUPS.items() for t in ts}
INGREDIENT_SLOTS = ("ing_a", "ing_b", "ingredient")
UNCHECKED_SLOTS = ("target_kind", "topic")  # PREREG 215 슬롯 목록 밖: 사람 검수만

# ---- 프롬프트(확정 전에는 dev로만 다듬는다) -----------------------------------------

SYSTEM = """너는 행정 · 법률 문장을 일반인이 실제로 쓸 질문으로 바꿔 쓰는 도구다. 지정된 JSON으로만 답한다.

공통 규칙:
- 일반인이 실제로 쓸 말투로 쓴다. 행정 · 법률 용어는 일상어로 바꾸고, 군더더기나 구어 표현을 써도 된다.
- 원문에 있는 사실을 더하거나 빼지 않는다. 묻는 내용도 바꾸지 않는다.
- 원문과 같은 문장을 내지 않는다.
- 결과는 질문 하나다. question에 그 문장만 넣는다."""

RULES = {
    "t1t3t7": """이 묶음의 규칙:
- 법령 이름과 조문 번호(제N조 등)를 넣지 않는다. 일반인은 대개 법령을 모른다.
- 원문의 "해당 조항" · "해당 법령" 같은 가림 표시는 일상어로 바꾸거나 뺀다. "<업체명>" 같은 꺾쇠 표시도 남기지 않는다.
- 어떤 규정을 어겼는지 · 무엇이 근거인지 묻는 질문이라는 점은 그대로 둔다.""",
    "t2c": """이 묶음의 규칙:
- 아래 "그대로 둘 값"은 글자 하나 바꾸지 말고 그대로 쓴다(따옴표는 빼도 된다).
- "뜻을 지킬 것"의 법령은 정식 이름이나 약칭 중 하나로 쓰고, 조문 번호는 그대로 둔다.
- 성분 이름은 일반인이 쓸 이름(한글 이름 포함)으로 자유롭게 써도 된다. 여러 성분이 섞인 것은 모든 성분이 드러나게 쓴다.""",
    "refusal": """이 묶음의 규칙:
- 아래 "그대로 둘 값"은 글자 하나 바꾸지 말고 그대로 쓴다(따옴표는 빼도 된다). 다른 부처 법령 이름은 줄이거나 바꾸지 않는다.
- "뜻을 지킬 것"의 법령은 정식 이름이나 약칭 중 하나로 쓰고, 조문 번호는 그대로 둔다(없는 조문 번호여도 그대로).
- 묻는 주제는 그대로 둔다.""",
}

USER = "[원문]\n{input}{slots}\n\n위 규칙대로 바꿔 쓴 질문 하나를 JSON으로 답한다."

RETRY = "\n\n앞에 만든 문장이 다음 검사에 실패했다. 규칙을 지켜 다시 만든다:\n{reasons}"

REASONS = {
    "article_left": "- 조문 번호(제N조 등)가 남았다. 넣지 않는다.",
    "law_left": "- 법령 이름이 남았다. 넣지 않는다.",
    "mask": "- \"해당 조항\" · \"해당 법령\" · 꺾쇠(<…>) 같은 가림 표시가 남았다.",
    "same": "- 원문과 같은 문장이다. 일반인 말투로 바꾼다.",
    "length_short": "- 원문보다 너무 짧다. 사실을 빼지 않는다.",
    "length_long": "- 원문보다 너무 길다. 사실을 더하지 않는다.",
    "parse": "- 지정된 JSON으로 답하지 않았다.",
    "truncated": "- 답이 중간에 끊겼다.",
    "blocked": "- 답이 나오지 않았다.",
    "slot_article_law": "- 법령 이름이 빠졌다. 정식 이름이나 약칭 중 하나로 넣는다.",
    "slot_article_no": "- 조문 번호가 빠졌다. 번호를 그대로 넣는다.",
    "slot_literal": "- \"그대로 둘 값\"이 글자 그대로 들어 있지 않다.",
    "slot_law_name": "- 법령 이름이 빠졌다. 정식 이름이나 약칭 중 하나로 넣는다.",
}

SCHEMA = {"type": "OBJECT", "properties": {"question": {"type": "STRING"}}, "required": ["question"]}

GEN_CONFIG = {"temperature": TEMPERATURE, "maxOutputTokens": MAX_OUT, "thinkingConfig": {"thinkingLevel": THINKING},
              "responseMimeType": "application/json", "responseSchema": SCHEMA}


def sha(s: str | bytes) -> str:
    return hashlib.sha256(s.encode("utf-8") if isinstance(s, str) else s).hexdigest()


FIRST_PROMPT_SHA = sha(json.dumps({"system": SYSTEM, "rules": RULES, "user": USER}, ensure_ascii=False, sort_keys=True))
RETRY_PROMPT_SHA = sha(json.dumps({"retry": RETRY, "reasons": REASONS}, ensure_ascii=False, sort_keys=True))
CONFIG_HASH = sha(json.dumps({"model": MODEL, "gen": GEN_CONFIG, "first": FIRST_PROMPT_SHA, "retry": RETRY_PROMPT_SHA},
                             sort_keys=True))


# ---- 대상 -------------------------------------------------------------------------

def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def m4_ids(split: str, path: Path = M4_RESOLVED) -> set[str]:
    return {x["id"] for x in json.loads(path.read_text(encoding="utf-8"))[split]}


def targets(split: str, v1: Path = V1) -> list[dict]:
    """구어체를 만들 원래 문항(id 순). 각 문항에 group · input을 붙인다."""
    items = [x for f in ("dev.jsonl", "test.jsonl", "refusal.jsonl") for x in read_jsonl(v1 / f) if x["split"] == split]
    m4 = m4_ids(split, v1 / M4_RESOLVED.name)
    out = []
    for x in items:
        g = GROUP_OF[x["type"]]
        if g == "t1t3t7" and x["meta"].get("answer_deleted") == "all":
            continue
        if x["type"] == "T4-M4" and x["id"] not in m4:
            continue
        out.append({**x, "group": g, "input": x["question_law_masked"] if g == "t1t3t7" else x["question"]})
    return sorted(out, key=lambda x: x["id"])


# ---- 슬롯 ---------------------------------------------------------------------------

def ws(s: str) -> str:
    """공백만 정규화(연속 공백 → 한 칸, 앞뒤 제거). PREREG 218: 그 밖의 정규화는 하지 않는다."""
    return re.sub(r"\s+", " ", s or "").strip()


def article_no(num: str) -> str:
    """uid 조번호 '58' · '23-3' → '58조' · '23조의3'(앞의 '제'는 없어도 통과)."""
    main, _, branch = num.partition("-")
    return f"{main}조의{branch}" if branch else f"{main}조"


CASE_NO = re.compile(r"\d{2,4}\s?[가-힣]{1,4}\s?\d+")


def case_parts(label: str) -> list[str]:
    """'특허법원 2015허1256 판결' → ['특허법원', '2015허1256']."""
    m = CASE_NO.search(label)
    if not m:
        raise ValueError(f"사건번호를 못 찾음: {label}")
    return [ws(label[:m.start()]), ws(m.group())]


@dataclass
class Checker:
    """자동 검사 도구: 조문 검사 Resolver · 법령 사전(scripts/extract.py snapshot_ctx), 성분 노드, 성분 한글명 사전."""
    resolver: object
    laws: object
    ingredients: dict[str, dict]            # uid → {name, aliases}
    ko: dict[str, set[str]] = field(default_factory=dict)
    law_names: dict[str, set[str]] = field(init=False)

    def __post_init__(self) -> None:
        self.law_names = defaultdict(set)
        for name, lid in self.laws.names.items():
            self.law_names[lid].add(name)
        for lid, title in self.laws.title.items():
            self.law_names[lid].add(title)

    # 성분 ----------------------------------------------------------------
    def ing_names(self, uid: str) -> set[str]:
        node = self.ingredients.get(uid)
        if node is None:
            raise SystemExit(f"성분 노드 없음: {uid}")
        return {node["name"], *node.get("aliases", []), *self.ko.get(uid, set())}

    def ingredient_ok(self, label: str, uid: str, sentence: str) -> bool:
        s = ws(sentence).lower()
        if any(ws(n).lower() in s for n in self.ing_names(uid)):
            return True
        ing = normalize(label)
        if ing is None or ing.uid != uid:
            raise SystemExit(f"성분 라벨 정규화가 uid와 다름: {label} → {ing and ing.uid} ≠ {uid}")
        if not ing.components:
            return False
        return all(any(ws(n).lower() in s for n in self.ing_names(c.uid)) for c in ing.components)

    # 문장 ----------------------------------------------------------------
    def law_ids_in(self, text: str) -> list[str]:
        from mfds.refs import norm_text
        r = self.resolver
        return [m.group("law") for m in r.pattern.finditer(norm_text(text)) if m.group("law")]

    def check(self, item: dict, sentence: str) -> tuple[list[str], list[str]]:
        """(실패 코드, 사전 밖 성분 라벨). 실패 코드가 비면 통과."""
        fails = []
        src = item["input"]
        if not (0.5 * len(ws(src)) <= len(ws(sentence)) <= 3 * len(ws(src))):
            fails.append("length_short" if len(ws(sentence)) < 0.5 * len(ws(src)) else "length_long")
        if has_mask(sentence) or ARTICLE_MASK in sentence or LAW_MASK in sentence:
            fails.append("mask")
        if ws(sentence) == ws(src):
            fails.append("same")
        ood: list[str] = []
        if item["group"] == "t1t3t7":
            if self.resolver.resolve(sentence).article_uids:
                fails.append("article_left")
            if self.law_ids_in(sentence):
                fails.append("law_left")
            return fails, ood
        s = ws(sentence)
        for key, slot in item.get("slots", {}).items():
            label, uid = slot.get("label") or "", slot.get("uid")
            if key in UNCHECKED_SLOTS:
                continue
            if key in INGREDIENT_SLOTS:
                if not self.ingredient_ok(label, uid, sentence):
                    ood.append(label)
            elif key == "article":
                lid, num = uid.split(":")[1], uid.split(":")[2]
                if not any(ws(n) in s for n in self.law_names[lid]):
                    fails.append("slot_article_law")
                if article_no(num) not in s.replace(" ", ""):
                    fails.append("slot_article_no")
            elif key == "case":
                if not all(p in s for p in case_parts(label)):
                    fails.append("slot_literal")
            elif key in ("disposition", "industry", "disp_type"):
                if ws(label) not in s:
                    fails.append("slot_literal")
            elif key == "law_name":
                if uid:  # 법령 사전에 있는 법령: 정식 이름 · 약칭 중 하나
                    if not any(ws(n) in s for n in self.law_names[uid.split(":")[1]]):
                        fails.append("slot_law_name")
                elif ws(label) not in s:  # 사전에 없는 타 부처 법령: 라벨 글자 그대로
                    fails.append("slot_literal")
            elif key == "article_no":
                if article_no(label) not in s.replace(" ", ""):
                    fails.append("slot_article_no")
            else:
                raise SystemExit(f"모르는 슬롯: {key}")
        return sorted(set(fails)), ood


def ingredient_nodes() -> dict[str, dict]:
    from mfds.load import parse_dur
    from extract import SNAPSHOT
    body = parse_dur.find_body(sorted((SNAPSHOT / "admrul" / "body").glob("*.xml")))
    g = parse_dur.parse(body)
    return {uid: {"name": p["name"], "aliases": p["aliases"]} for uid, (label, p) in g.nodes.items()
            if uid.startswith("ing:")}


def read_dict(path: Path = DICT_TSV) -> tuple[dict[str, set[str]], str | None]:
    """성분 한글명 사전(uid · ko_name · source_en, 머리줄 1줄). 없으면 빈 사전."""
    if not path.exists():
        return {}, None
    ko: dict[str, set[str]] = defaultdict(set)
    lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    for line in lines[1:]:
        uid, name = line.split("\t")[:2]
        ko[uid].add(name)
    return ko, file_sha(path)


@lru_cache(maxsize=1)
def checker() -> Checker:
    from extract import snapshot_ctx
    ctx = snapshot_ctx()
    ko, _ = read_dict()
    return Checker(ctx.r, ctx.laws, ingredient_nodes(), ko)


# ---- 프롬프트 만들기 -------------------------------------------------------------------

def slot_lines(item: dict, laws) -> str:
    keep, sense = [], []
    for key, slot in item.get("slots", {}).items():
        label, uid = slot.get("label") or "", slot.get("uid")
        if key == "article":
            lid = uid.split(":")[1]
            sense.append(f"- 법령: {laws.title.get(lid, label)}(정식 이름이나 약칭으로)")
            sense.append(f"- 조문 번호: 제{article_no(uid.split(':')[2])}(번호 그대로)")
        elif key == "case":
            keep += [f"- {p}" for p in case_parts(label)]
        elif key in ("disposition", "industry", "disp_type"):
            keep.append(f"- {label}")
        elif key in INGREDIENT_SLOTS:
            sense.append(f"- 성분: {label}(일반인이 쓸 이름으로 자유롭게)")
        elif key == "target_kind":
            sense.append(f"- 하위 법령 종류: {label}")
        elif key == "law_name" and uid:
            sense.append(f"- 법령: {label}(정식 이름이나 약칭으로)")
        elif key == "law_name":  # 법령 사전에 없는 타 부처 법령: 검사가 글자 그대로를 요구한다
            keep.append(f"- {label}")
        elif key == "article_no":
            sense.append(f"- 조문 번호: 제{article_no(label)}(번호 그대로)")
        elif key == "topic":
            sense.append(f"- 주제: {label}")
    out = ""
    if keep:
        out += "\n\n[그대로 둘 값]\n" + "\n".join(keep)
    if sense:
        out += "\n\n[뜻을 지킬 것]\n" + "\n".join(sense)
    return out


def user_message(item: dict, laws, reasons: list[str] | None = None) -> str:
    msg = USER.format(input=item["input"], slots=slot_lines(item, laws) if item["group"] != "t1t3t7" else "")
    if reasons is not None:  # 성분 안 보존 재시도(PREREG 218)는 실패 코드가 없어 이유 줄이 빈 고정 문안만 붙는다
        msg += RETRY.format(reasons="\n".join(REASONS[r] for r in reasons))
    return msg


def request_body(item: dict, laws, reasons: list[str] | None = None) -> dict:
    return {"systemInstruction": {"parts": [{"text": SYSTEM + "\n\n" + RULES[item["group"]]}]},
            "contents": [{"role": "user", "parts": [{"text": user_message(item, laws, reasons)}]}],
            "generationConfig": GEN_CONFIG}


# ---- HTTP -----------------------------------------------------------------------------

def api_key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(".env에 GEMINI_API_KEY가 없다")


def call(method: str, path: str, body: dict | None = None, timeout: int = 300) -> tuple[int, dict]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{API}/{path}", data=data, method=method,
                                 headers={"x-goog-api-key": api_key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"raw": raw[:300].decode("utf-8", "replace")}
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        return 0, {"raw": str(e)[:300]}


def generate(body: dict, tries: int = 4) -> tuple[int, dict]:
    """표준 API 한 건. 실행 오류는 재시도하고, 끝까지 실패하면 (상태, 본문)을 돌려준다(시도로 세지 않음)."""
    for i in range(tries):
        st, js = call("POST", f"models/{MODEL}:generateContent", body)
        if st == 200 or st not in RETRYABLE:
            return st, js
        time.sleep(5 * 3 ** i)
    return st, js


# ---- 응답 · 시도 기록 -------------------------------------------------------------------

def parse_response(js: dict) -> tuple[str | None, str | None, dict]:
    """(문장, 실패 코드, 정보). 실패 코드: blocked · truncated · parse(생성 1회로 셈)."""
    info = {"usage": js.get("usageMetadata") or {}, "model_version": js.get("modelVersion")}
    cands = js.get("candidates") or []
    if not cands:
        info["finish"] = (js.get("promptFeedback") or {}).get("blockReason") or "none"
        return None, "blocked", info
    c = cands[0]
    info["finish"] = c.get("finishReason")
    if info["finish"] == "MAX_TOKENS":
        return None, "truncated", info
    if info["finish"] not in ("STOP", None):
        return None, "blocked", info
    text = "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []) if not p.get("thought"))
    try:
        q = json.loads(text).get("question")
    except (json.JSONDecodeError, AttributeError):
        return None, "parse", info
    if not isinstance(q, str) or not q.strip():
        return None, "parse", info
    return q.strip(), None, info


def attempt_record(item: dict, rnd: int, mode: str, js: dict, chk: Checker) -> dict:
    sentence, fail, info = parse_response(js)
    if sentence is None:
        fails, ood = [fail], []
    else:
        fails, ood = chk.check(item, sentence)
    return {"id": item["id"], "round": rnd, "mode": mode, "config": CONFIG_HASH, "sentence": sentence,
            "fails": fails, "ood": ood, "at": datetime.now(timezone.utc).isoformat(), **info}


def attempts_path(split: str) -> Path:
    return OUT / f"{split}_attempts.jsonl"


def read_attempts(path: Path) -> dict[str, dict[int, dict]]:
    """문항 id → 회차 → 기록. 같은 회차가 두 번이면 멈춘다(이어서 돌릴 때 다시 만들지 않는다)."""
    out: dict[str, dict[int, dict]] = defaultdict(dict)
    if not path.exists():
        return out
    for r in read_jsonl(path):
        if r["round"] in out[r["id"]]:
            raise SystemExit(f"같은 문항 · 회차가 두 번 기록됨: {r['id']} r{r['round']}")
        out[r["id"]][r["round"]] = r
    return out


def append(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def final_attempt(item_id: str, att: dict[str, dict[int, dict]],
                  rejects: frozenset = frozenset()) -> tuple[str, dict | None]:
    """(상태, 결과에 쓸 시도 기록). 상태는 todo1(첫 생성 전) · todo2(재시도 필요) · ok · dropped.
    rejects는 사람이 사전 밖 이름을 `안 보존`으로 판정한 (문항 id, 회차)다(PREREG 218, 자동 검사 실패와 같이 처리)."""
    a = att.get(item_id, {})
    if 1 not in a:
        return "todo1", None
    if not a[1]["fails"] and (item_id, 1) not in rejects:
        return "ok", a[1]
    if 2 not in a:
        return "todo2", None
    if not a[2]["fails"] and (item_id, 2) not in rejects:
        return "ok", a[2]
    return "dropped", None


def status(item_id: str, att: dict[str, dict[int, dict]], rejects: frozenset = frozenset()) -> str:
    return final_attempt(item_id, att, rejects)[0]


def todo(items: list[dict], att: dict, rnd: int, rejects: frozenset = frozenset()) -> list[dict]:
    return [x for x in items if status(x["id"], att, rejects) == f"todo{rnd}"]


# ---- 사람 판정(사전 밖 이름 확인) ----------------------------------------------------------

OOD_STAGE = "사전 밖 이름 확인"
OOD_STAGES = {f"{OOD_STAGE}(1회차)": 1, f"{OOD_STAGE}(2회차)": 2}
OOD_VALUES = ("보존", "안 보존")


def read_csv_rows(path: Path) -> list[dict]:
    """utf-8(BOM 있어도) → cp949(엑셀이 ANSI로 다시 저장한 경우) 순서로 읽는다."""
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp949"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SystemExit(f"{path}: utf-8 · cp949로 읽지 못했다")
    return list(csv.DictReader(text.splitlines(keepends=True)))


def ood_judged(path: Path | None = None) -> dict[tuple[str, int], str]:
    """판정 파일의 사전 밖 이름 확인 → {(원래 문항 id, 회차): 보존 | 안 보존}. 파일이 없으면 빈 사전.
    단계가 '사전 밖 이름 확인'으로 시작하는 행만 보고 표본 단계 행은 건너뛴다. 그 형태가 다르거나, 값이 다르거나,
    같은 (id, 단계)가 두 번이면 멈춘다(추출이 만들 수 없는 상태라 손으로 고친 흔적)."""
    path = path or JUDGMENTS
    if not path.exists():
        return {}
    out: dict[tuple[str, int], str] = {}
    seen: set[tuple[str, int]] = set()
    for r in read_csv_rows(path):
        stage = (r.get("단계") or "").strip()
        if not stage.startswith(OOD_STAGE):
            continue
        if stage not in OOD_STAGES:
            raise SystemExit(f"{path.name}: 모르는 단계 '{stage}'")
        key = ((r.get("원래 문항 id") or "").strip(), OOD_STAGES[stage])
        if key in seen:
            raise SystemExit(f"{path.name}: 같은 문항 · 단계가 두 번 있다 {key[0]} {stage}")
        seen.add(key)
        v = (r.get(OOD_STAGE) or "").strip()
        if not v:
            continue
        if v not in OOD_VALUES:
            raise SystemExit(f"{path.name}: {key[0]} 사전 밖 이름 확인 값 '{v}'(보존 / 안 보존만)")
        out[key] = v
    return out


def ood_rejects(path: Path | None = None) -> frozenset:
    return frozenset(k for k, v in ood_judged(path).items() if v == "안 보존")


def ood_needed(items: list[dict], att: dict, rejects: frozenset, chk: "Checker") -> list[tuple[str, int]]:
    """사람이 사전 밖 이름을 확인해야 하는 (문항 id, 회차): 지금 결과 문장 중 사전 밖 성분이 있는 것 전부.
    생성 시점 값이 아니라 `final_row`와 같이 지금 사전으로 다시 센다. 판정 대기 = 이 중 판정 파일에 값이 없는 것."""
    out = []
    for x in items:
        st, last = final_attempt(x["id"], att, rejects)
        if st == "ok" and chk.check(x, last["sentence"])[1]:
            out.append((x["id"], last["round"]))
    return out


def round_body(item: dict, rnd: int, att: dict, laws) -> dict:
    reasons = att[item["id"]][1]["fails"] if rnd == 2 else None
    return request_body(item, laws, reasons)


# ---- 비용 ------------------------------------------------------------------------------

def tokens(recs: list[dict]) -> Counter:
    t = Counter()
    for r in recs:
        u = r.get("usage") or {}
        t["입력"] += u.get("promptTokenCount", 0)
        t["출력"] += u.get("candidatesTokenCount", 0)
        t["생각"] += u.get("thoughtsTokenCount", 0)
    return t


def cost(t: Counter, price: tuple[float, float]) -> float:
    return round((t["입력"] * price[0] + (t["출력"] + t["생각"]) * price[1]) / 1e6, 4)


# ---- 명령 ------------------------------------------------------------------------------

def pick(split: str, group: str | None) -> list[dict]:
    xs = targets(split)
    return [x for x in xs if group is None or x["group"] == group]


def cmd_inputs(a) -> None:
    rep = {"설정 해시": CONFIG_HASH[:12], "첫 프롬프트 sha256": FIRST_PROMPT_SHA[:12],
           "재시도 프롬프트 sha256": RETRY_PROMPT_SHA[:12], "코드 sha256": file_sha(Path(__file__))[:12]}
    ko, dsha = read_dict()
    rep["성분 한글명 사전"] = f"{len(ko)} uid, sha256 {dsha[:12]}" if dsha else "없음"
    for split in ([a.split] if a.split else ["dev", "test"]):
        xs = targets(split)
        by = Counter(x["type"] for x in xs)
        grp = Counter(x["group"] for x in xs)
        chars = [len(x["input"]) for x in xs]
        rep[split] = {"묶음": dict(grp), "유형": dict(sorted(by.items())), "입력 글자": sum(chars),
                      "입력 글자 최대": max(chars), "1,000자 초과": sum(c > 1000 for c in chars)}
    print(json.dumps(rep, ensure_ascii=False, indent=1))


def cmd_run(a) -> None:
    """표준 API로 첫 생성 → 검사 → 재시도. 이미 만든 회차는 다시 요청하지 않는다."""
    chk = checker()
    items = pick(a.split, a.group)
    path = attempts_path(a.split)
    errors = Counter()
    rejects = ood_rejects()
    for rnd in (1, 2):
        att = read_attempts(path)
        batch = todo(items, att, rnd, rejects)
        if not batch:
            continue
        print(f"{rnd}회차 {len(batch)}건", flush=True)
        with cf.ThreadPoolExecutor(a.workers) as ex:
            futs = {ex.submit(generate, round_body(x, rnd, att, chk.laws)): x for x in batch}
            done = 0
            for fut in cf.as_completed(futs):
                x = futs[fut]
                st, js = fut.result()
                if st != 200:
                    errors[f"http {st}"] += 1  # 실행 오류: 시도로 세지 않고 다음 실행에서 이어서
                    continue
                append(path, [attempt_record(x, rnd, "std", js, chk)])
                done += 1
                if done % 20 == 0:
                    print(f"  {done}/{len(batch)}", flush=True)
    if errors:
        print("실행 오류(시도 아님, 다시 실행하면 이어서):", dict(errors))
    report(a.split, a.group)


def report(split: str, group: str | None = None, out: bool = True) -> dict:
    items = pick(split, group)
    att = read_attempts(attempts_path(split))
    rejects = ood_rejects()
    rep: dict = {}
    for g in sorted({x["group"] for x in items}):
        xs = [x for x in items if x["group"] == g]
        ids = {x["id"] for x in xs}
        st = Counter(status(x["id"], att, rejects) for x in xs)
        r1 = Counter(f for x in xs for f in att.get(x["id"], {}).get(1, {}).get("fails", []))
        r2 = Counter(f for x in xs for f in att.get(x["id"], {}).get(2, {}).get("fails", []))
        recs = [r for x in xs for r in att.get(x["id"], {}).values()]
        final = [r for r in (final_attempt(x["id"], att, rejects)[1] for x in xs) if r]
        t = tokens(recs)
        mode = Counter(r["mode"] for r in recs)
        n = max(len(recs), 1)
        rep[g] = {"대상": len(xs), "상태": dict(st),
                  "1회차 통과": sum(1 for x in xs if att.get(x["id"], {}).get(1, {}).get("fails") == []),
                  "1회차 실패 이유": dict(r1), "2회차 실패 이유": dict(r2),
                  "사전 밖 이름 문항": sum(1 for r in final if r["ood"]),
                  "유형별 뺀 수": dict(Counter(x["type"] for x in xs if status(x["id"], att, rejects) == "dropped")),
                  "사람 판정 안 보존(회차별)": dict(Counter(f"{k[1]}회차" for k in rejects if k[0] in ids)),
                  "finish": dict(Counter(r.get("finish") for r in recs)),
                  "토큰": dict(t), "호출": len(recs), "호출당 평균 토큰": {k: round(v / n) for k, v in t.items()},
                  "생각 최대": max([(r.get("usage") or {}).get("thoughtsTokenCount", 0) for r in recs] or [0]),
                  "출력 최대": max([(r.get("usage") or {}).get("candidatesTokenCount", 0) for r in recs] or [0]),
                  "비용 USD(표준가)": cost(t, PRICE_STD), "비용 USD(배치가)": cost(t, PRICE_BATCH),
                  "호출 방식": dict(mode), "모델 버전": sorted({str(r.get("model_version")) for r in recs})}
    rep["설정 해시"] = CONFIG_HASH[:12]
    if out:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    return rep


def cmd_check(a) -> None:
    rep = report(a.split, a.group)
    att = read_attempts(attempts_path(a.split))
    need = [x["id"] for x in pick(a.split, a.group) if status(x["id"], att, ood_rejects()) == "todo2"]
    print(f"2회차 대상 {len(need)}건")


# ---- Gemini 배치 -----------------------------------------------------------------------

def batch_meta_path(split: str, group: str, rnd: int, trial: str | None = None) -> Path:
    return OUT / (f"batch_trial_{trial}.json" if trial else f"batch_{split}_{group}_r{rnd}.json")


def key_of(item_id: str, rnd: int) -> str:
    return f"{item_id}|r{rnd}"


def cmd_batch_submit(a) -> None:
    chk = checker()
    if a.trial:
        items = targets("dev")[: a.trial]
        rnd, att = 1, {}
    else:
        items = pick(a.split, a.group)
        rnd = a.round
        att = read_attempts(attempts_path(a.split))
        items = todo(items, att, rnd, ood_rejects())
    meta_path = batch_meta_path(a.split, a.group, rnd, a.tag if a.trial else None)
    if meta_path.exists():
        raise SystemExit(f"{meta_path.name}가 이미 있다(같은 배치를 두 번 내지 않음)")
    if not items:
        raise SystemExit("낼 문항이 없다")
    reqs = [{"request": round_body(x, rnd, att, chk.laws), "metadata": {"key": key_of(x["id"], rnd)}} for x in items]
    body = {"batch": {"display_name": meta_path.stem, "input_config": {"requests": {"requests": reqs}}}}
    st, js = call("POST", f"models/{MODEL}:batchGenerateContent", body, timeout=600)
    if st != 200:
        raise SystemExit(f"배치 생성 실패 {st}: {str(js)[:300]}")
    meta = {"name": js.get("name"), "split": "dev" if a.trial else a.split, "group": a.group, "round": rnd,
            "trial": a.tag if a.trial else None, "keys": [r["metadata"]["key"] for r in reqs],
            "config": CONFIG_HASH, "submitted": datetime.now(timezone.utc).isoformat()}
    OUT.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"배치 제출: {len(reqs)}건, {meta_path.name}, 설정 {CONFIG_HASH[:12]}")


def _meta(a) -> tuple[Path, dict]:
    p = batch_meta_path(a.split, a.group, a.round, a.tag if a.trial else None)
    if not p.exists():
        raise SystemExit(f"{p.name}가 없다")
    return p, json.loads(p.read_text(encoding="utf-8"))


def batch_state(js: dict) -> str:
    return str((js.get("metadata") or {}).get("state") or js.get("state") or "")


def inlined(js: dict) -> list[dict]:
    """배치 응답의 인라인 결과 목록(필드 위치가 다른 두 모양을 모두 받음)."""
    for holder in (js.get("response") or {}, (js.get("metadata") or {}).get("output") or {}, js.get("dest") or {}):
        x = holder.get("inlinedResponses")
        if isinstance(x, dict):
            x = x.get("inlinedResponses")
        if isinstance(x, list):
            return x
    return []


def match_results(keys: list[str], results: list[dict], partial: bool = False) -> dict[str, dict]:
    """결과를 요청 key로 문항에 잇는다(순서에 기대지 않음). key가 빠지거나 겹치거나 모르는 것이면 멈춘다."""
    out: dict[str, dict] = {}
    for r in results:
        k = (r.get("metadata") or {}).get("key")
        if k is None or k not in keys:
            raise SystemExit(f"모르는 결과 key: {k}")
        if k in out:
            raise SystemExit(f"겹친 결과 key: {k}")
        out[k] = r
    missing = [k for k in keys if k not in out]
    if missing and not partial:
        raise SystemExit(f"결과가 빠진 key {len(missing)}개")
    return out


def cmd_batch_status(a) -> None:
    _, meta = _meta(a)
    st, js = call("GET", meta["name"])
    print(f"상태 {batch_state(js)} (HTTP {st}), 요청 {len(meta['keys'])}건, 결과 {len(inlined(js))}건")


def cmd_batch_cancel(a) -> None:
    _, meta = _meta(a)
    st, js = call("POST", f"{meta['name']}:cancel", {})
    print(f"취소 요청 HTTP {st}")
    st, js = call("GET", meta["name"])
    print(f"상태 {batch_state(js)}, 결과 {len(inlined(js))}건")


def cmd_batch_fetch(a) -> None:
    p, meta = _meta(a)
    st, js = call("GET", meta["name"])
    state = batch_state(js)
    done = state.endswith("SUCCEEDED")
    if not done and not a.partial:
        raise SystemExit(f"아직 {state}")
    got = match_results(meta["keys"], inlined(js), partial=not done)
    chk = checker()
    split = meta["split"]
    by_id = {x["id"]: x for x in targets(split)}
    path = OUT / f"trial_{meta['trial']}_attempts.jsonl" if meta.get("trial") else attempts_path(split)
    att = read_attempts(path)
    rows, errs = [], Counter()
    for k, r in got.items():
        item_id, rnd = k.rsplit("|r", 1)
        rnd = int(rnd)
        if rnd in att.get(item_id, {}):
            continue
        if r.get("error"):
            errs[str(r["error"].get("code"))] += 1  # 실행 오류: 시도로 세지 않음
            continue
        rows.append(attempt_record(by_id[item_id], rnd, "batch", r.get("response") or {}, chk))
    append(path, rows)
    print(f"상태 {state}, 결과 {len(got)}/{len(meta['keys'])}건, 기록 {len(rows)}건, 실행 오류 {dict(errs)}, "
          f"파일 {path.name}")
    if not meta.get("trial"):
        report(split, meta["group"])


# ---- 마무리 ------------------------------------------------------------------------------

def final_row(x: dict, last: dict, chk: Checker, dict_sha: str | None) -> dict:
    """결과 한 행. 통과 여부(`fails`)는 시도 기록 그대로 두고, 사전 밖 이름(`ood`)만 지금 사전으로 다시 센다
    (사전은 성분 슬롯에만 쓰이고 성분 슬롯은 실패를 만들지 않는다. dev 보충으로 사전이 바뀌면 기록 시점 값이 낡음)."""
    _, ood = chk.check(x, last["sentence"])
    return {"id": f"{x['id']}:c", "orig_id": x["id"], "type": x["type"], "split": x["split"],
            "group": x["group"], "intent": x.get("intent"), "slots": x.get("slots", {}),
            "answer": x.get("answer"), "question": last["sentence"], "round": last["round"],
            "ood": ood, "ood_at_generation": last["ood"], "dict_sha256": dict_sha, "config": last["config"]}


def final_rows(split: str, items: list[dict], att: dict, rejects: frozenset, chk: Checker) -> list[dict]:
    """결과 행(`{split}.jsonl` 내용). 끝나지 않은 문항이 있거나 test 설정 해시가 둘 이상이면 멈춘다."""
    st = Counter(status(x["id"], att, rejects) for x in items)
    if st.get("todo1") or st.get("todo2"):
        raise SystemExit(f"아직 끝나지 않은 문항이 있다: {dict(st)}")
    configs = {r["config"] for a_ in att.values() for r in a_.values()}
    if split == "test" and len(configs) != 1:
        raise SystemExit(f"test 시도 기록의 설정 해시가 하나가 아니다: {sorted(c[:12] for c in configs)}")
    _, dsha = read_dict()
    rows = []
    for x in items:
        s, last = final_attempt(x["id"], att, rejects)
        if s == "ok":
            rows.append(final_row(x, last, chk, dsha))
    return rows


def rows_text(rows: list[dict]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def cmd_finalize(a) -> None:
    items = targets(a.split)
    att = read_attempts(attempts_path(a.split))
    rejects = ood_rejects()
    chk = checker()
    _, dsha = read_dict()
    rows = final_rows(a.split, items, att, rejects, chk)
    path = OUT / f"{a.split}.jsonl"
    text = rows_text(rows)
    if path.exists() and file_sha(path) != sha(text):  # 판정한 버전을 남긴다(PREREG 195 · 197 같은 문항 확인)
        old = path.with_name(f"{a.split}_{file_sha(path)[:12]}.jsonl")
        if old.exists():
            raise SystemExit(f"{old.name}가 이미 있다")
        path.replace(old)
        print(f"옛 결과를 {old.name}로 남김")
    path.write_text(text, encoding="utf-8", newline="\n")
    strings = []
    for sp in ("dev", "test"):
        f = OUT / f"{sp}.jsonl"
        if f.exists():
            strings += [{"id": r["id"], "text": r["question"]} for r in read_jsonl(f)]
    sp_path = OUT / "strings.json"
    sp_path.write_text(json.dumps(sorted(strings, key=lambda r: r["id"]), ensure_ascii=False, indent=0),
                       encoding="utf-8", newline="\n")
    dropped = Counter(x["type"] for x in items if status(x["id"], att, rejects) == "dropped")
    assert len(rows) + sum(dropped.values()) == len(items)
    mine = {x["id"] for x in items}
    judged = ood_judged()
    pending = [k for k in ood_needed(items, att, rejects, chk) if k not in judged]
    print(f"사람 판정 안 보존: 1회차 {sum(1 for k in rejects if k[0] in mine and k[1] == 1)}(재시도) · "
          f"2회차 {sum(1 for k in rejects if k[0] in mine and k[1] == 2)}(뺌), "
          f"판정 대기 사전 밖 문장 {len(pending)}")
    print(f"{path.name}: {len(rows)}건 (대상 {len(items)} = 생성 {len(rows)} + 뺌 {sum(dropped.values())}), "
          f"sha256 {file_sha(path)[:12]}")
    print(f"뺀 수(유형별): {dict(dropped)}")
    print(f"사전 밖 이름 문항: {sum(1 for r in rows if r['ood'])} (생성 시점 {sum(1 for r in rows if r['ood_at_generation'])}), "
          f"사전 sha256 {(dsha or '없음')[:12]}")
    print(f"strings.json: {len(strings)}문장, sha256 {file_sha(sp_path)[:12]}")
    print(f"시도 기록 {attempts_path(a.split).name} sha256 {file_sha(attempts_path(a.split))[:12]} (LF 정규화)")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("inputs")
    s.add_argument("--split", choices=["dev", "test"])
    s.set_defaults(f=cmd_inputs)
    for name, f in (("run", cmd_run), ("check", cmd_check), ("finalize", cmd_finalize)):
        s = sub.add_parser(name)
        s.add_argument("--split", choices=["dev", "test"], required=True)
        s.add_argument("--group", choices=list(GROUPS))
        s.add_argument("--workers", type=int, default=4)
        s.set_defaults(f=f)
    for name, f in (("batch-submit", cmd_batch_submit), ("batch-status", cmd_batch_status),
                    ("batch-fetch", cmd_batch_fetch), ("batch-cancel", cmd_batch_cancel)):
        s = sub.add_parser(name)
        s.add_argument("--split", choices=["dev", "test"], default="test")
        s.add_argument("--group", choices=list(GROUPS), default="t1t3t7")
        s.add_argument("--round", type=int, choices=[1, 2], default=1)
        s.add_argument("--trial", type=int, default=0, help="dev 앞 N문항 시험 배치(결과는 trial 파일)")
        s.add_argument("--tag", default="full", help="시험 배치 이름(full · cancel)")
        s.add_argument("--partial", action="store_true", help="끝나지 않은(취소한) 배치에서 받은 결과만 기록")
        s.set_defaults(f=f)
    a = ap.parse_args()
    if a.cmd.startswith("batch") and a.trial:
        a.split, a.round = "dev", 1
    a.f(a)


if __name__ == "__main__":
    main()
