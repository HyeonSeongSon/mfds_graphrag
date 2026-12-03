"""scripts/api_answer_batch.py: 요청 본문(로컬과 같은 메시지 · 스키마, temperature 없음), 상속 문항은 요청에서 빠지고 기록은 format_error ·
inherited, 빈 문서는 요청, 응답 → 상태(ok · truncated · format_error · policy_refusal · 재시도 → error), 재시도 차례, 기록 · meta 형식.
네트워크 없이 가짜 http로 확인한다."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import api_answer_batch as B  # noqa: E402

GOOD = {"answer": "답", "citations": ["art:1:7"], "verdict": None, "number": None, "refuse": False}
DOC = {"units": ["art:1:7"], "ids": ["art:1:7"], "text": "[art:1:7] 본문"}
ITEMS = [{"id": f"dev:t1:00{i}", "split": "dev", "question": f"질문{i}"} for i in range(5)]


def ok_line(cid, content, finish="stop", refusal=None):
    return {"custom_id": cid, "response": {"status_code": 200, "body": {
        "model": "gpt-6.1-sol", "usage": {"prompt_tokens": 10, "completion_tokens": 3},
        "choices": [{"finish_reason": finish, "message": {"content": content, "refusal": refusal}}]}}}


def setup(tmp_path, monkeypatch):
    rows = [{"id": "dev:t1:000", "doc_status": "route_format_error", "subgraph_doc": None},
            {"id": "dev:t1:001", "doc_status": "ok", "subgraph_doc": {**DOC, "text": ""}},   # refuse 경로의 빈 문서
            *({"id": f"dev:t1:00{i}", "doc_status": "ok", "subgraph_doc": DOC} for i in (2, 3, 4))]
    f = tmp_path / "dev_main.jsonl"
    f.write_text("".join(json.dumps({**r, "split": "dev", "set": "main", "input": "headline",
                                     "question": f"질문{int(r['id'][-1])}", "answer_status_4b": "ok"}, ensure_ascii=False) + "\n"
                         for r in rows), encoding="utf-8")
    cfg = tmp_path / "api.yaml"
    cfg.write_text(f"task: answer\nsystem: answer\nbackend: api\nanswer_prompt_file: configs/prompts/answer.md\n"
                   f"prompt_file: configs/prompts/answer.md\nsubgraph_files:\n  dev_main: {f.as_posix()}\n", encoding="utf-8")
    ev = tmp_path / "ev"
    ev.mkdir()
    (ev / "test.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setattr(B.R, "select", lambda e, split, task, src, inp, t: (list(ITEMS), {"T1"}))
    return cfg, ev


class FakeHttp:
    def __init__(self, results):
        self.results, self.calls, self.uploads = results, [], []

    def __call__(self, method, path, data=None, ctype="application/json"):
        self.calls.append((method, path))
        if path == "/files":
            self.uploads.append([json.loads(x) for x in data.decode("utf-8").split("\r\n\r\n", 2)[2].rsplit("\r\n--", 1)[0].splitlines() if x])
            return 200, json.dumps({"id": "file-in"}).encode()
        if path == "/batches":
            return 200, json.dumps({"id": f"batch-{len(self.uploads)}"}).encode()
        if path.startswith("/batches/"):
            return 200, json.dumps({"status": "completed", "output_file_id": "file-out"}).encode()
        if path.startswith("/files/"):
            batch = self.results.pop(0)
            return 200, "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in batch).encode("utf-8")
        raise AssertionError(path)


def test_full_flow(tmp_path, monkeypatch) -> None:
    cfg, ev = setup(tmp_path, monkeypatch)
    out = tmp_path / "runs" / "dev_main.jsonl"
    st = B.prepare(cfg, "dev", "main", "headline", out, str(ev), git=lambda: ("abc", 0), guard=lambda *a: pytest.fail("dev는 가드 없음"))
    assert st["n_requests"] == 4 and list(st["inherited"]) == ["dev:t1:000"]
    req = B.request_lines(out)
    assert [r["custom_id"] for r in req] == ["dev:t1:001", "dev:t1:002", "dev:t1:003", "dev:t1:004"]   # 빈 문서도 요청
    b0 = req[0]["body"]
    assert b0["model"] == "gpt-6.1-sol" and b0["reasoning_effort"] == "low" and b0["max_completion_tokens"] == 16000
    assert "temperature" not in b0 and b0["response_format"]["json_schema"]["strict"] is True
    prompt = (ROOT / "configs/prompts/answer.md").read_text(encoding="utf-8")
    assert b0["messages"] == B.A.messages(prompt, "질문1", {**DOC, "text": ""})
    http = FakeHttp([
        [ok_line("dev:t1:001", json.dumps(GOOD)), ok_line("dev:t1:002", "{잘림", finish="length"),
         ok_line("dev:t1:003", "", refusal="거절"), {"custom_id": "dev:t1:004", "response": {"status_code": 500, "body": {}}}],
        [{"custom_id": "dev:t1:004", "error": {"code": "batch_expired"}}],
        [ok_line("dev:t1:004", "말")],
    ])
    with pytest.raises(SystemExit, match="submit"):
        B.finish(out)
    B.submit(out, http)
    with pytest.raises(SystemExit, match="fetch"):
        B.submit(out, http)
    B.fetch(out, http)
    with pytest.raises(SystemExit, match="재시도"):
        B.finish(out)
    B.submit(out, http)
    assert [r["custom_id"] for r in http.uploads[1]] == ["dev:t1:004"]          # 실패 문항만 같은 요청으로
    assert http.uploads[1][0] == req[3]
    B.fetch(out, http)
    B.submit(out, http)
    B.fetch(out, http)
    with pytest.raises(SystemExit, match="보낼 요청이 없다"):
        B.submit(out, http)
    meta = B.finish(out)
    recs = {r["id"]: r for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
    assert recs["dev:t1:000"]["status"] == "format_error" and recs["dev:t1:000"]["inherited"] is True
    assert recs["dev:t1:000"]["backend"] == "api"
    assert recs["dev:t1:001"]["status"] == "ok" and recs["dev:t1:001"]["answer"] == GOOD
    assert recs["dev:t1:002"]["status"] == "truncated" and recs["dev:t1:003"]["status"] == "policy_refusal"
    assert recs["dev:t1:004"]["status"] == "format_error" and recs["dev:t1:004"]["retries"] == 2
    assert all(r["backend"] == "api" and r["input"] == "headline" for r in recs.values())
    assert recs["dev:t1:002"]["subgraph"] == ["art:1:7"] and recs["dev:t1:001"]["response_model"] == "gpt-6.1-sol"
    assert meta["backend"] == "api" and meta["partial"] is False and meta["status_counts"]["format_error"] == 2
    assert meta["api"]["response_models"] == {"gpt-6.1-sol": 4} and len(meta["api"]["rounds"]) == 3


def test_retries_exhausted_become_error(tmp_path, monkeypatch) -> None:
    cfg, ev = setup(tmp_path, monkeypatch)
    out = tmp_path / "runs" / "x.jsonl"
    B.prepare(cfg, "dev", "main", "headline", out, str(ev), git=lambda: ("abc", 0))
    bad = lambda ids: [{"custom_id": i, "error": {"code": "server_error"}} for i in ids]  # noqa: E731
    ids = [r["custom_id"] for r in B.request_lines(out)]
    http = FakeHttp([bad(ids), bad(ids), bad(ids)])
    for _ in range(3):
        B.submit(out, http)
        B.fetch(out, http)
    with pytest.raises(SystemExit, match="보낼 요청이 없다"):
        B.submit(out, http)
    B.finish(out)
    recs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert {r["status"] for r in recs if not r.get("inherited")} == {"error"}


def test_prepare_refusals(tmp_path, monkeypatch) -> None:
    cfg, ev = setup(tmp_path, monkeypatch)
    out = tmp_path / "runs" / "y.jsonl"
    called = []
    B.prepare(cfg, "test", "main", "headline", out, str(ev), git=lambda: ("abc", 0), guard=lambda *a: called.append(a))
    assert called and called[0][0] == "answer"                                 # test면 run.py 가드를 부름
    with pytest.raises(SystemExit, match="이미"):
        B.prepare(cfg, "dev", "main", "headline", out, str(ev), git=lambda: ("abc", 0))
    bad = tmp_path / "bad.yaml"
    bad.write_text(cfg.read_text(encoding="utf-8") + "query_normalizer: true\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="파일 모드"):
        B.prepare(bad, "dev", "main", "headline", tmp_path / "z.jsonl", str(ev), git=lambda: ("abc", 0))


def test_parse_result() -> None:
    assert B.parse_result(ok_line("a", json.dumps(GOOD)))[0] == "ok"
    assert B.parse_result(ok_line("a", "x", finish="content_filter"))[0] == "policy_refusal"
    assert B.parse_result({"custom_id": "a", "error": {"code": "batch_expired"}})[0] == "retry"
    assert B.parse_result({"custom_id": "a", "response": {"status_code": 429, "body": {}}})[0] == "retry"
