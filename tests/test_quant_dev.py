"""scripts/quant_dev.py: 속도 정의 · 공유 메모리 기준값 · 자격 · 재측정 · 보류 · 선별 규칙 · 경로, 그리고 dev 설정 · 기동 스크립트."""

import json
import re
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import quant_dev as Q  # noqa: E402

RTX, IGPU = "luid_0x00000000_0x000103fa_phys_0", "luid_0x00000000_0x000115e0_phys_0"


def vram_rows(base_ad=80.0, run_ad=80.0, run_proc=None, pid=111, t_run=(10, 20), extra=()):
    """0 ~ 5초 기준 구간(기동 전), t_run 구간 측정 서버. 어댑터 두 인스턴스 중 RTX만 nvidia-smi와 맞는다."""
    rows = []
    for t in range(0, 25):
        inside = t_run[0] <= t <= t_run[1]
        smi = 4200.0 if inside else 840.0
        rows += [(float(t), "smi_used", "gpu0", smi),
                 (float(t), "adapter_dedicated", RTX, smi + 5), (float(t), "adapter_dedicated", IGPU, 0.0),
                 (float(t), "adapter_shared", RTX, run_ad if inside else base_ad),
                 (float(t), "adapter_shared", IGPU, 999.0)]
        if inside and run_proc is not None:
            rows.append((float(t), "proc_shared", f"pid_{pid}_luid_x_phys_0", run_proc))
            rows.append((float(t), "proc_shared", "pid_999_luid_x_phys_0", 500.0))   # 다른 프로세스
    rows += list(extra)
    return rows


def test_speed_definition() -> None:
    recs = [{"timings": {"predicted_n": 11, "predicted_ms": 500, "prompt_n": 100, "prompt_ms": 50, "cache_n": 3}},
            {"timings": {"predicted_n": 21, "predicted_ms": 1500, "prompt_n": 300, "prompt_ms": 150, "cache_n": 5}},
            {"status": "error"}]
    s = Q.speed(recs)
    assert s["gen_tok_s"] == pytest.approx((10 + 20) / 2000 * 1000)
    assert s["prompt_tok_s"] == pytest.approx(400 / 200 * 1000)
    assert s["cache_n"] == 8 and s["n_timed"] == 2


def test_adapter_instance_is_the_one_matching_nvidia_smi() -> None:
    rows = vram_rows()
    assert Q.pick_adapter(rows, 0.0, 5.0) == RTX


def test_baseline_only_from_first_5s_and_max_only_inside_measure_window() -> None:
    # 확인용 -lv 4 기동(6 ~ 8초)이 공유 메모리를 크게 남겨도 측정 구간 밖이라 섞이지 않는다
    extra = [(7.0, "adapter_shared", RTX, 5000.0), (7.0, "smi_used", "gpu0", 6000.0)]
    m = Q.memory_summary(vram_rows(extra=extra, run_proc=30.0), 111, 10.0, 20.0)
    assert m["adapter_shared_base_mib"] == pytest.approx(80.0)
    assert m["adapter_shared_max_mib"] == pytest.approx(80.0)
    assert m["vram_max_mib"] == pytest.approx(4200.0)
    assert m["proc_shared_max_mib"] == pytest.approx(30.0)       # PID로 거름(다른 프로세스 500 무시)
    with pytest.raises(ValueError):
        Q.memory_summary(vram_rows(), 111, 3.0, 20.0)            # 기준 구간과 측정이 겹침


def summ(delta, proc=10.0, full=True, remeasured=False):
    return {"layers_gpu": 37 if full else 30, "layers_total": 37, "adapter_shared_delta_mib": delta,
            "proc_shared_max_mib": proc, "remeasured": remeasured}


