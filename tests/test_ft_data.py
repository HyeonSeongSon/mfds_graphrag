"""어댑터 B 학습 데이터 D1 도구(scripts/ft_data.py) 테스트. Neo4j가 필요한 것은 떠 있을 때만 돈다."""

import os
import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))

import ft_data as D  # noqa: E402

SPEC = D.load_spec()
BY = D.intents_by_name(SPEC)
FEWSHOT = yaml.safe_load((ROOT / "configs" / "prompts" / "fewshot_examples.yaml").read_text(encoding="utf-8"))["examples"]


def fake_graph() -> D.Graph:
    law_name = {"001": "약사법", "002": "약사법 시행령", "003": "약사법 시행규칙", "009": "의료기기법 시행령"}
    return D.Graph(drv=None, law_name=law_name, law_kind={"001": "법률", "002": "대통령령", "003": "총리령", "009": "대통령령"},
                   law_names={k: {v} for k, v in law_name.items()},
                   ing={"ing:warfarin": {"name": "warfarin", "aliases": ["coumadin"], "base": None},
                        "ing:aspirin": {"name": "aspirin", "aliases": [], "base": None}})


def art(law="약사법", n=44, b=0, uid="art:001:44"):
    return {"type": "article", "uid": uid, "law": law, "number": n, "branch": b, "label": D.art_label(law, n, b)}


# ---------------------------------------------------------------- 조사


@pytest.mark.parametrize("label,ko,frame,want", [
    ("식품위생법 제21조", None, "{x}은 무엇", "식품위생법 제21조는 무엇"),
    ("약사법 제5조의3", None, "{x}이 인용", "약사법 제5조의3이 인용"),
    ("약사법 제5조의2", None, "{x}이 인용", "약사법 제5조의2가 인용"),
    ("와파린(warfarin)", "와파린", "{x}를 복용", "와파린(warfarin)을 복용"),
    ("영업정지", None, "{x}이 몇", "영업정지가 몇"),
    ("과징금", None, "{x}이 몇", "과징금이 몇"),
    ("총리령", None, "{x}으로 정한", "총리령으로 정한"),
    ("약사법 제7조", None, "{x}으로 정한", "약사법 제7조로 정한"),
    ("alendronate", "알렌드론산", "{x}을 복용", "alendronate를 복용"),    # 한글명을 먼저 보면 실패
    ("albendazole", "알벤다졸", "{x}를 복용", "albendazole을 복용"),
    ("agomelatine", "아고멜라틴", "{x}를 복용", "agomelatine을 복용"),
    ("abiraterone", "아비라테론", "{x}를 복용", "abiraterone을 복용"),
    ("avatrombopag", "아바트롬보팍", "{x}를 복용", "avatrombopag을 복용"),  # 어미 표 밖 → 사전 한글명 경로
    ("isosorbide dinitrate", None, "{x}과 함께", "isosorbide dinitrate와 함께"),
    ("이매티닙", None, "{x}이랑 같이", "이매티닙이랑 같이"),
    ("사과", None, "{x}이나 배", "사과나 배"),
])
def test_josa(label, ko, frame, want) -> None:
    assert D.render(frame, {"x": label}, {"x": D.final_of(label, ko)}) == want


def test_josa_order_is_ending_table_first() -> None:
    assert D.en_final("alendronate") == ""
    assert D.en_final("avatrombopag") is None
    assert D.final_of("avatrombopag", "아바트롬보팍") == "ㄱ"


def test_josa_unknown_raises_and_frames_skip() -> None:
    with pytest.raises(D.JosaError):
        D.render("{x}를 써도", {"x": "zzzq"}, {"x": None})
    assert D.render("{x} 성분", {"x": "zzzq"}, {"x": None}) == "zzzq 성분"


def test_frame_followers_are_handled_or_safe() -> None:
    frames = [D.frame_text(f) for it in SPEC["intents"] for f in it["frames"]] + SPEC["no_query"]["frames"]
    for fr in frames:
        for m in re.finditer(r"\{(\w+)\}", fr):
            rest = fr[m.end():]
            if not rest or D.hangul_final(rest[0]) is None:
                continue
            assert D.josa_after(rest) or rest.startswith(D.SAFE_AFTER), fr


def test_ingredient_intents_have_frame_without_bare_josa() -> None:
    for name in SPEC["ingredient_intents"]:
        it = BY[name]
        keys = [k for k, t in it["slots"].items() if t == "ingredient"]
        keys += ["a", "b"] if name == "t2_pair_contraindication" else []
        assert any(not any(D.has_bare_josa(D.frame_text(f), k) for k in keys) for f in it["frames"]), name


# ---------------------------------------------------------------- 한글명


def test_ko_names_korean_only_and_deterministic() -> None:
    ko = D.ko_names()
    assert all(re.search(r"[가-힣]", v) for v in ko.values())
    assert ko["ing:esomeprazole"] == sorted(["에소메프라졸", "에스오메프라졸"])[0]
    assert "ing:abacavir + lamivudine + dolutegravir" not in ko or re.search(r"[가-힣]", ko["ing:abacavir + lamivudine + dolutegravir"])


def test_ingredient_label_forms() -> None:
    assert D.ingredient_label("warfarin", "ing:warfarin", "en") == "warfarin"
    ko = D.ko_names().get("ing:warfarin")
    if ko:
        assert D.ingredient_label("warfarin", "ing:warfarin", "ko_en") == f"{ko}(warfarin)"
        assert D.ingredient_label("warfarin", "ing:warfarin", "ko") == ko
    assert D.ingredient_label("zzzq", "ing:zzzq", "ko") == "zzzq"


# ---------------------------------------------------------------- 틀 · few-shot


def test_fewshot_frames_included_verbatim() -> None:
    for ex in FEWSHOT:
        frames = BY[ex["intent"]]["frames"]
        hit = [f for f in frames if isinstance(f, dict) and f.get("fewshot") and f["text"] == ex["question_frame"]]
        assert len(hit) == 1, ex["intent"]
    m1 = [f for f in BY["m1_delegated_articles"]["frames"] if isinstance(f, dict) and f.get("fewshot")][0]
    assert m1["only"] == {"target_kind": "대통령령"}


def test_intents_cover_train_and_non_heldout_eval() -> None:
    sch = yaml.safe_load((ROOT / "schema" / "intents.yaml").read_text(encoding="utf-8"))
    held = set(sch["heldout_intents"])
    want = {i["name"] for i in sch["intents"] if i["name"] not in held}
    assert {it["name"] for it in SPEC["intents"]} == want
    assert len(SPEC["intents"]) == 25
    assert len(SPEC["no_query"]["sentences"]) == 105 and len(set(SPEC["no_query"]["sentences"])) == 105  # 1-e(12-09) 12개 교체
    assert len(SPEC["no_query"]["frames"]) == 10 and len(set(SPEC["no_query"]["topics"])) == 50


def test_noquery_topics_differ_from_refusal_topics() -> None:
    ref = yaml.safe_load((ROOT / "schema" / "eval_questions" / "refusal.yaml").read_text(encoding="utf-8"))["topics"]
    assert not set(ref) & set(SPEC["no_query"]["topics"])
    assert not any(t in s for t in ref for s in SPEC["no_query"]["sentences"])


def test_eval_strings_include_refusal_templates() -> None:
    s = D.eval_strings_recursive()
    assert "{topic}에 관한 법률 규정을 알려 주세요." in s
    assert "{law_name} 제{article_no}조를 위반하면 어떤 처분을 받나요?" in s


