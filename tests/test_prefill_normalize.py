"""scripts/prefill_normalize.py: 채움 · 보고 · 검증, 종료 코드(폴백 5% 관문은 dev만), 저장소에 파일을 만들지 않음."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))
import prefill_normalize as P  # noqa: E402
from mfds.pipeline import normalize as N  # noqa: E402


class FakeResp:
    def __init__(self, content="공문서체 질문입니까?", finish="stop", status=200):
        self.status_code = status
        self._d = {"choices": [{"message": {"content": content}, "finish_reason": finish}]}

    def json(self):
        return self._d


@pytest.fixture
def env(tmp_path, monkeypatch):
    (tmp_path / "p.md").write_text("프롬프트", encoding="utf-8")
    (tmp_path / "d.tsv").write_text("uid\tko_name\tsource_en\ning:warfarin\t와파린\tW\n", encoding="utf-8")
    monkeypatch.setattr(N, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(N, "DICT_TSV", tmp_path / "d.tsv")
    st = {"calls": [], "behave": lambda text: FakeResp()}

    def post(url, json=None, timeout=None):
        text = json["messages"][1]["content"].rsplit("질문: ", 1)[1]
        st["calls"].append(text)
        r = st["behave"](text)
        if isinstance(r, Exception):
            raise r
        return r

    import requests
    monkeypatch.setattr(requests, "post", post)
    st["cfg"] = {"query_normalizer": True, "normalizer_server": "http://x:1", "normalizer_model": "m" * 64,
                 "normalizer_temperature": 0, "normalizer_max_tokens": 256, "normalizer_cache_only": True,
                 "normalizer_prompt": str(tmp_path / "p.md"), "task": "cypher"}
    st["items"] = [({"id": f"c{i}", "orig_id": f"o{i}"}, f"원문 질문 [{i}]") for i in range(20)]
    return st


def test_fill_covers_every_item_and_ignores_cache_only_in_original(env) -> None:
    r = P.fill(env["cfg"], env["items"])                  # 원본 cfg는 cache_only가 참 — 사본에서만 거짓
    assert r == {"done": 20, "errors": []} and len(env["calls"]) == 20
    assert env["cfg"]["normalizer_cache_only"] is True
    assert P.fill(env["cfg"], env["items"])["done"] == 20 and len(env["calls"]) == 20   # 두 번째는 캐시 적중


def test_fill_collects_server_errors_and_continues(env) -> None:
    import requests
    env["behave"] = lambda t: requests.ConnectionError("down") if "[3]" in t or "[7]" in t else FakeResp()
    r = P.fill(env["cfg"], env["items"])
    assert r["done"] == 18 and r["errors"] == ["c3", "c7"]


def test_fill_propagates_code_bugs(env) -> None:
    cfg = {k: v for k, v in env["cfg"].items() if k != "normalizer_max_tokens"}
    with pytest.raises(KeyError):
        P.fill(cfg, env["items"])


def test_report_counts_fallback_from_cache_field_only(env) -> None:
    # c0: 입력을 그대로 돌려준 정상 결과(폴백 아님), c1: 형식 오류로 폴백
    env["behave"] = lambda t: FakeResp(t) if "[0]" in t else (FakeResp("", "stop") if "[1]" in t else FakeResp())
    P.fill(env["cfg"], env["items"])
    rep = P.report(env["cfg"], env["items"] + [({"id": "extra", "orig_id": "o9"}, "캐시에 없는 문항")])
    assert rep["n"] == 21 and rep["cached"] == 20 and rep["missing"] == 1
    assert rep["fallback"] == ["c1"] and rep["fallback_reasons"] == {"empty": 1}
    assert len(env["calls"]) == 20                         # 보고는 서버를 부르지 않는다


def test_verify_counts_cachemiss_without_calling_server(env) -> None:
    P.fill(env["cfg"], env["items"][:15])
    n = len(env["calls"])
    r = P.verify(env["cfg"], env["items"])
    assert r["ok"] == 15 and r["miss"] == ["c15", "c16", "c17", "c18", "c19"]
    assert len(env["calls"]) == n                          # cache_only가 꺼진 config여도 검증은 서버로 새지 않는다
    assert P.verify({**env["cfg"], "normalizer_cache_only": False}, env["items"])["ok"] == 15


def _cfg_file(env, tmp_path, name="c.yaml", **extra):
    import yaml
    cfg = {**env["cfg"], **extra}
    p = tmp_path / name
    p.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return str(p)


def test_main_exit_codes(env, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(P, "select_items", lambda ev, split, task: env["items"])
    monkeypatch.setattr(P, "model_check", lambda cfg: None)
    cfgp = _cfg_file(env, tmp_path)
    # 폴백 없음 → 0
    assert P.main(["--config", cfgp, "--task", "cypher", "--split", "dev"]) == 0
    # dev: 폴백 비율 5% 초과 → 2(동결 전 관문), test: 같은 상황에서도 보고만 하고 0
    env["behave"] = lambda t: FakeResp("", "stop") if ("[1]" in t or "[2]" in t) else FakeResp()
    monkeypatch.setattr(N, "CACHE_DIR", tmp_path / "cache2")
    assert P.main(["--config", cfgp, "--task", "cypher", "--split", "dev"]) == 2
    monkeypatch.setattr(N, "CACHE_DIR", tmp_path / "cache3")
    assert P.main(["--config", cfgp, "--task", "cypher", "--split", "test"]) == 0
    # 서버 오류 → 1(dev · test 모두)
    import requests
    monkeypatch.setattr(N, "CACHE_DIR", tmp_path / "cache4")
    env["behave"] = lambda t: requests.ConnectionError("down") if "[5]" in t else FakeResp()
    assert P.main(["--config", cfgp, "--task", "cypher", "--split", "test"]) == 1


def test_main_report_and_verify_modes_do_not_need_a_server(env, tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(P, "select_items", lambda ev, split, task: env["items"])
    monkeypatch.setattr(P, "model_check", lambda cfg: None)
    cfgp = _cfg_file(env, tmp_path)
    assert P.main(["--config", cfgp, "--task", "cypher", "--split", "test"]) == 0
    n = len(env["calls"])
    assert P.main(["--config", cfgp, "--task", "cypher", "--split", "dev", "--report"]) == 0
    assert P.main(["--verify-config", cfgp, "--split", "test"]) == 0
    out = capsys.readouterr().out
    assert "CacheMiss 0" in out and len(env["calls"]) == n
    # 캐시를 비우면 검증은 1
    monkeypatch.setattr(N, "CACHE_DIR", tmp_path / "empty")
    assert P.main(["--verify-config", cfgp, "--split", "test"]) == 1


def test_main_rejects_config_without_normalizer(env, tmp_path) -> None:
    cfg = {k: v for k, v in env["cfg"].items() if k != "query_normalizer"}
    import yaml
    p = tmp_path / "raw.yaml"
    p.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    with pytest.raises(SystemExit):
        P.main(["--config", str(p), "--task", "cypher"])
    with pytest.raises(SystemExit):
        P.main(["--verify-config", str(p)])


def test_select_items_uses_run_select_and_question(monkeypatch) -> None:
    import run as R
    seen = {}

    def fake_select(ev, split, task, src, inp, sys_types):
        seen["args"] = (split, task, src, inp, sys_types)
        return [{"id": "a", "orig_id": "o", "question": "질문 A"}], {"T2"}

    monkeypatch.setattr(R, "select", fake_select)
    got = P.select_items(Path("ev"), "dev", "retrieval")
    assert got == [({"id": "a", "orig_id": "o", "question": "질문 A"}, "질문 A")]
    assert seen["args"] == ("dev", "retrieval", "colloquial", "headline", None)


@pytest.mark.skipif(not (ROOT / "eval" / "evalset" / "v1-r1" / "colloquial" / "dev.jsonl").exists(), reason="평가셋 없음")
def test_select_items_real_dev_counts_match_run_records() -> None:
    ev = ROOT / "eval" / "evalset" / "v1-r1"
    assert len(P.select_items(ev, "dev", "cypher")) == 90          # T2 30 · T4(M4는 해결분) 30 · T6 10 · T5 20 (12-02 실행 레코드 수)
    assert len(P.select_items(ev, "dev", "retrieval")) == 140
    assert len(P.select_items(ev, "dev", "answer")) == 178


def test_prefill_script_does_not_write_into_repo(env, tmp_path, monkeypatch) -> None:
    before = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    monkeypatch.setattr(P, "select_items", lambda ev, split, task: env["items"])
    monkeypatch.setattr(P, "model_check", lambda cfg: None)
    P.main(["--config", _cfg_file(env, tmp_path), "--task", "cypher", "--split", "dev"])
    after = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    assert before == after
