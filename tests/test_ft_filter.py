"""어댑터 B 학습 데이터 D2 도구(scripts/ft_filter.py) 테스트. 그래프는 가짜를 쓰고 네트워크는 막는다."""

import json
import random
import sys
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))

import ft_data as D  # noqa: E402
import ft_filter as FF  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("테스트에서 네트워크 호출 금지")
    monkeypatch.setattr(urllib.request, "urlopen", blocked)


def fake_graph() -> D.Graph:
    law_name = {"001": "약사법", "002": "약사법 시행령", "003": "약사법 시행규칙"}
    return D.Graph(drv=SimpleNamespace(close=lambda: None), law_name=law_name,
                   law_kind={"001": "법률", "002": "대통령령", "003": "총리령"},
                   law_names={k: {v} for k, v in law_name.items()},
                   ing={"ing:warfarin": {"name": "warfarin", "aliases": [], "base": None}})


def art(n=44, uid=None):
    return {"type": "article", "uid": uid or f"art:001:{n}", "law": "약사법", "number": n, "branch": 0,
            "label": D.art_label("약사법", n, 0)}


def brow(i, intent="article_text", q=None, split="train", slots=None):
    return {"id": f"{intent}:{i:03d}", "intent": intent, "question": q or f"약사법 제{i}조의 본문을 그대로 보여 주세요.",
            "cypher": f"MATCH (a {{n:{i}}}) RETURN DISTINCT a.uid AS uid LIMIT 200", "split": split, "trial": False,
            "slots": {"article": art(i)} if slots is None else slots, "forms": {}, "answer": {}}


# ---------------------------------------------------------------- 의도 표현 규칙


@pytest.mark.parametrize("intent,masked,bad", [
    # 반환 종류
    ("t6_dispositions_by_article", "<S>을 근거로 든 처분이 몇 건이야?", False),
    ("t6_dispositions_by_article", "<S>을 근거로 든 처분 목록 보여줘", True),
    ("t6_dispositions_by_industry_type", "<S>에 대한 <S>이 몇 번 나오는지 세어 주세요.", False),
    ("article_text", "<S> 본문을 보여 주세요.", False),
    ("article_text", "<S>는 몇 개의 항으로 되어 있나요?", True),
    ("age_limit_of_ingredient", "<S>는 몇 살부터 쓰면 안 되나요?", False),
    # DUR 유형
    ("t6_pair_rules_by_ingredient", "<S>와 같이 쓰면 안 되는 조합은 몇 개야?", False),
    ("t6_pair_rules_by_ingredient", "<S>가 포함된 조합은 몇 개야?", True),          # 병용 필수어 없음
    ("t6_pair_rules_by_ingredient", "<S>의 병용 조합과 임부 금기는 몇 개야?", True),  # 다른 유형 말
    ("t2_pair_contraindication", "<S>를 먹는데 <S>도 처방받아도 되나요?", False),    # t2는 필수어 없음
    ("t2_pair_contraindication", "<S>와 <S>를 임신 중에 같이 먹어도 되나요?", True),
    ("age_limit_of_ingredient", "<S>는 12세 미만에게 금기인가요?", False),
    ("age_limit_of_ingredient", "<S>에 대해 자세히 알려 주세요.", True),            # '자세히'의 '세'는 숫자 뒤가 아님
    ("age_limit_of_ingredient", "<S>를 아이에게 먹여도 되나요?", False),
    ("pregnancy_grade_of_ingredient", "<S>는 임산부가 먹어도 되나요?", False),
    ("pregnancy_grade_of_ingredient", "<S>는 어린이와 임산부 모두 금기인가요?", True),
    ("dur_rules_of_ingredient", "<S>의 DUR 규칙을 전부 보여줘", False),
    ("dur_rules_of_ingredient", "<S>의 병용금기 규칙을 보여줘", True),
    ("dur_rules_of_ingredient", "<S>의 병용 · 임부 · 연령 금기를 모두 보여줘", False),
    # 방향 규칙
    ("articles_cited_by_article", "<S>이 인용하는 다른 조문을 알려 주세요.", False),
    ("articles_cited_by_article", "<S>에서 어떤 조문을 인용해?", False),
    ("articles_cited_by_article", "<S>에 인용된 조문을 알려줘", False),
    ("articles_cited_by_article", "<S>가 어디에 인용됐어?", True),
    ("articles_cited_by_article", "<S>는 인용한 데가 어디야?", True),
    ("articles_cited_by_article", "<S>를 인용한 조문을 알려줘", True),
    ("parent_act_article", "<S>의 근거가 되는 상위 법률 조문을 알려 주세요.", False),
    ("parent_act_article", "<S>은 어느 법률 조문의 위임을 받아 만들어졌나요?", False),
    ("parent_act_article", "<S>가 위임한 조문을 알려줘", True),
    ("parent_act_article", "<S>에서 정한 하위 조문은?", True),
    ("combination_components", "<S> 복합제에는 어떤 성분들이 들어 있나요?", False),
    ("combination_components", "<S>가 들어간 복합제를 알려줘", True),
    # 하위 법령 범위
    ("t6_delegated_count", "<S>는 하위 법령 조문 몇 개에 맡기나요?", False),
    ("t6_delegated_count", "<S>의 위임을 받은 시행령과 시행규칙 조문은 몇 개?", False),
    ("t6_delegated_count", "<S>의 위임을 받은 시행령 조문은 몇 개?", True),
    ("law_decree_and_rule", "<S>의 시행규칙을 알려줘", True),
    ("m2_case_ref_delegated", "<S>의 참조조문이 대통령령으로 넘긴 조문은?", False),
    ("m2_case_ref_delegated", "<S>의 참조조문이 하위 법령으로 넘긴 조문은?", True),
    ("m2_case_ref_delegated", "<S>의 참조조문이 시행령이나 시행규칙으로 넘긴 조문은?", True),
    ("no_query", "몇 개야 시행령", False),
])
def test_intent_codes(intent, masked, bad):
    assert bool(FF.intent_codes(intent, masked)) is bad


