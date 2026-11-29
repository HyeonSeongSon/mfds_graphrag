"""구어체 검수: 사전 밖 이름 확인 · 표본 검수 파일 만들기와 판정 추출(PREREG 4-2-1 218 · 223~228).

잠그지 않는 도구다(`scripts/label_audit.py`와 같은 방식). 구어체 결과 · 시도 기록을 읽기만 한다.

    # 사전 밖 이름 확인(PREREG 218): 결과 문장 중 사전 밖 성분이 있고 아직 행이 없는 것
    python scripts/colloquial_review.py --ood
    # 표본 1차: 네 묶음 각 50(Text2Cypher는 T2 17 · T4 17 · T6 4 · 거절 12)
    python scripts/colloquial_review.py --stage 1
    # 표본 2차: 1차에 '틀림'이 1건 이상인 묶음만, 같은 순서의 다음 몫
    python scripts/colloquial_review.py --stage 2 --bundle T7
    # 앉은 자리가 끝날 때마다: 판정 · 오류 파일 추출 + 대조 + 오류율 보고
    python scripts/colloquial_review.py --extract

파일:
- `eval/evalset/v1/colloquial/review.csv`(git 제외): 원문 · 구어체 문장 · 판정 칸. 검수자가 채운다.
- `eval/colloquial_judgments.csv`(커밋): 원래 문항 id, 묶음, 하위 유형, 생성 버전, 단계, 정답 판정, 말투, 사전 밖 이름 확인
- `eval/colloquial_errors.csv`(커밋): 원래 문항 id, 생성 버전, 코드. 원문 · 메모 칸은 없다.

판정 칸:
- 사전 밖 이름 확인 단계: `사전 밖 이름 확인`만 `보존` / `안 보존`으로 채운다.
- 표본 단계: `정답 판정`(맞음 / 틀림)과 `말투`(자연스러움 / 어색함)를 함께 채운다. `틀림`이면 `오류`에
  `answer_broken` · `slot_lost`(Text2Cypher 묶음만) 중 하나 이상을 `;`로 잇는다.

표본(PREREG 223): 묶음 · 하위 유형마다 지금 `test.jsonl` 행을 원래 id로 정렬해 `SEED:colloquial_review:{묶음}:{하위}:{라벨}`로
섞은 순서. 1차 = 앞 몫, 2차 = 그다음 몫(겹치지 않음). 표본은 PREREG 218 처리를 마친 세트에서만 뽑는다
(재시도 대기 · 사전 밖 판정 대기가 없고 `test.jsonl`이 지금 시도 기록 + 판정으로 만든 내용과 같을 때).
화면에는 건수 · 해시만 낸다(문장은 내지 않음).
"""

import argparse
import csv
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))

import colloquial as C  # noqa: E402
from label_audit import parse_errors, wilson, write_csv  # noqa: E402

SEED = 20261030  # PREREG CONSTANTS SEED(main에서 대조)
REVIEW = C.OUT / "review.csv"
ERRORS = ROOT / "eval" / "colloquial_errors.csv"

BUNDLES = {"T1": {"T1": 50}, "T3": {"T3": 50}, "T7": {"T7": 50},
           "Text2Cypher": {"T2": 17, "T4": 17, "T6": 4, "거절": 12}}  # PREREG 223 크기 비율


def bundle_of(typ: str) -> tuple[str, str]:
    """유형 → (묶음, 하위 유형)."""
    if typ in ("T1", "T3", "T7"):
        return typ, typ
    if typ == "T5":
        return "Text2Cypher", "거절"
    return "Text2Cypher", typ.split("-")[0]  # T2 · T4-M1~M4 → T4 · T6


OOD1, OOD2 = (f"{C.OOD_STAGE}({n}회차)" for n in (1, 2))
STAGE1, STAGE2, REGEN1, REGEN2 = "1차", "2차", "재생성 후 1차", "재생성 후 2차"
SAMPLE_STAGES = (STAGE1, STAGE2, REGEN1, REGEN2)
STAGES = (OOD1, OOD2, *SAMPLE_STAGES)  # 판정 파일에 들어가는 단계 이름은 이 여섯뿐(score.py가 읽는 값)
VERDICTS = ("맞음", "틀림")
TONES = ("자연스러움", "어색함")
CODES = ("answer_broken", "slot_lost")  # 오류율 코드(PREREG 228). 말투 · 사전 밖 이름 확인은 오류가 아님

