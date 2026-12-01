"""M4(인용 역추적) 정답 검수: 검수 시트 만들기 · 판정 점검 · 정답 파일 만들기 (PLAN 2주차 D2, PREREG 4-2 M4 정답 후보).

잠그지 않는 도구다. 후보(`eval/evalset/<버전>/m4_candidates/`)와 잠근 문항 파일은 읽기만 한다. `mfds/refs.py` ·
`mfds/load/`는 쓰지 않는다(정답 독립성). 원자료 이름 · 본문은 `eval/sources.py`로만 읽는다.

    # 시트 만들기(판정이 하나라도 들어 있으면 덮어쓰지 않는다)
    python scripts/m4_review.py make
    # 판정이 끝나는 대로: 점검(빈칸 · 보류 · 선택 결과 보고)
    python scripts/m4_review.py tally
    # 정답 파일 만들기(점검 통과 시, 이미 파일이 있으면 거부)
    python scripts/m4_review.py resolve

판정 단위는 출처 조문 한 행이다(항 · 호 후보는 조문으로 올려 묶는다: `eval/m4_candidates.py` docstring).
한 조문 안에 맞은 곳이 여럿이면 **하나라도 진짜 인용이면 맞음, 전부 아니면 틀림**이다.

선택 규칙(PREREG 4-2): `pool_rank` 순으로 "맞음 1개 이상"인 문항 30개. 30번째 정답 문항까지의 모든 문항(맞음 0 문항 포함)은
전 행이 판정돼야 하고, 빈칸 · 보류는 이 범위에서만 검사한다. 그 뒤 문항은 비워 둬도 된다.
"""

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

EVALSET = ROOT / "eval" / "evalset" / "v1-r1"
SHEET = ROOT / "eval" / "m4_review.csv"
SNAPSHOT = ROOT / "data" / "raw" / "20261105"
OUT = EVALSET / "m4_resolved_retrieval.json"

M4_TYPE = "T4-M4"
N_SELECT = 30  # PREREG CONSTANTS M4_TEST
TARGET_TEXT, SOURCE_TEXT = 120, 250

COLUMNS = ["순서", "문항 id", "pool_rank", "대상 조문", "대상 조문 본문", "출처 uid", "출처 표기",
           "맞은 곳 수", "문맥", "출처 본문", "판정", "메모"]
VERDICT = "판정"
YES, NO, HOLD = "맞음", "틀림", "보류"
VERDICTS = {YES, NO, HOLD, ""}


# ---------- 입력 ----------