def test_eligibility_boundary_and_full_load() -> None:
    tol = Q.ADAPTER_SHARED_TOL_MIB
    assert Q.eligibility(summ(tol)) == "eligible"
    assert Q.eligibility(summ(tol + 1, proc=Q.PROC_SHARED_NORMAL_MIB + Q.PROC_MARGIN_MIB + 1)) == "ineligible"
    assert Q.eligibility(summ(0.0, full=False)) == "ineligible"


def test_vram_below_6144_but_shared_grew_is_ineligible() -> None:
    m = Q.memory_summary(vram_rows(run_ad=80.0 + Q.ADAPTER_SHARED_TOL_MIB + 200, run_proc=900.0), 111, 10.0, 20.0)
    assert m["vram_max_mib"] < 6144
    assert Q.eligibility({**m, "layers_gpu": 37, "layers_total": 37}) == "ineligible"


def test_adapter_grew_but_process_normal_is_remeasure() -> None:
    s = summ(Q.ADAPTER_SHARED_TOL_MIB + 50, proc=Q.PROC_SHARED_NORMAL_MIB + Q.PROC_MARGIN_MIB)
    assert Q.eligibility(s) == "remeasure"


def base_inputs(**over):
    scores = {"q8": {"answer": 0.50, "t2c": 0.50}, "q5": {"answer": 0.49, "t2c": 0.49},
              "q4": {"answer": 0.48, "t2c": 0.48}, "iq4": {"answer": 0.47, "t2c": 0.47}, "q3": {"answer": 0.45, "t2c": 0.45}}
    sums = {q: summ(0.0) for q in ["q8", *Q.ORDER]}
    for q, v in over.items():
        sums[q] = v
    return scores, sums


def test_diff_boundary_minus5_passes_minus51_fails_and_both_metrics_needed() -> None:
    scores, sums = base_inputs()
    scores["q3"] = {"answer": 0.45, "t2c": 0.45}            # 정확히 −5.0%p
    r = Q.select(scores, sums)
    assert "q3" in r["passed"]
    scores["q3"] = {"answer": 0.449, "t2c": 0.50}           # 답변 −5.1%p
    assert "q3" not in Q.select(scores, sums)["passed"]
    scores["q3"] = {"answer": 0.50, "t2c": 0.449}           # Text2Cypher만 미달
    assert "q3" not in Q.select(scores, sums)["passed"]


def test_picks_from_the_back_at_most_two_and_fallback_is_first_eligible() -> None:
    scores, sums = base_inputs()
    r = Q.select(scores, sums)
    assert r["final"] and r["candidates"] == ["q3", "iq4"] and r["fallback"] == "q5"


def test_ineligible_candidates_are_dropped_and_fallback_moves() -> None:
    scores, sums = base_inputs(q5=summ(0.0, full=False), q3=summ(500.0, proc=900.0))
    r = Q.select(scores, sums)
    assert r["candidates"] == ["iq4", "q4"] and r["fallback"] == "q4"


def test_no_candidates_and_no_eligible() -> None:
    scores, sums = base_inputs()
    for q in Q.ORDER:
        scores[q] = {"answer": 0.40, "t2c": 0.40}
    r = Q.select(scores, sums)
    assert r["candidates"] == [] and r["fallback"] == "q5"
    _, sums2 = base_inputs(**{q: summ(0.0, full=False) for q in Q.ORDER})
    r2 = Q.select(scores, sums2)
    assert r2["fallback"] is None and r2["no_full_gpu_operating_point"]


def test_remeasure_blocks_final_then_pending_after_second_try() -> None:
    rem = summ(Q.ADAPTER_SHARED_TOL_MIB + 50, proc=1.0)
    scores, sums = base_inputs(q4=rem)
    r1 = Q.select(scores, sums)
    assert not r1["final"] and r1["status"]["q4"] == "remeasure" and r1["candidates"] is None
    assert "diffs" not in r1 and "scores" not in r1                    # 품질 · 선별을 내지 않음
    _, sums2 = base_inputs(q4={**rem, "remeasured": True})
    r2 = Q.select(scores, sums2, prior=r1)
    assert r2["status"]["q4"] == "pending" and not r2["final"]
    assert set(r2["memory"]) == {"q4"}
    r3 = Q.select(scores, sums2, prior=r1, override={"q4": True}, now="T")
    assert r3["final"] and r3["overrides"]["q4"] == {"eligible": True, "at": "T"}


