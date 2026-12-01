"""scripts/m4_review.py: 조문 묶기, 앞 30개 선택(맞음 0 건너뜀 · 앞 순번 빈칸 오류 · 뒤 순번 빈칸 · 보류 통과),
범위 안 보류 중단, 엑셀 cp949 다시 저장, meta 불일치 거부, 30개 미만 거부, 출력 덮어쓰기 거부, `score.gold()` 호환.

합성 평가셋만 쓴다(스냅숏 · 실제 평가셋 경로는 건드리지 않는다).
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("m4_review", ROOT / "scripts" / "m4_review.py")
MR = importlib.util.module_from_spec(spec)
sys.modules["m4_review"] = MR
spec.loader.exec_module(MR)

sys.path.insert(0, str(ROOT / "eval"))
import score  # noqa: E402


def _describe(uid):
    return f"표기 {uid}", f"본문 {uid} " * 50


def _evalset(tmp_path, n_items=36, sources_per_item=2, multi_snippets=5):
    """대상 n_items개, 문항마다 출처 조문 sources_per_item개(첫 출처는 후보 단위 multi_snippets개)."""
    ev = tmp_path / "ev"
    (ev / "m4_candidates").mkdir(parents=True)
    lines = []
    for k in range(n_items):
        target = f"art:00{k:04d}:7"
        lines.append(json.dumps({"id": f"test:m4_citing_articles:{k:03d}", "type": "T4-M4", "split": "test",
                                 "meta": {"pool_rank": k + 1}, "slots": {"article": {"uid": target}}}))
        cands = []
        for s in range(sources_per_item):
            for u in range(multi_snippets if s == 0 else 1):
                cands.append({"source": f"art:99{k:04d}:{s + 1}", "target": target,
                              "unit": f"par:99{k:04d}:{s + 1}:{u + 1}", "snippet": f"문맥{k}-{s}-{u}"})
        MR.candidate_file(ev, target).write_text("\n".join(json.dumps(c) for c in cands) + "\n", encoding="utf-8")
    # 다른 유형은 무시돼야 함
    lines.append(json.dumps({"id": "test:t1:000", "type": "T1", "split": "test", "meta": {}, "slots": {}}))
    (ev / "test.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ev


def _fill(sheet, verdicts):
    """verdicts: {(문항 번호 k, 출처 번호 s): 값}. 기본은 빈칸."""
    rows = MR.read_sheet(sheet)
    for r in rows:
        k = int(r["pool_rank"]) - 1
        s = int(r["출처 uid"].rsplit(":", 1)[1]) - 1
        r[MR.VERDICT] = verdicts.get((k, s), r[MR.VERDICT])
    MR.write_sheet(sheet, rows)


def _make(tmp_path, **kw):
    ev = _evalset(tmp_path, **kw)
    sheet = tmp_path / "sheet.csv"
    MR.make(ev, sheet, _describe)
    return ev, sheet


def test_groups_units_into_source_articles_and_shows_all_contexts(tmp_path):
    ev, sheet = _make(tmp_path)
    rows = MR.read_sheet(sheet)
    assert len(rows) == 36 * 2
    first = rows[0]
    assert first["맞은 곳 수"] == "5"
    assert all(f"문맥0-0-{u}" in first["문맥"] for u in range(5))  # 5개 전부 표시
    meta = json.loads(MR.meta_path(sheet).read_text(encoding="utf-8"))
    assert meta["targets"] == 36 and meta["rows"] == 72 and meta["candidate_units"] == 36 * 6
    assert MR.read_sheet(sheet)[0]["pool_rank"] == "1"  # 첫 줄이 열 이름(주석 줄 없음)
    assert sheet.read_text(encoding="utf-8-sig").splitlines()[0].split(",")[0] == "순서"


def test_make_does_not_overwrite_judged_sheet(tmp_path):
    ev, sheet = _make(tmp_path)
    _fill(sheet, {(0, 0): MR.YES})
    with pytest.raises(SystemExit):
        MR.make(ev, sheet, _describe)
    assert MR.has_judgments(sheet)


def _judge_all(sheet, k_range, yes_items=None):
    """k_range 문항의 모든 출처를 판정: yes_items에 있으면 첫 출처 맞음, 아니면 틀림."""
    v = {}
    for k in k_range:
        for s in range(2):
            v[(k, s)] = MR.YES if (k in (yes_items or set(range(36))) and s == 0) else MR.NO
    _fill(sheet, v)


def test_selects_first_30_with_answers_skipping_zero_items(tmp_path):
    ev, sheet = _make(tmp_path)
    zero = {3, 10}  # 정답 없는 문항(pool_rank 4 · 11)
    _judge_all(sheet, range(32), set(range(32)) - zero)
    res = MR.select(MR.check_sheet(ev, sheet))
    assert res["ok"] and len(res["selected"]) == 30
    ids = list(res["selected"])
    assert "test:m4_citing_articles:003" not in ids and "test:m4_citing_articles:010" not in ids
    assert ids[-1] == "test:m4_citing_articles:031"  # 32번째 문항이 30번째 정답 문항
    assert res["zero"] == ["test:m4_citing_articles:003", "test:m4_citing_articles:010"]


def test_later_items_may_stay_blank_or_on_hold(tmp_path):
    ev, sheet = _make(tmp_path)
    _judge_all(sheet, range(30))
    _fill(sheet, {(32, 0): MR.HOLD})  # 31번째 이후 보류 · 빈칸은 무시
    res = MR.select(MR.check_sheet(ev, sheet))
    assert res["ok"] and res["unused"] == 6


def test_blank_in_leading_range_is_an_error(tmp_path):
    ev, sheet = _make(tmp_path)
    _judge_all(sheet, range(30))
    _fill(sheet, {(4, 1): ""})  # 5번째 문항(맞음 있음) 안의 한 행만 비움
    res = MR.select(MR.check_sheet(ev, sheet))
    assert not res["ok"] and res["reason"] == "incomplete" and res["item"] == "test:m4_citing_articles:004"
    # 앞 순번을 비워 둔 채 뒤 순번만 판정해도 통과하지 않는다
    ev2, sheet2 = _make(tmp_path / "b")
    _judge_all(sheet2, range(10, 36))
    assert MR.select(MR.check_sheet(ev2, sheet2))["reason"] == "incomplete"


def test_hold_inside_range_stops_even_when_item_has_yes(tmp_path):
    ev, sheet = _make(tmp_path)
    _judge_all(sheet, range(30))
    _fill(sheet, {(2, 1): MR.HOLD})
    res = MR.select(MR.check_sheet(ev, sheet))
    assert not res["ok"] and res["hold"]


def test_invalid_verdict_value_rejected_anywhere(tmp_path):
    ev, sheet = _make(tmp_path)
    _fill(sheet, {(35, 1): "맞아"})  # 선택 범위 밖이어도
    with pytest.raises(SystemExit):
        MR.check_sheet(ev, sheet)


def test_fewer_than_30_with_answers_is_rejected(tmp_path):
    ev, sheet = _make(tmp_path)
    _judge_all(sheet, range(36), set(range(29)))  # 정답 있는 문항 29
    res = MR.select(MR.check_sheet(ev, sheet))
    assert not res["ok"] and res["reason"] == "short" and len(res["selected"]) == 29
    out = tmp_path / "out.json"
    with pytest.raises(SystemExit):
        MR.resolve(ev, sheet, out)
    assert not out.exists()


def test_cp949_resaved_sheet_is_read(tmp_path):
    ev, sheet = _make(tmp_path)
    _judge_all(sheet, range(30))
    text = sheet.read_text(encoding="utf-8-sig")
    sheet.write_bytes(text.encode("cp949", errors="replace"))
    assert len(MR.read_sheet(sheet)) == 72
    assert MR.select(MR.check_sheet(ev, sheet))["ok"]
    out = tmp_path / "out.json"
    MR.resolve(ev, sheet, out)
    assert out.exists()


def test_sheet_that_no_longer_matches_candidates_or_meta_is_rejected(tmp_path):
    ev, sheet = _make(tmp_path)
    _judge_all(sheet, range(30))
    rows = MR.read_sheet(sheet)
    MR.write_sheet(sheet, rows[1:])  # 행을 지움
    with pytest.raises(SystemExit):
        MR.check_sheet(ev, sheet)
    MR.write_sheet(sheet, rows)
    MR.check_sheet(ev, sheet)  # 되돌리면 통과
    f = next((ev / "m4_candidates").glob("*.jsonl"))  # 후보 파일이 바뀌면 meta와 어긋남
    f.write_text(f.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        MR.check_sheet(ev, sheet)


def test_sheet_with_other_name_needs_explicit_meta(tmp_path):
    ev, sheet = _make(tmp_path)
    _judge_all(sheet, range(30))
    judged = tmp_path / "judged.csv"  # 시트 이름이 달라 짝 meta를 못 찾음
    judged.write_bytes(sheet.read_bytes())
    with pytest.raises(SystemExit):
        MR.check_sheet(ev, judged)
    assert MR.select(MR.check_sheet(ev, judged, MR.meta_path(sheet)))["ok"]
    out = tmp_path / "o.json"
    MR.resolve(ev, judged, out, MR.meta_path(sheet))
    assert len(json.loads(out.read_text(encoding="utf-8"))) == 30


def test_resolve_writes_selected_answers_and_refuses_to_overwrite(tmp_path):
    ev, sheet = _make(tmp_path)
    _judge_all(sheet, range(30))
    out = tmp_path / "m4_resolved_retrieval.json"
    h = MR.resolve(ev, sheet, out)
    ans = json.loads(out.read_text(encoding="utf-8"))
    assert len(ans) == 30 and ans["test:m4_citing_articles:000"] == ["art:990000:1"]
    assert len(h) == 64
    with pytest.raises(SystemExit):
        MR.resolve(ev, sheet, out)  # 이미 있으면 거부
    # score.gold()가 읽는다: 선택된 문항은 정답, 그 밖은 정답 미확정
    item = {"id": "test:m4_citing_articles:000", "type": "T4-M4"}
    g = score.gold(item, ans)
    assert g.cur == {"art:990000:1"} and g.status == "main"
    assert score.gold({"id": "test:m4_citing_articles:031", "type": "T4-M4"}, ans).status == "pending"