def test_frame_overlap_detects_eval_copy() -> None:
    from grouping import grams, jaccard
    ev = D.mask_slots("{ing_a_label}와 {ing_b_label}는 병용금기 성분인가요?")
    assert jaccard(grams(ev), grams(D.mask_slots("{ing_a}와 {ing_b}는 병용금기 성분인가요?"))) >= 0.8


# ---------------------------------------------------------------- Cypher 정적 검사


def test_all_cypher_pass_static_checks() -> None:
    for it in SPEC["intents"]:
        assert D.static_problems(it) == [], it["name"]


@pytest.mark.parametrize("cypher,code", [
    ("MATCH (a:Article {number: 1})\nRETURN DISTINCT a.uid AS uid\nLIMIT 200", "article_number_branch"),
    ("MATCH (a:Article {uid: 'art:1:1'})\nRETURN DISTINCT a.uid AS uid\nLIMIT 200", "param_or_uid"),
    ("MATCH (a:Article {number: $n, branch: 0})\nRETURN DISTINCT a.uid AS uid\nLIMIT 200", "param_or_uid"),
    ("MATCH (a:Article {number: 1, branch: 0})\nSET a.x = 1\nRETURN DISTINCT a.uid AS uid\nLIMIT 200", "write_clause"),
    ("MATCH (a:Article {number: 1, branch: 0})-[c:CITES]->(t)\nRETURN DISTINCT t.uid AS uid\nLIMIT 200", "historical_CITES"),
    ("MATCH (a:Article {number: 1, branch: 0})\nRETURN a.text", "return_list"),
])
def test_static_checks_catch_bad(cypher, code) -> None:
    it = {"name": "x", "kind": "list", "cypher": cypher, "anchors": []}
    assert code in D.static_problems(it)


def test_static_check_requires_paragraph_up() -> None:
    it = dict(BY["cases_referencing_article"])
    it["cypher"] = it["cypher"].replace("(x = t OR (t)-[:HAS_PARAGRAPH]->(x))", "x = t")
    assert "paragraph_up" in D.static_problems(it)
    it = dict(BY["articles_cited_by_article"])
    it["cypher"] = it["cypher"].replace("(s)-[:HAS_PARAGRAPH|HAS_ITEM*0..2]->(src)", "(s)")
    assert "paragraph_up" in D.static_problems(it)


def test_list_cypher_return_rule_and_count_query() -> None:
    for it in SPEC["intents"]:
        if it["kind"] == "list":
            q = D.count_query(it["cypher"])
            assert "LIMIT" not in q and re.search(r"RETURN count\(DISTINCT \w+\) AS n$", q), it["name"]


def test_fill_escapes_quotes() -> None:
    c = {"disposition": {"violation": "it's \\ ok"}}
    assert D.fill("violation_text: %disposition.violation%", c) == "violation_text: 'it\\'s \\\\ ok'"


# ---------------------------------------------------------------- guard


def sample(intent, slots, answer=None):
    return {"intent": intent, "slots": slots, "answer": answer or {}}


def test_guard_stops_on_taken_and_parent_and_heldout() -> None:
    taken = {"art:001:44", "art:001:9"}
    with pytest.raises(SystemExit):
        D.guard([sample("article_text", {"article": art()})], SPEC, taken)
    par = {"type": "paragraph", "uid": "par:001:9:1", "parent": "art:001:9", "law": "약사법", "number": 9, "branch": 0, "no": 1}
    with pytest.raises(SystemExit):
        D.guard([sample("paragraph_text", {"paragraph": par})], SPEC, taken)
    with pytest.raises(SystemExit):
        D.guard([sample("article_text", {"article": art(law="의료기기법 시행령", uid="art:009:3")})], SPEC, set())
    with pytest.raises(SystemExit):  # 정답 조문의 법령이 의료기기법 계열(판례 슬롯)
        D.guard([sample("m2_case_ref_delegated", {"case": {"type": "case", "uid": "case:1"}},
                        {"answer_laws": ["의료기기법 시행령"]})], SPEC, set())
    with pytest.raises(SystemExit):
        D.guard([sample("m4_citing_articles", {"article": art(uid="art:001:5")})], SPEC, set())


def test_guard_passes_m1_literal_target_kind() -> None:
    taken = {"대통령령", "총리령"}   # eval_slot_values()가 target_kind 값까지 모은다
    for k in ("대통령령", "총리령"):
        D.guard([sample("m1_delegated_articles", {"article": art(uid="art:001:1"),
                                                  "target_kind": {"type": "literal", "value": k}})], SPEC, taken)


def test_guard_resolves_alias_to_uid() -> None:
    g = fake_graph()
    with pytest.raises(SystemExit):
        D.guard([sample("ingredient_by_alias", {"alias": {"type": "literal", "value": "coumadin"}})], SPEC,
                {"ing:warfarin"}, g)
    D.guard([sample("ingredient_by_alias", {"alias": {"type": "literal", "value": "coumadin"}})], SPEC, {"ing:aspirin"}, g)
    assert D.slot_excluded({"alias": {"type": "literal", "value": "coumadin"}}, {"ing:warfarin"}, g) == "taken_alias"


def test_slot_excluded_skips_literal_target_kind() -> None:
    c = {"article": art(uid="art:001:1"), "target_kind": {"type": "literal", "value": "대통령령"}}
    assert D.slot_excluded(c, {"대통령령"}, fake_graph()) is None


def test_spec_excluded_ingredient_uids() -> None:
    bad = "ing:indium chloride(111in) + pentetreotide"
    assert bad in SPEC["exclude_ingredient_uids"]
    ing = lambda u: {"type": "ingredient", "uid": u, "name": u[4:]}  # noqa: E731
    assert D.spec_excluded({"ingredient": ing(bad)}, SPEC) == "spec_excluded"
    assert D.spec_excluded({"ingredient": ing("ing:indium chloride(111in)")}, SPEC) is None
    assert D.spec_excluded({"ingredient": ing(bad)}, {}) is None
    # 단일 성분은 올바른 한글명(111In)이 골라진다
    assert D.ko_names().get("ing:indium chloride(111in)") == "염화인듐(111In)"


# ---------------------------------------------------------------- 슬롯 보존 검사


@pytest.fixture()
def chk():
    return D.SlotCheck(fake_graph())


def test_slot_check_article_boundaries(chk) -> None:
    s = {"article": art()}
    assert chk.check("article_text", s, {}, "약사법 제44조 내용 알려줘") == []
    assert chk.check("article_text", s, {}, "약사법 44조 내용 알려줘") == []
    assert "slot_article_no" in chk.check("article_text", s, {}, "약사법 제44조의2 내용 알려줘")
    assert "slot_article_no" in chk.check("article_text", s, {}, "약사법 제144조 내용 알려줘")
    assert "slot_article_law" in chk.check("article_text", s, {}, "약사법 시행령 제44조 내용 알려줘")
    s2 = {"article": art(n=44, b=2, uid="art:001:44-2")}
    assert chk.check("article_text", s2, {}, "약사법 제44조의2 내용") == []
    assert "slot_article_no" in chk.check("article_text", s2, {}, "약사법 제44조의21 내용")


