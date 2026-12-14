"""정규화 설정 일관성: `normalize_position`과 `query_normalizer`는 독립 설정이라 어긋나지 않게 검사한다(systems.check_normalization),
그리고 `configs/run/*test*.yaml`의 `normalizer_*`가 서로 같고 `normalize_position`은 `none`뿐인지."""

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mfds.pipeline import systems  # noqa: E402

NORM = {"query_normalizer": True, "normalizer_server": "http://x", "normalizer_model": "m" * 64,
        "normalizer_temperature": 0, "normalizer_max_tokens": 256, "normalizer_cache_only": True}


def test_effective_position_config_overrides_pipeline() -> None:
    assert systems.effective_position({}, {"normalize_position": "before_route"}) == "before_route"
    assert systems.effective_position({"normalize_position": "none"}, {"normalize_position": "before_route"}) == "none"
    assert systems.effective_position({}, {}) == "none"


@pytest.mark.parametrize("cfg,pcfg,ok", [
    ({}, {"normalize_position": "none"}, True),                                              # 끔 · 끔
    (NORM, {"normalize_position": "before_route"}, True),
    (NORM, {"normalize_position": "after_route"}, True),
    ({"normalize_position": "after_route", **NORM}, {"normalize_position": "none"}, True),   # 비교용 config가 덮어씀
    ({"normalize_position": "none"}, {"normalize_position": "before_route"}, True),          # 보조 raw 행(정규화 없음 · 위치 none 명시)
    (NORM, {"normalize_position": "none"}, False),                                           # none인데 정규화가 켜져 있음
    (NORM, {}, False),
    ({}, {"normalize_position": "before_route"}, False),                                     # 위치는 앞/뒤인데 정규화가 없음(raw 행이 none을 안 적음)
    ({"normalize_position": "middle"}, {}, False),                                           # 알 수 없는 값
])
def test_check_normalization(cfg, pcfg, ok) -> None:
    if ok:
        assert systems.check_normalization(cfg, pcfg) == systems.effective_position(cfg, pcfg)
    else:
        with pytest.raises(ValueError):
            systems.check_normalization(cfg, pcfg)


def test_answer_system_refuses_inconsistent_config_before_touching_resources() -> None:
    class Ctx:
        cfg = {"query_normalizer": True, "prompt_file": "x"}
        cache = {"pipeline": {"normalize_position": "none"}}

    with pytest.raises(ValueError):
        systems.answer({"id": "x", "orig_id": "o"}, "질문", Ctx(), "answer")


# 기준 4B Q4_K_M(imatrix 없음) 파일 sha256. AMENDMENTS 11 본문에만 있고 new_hashes에는 없다(아래 테스트가 11 본문과 대조).
BASE_Q4_SHA = "6c80e5d6c69239bc5208893489ac2ca62001356a5f5cb8e47a78b9b492f99bee"


def recorded_hashes() -> dict[str, str]:
    """AMENDMENTS new_hashes에서 파일마다 마지막으로 기록된 sha256(GGUF를 다시 해시하지 않음)."""
    sys.path.insert(0, str(ROOT / "eval"))
    import prereg  # noqa: E402
    out: dict[str, str] = {}
    for e in prereg.amendments_entries(ROOT):
        out.update({k: v for k, v in (e.get("new_hashes") or {}).items() if v})
    return out


def problems(paths: list[Path], base_model: str = BASE_Q4_SHA, recorded: dict[str, str] | None = None) -> list[str]:
    """`*test*.yaml` 규칙: ① query_normalizer가 있는 config의 normalizer_*(서버 · model 제외)는 모두 같고, normalizer_model은
    기준 Q4 sha(비교 구성: 비교 실행끼리 정규화 입력을 같게) 또는 그 config `model_file`의 기록된 sha(운영 구성: PREREG 299행
    "질의 경로 분류와 같은 모델 · 양자화", PLAN 43차 R1 · AMENDMENTS 28)다. model_file 기록이 없으면 두 번째 조건 불충족으로 본다
    ② normalize_position은 있다면 none이고 그때 query_normalizer가 없다."""
    recorded = recorded_hashes() if recorded is None else recorded
    out, ref = [], None
    for p in paths:
        cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if "normalize_position" in cfg and (cfg["normalize_position"] != "none" or cfg.get("query_normalizer")):
            out.append(f"{p.name}: *test*.yaml의 normalize_position은 none(정규화 없음)만 허용")
        if cfg.get("query_normalizer"):
            keys = {k: v for k, v in cfg.items()
                    if k.startswith("normalizer_") and k not in ("normalizer_server", "normalizer_model")}
            if ref is None:
                ref = (p.name, keys)
            elif keys != ref[1]:
                out.append(f"{p.name}: normalizer_*가 {ref[0]}와 다르다")
            model = cfg.get("normalizer_model")
            own = recorded.get(str(cfg.get("model_file") or ""))
            if model != base_model and not (own and model == own):
                out.append(f"{p.name}: normalizer_model이 기준 Q4 sha도, model_file의 기록된 sha도 아니다")
    return out