def test_remeasure_resolved_gives_final() -> None:
    rem = summ(Q.ADAPTER_SHARED_TOL_MIB + 50, proc=1.0)
    scores, sums = base_inputs(q4=rem)
    r1 = Q.select(scores, sums)
    _, sums2 = base_inputs(q4={**summ(0.0), "remeasured": True})
    r2 = Q.select(scores, sums2, prior=r1)
    assert r2["final"] and r2["status"]["q4"] == "eligible"


def test_override_only_for_pending() -> None:
    scores, sums = base_inputs()
    with pytest.raises(ValueError):
        Q.select(scores, sums, override={"q5": False})


def test_quality_scores_unchanged_by_remeasure() -> None:
    """select는 점수를 summaries에서 읽지 않는다: 재측정 요약이 바뀌어도 diffs는 같은 scores에서 나온다."""
    scores, sums = base_inputs()
    a = Q.select(scores, sums)["diffs"]
    _, sums2 = base_inputs(q5={**summ(0.0), "remeasured": True, "gen_tok_s": 99})
    assert Q.select(scores, sums2)["diffs"] == a


def write_summary(d: Path) -> None:
    d.mkdir(parents=True, exist_ok=True)
    (d / "summary.json").write_text("{}", encoding="utf-8")


def test_paths_rerun_for_quality_remeasure_for_memory(tmp_path) -> None:
    write_summary(tmp_path / "q4")
    p = Q.paths_for("q4", tmp_path)
    assert p["quality"] == tmp_path / "q4" and p["memory"] == tmp_path / "q4" and not p["remeasured"]
    write_summary(tmp_path / "q4" / "rerun")
    p = Q.paths_for("q4", tmp_path)
    assert p["quality"] == tmp_path / "q4" / "rerun" and p["memory"] == tmp_path / "q4" / "rerun"
    write_summary(tmp_path / "q4" / "remeasure")
    p = Q.paths_for("q4", tmp_path)
    assert p["quality"] == tmp_path / "q4" / "rerun" and p["memory"] == tmp_path / "q4" / "remeasure" and p["remeasured"]
    assert p["quality"] != p["memory"]


def test_layers_and_restart_count_from_log() -> None:
    log = "load_model: loading model 'x'\nload_tensors: offloaded 37/37 layers to GPU\n"
    assert Q.layers_from_log(log) == {"layers_gpu": 37, "layers_total": 37, "server_starts": 1}
    assert Q.layers_from_log(log * 2)["server_starts"] == 2
    assert Q.layers_from_log("nothing")["layers_gpu"] is None


def test_answer_main_pools_cite_hit_over_types() -> None:
    score = {"answers": {"q8": {"T1": {"cite_hit": {"k": 3, "n": 10}}, "T2": {"cite_hit": {"k": 5, "n": 10}},
                                "T6": {"number": {"k": 1, "n": 2}}, "_status": {"ok": 20}}}}
    assert Q.answer_main(score, "q8") == pytest.approx(8 / 20)


# ---------------------------------------------------------------- 설정 · 기동 스크립트

QS = ["q8", "q5", "q4", "iq4", "q3"]


