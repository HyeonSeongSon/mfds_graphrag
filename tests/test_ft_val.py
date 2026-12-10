"""어댑터 B 내부 검증 도구(scripts/ft_val.py) 테스트. 서버 · DB는 가짜, 네트워크는 막는다."""

import json
import re
import sys
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))

import cypher_exec as C  # noqa: E402
import ft_data as D  # noqa: E402
import ft_val as V  # noqa: E402
import run as R  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("테스트에서 네트워크 호출 금지")
    monkeypatch.setattr(urllib.request, "urlopen", blocked)


def ok(rows, over=False):
    return {"status": "ok", "rows": rows, "n_rows": len(rows), "over_limit": over}


# ---------------------------------------------------------------- 반환 종류 표


def test_return_kind_matches_spec_and_base():
    spec = {it["name"]: it["kind"] for it in D.load_spec()["intents"]}
    want = {k: ("none" if v == "none" else v) for k, v in spec.items()}
    assert V.RETURN_KIND == want
    p = D.OUT / "base_paraphrase.jsonl"
    if not p.exists():
        pytest.skip("base 없음")
    for r in D.read_jsonl(p):
        k, cy = V.RETURN_KIND[r["intent"]], r["cypher"]
        if k == "count":
            assert re.search(r"AS n\s*$", cy)
        elif k == "list":
            assert re.search(r"AS uid\s+LIMIT 200\s*$", cy)
        elif k == "t2":
            assert "AS ing_a" in cy and "AS verdict" in cy
        else:
            assert cy == C.NO_QUERY


def test_limits_and_prompt_same_as_eval():
    assert V.LIMITS == R.DEFAULT_LIMITS["local"]
    assert V.system_prompt().encode("utf-8") == (ROOT / "configs" / "prompts" / "text2cypher_head.md").read_bytes().decode(
        "utf-8").encode("utf-8")


# ---------------------------------------------------------------- 정규형


def test_list_norm_order_dup_extra_and_other_kinds():
    gold = [{"uid": "art:1:2"}, {"uid": "art:1:3"}]
    pref = V.prefixes("article_text", gold)
    assert pref == ("art:",)
    want = V.norm("article_text", gold, pref)
    same_rows = [{"x": "art:1:3", "name": "제3조"}, {"x": "art:1:2"}, {"x": "art:1:2"}, {"y": "law:001"}]
    assert V.same("article_text", V.norm("article_text", same_rows, pref), want)
    extra = same_rows + [{"x": "art:1:9"}]
    assert not V.same("article_text", V.norm("article_text", extra, pref), want)


def test_count_norm():
    assert V.norm("dispositions_count_by_industry", [{"n": 7}]) == 7
    assert V.norm("dispositions_count_by_industry", [{"n": 7, "m": 2}]) is None
    assert V.norm("dispositions_count_by_industry", [{"x": "a"}]) is None
    assert V.same("t6_delegated_count", 3, 3.0)


def test_t2_norm_verdict_column_optional():
    rows = [{"ing_a": "ing:a", "ing_b": "ing:b", "rule_ids": ["dur:1"]}]
    assert V.norm(V.C.T2, rows)["verdict"] == "금기"
    neg = [{"ing_a": "ing:a", "ing_b": "ing:b", "verdict": "해당없음", "rule_ids": []}]
    assert V.norm(V.C.T2, neg) == {"ings": ["ing:a", "ing:b"], "verdict": "해당없음", "rules": []}
    both = [{"v": "금기"}, {"v": "해당없음"}]
    assert V.norm(V.C.T2, both) is None


@pytest.mark.parametrize("intent,rows", [
    ("m1_delegated_articles", [{"uid": "art:2:1"}, {"uid": "art:2:5", "n": "제5조"}]),
    ("m2_case_ref_delegated", [{"t": {"uid": "art:3:1", "labels": ["Article"]}}]),
    ("t6_dispositions_by_article", [{"n": 4}]),
    ("t6_pair_rules_by_ingredient", [{"n": 4, "k": 1}]),
    ("t2_pair_contraindication", [{"ing_a": "ing:a", "ing_b": "ing:b", "verdict": "금기", "rule_ids": ["dur:9"]}]),
])
def test_same_as_extract_for_eval_intents(intent, rows):
    pref = V.prefixes(intent, rows)
    assert V.norm(intent, rows, pref) == C.extract(intent, rows)