def test_slot_check_paragraph_boundary(chk) -> None:
    p = {"paragraph": {"type": "paragraph", "uid": "par:001:44:1", "parent": "art:001:44", "law": "약사법",
                       "number": 44, "branch": 0, "no": 1}}
    assert chk.check("paragraph_text", p, {}, "약사법 제44조 제1항 내용") == []
    assert "slot_paragraph_no" in chk.check("paragraph_text", p, {}, "약사법 제44조 제11항 내용")


def test_slot_check_target_kind(chk) -> None:
    s = {"article": art(), "target_kind": {"type": "literal", "value": "대통령령"}}
    assert chk.check("m1_delegated_articles", s, {}, "약사법 제44조가 시행령에 맡긴 조문") == []
    assert "slot_target_kind" in chk.check("m1_delegated_articles", s, {}, "약사법 제44조가 시행규칙에 맡긴 조문")
    assert "slot_target_kind" in chk.check("m1_delegated_articles", s, {}, "약사법 제44조의 위임 조문")


def test_slot_check_law_slot_and_delegated_count_both_kinds(chk) -> None:
    law = {"law": {"type": "law", "uid": "law:001", "name": "약사법"}}
    assert chk.check("law_decree_and_rule", law, {}, "약사법 시행령이랑 시행규칙 알려줘") == []
    s = {"article": art()}   # t6_delegated_count: 슬롯은 조문 하나, 하위 법령 표기는 보지 않는다
    assert chk.check("t6_delegated_count", s, {}, "약사법 제44조가 맡긴 시행령이랑 시행규칙 조문 몇 개야") == []


def test_slot_check_ingredient_ood(chk) -> None:
    s = {"ingredient": {"type": "ingredient", "uid": "ing:warfarin", "name": "warfarin"}}
    assert chk.check("dur_rules_of_ingredient", s, {}, "Warfarin DUR 규칙") == []
    assert chk.check("dur_rules_of_ingredient", s, {}, "coumadin DUR 규칙") == []
    assert "slot_ingredient_ood" in chk.check("dur_rules_of_ingredient", s, {}, "와르파린 DUR 규칙")


def test_form_of() -> None:
    assert D.form_of("와파린(warfarin)이랑 같이", "warfarin", "와파린") == "ko_en"
    assert D.form_of("와파린이랑 같이", "warfarin", "와파린") == "ko"
    assert D.form_of("warfarin이랑 같이", "warfarin", "와파린") == "en"


# ---------------------------------------------------------------- 규모 · split


def combos(n):
    return [{"article": art(uid=f"art:001:{i}", n=i)} for i in range(1, n + 1)]


def test_originals_min_40_combos_times_frames() -> None:
    it = BY["dispositions_by_article_list"]           # 틀 2개
    got = D.originals_for_intent(it, combos(28), "paraphrase")
    assert len(got) == 40 and len({(D.combo_key(c), f % 2) for c, f in got}) == 40
    assert len(D.originals_for_intent(it, combos(10), "paraphrase")) == 20
    assert len(D.originals_for_intent(BY["article_text"], combos(100), "paraphrase")) == 40
    assert len(D.originals_for_intent(it, combos(5), "template")) == 10


def test_split_by_combo() -> None:
    small = D.split_combos("x", combos(9), 1)
    assert set(small.values()) == {"train"}
    big = D.split_combos("x", combos(100), 1)
    assert list(big.values()).count("val") == 10
    assert big == D.split_combos("x", list(reversed(combos(100))), 1)


# ---------------------------------------------------------------- Neo4j


@pytest.fixture(scope="module")
def graph():
    neo4j = pytest.importorskip("neo4j")
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    try:
        drv = neo4j.GraphDatabase.driver(os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]))
        drv.verify_connectivity()
        drv.close()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Neo4j 없음: {e}")
    g = D.load_graph()
    yield g
    g.drv.close()


def test_m2_disposition_candidates_clean(graph) -> None:
    from grouping import has_article_ref
    from mfds.disposition import has_mask
    taken = D.F.eval_slot_values()
    c = D.m2_disposition_candidates(graph, taken)
    assert c and not any(has_article_ref(x["disposition"]["violation"]) or has_mask(x["disposition"]["violation"])
                         or "\n" in x["disposition"]["violation"] for x in c)
    assert not any(x["disposition"]["uid"] in taken for x in c)


def test_t6_by_article_includes_paragraph_linked(graph) -> None:
    raw = D.raw_candidates(graph, "t6_dispositions_by_article", set(), set())
    direct = graph.q("MATCH (:Disposition {source:'food'})-[:BASED_ON]->(a:Article) RETURN count(DISTINCT a) AS n")[0]["n"]
    assert len(raw) > direct


def test_m1_candidates_have_both_kinds(graph) -> None:
    raw = D.raw_candidates(graph, "m1_delegated_articles", set(), set())
    assert {c["target_kind"]["value"] for c in raw} == {"대통령령", "총리령"}


def test_row_count_over_200_excluded(graph) -> None:
    it = BY["dispositions_by_article_list"]
    big = graph.q("""MATCH (l:Law)-[:HAS_ARTICLE]->(a:Article) MATCH (d:Disposition)-[:BASED_ON]->(x)
                     WHERE x = a OR (a)-[:HAS_PARAGRAPH]->(x)
                     WITH l, a, count(DISTINCT d) AS n WHERE n > 200
                     RETURN l.name AS law, a.number AS number, a.branch AS branch, a.uid AS uid LIMIT 1""")[0]
    r = D.check_answer(graph, it, {"article": D.art_slot(big)})
    assert not r["ok"] and r["reason"] == "rows_over_200" and r["n"] > 200


def test_t2_negative_and_anchor(graph) -> None:
    it = BY["t2_pair_contraindication"]
    neg = D.t2_negatives(graph, set(), 1, __import__("random").Random(1))[0]
    r = D.check_answer(graph, it, neg)
    assert r["ok"] and r["verdict"] == "해당없음" and r["n"] == 0
    a = graph.q("MATCH (l:Law)-[:HAS_ARTICLE]->(a:Article {branch: 0}) WHERE a.number > 3 "
                "RETURN l.name AS law, a.number AS number, a.branch AS branch, a.uid AS uid LIMIT 1")[0]
    c = {"article": D.art_slot(a)}
    assert D.check_anchors(graph, BY["article_text"], c) is None
    wrong = {"article": {**c["article"], "number": c["article"]["number"] - 1}}
    assert D.check_anchors(graph, BY["article_text"], wrong) is not None


def test_t6_delegated_count_matches_template_both_kinds(graph) -> None:
    a = graph.q("""MATCH (l:Law {kind:'법률'})-[:HAS_ARTICLE]->(a:Article)-[:DELEGATES_TO]->(t1:Article)<-[:HAS_ARTICLE]-(:Law {kind:'대통령령'})
                   MATCH (a)-[:DELEGATES_TO]->(t2:Article)<-[:HAS_ARTICLE]-(:Law {kind:'총리령'})
                   WHERE NOT l.name STARTS WITH '의료기기법'
                   RETURN DISTINCT l.name AS law, a.number AS number, a.branch AS branch, a.uid AS uid LIMIT 1""")[0]
    r = D.check_answer(graph, BY["t6_delegated_count"], {"article": D.art_slot(a)})
    assert r["ok"] and r["n"] >= 2


# ---------------------------------------------------------------- 교사 호출 · 시험 판정 · 바꿔 쓰기(API · Neo4j 없음)

