"""구성 고정 재생성(PREREG 4-2 라벨 검수 5% 초과 분기, 2026-11-30 사용자 결정 "구성 고정").

v1 문항 구성(뽑힌 문항 · 슬롯 · 제외 목록 · 질문)은 그대로 두고, `mfds/refs.py`로 읽는 정답과 그 정답에서 나오는 메타만
지금 refs.py로 다시 계산해 `--out`(예: `eval/evalset/v1-r1`)에 쓴다. 생성기를 다시 돌리면 무작위 표본 순서 때문에
T3 · T4-M2 · 제외 목록이 연쇄로 바뀌므로(PREREG 4-2 "삭제 조문 정답 · 다시 뽑지 않습니다"와 같은 이유) 생성기 함수만
가져다 쓴다(`eval/build_evalset.py` · `eval/grouping.py`는 고치지 않음).

    python eval/regen_answers.py --out eval/evalset/v1-r1
    python eval/regen_answers.py --out <scratch> --expect-identical   # refs.py를 고치기 전 항등 검증(한 번)

다시 계산하는 것:
- T3: `answer.uids`(구성원 순서대로 현행 조문 합집합, `grouping.build_candidates`와 같은 순서) · `answer.refs` · `answer.deleted`,
  `meta.answer_deleted` · `answer_in_original` · `law_name_left` · `law_family_left` · `heldout_law`(`t1_t3_items`의 식).
  정답이 비면 `meta.answer_empty = true`(주 평가에서 뺌). 선택 당시 값(`rep` · `rep_left` · `rep_law_articles` ·
  `group_size` · `article_masked` · `source` · `members` · 질문)은 그대로 둔다. 가림 확인 두 가지를 다시 돌린다.
- T4-M2 `m2_case_ref_delegated`: 뽑힌 슬롯의 `answer.uids`와 `meta.heldout_law`(`t4_t6_slots` · `slot_items`의 식).
  구법 참조가 새로 생기거나 정답이 비면 멈춘다(그런 슬롯은 원래 뽑히지 않았을 것이라 구성 고정 전제가 깨짐).
- 그 밖의 문항 · refusal: 그대로 복사.
- 구어체 짝(`colloquial/test.jsonl` · `dev.jsonl`): 원래 문항의 `answer` · `slots`를 새 값으로 바꾼다(문장 · id 그대로, API 없음).

화면 출력은 건수 · id · 해시뿐이다(문서 원문 없음).
"""

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

import build_evalset as B  # noqa: E402
import grouping as G  # noqa: E402

V1 = ROOT / "eval" / "evalset" / "v1"
V1_TEST_SHA256 = "2910ce8292b2b78f635e9d5b116575b46baa4436a6a162ac78849b827355ebd6"  # 라벨 검수 생성 버전 `v1 2910ce8292b2`
FILES = ("test.jsonl", "dev.jsonl", "refusal.jsonl")
COLLOQUIAL = ("test.jsonl", "dev.jsonl")
M2_CASE = "m2_case_ref_delegated"


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


class Recalc:
    """한 스냅숏 World로 v1 문항의 refs 의존 값을 다시 계산한다."""

    def __init__(self, w):
        self.w = w
        self.kind_of = {a: w.laws[a.split(":")[1]].kind for a in w.articles}
        self._res: dict[str, object] = {}

    def res(self, pid: str):
        """`case_refs`와 같다: 참조조문이 비면 None."""
        if pid not in self._res:
            t = G.clean_html(self.w.precs[pid].get("참조조문"))
            self._res[pid] = self.w.resolver.resolve(t) if t else None
        return self._res[pid]

    def t3(self, x: dict) -> dict:
        w, members = self.w, x["meta"]["members"]
        texts = {m: G.t3_text(w.precs[m]) for m in members}
        # t1_t3_pools: 정답은 참조조문이 있고(crefs) 본문이 있는 판례만, 현행 조문 · 별표 제외
        ans = {m: B.ref_articles(self.res(m), True) if self.res(m) is not None and texts[m] else [] for m in members}
        answer = list(dict.fromkeys(a for m in members for a in ans[m]))
        refs = list(dict.fromkeys(r.uid for m in members if self.res(m) is not None for r in self.res(m).refs
                                  if not r.historical and not r.uid.startswith("anx:")))
        doc = next(m for m in members if texts[m])
        if doc != x["meta"]["source"]:
            raise SystemExit(f"{x['id']}: 질문 원천이 meta.source와 다르다")
        raw = texts[doc]
        masked = G.mask_article_refs(raw)
        if w.resolver.resolve(x["question"]).article_uids:
            raise SystemExit(f"{x['id']}: 조문 가린 질문에 refs 조문이 남았다")
        if B.law_ids_in(w, x["question_law_masked"]):
            raise SystemExit(f"{x['id']}: 법령명까지 가린 질문에 식약처 법령 토큰이 남았다")
        deleted = [a for a in answer if w.articles.get(a) is not None and w.articles[a].deleted]
        current = [a for a in answer if a not in deleted] or answer
        gold_laws = {a.split(":")[1] for a in current}
        got = B.law_ids_in(w, masked)
        y = json.loads(json.dumps(x))
        y["answer"] = {"uids": answer, "refs": refs, "deleted": deleted}
        meta = y["meta"]
        meta["answer_deleted"] = "none" if not deleted else ("all" if len(deleted) == len(answer) else "some")
        meta["answer_in_original"] = bool(set(current) & set(w.resolver.resolve(raw).article_uids))
        meta["law_name_left"] = bool(got & gold_laws)
        meta["law_family_left"] = bool({w.lawdict.root(g) for g in got} & {w.lawdict.root(g) for g in gold_laws})
        meta["heldout_law"] = B.heldout_law_tag(w, current)
        if not answer:
            meta["answer_empty"] = True
        return y

    def m2_case(self, x: dict) -> dict:
        pid = x["slots"]["case"]["uid"].split(":", 1)[1]
        res = self.res(pid)
        if res is None:
            raise SystemExit(f"{x['id']}: 판례 참조조문이 없다")
        if any(r.historical for r in res.refs):
            raise SystemExit(f"{x['id']}: 구법 참조가 생겼다(숨은 조건 위반, 구성 고정 전제가 깨짐)")
        uids = list(dict.fromkeys(t for a in B.ref_articles(res, True) for t in self.w.delegations.get(a, [])
                                  if self.kind_of[t] == "대통령령"))
        if not uids:
            raise SystemExit(f"{x['id']}: 정답이 비었다(구성 고정 전제가 깨짐)")
        y = json.loads(json.dumps(x))
        y["answer"] = {**y["answer"], "uids": uids}
        law_uids = [v["uid"] for v in y["slots"].values() if str(v["uid"]).startswith("art:")]
        law_uids += [u for u in uids if u.startswith("art:")]
        y["meta"]["heldout_law"] = B.heldout_law_tag(self.w, law_uids)
        return y

    def item(self, x: dict) -> dict:
        if x["type"] == "T3":
            return self.t3(x)
        if x.get("intent") == M2_CASE:
            return self.m2_case(x)
        return x