def test_count_intents_match_base_cypher():
    p = D.OUT / "base_paraphrase.jsonl"
    if not p.exists():
        pytest.skip("base 없음")
    count = {r["intent"] for r in D.read_jsonl(p) if " AS n" in r["cypher"]}
    assert count == set(FF.COUNT_INTENTS)


# ---------------------------------------------------------------- 오타


def lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def test_typo_edit_distance_one_outside_slot_and_digits():
    g = fake_graph()
    chk = D.SlotCheck(g)
    row = brow(38)
    for k in range(30):
        res = FF.make_typo(row["question"], row, chk, g, random.Random(k))
        assert res is not None
        t = res["question"]
        assert lev(t, row["question"]) == 1
        assert "약사법 제38조" in t                     # 슬롯 · 숫자 그대로
        assert chk.check(row["intent"], row["slots"], row["forms"], t) == []
        assert res["typo"]["orig"] == row["question"][res["typo"]["pos"]]


def test_typo_deterministic_and_share():
    g = fake_graph()
    chk = D.SlotCheck(g)
    base = [brow(i) for i in range(1, 101)]
    by = {r["id"]: r for r in base}

    def run():
        rows = [{"id": r["id"], "intent": r["intent"], "question": r["question"], "target": r["cypher"],
                 "split": r["split"], "source": "original", "orig_id": r["id"], "typo": None} for r in base]
        st = FF.apply_typos(rows, by, chk, g, 7)
        return rows, st
    a, sa = run()
    b, _ = run()
    assert [r["question"] for r in a] == [r["question"] for r in b]
    assert sa["picked"] == 15 and sa["applied"] == 15
    assert sum(r["typo"] is not None for r in a) == 15


def test_typo_none_when_only_slot_text():
    g = fake_graph()
    row = brow(5, q="약사법 제5조")
    assert FF.make_typo(row["question"], row, D.SlotCheck(g), g, random.Random(0)) is None


# ---------------------------------------------------------------- 근접 중복


