"""scripts/subgraph_file.py: id 집합 대조(run.select 재호출, partial은 보지 않음), error 문항 멈춤, doc_status · answer_status_4b 분리,
--amendment 대조, 파일 이름 키, 결정적 내용. 평가셋은 가짜 문항으로 바꿔 끼운다."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import subgraph_file as SF  # noqa: E402

ITEMS = [{"id": "dev:t1:000", "question": "가림 질문", "question_unmasked": "원문 질문"},
         {"id": "dev:t1:001", "question": "둘째", "question_unmasked": "둘째 원문"}]
DOC = {"units": ["art:1:7"], "ids": ["art:1:7"], "text": "[art:1:7] 본문"}


def rec(id_, status="ok", doc_status="ok"):
    return {"id": id_, "status": status, "doc_status": doc_status, "subgraph_doc": DOC if doc_status == "ok" else None,
            "route": {"route": "search" if doc_status == "ok" else None}}


def setup(tmp_path, monkeypatch, recs, meta=None, items=ITEMS):
    monkeypatch.setattr(SF.R, "select", lambda ev, split, task, src, inp, t: (list(items), {"T1"}))
    run = tmp_path / "dev.jsonl"
    run.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    m = {"task": "answer", "system": "answer", "config": {}, "finished": "t", "stopped": False, "partial": True,
         "split": "dev", "set": "main", "input": "headline", "evalset": "eval/evalset/v1-r1",
         "hash_files": {"configs/prompts/answer.md": "a" * 64}, "prompt_sha256": "b" * 64, "git_dirty": 0, **(meta or {})}
    (tmp_path / "dev.meta.json").write_text(json.dumps(m), encoding="utf-8")
    return run


def test_export_rows_and_counts(tmp_path, monkeypatch) -> None:
    run = setup(tmp_path, monkeypatch, [rec("dev:t1:001", status="truncated"), rec("dev:t1:000", "format_error", "route_format_error")])
    name, data, cnt = SF.build(run)
    assert name == "dev_main.jsonl"
    rows = [json.loads(x) for x in data.decode("utf-8").splitlines()]
    assert [r["id"] for r in rows] == ["dev:t1:000", "dev:t1:001"]               # id 순
    assert rows[0]["doc_status"] == "route_format_error" and rows[0]["subgraph_doc"] is None
    assert rows[1]["doc_status"] == "ok" and rows[1]["answer_status_4b"] == "truncated" and rows[1]["subgraph_doc"] == DOC
    assert rows[0]["question"] == "가림 질문" and rows[0]["set"] == "main" and rows[0]["input"] == "headline"
    assert cnt["total"] == 2 and cnt["doc_status:ok"] == 1 and cnt["answer_status_4b:truncated"] == 1
    assert SF.build(run)[1] == data                                               # 결정적(partial true여도 통과)


def test_export_input_variant_name(tmp_path, monkeypatch) -> None:
    run = setup(tmp_path, monkeypatch, [rec("dev:t1:000"), rec("dev:t1:001")], {"input": "unmasked"})
    name, data, _ = SF.build(run)
    assert name == "dev_main_unmasked.jsonl" and json.loads(data.decode().splitlines()[0])["question"] == "원문 질문"


@pytest.mark.parametrize("recs,meta,msg", [
    ([rec("dev:t1:000")], None, "id 집합"),                                       # 빠진 문항
    ([rec("dev:t1:000"), rec("dev:t1:001"), rec("dev:t1:002")], None, "id 집합"),   # 남는 문항
    ([rec("dev:t1:000"), rec("dev:t1:001", status="error")], None, "error"),       # 인프라 실패는 상속하지 않음
    ([rec("dev:t1:000"), rec("dev:t1:001")], {"finished": None}, "끝나지"),
    ([rec("dev:t1:000"), rec("dev:t1:001")], {"stopped": True}, "끝나지"),
    ([rec("dev:t1:000"), rec("dev:t1:001")], {"config": {"subgraph_files": {"x": "y"}}}, "파일 모드"),
    ([rec("dev:t1:000"), {"id": "dev:t1:001", "status": "ok"}], None, "doc_status"),   # 최소판 기록
])
def test_export_stops(tmp_path, monkeypatch, recs, meta, msg) -> None:
    run = setup(tmp_path, monkeypatch, recs, meta)
    with pytest.raises(SystemExit, match=msg):
        SF.build(run)


def test_amendment_check(tmp_path, monkeypatch) -> None:
    run = setup(tmp_path, monkeypatch, [rec("dev:t1:000"), rec("dev:t1:001")])
    ok = lambda: [{"id": 17, "content": "answer.md " + "a" * 12 + " route " + "b" * 12}]  # noqa: E731
    SF.build(run, 17, ok)
    with pytest.raises(SystemExit, match="해시가 없다"):
        SF.build(run, 17, lambda: [{"id": 17, "content": "a" * 12}])
    with pytest.raises(SystemExit, match="항목 18"):
        SF.build(run, 18, ok)
    run2 = setup(tmp_path, monkeypatch, [rec("dev:t1:000"), rec("dev:t1:001")], {"git_dirty": 2})
    with pytest.raises(SystemExit, match="git_dirty"):
        SF.build(run2, 17, ok)


def test_cli_export_and_verify(tmp_path, monkeypatch, capsys) -> None:
    run = setup(tmp_path, monkeypatch, [rec("dev:t1:000"), rec("dev:t1:001")])
    SF.main(["export", "--run", str(run), "--out-dir", str(tmp_path / "out")])
    f = tmp_path / "out" / "dev_main.jsonl"
    assert f.exists()
    SF.main(["verify", "--file", str(f), "--run", str(run)])
    assert "같음" in capsys.readouterr().out
    f.write_text(f.read_text(encoding="utf-8").replace("본문", "바뀜"), encoding="utf-8")
    with pytest.raises(SystemExit):
        SF.main(["verify", "--file", str(f), "--run", str(run)])
