"""병합 Q4용 병합 가중치(3주차 D5, 탐색 · dev만, AMENDMENTS 26): 원본 bf16 safetensors에 어댑터 B (a) LoRA를 더한다.

- 식은 peft LoRA merge와 같다: W' = W + (lora_alpha / r) · B · A (use_rslora · DoRA 없음). PeftModel 전체를 fp32로 올리면
  약 16GB라 여유 메모리(약 18GB)에 빠듯해서, 같은 식을 텐서 단위로 계산한다(샤드 하나씩 읽고 씀).
- 더하기는 fp32(W를 fp32로 올리고 B · A도 fp32), 저장은 원본과 같은 bf16(반올림 한 번).
- 토크나이저 · 템플릿 · config는 원본 폴더(models/qwen3-4b/hf)에서 그대로 복사한다(기준 Q4와 같은 경로). 어댑터 폴더의
  chat_template.jinja · tokenizer_config.json은 쓰지 않는다. 복사한 파일은 sha256이 원본과 같은지 확인한다.
- PLAN 775행(Unsloth save_pretrained_merged)과 다른 이유: 기준 Q4와 같은 경로(hf safetensors → convert_hf_to_gguf → llama-quantize).

출력: <out>/model-0000k-of-00003.safetensors · model.safetensors.index.json · 복사 파일 · merge_report.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "models" / "qwen3-4b" / "hf"
LORA = ROOT / "models" / "ft" / "adapter_b_a" / "lora"
OUT = ROOT / "models" / "ft" / "adapter_b_a" / "merged"
COPY = ("config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt",
        "model.safetensors.index.json")
PREFIX = "base_model.model."


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def lora_pairs(keys: list[str]) -> dict[str, tuple[str, str]]:
    """베이스 가중치 이름 → (lora_A 키, lora_B 키). 짝이 맞지 않으면 멈춘다."""
    pairs: dict[str, dict[str, str]] = {}
    for k in keys:
        if not k.startswith(PREFIX) or not k.endswith(".weight"):
            raise SystemExit(f"모르는 어댑터 키 형식: {k}")
        body = k[len(PREFIX):-len(".weight")]
        for ab in ("lora_A", "lora_B"):
            if body.endswith("." + ab):
                pairs.setdefault(body[: -len(ab) - 1] + ".weight", {})[ab] = k
                break
        else:
            raise SystemExit(f"lora_A · lora_B가 아닌 어댑터 키: {k}")
    bad = [w for w, d in pairs.items() if set(d) != {"lora_A", "lora_B"}]
    if bad:
        raise SystemExit(f"짝이 없는 어댑터 키 {len(bad)}개")
    return {w: (d["lora_A"], d["lora_B"]) for w, d in pairs.items()}


def merge_weight(w, a, b, scaling: float):
    """fp32로 더하고 원래 dtype으로 돌린다."""
    import torch
    delta = (b.to(torch.float32) @ a.to(torch.float32)) * scaling
    if delta.shape != w.shape:
        raise SystemExit(f"모양 다름 {tuple(delta.shape)} ≠ {tuple(w.shape)}")
    return (w.to(torch.float32) + delta).to(w.dtype)


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(BASE))
    ap.add_argument("--lora", default=str(LORA))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    from safetensors import safe_open
    from safetensors.torch import save_file
    base, lora, out = Path(a.base), Path(a.lora), Path(a.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out}가 비어 있지 않다")
    out.mkdir(parents=True, exist_ok=True)
    acfg = json.loads((lora / "adapter_config.json").read_text(encoding="utf-8"))
    if acfg.get("use_rslora") or acfg.get("use_dora") or acfg.get("modules_to_save") or acfg.get("peft_type") != "LORA":
        raise SystemExit("rsLoRA · DoRA · modules_to_save가 있는 어댑터는 이 식으로 합치지 않는다")
    if Path(acfg["base_model_name_or_path"]).resolve() != base.resolve():
        raise SystemExit("어댑터의 베이스 경로가 --base와 다르다")
    scaling = acfg["lora_alpha"] / acfg["r"]
    lf = safe_open(str(lora / "adapter_model.safetensors"), "pt")
    pairs = lora_pairs(list(lf.keys()))
    idx = json.loads((base / "model.safetensors.index.json").read_text(encoding="utf-8"))
    missing = sorted(set(pairs) - set(idx["weight_map"]))
    if missing:
        raise SystemExit(f"베이스에 없는 대상 가중치 {len(missing)}개")
    used, shards = set(), {}
    for shard in sorted(set(idx["weight_map"].values())):
        f = safe_open(str(base / shard), "pt")
        meta = f.metadata() or {}
        tensors = {}
        for k in f.keys():
            t = f.get_tensor(k)
            if k in pairs:
                ka, kb = pairs[k]
                t = merge_weight(t, lf.get_tensor(ka), lf.get_tensor(kb), scaling)
                used.add(k)
            tensors[k] = t.contiguous()
        save_file(tensors, str(out / shard), metadata={**meta, "format": "pt"})
        shards[shard] = {"base_sha256": sha256(base / shard), "merged_sha256": sha256(out / shard), "tensors": len(tensors)}
        print(f"{shard}: 텐서 {len(tensors)}, 합친 가중치 누적 {len(used)}", flush=True)
        del tensors
    if used != set(pairs):
        raise SystemExit(f"합치지 못한 대상 {len(set(pairs) - used)}개")
    copied = {}
    for name in COPY:
        shutil.copyfile(base / name, out / name)
        s0, s1 = sha256(base / name), sha256(out / name)
        if s0 != s1:
            raise SystemExit(f"{name} 복사 해시 다름")
        copied[name] = s1
    rep = {"method": "W + (lora_alpha / r) * B @ A, fp32 더하기, bf16 저장(텐서 단위)", "scaling": scaling,
           "r": acfg["r"], "lora_alpha": acfg["lora_alpha"], "pairs": len(pairs), "target_modules": sorted(acfg["target_modules"]),
           "adapter_sha256": sha256(lora / "adapter_model.safetensors"),
           "adapter_config_sha256": sha256(lora / "adapter_config.json"), "shards": shards, "copied_from_base": copied}
    (out / "merge_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pairs": len(pairs), "scaling": scaling}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
