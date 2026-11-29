import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "scripts"))

import colloquial as C  # noqa: E402
import extract as E  # noqa: E402
from mfds.refs import LawDict  # noqa: E402

FOOD, FOOD_D, DRUG = "000001", "000002", "000004"
HAS_V1 = (C.V1 / "test.jsonl").exists() and (C.V1 / "refusal.jsonl").exists()


@pytest.fixture(scope="module")
def chk():
    names = {"식품위생법": FOOD, "식품위생법 시행령": FOOD_D, "약사법": DRUG, "식품표시광고법": "000009",
             "식품 등의 표시ㆍ광고에 관한 법률": "000009"}
    kind = {FOOD: "법률", FOOD_D: "대통령령", DRUG: "법률", "000009": "법률"}
    title = {FOOD: "식품위생법", FOOD_D: "식품위생법 시행령", DRUG: "약사법", "000009": "식품 등의 표시ㆍ광고에 관한 법률"}
    ctx = E.Ctx(LawDict(names, kind, title, {FOOD_D: FOOD}, {"특허법"}), None)
    ings = {"ing:triazolam": {"name": "triazolam", "aliases": []},
            "ing:rifampicin": {"name": "rifampicin", "aliases": ["rifampin"]},
            "ing:esomeprazole": {"name": "esomeprazole", "aliases": []},
            "ing:sodium bicarbonate": {"name": "sodium bicarbonate", "aliases": []},
            "ing:esomeprazole + sodium bicarbonate": {"name": "esomeprazole + sodium bicarbonate", "aliases": []}}
    ko = {"ing:esomeprazole": {"에스오메프라졸"}, "ing:sodium bicarbonate": {"탄산수소나트륨"}}
    return C.Checker(ctx.r, ctx.laws, ings, ko)


def t2c(slots, question="원문 질문입니다 아주 길게 늘려 써 둔 원문입니다"):
    return {"id": "test:x:000", "type": "T2", "group": "t2c", "slots": slots, "input": question}


def t1(text="식품 영업자가 유통기한이 지난 원료를 보관했다면 근거 조문은 어디인가요?"):
    return {"id": "test:t1:000", "type": "T1", "group": "t1t3t7", "slots": {}, "input": text}


# ---- 대상 ----

@pytest.mark.skipif(not HAS_V1, reason="v1 문항 파일 없음(git 제외)")
def test_target_counts_follow_prereg():
    for split, want in (("test", {"t1t3t7": 504, "t2c": 450, "refusal": 150}),
                        ("dev", {"t1t3t7": 88, "t2c": 70, "refusal": 20})):
        xs = C.targets(split)
        got = {g: sum(x["group"] == g for x in xs) for g in C.GROUPS}
        assert got == want
        t13 = sum(x["type"] in ("T1", "T3") for x in xs)
        assert t13 == (383 if split == "test" else 60)
        assert all(x["meta"].get("answer_deleted") != "all" for x in xs if x["group"] == "t1t3t7")
        m4 = {x["id"] for x in xs if x["type"] == "T4-M4"}
        assert m4 == C.m4_ids(split)  # 해석 파일 목록 밖 M4는 0
        assert len(m4) == (30 if split == "test" else 6)
        assert all(x["input"] == x["question_law_masked"] for x in xs if x["group"] == "t1t3t7")


# ---- T1 · T3 · T7 검사 ----

def test_t1_fails_when_article_or_law_left(chk):
    x = t1()
    assert chk.check(x, "가게에서 날짜 지난 재료를 그냥 쌓아 뒀으면 어떤 규정에 걸리나요?")[0] == []
    f, _ = chk.check(x, "가게에서 날짜 지난 재료를 쌓아 뒀으면 식품위생법 제7조 위반인가요?")
    assert "article_left" in f and "law_left" in f
    f, _ = chk.check(x, "가게에서 날짜 지난 재료를 쌓아 뒀는데 식품위생법에 걸리나요? 어떤 규정인가요?")
    assert f == ["law_left"]