# ---------------------------------------------------------------- 판정


GOLD = [{"uid": "art:1:2"}]


@pytest.mark.parametrize("target,output,finish,mex,reason", [
    ("NO_QUERY", "NO_QUERY", "stop", None, "match"),
    ("NO_QUERY", "MATCH (a) RETURN a.uid", "stop", None, "missed_no_query"),
    ("MATCH x", "```\nNO_QUERY\n```", "stop", None, "false_no_query"),
    ("MATCH x", "MATCH (a", "length", None, "truncated"),
    ("MATCH x", "MATCH (a", "stop", {"status": "syntax_error", "rows": [], "over_limit": False}, "exec_syntax_error"),
    ("MATCH x", "MATCH y", "stop", ok([{"uid": "art:1:2"}]), "match"),
    ("MATCH x", "MATCH y", "stop", ok([{"uid": "art:1:3"}]), "wrong_result"),
])
def test_judge_reasons(target, output, finish, mex, reason):
    j = V.judge("article_text", target, GOLD if target != "NO_QUERY" else None, output, finish, mex)
    assert j["reason"] == reason


def test_judge_over_limit_counted_but_first_200_judged():
    j = V.judge("article_text", "MATCH x", GOLD, "MATCH y", "stop", ok([{"uid": "art:1:2"}] * 200, over=True))
    assert j["reason"] == "match" and j["over_limit"] is True


def test_judge_count_no_answer():
    j = V.judge("dispositions_count_by_industry", "MATCH x", [{"n": 3}], "MATCH y", "stop", ok([{"a": 1, "b": 2}]))
    assert j["reason"] == "no_answer"


# ---------------------------------------------------------------- 정답 대조


def test_check_gold_list_count_t2():
    V.check_gold("article_text", ok([{"uid": "art:1:2"}, {"uid": "art:1:3"}]), {"n": 2}, "r")
    V.check_gold("dispositions_count_by_industry", ok([{"n": 5}]), {"n": 5}, "r")
    neg = ok([{"ing_a": "ing:a", "ing_b": "ing:b", "verdict": "해당없음", "rule_ids": []}])
    V.check_gold(V.C.T2, neg, {"verdict": "해당없음", "n": 0}, "r")          # t2 음성: 1행 · n 0
    with pytest.raises(SystemExit, match="원문의 답"):
        V.check_gold("article_text", ok([{"uid": "art:1:2"}]), {"n": 2}, "r")
    with pytest.raises(SystemExit, match="원문의 답"):
        V.check_gold(V.C.T2, neg, {"verdict": "금기", "n": 1}, "r")
    with pytest.raises(SystemExit, match="정답 실행 실패"):
        V.check_gold("article_text", {"status": "timeout", "rows": [], "n_rows": 0}, {"n": 1}, "r")


# ---------------------------------------------------------------- 어댑터 · 이어 돌리기 · 요약


def test_check_adapters(tmp_path):
    lora = tmp_path / "m" / "lora-f16.gguf"
    mixed = str(lora).replace("\\", "/")
    assert V.check_adapters([{"id": 0, "path": mixed, "scale": 1.0}], lora)["scale"] == 1.0
    with pytest.raises(SystemExit, match="경로"):
        V.check_adapters([{"path": str(tmp_path / "other.gguf"), "scale": 1.0}], lora)
    with pytest.raises(SystemExit, match="scale"):
        V.check_adapters([{"path": str(lora), "scale": 0.5}], lora)
    with pytest.raises(SystemExit, match="정확히 하나"):
        V.check_adapters([], lora)
    with pytest.raises(SystemExit, match="정확히 하나"):
        V.check_adapters([{"path": str(lora), "scale": 1}] * 2, lora)
    assert V.check_adapters([], None)["mode"] == "base_only"
    with pytest.raises(SystemExit, match="no-lora"):
        V.check_adapters([{"path": str(lora), "scale": 1}], None)