def test_near_dup_sentence_level_and_both_versions():
    targets = {"e0": "<S>의 본문을 그대로 보여 주시겠어요 부탁드립니다"}
    tm = {"orig": ["<S>의 본문을 그대로 보여 주시겠어요 부탁드립니다"],            # 같음 → 빠짐
          "para": ["<S>에는 어떤 내용이 규정되어 있는지 궁금해요"],                  # 다름 → 남음
          "typo": ["<S>의 본문을 그대로 보여 주시겠어요 부탁드립나다",               # 오타 뒤(0.8 미만일 수 있음)
                   "<S>의 본문을 그대로 보여 주시겠어요 부탁드립니다"]}             # 오타 전 → 빠짐
    hit = FF.near_dup_ids(tm, targets)
    assert hit == {"orig", "typo"}


def test_dedup_removes_original_keeps_paraphrase(monkeypatch):
    g = fake_graph()
    r0 = brow(9)
    by = {r0["id"]: r0}
    rows = [{"id": r0["id"], "intent": r0["intent"], "question": r0["question"], "target": r0["cypher"], "split": "train",
             "source": "original", "orig_id": r0["id"], "typo": None},
            {"id": r0["id"] + "#p0", "intent": r0["intent"], "question": "약사법 제9조에는 무슨 내용이 적혀 있는지 궁금해요",
             "target": r0["cypher"], "split": "train", "source": "paraphrase", "orig_id": r0["id"], "typo": None}]
    targets = {"e0": D.mask_sentence(r0["question"], r0, g)}
    kept, info = FF.dedup(rows, by, g, targets)
    assert [r["id"] for r in kept] == [r0["id"] + "#p0"]
    assert info["removed_original"] == 1 and info["originals_removed_paraphrases_kept"] == 1


# ---------------------------------------------------------------- no_query 비율


def nq_rows(n_other, n_orig, n_para):
    rows = [{"id": f"o{i}", "intent": "article_text", "source": "original", "split": "train"} for i in range(n_other)]
    rows += [{"id": f"nq{i}", "intent": "no_query", "source": "original", "split": "train"} for i in range(n_orig)]
    rows += [{"id": f"nqp{i}", "intent": "no_query", "source": "paraphrase", "split": "train"} for i in range(n_para)]
    return rows


def test_trim_no_query_above_11_percent():
    rows, info = FF.trim_no_query(nq_rows(800, 20, 100), 1)       # 120/920 = 13%
    assert info["removed"] > 0 and abs(info["share_after"] - 0.10) < 0.002
    assert sum(r["id"].startswith("nq") and r["source"] == "original" for r in rows) == 20   # 원문은 남김


def test_trim_no_query_within_and_below():
    _, info = FF.trim_no_query(nq_rows(900, 20, 80), 1)            # 100/1000 = 10%
    assert info["removed"] == 0 and "below_low" not in info
    _, info = FF.trim_no_query(nq_rows(950, 20, 30), 1)            # 5%
    assert info["removed"] == 0 and info["below_low"]


# ---------------------------------------------------------------- 파이프라인 · 연결 검사


def test_pipeline_order_and_outputs():
    g = fake_graph()
    base = [brow(i) for i in range(1, 21)]
    got = {r["id"]: {"questions": [f"약사법 제{int(r['id'][-3:])}조 본문이 어떻게 되어 있는지 보여 주세요.",
                                   r["question"],                                # 원문 동일 → 탈락
                                   "약사법 제999조 본문 보여줘"]}                     # 슬롯 탈락
           for r in base}
    rows, st = FF.pipeline(base, got, g, 5, 3, {}, do_guard=False)
    assert st["stages"] == ["filter", "typo", "dedup", "no_query"]
    assert st["drop_by_code"]["same"] == 20 and st["drop_by_code"]["slot_article_no"] == 20
    assert st["final"]["total"] == 40 and st["final"]["original"] == 20


def test_pipeline_stops_on_original_selfcheck_failure():
    g = fake_graph()
    base = [brow(1, intent="t6_delegated_count", q="약사법 제1조의 시행령 조문은 몇 개?")]
    with pytest.raises(SystemExit, match="원문 자가 검사"):
        FF.pipeline(base, {}, g, 5, 3, {}, do_guard=False)