import csv  # noqa: E402
import http.client  # noqa: E402
import json  # noqa: E402
import threading  # noqa: E402
import urllib.request  # noqa: E402
from types import SimpleNamespace  # noqa: E402

PROMPT = ROOT / "configs" / "prompts" / "ft_paraphrase.md"
HELDOUT = yaml.safe_load((ROOT / "schema" / "intents.yaml").read_text(encoding="utf-8"))["heldout_intents"][0]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("테스트에서 네트워크 호출 금지")
    monkeypatch.setattr(urllib.request, "urlopen", blocked)


@pytest.fixture()
def tenv(monkeypatch, tmp_path):
    """파일 경로를 tmp_path로, 그래프는 가짜로, 제외 값은 비움."""
    out = tmp_path / "ft"
    paths = {"OUT": out, "TRIAL_ATTEMPTS": out / "trial_attempts.jsonl", "PARA_ATTEMPTS": out / "paraphrase_attempts.jsonl",
             "TRIAL_SHEET": out / "trial_sheet.csv", "JUDGMENTS": tmp_path / "ft_trial_judgments.csv"}
    for k, v in paths.items():
        monkeypatch.setattr(D, k, v)
    g = fake_graph()
    g.drv = SimpleNamespace(close=lambda: None)
    monkeypatch.setattr(D, "load_graph", lambda: g)
    monkeypatch.setattr(D.F, "eval_slot_values", lambda: set())
    return SimpleNamespace(out=out, g=g, **{k.lower(): v for k, v in paths.items() if k != "OUT"})


def brow(i, intent="article_text", slots=None, forms=None, q=None, trial=False):
    return {"id": f"{intent}:{i:02d}", "intent": intent, "question": q or f"[{i:02d}] 약사법 제{i}조 내용 알려줘",
            "slots": {"article": art(n=i, uid=f"art:001:{i}")} if slots is None else slots, "forms": forms or {},
            "trial": trial, "answer": {}}


def resp(qs=None, fr="stop", content=None, usage=None):
    c = content if content is not None else json.dumps({"questions": qs if qs is not None else []}, ensure_ascii=False)
    return {"choices": [{"finish_reason": fr, "message": {"content": c}}], "model": "m",
            "usage": usage or {"prompt_tokens": 100, "completion_tokens": 50,
                               "completion_tokens_details": {"reasoning_tokens": 0}}}


FIVE = [f"바꿔 쓴 질문 {k}" for k in range(5)]


def idx(body) -> int:
    return int(re.search(r"\[(\d\d)\]", body["messages"][1]["content"]).group(1))


def lines(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_parse_questions_codes() -> None:
    assert D.parse_questions(resp(FIVE), 5)[:2] == (FIVE, None)
    assert D.parse_questions(resp(FIVE + ["여섯째"]), 5)[0] == FIVE
    assert D.parse_questions(resp(FIVE[:3]), 5)[:2] == (FIVE[:3], "short")
    assert D.parse_questions(resp(["  공백   정리 ", "", 3, *FIVE[:4]]), 5)[0][0] == "공백 정리"
    assert D.parse_questions(resp(content="{깨진"), 5)[:2] == ([], "broken")
    assert D.parse_questions(resp(content=json.dumps({"questions": "문장 하나"})), 5)[:2] == ([], "broken")
    assert D.parse_questions(resp(fr="length"), 5)[1] == "truncated"
    for fr in ("insufficient_system_resource", "aborted", "weird", None):
        qs, problem, _ = D.parse_questions(resp(FIVE, fr=fr), 5)
        assert qs == [] and D.is_halt(problem)
    assert D.is_halt(D.parse_questions({}, 5)[1])                    # 빈 본문 → finish_reason 없음 → 멈춤
    qs, problem, _ = D.parse_questions(resp(FIVE, fr="content_filter"), 5)
    assert qs == [] and problem == "content_filter" and not D.is_halt(problem)


def test_generate_retries(monkeypatch) -> None:
    cfg = D.teacher_cfg()
    monkeypatch.setattr("time.sleep", lambda s: None)
    for seq, want_calls, want_st in (([429, 200], 2, 200), ([400], 1, 400), ([503] * 9, 4, 503), ([0, 0, 200], 3, 200)):
        calls = []

        def fake(url, body, seq=seq, calls=calls):
            calls.append(1)
            return seq[len(calls) - 1], {}
        monkeypatch.setattr(D, "http_post", fake)
        assert D.generate({}, cfg)[0] == want_st and len(calls) == want_calls


class _Resp:
    def __init__(self, body, exc=None):
        self.status, self.body, self.exc = 200, body, exc

    def read(self):
        if self.exc:
            raise self.exc
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_http_post_bad_body_is_status_0(monkeypatch) -> None:
    monkeypatch.setattr(D, "api_key", lambda: "test-key")
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: _Resp(b"<html>not json"))
    assert D.http_post("http://x", {})[0] == 0
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: _Resp(b"", http.client.IncompleteRead(b"")))
    assert D.http_post("http://x", {})[0] == 0
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: _Resp(b""))
    assert D.http_post("http://x", {}) == (200, {})                    # 빈 본문은 200 · {} → run_calls에서 멈춤
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: _Resp(json.dumps(resp(FIVE)).encode()))
    assert D.http_post("http://x", {})[0] == 200


def test_config_sha_scope() -> None:
    import copy
    cfg = D.teacher_cfg()
    c2 = copy.deepcopy(cfg)
    c2["price_per_mtok"]["output"] = 9.9
    c2["retry"]["backoff_s"] = [1]
    assert D.config_sha(c2) == D.config_sha(cfg)
    c3 = copy.deepcopy(cfg)
    c3["request"]["max_tokens"] += 1
    c4 = copy.deepcopy(cfg)
    c4["model"] = "other"
    assert len({D.config_sha(cfg), D.config_sha(c3), D.config_sha(c4)}) == 3


def test_cost() -> None:
    cfg = {"price_per_mtok": {"input": 0.15, "cached_input": 0.003, "output": 0.6}}
    u = {"prompt_tokens": 1_000_000, "prompt_cache_hit_tokens": 400_000, "completion_tokens": 1_000_000}
    assert D.cost(u, cfg) == pytest.approx(0.6 * 0.15 + 0.4 * 0.003 + 0.6)


def test_keep_lines() -> None:
    g = fake_graph()
    g.law_names["001"] = {"약사법", "약법"}
    para = {"type": "paragraph", "uid": "p:001:44:2", "law": "약사법", "number": 44, "branch": 0, "no": 2,
            "parent": "art:001:44", "label": "약사법 제44조 제2항"}
    tk = {"type": "literal", "value": "대통령령", "alt": "시행령", "label": "대통령령"}
    case = {"type": "case", "uid": "c", "court": "대법원", "case_no": "2010두1234", "label": "x"}
    disp = {"type": "disposition", "uid": "d", "violation": "표시기준 위반", "label": "x"}
    law = {"type": "law", "uid": "law:001", "name": "약사법", "label": "약사법"}
    row = {"slots": {"article": art(n=5, b=3), "paragraph": para, "target_kind": tk, "case": case, "disposition": disp,
                     "law": law}, "forms": {}}
    out = D.keep_lines(row, g)
    assert out[0].startswith("약사법 제5조의3") and "약법" in out[0]
    assert out[1].startswith("약사법 제44조 제2항")
    assert out[2].startswith("대통령령 또는 시행령")
    assert out[3] == "대법원 2010두1234" and out[4].startswith("'표시기준 위반'") and "약칭 약법" in out[5]
    ing = {"ingredient": {"type": "ingredient", "uid": "ing:warfarin", "name": "warfarin"}}
    for form, want in (("en", "warfarin"), ("ko_en", "와파린(warfarin)"), ("ko", "와파린")):
        assert D.keep_lines({"slots": ing, "forms": {"ingredient": form}})[0].split(" (")[0] == want
    assert D.keep_lines({"slots": {}, "forms": {}}) == ["(없음)"]