def cfg(name):
    return yaml.safe_load((ROOT / "configs" / "run" / "quant" / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("kind", ["answer", "t2c"])
def test_quant_configs_differ_only_in_model_file(kind) -> None:
    cs = {q: cfg(f"{kind}_{q}_dev.yaml") for q in QS}
    strip = lambda c: {k: v for k, v in c.items() if k != "model_file"}  # noqa: E731
    assert all(strip(cs[q]) == strip(cs["q8"]) for q in QS)
    assert len({cs[q]["model_file"] for q in QS}) == 5
    assert all("frozen_amendment" not in c for c in cs.values())


def test_answer_configs_use_week2_dev_subgraph_file_and_t2c_uses_base_fewshot() -> None:
    a = cfg("answer_q5_dev.yaml")
    assert a["subgraph_files"] == {"dev_main": "data/runs/subgraph/answer_4b_graph/dev_main.jsonl"}
    assert "query_normalizer" not in a
    t = cfg("t2c_q5_dev.yaml")
    assert t["prompt_file"] == "configs/prompts/text2cypher.md"
    assert "models/ft" not in json.dumps(t)


def server_line(path: Path) -> str:
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("& $server")]
    assert len(lines) == 1
    return lines[0]


def test_quant_launch_args_equal_4b_launch_except_model_ngl_lv() -> None:
    base = re.sub(r"-ngl \$Ngl\b", "-ngl X", server_line(ROOT / "scripts" / "serve_llama.ps1"))
    q = server_line(ROOT / "scripts" / "serve_llama_quant.ps1")
    assert q.endswith(" -lv $Lv")
    q = re.sub(r"-ngl \$Ngl\b", "-ngl X", q[: -len(" -lv $Lv")])
    assert q == base


# ---------------------------------------------------------------- test 판정(AMENDMENTS 26)

def res(a_lo: float, t_lo: float) -> dict:
    return {"answer": {"lo": a_lo}, "t2c": {"lo": t_lo}}


@pytest.mark.parametrize("a_lo,t_lo,ok", [(-0.02, 0.0, False), (-0.0199, 0.0, True),
                                          (0.0, -0.03, False), (0.0, -0.0299, True), (-0.05, -0.05, False)])
def test_noninf_bounds_are_strictly_above_and_both_needed(a_lo, t_lo, ok) -> None:
    d = Q.decide(["q4"], "q5", {"q4": res(a_lo, t_lo)})
    assert d["steps"]["q4"]["passed"] is ok
    assert d["operating_point"] == ("q4" if ok else "q5")


def test_later_candidate_cannot_claim_when_earlier_failed() -> None:
    d = Q.decide(["q4", "iq4"], "q5", {"q4": res(-0.03, 0.0), "iq4": res(0.0, 0.0)})
    assert d["steps"]["iq4"]["passed"] is True and d["steps"]["iq4"]["claimable"] is False
    assert d["claimed"] == [] and d["operating_point"] == "q5" and d["by_fallback"] is True


def test_operating_point_is_last_claimed_candidate() -> None:
    d = Q.decide(["q4", "iq4"], "q5", {"q4": res(0.0, 0.0), "iq4": res(0.0, 0.0)})
    assert d["claimed"] == ["q4", "iq4"] and d["operating_point"] == "iq4"
    d = Q.decide(["q4", "iq4"], "q5", {"q4": res(0.0, 0.0), "iq4": res(-0.021, 0.0)})
    assert d["claimed"] == ["q4"] and d["operating_point"] == "q4"


def test_fallback_is_not_judged() -> None:
    d = Q.decide(["q4", "iq4"], "q5", {"q4": res(0.0, 0.0), "iq4": res(0.0, 0.0), "q5": res(-0.5, -0.5)})
    assert "q5" not in d["steps"] and d["fallback_descriptive_only"] is True
    assert Q.decide([], "q5", {})["operating_point"] == "q5"


def test_test_order_follows_fixed_order_not_selection_order() -> None:
    sel = {"final": True, "candidates": ["iq4", "q4"], "fallback": "q5"}
    assert Q.test_order(sel) == (["q4", "iq4"], "q5")
    with pytest.raises(ValueError):
        Q.test_order({"final": False, "candidates": None})


def test_selection_file_gives_q4_then_iq4() -> None:
    sel = json.loads(Q.SELECTION.read_text(encoding="utf-8"))
    assert Q.test_order(sel) == (["q4", "iq4"], "q5")


def test_pooled_main_drops_t7_and_rejects_duplicate_ids() -> None:
    main = {"T1": {"a": 1, "b": 0}, "T7": {"c": 1}, "T4-M1": {"d": 1}}
    assert Q.pooled_main(main) == {"a": 1, "b": 0, "d": 1}
    with pytest.raises(ValueError):
        Q.pooled_main({"T1": {"a": 1}, "T3": {"a": 0}})


def test_answer_exclude_equals_score_no_test() -> None:
    sys.path.insert(0, str(ROOT / "eval"))
    import score
    assert Q.ANSWER_EXCLUDE == score.NO_TEST


def test_paired_compare_uses_ids_present_in_both() -> None:
    sys.path.insert(0, str(ROOT / "eval"))
    import score
    r = score.compare({"a": 1, "b": 1, "x": 0}, {"a": 1, "b": 0, "y": 1}, 1, 200)
    assert r["n"] == 2


def meta(**kw) -> dict:
    m = {"split": "test", "set": "main", "input": "headline", "task": "answer", "system": "answer_file",
         "config_path": "c.yaml", "config_sha256": "h", "partial": False, "stopped": False}
    m.update(kw)
    return m


def probs(recs, m, exp=("a", "b", "c"), n=3, **kw):
    args = dict(row="main", task="answer", system="answer_file", config_path="c.yaml", config_sha="h",
                expected_ids=set(exp), n_expected=n)
    args.update(kw)
    return Q.record_problems([{"id": i, "status": "ok"} for i in recs], m, **args)


def test_record_check_passes_complete_record() -> None:
    assert probs(["a", "b", "c"], meta()) == []


@pytest.mark.parametrize("recs,needle", [(["a", "b"], "빠진 id"), (["a", "b", "c", "c"], "중복 id"),
                                         (["a", "b", "c", "z"], "기대 밖 id")])
def test_record_check_stops_on_missing_duplicate_or_foreign_id(recs, needle) -> None:
    assert any(needle in p for p in probs(recs, meta()))


@pytest.mark.parametrize("kw", [{"split": "dev"}, {"set": "refusal"}, {"input": "law_masked"}, {"task": "cypher"},
                                {"system": "x"}, {"config_path": "other.yaml"}, {"config_sha256": "z"},
                                {"partial": True}, {"stopped": True}])
def test_record_check_stops_on_meta_mismatch(kw) -> None:
    assert probs(["a", "b", "c"], meta(**kw))


def test_record_check_cross_checks_select_size_against_constant() -> None:
    assert any("건수 상수" in p for p in probs(["a", "b", "c"], meta(), n=4))
    assert probs(["a", "b", "c"], None) == ["meta 없음"]


def test_commit_check_new_records_share_commit_and_reused_are_week2() -> None:
    m = {"x": {"git_commit": "abc123", "git_dirty": 0}, "y": {"git_commit": "abc123", "git_dirty": 0},
         "r": {"git_commit": "1d616e0155c6", "git_dirty": 0}}
    assert Q.commit_problems(m, {"r"}, "abc") == []
    assert Q.commit_problems({**m, "y": {"git_commit": "def", "git_dirty": 0}}, {"r"}, None)
    assert Q.commit_problems({**m, "x": {"git_commit": "abc123", "git_dirty": 2}}, {"r"}, None)
    assert Q.commit_problems({**m, "r": {"git_commit": "abc123", "git_dirty": 0}}, {"r"}, None)
    assert Q.commit_problems(m, {"r"}, "fff")


def test_test_rows_q5_has_no_colloquial_and_expected_counts() -> None:
    assert Q.TEST_ROWS["q5"] == {"answer": ("main", "refusal"), "cypher": ("main", "refusal")}
    for q in ("q8", "q4", "iq4"):
        assert set(Q.TEST_ROWS[q]["answer"]) == set(Q.TEST_ROWS[q]["cypher"]) == {"main", "refusal", "colloquial"}
    assert Q.REUSED == {("q4", "cypher")}
    assert Q.EXPECTED_N == {("answer", "main"): 986, ("answer", "refusal"): 150, ("answer", "colloquial"): 1102,
                            ("cypher", "main"): 450, ("cypher", "refusal"): 150, ("cypher", "colloquial"): 600}


def test_test_paths_reuse_week2_q4_cypher_and_new_paths_elsewhere() -> None:
    p, c = Q.test_paths("q4", "cypher", "refusal")
    assert p == ROOT / "data/runs/t2c_4b/test_refusal.jsonl" and c == "configs/run/t2c_4b_test.yaml"
    p, c = Q.test_paths("iq4", "answer", "colloquial")
    assert p == Q.RUNS / "iq4" / "answer_test_colloquial.jsonl" and c == "configs/run/quant/answer_iq4_test.yaml"


@pytest.mark.parametrize("row,task", [(r, t) for (t, r) in [("answer", "main"), ("answer", "refusal"),
                                                           ("answer", "colloquial"), ("cypher", "main"),
                                                           ("cypher", "refusal"), ("cypher", "colloquial")]])
def test_expected_counts_match_run_select(row, task) -> None:
    sys.path.insert(0, str(ROOT / "eval"))
    import run as R
    cfg_rel = Q.test_paths("q8", task, row)[1]
    cfg = yaml.safe_load((ROOT / cfg_rel).read_text(encoding="utf-8"))
    items, _ = R.select(ROOT / Q.EVALSET, "test", cfg["task"], row, "headline", R.SYSTEMS[cfg["system"]].types)
    assert len({x["id"] for x in items}) == Q.EXPECTED_N[(cfg["task"], row)]


def test_reused_week2_records_hash_and_meta() -> None:
    sys.path.insert(0, str(ROOT / "eval"))
    import run as R
    for row in ("main", "refusal", "colloquial"):
        p, c = Q.test_paths("q4", "cypher", row)
        if not p.exists():
            pytest.skip("2주차 기록 없음(git 밖)")
        assert R.file_sha(p).startswith(Q.REUSED_SHA[row])
        m = json.loads(p.with_suffix(".meta.json").read_text(encoding="utf-8"))
        assert m["git_commit"].startswith(Q.REUSED_COMMIT) and m["git_dirty"] == 0 and m["config_path"] == c
        assert m["config_sha256"] == R.config_sha256(ROOT / c) and m["set"] == row and m["split"] == "test"


def test_vram_table_has_base_max_delta() -> None:
    s = {q: {"vram_base_mib": 700.0, "vram_max_mib": 4000.0, "vram_delta_mib": 3300.0} for q in [Q.REF, *Q.ORDER]}
    lines = Q.vram_table(s)
    assert "기준값" in lines[0] and "최대" in lines[0] and "차이" in lines[0] and len(lines) == 7


TEST_QS = {"answer": ["q8", "q5", "q4", "iq4"], "t2c": ["q8", "q5", "iq4"]}
PROTO = {"answer": "configs/run/answer_8b_file_test.yaml", "t2c": "configs/run/t2c_4b_test.yaml"}


@pytest.mark.parametrize("kind", ["answer", "t2c"])
def test_quant_test_configs_differ_only_in_model_file(kind) -> None:
    cs = {q: cfg(f"{kind}_{q}_test.yaml") for q in TEST_QS[kind]}
    strip = lambda c: {k: v for k, v in c.items() if k != "model_file"}  # noqa: E731
    assert all(strip(c) == strip(cs["q8"]) for c in cs.values())
    assert len({c["model_file"] for c in cs.values()}) == len(cs)
    assert all(c["frozen_amendment"] == 26 for c in cs.values())


@pytest.mark.parametrize("kind", ["answer", "t2c"])
def test_quant_test_configs_differ_from_prototype_only_in_model_amend_launch(kind) -> None:
    proto = yaml.safe_load((ROOT / PROTO[kind]).read_text(encoding="utf-8"))
    c = cfg(f"{kind}_q8_test.yaml")
    drop = {"model_file", "frozen_amendment", "hash_files"}
    assert {k: v for k, v in c.items() if k not in drop} == {k: v for k, v in proto.items() if k not in drop}
    assert sorted(c["hash_files"]) == sorted(proto["hash_files"] + ["scripts/serve_llama_quant.ps1"])


def test_quant_t2c_test_keeps_base_q4_normalizer() -> None:
    proto = yaml.safe_load((ROOT / PROTO["t2c"]).read_text(encoding="utf-8"))
    for q in TEST_QS["t2c"]:
        c = cfg(f"t2c_{q}_test.yaml")
        assert c["normalizer_model"] == proto["normalizer_model"] and c["normalizer_cache_only"] is True


def test_no_q4_t2c_test_config_and_paths_match_test_rows() -> None:
    assert not (ROOT / "configs/run/quant/t2c_q4_test.yaml").exists()
    for q, tasks in Q.TEST_ROWS.items():
        for task, rows in tasks.items():
            for row in rows:
                assert (ROOT / Q.test_paths(q, task, row)[1]).exists()


def test_build_table_rows_and_colloquial_pool_exclude_t7() -> None:
    names = [Q.REF, *Q.ORDER]
    mem = {q: {"layers_gpu": 37, "layers_total": 37, "vram_base_mib": 700.0, "vram_max_mib": 4700.0,
               "adapter_shared_delta_mib": 111.56} for q in names}
    sel = {"memory_all": mem, "speed": {q: {"gen_tok_s": 50.04, "prompt_tok_s": 2000.4, "n_timed": 165} for q in names},
           "status": {q: "eligible" for q in Q.ORDER}, "diffs": {q: {"answer": 0.0, "t2c": 0.0} for q in Q.ORDER}}
    tested = ["q8", "q4", "iq4", "q5"]
    res = {"answer_main_value": {q: 0.5 for q in tested}, "t2c_main_value": {q: 0.5 for q in tested},
           "results": {q: {"answer": {"lo": -0.05}} for q in tested if q != "q8"},
           "decision": {"order": ["q4", "iq4"], "steps": {"q4": {"passed": False}}, "claimed": [], "operating_point": "q5",
                        "by_fallback": True, "fallback": "q5"}}
    ans_s = {"answers": {q: {"T5": {"refuse_ok": {"value": 0.6}}} for q in tested}}
    t2c_s = {"runs": {q: {"거절 전체": {"main": {"value": 0.7}}} for q in tested}}
    col = ["q8", "q4", "iq4"]
    ans_col = {"answers": {q: {"T1": (3, 10), "T7": (10, 10)} for q in col}}
    t2c_col = {"runs": {q: {"전체": {"main": {"value": 0.4}}} for q in col}, "compare": {"q4:q8": {"전체": {"lo": -0.03}}}}
    out = Q.build_table(sel, res, ans_s, t2c_s, ans_col, t2c_col, {"q4": {"diff": 0.0}})
    r = out["rows"]
    assert set(r) == set(names) and out["operating_point"] == "q5" and out["by_fallback"]
    assert r["q8"]["vram_delta_mib"] == 4000.0 and r["q8"]["gen_tok_s"] == 50.0 and r["q8"]["eligibility"] == "ref"
    assert "test" not in r["q3"] and "colloquial" not in r["q5"] and r["q5"]["refusal"]["t2c"] == 0.7
    assert r["q4"]["colloquial"]["answer"] == {"k": 3, "n": 10, "value": 0.3}          # T7 뺌
    assert r["q4"]["colloquial"]["t2c_vs_q8"] == {"lo": -0.03} and r["iq4"]["colloquial"]["t2c_vs_q8"] is None