def regen(src: Path, out: Path, w) -> dict:
    """src(v1 디렉터리) → out. 보고(건수 · id · 해시)를 돌려준다."""
    rc = Recalc(w)
    rep: dict = {"바뀐 문항": {}, "빈 정답": [], "answer_deleted all 경계 바뀜": [], "파일": {}}
    new_items: dict[str, dict] = {}
    for f in FILES:
        old = read_jsonl(src / f)
        new = [rc.item(x) if f != "refusal.jsonl" else x for x in old]
        for a, b in zip(old, new):
            if a != b:
                key = f"{b['type'] if b['type'] != 'T4' else b.get('intent')} {b['split']}"
                rep["바뀐 문항"].setdefault(key, []).append(b["id"])
                new_items[b["id"]] = b
                if b["meta"].get("answer_empty"):
                    rep["빈 정답"].append(b["id"])
                if (a["meta"].get("answer_deleted") == "all") != (b["meta"].get("answer_deleted") == "all"):
                    rep["answer_deleted all 경계 바뀜"].append(b["id"])
        data = B.dump_jsonl(new)
        (out / f).write_bytes(data)
        rep["파일"][f] = sha256(data)
    if rep["answer_deleted all 경계 바뀜"]:
        raise SystemExit(f"answer_deleted가 all과 그 밖 사이에서 바뀐 문항이 있다(구어체 대상 집합이 바뀜): "
                         f"{rep['answer_deleted all 경계 바뀜']}")
    col_src, col_out = src / "colloquial", out / "colloquial"
    col_out.mkdir(parents=True, exist_ok=True)
    changed_c = 0
    for f in COLLOQUIAL:
        rows = read_jsonl(col_src / f)
        for r in rows:
            y = new_items.get(r["orig_id"])
            if y is not None:
                r["answer"] = json.loads(json.dumps(y["answer"]))
                r["slots"] = json.loads(json.dumps(y["slots"]))
                changed_c += 1
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
        (col_out / f).write_bytes(data)
        rep["파일"][f"colloquial/{f}"] = sha256(data)
    rep["바뀐 구어체 행"] = changed_c
    if (src / "m4_candidates").is_dir():  # M4 후보는 refs.py를 쓰지 않는다(m4_candidates.py) → 그대로
        shutil.copytree(src / "m4_candidates", out / "m4_candidates")
    return rep


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--src", default=str(V1))
    ap.add_argument("--snapshot", default=B.SNAPSHOT)
    ap.add_argument("--expect-identical", action="store_true", help="출력이 src와 바이트까지 같은지 단언(refs.py 수정 전 항등 검증)")
    a = ap.parse_args()
    src, out = Path(a.src), Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out}가 비어 있지 않다(덮어쓰지 않는다)")
    got = sha256((src / "test.jsonl").read_bytes())
    if src.resolve() == V1.resolve() and got != V1_TEST_SHA256:
        raise SystemExit(f"v1 test.jsonl 해시가 다르다({got[:12]})")
    out.mkdir(parents=True, exist_ok=True)
    w = B.load_world(ROOT / a.snapshot)
    rep = regen(src, out, w)
    rep["src test.jsonl"] = got
    if a.expect_identical:
        diff = [f for f in (*FILES, *(f"colloquial/{c}" for c in COLLOQUIAL))
                if (src / f).read_bytes() != (out / f).read_bytes()]
        rep["항등"] = "같음" if not diff else f"다름 {diff}"
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    if a.expect_identical and rep["항등"] != "같음":
        sys.exit(1)


if __name__ == "__main__":
    main()