def test_request_body_renders_real_prompt() -> None:
    cfg = D.teacher_cfg()
    body = D.request_body(brow(3), SPEC, cfg, PROMPT)
    user = body["messages"][1]["content"]
    assert "[03] 약사법 제3조 내용 알려줘" in user and BY["article_text"]["teacher_note"] in user
    assert "- 약사법 제3조" in user and f"정확히 {cfg['per_original']}개" in user and '{"questions"' in user
    assert not re.search(r"\{(question|note|keep|n)\}", user)
    for k in ("model",):
        assert body[k] == cfg[k]
    for k, v in cfg["request"].items():
        assert body[k] == v


def test_length_bad() -> None:
    assert not D.length_bad("나" * 58, "가" * 18) and D.length_bad("나" * 59, "가" * 18)     # +40 규칙
    assert not D.length_bad("나" * 200, "가" * 100) and D.length_bad("나" * 201, "가" * 100)  # 2배 규칙
    assert D.length_bad("나" * 33, "가" * 100) and not D.length_bad("나" * 34, "가" * 100)    # 1/3 미만
    assert D.length_bad("나" * 5, "가" * 18)


def test_sentence_codes() -> None:
    chk = D.SlotCheck(fake_graph())
    row = {"intent": "dur_rules_of_ingredient", "question": "와파린(warfarin)의 DUR 규칙을 모두 알려 주세요.",
           "slots": {"ingredient": {"type": "ingredient", "uid": "ing:warfarin", "name": "warfarin"}},
           "forms": {"ingredient": "ko_en"}}
    assert D.sentence_codes(chk, row, "와파린(warfarin) DUR 규칙 전부 보여줘") == {"slot": [], "other": []}
    c = D.sentence_codes(chk, row, "와파린 DUR 규칙 전부 보여줘")
    assert c["slot"] == [] and c["other"] == ["form_ko_en"]
    assert "slot_ingredient_ood" in D.sentence_codes(chk, row, "이 약 DUR 규칙 전부 보여줘")["slot"]
    assert "same" in D.sentence_codes(chk, row, row["question"])["other"]
    assert "mask" in D.sentence_codes(chk, row, "와파린(warfarin) <업소명> DUR 규칙 전부 보여줘")["other"]
    nq = {"intent": "no_query", "question": "오늘 서울 날씨 어때?", "slots": {}, "forms": {}}
    assert D.sentence_codes(chk, nq, "서울 날씨 알려줘")["slot"] == []


def _j(a, b, row, g=None):
    from grouping import jaccard
    return jaccard(D.masked_grams(a, row, g), D.masked_grams(b, row, g))


def test_masked_grams_follow_slot_check_forms() -> None:
    g = fake_graph()
    g.law_names["001"] = {"약사법", "약법"}
    row = {"slots": {"article": art()}, "forms": {}}
    base = "약사법 제44조 내용 알려줘"
    for x in ("약사법 제44조 내용 알려 줘요", "약사법 44조 내용 알려줘", "약사법의 제44조 내용 알려줘", "약법 제44조 내용 알려줘"):
        assert _j(base, x, row, g) >= 0.8, x
    assert "44" not in D.mask_sentence("약사법에서의 제 44 조 내용", row, g)
    br = {"slots": {"article": art(n=5, b=3)}, "forms": {}}
    assert _j("약사법 제5조의3 내용 알려줘", "약사법 5조의 3 내용 알려줘", br) >= 0.8
    assert "5조의3" not in D.mask_sentence("약사법 제5조의3 내용", br) and "5" not in D.mask_sentence("약사법 제5조의3 내용", br)
    para = {"slots": {"paragraph": {"type": "paragraph", "uid": "p", "law": "약사법", "number": 44, "branch": 0, "no": 1,
                                    "parent": "art:001:44", "label": "x"}}, "forms": {}}
    assert _j("약사법 제44조 제1항 내용 알려줘", "약사법 44조 1항 내용 알려줘", para) >= 0.8
    case = {"slots": {"case": {"type": "case", "uid": "c", "court": "대법원", "case_no": "2010두1234", "label": "x"}},
            "forms": {}}
    assert _j("대법원 2010두1234 판결이 참조한 조문의 시행령 조문은?",
              "대법원의 2010두1234 판결이 참조한 조문의 시행령 조문은?", case) >= 0.8
    m1 = {"slots": {"article": art(), "target_kind": {"type": "literal", "value": "대통령령", "alt": "시행령", "label": "x"}},
          "forms": {}}
    m = D.mask_sentence("약사법 제44조가 시행령에 위임한 조문과 대통령령 조문", m1)
    assert "시행령" not in m and "대통령령" not in m
    ing = {"slots": {"ingredient": {"type": "ingredient", "uid": "ing:warfarin", "name": "warfarin"}},
           "forms": {"ingredient": "ko_en"}}
    for s in ("와파린 DUR 규칙", "Warfarin DUR 규칙", "와파린(warfarin) DUR 규칙", "coumadin DUR 규칙"):
        assert D.mask_sentence(s, ing, fake_graph()) == "<S> DUR 규칙", s


# run_calls: 원문 [NN] 번호로 응답을 고른다(스레드 시작 순서에 기대지 않음)


def run(tenv, rows, gen, workers=1, accept=(), calls=None):
    """가짜 generate로 run_calls를 돌리고 호출한 원문 번호를 돌려준다(멈춰도 calls에 남음)."""
    calls = [] if calls is None else calls

    def fake(body, cfg):
        i = idx(body)
        calls.append(i)
        return gen(i)
    D.generate, orig = fake, D.generate
    try:
        D.run_calls(rows, tenv.trial_attempts, PROMPT, workers=workers, accept=accept)
    finally:
        D.generate = orig
    return calls


def _boom(i):
    raise RuntimeError("x")


@pytest.mark.parametrize("first", [
    lambda i: (200, resp(fr="length")),
    lambda i: (400, {"error": {"message": "Invalid request"}}),
    lambda i: (402, {"error": {"message": "Insufficient Balance"}}),
    _boom,
    lambda i: (200, resp(FIVE, fr="insufficient_system_resource")),
    lambda i: (200, {}),
])
def test_run_calls_stops_without_new_submissions(tenv, first) -> None:
    calls = []
    with pytest.raises(SystemExit):
        run(tenv, [brow(i) for i in range(10)], lambda i: first(i) if i == 0 else (200, resp(FIVE)), calls=calls)
    assert calls == [0]                                         # 남은 9개를 제출하지 않음
    assert lines(tenv.trial_attempts) == []


def test_run_calls_two_workers_deterministic(tenv, monkeypatch) -> None:
    ev = threading.Event()
    orig = D.parse_questions

    def wrapped(js, n):
        out = orig(js, n)
        if out[1] == "truncated":
            ev.set()
        return out
    monkeypatch.setattr(D, "parse_questions", wrapped)

    def gen(i):
        if i == 0:
            return 200, resp(fr="length")
        assert ev.wait(5)
        return 200, resp(FIVE)
    with pytest.raises(SystemExit):
        run(tenv, [brow(i) for i in range(10)], gen, workers=2)
    got = lines(tenv.trial_attempts)
    assert [r["id"] for r in got] == ["article_text:01"]