# ---- 공통 검사 ----

def test_common_checks_length_mask_same(chk):
    x = t1()
    assert "length_short" in chk.check(x, "규정이 뭐죠?")[0]
    assert "length_long" in chk.check(x, "아" * (3 * len(x["input"]) + 1))[0]
    assert chk.check(x, x["input"] + " ")[0] == ["same"]  # 공백만 다른 같은 문장
    for mark in ("<업체명>", "<인명>", "<업소명>", "해당 조항", "해당 법령"):
        assert "mask" in chk.check(x, f"가게에서 날짜 지난 재료를 {mark}에서 보관했는데 어떤 규정에 걸리나요?")[0]


# ---- 슬롯 검사 ----

def test_article_slot_name_or_abbr_and_number(chk):
    x = t2c({"article": {"label": "식품 등의 표시ㆍ광고에 관한 법률 제16조", "uid": "art:000009:16"}})
    assert chk.check(x, "식품표시광고법 16조 어겨서 처분받은 게 몇 건이나 돼요?")[0] == []
    assert chk.check(x, "식품 등의   표시ㆍ광고에 관한 법률 제16조 위반 처분은 몇 건이에요?")[0] == []  # 공백만 정규화
    assert chk.check(x, "식품 등의 표시·광고에 관한 법률 제16조 위반 처분은 몇 건이에요?")[0] == ["slot_article_law"]
    assert chk.check(x, "식품표시광고법 17조 어겨서 처분받은 게 몇 건이나 돼요?")[0] == ["slot_article_no"]
    y = t2c({"article": {"label": "식품위생법 제23조의3", "uid": "art:000001:23-3"}})
    assert chk.check(y, "식품위생법 23조의3을 인용하는 조문을 전부 찾아 줄래요?")[0] == []
    assert chk.check(y, "식품위생법 23조를 인용하는 조문을 전부 찾아 줄래요? 궁금해요")[0] == ["slot_article_no"]


def test_literal_slots(chk):
    x = t2c({"disposition": {"label": "일반음식점 내 손님 노래 허용", "uid": "disp:food:1"}})
    assert chk.check(x, "일반음식점 내 손님 노래 허용으로 처분받으면 근거 조문이 어디에 위임하나요?")[0] == []
    assert chk.check(x, "일반음식점에서 손님 노래 허용으로 처분받으면 근거 조문이 어디에 위임하나요?")[0] == ["slot_literal"]
    c = t2c({"case": {"label": "특허법원 2015허1256 판결", "uid": "case:1"}})
    assert chk.check(c, "특허법원 2015허1256 사건에서 참조한 조문이 위임한 시행령 규정이 뭐예요?")[0] == []
    assert chk.check(c, "특허법원 2015허 1256 사건에서 참조한 조문이 위임한 시행령 규정이 뭐예요?")[0] == ["slot_literal"]
    k = t2c({"disp_type": {"label": "영업허가·등록취소", "uid": "영업허가·등록취소"},
             "industry": {"label": "식품첨가물제조업", "uid": "식품첨가물제조업"}})
    assert chk.check(k, "식품첨가물제조업 하는 곳이 영업허가·등록취소 당한 게 몇 건이에요?")[0] == []
    assert chk.check(k, "식품첨가물 제조업 하는 곳이 영업허가·등록취소 당한 게 몇 건이에요?")[0] == ["slot_literal"]