def test_load_done_rejects_changed_hashes(tmp_path):
    p = tmp_path / "v.jsonl"
    h = {"train_final": "a", "lora": "b", "ft_val": "c"}
    D.append_jsonl(p, [{"id": "x", "hashes": h}])
    assert set(V.load_done(p, h)) == {"x"}
    for k in h:
        with pytest.raises(SystemExit, match="해시"):
            V.load_done(p, {**h, k: "zz"})


def test_out_paths_smoke_outside_git():
    rows, summ = V.out_paths("smoke")
    assert summ.parent == D.OUT and rows.parent == D.OUT
    assert V.out_paths("a")[1].parent == ROOT / "eval"


def run_env(monkeypatch, tmp_path, outputs):
    """가짜 데이터 · 서버 · DB로 cmd_run을 돌릴 준비."""
    out = tmp_path / "ft"
    out.mkdir()
    monkeypatch.setattr(D, "OUT", out)
    monkeypatch.setattr(V, "BASE", out / "base.jsonl")
    secret = "비밀위반문구"
    base = [{"id": "article_text:1", "intent": "article_text", "answer": {"n": 1}},
            {"id": "no_query:1", "intent": "no_query", "answer": {}}]
    D.write_jsonl(out / "base.jsonl", base)
    data = [{"id": "article_text:1", "intent": "article_text", "question": f"'{secret}' 제1조", "split": "val",
             "target": "MATCH (a) RETURN DISTINCT a.uid AS uid LIMIT 200", "source": "original",
             "orig_id": "article_text:1", "typo": None},
            {"id": "no_query:1", "intent": "no_query", "question": "날씨", "split": "val", "target": "NO_QUERY",
             "source": "paraphrase", "orig_id": "no_query:1", "typo": {"pos": 0}},
            {"id": "t", "intent": "no_query", "question": "학습행", "split": "train", "target": "NO_QUERY",
             "source": "original", "orig_id": "no_query:1", "typo": None}]
    D.write_jsonl(out / "train_final.jsonl", data)
    lora = tmp_path / "lora.gguf"
    lora.write_bytes(b"x")
    calls = []

    def fake_get(server, path):
        return [{"path": str(lora), "scale": 1.0}] if path == "/lora-adapters" else {"data": [{"id": "q4"}]}

    def fake_chat(server, system, user):
        calls.append(user)
        return {"choices": [{"finish_reason": "stop", "message": {"content": outputs[user]}}], "usage": {}}

    def fake_exec(drv, text, params=None, timeout=None, limit=None):
        return ok([{"uid": "art:1:1"}]) if "RETURN" in text else {"status": "syntax_error", "rows": [], "n_rows": 0}

    monkeypatch.setattr(V, "_get", fake_get)
    monkeypatch.setattr(V, "chat", fake_chat)
    monkeypatch.setattr(V.C, "execute", fake_exec)
    monkeypatch.setattr(V.D.F, "driver", lambda: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(V, "graph_hash", lambda: "e7e6810aa821")
    args = SimpleNamespace(tag="smoke", lora=str(lora), no_lora=False, server="s", data=str(out / "train_final.jsonl"),
                           limit=None)
    return args, calls, secret, out


def test_cmd_run_summary_resume_and_no_text(monkeypatch, tmp_path):
    outputs = {"'비밀위반문구' 제1조": f"MATCH (a {{v:'비밀위반문구'}}) RETURN a.uid", "날씨": "NO_QUERY"}
    args, calls, secret, out = run_env(monkeypatch, tmp_path, outputs)
    V.cmd_run(args)
    summ = json.loads((out / "ft_val_smoke.json").read_text(encoding="utf-8"))
    assert summ["n"] == 2 and summ["match"] == 2 and summ["exact_match"] == 1.0
    assert summ["by_source"] == {"original": {"n": 1, "match": 1}, "typo": {"n": 1, "match": 1}}
    assert secret not in json.dumps(summ, ensure_ascii=False)
    assert len(calls) == 2
    V.cmd_run(args)                     # 이어 돌리기: 받은 id는 건너뜀
    assert len(calls) == 2