def test_run_calls_records_filtered_and_tokens(tenv, capsys) -> None:
    def gen(i):
        if i == 1:
            return 200, resp(fr="content_filter")
        if i == 2:
            return 400, {"error": {"message": "Content Exists Risk"}}
        return 200, resp(FIVE[:3] if i == 3 else FIVE)
    calls = run(tenv, [brow(i) for i in range(4)], gen)
    assert sorted(calls) == [0, 1, 2, 3]
    got = {r["id"]: r for r in lines(tenv.trial_attempts)}
    assert got["article_text:01"]["questions"] == [] and got["article_text:01"]["problem"] == "content_filter"
    assert got["article_text:02"]["problem"] == "content_risk_400" and got["article_text:02"]["status"] == 200
    assert got["article_text:03"]["problem"] == "short"
    assert all(r["input_sha"] and r["config_sha"] and r["prompt_sha"] for r in got.values())
    # 멈춘 length 응답의 토큰도 합계에 들어가고, _halted에 문장 없이 남는다
    capsys.readouterr()
    with pytest.raises(SystemExit):
        run(tenv, [brow(i) for i in range(4, 6)],
            lambda i: (200, resp(fr="length", usage={"prompt_tokens": 100, "completion_tokens": 2048})) if i == 5
            else (200, resp(FIVE)))
    out = capsys.readouterr().out
    assert "입력 200" in out and "출력 2098" in out
    halted = lines(D.halted_path(tenv.trial_attempts))
    assert [h["id"] for h in halted] == ["article_text:05"] and "questions" not in halted[0]


def test_run_calls_resume_checks_settings_and_input(tenv, monkeypatch, capsys) -> None:
    rows = [brow(i) for i in range(4)]
    with pytest.raises(SystemExit):   # 0 정상 → 1 잘림에서 멈춤
        run(tenv, rows, lambda i: (200, resp(fr="length")) if i == 1 else (200, resp(FIVE)))
    assert run(tenv, rows, lambda i: (200, resp(FIVE))) == [1, 2, 3]   # 받지 못한 원문만
    assert run(tenv, rows, lambda i: (200, resp(FIVE))) == []
    old = D.config_sha(D.teacher_cfg())
    cfg = D.teacher_cfg()
    cfg["request"]["max_tokens"] = 4096
    monkeypatch.setattr(D, "teacher_cfg", lambda: cfg)
    more = rows + [brow(4)]
    capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        run(tenv, more, lambda i: (200, resp(FIVE)))
    assert old[:12] in str(e.value)
    assert run(tenv, more, lambda i: (200, resp(FIVE)), accept=(old[:12],)) == [4]   # 앞 12자리로 받아 줌
    with pytest.raises(SystemExit):
        D.check_accept(["abc"])                                                    # 11자리 이하 거부
    changed = [dict(rows[0], question="[00] 약사법 제0조 본문을 알려줘")] + rows[1:]
    with pytest.raises(SystemExit) as e:                                           # 원문이 바뀌면 --accept-sha로도 못 넘김
        run(tenv, changed, lambda i: (200, resp(FIVE)), accept=(old[:12], D.config_sha(cfg)[:12]))
    assert "원문 입력" in str(e.value)
    calls = []
    with pytest.raises(SystemExit):                                                # held-out 의도 → 호출 0회
        run(tenv, rows + [brow(9, intent=HELDOUT)], lambda i: (200, resp(FIVE)), accept=(old[:12],), calls=calls)
    assert calls == []


# trial-report · trial-extract

TRIAL_VARIANTS = ["약사법 제{i}조 내용을 알려 주세요", "약사법 제{i}조에는 뭐라고 적혀 있나요", "약사법의 {i}조는 어떤 규정이야",
                  "궁금한데 약사법 제{i}조 전문 좀 보여줄래", "약사법 {i}조 조문 원문이 필요합니다"]
NQ_VARIANTS = ["서울 날씨 알려줘", "내일 비 와요?", "주말에 놀러 가기 좋은 곳 추천해줘", "환율 지금 얼마야", "축구 경기 결과 궁금해"]


def trial_setup(tenv):
    rows = [brow(i, trial=True) for i in range(1, 25)]
    rows.append({"id": "no_query:00", "intent": "no_query", "question": "오늘 서울 날씨 어때?", "slots": {}, "forms": {},
                 "trial": True, "answer": {}})
    D.write_jsonl(tenv.out / "base_paraphrase.jsonl", rows)
    recs = []
    for r in rows:
        if r["intent"] == "no_query":
            qs, problem = NQ_VARIANTS, None
        else:
            i = int(r["id"][-2:])
            qs, problem = [v.format(i=i) for v in TRIAL_VARIANTS], None
            if i == 1:
                qs, problem = [], "broken"
            elif i == 2:
                qs, problem = qs[:3], "short"
            elif i == 3:
                qs, problem = [], "content_filter"
            elif i == 4:
                qs = ["그 조문 내용을 알려 주세요"] + qs[1:]                       # 슬롯 실패 1문장
            elif i == 5:
                qs = [qs[0]] * 5                                                # 다양성 중복 5문장
        recs.append({"id": r["id"], "intent": r["intent"], "status": 200, "questions": qs, "problem": problem,
                     "input_sha": D.input_sha(r, SPEC, tenv.g), "config_sha": "c", "prompt_sha": "p"})
    D.append_jsonl(tenv.trial_attempts, recs)
    return rows, recs


def test_trial_report_counts_and_sheet(tenv, capsys) -> None:
    trial_setup(tenv)
    D.cmd_trial_report(None)
    out = capsys.readouterr().out
    assert "슬롯 보존 탈락 13/120" in out                       # 깨짐 5 + 부족 2 + 검열 5 + 슬롯 1
    assert "{'broken': 1, 'content_filter': 1, 'short': 1}" in out
    assert "다양성(근접 중복) 5/113" in out
    with tenv.trial_sheet.open(encoding="utf-8-sig") as f:
        sheet = list(csv.reader(f))
    assert len(sheet) == 51
    tenv.trial_sheet.write_text(tenv.trial_sheet.read_text(encoding="utf-8-sig") + "표시", encoding="utf-8-sig")
    D.cmd_trial_report(None)                                    # 두 번째 실행은 시트를 덮어쓰지 않는다
    assert tenv.trial_sheet.read_text(encoding="utf-8-sig").endswith("표시")


def test_trial_report_stops_on_missing_or_stale(tenv) -> None:
    rows, recs = trial_setup(tenv)
    tenv.trial_attempts.unlink()
    D.append_jsonl(tenv.trial_attempts, recs[1:])
    with pytest.raises(SystemExit):
        D.cmd_trial_report(None)
    tenv.trial_attempts.unlink()
    D.append_jsonl(tenv.trial_attempts, recs)
    rows[0]["question"] = "[01] 약사법 제1조 본문을 보여줘"
    D.write_jsonl(tenv.out / "base_paraphrase.jsonl", rows)
    with pytest.raises(SystemExit):
        D.cmd_trial_report(None)


