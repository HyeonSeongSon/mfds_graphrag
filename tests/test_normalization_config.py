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


def problems(paths: list[Path]) -> list[str]:
    """`*test*.yaml` 규칙: ① query_normalizer가 있는 config의 normalizer_*(서버 제외)는 모두 같다 ② normalize_position은 있다면 none이고
    그때 query_normalizer가 없다."""
    out, ref = [], None
    for p in paths:
        cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if "normalize_position" in cfg and (cfg["normalize_position"] != "none" or cfg.get("query_normalizer")):
            out.append(f"{p.name}: *test*.yaml의 normalize_position은 none(정규화 없음)만 허용")
        if cfg.get("query_normalizer"):
            keys = {k: v for k, v in cfg.items() if k.startswith("normalizer_") and k != "normalizer_server"}
            if ref is None:
                ref = (p.name, keys)
            elif keys != ref[1]:
                out.append(f"{p.name}: normalizer_*가 {ref[0]}와 다르다")
    return out


def test_real_test_configs_follow_the_rules() -> None:
    assert problems(sorted((ROOT / "configs" / "run").glob("*test*.yaml"))) == []


def write(tmp_path: Path, name: str, **kw) -> Path:
    p = tmp_path / name
    p.write_text(yaml.safe_dump(kw, allow_unicode=True), encoding="utf-8")
    return p


def test_problems_detects_mismatch_and_bad_position(tmp_path) -> None:
    a = write(tmp_path, "t2c_4b_test.yaml", **NORM)
    b = write(tmp_path, "t2c_8b_test.yaml", **{**NORM, "normalizer_server": "http://other"})        # 서버만 다름: 통과
    assert problems([a, b]) == []
    c = write(tmp_path, "vector_test.yaml", **{**NORM, "normalizer_model": "n" * 64})
    assert any("vector_test.yaml" in x for x in problems([a, c]))
    d = write(tmp_path, "answer_raw_test.yaml", normalize_position="none")                         # 보조 raw 행
    assert problems([a, d]) == []
    e = write(tmp_path, "answer_x_test.yaml", normalize_position="before_route")
    assert any("answer_x_test.yaml" in x for x in problems([a, e]))
    f = write(tmp_path, "answer_y_test.yaml", normalize_position="none", **NORM)                    # none인데 정규화 있음
    assert any("answer_y_test.yaml" in x for x in problems([a, f]))
