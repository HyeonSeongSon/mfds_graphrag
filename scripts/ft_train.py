"""어댑터 B(Text2Cypher) QLoRA 학습 · 작은 시험 · 대화 템플릿 렌더 비교. mfds-train 환경(PLAN C2, AMENDMENTS 24).

    python scripts/ft_train.py smoke --config b --max-len 2048 [--steps 3] [--batch 2 --accum 8]
    python scripts/ft_train.py train --config a --data data/ft/train.jsonl --max-len 2048 --out models/ft/a
    python scripts/ft_train.py render-compare --renders models/ft/smoke_b/renders.json [--server http://127.0.0.1:8082]

- 베이스: 로컬 원본 models/qwen3-4b/hf를 load_in_4bit로 읽는다(기준 Q4를 만든 원본, PLAN C2의 Unsloth 4bit 대신 — 24에 적음).
- 형식(PLAN C1): Qwen3 대화 템플릿, 생각 끔. system = configs/prompts/text2cypher_head.md를 read_text 그대로(strip 없음,
  eval/run.py와 같은 바이트), user = 질문, assistant = Cypher 또는 NO_QUERY.
- 손실은 어시스턴트 부분만: 전체 문자열이 생성 프롬프트(평가 때 모델이 받는 문자열)로 시작하고, 그 토큰이 전체 토큰의 앞부분과
  같아야 한다(어긋나면 중단). 그 뒤 토큰(답 + <|im_end|>)에만 라벨을 건다.
- 잘림 검사: 학습 전에 전체 데이터를 같은 템플릿으로 토큰화해 최대 길이를 넘는 표본이 하나라도 있으면 중단한다.
- smoke: 최대 길이에 가까운 표본으로 메모리(torch max_memory_reserved · nvidia-smi 1초 간격 최대)를, 실제 원문 길이 표본으로
  스텝 시간을 잰다. 어댑터와 렌더(renders.json)를 남겨 변환 예행 · 렌더 비교에 쓴다. 화면에는 수치만 낸다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "qwen3-4b" / "hf"
HEAD = ROOT / "configs" / "prompts" / "text2cypher_head.md"
FT = ROOT / "data" / "ft"
OUT = ROOT / "models" / "ft"
SEED = 20261207
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
# PLAN C2: 공통 dropout 0 · cosine · warmup 3% · 배치 2 × 누적 8 · fp16 · gradient checkpointing.
# (b)는 C2에 적힌 대로 r · lr만 바꾼다(alpha는 기본 16 그대로).
CONFIGS = {"a": {"r": 16, "alpha": 16, "lr": 2e-4, "epochs": 2},
           "b": {"r": 32, "alpha": 16, "lr": 1e-4, "epochs": 2},
           "c": {"r": 16, "alpha": 16, "lr": 2e-4, "epochs": 3}}
WARMUP = 0.03
BATCH, ACCUM = 2, 8
VRAM_TOTAL_MIB = 6144
NVSMI_FAIL_MIB = 6000   # nvidia-smi 최대가 이 값 이상이면 한도에 닿은 것으로 본다(Sysmem Fallback이 켜져 있으면 오류 없이 넘친다)


class TooLong(ValueError):
    pass


def system_prompt() -> str:
    return HEAD.read_text(encoding="utf-8")   # strip · rstrip 하지 않는다(eval/run.py와 같은 문자열)


def messages(system: str, question: str, answer: str | None = None) -> list[dict]:
    m = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    if answer is not None:
        m.append({"role": "assistant", "content": answer})
    return m


def render(tok, system: str, question: str, answer: str | None = None) -> str:
    """answer가 없으면 평가 때 모델이 받는 생성 프롬프트, 있으면 학습 전체 문자열."""
    return tok.apply_chat_template(messages(system, question, answer), tokenize=False,
                                   add_generation_prompt=answer is None, enable_thinking=False)


def target_of(row: dict) -> str:
    """학습 정답. 최종 데이터(D2)는 `target`, 원문 파일(base_*.jsonl)은 `cypher`."""
    t = row.get("target", row.get("cypher"))
    if not isinstance(t, str) or not t.strip():
        raise ValueError(f"정답 없음: {row.get('id')}")
    return t


def encode(ids_of, prompt_text: str, full_text: str, max_len: int) -> dict:
    """ids_of: 문자열 → 토큰 id 목록. 라벨은 생성 프롬프트 뒤(답 + 끝 토큰)에만 건다."""
    if not full_text.startswith(prompt_text):
        raise ValueError("학습 문자열이 생성 프롬프트로 시작하지 않는다(대화 템플릿 확인)")
    p, f = ids_of(prompt_text), ids_of(full_text)
    if f[:len(p)] != p:
        raise ValueError("생성 프롬프트 토큰이 학습 토큰의 앞부분과 다르다(토큰 경계)")
    if len(f) > max_len:
        raise TooLong(len(f))
    if len(f) == len(p):
        raise ValueError("답 토큰이 없다")
    return {"input_ids": f, "labels": [-100] * len(p) + f[len(p):]}


def build(tok, rows: list[dict], system: str, max_len: int) -> list[dict]:
    """전체 표본을 토큰화한다. 최대 길이를 넘는 표본이 하나라도 있으면 중단(잘림 0건 조건)."""
    def ids_of(s: str) -> list[int]:
        return tok(s, add_special_tokens=False)["input_ids"]
    out, too_long = [], []
    for r in rows:
        try:
            out.append(encode(ids_of, render(tok, system, r["question"]), render(tok, system, r["question"], target_of(r)),
                              max_len))
        except TooLong as e:
            too_long.append((r.get("id"), e.args[0]))
    if too_long:
        raise SystemExit(f"최대 길이 {max_len}를 넘는 표본 {len(too_long)}개(최장 {max(n for _, n in too_long)}토큰) — 학습 중단")
    return out


def collate(pad_id: int):
    def fn(batch: list[dict]) -> dict:
        import torch
        n = max(len(b["input_ids"]) for b in batch)
        ids = [b["input_ids"] + [pad_id] * (n - len(b["input_ids"])) for b in batch]
        lab = [b["labels"] + [-100] * (n - len(b["labels"])) for b in batch]
        att = [[1] * len(b["input_ids"]) + [0] * (n - len(b["input_ids"])) for b in batch]
        return {"input_ids": torch.tensor(ids), "labels": torch.tensor(lab), "attention_mask": torch.tensor(att)}
    return fn


def total_steps(n: int, epochs: int, batch: int = BATCH, accum: int = ACCUM) -> int:
    return math.ceil(n / (batch * accum)) * epochs


def warmup_steps(total: int) -> int:
    return max(1, math.ceil(total * WARMUP))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class GpuMonitor(threading.Thread):
    """nvidia-smi 메모리 사용량(MiB, 전체 프로세스)을 1초 간격으로 잰다. max_memory_reserved에 빠지는 CUDA 컨텍스트 몫까지 본다."""

    def __init__(self, interval: float = 1.0):
        super().__init__(daemon=True)
        self.interval, self.samples, self._halt = interval, [], threading.Event()

    @staticmethod
    def used() -> int:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, check=True).stdout
        return int(out.strip().splitlines()[0])

    def run(self) -> None:
        while not self._halt.is_set():
            try:
                self.samples.append(self.used())
            except (subprocess.SubprocessError, ValueError, OSError):
                pass
            self._halt.wait(self.interval)

    def stop(self) -> int:
        self._halt.set()
        self.join(5)
        return max(self.samples) if self.samples else -1


def load_model(cfg: str, max_len: int):
    from unsloth import FastLanguageModel  # 다른 학습 라이브러리보다 먼저 import
    import torch
    c = CONFIGS[cfg]
    model, tok = FastLanguageModel.from_pretrained(str(MODEL), max_seq_length=max_len, load_in_4bit=True,
                                                   dtype=torch.float16)
    model = FastLanguageModel.get_peft_model(model, r=c["r"], lora_alpha=c["alpha"], lora_dropout=0, bias="none",
                                             target_modules=TARGETS, use_gradient_checkpointing="unsloth",
                                             random_state=SEED)
    return model, tok


def make_trainer(model, tok, data: list[dict], cfg: str, out: Path, *, epochs: int | None = None,
                 max_steps: int | None = None, batch: int = BATCH, accum: int = ACCUM):
    from datasets import Dataset
    from transformers import Trainer, TrainingArguments
    c = CONFIGS[cfg]
    ep = c["epochs"] if epochs is None else epochs
    steps = max_steps or total_steps(len(data), ep, batch, accum)
    args = TrainingArguments(output_dir=str(out / "trainer"), per_device_train_batch_size=batch,
                             gradient_accumulation_steps=accum, learning_rate=c["lr"], lr_scheduler_type="cosine",
                             warmup_steps=warmup_steps(steps), num_train_epochs=ep, max_steps=max_steps or -1,
                             fp16=True, bf16=False, logging_steps=1, report_to=[], save_strategy="no", seed=SEED,
                             data_seed=SEED, remove_unused_columns=False, dataloader_num_workers=0)
    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    return Trainer(model=model, args=args, train_dataset=Dataset.from_list(data), data_collator=collate(pad))


def timed_train(trainer) -> list[float]:
    """옵티마이저 스텝마다 걸린 시간(초)."""
    from transformers import TrainerCallback
    marks: list[float] = []

    class Mark(TrainerCallback):
        def on_step_begin(self, args, state, control, **kw):
            marks.append(time.perf_counter())

        def on_step_end(self, args, state, control, **kw):
            marks[-1] = time.perf_counter() - marks[-1]
    trainer.add_callback(Mark())
    trainer.train()
    return marks


def render_samples(tok, system: str, rows: list[dict]) -> list[dict]:
    from transformers import AutoTokenizer
    hf = AutoTokenizer.from_pretrained(str(MODEL))
    out = []
    for r in rows:
        t = target_of(r)
        out.append({"id": r.get("id"), "messages": messages(system, r["question"]),
                    "train_prompt": render(tok, system, r["question"]), "train_full": render(tok, system, r["question"], t),
                    "hf_prompt": render(hf, system, r["question"]), "hf_full": render(hf, system, r["question"], t)})
    return out


def lengthen(tok, system: str, row: dict, max_len: int) -> dict:
    """질문을 되풀이해 학습 문자열이 최대 길이에 가깝게(넘지 않게) 만든다(메모리 최악 조건)."""
    def n(q: str) -> int:
        return len(tok(render(tok, system, q, target_of(row)), add_special_tokens=False)["input_ids"])
    q = row["question"]
    while n(q + " " + row["question"]) <= max_len:
        q = q + " " + row["question"]
    return dict(row, question=q)


def cmd_smoke(a) -> None:
    import torch
    out = OUT / f"smoke_{a.config}"
    out.mkdir(parents=True, exist_ok=True)
    system = system_prompt()
    base = read_jsonl(FT / "base_paraphrase.jsonl")
    mon = GpuMonitor()
    start_used = GpuMonitor.used()
    mon.start()
    t0 = time.perf_counter()
    model, tok = load_model(a.config, a.max_len)
    load_s = time.perf_counter() - t0

    def ids_len(r):
        return len(tok(render(tok, system, r["question"], target_of(r)), add_special_tokens=False)["input_ids"])
    longest = sorted(base, key=ids_len, reverse=True)[:a.batch * a.accum]
    peak_rows = [lengthen(tok, system, r, a.max_len) for r in longest]
    peak_data = build(tok, peak_rows, system, a.max_len)
    torch.cuda.reset_peak_memory_stats()
    peak_times = timed_train(make_trainer(model, tok, peak_data * a.steps, a.config, out, max_steps=a.steps,
                                          batch=a.batch, accum=a.accum))
    reserved = torch.cuda.max_memory_reserved() / 2**20
    allocated = torch.cuda.max_memory_allocated() / 2**20
    rng = random.Random(SEED)
    typ_rows = rng.sample(base, min(len(base), a.batch * a.accum * a.steps))
    typ_times = timed_train(make_trainer(model, tok, build(tok, typ_rows, system, a.max_len), a.config, out,
                                         max_steps=a.steps, batch=a.batch, accum=a.accum))
    nvsmi_peak = mon.stop()
    model.save_pretrained(str(out / "lora"))
    tok.save_pretrained(str(out / "lora"))
    renders = render_samples(tok, system, [r for r in base if r["trial"]][:6]
                             + [next(r for r in base if r["intent"] == "no_query")])
    (out / "renders.json").write_text(json.dumps({"system_sha256": hashlib.sha256(system.encode("utf-8")).hexdigest(),
                                                  "samples": renders}, ensure_ascii=False, indent=1), encoding="utf-8")
    step_typ = sum(typ_times[1:]) / max(1, len(typ_times) - 1)   # 첫 스텝은 준비 시간이 섞여 뺀다
    steps_per_epoch = math.ceil(a.n_train / (a.batch * a.accum))
    est = {k: round(steps_per_epoch * c["epochs"] * step_typ / 3600, 2) for k, c in CONFIGS.items()}
    free_at_start = VRAM_TOTAL_MIB - start_used
    report = {"config": a.config, "max_len": a.max_len, "batch": a.batch, "accum": a.accum,
              "peak_sample_tokens": max(len(d["input_ids"]) for d in peak_data),
              "nvidia_smi_used_at_start_mib": start_used, "free_at_start_mib": free_at_start,
              "torch_max_reserved_mib": round(reserved), "torch_max_allocated_mib": round(allocated),
              "nvidia_smi_peak_mib": nvsmi_peak, "load_s": round(load_s, 1),
              "peak_step_s": [round(x, 1) for x in peak_times], "typical_step_s": [round(x, 1) for x in typ_times],
              "n_train_assumed": a.n_train, "est_hours_per_config": est,
              "pass_reserved": reserved <= free_at_start, "pass_nvsmi": 0 < nvsmi_peak < NVSMI_FAIL_MIB}
    report["pass"] = report["pass_reserved"] and report["pass_nvsmi"]
    (out / "smoke_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


def cmd_train(a) -> None:
    rows = [r for r in read_jsonl(Path(a.data)) if r.get("split", "train") == "train"]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    system = system_prompt()
    model, tok = load_model(a.config, a.max_len)
    data = build(tok, rows, system, a.max_len)   # 잘림 0건이 아니면 여기서 멈춘다(섞기는 Trainer가 seed로)
    t0 = time.perf_counter()
    trainer = make_trainer(model, tok, data, a.config, out, batch=a.batch, accum=a.accum)
    stats = trainer.train()
    model.save_pretrained(str(out / "lora"))
    tok.save_pretrained(str(out / "lora"))
    report = {"config": a.config, **CONFIGS[a.config], "max_len": a.max_len, "batch": a.batch, "accum": a.accum,
              "n_train": len(data), "data": str(a.data), "data_sha256": sha(Path(a.data)),
              "system_sha256": hashlib.sha256(system.encode("utf-8")).hexdigest(), "train_loss": stats.training_loss,
              "hours": round((time.perf_counter() - t0) / 3600, 2)}
    (out / "train_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


def apply_template(server: str, msgs: list[dict]) -> str:
    import urllib.request
    body = json.dumps({"messages": msgs, "chat_template_kwargs": {"enable_thinking": False}}).encode("utf-8")
    req = urllib.request.Request(server.rstrip("/") + "/apply-template", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["prompt"]


def first_diff(a: str, b: str) -> int:
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))


def compare_renders(samples: list[dict], served: list[str]) -> dict:
    """평가(llama-server) 생성 프롬프트와 학습 쪽(Unsloth 토크나이저 · 로컬 원본 토크나이저) 렌더 비교."""
    res = {"n": len(samples), "train_prompt_equal": 0, "hf_prompt_equal": 0, "train_full_startswith_served": 0,
           "hf_full_startswith_served": 0, "diffs": []}
    for s, p in zip(samples, served):
        for k in ("train", "hf"):
            if s[f"{k}_prompt"] == p:
                res[f"{k}_prompt_equal"] += 1
            else:
                i = first_diff(s[f"{k}_prompt"], p)
                res["diffs"].append({"id": s["id"], "side": k, "at": i, "train": s[f"{k}_prompt"][i:i + 40],
                                     "served": p[i:i + 40]})
            if s[f"{k}_full"].startswith(p):
                res[f"{k}_full_startswith_served"] += 1
    res["ok"] = all(res[k] == res["n"] for k in ("train_prompt_equal", "hf_prompt_equal", "train_full_startswith_served",
                                                 "hf_full_startswith_served"))
    return res


def cmd_render_compare(a) -> None:
    doc = json.loads(Path(a.renders).read_text(encoding="utf-8"))
    served = [apply_template(a.server, s["messages"]) for s in doc["samples"]]
    res = compare_renders(doc["samples"], served)
    res["system_sha256"] = doc["system_sha256"]
    Path(a.renders).with_name("render_compare.json").write_text(json.dumps(res, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "diffs"}, ensure_ascii=False))
    for d in res["diffs"][:4]:
        print(f"  다름 {d['id']} {d['side']} @{d['at']}: 학습 {d['train']!r} / 평가 {d['served']!r}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("smoke")
    p.add_argument("--config", choices=sorted(CONFIGS), default="b")
    p.add_argument("--max-len", type=int, required=True)
    p.add_argument("--steps", type=int, default=3)
    p.add_argument("--batch", type=int, default=BATCH)
    p.add_argument("--accum", type=int, default=ACCUM)
    p.add_argument("--n-train", type=int, default=4500, help="시간 추정용 학습 표본 수(필터 뒤 약 5천의 90%)")
    p = sub.add_parser("train")
    p.add_argument("--config", choices=sorted(CONFIGS), required=True)
    p.add_argument("--data", required=True)
    p.add_argument("--max-len", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--batch", type=int, default=BATCH)
    p.add_argument("--accum", type=int, default=ACCUM)
    p = sub.add_parser("render-compare")
    p.add_argument("--renders", default=str(OUT / "smoke_b" / "renders.json"))
    p.add_argument("--server", default="http://127.0.0.1:8082")
    a = ap.parse_args()
    {"smoke": cmd_smoke, "train": cmd_train, "render-compare": cmd_render_compare}[a.cmd](a)


if __name__ == "__main__":
    main()
