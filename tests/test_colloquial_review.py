"""scripts/colloquial_review.py: 표본(시드 순서 · 겹침 없음 · Text2Cypher 17 · 17 · 4 · 12), 처리를 마친 세트에서만 뽑기,
사전 밖 이름 확인 행(중복 없음), 판정 칸 대조, 커밋 파일에 문장이 옮겨지지 않음, Wilson · 분기.

스냅숏 · v1은 git 밖이라 쓰지 않는다. 합성 문항과 작은 법령 사전만 쓴다.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "scripts"))

import colloquial as C  # noqa: E402
import colloquial_review as R  # noqa: E402
import extract as E  # noqa: E402
from mfds.refs import LawDict  # noqa: E402

SECRET = "가짜구어체문장테스트"
OOD_S = "트리아졸람이랑 리팜피신 같이 먹어도 괜찮은지 알려 줄래요?"


@pytest.fixture()
def chk():
    ctx = E.Ctx(LawDict({"식품위생법": "000001"}, {"000001": "법률"}, {"000001": "식품위생법"}, {}, set()), None)
    ings = {"ing:triazolam": {"name": "triazolam", "aliases": []},
            "ing:rifampicin": {"name": "rifampicin", "aliases": []}}
    return C.Checker(ctx.r, ctx.laws, ings, {})


def t2(i):
    return {"id": f"test:t2:{i:03d}", "type": "T2", "group": "t2c", "split": "test", "input": "원문 질문 " * 4,
            "slots": {"ing_a": {"label": "triazolam", "uid": "ing:triazolam"},
                      "ing_b": {"label": "rifampicin", "uid": "ing:rifampicin"}},
            "answer": {"uids": ["rule:1"], "verdict": "금기", "rule_ids": ["r1"]}}


def att_rec(i, rnd, s, fails=()):
    return {"id": i, "round": rnd, "fails": list(fails), "sentence": s, "ood": [], "config": "c"}


@pytest.fixture()
def world(monkeypatch, tmp_path, chk):
    """t2 세 문항: 000 · 001은 사전 밖 이름 문장, 002는 영문 이름 문장."""
    items = [t2(i) for i in range(3)]
    monkeypatch.setattr(C, "OUT", tmp_path)
    monkeypatch.setattr(C, "JUDGMENTS", tmp_path / "j.csv")
    monkeypatch.setattr(C, "targets", lambda split: items)
    monkeypatch.setattr(C, "attempts_path", lambda split: tmp_path / "a.jsonl")
    monkeypatch.setattr(C, "checker", lambda: chk)
    monkeypatch.setattr(C, "read_dict", lambda: ({}, "d"))
    C.append(tmp_path / "a.jsonl", [att_rec("test:t2:000", 1, OOD_S), att_rec("test:t2:001", 1, OOD_S + " 정말요"),
                                    att_rec("test:t2:002", 1, "triazolam이랑 rifampicin 같이 먹어도 되는지 알려 줄래요?")])
    C.cmd_finalize(NS(split="test"))
    return NS(path=tmp_path, items=items)


def args(path, **kw):
    return NS(out=str(path / "review.csv"), judgments=str(path / "j.csv"), errors=str(path / "e.csv"),
              label="v1", bundle=None, stage=None, **kw)


# ---- 표본 ----

def _rows():
    out = []
    for typ, n in (("T1", 200), ("T3", 181), ("T7", 121), ("T2", 200), ("T4-M1", 60), ("T4-M2", 60), ("T4-M3", 50),
                   ("T4-M4", 30), ("T6", 50), ("T5", 150)):
        out += [{"orig_id": f"test:{typ.lower()}:{k:03d}", "type": typ} for k in range(n)]
    return out


def test_sampling_seeded_disjoint_and_split_by_size():
    rows = _rows()
    for b in R.BUNDLES:
        s1, s2 = R.stage_ids(rows, b, 1, "v1"), R.stage_ids(rows, b, 2, "v1")
        assert len(s1) == len(s2) == 50 and not set(s1) & set(s2)
        assert s1 == R.stage_ids(list(reversed(rows)), b, 1, "v1")  # 입력 순서와 무관
    t2c = R.stage_ids(rows, "Text2Cypher", 1, "v1")
    sub = [R.bundle_of(next(r["type"] for r in rows if r["orig_id"] == i))[1] for i in t2c]
    assert {k: sub.count(k) for k in ("T2", "T4", "T6", "거절")} == {"T2": 17, "T4": 17, "T6": 4, "거절": 12}
    assert R.stage_ids(rows, "T1", 1, "v1") != R.stage_ids(rows, "T1", 1, "재생성 1")
    with pytest.raises(SystemExit):
        R.stage_ids([r for r in rows if r["type"] != "T6"][:], "Text2Cypher", 1, "v1")


def test_bundle_of():
    assert R.bundle_of("T7") == ("T7", "T7") and R.bundle_of("T4-M3") == ("Text2Cypher", "T4")
    assert R.bundle_of("T5") == ("Text2Cypher", "거절") and R.bundle_of("T6") == ("Text2Cypher", "T6")


# ---- 사전 밖 이름 확인 ----

def test_ood_rows_not_duplicated(world):
    a = args(world.path)
    R.cmd_ood(a)
    rows = R.read_review(world.path / "review.csv")
    assert [(r["원래 문항 id"], r["단계"]) for r in rows] == [("test:t2:000", R.OOD1), ("test:t2:001", R.OOD1)]
    R.cmd_ood(a)  # 판정 입력 전에 다시 돌려도 더하지 않음(review.csv 빈 행 기준)
    assert len(R.read_review(world.path / "review.csv")) == 2
    rows[0][C.OOD_STAGE] = rows[1][C.OOD_STAGE] = "보존"
    R.write_review(world.path / "review.csv", rows)
    # review.csv에만 값이 있고 추출 전이면 여전히 판정 대기
    assert R.World().problems() and "판정 대기 2건" in R.World().problems()[0]
    assert R.cmd_extract(a) == 0
    assert len(C.ood_judged()) == 2 and C.ood_rejects() == frozenset()
    assert R.World().problems() == []
    (world.path / "review.csv").unlink()  # git 밖 파일이 날아가도
    R.cmd_ood(a)
    assert not (world.path / "review.csv").exists()  # 커밋된 판정 행은 다시 만들지 않음


def test_stage_needs_processed_set(world):
    a = args(world.path)
    with pytest.raises(SystemExit):  # 사전 밖 판정 대기
        R.cmd_stage(NS(**{**vars(a), "stage": 1}))
    R.cmd_ood(a)
    rows = R.read_review(world.path / "review.csv")
    rows[0][C.OOD_STAGE], rows[1][C.OOD_STAGE] = "보존", "안 보존"
    R.write_review(world.path / "review.csv", rows)
    R.cmd_extract(a)
    w = R.World()
    assert any("재시도 대기" in p for p in w.problems())  # 안 보존 1회차 → todo2
    C.append(world.path / "a.jsonl", [att_rec("test:t2:001", 2, OOD_S + " 다시")])
    assert any("finalize" in p for p in R.World().problems())  # test.jsonl이 낡음
    C.cmd_finalize(NS(split="test"))
    assert any("판정 대기 1건" in p for p in R.World().problems())  # 2회차 문장도 사전 밖
    R.cmd_ood(a)
    rows = R.read_review(world.path / "review.csv")
    assert rows[-1]["단계"] == R.OOD2 and rows[-1]["원래 문항 id"] == "test:t2:001"
    rows[-1][C.OOD_STAGE] = "안 보존"
    R.write_review(world.path / "review.csv", rows)
    R.cmd_extract(a)
    C.cmd_finalize(NS(split="test"))  # 2회차 안 보존 → 뺌
    assert [r["orig_id"] for r in C.read_jsonl(world.path / "test.jsonl")] == ["test:t2:000", "test:t2:002"]
    assert R.World().problems() == []
    assert len(list(world.path.glob("test_*.jsonl"))) == 2  # 판정한 두 버전이 남음


# ---- 판정 대조 ----

def _row(**kw):
    r = {"원래 문항 id": "test:t7:001", "묶음": "T7", "하위 유형": "T7", "유형": "T7", "단계": R.STAGE1,
         "생성 버전": "v1 abc", "구어체 문장": SECRET, "바꿔 쓰기 입력": SECRET,
         "정답 판정": "", "말투": "", C.OOD_STAGE: "", "오류": ""}
    r.update(kw)
    return r


def test_check_row_rules():
    ok = [_row(), _row(**{"정답 판정": "맞음", "말투": "어색함"}),
          _row(**{"정답 판정": "틀림", "말투": "자연스러움", "오류": "answer_broken"}),
          _row(**{"묶음": "Text2Cypher", "정답 판정": "틀림", "말투": "자연스러움", "오류": "slot_lost; answer_broken"}),
          _row(**{"단계": R.OOD1, C.OOD_STAGE: "안 보존"})]
    for r in ok:
        assert R.check_row(r)[1] == [], r
    bad = [_row(**{"정답 판정": "맞음"}),  # 말투 없음
           _row(**{"정답 판정": "틀림", "말투": "자연스러움"}),  # 코드 없음
           _row(**{"정답 판정": "맞음", "말투": "자연스러움", "오류": "answer_broken"}),
           _row(**{"정답 판정": "틀림", "말투": "자연스러움", "오류": "slot_lost"}),  # T7에 slot_lost
           _row(**{"정답 판정": "틀림", "말투": "자연스러움", "오류": "answer_broken@3"}),
           _row(**{"정답 판정": "틀림", "말투": "자연스러움", "오류": "split"}),
           _row(**{"오류": "answer_broken"}),
           _row(**{"정답 판정": "맞음", "말투": "자연스러움", C.OOD_STAGE: "보존"}),
           _row(**{"단계": R.OOD1, "정답 판정": "맞음", "말투": "자연스러움"}),
           _row(**{"단계": R.OOD1, C.OOD_STAGE: "몰라"}),
           _row(**{"단계": "3차"})]
    for r in bad:
        assert R.check_row(r)[1], r


def test_extract_files_have_no_sentences(tmp_path):
    rows = [_row(**{"원래 문항 id": f"test:t7:{k:03d}", "정답 판정": "틀림" if k < 2 else "맞음", "말투": "자연스러움",
                    "오류": "answer_broken" if k < 2 else ""}) for k in range(50)]
    rows.append(_row(**{"원래 문항 id": "test:t2:001", "묶음": "Text2Cypher", "하위 유형": "T2", "유형": "T2",
                        "단계": R.OOD1, C.OOD_STAGE: "보존"}))
    R.write_review(tmp_path / "review.csv", rows)
    a = args(tmp_path)
    assert R.cmd_extract(a) == 0
    for name in ("j.csv", "e.csv"):
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert SECRET not in text and "\r" not in text
    j = (tmp_path / "j.csv").read_text(encoding="utf-8").splitlines()
    assert j[0].split(",") == R.J_HEADER and len(j) == 52
    assert (tmp_path / "e.csv").read_text(encoding="utf-8").count("answer_broken") == 2
    R.write_review(tmp_path / "review.csv", rows + rows[:1])  # 같은 버전 · 단계 두 번
    assert R.cmd_extract(a) == 1


def test_rate_lines_and_branch():
    def st(n, wrong, judged=None):
        return {"total": n, "judged": n if judged is None else judged, "wrong": wrong, "awkward": 0}
    lines = R.rate_lines({("T1", "v", R.STAGE1): st(50, 0), ("T3", "v", R.STAGE1): st(50, 1),
                          ("T7", "v", R.STAGE1): st(50, 6), ("Text2Cypher", "v", R.STAGE1): st(50, 2),
                          ("Text2Cypher", "v", R.STAGE2): st(50, 4)})
    assert "0 / 50" in lines[0] and "5% 이하" in lines[0] and "7.1%" in lines[0]
    assert "2차 필요" in lines[1] and "확정" not in lines[1]
    assert "2차 필요" in lines[2] and "5% 초과 확정" in lines[2]  # T7: 1차 6건이면 조기 판단
    assert "6 / 100" in lines[3] and "재생성" in lines[3]  # Text2Cypher: 1 · 2차 합
    assert R.branch(0.06, regen=True).endswith("기술 통계로만")