def load_items(evalset: Path) -> list[dict]:
    """test.jsonl의 T4-M4를 pool_rank 순으로: {id, rank, target}."""
    out = []
    for line in (evalset / "test.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("type") == M4_TYPE:
            out.append({"id": r["id"], "rank": r["meta"]["pool_rank"], "target": r["slots"]["article"]["uid"]})
    return sorted(out, key=lambda x: x["rank"])


def candidate_file(evalset: Path, target: str) -> Path:
    return evalset / "m4_candidates" / f"{target.replace(':', '_')}.jsonl"


def load_candidates(evalset: Path, target: str) -> list[dict]:
    p = candidate_file(evalset, target)
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def group_by_source(cands: list[dict]) -> list[tuple[str, list[str], int]]:
    """후보 → [(출처 조문 uid, 고유 문맥 목록(제한 없음), 맞은 곳 수)], 문서 순서(처음 나온 순)."""
    order: dict[str, list[dict]] = {}
    for c in cands:
        order.setdefault(c["source"], []).append(c)
    out = []
    for src, cs in order.items():
        snippets = list(dict.fromkeys(c["snippet"] for c in cs))
        out.append((src, snippets, len(cs)))
    return out


def sha12(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def candidates_hash(evalset: Path) -> str:
    files = sorted((evalset / "m4_candidates").glob("*.jsonl"))
    return sha12(b"".join(f.read_bytes() for f in files))


def test_hash(evalset: Path) -> str:
    return sha12((evalset / "test.jsonl").read_bytes())


def expected_keys(evalset: Path) -> list[tuple[str, str]]:
    """시트에 있어야 할 (문항 id, 출처 uid) 목록(순서대로)."""
    keys = []
    for it in load_items(evalset):
        for src, _, _ in group_by_source(load_candidates(evalset, it["target"])):
            keys.append((it["id"], src))
    return keys


# ---------- 시트 만들기 ----------

def build_rows(evalset: Path, describe) -> list[dict]:
    """`describe(uid) -> (표기, 본문)`을 받아 시트 행을 만든다(원자료 읽기는 호출자가 정함)."""
    rows = []
    for it in load_items(evalset):
        t_label, t_body = describe(it["target"])
        for src, snippets, n in group_by_source(load_candidates(evalset, it["target"])):
            s_label, s_body = describe(src)
            rows.append({
                "순서": len(rows) + 1, "문항 id": it["id"], "pool_rank": it["rank"],
                "대상 조문": t_label, "대상 조문 본문": t_body[:TARGET_TEXT],
                "출처 uid": src, "출처 표기": s_label, "맞은 곳 수": n,
                "문맥": "\n".join(f"[{i}] {s}" for i, s in enumerate(snippets, 1)),
                "출처 본문": s_body[:SOURCE_TEXT], VERDICT: "", "메모": "",
            })
    return rows


def _no_label(no: str) -> str:
    n, _, b = no.partition("-")
    return f"제{n}조" + (f"의{b}" if b else "")


def snapshot_describe(snapshot: Path):
    import sources as src
    laws = src.laws(snapshot)
    arts = src.articles(snapshot)
    admin = src.admin_articles(snapshot)

    def describe(uid: str) -> tuple[str, str]:
        if uid in arts:
            a = arts[uid]
            title = f"({a.title})" if a.title else ""
            return f"{laws[a.law_id].name} {_no_label(a.no)}{title}", a.text
        if uid in admin:
            a = admin[uid]
            return f"{a.rule_name} {_no_label(uid.split(':')[-1])}", a.text
        raise SystemExit(f"원자료에 없는 조문: {uid}")
    return describe


def write_sheet(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def meta_path(sheet: Path) -> Path:
    return sheet.with_name(sheet.stem + ".meta.json")


def read_sheet(path: Path) -> list[dict]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp949"):  # 엑셀이 ANSI로 다시 저장한 경우
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SystemExit(f"{path}: utf-8 · cp949로 읽지 못했다")
    rd = csv.DictReader(io.StringIO(text, newline=""))
    if rd.fieldnames != COLUMNS:
        raise SystemExit(f"{path}: 열 이름이 다르다(기대 {COLUMNS}, 실제 {rd.fieldnames}). 열을 지우거나 순서를 바꾸지 말 것")
    return list(rd)


def has_judgments(path: Path) -> bool:
    return any((r.get(VERDICT) or "").strip() for r in read_sheet(path))


def make(evalset: Path, sheet: Path, describe) -> dict:
    if sheet.exists() and has_judgments(sheet):
        raise SystemExit(f"{sheet}: 판정이 들어 있어 덮어쓰지 않는다")
    rows = build_rows(evalset, describe)
    write_sheet(sheet, rows)
    meta = {"candidates_sha12": candidates_hash(evalset), "test_jsonl_sha12": test_hash(evalset),
            "evalset": evalset.name, "targets": len(load_items(evalset)), "rows": len(rows),
            "candidate_units": sum(r["맞은 곳 수"] for r in rows)}
    meta_path(sheet).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return meta


# ---------- 점검 · 선택 ----------

def check_sheet(evalset: Path, sheet: Path, meta: Path | None = None) -> list[dict]:
    """시트 읽기 + meta · 행 집합 · 판정값 검사. 문제가 있으면 멈춘다. meta 기본값은 시트 짝 파일."""
    if not sheet.exists():
        raise SystemExit(f"{sheet}: 없다. `make`부터")
    mp = meta or meta_path(sheet)
    if not mp.exists():
        raise SystemExit(f"{mp}: 없다(시트 짝 파일)")
    meta = json.loads(mp.read_text(encoding="utf-8"))
    if meta.get("candidates_sha12") != candidates_hash(evalset) or meta.get("test_jsonl_sha12") != test_hash(evalset):
        raise SystemExit("meta의 후보 · test 해시가 현재 파일과 다르다(시트를 만든 뒤 평가셋이 바뀜)")
    rows = read_sheet(sheet)
    got = [(r["문항 id"], r["출처 uid"]) for r in rows]
    if got != expected_keys(evalset):
        raise SystemExit("시트의 (문항 id, 출처 uid) 행이 후보와 다르다(행을 지우거나 순서 · 값을 바꿨는지 확인)")
    bad = [(r["순서"], r[VERDICT]) for r in rows if (r[VERDICT] or "").strip() not in VERDICTS]
    if bad:
        raise SystemExit(f"판정 칸 값이 잘못됐다(맞음 · 틀림 · 보류 · 빈칸만): {bad[:10]}")
    return rows


def select(rows: list[dict], n: int = N_SELECT) -> dict:
    """pool_rank 순 선택. 반환: {ok, selected: {id: [uid]}, zero: [id], blocked: ..., judged_items, unused}."""
    by_item: dict[str, list[dict]] = {}
    for r in rows:
        by_item.setdefault(r["문항 id"], []).append(r)
    order = sorted(by_item, key=lambda i: int(by_item[i][0]["pool_rank"]))
    selected: dict[str, list[str]] = {}
    zero: list[str] = []
    judged = 0
    for item in order:
        if len(selected) == n:
            break
        rs = by_item[item]
        verdicts = [(r[VERDICT] or "").strip() for r in rs]
        blank = [r["순서"] for r, v in zip(rs, verdicts) if v == ""]
        hold = [r["순서"] for r, v in zip(rs, verdicts) if v == HOLD]
        if blank or hold:
            return {"ok": False, "reason": "incomplete", "item": item, "blank": blank, "hold": hold,
                    "selected": selected, "zero": zero, "judged_items": judged}
        judged += 1
        yes = [r["출처 uid"] for r, v in zip(rs, verdicts) if v == YES]
        if yes:
            selected[item] = yes
        else:
            zero.append(item)
    if len(selected) < n:
        return {"ok": False, "reason": "short", "selected": selected, "zero": zero, "judged_items": judged}
    used = judged
    return {"ok": True, "selected": selected, "zero": zero, "judged_items": judged, "unused": len(order) - used}


def report(res: dict, n: int = N_SELECT) -> None:
    print(f"판정 끝난 문항 {res['judged_items']} · 정답 있는 문항 {len(res['selected'])}/{n} · 맞음 0 문항 {len(res['zero'])}")
    if res["zero"]:
        print("  맞음 0(정답 없음, 건너뜀):", ", ".join(res["zero"]))
    if res["ok"]:
        print(f"점검 통과: 선택 {n}개, 판정하지 않은(쓰지 않은) 뒷 문항 {res['unused']}")
    elif res["reason"] == "incomplete":
        print(f"멈춤: {res['item']}에 빈칸 {res['blank'] or '없음'} · 보류 {res['hold'] or '없음'}(순서 번호). "
              "선택 범위(30번째 정답 문항까지)에서는 모두 맞음/틀림으로 판정해야 한다")
    else:
        print(f"거부: 36개를 다 판정했는데 정답 있는 문항이 {len(res['selected'])}개로 {n}개 미만이다. "
              "정답 파일을 만들지 않는다. PREREG 4-2: M4 test를 그 수만큼 줄이고 동결 전에 AMENDMENTS에 기록한다")


def resolve(evalset: Path, sheet: Path, out: Path, meta: Path | None = None) -> str:
    if out.exists():
        raise SystemExit(f"{out}: 이미 있다. 덮어쓰지 않는다")
    res = select(check_sheet(evalset, sheet, meta))
    report(res)
    if not res["ok"]:
        raise SystemExit(1)
    data = json.dumps(res["selected"], ensure_ascii=False, indent=2, sort_keys=False) + "\n"
    out.write_text(data, encoding="utf-8", newline="\n")
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["make", "tally", "resolve"])
    ap.add_argument("--sheet", type=Path, default=SHEET)
    ap.add_argument("--meta", type=Path, default=None, help="tally · resolve의 meta 파일(기본: 시트 이름 + .meta.json)")
    ap.add_argument("--evalset", type=Path, default=EVALSET, help="평가셋 버전 디렉터리(test.jsonl · m4_candidates/)")
    ap.add_argument("--out", type=Path, default=None, help="resolve 출력(기본 <evalset>/m4_resolved_retrieval.json)")
    ap.add_argument("--snapshot", type=Path, default=SNAPSHOT, help="make가 법령명 · 본문을 읽는 스냅숏")
    a = ap.parse_args()
    if a.cmd == "make":
        meta = make(a.evalset, a.sheet, snapshot_describe(a.snapshot))
        print(f"{a.sheet}: 문항 {meta['targets']} · 행 {meta['rows']} · 후보 단위 {meta['candidate_units']} "
              f"(후보 {meta['candidates_sha12']} · test {meta['test_jsonl_sha12']})")
    elif a.cmd == "tally":
        report(select(check_sheet(a.evalset, a.sheet, a.meta)))
    else:
        out = a.out or (a.evalset / "m4_resolved_retrieval.json")
        h = resolve(a.evalset, a.sheet, out, a.meta)
        print(f"{out}: sha256 {h} (앞 12자 {h[:12]}). AMENDMENTS 기록은 사용자 확인 뒤(동결 전)")


if __name__ == "__main__":
    main()