COLUMNS = ["순서", "원래 문항 id", "묶음", "하위 유형", "유형", "단계", "생성 버전", "회차", "바꿔 쓰기 입력",
           "원래 질문(가리기 전)", "구어체 문장", "슬롯", "사전 밖 성분", "정답", "정답 판정", "말투", C.OOD_STAGE, "오류"]
INPUT = ("정답 판정", "말투", C.OOD_STAGE, "오류")
J_HEADER = ["원래 문항 id", "묶음", "하위 유형", "생성 버전", "단계", "정답 판정", "말투", C.OOD_STAGE]
E_HEADER = ["원래 문항 id", "생성 버전", "코드"]


# ---------- 세트 상태 ----------

def version_label(path: Path, label: str = "v1") -> str:
    return f"{label} {C.file_sha(path)[:12]}"


def stage_names(label: str) -> tuple[str, str]:
    return (STAGE1, STAGE2) if label == "v1" else (REGEN1, REGEN2)


class World:
    """지금 test 세트: 대상 · 시도 기록 · 사람 판정 · 결과 행. `checker()`는 처음 필요할 때 읽는다."""

    def __init__(self, split: str = "test"):
        self.split = split
        self.items = C.targets(split)
        self.by_id = {x["id"]: x for x in self.items}
        self.att = C.read_attempts(C.attempts_path(split))
        self.judged = C.ood_judged()
        self.rejects = C.ood_rejects()
        self.path = C.OUT / f"{split}.jsonl"
        self._chk = None
        self._needed = None

    @property
    def chk(self):
        if self._chk is None:
            self._chk = C.checker()
        return self._chk

    def needed(self) -> list[tuple[str, int]]:
        if self._needed is None:
            self._needed = C.ood_needed(self.items, self.att, self.rejects, self.chk)
        return self._needed

    def problems(self, allow_pending: bool = False) -> list[str]:
        """표본(또는 `--ood`)을 뽑기 전 확인: 재시도 대기 · 사전 밖 판정 대기 · 결과 파일 낡음."""
        out = []
        st = Counter(C.status(x["id"], self.att, self.rejects) for x in self.items)
        if st.get("todo1") or st.get("todo2"):
            out.append(f"생성 · 재시도 대기 {st.get('todo1', 0) + st.get('todo2', 0)}건(`colloquial.py run` 먼저)")
            return out
        if not self.path.exists():
            return out + [f"{self.path.name}가 없다(`finalize` 먼저)"]
        rows = C.final_rows(self.split, self.items, self.att, self.rejects, self.chk)
        if C.sha(C.rows_text(rows)) != C.file_sha(self.path):
            out.append(f"{self.path.name}가 지금 시도 기록 + 판정과 다르다(`colloquial.py finalize --split {self.split}` 먼저)")
        if not allow_pending:
            pending = [k for k in self.needed() if k not in self.judged]
            if pending:
                out.append(f"사전 밖 이름 판정 대기 {len(pending)}건(`--ood` 행을 판정 → `--extract` → 커밋)")
        return out


# ---------- 표본 ----------

def sample_order(rows: list[dict], bundle: str, sub: str, label: str) -> list[str]:
    pool = sorted(r["orig_id"] for r in rows if bundle_of(r["type"]) == (bundle, sub))
    random.Random(f"{SEED}:colloquial_review:{bundle}:{sub}:{label}").shuffle(pool)
    return pool


def stage_ids(rows: list[dict], bundle: str, stage: int, label: str) -> list[str]:
    out = []
    for sub, n in BUNDLES[bundle].items():
        order = sample_order(rows, bundle, sub, label)
        if len(order) < n * stage:
            raise SystemExit(f"{bundle} {sub}: {len(order)}문항이라 {stage}차 {n}개를 뽑을 수 없다")
        out += order[n * (stage - 1):n * stage]
    return out


# ---------- 표시 ----------

