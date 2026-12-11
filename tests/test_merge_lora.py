"""scripts/merge_lora.py: 어댑터 키 짝 · 병합 식(W + scaling · B · A, fp32 더하기 → 원래 dtype)."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import merge_lora as M  # noqa: E402


def test_lora_pairs_map_to_base_weight_names() -> None:
    p = "base_model.model.model.layers.0.self_attn.q_proj"
    pairs = M.lora_pairs([f"{p}.lora_A.weight", f"{p}.lora_B.weight"])
    assert pairs == {"model.layers.0.self_attn.q_proj.weight": (f"{p}.lora_A.weight", f"{p}.lora_B.weight")}


@pytest.mark.parametrize("keys", [["base_model.model.model.layers.0.q_proj.lora_A.weight"],
                                  ["model.layers.0.q_proj.lora_A.weight"],
                                  ["base_model.model.model.layers.0.q_proj.lora_C.weight"]])
def test_lora_pairs_stop_on_unpaired_or_unknown_keys(keys) -> None:
    with pytest.raises(SystemExit):
        M.lora_pairs(keys)


def test_merge_weight_adds_in_fp32_and_keeps_dtype() -> None:
    torch = pytest.importorskip("torch")
    g = torch.Generator().manual_seed(0)
    w = torch.randn(8, 6, generator=g).to(torch.bfloat16)
    a, b = torch.randn(2, 6, generator=g), torch.randn(8, 2, generator=g)
    out = M.merge_weight(w, a, b, 0.5)
    assert out.dtype == torch.bfloat16
    assert torch.equal(out, (w.float() + 0.5 * (b @ a)).to(torch.bfloat16))
    with pytest.raises(SystemExit):
        M.merge_weight(w, a, torch.randn(7, 2), 1.0)