def test_refusal_and_unchecked_slots(chk):
    x = {"id": "test:refusal:000", "type": "T5", "group": "refusal", "input": "약사법 시행규칙 제44조는 무엇을 정하고 있나요?",
         "slots": {"law_name": {"label": "약사법", "uid": f"law:{DRUG}"}, "article_no": {"label": "44", "uid": None},
                   "topic": {"label": "교통사고 처리", "uid": None}}}
    assert chk.check(x, "약사법 44조에는 뭐가 적혀 있는지 알려 줄래요?")[0] == []
    assert chk.check(x, "약 관련 법 44조에는 뭐가 적혀 있는지 알려 줄래요?")[0] == ["slot_law_name"]
    y = {**x, "slots": {"law_name": {"label": "주민조례발안에 관한 법률", "uid": None}}}
    assert chk.check(y, "주민조례발안에 관한 법률 21조 내용 좀 알려 줄래요?")[0] == []
    assert chk.check(y, "주민조례 발안 법 21조 내용 좀 알려 줄래요? 궁금해서요")[0] == ["slot_literal"]
    # 사전에 없는 법령은 "그대로 둘 값"으로, 사전에 있는 법령은 "뜻을 지킬 것"으로 넘긴다
    msg_y, msg_x = C.user_message(y, chk.laws), C.user_message(x, chk.laws)
    assert "[그대로 둘 값]\n- 주민조례발안에 관한 법률" in msg_y and "- 법령: 주민조례발안" not in msg_y
    assert "[그대로 둘 값]" not in msg_x and "- 법령: 약사법(정식 이름이나 약칭으로)" in msg_x


# ---- 성분 ----

def test_ingredient_marks_out_of_dict_without_failing(chk):
    x = t2c({"ing_a": {"label": "triazolam", "uid": "ing:triazolam"},
             "ing_b": {"label": "rifampicin", "uid": "ing:rifampicin"}})
    assert chk.check(x, "Triazolam이랑 rifampin 같이 먹어도 괜찮은지 알려 줄래요?") == ([], [])  # 대소문자 무시 · aliases
    f, ood = chk.check(x, "트리아졸람이랑 리팜피신 같이 먹어도 괜찮은지 알려 줄래요?")
    assert f == [] and ood == ["triazolam", "rifampicin"]


def test_combination_needs_every_component(chk):
    lab = "esomeprazole + sodium bicarbonate"
    x = t2c({"ingredient": {"label": lab, "uid": f"ing:{lab}"}})
    assert chk.check(x, "esomeprazole + sodium bicarbonate랑 같이 먹으면 안 되는 거 알려 줄래요?")[1] == []  # 라벨 전체
    assert chk.check(x, "에스오메프라졸하고 탄산수소나트륨 든 약이랑 같이 먹으면 안 되는 거 알려 줘요")[1] == []  # 사전 한글명
    assert chk.check(x, "esomeprazole 들어간 복합제랑 같이 먹으면 안 되는 성분이 뭐예요? 알려 줘요")[1] == [lab]  # 하나 빠짐


def test_final_row_recounts_ood_with_current_dict(chk):
    x = t2c({"ing_a": {"label": "triazolam", "uid": "ing:triazolam"},
             "ing_b": {"label": "rifampicin", "uid": "ing:rifampicin"}})
    x = {**x, "split": "test"}
    s = "트리아졸람이랑 리팜피신 같이 먹어도 괜찮은지 알려 줄래요?"
    last = {"sentence": s, "round": 1, "ood": ["triazolam", "rifampicin"], "config": "c", "fails": []}
    assert C.final_row(x, last, chk, "d")["ood"] == ["triazolam", "rifampicin"]
    added = C.Checker(chk.resolver, chk.laws, chk.ingredients,
                      {**chk.ko, "ing:triazolam": {"트리아졸람"}, "ing:rifampicin": {"리팜피신"}})
    row = C.final_row(x, last, added, "d2")
    assert row["ood"] == [] and row["ood_at_generation"] == ["triazolam", "rifampicin"]
    assert row["dict_sha256"] == "d2" and row["question"] == s


def test_dict_hash_ignores_line_endings(tmp_path):
    body = "# mode: public\nuid\tko_name\tsource_en\ning:x\t엑스\tX\n"
    lf, crlf = tmp_path / "lf.tsv", tmp_path / "crlf.tsv"
    lf.write_bytes(body.encode("utf-8"))
    crlf.write_bytes(body.replace("\n", "\r\n").encode("utf-8"))
    (ko_a, sha_a), (ko_b, sha_b) = C.read_dict(lf), C.read_dict(crlf)
    assert ko_a == ko_b == {"ing:x": {"엑스"}} and sha_a == sha_b == C.sha(body.encode("utf-8"))