def uid_name(uid: str, laws) -> str:
    kind, law, art, *rest = uid.split(":")
    s = f"{laws.title.get(law, law)} 제{C.article_no(art)}"
    if kind == "par" and rest:
        s += f" 제{rest[0]}항"
    return s


def answer_text(item: dict, laws) -> str:
    a = item.get("answer")
    if item["type"] == "T4-M4":
        return "(M4: m4_resolved_t2c.json 해석 정답)"
    if not isinstance(a, dict):
        return ""
    names = [uid_name(u, laws) for u in a.get("uids") or [] if u.split(":")[0] in ("art", "par")]
    rest = {k: v for k, v in a.items() if k not in ("uids", "refs", "deleted")}
    parts = (["조문: " + ", ".join(names)] if names else []) + [f"{k}: {v}" for k, v in rest.items()]
    other = [u for u in a.get("uids") or [] if u.split(":")[0] not in ("art", "par")]
    if other:
        parts.append(f"그 밖의 uid {len(other)}개: " + ", ".join(other[:20]))
    return "\n".join(parts)


def make_row(w: World, item_id: str, rnd: int, stage: str, version: str, order: int) -> dict:
    x = w.by_id[item_id]
    last = w.att[item_id][rnd]
    b, sub = bundle_of(x["type"])
    _, ood = w.chk.check(x, last["sentence"])
    return {"순서": order, "원래 문항 id": item_id, "묶음": b, "하위 유형": sub, "유형": x["type"], "단계": stage,
            "생성 버전": version, "회차": rnd, "바꿔 쓰기 입력": x["input"],
            "원래 질문(가리기 전)": x.get("question_unmasked", "") if x["group"] == "t1t3t7" else "",
            "구어체 문장": last["sentence"],
            "슬롯": "\n".join(f"{k}: {s.get('label')}" for k, s in (x.get("slots") or {}).items()),
            "사전 밖 성분": ", ".join(ood), "정답": answer_text(x, w.chk.laws),
            **{k: "" for k in INPUT}}


# ---------- review.csv 읽기 · 쓰기 ----------