def test_link_check_detects_wrong_orig_id():
    a, b = brow(1), brow(2)
    by = {a["id"]: a, b["id"]: b}
    ok = {"id": "x", "intent": a["intent"], "target": a["cypher"], "split": "train", "orig_id": a["id"]}
    FF.link_check([ok], by)
    with pytest.raises(SystemExit, match="mismatch"):
        FF.link_check([dict(ok, orig_id=b["id"])], by)
    with pytest.raises(SystemExit, match="missing_orig"):
        FF.link_check([dict(ok, orig_id="없는:id")], by)


# ---------------------------------------------------------------- 표본 · 카드


def test_pick_sample_per_intent_and_no_query_excluded():
    rows = []
    for k, it in enumerate(["article_text", "paragraph_text", "no_query"] + [f"i{j}" for j in range(21)]):
        for i in range(10):
            rows.append({"id": f"{it}:{i}", "intent": it, "source": "paraphrase"})
        rows.append({"id": f"{it}:o", "intent": it, "source": "original"})
    ids = FF.pick_sample(rows, 5)
    assert len(ids) == 100 and len(set(ids)) == 100
    assert not any(i.startswith("no_query") or i.endswith(":o") for i in ids)
    from collections import Counter
    c = Counter(i.split(":")[0] for i in ids)
    assert min(c.values()) >= 4 and len(c) == 23


def test_card_has_no_sentence_text(monkeypatch, tmp_path):
    g = fake_graph()
    secret = "비밀위반문구가 들어간 사유"
    base = [brow(i, q=f"약사법 제{i}조 관련 '{secret}' 처분 목록") for i in range(1, 6)]
    got = {r["id"]: {"questions": [f"약사법 제{i + 1}조 '{secret}' 처분 목록을 보여 주세요."]} for i, r in enumerate(base)}
    rows, st = FF.pipeline(base, got, g, 5, 3, {}, do_guard=False)
    st["targets"] = {"eval_items": 0, "eval_question_templates": 0, "strings_json": 0}
    st["inputs"] = {"base_paraphrase": "x", "attempts": "y", "attempts_path": "a", "ft_filter": "z"}
    st["output_sha"] = "s"
    monkeypatch.setattr(FF, "STATS", tmp_path / "s.json")
    monkeypatch.setattr(FF, "CARD", tmp_path / "card.md")
    monkeypatch.setattr(FF, "SAMPLE_JUDGMENTS", tmp_path / "none.csv")
    monkeypatch.setattr(D, "JUDGMENTS", tmp_path / "none2.csv")
    (tmp_path / "s.json").write_text(json.dumps(FF.jsonable(st), ensure_ascii=False), encoding="utf-8")
    FF.cmd_card(SimpleNamespace())
    text = (tmp_path / "card.md").read_text(encoding="utf-8")
    assert secret not in text and "약사법 제1조" not in text
    assert "최종" in text


def test_sample_extract_validates(monkeypatch, tmp_path):
    sheet, out = tmp_path / "s.csv", tmp_path / "j.csv"
    monkeypatch.setattr(FF, "SAMPLE_SHEET", sheet)
    monkeypatch.setattr(FF, "SAMPLE_JUDGMENTS", out)
    import csv
    with sheet.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(FF.SAMPLE_COLS)
        w.writerow(["s000", "a", "원문", "문장", "O", "X", "메모 문장"])
        w.writerow(["s001", "a", "원문", "문장", "", "X", ""])
    with pytest.raises(SystemExit, match="O/X"):
        FF.cmd_sample_extract(SimpleNamespace())
    with sheet.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(FF.SAMPLE_COLS)
        w.writerow(["s000", "a", "원문", "문장", "o", "x", "메모 문장"])
    FF.cmd_sample_extract(SimpleNamespace())
    assert out.read_text(encoding="utf-8") == "sample_id,slot_ok,meaning_changed\ns000,O,X\n"
