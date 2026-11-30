"""평가 실행 틀(eval/run.py): 이어서 실행 · 재시도 · 멈춤 · redo · 문항 고르기 · 옆 파일 · test 가드. 합성 평가셋만 쓴다."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT))
import run as R  # noqa: E402
import score as S  # noqa: E402


def wl(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def case(i: str, t: str = "T1") -> dict:
    return {"id": i, "type": t, "intent": None, "split": i.split(":")[0], "question": "q", "question_unmasked": "u",
            "question_law_masked": "m", "slots": {}, "meta": {"answer_deleted": "none"},
            "answer": {"uids": ["art:1:2"], "deleted": [], "refs": ["art:1:2"]}}


def slot(i: str, t: str, intent: str) -> dict:
    return {"id": i, "type": t, "intent": intent, "split": i.split(":")[0], "question": "q", "slots": {}, "meta": {},
            "answer": {"uids": ["art:1:3"]}}


@pytest.fixture()
def ev(tmp_path: Path) -> Path:
    d = tmp_path / "ev"
    for sp in ("dev", "test"):
        wl(d / f"{sp}.jsonl", [case(f"{sp}:t1:0"), case(f"{sp}:t3:0", "T3"), case(f"{sp}:t1:1"), case(f"{sp}:t1:2"),
                               slot(f"{sp}:m1:0", "T4-M1", "m1_delegated_articles"),
                               slot(f"{sp}:m4:0", "T4-M4", "m4_citing_articles"),
                               slot(f"{sp}:m4:1", "T4-M4", "m4_citing_articles")])
    wl(d / "refusal.jsonl", [{"id": f"{sp}:refusal:{k}", "type": "T5", "split": sp, "question": "q", "intent": None,
                              "meta": {"kind": "out_of_scope"}, "slots": {}, "answer": {"refuse": True}}
                             for sp in ("dev", "test") for k in range(2)])
    (d / "m4_resolved_t2c.json").write_text(json.dumps({"test": [{"id": "test:m4:0", "answer": []}],
                                                        "dev": [{"id": "dev:m4:0", "answer": []}]}), encoding="utf-8")
    wl(d / "colloquial" / "dev.jsonl", [{"id": "dev:t1:0:c", "orig_id": "dev:t1:0", "type": "T1", "group": "t1t3t7",
                                         "split": "dev", "question": "c", "slots": {}, "answer": case("x")["answer"]}])
    return d


def cfg(tmp_path: Path, system: str = "fake", task: str = "retrieval", extra: str = "") -> Path:
    p = tmp_path / f"{system}_{task}.yaml"
    p.write_text(f"task: {task}\nsystem: {system}\nbackend: local\n{extra}", encoding="utf-8")
    return p


class Fake:
    def __init__(self, fail: dict[str, int] | None = None) -> None:
        self.fail, self.calls = fail or {}, []

    def __call__(self, item, text, ctx, task):
        self.calls.append(item["id"])
        if self.fail.get(item["id"], 0) > 0:
            self.fail[item["id"]] -= 1
            raise R.ExecError("서버 오류")
        return {"ranked": ["art:1:2"]} if task == "retrieval" else {"status": "ok", "answer": {}, "subgraph": []}


def use(monkeypatch, fake: Fake, tasks=("retrieval", "answer"), types=None) -> None:
    monkeypatch.setitem(R.SYSTEMS, "fake", R.System(set(tasks), types, fake))
    monkeypatch.setattr(R, "git_state", lambda: ("abc", 2))


def go(c: Path, ev: Path, out: Path, *extra: str, split: str = "dev") -> None:
    R.main(["--config", str(c), "--split", split, "--evalset", str(ev), "--out", str(out), *extra])


def test_resume_and_meta(tmp_path, ev, monkeypatch) -> None:
    fake = Fake()
    use(monkeypatch, fake, types={"T1", "T3", "T7"})
    out = tmp_path / "r" / "dev.jsonl"
    go(cfg(tmp_path), ev, out, "--limit", "2")
    meta = json.loads(S.meta_path(out).read_text(encoding="utf-8"))
    assert meta["partial"] and meta["types"] == ["T1", "T3", "T7"] and meta["git_dirty"] == 2
    assert meta["limits"]["retries"] == 2 and meta["limits"]["timeout_s"] == 300
    go(cfg(tmp_path), ev, out)
    assert len(S.read_jsonl(out)) == 4 and len(fake.calls) == 4  # 이어서: 앞 2개는 다시 돌리지 않음
    assert json.loads(S.meta_path(out).read_text(encoding="utf-8"))["partial"]  # 한 번 partial이면 남는다
    go(cfg(tmp_path), ev, out)
    assert len(fake.calls) == 4


def test_retries_and_error(tmp_path, ev, monkeypatch) -> None:
    fake = Fake({"dev:t1:0": 2, "dev:t3:0": 5})
    use(monkeypatch, fake)
    out = tmp_path / "a.jsonl"
    go(cfg(tmp_path, task="answer"), ev, out, "--ids", "dev:t1:0", "dev:t3:0")
    recs = {r["id"]: r for r in S.read_jsonl(out)}
    assert recs["dev:t1:0"]["status"] == "ok" and recs["dev:t1:0"]["retries"] == 2
    assert recs["dev:t3:0"]["status"] == "error" and recs["dev:t3:0"]["retries"] == 2
    assert fake.calls.count("dev:t3:0") == 3  # 첫 요청 + 재시도 2


def test_consecutive_errors_stop_and_redo(tmp_path, ev, monkeypatch) -> None:
    fake = Fake({i: 99 for i in ("dev:t1:0", "dev:t3:0", "dev:t1:1")})
    use(monkeypatch, fake)
    out = tmp_path / "a.jsonl"
    c = cfg(tmp_path, task="answer")
    with pytest.raises(SystemExit, match="멈춤"):
        go(c, ev, out)
    assert len(S.read_jsonl(out)) == 3 and json.loads(S.meta_path(out).read_text(encoding="utf-8"))["stopped"]
    go(c, ev, out)  # 이어서: error는 최종 기록이라 다시 돌리지 않음
    recs = S.read_jsonl(out)
    assert sum(r["status"] == "error" for r in recs) == 3
    with pytest.raises(SystemExit, match="redo-reason"):
        go(c, ev, out, "--redo-errors")
    fake.fail = {}
    go(c, ev, out, "--redo-errors", "--redo-reason", "llama-server 다운 확인")
    recs = S.read_jsonl(out)
    assert len(recs) == len({r["id"] for r in recs}) and all(r["status"] == "ok" for r in recs)
    meta = json.loads(S.meta_path(out).read_text(encoding="utf-8"))
    assert meta["redo"][0]["n"] == 3 and (tmp_path / meta["redo"][0]["backup"]).exists()


def test_select_sets_and_inputs(ev) -> None:
    items, types = R.select(ev, "dev", "cypher", "main", "headline", None)
    assert {x["id"] for x in items} == {"dev:m1:0", "dev:m4:0"} and "T5" not in types  # 거절 없음, M4 선택분만
    items, _ = R.select(ev, "test", "cypher", "refusal", "headline", None)
    assert [x["id"] for x in items] == ["test:refusal:0", "test:refusal:1"]  # split으로 거름
    with pytest.raises(SystemExit, match="--input"):
        R.select(ev, "dev", "cypher", "refusal", "law_masked", None)
    items, types = R.select(ev, "dev", "retrieval", "main", "law_masked", None)
    assert types == {"T1", "T3", "T7"} and len(items) == 4
    assert R.question(items[0], "law_masked") == "m"
    with pytest.raises(SystemExit, match="task"):
        R.select(ev, "dev", "retrieval", "refusal", "headline", None)
    items, _ = R.select(ev, "dev", "answer", "colloquial", "headline", None)
    assert [x["id"] for x in items] == ["dev:t1:0:c"] and items[0]["meta"] == case("x")["meta"]


def test_truncated(monkeypatch, tmp_path, ev) -> None:
    ctx = R.Ctx({"prompt_file": "eval/run.py"}, R.DEFAULT_LIMITS["local"], ev)
    monkeypatch.setattr(R, "chat", lambda c, s, u: {"choices": [{"finish_reason": "length", "message": {"content": "MATCH"}}],
                                                    "usage": {"prompt_tokens": 5, "completion_tokens": 7}})
    r = R.text2cypher(slot("dev:m1:0", "T4-M1", "m1_delegated_articles"), "q", ctx, "cypher")
    assert r["status"] == "truncated" and r["tokens"] == {"prompt": 5, "completion": 7} and r["exec"] is None
    monkeypatch.setattr(R, "chat", lambda c, s, u: {"choices": [{"finish_reason": "stop",
                                                                 "message": {"content": "```\nNO_QUERY\n```"}}]})
    r = R.text2cypher(slot("dev:m1:0", "T4-M1", "m1_delegated_articles"), "q", ctx, "cypher")
    assert r["query"] == "NO_QUERY" and r["exec"] is None


def test_guard(tmp_path) -> None:
    c = cfg(tmp_path, system="text2cypher", task="cypher")
    conf = {"task": "cypher", "system": "text2cypher"}
    R.test_guard("oracle", c, conf, 5)  # 모델 없는 확인용은 늘 허용(미커밋이어도)
    R.test_guard("oracle_literal", c, conf, 5)
    with pytest.raises(SystemExit, match="frozen_amendment"):
        R.test_guard("text2cypher", c, conf, 0)
    h0 = R.config_sha256(c)
    c.write_text(c.read_text(encoding="utf-8") + "frozen_amendment: 15\n", encoding="utf-8")
    assert R.config_sha256(c) == h0  # 그 줄은 해시에서 뺀다
    conf = {**conf, "frozen_amendment": 15}
    hs = R.freeze_hashes(c, conf)
    with pytest.raises(SystemExit, match="지금 해시가 없음"):  # 옛 항목 번호(해시 없음)
        R.test_guard("text2cypher", c, conf, 0, lambda: [{"id": 15, "content": "AMENDMENTS 14 같은 옛 항목"}])
    no_run = {k: v for k, v in hs.items() if k != "eval/run.py"}
    with pytest.raises(SystemExit, match="eval/run.py"):  # run.py가 바뀌면(기록과 다르면) 거부
        R.test_guard("text2cypher", c, conf, 0, lambda: [{"id": 15, "new_hashes": no_run}])
    ok = lambda: [{"id": 15, "content": "동결", "new_hashes": hs}]  # noqa: E731
    R.test_guard("text2cypher", c, conf, 0, ok)
    with pytest.raises(SystemExit, match="미커밋"):
        R.test_guard("text2cypher", c, conf, 1, ok)


def test_main_refuses_test_without_freeze(tmp_path, ev, monkeypatch) -> None:
    use(monkeypatch, Fake())
    with pytest.raises(SystemExit, match="frozen_amendment"):
        go(cfg(tmp_path), ev, tmp_path / "t.jsonl", split="test")