def test_trial_extract(tenv, capsys) -> None:
    tenv.out.mkdir(parents=True)
    with tenv.trial_sheet.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sheet_id", "의도", "원문", "바꿔 쓴 문장", "판정(자연/어색)"])
        for i in range(50):
            w.writerow([f"t{i:02d}", "article_text", "원문 문장", f"바꿔 쓴 문장 {i}", "어색" if i < 11 else "자연"])
    D.cmd_trial_extract(None)
    assert "11/50 = 22.0%" in capsys.readouterr().out
    text = tenv.judgments.read_text(encoding="utf-8")
    assert text.splitlines()[0] == "sheet_id,판정" and len(text.splitlines()) == 51 and "문장" not in text
    rows = list(csv.reader(tenv.trial_sheet.open(encoding="utf-8-sig")))
    rows[5][4] = ""
    with tenv.trial_sheet.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)
    with pytest.raises(SystemExit):
        D.cmd_trial_extract(None)


# paraphrase: 시험분 재사용 · --group


def para_setup(tenv, trial_cfg_sha=None, heldout=False):
    ing = lambda i, uid, name, trial: brow(i, "dur_rules_of_ingredient",  # noqa: E731
                                           {"ingredient": {"type": "ingredient", "uid": uid, "name": name}},
                                           {"ingredient": "en"}, q=f"[{i:02d}] {name} DUR 규칙", trial=trial)
    rows = [ing(1, "ing:warfarin", "warfarin", True), brow(2, trial=True), ing(3, "ing:aspirin", "aspirin", False),
            brow(4)]
    if heldout:
        rows.append(brow(5, intent=HELDOUT, trial=True))
    D.write_jsonl(tenv.out / "base_paraphrase.jsonl", rows)
    csha = trial_cfg_sha or D.config_sha(D.teacher_cfg())
    D.append_jsonl(tenv.trial_attempts, [{"id": r["id"], "intent": r["intent"], "status": 200, "questions": FIVE,
                                          "problem": None,
                                          "input_sha": D.input_sha(r, SPEC, tenv.g) if r["intent"] in BY else "x",
                                          "config_sha": csha, "prompt_sha": "f" * 64}
                                         for r in rows if r["trial"]])
    return rows


def para(monkeypatch, group, prompt=None):
    seen = {}

    def fake(rows, attempts, prompt, workers, group="all", accept=(), g=None):
        seen.update(ids=[r["id"] for r in rows], prompt=prompt, group=group, g=g)
    monkeypatch.setattr(D, "run_calls", fake)
    D.cmd_paraphrase(SimpleNamespace(group=group, prompt=prompt, workers=2, accept_sha=[]))
    return seen


def test_paraphrase_reuses_trial_by_group(tenv, monkeypatch) -> None:
    para_setup(tenv)
    seen = para(monkeypatch, "ingredient", "configs/prompts/ft_paraphrase_ing.md")
    assert seen["ids"] == ["dur_rules_of_ingredient:03"] and seen["prompt"] == ROOT / "configs/prompts/ft_paraphrase_ing.md"
    got = lines(tenv.para_attempts)
    assert [(r["id"], r["reused_from_trial"]) for r in got] == [("dur_rules_of_ingredient:01", True)]
    assert para(monkeypatch, "other")["ids"] == ["article_text:04"]
    para(monkeypatch, "other")                                  # 다시 돌려도 옮긴 기록이 겹치지 않는다
    assert sorted(r["id"] for r in lines(tenv.para_attempts)) == ["article_text:02", "dur_rules_of_ingredient:01"]


def test_paraphrase_checks_trial_config_and_guard(tenv, monkeypatch) -> None:
    para_setup(tenv, trial_cfg_sha="0" * 64)
    with pytest.raises(SystemExit):                             # 시험 기록의 설정 해시가 다름(지시문 해시는 보지 않음)
        para(monkeypatch, "all")
    assert not tenv.para_attempts.exists()
    tenv.trial_attempts.unlink()
    para_setup(tenv, heldout=True)
    with pytest.raises(SystemExit):                             # held-out 시험 원문 → 옮겨 쓰기 전에 guard에서 멈춤
        para(monkeypatch, "all")
    assert not tenv.para_attempts.exists()
    tenv.trial_attempts.unlink()
    para_setup(tenv)
    recs = lines(tenv.trial_attempts)
    tenv.trial_attempts.unlink()
    D.append_jsonl(tenv.trial_attempts, recs[1:])              # 시험 출력이 없는 시험 원문
    with pytest.raises(SystemExit):
        para(monkeypatch, "all")


# 생각 끄기 확인(reasoning_field 모드 · format-check · run_calls 멈춤)


def usage(rt="0", prompt=100, out=50):
    u = {"prompt_tokens": prompt, "completion_tokens": out}
    if rt != "none":
        u["completion_tokens_details"] = {"reasoning_tokens": int(rt)}
    return u


def test_reasoning_mode_requires_explicit_key() -> None:
    # paraphrase.yaml에 직접 적힌 값. 12-10 형식 확인 "판단 필요" 뒤 사용자 판단으로 absent_ok(AMENDMENTS 24 항목 5)
    assert D.reasoning_mode(D.teacher_cfg()) == "absent_ok"
    for bad in ({}, {"reasoning_field": "maybe"}, {"reasoning_field": None}):
        with pytest.raises(SystemExit):
            D.reasoning_mode(bad)
    assert D.reasoning_mode({"reasoning_field": "absent_ok"}) == "absent_ok"


def test_reasoning_info_and_problem() -> None:
    r = resp(FIVE, usage=usage("0"))
    assert D.reasoning_info(r) == {"reasoning_tokens": 0, "reasoning_chars": 0}
    assert D.reasoning_problem(D.reasoning_info(r), "required") is None
    r["choices"][0]["message"]["reasoning_content"] = "생각 내용"
    assert D.reasoning_problem(D.reasoning_info(r), "absent_ok") == "reasoning_on"
    assert D.reasoning_problem(D.reasoning_info(resp(FIVE, usage=usage("12"))), "required") == "reasoning_on"
    none = D.reasoning_info(resp(FIVE, usage=usage("none")))
    assert none["reasoning_tokens"] is None                          # 0으로 읽지 않음
    assert D.reasoning_problem(none, "required") == "reasoning_field_missing"
    assert D.reasoning_problem(none, "absent_ok") is None
    bare = resp(FIVE)
    bare.pop("usage")
    assert D.reasoning_problem(D.reasoning_info(bare), "required") == "reasoning_field_missing"


def with_mode(monkeypatch, mode):
    cfg = D.teacher_cfg()
    cfg["reasoning_field"] = mode
    monkeypatch.setattr(D, "teacher_cfg", lambda: cfg)
    return cfg


def test_run_calls_halts_on_reasoning(tenv, monkeypatch, capsys) -> None:
    on = resp(FIVE)
    on["choices"][0]["message"]["reasoning_content"] = "원문 위반 문구를 되풀이한 생각"
    calls = []
    with pytest.raises(SystemExit) as e:
        run(tenv, [brow(i) for i in range(5)], lambda i: (200, on) if i == 0 else (200, resp(FIVE)), calls=calls)
    assert calls == [0] and "reasoning_on" in str(e.value) and lines(tenv.trial_attempts) == []
    h = lines(D.halted_path(tenv.trial_attempts))
    assert h[0]["reason"] == "reasoning_on" and h[0]["reasoning_chars"] == len(on["choices"][0]["message"]["reasoning_content"])
    assert "위반" not in json.dumps(h, ensure_ascii=False) and "questions" not in h[0]   # 본문 · 문장은 남기지 않음
    assert "경고: reasoning_on" in capsys.readouterr().out
    calls = []
    with pytest.raises(SystemExit):                                 # 추론 토큰 > 0
        run(tenv, [brow(i) for i in range(10, 13)], lambda i: (200, resp(FIVE, usage=usage("7"))), calls=calls)
    assert calls == [10]


