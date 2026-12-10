"""어댑터 B 실행 설정(dev · test)이 학습 형식 · 동결 규칙을 지키는지(D1 플랜 908행, PREREG 4-6 378행).

- 프롬프트는 few-shot 없는 `text2cypher_head.md`(학습 system과 같은 파일), LoRA GGUF · 기동 스크립트를 해시에 포함
- 정규화가 켜진 설정은 캐시만 읽음(LoRA 서버가 정규화하지 않게)
- test 설정은 dev 설정과 같은 값(주장 행은 `prefill_normalize.py` 해시 하나만 더함)
- LoRA 기동 스크립트의 인자는 4B 기동 스크립트와 같고 `--lora`만 더함
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "configs" / "run"
HEAD = "configs/prompts/text2cypher_head.md"
LORA = "models/ft/adapter_b_a/lora-f16.gguf"
SERVE = "scripts/serve_llama_lora.ps1"
BASE_Q4 = "models/qwen3-4b/qwen3-4b-Q4_K_M.gguf"
PREFILL = "scripts/prefill_normalize.py"

NAMES = ["t2c_4b_lora.yaml", "t2c_4b_lora_norm.yaml", "t2c_4b_lora_test.yaml", "t2c_4b_lora_test_raw.yaml"]


def load(name: str) -> dict:
    return yaml.safe_load((RUN / name).read_text(encoding="utf-8"))


def test_all_adapter_configs_are_listed() -> None:
    assert sorted(p.name for p in RUN.glob("t2c_4b_lora*.yaml")) == sorted(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_adapter_config_follows_training_format(name: str) -> None:
    cfg = load(name)
    assert cfg["task"] == "cypher" and cfg["system"] == "text2cypher"
    assert cfg["prompt_file"] == HEAD
    assert cfg["model_file"] == BASE_Q4
    hf = cfg.get("hash_files") or []
    assert "configs/prompts/fewshot_examples.yaml" not in hf
    assert LORA in hf and SERVE in hf
    if cfg.get("query_normalizer"):
        assert cfg["normalizer_cache_only"] is True


def without_freeze(cfg: dict) -> dict:
    return {k: v for k, v in cfg.items() if k != "frozen_amendment"}


def test_test_configs_match_dev_configs() -> None:
    raw, raw_dev = load("t2c_4b_lora_test_raw.yaml"), load("t2c_4b_lora.yaml")
    assert without_freeze(raw) == raw_dev
    claim, claim_dev = load("t2c_4b_lora_test.yaml"), load("t2c_4b_lora_norm.yaml")
    assert set(claim["hash_files"]) - set(claim_dev["hash_files"]) == {PREFILL}
    assert set(claim_dev["hash_files"]) <= set(claim["hash_files"])
    rest = lambda c: {k: v for k, v in without_freeze(c).items() if k != "hash_files"}  # noqa: E731
    assert rest(claim) == rest(claim_dev)
    assert "frozen_amendment" not in raw_dev and "frozen_amendment" not in claim_dev
    assert claim["frozen_amendment"] == raw["frozen_amendment"]


def test_claim_test_config_normalizer_matches_base_test_config() -> None:
    base = load("t2c_4b_test.yaml")
    claim = load("t2c_4b_lora_test.yaml")
    norm = lambda c: {k: v for k, v in c.items() if k.startswith("normalizer_") or k == "query_normalizer"}  # noqa: E731
    assert norm(claim) == norm(base)
    assert PREFILL in base["hash_files"]


def server_line(path: Path) -> str:
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("& $server")]
    assert len(lines) == 1
    return lines[0]


def test_lora_launch_args_equal_4b_launch_plus_lora() -> None:
    base = re.sub(r"-ngl \$Ngl\b", "-ngl 99", server_line(ROOT / "scripts" / "serve_llama.ps1"))
    lora = server_line(ROOT / SERVE).replace(" --lora $loraPath", "")
    assert "--lora $loraPath" in server_line(ROOT / SERVE)
    assert lora == base
