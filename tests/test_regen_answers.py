"""구성 고정 재생성(eval/regen_answers.py, AMENDMENTS 13). 실자료(스냅숏 · v1 · v1-r1, git 제외)가 없으면 건너뛴다.

바이트 항등(고치기 전 refs.py로 v1 재현)은 refs.py 수정 전에 한 번만 확인했고(AMENDMENTS 13), 여기서는 지금 refs.py로
바뀐 id 집합 · 나머지 줄 동일 · 기록한 v1-r1 파일과 같음을 본다."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))

V1, R1 = ROOT / "eval" / "evalset" / "v1", ROOT / "eval" / "evalset" / "v1-r1"
SNAP = ROOT / "data" / "raw" / "20261105"
CHANGED_T3 = {"test:t3:011", "test:t3:016", "test:t3:025", "test:t3:046", "test:t3:058", "test:t3:059", "test:t3:079",
              "test:t3:096", "test:t3:195", "dev:t3:000", "dev:t3:001"}
EMPTY = {"test:t3:058", "dev:t3:000"}

need = pytest.mark.skipif(not (V1.exists() and R1.exists() and SNAP.exists()), reason="평가셋 · 스냅숏 없음(git 제외)")


def lines(p: Path) -> list[str]:
    return p.read_text(encoding="utf-8").splitlines()


@need
def test_regen_reproduces_v1r1_and_changes_only_expected(tmp_path: Path) -> None:
    import regen_answers as RA
    import build_evalset as B

    out = tmp_path / "r"
    out.mkdir()
    rep = RA.regen(V1, out, B.load_world(SNAP))
    got = {i for ids in rep["바뀐 문항"].values() for i in ids}
    assert got == CHANGED_T3 and set(rep["빈 정답"]) == EMPTY  # T4-M2 m2_case 정답 변화 0
    assert rep["바뀐 구어체 행"] == 9 and not rep["answer_deleted all 경계 바뀜"]
    for f in ("test.jsonl", "dev.jsonl", "refusal.jsonl", "colloquial/test.jsonl", "colloquial/dev.jsonl"):
        assert (out / f).read_bytes() == (R1 / f).read_bytes(), f  # 기록한 v1-r1과 같음
    for f in ("test.jsonl", "dev.jsonl", "refusal.jsonl"):
        for a, b in zip(lines(V1 / f), lines(out / f), strict=True):
            if json.loads(a)["id"] not in CHANGED_T3:
                assert a == b  # 나머지 줄은 바이트까지 같다
    for x in map(json.loads, lines(out / "test.jsonl") + lines(out / "dev.jsonl")):
        assert bool(x["meta"].get("answer_empty")) == (x["id"] in EMPTY)
        if x["id"] in EMPTY:
            assert x["answer"]["uids"] == []


def test_refuses_nonempty_out(tmp_path: Path, monkeypatch) -> None:
    import regen_answers as RA

    (tmp_path / "x").write_text("a", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["regen_answers.py", "--out", str(tmp_path)])
    with pytest.raises(SystemExit, match="비어 있지 않다"):
        RA.main()