def read_review(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = C.read_csv_rows(path)
    missing = [c for c in ("원래 문항 id", "묶음", "하위 유형", "유형", "단계", "생성 버전", *INPUT) if rows and c not in rows[0]]
    if missing:
        raise SystemExit(f"{path.name}: 칸이 없다 {missing}")
    return rows


def write_review(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:  # 엑셀이 한글을 바로 읽게 BOM
        wr = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)


def has_row(review: list[dict], judgments: list[dict], item_id: str, stage: str) -> bool:
    """`--ood` 중복 방지: review.csv(빈 칸 행 포함) 또는 커밋된 판정 파일에 같은 (id, 단계) 행이 있으면 있음."""
    return any(r["원래 문항 id"] == item_id and r["단계"].strip() == stage for r in (*review, *judgments))


def read_judgments(path: Path | None = None) -> list[dict]:
    path = path or C.JUDGMENTS
    return C.read_csv_rows(path) if path.exists() else []


# ---------- 판정 대조 ----------

def check_row(r: dict) -> tuple[list[str], list[str]]:
    """(오류 코드, 문제 목록)."""
    rid, stage = r["원래 문항 id"], (r.get("단계") or "").strip()
    v = {k: (r.get(k) or "").strip() for k in INPUT}
    errs = parse_errors(v["오류"])
    codes = [c for c, _ in errs]
    probs = []
    if stage not in STAGES:
        return codes, [f"{rid}: 모르는 단계 '{stage}'"]
    for c, pos in errs:
        if c not in CODES:
            probs.append(f"{rid}: 모르는 코드 '{c}'(answer_broken · slot_lost만)")
        if pos:
            probs.append(f"{rid}: {c}에 위치를 쓰지 않는다")
    if stage in (OOD1, OOD2):
        if v["정답 판정"] or v["말투"] or codes:
            probs.append(f"{rid}: 사전 밖 이름 확인 행은 '{C.OOD_STAGE}' 칸만 채운다")
        if v[C.OOD_STAGE] not in ("", *C.OOD_VALUES):
            probs.append(f"{rid}: 사전 밖 이름 확인은 '보존' / '안 보존'만 받는다")
        return codes, probs
    if v[C.OOD_STAGE]:
        probs.append(f"{rid}: 표본 행에는 '{C.OOD_STAGE}'를 채우지 않는다(사전 밖 단계에서 따로 판정)")
    if bool(v["정답 판정"]) != bool(v["말투"]):
        probs.append(f"{rid}: 정답 판정과 말투는 함께 채운다")
    if v["정답 판정"] not in ("", *VERDICTS):
        probs.append(f"{rid}: 정답 판정은 '맞음' / '틀림'만 받는다")
    if v["말투"] not in ("", *TONES):
        probs.append(f"{rid}: 말투는 '자연스러움' / '어색함'만 받는다")
    if v["정답 판정"] == "틀림" and not codes:
        probs.append(f"{rid}: '틀림'인데 오류 코드(answer_broken · slot_lost)가 없다")
    if v["정답 판정"] == "맞음" and codes:
        probs.append(f"{rid}: '맞음'인데 오류 코드가 있다")
    if codes and not v["정답 판정"]:
        probs.append(f"{rid}: 오류는 적었는데 정답 판정이 비었다")
    if "slot_lost" in codes and r.get("묶음") != "Text2Cypher":
        probs.append(f"{rid}: slot_lost는 Text2Cypher 묶음에만 쓴다")
    return codes, probs


def extract(rows: list[dict]) -> dict:
    judg, errs, problems = [], [], []
    seen = Counter((r["원래 문항 id"], r["생성 버전"], (r.get("단계") or "").strip()) for r in rows)
    problems += [f"{i}: 같은 버전 · 단계에 두 번 있다({s})" for (i, _, s), n in seen.items() if n > 1]
    stats: dict = defaultdict(lambda: {"total": 0, "judged": 0, "wrong": 0, "awkward": 0})
    sub_stats: dict = defaultdict(lambda: {"judged": 0, "wrong": 0})
    code_n: dict = defaultdict(Counter)
    ood: dict = defaultdict(Counter)
    for r in rows:
        codes, p = check_row(r)
        problems += p
        stage = (r.get("단계") or "").strip()
        v = {k: (r.get(k) or "").strip() for k in INPUT}
        if stage in (OOD1, OOD2):
            ood[(stage, r["유형"])][v[C.OOD_STAGE] or "대기"] += 1
            if v[C.OOD_STAGE]:
                judg.append([r["원래 문항 id"], r["묶음"], r["하위 유형"], r["생성 버전"], stage, "", "", v[C.OOD_STAGE]])
            continue
        key = (r["묶음"], r["생성 버전"], stage)
        stats[key]["total"] += 1
        if not v["정답 판정"]:
            continue
        stats[key]["judged"] += 1
        stats[key]["wrong"] += v["정답 판정"] == "틀림"
        stats[key]["awkward"] += v["말투"] == "어색함"
        sub_stats[(*key, r["하위 유형"])]["judged"] += 1
        sub_stats[(*key, r["하위 유형"])]["wrong"] += v["정답 판정"] == "틀림"
        judg.append([r["원래 문항 id"], r["묶음"], r["하위 유형"], r["생성 버전"], stage, v["정답 판정"], v["말투"], ""])
        for c in codes:
            errs.append([r["원래 문항 id"], r["생성 버전"], c])
            code_n[r["묶음"]][c] += 1
    return {"judgments": sorted(judg), "errors": sorted(errs), "problems": problems, "stats": dict(stats),
            "sub_stats": dict(sub_stats), "codes": {k: dict(v) for k, v in code_n.items()},
            "ood": {k: dict(v) for k, v in ood.items()}}


def branch(rate: float, regen: bool) -> str:
    if rate <= 0.05:
        return "5% 이하: 그대로 씀"
    if regen:
        return "5% 초과(재생성 뒤): 그 묶음 구어체 행은 기술 통계로만"
    return "5% 초과: 오류 패턴 규칙(AMENDMENTS) → 그 묶음 재생성(한 번) → 새 표본 2단계"


def rate_lines(stats: dict) -> list[str]:
    """묶음 · 버전마다 최종 표본(1차 틀림 0이면 50, 아니면 1 · 2차 100)의 오류율 · Wilson 구간 · 분기."""
    out = []
    by: dict = defaultdict(dict)
    for (b, ver, stage), s in stats.items():
        by[(b, ver)][stage] = s
    for (b, ver), st in sorted(by.items()):
        regen = REGEN1 in st or REGEN2 in st
        first, second = st.get(REGEN1 if regen else STAGE1), st.get(REGEN2 if regen else STAGE2)
        if not first:
            continue
        head = f"{b} ({ver})"
        if first["judged"] < first["total"]:
            out.append(f"{head}: 1차 판정 {first['judged']} / {first['total']} 진행 중")
            continue
        if first["wrong"] == 0:
            k, n, note = 0, first["total"], "1차 틀림 0 → 50으로 확정"
        elif not second:
            early = " · 1차 틀림 6건 이상이라 100 기준으로도 5% 초과 확정(재생성 계획을 바로 시작)" if first["wrong"] >= 6 else ""
            out.append(f"{head}: 1차 틀림 {first['wrong']} / {first['total']} → 2차 필요(`--stage 2 --bundle {b}`){early}")
            continue
        elif second["judged"] < second["total"]:
            out.append(f"{head}: 1차 틀림 {first['wrong']}, 2차 판정 {second['judged']} / {second['total']} 진행 중")
            continue
        else:
            k, n, note = first["wrong"] + second["wrong"], first["total"] + second["total"], "1 · 2차 100으로 확정"
        lo, hi = wilson(k, n)
        out.append(f"{head}: 틀림 {k} / {n} = {k / n:.1%}, Wilson 95% [{lo:.1%}, {hi:.1%}] · {note} · {branch(k / n, regen)}")
    return out


# ---------- 명령 ----------

def cmd_ood(args) -> None:
    w = World()
    probs = w.problems(allow_pending=True)
    if probs:
        raise SystemExit("멈춤:\n" + "\n".join(f"  - {p}" for p in probs))
    path = Path(args.out)
    review = read_review(path)
    judgments = read_judgments()
    version = version_label(w.path)
    new = [(i, rnd) for i, rnd in w.needed() if not has_row(review, judgments, i, f"{C.OOD_STAGE}({rnd}회차)")]
    start = len(review)
    rows = [make_row(w, i, rnd, f"{C.OOD_STAGE}({rnd}회차)", version, start + k + 1) for k, (i, rnd) in enumerate(new)]
    if rows:
        write_review(path, review + rows)
    c = Counter((w.by_id[i]["type"], rnd) for i, rnd in new)
    print(f"{path.name}: 사전 밖 이름 확인 {len(rows)}행 추가({version}), 결과 문장 중 사전 밖 {len(w.needed())}건")
    for (typ, rnd), n in sorted(c.items()):
        print(f"  {typ} {rnd}회차: {n}")


def cmd_stage(args) -> None:
    w = World()
    probs = w.problems()
    if probs:
        raise SystemExit("멈춤(PREREG 218 처리를 마친 세트에서만 뽑는다):\n" + "\n".join(f"  - {p}" for p in probs))
    rows = C.read_jsonl(w.path)
    version = version_label(w.path, args.label)
    s1, s2 = stage_names(args.label)
    path = Path(args.out)
    review = read_review(path)
    mine = [r for r in review if r["생성 버전"] == version]
    picks: list[tuple[str, str]] = []
    if args.stage == 1:
        for b in ([args.bundle] if args.bundle else list(BUNDLES)):
            if any(r["묶음"] == b and r["단계"] == s1 for r in mine):
                raise SystemExit(f"{b} {version} 1차 행이 이미 있다(판정을 덮어쓰지 않는다)")
            picks += [(i, s1) for i in stage_ids(rows, b, 1, args.label)]
    else:
        b = args.bundle
        if not b:
            raise SystemExit("--stage 2에는 --bundle이 필요하다")
        first = [r for r in mine if r["묶음"] == b and r["단계"] == s1]
        need = sum(BUNDLES[b].values())
        if len(first) != need:
            raise SystemExit(f"{b} {version} 1차 행이 {len(first)}개다(필요 {need})")
        if any(not (r.get("정답 판정") or "").strip() for r in first):
            raise SystemExit(f"{b} 1차 판정이 아직 다 끝나지 않았다")
        if not any(r["정답 판정"].strip() == "틀림" for r in first):
            raise SystemExit(f"{b} 1차에 '틀림'이 없어 2차를 뽑지 않는다(50으로 확정)")
        if any(r["묶음"] == b and r["단계"] == s2 for r in mine):
            raise SystemExit(f"{b} 2차 행이 이미 있다")
        picks = [(i, s2) for i in stage_ids(rows, b, 2, args.label)]
    by_row = {r["orig_id"]: r for r in rows}
    start = len(review)
    new = [make_row(w, i, by_row[i]["round"], st, version, start + k + 1) for k, (i, st) in enumerate(picks)]
    write_review(path, review + new)
    c = Counter((r["묶음"], r["하위 유형"], r["단계"]) for r in new)
    print(f"{path.name}: {len(new)}행 추가({version})")
    for (b, sub, st), n in sorted(c.items()):
        print(f"  {b} · {sub} {st}: {n}")


def cmd_extract(args) -> int:
    rows = read_review(Path(args.out))
    r = extract(rows)
    print(f"# 구어체 검수 추출 ({len(rows)}행)")
    if r["problems"]:
        print(f"문제 {len(r['problems'])}건 — 판정 · 오류 파일을 쓰지 않는다:")
        for p in r["problems"]:
            print(f"  - {p}")
        return 1
    jp, ep = Path(args.judgments), Path(args.errors)
    write_csv(jp, J_HEADER, r["judgments"])
    write_csv(ep, E_HEADER, r["errors"])
    print("## 사전 밖 이름 확인(PREREG 218)")
    for (stage, typ), c in sorted(r["ood"].items()):
        print(f"- {typ} {stage}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    rej = sum(c.get("안 보존", 0) for (st, _), c in r["ood"].items() if st == OOD1)
    if rej:
        print(f"!! 1회차 안 보존 {rej}건: 커밋 뒤 `colloquial.py run --split test --group t2c`(유료, 승인 뒤)로 재시도 → finalize")
    print("## 표본")
    for (b, ver, stage), s in sorted(r["stats"].items()):
        print(f"- {b} {stage} ({ver}): 판정 {s['judged']} / {s['total']}, 틀림 {s['wrong']}, 말투 어색함 {s['awkward']}")
    for (b, ver, stage, sub), s in sorted(r["sub_stats"].items()):
        if b == "Text2Cypher":
            print(f"  - {sub} {stage}: 판정 {s['judged']}, 틀림 {s['wrong']}")
    for b, c in sorted(r["codes"].items()):
        print(f"- {b} 오류 코드: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    print("## 오류율(최종 표본)")
    for line in rate_lines(r["stats"]):
        print(f"- {line}")
    print("## 해시(오류율을 확정하는 날 AMENDMENTS에 기록)")
    for p in (jp, ep):
        print(f"{C.file_sha(p)}  {p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p}")
    return 0


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ood", action="store_true")
    g.add_argument("--stage", type=int, choices=(1, 2))
    g.add_argument("--extract", action="store_true")
    ap.add_argument("--bundle", choices=list(BUNDLES))
    ap.add_argument("--label", default="v1", help="생성 버전 이름: v1 또는 '재생성 N'")
    ap.add_argument("--out", default=str(REVIEW))
    ap.add_argument("--judgments", default=str(C.JUDGMENTS))
    ap.add_argument("--errors", default=str(ERRORS))
    args = ap.parse_args()
    import prereg
    if prereg.read_constants()["SEED"] != SEED:
        raise SystemExit("SEED가 PREREG CONSTANTS와 다르다")
    if args.label != "v1" and not args.label.startswith("재생성 "):
        raise SystemExit("--label은 v1 또는 '재생성 N'")
    if args.extract:
        sys.exit(cmd_extract(args))
    if args.ood:
        cmd_ood(args)
    else:
        cmd_stage(args)


if __name__ == "__main__":
    main()