def test_append_writes_lf_after_crlf_lines(tmp_path):
    p = tmp_path / "a.jsonl"
    p.write_bytes(b'{"id": "x", "round": 1}\r\n')  # 이 PC에서 예전에 쓴 기록
    C.append(p, [{"id": "y", "round": 1}])
    raw = p.read_bytes()
    assert raw.endswith(b'"round": 1}\n') and raw.count(b"\r\n") == 1
    assert [r["id"] for r in C.read_jsonl(p)] == ["x", "y"]
    assert C.file_sha(p) == C.sha(raw.replace(b"\r\n", b"\n"))


def test_unknown_ingredient_node_stops(chk):
    x = t2c({"ing_a": {"label": "nothing", "uid": "ing:nothing"}})
    with pytest.raises(SystemExit):
        chk.check(x, "nothing이라는 성분이랑 같이 먹어도 되는지 알려 줄래요? 궁금해요")


@pytest.mark.skipif(not HAS_V1, reason="v1 문항 파일 없음(git 제외)")
def test_v1_ingredient_components_are_nodes():
    nodes = C.ingredient_nodes()
    for split in ("dev", "test"):
        for x in C.targets(split):
            for k, s in x["slots"].items():
                if k in C.INGREDIENT_SLOTS:
                    ing = C.normalize(s["label"])
                    assert ing.uid == s["uid"] and s["uid"] in nodes
                    assert all(c.uid in nodes for c in ing.components)


# ---- 프롬프트 ----

def test_retry_prompt_is_first_prompt_plus_fixed_text(chk):
    x = t2c({"article": {"label": "식품위생법 제58조", "uid": "art:000001:58"}})
    first = C.user_message(x, chk.laws)
    retry = C.user_message(x, chk.laws, ["slot_article_no", "same"])
    assert retry == first + C.RETRY.format(reasons=C.REASONS["slot_article_no"] + "\n" + C.REASONS["same"])
    assert set(C.REASONS) >= {"article_left", "law_left", "mask", "same", "length_short", "length_long", "parse",
                              "truncated", "blocked", "slot_article_law", "slot_article_no", "slot_literal",
                              "slot_law_name"}
    body = C.request_body(x, chk.laws)
    assert body["generationConfig"]["temperature"] == 0
    assert body["generationConfig"]["thinkingConfig"]["thinkingLevel"] == "low"
    assert body["generationConfig"]["maxOutputTokens"] == 16384
    assert "[뜻을 지킬 것]" in first and "제58조" in first
    t = t1()
    assert "[그대로 둘 값]" not in C.user_message(t, chk.laws)


# ---- 응답 파싱 ----

