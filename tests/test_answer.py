"""mfds/pipeline/answer.py · systems.answer: 답변 JSON 파싱 · 상태, cypher 경로 해석 · 병합, 구어체 원문 질문, 파일 모드(상속 · 대조 ·
같은 메시지), 한도 전달. llama-server · Neo4j 없이 가짜 `llm.chat` · 가짜 서브그래프 빌드로 확인한다."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
import cypher_exec as C  # noqa: E402
from mfds.pipeline import answer as A  # noqa: E402
from mfds.pipeline import llm, systems  # noqa: E402

LIMITS = {"max_tokens": 777, "timeout_s": 123, "exec_timeout_s": 5.0, "exec_rows": 200, "retries": 2}
GOOD = {"answer": "답", "citations": ["art:1:7"], "verdict": None, "number": None, "refuse": False}
PROMPTS = {"route": "ROUTE", "answer": "ANSWER", "cypher": "CYPHER"}


class Ctx:
    def __init__(self, cfg=None):
        self.cfg = {"server": "http://x", **(cfg or {})}
        self.limits = dict(LIMITS)
        self.cache = {}
        self.driver = object()


def fake_chat(calls, route='{"route": "search", "intent": "none"}', answer=GOOD, cypher="NO_QUERY", finish="stop"):
    def chat(server, system, user, *, schema=None, max_tokens=2048, timeout=300.0, temperature=0.0):
        calls.append({"system": system, "user": user, "schema": schema, "max_tokens": max_tokens, "timeout": timeout})
        if system == "ROUTE":
            content = route
        elif system == "CYPHER":
            content = cypher
        else:
            content = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
        return {"content": content, "finish_reason": finish if system == "ANSWER" else "stop",
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}, "timings": {"predicted_ms": 1.0}}
    return chat


def fake_build(log):
    def build(driver, units, pcfg, chunk_pick=None, extra=None):
        log.append({"units": units, "extra": extra})
        return {"units": units, "ids": list(units), "text": "\n".join([*(extra or []), *(f"[{u}] 본문" for u in units)]),
                "n_chars": 0, "dropped": {"body": 0, "neighbors": 0}}
    return build


# ---------------------------------------------------------------- 파싱 · 상태


def test_parse_schema() -> None:
    assert A.parse(json.dumps(GOOD)) == GOOD
    assert A.parse(json.dumps({**GOOD, "verdict": "금기", "number": 3})) is not None
    for bad in ["not json", json.dumps([1]), json.dumps({**GOOD, "extra": 1}), json.dumps({k: v for k, v in GOOD.items() if k != "refuse"}),
                json.dumps({**GOOD, "verdict": "모름"}), json.dumps({**GOOD, "number": 2.5}), json.dumps({**GOOD, "number": True}),
                json.dumps({**GOOD, "citations": [1]}), json.dumps({**GOOD, "refuse": "no"})]:
        assert A.parse(bad) is None, bad
    assert A.SCHEMA["properties"]["verdict"]["enum"] == [*C.VERDICTS, None]


def test_generate_statuses_and_limits(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(llm, "chat", fake_chat(calls))
    st, ans, _ = A.generate("s", "ANSWER", "질문", {"text": "[a] b"}, LIMITS)
    assert st == "ok" and ans == GOOD
    assert calls[-1]["max_tokens"] == 777 and calls[-1]["timeout"] == 123 and calls[-1]["schema"] == A.SCHEMA
    assert calls[-1]["user"] == "질문: 질문\n\n근거:\n[a] b"
    monkeypatch.setattr(llm, "chat", fake_chat(calls, answer="{잘린"))
    assert A.generate("s", "ANSWER", "q", {"text": ""}, LIMITS)[0] == "format_error"
    monkeypatch.setattr(llm, "chat", fake_chat(calls, finish="length"))
    assert A.generate("s", "ANSWER", "q", {"text": ""}, LIMITS)[0] == "truncated"


# ---------------------------------------------------------------- 만드는 실행


def test_run_search_uses_raw_question_for_answer_and_normalized_for_retrieval(monkeypatch) -> None:
    calls, built, seen = [], [], []
    monkeypatch.setattr(llm, "chat", fake_chat(calls))
    ctx = Ctx()
    rec = A.run({"id": "x:c"}, "구어체 원문", "정규화 문장", ctx, lambda t: seen.append(t) or ["par:1:7:2", "art:1:8"],
                PROMPTS, {"normalize_position": "before_route"}, build=fake_build(built))
    assert seen == ["정규화 문장"]
    route_call, answer_call = calls[0], calls[-1]
    assert route_call["system"] == "ROUTE" and route_call["user"] == "정규화 문장" and route_call["timeout"] == 123
    assert route_call["max_tokens"] == 128
    assert answer_call["user"].startswith("질문: 구어체 원문\n")         # 답변은 원래 질문(PREREG 344행)
    assert built[0]["units"] == ["art:1:7", "art:1:8"]
    assert rec["status"] == "ok" and rec["doc_status"] == "ok" and rec["subgraph"] == ["art:1:7", "art:1:8"]
    after = []
    monkeypatch.setattr(llm, "chat", fake_chat(after))
    A.run({"id": "x"}, "원문", "정규화", Ctx(), lambda t: [], PROMPTS, {"normalize_position": "after_route"}, build=fake_build([]))
    assert after[0]["user"] == "원문"


def test_run_refuse_route_gives_empty_document_and_calls_model(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(llm, "chat", fake_chat(calls, route='{"route": "refuse", "intent": "none"}',
                                               answer={**GOOD, "citations": [], "refuse": True}))
    rec = A.run({"id": "x"}, "q", "q", Ctx(), lambda t: pytest.fail("검색하면 안 됨"), PROMPTS, {}, build=fake_build([]))
    assert rec["doc_status"] == "ok" and rec["subgraph_doc"]["text"] == "" and rec["subgraph"] == []
    assert calls[-1]["system"] == "ANSWER" and rec["answer"]["refuse"] is True


def test_run_route_format_error_has_no_document(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(llm, "chat", fake_chat(calls, route="말"))
    rec = A.run({"id": "x"}, "q", "q", Ctx(), lambda t: pytest.fail("검색하면 안 됨"), PROMPTS, {}, build=fake_build([]))
    assert rec["status"] == "format_error" and rec["doc_status"] == "route_format_error" and rec["subgraph_doc"] is None
    assert len(calls) == 1


def test_cypher_route_front_merge_and_extra_lines(monkeypatch) -> None:
    calls, built = [], []
    monkeypatch.setattr(llm, "chat", fake_chat(calls, route='{"route": "cypher", "intent": "m1_delegated_articles"}',
                                               cypher="MATCH (a) RETURN a.uid AS uid"))
    rows = [{"uid": "art:2:3"}, {"uid": "art:2:1"}, {"uid": "ing:x"}]
    monkeypatch.setattr(C, "execute", lambda d, q, p, t, n: {"status": "ok", "rows": rows, "n_rows": 3})
    rec = A.run({"id": "x"}, "원문", "정규화", Ctx(), lambda t: ["art:9:9", "art:2:1"], PROMPTS, {}, build=fake_build(built))
    cy_call = calls[1]
    assert cy_call["system"] == "CYPHER" and cy_call["user"] == "정규화" and cy_call["schema"] is None
    assert cy_call["max_tokens"] == 777 and cy_call["timeout"] == 123
    assert built[0]["units"] == ["art:2:1", "art:2:3", "art:9:9"]      # extract는 정렬한 uid 목록, 검색으로 채움
    assert rec["cypher"]["parse"] == "extract" and rec["cypher"]["status"] == "ok"


def test_interpret_extract_and_generic() -> None:
    t6 = A.interpret("t6_delegated_count", [{"n": 8}])
    assert t6["parse"] == "extract" and t6["number"] == 8 and t6["uids"] == []
    assert A.interpret("t6_delegated_count", [{"n": 8}, {"n": 2}])["number"] is None
    t2 = A.interpret(C.T2, [{"r": "dur:pair:a:b", "i": "ing:a"}])
    assert t2["verdict"] == "금기" and t2["uids"] == ["dur:pair:a:b"]
    assert A.interpret(C.T2, [])["verdict"] == "해당없음"
    m3 = A.interpret("m3_pair_and_age", [{"u": "ing:a"}])
    assert m3["uids"] == []                                               # 근거 종류가 아니면 앞에 두지 않음
    g = A.interpret("pair_check", [{"u": "item:1:5:1:2"}, {"u": "art:1:6"}, {"u": "ing:a"}, {"c": 3}, {"v": "금기"}])
    assert g["parse"] == "generic" and g["uids"] == ["item:1:5:1:2", "art:1:6"] and g["number"] == 3 and g["verdict"] == "금기"
    assert A.interpret(None, [{"c": 1}, {"c": 2}])["number"] is None
    assert A.merge(["item:1:5:1:2", "art:1:5"], ["art:1:6", "art:1:5"]) == ["art:1:5", "art:1:6"]
    assert A.extra_lines({"number": 4, "verdict": "해당없음"}) == ["(질의 결과) 개수: 4", "(질의 결과) 판정: 해당없음"]


def test_cypher_fallbacks(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(llm, "chat", fake_chat(calls, route='{"route": "cypher", "intent": "none"}', cypher="NO_QUERY"))
    built = []
    rec = A.run({"id": "x"}, "q", "q", Ctx(), lambda t: ["art:1:1"], PROMPTS, {}, build=fake_build(built))
    assert rec["cypher"]["status"] == "no_query" and built[0]["units"] == ["art:1:1"] and built[0]["extra"] == []
    monkeypatch.setattr(llm, "chat", fake_chat(calls, route='{"route": "cypher", "intent": "none"}', cypher="MATCH (n) RETURN n"))
    monkeypatch.setattr(C, "execute", lambda d, q, p, t, n: {"status": "timeout", "rows": [], "n_rows": 0})
    rec = A.run({"id": "x"}, "q", "q", Ctx(), lambda t: ["art:1:1"], PROMPTS, {}, build=fake_build([]))
    assert rec["cypher"]["status"] == "timeout" and rec["doc_status"] == "ok"


# ---------------------------------------------------------------- 파일 모드


def entry(id_, question="질문", doc_status="ok", src="main", answer_status="ok", text="[art:1:7] 본문"):
    doc = None if doc_status != "ok" else {"units": ["art:1:7"], "ids": ["art:1:7"], "text": text}
    return {"id": id_, "split": "dev", "set": src, "input": "headline", "question": question, "doc_status": doc_status,
            "answer_status_4b": answer_status, "subgraph_doc": doc}


def write_file(tmp_path, name, rows):
    p = tmp_path / name
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return str(p)


def test_file_mode_messages_match_build_run(monkeypatch, tmp_path) -> None:
    calls = []
    monkeypatch.setattr(llm, "chat", fake_chat(calls))
    built = []
    rec = A.run({"id": "dev:t1:000"}, "질문", "질문", Ctx(), lambda t: ["art:1:7"], PROMPTS, {}, build=fake_build(built))
    path = write_file(tmp_path, "dev_main.jsonl", [{**entry("dev:t1:000"), "subgraph_doc": rec["subgraph_doc"]}])
    calls2 = []
    monkeypatch.setattr(llm, "chat", fake_chat(calls2))
    ctx = Ctx({"subgraph_files": {"dev_main": path}})
    out = A.run_from_file({"id": "dev:t1:000", "split": "dev"}, "질문", ctx, "ANSWER")
    assert (calls2[0]["system"], calls2[0]["user"]) == (calls[-1]["system"], calls[-1]["user"])
    assert out["status"] == "ok" and out["subgraph"] == rec["subgraph"] and out["file_key"] == "dev_main"
    assert calls2[0]["max_tokens"] == 777 and calls2[0]["timeout"] == 123


def test_file_mode_inherits_only_missing_document(monkeypatch, tmp_path) -> None:
    calls = []
    monkeypatch.setattr(llm, "chat", fake_chat(calls))
    path = write_file(tmp_path, "dev_main.jsonl", [
        entry("dev:a:1", doc_status="route_format_error"),
        entry("dev:a:2", answer_status="truncated"),         # 4B 답변이 잘렸어도 문서가 있으면 자기 모델로 답한다
        entry("dev:a:3", text=""),                             # refuse 경로의 빈 문서는 정상 호출
    ])
    ctx = Ctx({"subgraph_files": {"dev_main": path}, "backend": "local"})
    r1 = A.run_from_file({"id": "dev:a:1", "split": "dev"}, "질문", ctx, "ANSWER")
    assert r1["status"] == "format_error" and r1["inherited"] is True and calls == []
    r2 = A.run_from_file({"id": "dev:a:2", "split": "dev"}, "질문", ctx, "ANSWER")
    r3 = A.run_from_file({"id": "dev:a:3", "split": "dev"}, "질문", ctx, "ANSWER")
    assert r2["status"] == "ok" and r3["status"] == "ok" and len(calls) == 2
    assert calls[1]["user"] == "질문: 질문\n\n근거:\n"
    assert A.inherited_record(entry("x", doc_status="route_format_error"), "api")["backend"] == "api"


def test_file_mode_mismatch_stops(tmp_path) -> None:
    path = write_file(tmp_path, "dev_main.jsonl", [entry("dev:a:1")])
    ctx = Ctx({"subgraph_files": {"dev_main": path}})
    with pytest.raises(ValueError, match="question"):
        A.run_from_file({"id": "dev:a:1", "split": "dev"}, "다른 질문", ctx, "ANSWER")
    with pytest.raises(ValueError, match="없다"):
        A.run_from_file({"id": "dev:a:9", "split": "dev"}, "질문", ctx, "ANSWER")
    with pytest.raises(ValueError, match="키가 없다"):
        A.run_from_file({"id": "test:a:1", "split": "test"}, "질문", ctx, "ANSWER")
    bad = write_file(tmp_path, "dev_refusal.jsonl", [entry("dev:refusal:x:1", src="main")])
    with pytest.raises(ValueError, match="set"):
        A.run_from_file({"id": "dev:refusal:x:1", "split": "dev"}, "질문", Ctx({"subgraph_files": {"dev_refusal": bad}}), "ANSWER")


def test_item_set_and_keys(tmp_path) -> None:
    assert A.item_set({"id": "dev:t1:000"}) == "main"
    assert A.item_set({"id": "dev:refusal:other:000"}) == "refusal"
    assert A.item_set({"id": "dev:t1:000:c", "orig_id": "dev:t1:000"}) == "colloquial"
    assert A.file_key("test", "main") == "test_main" and A.file_key("dev", "main", "unmasked") == "dev_main_unmasked"
    a = write_file(tmp_path, "dev_main.jsonl", [entry("dev:a:1", question="가림")])
    b = write_file(tmp_path, "dev_main_unmasked.jsonl", [{**entry("dev:a:1", question="원문"), "input": "unmasked"}])
    ctx = Ctx({"subgraph_files": {"dev_main": a, "dev_main_unmasked": b}})
    assert A.resolve_entry(ctx.cfg["subgraph_files"], {"id": "dev:a:1", "split": "dev"}, "원문", ctx.cache)[0] == "dev_main_unmasked"
    assert A.resolve_entry(ctx.cfg["subgraph_files"], {"id": "dev:a:1", "split": "dev"}, "가림", ctx.cache)[0] == "dev_main"


# ---------------------------------------------------------------- systems.answer 분기


def test_systems_answer_file_mode_skips_normalization_check(monkeypatch, tmp_path) -> None:
    calls = []
    monkeypatch.setattr(llm, "chat", fake_chat(calls))
    path = write_file(tmp_path, "dev_main.jsonl", [entry("dev:a:1")])
    ctx = Ctx({"subgraph_files": {"dev_main": path}, "answer_prompt_file": "configs/prompts/answer.md"})
    ctx.cache["pipeline"] = {"normalize_position": "before_route"}   # before_route인데 query_normalizer 없음: 파일 모드는 통과
    out = systems.answer({"id": "dev:a:1", "split": "dev"}, "질문", ctx, "answer")
    assert out["status"] == "ok" and calls[0]["system"] == (ROOT / "configs/prompts/answer.md").read_text(encoding="utf-8")
    ctx2 = Ctx({"subgraph_files": {"dev_main": path}, "answer_prompt_file": "configs/prompts/answer.md", "query_normalizer": True})
    with pytest.raises(ValueError, match="query_normalizer"):
        systems.answer({"id": "dev:a:1", "split": "dev"}, "질문", ctx2, "answer")


def test_systems_retrieval_override() -> None:
    ctx = Ctx({"retrieval": "bm25"})
    ctx.cache["pipeline"] = {"answer": {"retrieval": "graph"}}
    with pytest.raises(ValueError, match="retrieval"):
        systems._retrieve_fn(ctx)