def test_run_calls_missing_field_by_mode(tenv, monkeypatch, capsys) -> None:
    with_mode(monkeypatch, "required")                              # 실제 설정과 상관없이 두 모드를 모두 본다
    no_field = resp(FIVE, usage=usage("none"))
    no_usage = resp(FIVE)
    no_usage.pop("usage")
    for js in (no_field, no_usage):                                 # required: 필드 없음 · usage 없음 → 멈춤
        calls = []
        with pytest.raises(SystemExit) as e:
            run(tenv, [brow(i) for i in range(20, 23)], lambda i, js=js: (200, js), calls=calls)
        assert calls == [20] and "reasoning_field_missing" in str(e.value)
    with_mode(monkeypatch, "absent_ok")
    capsys.readouterr()
    run(tenv, [brow(i) for i in range(30, 33)], lambda i: (200, no_field))
    out = capsys.readouterr().out
    assert out.startswith("추론 모드 absent_ok") and "추론 필드 없는 stop 응답 3" in out
    assert len([r for r in lines(tenv.trial_attempts) if r["id"].endswith(("30", "31", "32"))]) == 3


def test_run_calls_filtered_responses_never_halt_on_reasoning(tenv) -> None:
    cf = resp(fr="content_filter")
    cf.pop("usage")
    calls = run(tenv, [brow(i) for i in range(40, 43)],
                lambda i: (200, cf) if i == 40 else ((400, {"error": {"message": "Content Exists Risk"}}) if i == 41
                                                     else (200, resp(FIVE))))
    assert sorted(calls) == [40, 41, 42]
    got = {r["id"][-2:]: r["problem"] for r in lines(tenv.trial_attempts)}
    assert got == {"40": "content_filter", "41": "content_risk_400", "42": None}


def test_run_calls_sums_reasoning_tokens(tenv, monkeypatch, capsys) -> None:
    with_mode(monkeypatch, "absent_ok")
    capsys.readouterr()
    run(tenv, [brow(i) for i in range(50, 52)], lambda i: (200, resp(FIVE, usage=usage("0", out=40))))
    assert "출력 80 · 추론 0" in capsys.readouterr().out


# format-check


def fc(tenv, monkeypatch, gen, yes=True):
    """가짜 http_post로 format-check를 돌리고 (호출 수, 출력)을 돌려준다."""
    calls = []

    def fake(url, body, *a, **k):
        calls.append(body)
        return gen(len(calls))
    monkeypatch.setattr(D, "http_post", fake)
    monkeypatch.setattr("time.sleep", lambda s: None)
    D.cmd_format_check(SimpleNamespace(yes=yes))
    return calls


def test_format_check_no_call_without_yes(tenv, monkeypatch, capsys) -> None:
    assert fc(tenv, monkeypatch, lambda n: (200, resp(FIVE)), yes=False) == []
    assert "호출하지 않음" in capsys.readouterr().out


def test_format_check_stops_on_overlap(tenv, monkeypatch) -> None:
    tenv.out.mkdir(parents=True)
    D.write_jsonl(tenv.out / "base_paraphrase.jsonl", [brow(1, q=D.FORMAT_CHECK_Q)])
    calls = []
    with pytest.raises(SystemExit):
        calls = fc(tenv, monkeypatch, lambda n: (200, resp(FIVE)))
    assert calls == []
    monkeypatch.setattr(D, "FORMAT_CHECK_Q", D.eval_strings_recursive()[0])
    (tenv.out / "base_paraphrase.jsonl").unlink()
    with pytest.raises(SystemExit):
        fc(tenv, monkeypatch, lambda n: (200, resp(FIVE)))


def test_format_check_pass_line_and_body(tenv, monkeypatch, capsys) -> None:
    cfg = with_mode(monkeypatch, "required")
    calls = fc(tenv, monkeypatch, lambda n: (200, resp(FIVE)))
    assert len(calls) == 1 and all(calls[0][k] == v for k, v in cfg["request"].items())
    assert calls[0]["model"] == cfg["model"] and D.FORMAT_CHECK_Q in calls[0]["messages"][1]["content"]
    line = capsys.readouterr().out.strip().splitlines()[-1]
    m = D.LEDGER_RE.fullmatch(line)
    assert m and m["mode"] == "required" and m["rt"] == "추론 토큰 0" and m["calls"] == "1"
    assert m["code"] == D.file_sha(Path(D.__file__))[:12] and m["cfgsha"] == D.config_sha(cfg)[:12]
    assert m["cfgfile"] == D.file_sha(D.TEACHER_CFG)[:12] and m["prompt"] == D.file_sha(ROOT / cfg["prompt_file"])[:12]


def test_format_check_retry_counts_calls(tenv, monkeypatch, capsys) -> None:
    calls = fc(tenv, monkeypatch, lambda n: (429, {}) if n == 1 else (200, resp(FIVE)))
    assert len(calls) == 2 and "호출 2회" in capsys.readouterr().out.splitlines()[-1]


def _on(js):
    js["choices"][0]["message"]["reasoning_content"] = "생각"
    return js


@pytest.mark.parametrize("gen,word", [
    (lambda n: (200, resp(FIVE, usage=usage("9"))), "추론 토큰 > 0"),
    (lambda n: (200, _on(resp(FIVE))), "reasoning_content"),
    (lambda n: (200, resp(FIVE, usage=usage("none"))), "판단 필요"),
    (lambda n: (200, resp(fr="length")), "종료 length"),
    (lambda n: (200, resp(content="{깨진")), "broken"),
    (lambda n: (400, {"error": {"message": "bad thinking param"}}), "상태 400"),
    (lambda n: (402, {"error": {"message": "Insufficient Balance"}}), "상태 402"),
])
def test_format_check_fails(tenv, monkeypatch, gen, word) -> None:
    with_mode(monkeypatch, "required")
    with pytest.raises(SystemExit) as e:
        fc(tenv, monkeypatch, gen)
    assert word in str(e.value)


def test_format_check_missing_field_prints_keys_and_absent_ok(tenv, monkeypatch, capsys) -> None:
    with_mode(monkeypatch, "required")
    with pytest.raises(SystemExit):
        fc(tenv, monkeypatch, lambda n: (200, resp(FIVE, usage=usage("none"))))
    out = capsys.readouterr().out
    assert "message 키" in out and "usage 키" in out and "자(JSON 구문 포함)" in out and "바꿔 쓴 질문" not in out
    with_mode(monkeypatch, "absent_ok")
    fc(tenv, monkeypatch, lambda n: (200, resp(FIVE, usage=usage("none"))))
    m = D.LEDGER_RE.fullmatch(capsys.readouterr().out.strip().splitlines()[-1])
    assert m and m["mode"] == "absent_ok" and m["rt"] == "추론 토큰 필드 없음(사용자 판단 채택)"
    with pytest.raises(SystemExit):                                 # absent_ok여도 생각 내용이 오면 불통과
        fc(tenv, monkeypatch, lambda n: (200, _on(resp(FIVE, usage=usage("none")))))