def resp(text=None, finish="STOP", thought=None, blocked=False):
    if blocked:
        return {"promptFeedback": {"blockReason": "SAFETY"}}
    parts = ([{"text": thought, "thought": True}] if thought else []) + ([{"text": text}] if text is not None else [])
    return {"candidates": [{"finishReason": finish, "content": {"parts": parts}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "thoughtsTokenCount": 7},
            "modelVersion": "gemini-4-argon-001"}


def test_parse_response():
    assert C.parse_response(resp(json.dumps({"question": " 물어볼게요 "}), thought="생각"))[:2] == ("물어볼게요", None)
    assert C.parse_response(resp("{깨진"))[1] == "parse"
    assert C.parse_response(resp(json.dumps({"question": ""})))[1] == "parse"
    assert C.parse_response(resp(json.dumps({"question": "끝"}), finish="MAX_TOKENS"))[1] == "truncated"
    assert C.parse_response(resp(blocked=True))[1] == "blocked"
    assert C.parse_response(resp(json.dumps({"question": "x"}), finish="SAFETY"))[1] == "blocked"


# ---- 시도 · 상태 ----

def rec(i, rnd, fails):
    return {"id": i, "round": rnd, "fails": fails}


def test_status_two_attempts_then_drop(tmp_path):
    p = tmp_path / "a.jsonl"
    C.append(p, [rec("a", 1, []), rec("b", 1, ["same"]), rec("c", 1, ["parse"]), rec("c", 2, ["mask"]),
                 rec("d", 1, ["same"]), rec("d", 2, [])])
    att = C.read_attempts(p)
    assert [C.status(i, att) for i in "abcde"] == ["ok", "todo2", "dropped", "ok", "todo1"]
    items = [{"id": i} for i in "abcde"]
    assert [x["id"] for x in C.todo(items, att, 1)] == ["e"]  # 이미 만든 문장은 다시 요청하지 않음
    assert [x["id"] for x in C.todo(items, att, 2)] == ["b"]
    C.append(p, [rec("a", 1, [])])
    with pytest.raises(SystemExit):
        C.read_attempts(p)


def test_human_rejects_retry_first_and_drop_second():
    att = {"a": {1: rec("a", 1, [])}, "b": {1: rec("b", 1, []), 2: rec("b", 2, [])},
           "c": {1: rec("c", 1, []), 2: rec("c", 2, [])}, "d": {1: rec("d", 1, []), 2: rec("d", 2, ["mask"])},
           "e": {1: rec("e", 1, []), 2: rec("e", 2, [])}}
    rejects = frozenset({("a", 1), ("b", 1), ("c", 1), ("c", 2), ("d", 1)})
    got = {i: C.final_attempt(i, att, rejects) for i in "abcde"}
    assert {i: s for i, (s, _) in got.items()} == {"a": "todo2", "b": "ok", "c": "dropped", "d": "dropped", "e": "ok"}
    assert got["b"][1]["round"] == 2  # 안 보존 1회차를 재시도한 문장을 쓴다
    assert got["e"][1]["round"] == 1  # 1회차가 통과면 2회차 기록이 생겨도 1회차 문장을 쓴다(예전 max(att) 버그)
    items = [{"id": i} for i in "abcde"]
    assert [x["id"] for x in C.todo(items, att, 2, rejects)] == ["a"]
    assert C.todo(items, att, 2) == []  # 판정이 없으면 지금과 같음


def test_reasonless_retry_gets_fixed_text_and_hashes_stay(chk):
    x = t2c({"ingredient": {"label": "triazolam", "uid": "ing:triazolam"}})
    first = C.user_message(x, chk.laws)
    assert C.user_message(x, chk.laws, None) == first
    assert C.user_message(x, chk.laws, []) == first + C.RETRY.format(reasons="")
    assert C.round_body(x, 2, {x["id"]: {1: rec(x["id"], 1, [])}}, chk.laws)["contents"][0]["parts"][0]["text"] \
        == first + C.RETRY.format(reasons="")
    # 설정 · 프롬프트 해시는 AMENDMENTS 7 값 그대로(재시도 틀 · 이유 사전만 해시하므로 이유 0개 문안은 해시에 드러나지 않음)
    assert C.CONFIG_HASH.startswith("5afc351f5cc9")
    assert C.FIRST_PROMPT_SHA.startswith("12416c0d77f7") and C.RETRY_PROMPT_SHA.startswith("9a94b044916f")


def write_judgments(path, rows, enc="utf-8"):
    head = ["원래 문항 id", "묶음", "하위 유형", "생성 버전", "단계", "정답 판정", "말투", "사전 밖 이름 확인"]
    text = ",".join(head) + "\n" + "".join(",".join(r) + "\n" for r in rows)
    path.write_bytes(text.encode(enc))


def test_ood_judged_reads_only_ood_stages(tmp_path):
    p = tmp_path / "j.csv"
    assert C.ood_judged(p) == {} and C.ood_rejects(p) == frozenset()
    rows = [["test:t2:001", "Text2Cypher", "T2", "v1 x", "사전 밖 이름 확인(1회차)", "", "", "안 보존"],
            ["test:t2:002", "Text2Cypher", "T2", "v1 x", "사전 밖 이름 확인(1회차)", "", "", "보존"],
            ["test:t2:001", "Text2Cypher", "T2", "v1 y", "사전 밖 이름 확인(2회차)", "", "", "보존"],
            ["test:t2:003", "Text2Cypher", "T2", "v1 x", "사전 밖 이름 확인(1회차)", "", "", ""],
            ["test:t2:001", "Text2Cypher", "T2", "v1 y", "1차", "맞음", "자연스러움", ""],
            ["test:t2:001", "Text2Cypher", "T2", "v1 y", "2차", "틀림", "어색함", ""],
            ["test:t7:001", "T7", "T7", "v1 y", "재생성 후 1차", "맞음", "자연스러움", ""]]
    want = {("test:t2:001", 1): "안 보존", ("test:t2:002", 1): "보존", ("test:t2:001", 2): "보존"}
    for enc in ("utf-8-sig", "cp949"):  # 엑셀이 ANSI로 다시 저장한 경우도 같다
        write_judgments(p, rows, enc)
        assert C.ood_judged(p) == want  # 표본 단계 행은 건너뛰고, 빈 값은 판정 아님
        assert C.ood_rejects(p) == {("test:t2:001", 1)}
    for bad in (["test:t2:009", "T", "T2", "v", "사전 밖 이름 확인(3회차)", "", "", "보존"],
                ["test:t2:009", "T", "T2", "v", "사전 밖 이름 확인(1회차)", "", "", "모름"],
                ["test:t2:002", "T", "T2", "v2", "사전 밖 이름 확인(1회차)", "", "", "보존"]):  # 같은 (id, 단계) 두 번
        write_judgments(p, rows + [bad])
        with pytest.raises(SystemExit):
            C.ood_judged(p)


def test_ood_needed_recounts_with_current_dict(chk):
    x = {**t2c({"ing_a": {"label": "triazolam", "uid": "ing:triazolam"}}), "id": "test:t2:001"}
    s = "트리아졸람이랑 다른 약 같이 먹어도 괜찮은지 알려 줄래요? 궁금해요"
    att = {x["id"]: {1: {**rec(x["id"], 1, []), "sentence": s, "ood": []}}}  # 생성 시점 값은 비어 있어도
    assert C.ood_needed([x], att, frozenset(), chk) == [(x["id"], 1)]
    added = C.Checker(chk.resolver, chk.laws, chk.ingredients, {**chk.ko, "ing:triazolam": {"트리아졸람"}})
    assert C.ood_needed([x], att, frozenset(), added) == []
    assert C.ood_needed([x], att, frozenset({(x["id"], 1)}), chk) == []  # 재시도 대기는 판정 대상 아님


def test_finalize_keeps_judged_version(monkeypatch, tmp_path, chk):
    items = [{**t1(), "id": f"test:t1:{i:03d}", "split": "test"} for i in range(3)]
    s = "가게에서 날짜 지난 재료를 그냥 쌓아 뒀으면 어떤 규정에 걸리나요?"
    monkeypatch.setattr(C, "OUT", tmp_path)
    monkeypatch.setattr(C, "JUDGMENTS", tmp_path / "j.csv")
    monkeypatch.setattr(C, "targets", lambda split: items)
    monkeypatch.setattr(C, "attempts_path", lambda split: tmp_path / "a.jsonl")
    monkeypatch.setattr(C, "checker", lambda: chk)
    monkeypatch.setattr(C, "read_dict", lambda: ({}, "d"))
    C.append(tmp_path / "a.jsonl", [{**rec(x["id"], 1, []), "sentence": s, "ood": [], "config": "c"} for x in items])
    a = type("A", (), {"split": "test"})()
    C.cmd_finalize(a)
    first = (tmp_path / "test.jsonl").read_bytes()
    C.cmd_finalize(a)  # 같은 내용이면 옛 버전 파일을 만들지 않음
    assert sorted(p.name for p in tmp_path.glob("test*.jsonl")) == ["test.jsonl"]
    write_judgments(tmp_path / "j.csv", [["test:t1:001", "T1", "T1", "v", "사전 밖 이름 확인(1회차)", "", "", "안 보존"]])
    with pytest.raises(SystemExit):  # 재시도 전에는 끝나지 않은 문항
        C.cmd_finalize(a)
    C.append(tmp_path / "a.jsonl", [{**rec("test:t1:001", 2, ["same"]), "sentence": s, "ood": [], "config": "c"}])
    C.cmd_finalize(a)
    old = tmp_path / f"test_{C.sha(first)[:12]}.jsonl"
    assert old.read_bytes() == first
    assert [r["orig_id"] for r in C.read_jsonl(tmp_path / "test.jsonl")] == ["test:t1:000", "test:t1:002"]


def test_run_does_not_count_execution_errors(monkeypatch, tmp_path, chk):
    items = [t1(), {**t1(), "id": "test:t1:001"}]
    monkeypatch.setattr(C, "pick", lambda split, group: items)
    monkeypatch.setattr(C, "attempts_path", lambda split: tmp_path / "a.jsonl")
    monkeypatch.setattr(C, "checker", lambda: chk)
    monkeypatch.setattr(C, "report", lambda *a, **k: {})
    monkeypatch.setattr(C, "JUDGMENTS", tmp_path / "none.csv")
    calls = []

    def fake(body, tries=4):
        calls.append(1)
        if len(calls) == 1:
            return 503, {}
        return 200, resp(json.dumps({"question": "가게에서 날짜 지난 재료를 쌓아 뒀으면 어떤 규정에 걸리는 건가요?"}))
    monkeypatch.setattr(C, "generate", fake)
    a = type("A", (), {"split": "test", "group": None, "workers": 1})()
    C.cmd_run(a)
    att = C.read_attempts(tmp_path / "a.jsonl")
    assert len(att) == 1  # 실행 오류 건은 기록하지 않음
    C.cmd_run(a)  # 다시 돌리면 남은 건만 요청
    att = C.read_attempts(tmp_path / "a.jsonl")
    assert len(att) == 2 and len(calls) == 3


# ---- 배치 결과 연결 ----

def test_match_results_by_key_not_order():
    keys = [C.key_of(f"test:t1:{i:03d}", 1) for i in range(5)]
    results = [{"metadata": {"key": k}, "response": {"n": k}} for k in keys]
    random.Random(0).shuffle(results)
    got = C.match_results(keys, results)
    assert all(got[k]["response"]["n"] == k for k in keys)
    with pytest.raises(SystemExit):
        C.match_results(keys, results[:-1])
    assert len(C.match_results(keys, results[:-1], partial=True)) == 4
    with pytest.raises(SystemExit):
        C.match_results(keys, results + results[:1])
    with pytest.raises(SystemExit):
        C.match_results(keys, results + [{"metadata": {"key": "x|r1"}}])


def test_inlined_accepts_both_shapes():
    rows = [{"metadata": {"key": "a|r1"}}]
    assert C.inlined({"response": {"inlinedResponses": {"inlinedResponses": rows}}}) == rows
    assert C.inlined({"dest": {"inlinedResponses": rows}}) == rows
    assert C.inlined({}) == []


def test_article_no_and_case_parts():
    assert C.article_no("58") == "58조" and C.article_no("23-3") == "23조의3"
    assert C.case_parts("특허법원 2015허1256 판결") == ["특허법원", "2015허1256"]
    assert C.case_parts("대법원 2025도16747 판결") == ["대법원", "2025도16747"]