def test_real_test_configs_follow_the_rules() -> None:
    assert problems(sorted((ROOT / "configs" / "run").glob("*test*.yaml"))) == []


def test_base_q4_sha_is_the_one_in_amendment_11() -> None:
    sys.path.insert(0, str(ROOT / "eval"))
    import prereg  # noqa: E402
    e11 = [e for e in prereg.amendments_entries(ROOT) if e.get("id") == 11]
    assert len(e11) == 1 and BASE_Q4_SHA in e11[0]["content"]


def test_normalizer_model_rule(tmp_path) -> None:
    q5, q8 = "5" * 64, "8" * 64
    rec = {"models/q5.gguf": q5, "models/q8.gguf": q8}
    base = write(tmp_path, "a_test.yaml", **{**NORM, "normalizer_model": BASE_Q4_SHA, "model_file": "models/q4.gguf"})
    ok_base = write(tmp_path, "b_test.yaml", **{**NORM, "normalizer_model": BASE_Q4_SHA, "model_file": "models/8b.gguf"})  # 기록 없음 · 기준 sha: 통과
    ok_own = write(tmp_path, "c_test.yaml", **{**NORM, "normalizer_model": q5, "model_file": "models/q5.gguf"})           # 운영 구성: 통과
    other = write(tmp_path, "d_test.yaml", **{**NORM, "normalizer_model": q8, "model_file": "models/q5.gguf"})            # 다른 모델 sha
    unrec = write(tmp_path, "e_test.yaml", **{**NORM, "normalizer_model": q5, "model_file": "models/none.gguf"})          # 기록 없음 · 기준 아님
    other_key = write(tmp_path, "f_test.yaml", **{**NORM, "normalizer_model": q5, "model_file": "models/q5.gguf",
                                                  "normalizer_max_tokens": 999})                                         # 다른 normalizer_* 값
    assert problems([base, ok_base, ok_own], recorded=rec) == []
    assert any("d_test.yaml" in x for x in problems([base, other], recorded=rec))
    assert any("e_test.yaml" in x for x in problems([base, unrec], recorded=rec))
    assert any("f_test.yaml" in x for x in problems([base, other_key], recorded=rec))


def write(tmp_path: Path, name: str, **kw) -> Path:
    p = tmp_path / name
    p.write_text(yaml.safe_dump(kw, allow_unicode=True), encoding="utf-8")
    return p


def test_problems_detects_mismatch_and_bad_position(tmp_path) -> None:
    P = {"base_model": NORM["normalizer_model"], "recorded": {}}   # NORM의 가짜 sha를 기준 sha로 봄
    a = write(tmp_path, "t2c_4b_test.yaml", **NORM)
    b = write(tmp_path, "t2c_8b_test.yaml", **{**NORM, "normalizer_server": "http://other"})        # 서버만 다름: 통과
    assert problems([a, b], **P) == []
    c = write(tmp_path, "vector_test.yaml", **{**NORM, "normalizer_model": "n" * 64})
    assert any("vector_test.yaml" in x for x in problems([a, c], **P))
    d = write(tmp_path, "answer_raw_test.yaml", normalize_position="none")                         # 보조 raw 행
    assert problems([a, d], **P) == []
    e = write(tmp_path, "answer_x_test.yaml", normalize_position="before_route")
    assert any("answer_x_test.yaml" in x for x in problems([a, e], **P))
    f = write(tmp_path, "answer_y_test.yaml", normalize_position="none", **NORM)                    # none인데 정규화 있음
    assert any("answer_y_test.yaml" in x for x in problems([a, f], **P))
