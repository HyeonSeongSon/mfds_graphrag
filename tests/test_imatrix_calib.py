"""scripts/imatrix_calib.py: 법령별 라운드로빈 · 고시 묶기 · 누수 검사 · 멈춤 조건. 그래프는 쿼리 결과 행(dict)으로 흉내 낸다
(BASED_ON_LAW = AdminRule → Article | Paragraph, 대상 uid에 law_id)."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import imatrix_calib as I  # noqa: E402

LAWS = {"000001", "000002", "000003"}


def law_rows(law_id: str, n: int, size: int = 100) -> list[dict]:
    return [{"law_id": law_id, "uid": f"art:{law_id}:{i}", "text": f"{law_id}조문{i}" + "가" * size} for i in range(n)]


def notice_rows(rule: str, n: int, size: int = 100) -> list[dict]:
    return [{"rule": rule, "uid": f"admart:{rule}:{i}", "text": f"{rule}고시{i}" + "나" * size} for i in range(n)]


def test_law_id_of_reads_article_and_paragraph_uids() -> None:
    assert I.law_id_of("art:011892:17") == "011892"
    assert I.law_id_of("par:009740:24:5") == "009740"
    assert I.law_id_of("art:000001:24-3") == "000001"
    assert I.law_id_of("adm:1") is None


def test_notice_bundle_most_links_then_smaller_law_id_else_no_law() -> None:
    links = [("adm:a", "art:000002:1"), ("adm:a", "par:000002:3:1"), ("adm:a", "art:000001:9"),   # 000002가 2번
             ("adm:b", "art:000003:1"), ("adm:b", "art:000001:1"),                             # 동률 → 작은 쪽
             ("adm:d", "art:999999:1")]                                                       # 87개 밖 law_id는 세지 않음
    nb = I.notice_bundles(links, {"adm:a", "adm:b", "adm:c", "adm:d"}, LAWS)
    assert nb == {"adm:a": "000002", "adm:b": "000001", "adm:c": I.NO_LAW, "adm:d": I.NO_LAW}


def test_round_robin_spreads_evenly_and_respects_target() -> None:
    rows = law_rows("000001", 50) + law_rows("000002", 50) + law_rows("000003", 2)
    r = I.build(rows, [], [], LAWS, [], [], seed=1, target=3_000)
    total = len(I.SEP.join(u.text for u in r.units))
    assert total <= 3_000
    got = {b: v["picked"] for b, v in r.by_bundle.items()}
    assert got["000003"] == 2                               # 작은 묶음은 다 쓰고 건너뜀
    assert abs(got["000001"] - got["000002"]) <= 1         # 나머지는 고르게


def test_seed_reproducible_and_changes_order() -> None:
    rows = law_rows("000001", 30) + law_rows("000002", 30)
    a = [u.uid for u in I.build(rows, [], [], LAWS, [], [], seed=7, target=2_000).units]
    b = [u.uid for u in I.build(rows, [], [], LAWS, [], [], seed=7, target=2_000).units]
    c = [u.uid for u in I.build(rows, [], [], LAWS, [], [], seed=8, target=2_000).units]
    assert a == b and a != c


def test_notices_interleave_inside_their_law_bundle() -> None:
    rows = law_rows("000001", 3)
    notes = notice_rows("adm:x", 3)
    links = [{"rule": "adm:x", "target": "art:000001:0"}]
    r = I.build(rows, notes, links, LAWS, [], [], seed=1, target=10_000)
    kinds = [u.kind for u in r.units if u.bundle == "000001"]
    assert kinds == ["law", "notice", "law", "notice", "law", "notice"]


def test_unlinked_notices_get_their_own_bundle_last() -> None:
    r = I.build(law_rows("000001", 1), notice_rows("adm:y", 1), [], LAWS, [], [], seed=1, target=10_000)
    assert [u.bundle for u in r.units] == ["000001", I.NO_LAW]


def test_laws_outside_the_87_and_non_law_sources_are_not_used() -> None:
    r = I.build(law_rows("999999", 3) + law_rows("000001", 1), [], [], LAWS, [], [], seed=1, target=10_000)
    assert {u.bundle for u in r.units} == {"000001"}
    with pytest.raises(ValueError):
        I.build([{"law_id": "000001", "uid": "case:1", "text": "판례"}], [], [], LAWS, [], [])


Q20 = "가나다라마바사아자차카타파하거너더러머버"           # 20자


def test_exact_containment_of_20_char_question_excludes_article() -> None:
    rows = [{"law_id": "000001", "uid": "art:000001:1", "text": "앞" + Q20 + "뒤" + "가" * 200}]
    leak = I.LeakIndex([Q20])
    assert leak.hit(rows[0]["text"]) == "exact"


def test_containment_boundary_080_excluded_079_kept() -> None:
    q = "".join(chr(0xAC00 + i * 7) for i in range(104))   # 공백 없는 104자 → 5-gram 100개
    g = sorted(I.grams(q))
    assert len(g) == 100
    leak = I.LeakIndex([q])
    # 첫 80개 · 79개 gram을 이어 붙인 조문(gram 경계 사이에 구분자)
    t80 = "|".join(q[i:i + 5] for i in range(80))
    t79 = "|".join(q[i:i + 5] for i in range(79))
    assert leak.hit(t80) == "contain"
    assert leak.hit(t79) is None


def test_short_question_is_not_used_for_containment() -> None:
    q19 = Q20[:19]
    leak = I.LeakIndex([q19])
    assert leak.qs == []
    assert leak.hit("앞" + q19 + "뒤") is None


def test_whitespace_is_ignored_for_length_and_match() -> None:
    q = " ".join(Q20)                        # 공백을 빼면 20자
    leak = I.LeakIndex([q])
    assert leak.hit("x" + Q20 + "y") == "exact"


def test_out_of_scope_law_name_excludes_article() -> None:
    rows = [{"law_id": "000001", "uid": "art:000001:1", "text": "수산업법에 따른 어쩌고" + "가" * 50},
            {"law_id": "000001", "uid": "art:000001:2", "text": "식품 관련" + "가" * 50}]
    r = I.build(rows, [], [], LAWS, [], ["수산업법"], seed=1, target=10_000)
    assert r.excluded == {"art:000001:1": "out_of_scope_law"}     # 제외는 멈춤 여부와 관계없이 기록
    assert r.stop                                                 # 1/2 = 50% → 묶음 멈춤


def test_leak_check_runs_before_round_robin_on_all_candidates() -> None:
    rows = law_rows("000001", 300) + law_rows("000002", 300)
    rows[299]["text"] = Q20 + rows[299]["text"]          # 라운드로빈으로는 뽑히지 않을 위치
    r = I.build(rows, [], [], LAWS, [Q20], [], seed=1, target=1_000)
    assert "art:000001:299" in r.excluded                # 상한과 관계없이 전체 후보에서 검사


def test_stop_when_total_excluded_over_1_percent() -> None:
    rows = law_rows("000001", 100) + law_rows("000002", 100)
    for i in range(3):
        rows[i]["text"] = Q20 + rows[i]["text"]
    r = I.build(rows, [], [], LAWS, [Q20], [], seed=1, target=10_000)
    assert r.stop and r.units == []                      # 3/200 = 1.5% > 1%
    rows2 = law_rows("000001", 100) + law_rows("000002", 100)
    rows2[0]["text"] = Q20 + rows2[0]["text"]
    r2 = I.build(rows2, [], [], LAWS, [Q20], [], seed=1, target=10_000)
    assert not r2.stop                                   # 1/200 = 0.5%


def test_stop_when_one_bundle_loses_half() -> None:
    rows = law_rows("000001", 400) + law_rows("000002", 2)
    rows[-1]["text"] = Q20 + rows[-1]["text"]           # 000002 묶음 1/2 = 50%, 전체 1/402 < 1%
    r = I.build(rows, [], [], LAWS, [Q20], [], seed=1, target=10_000)
    assert any("000002" in s for s in r.stop)


def test_eval_questions_are_unmasked() -> None:
    qs = I.eval_questions()
    assert qs and not any("<S>" in q for q in qs)
    assert len(qs) > 2_000
