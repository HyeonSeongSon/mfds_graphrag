"""학습 형식 토큰 길이(어댑터 B, AMENDMENTS 24). mfds-train 환경에서 돈다(토크나이저는 mfds-graphrag에 없다).

    python scripts/ft_lengths.py [--base data/ft/base_paraphrase.jsonl ...] [--max-len N --write-exclude]

- 학습 형식 그대로 잰다: Qwen3 대화 템플릿, 생각 끔, 시스템 = configs/prompts/text2cypher_head.md(read_text 그대로),
  사용자 = 원문 질문, 어시스턴트 = 정답(Cypher 또는 NO_QUERY).
- 원문마다 "원문 전체 토큰 + max(원문 질문 토큰 × 2, 60)"의 최대를 학습 최대 길이 후보로 낸다(바꿔 쓰기는 질문만 달라진다).
- 가장 긴 원문 질문의 토큰 수(교사 최대 출력 토큰을 정하는 근거)도 낸다.
- --report를 주면 결과(시스템 토큰 · 의도별 최대 · p99 · 여유 포함 최대 · 가장 긴 질문 토큰 · 입력 파일 해시)를
  data/ft/lengths_report.json에 쓴다. 24 초안 g0가 토크나이저 없이 대조하고, 입력 해시로 원문이 바뀌었는지 본다.
- --max-len과 --write-exclude를 주면 그 길이(여유 포함)를 넘는 원문 id를 data/ft/length_exclude.json에 쓴다
  (`ft_data.py base`가 두 모드 모두에서 읽어 뺀다).
화면에는 건수 · 토큰 수만 낸다.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "qwen3-4b" / "hf"
HEAD = ROOT / "configs" / "prompts" / "text2cypher_head.md"
OUT = ROOT / "data" / "ft"
MARGIN_MULT, MARGIN_MIN = 2, 60
REPORT = OUT / "lengths_report.json"
sys.path.insert(0, str(ROOT / "eval"))
import prereg  # noqa: E402  (sha256: .json · .jsonl은 LF 정규화, 24 초안 g0와 같은 함수)


def messages(system: str, question: str, answer: str | None) -> list[dict]:
    m = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    if answer is not None:
        m.append({"role": "assistant", "content": answer})
    return m


def render(tok, system: str, question: str, answer: str | None) -> str:
    return tok.apply_chat_template(messages(system, question, answer), tokenize=False,
                                   add_generation_prompt=answer is None, enable_thinking=False)


def n_tokens(tok, text: str) -> int:
    return len(tok(text, add_special_tokens=False)["input_ids"])


def main() -> None:
    from transformers import AutoTokenizer
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", nargs="*", default=[str(OUT / "base_paraphrase.jsonl"), str(OUT / "base_template.jsonl")])
    ap.add_argument("--max-len", type=int)
    ap.add_argument("--write-exclude", action="store_true")
    ap.add_argument("--report", action="store_true", help=f"결과를 {REPORT.name}에 쓴다(24 초안 g0가 토크나이저 없이 대조)")
    a = ap.parse_args()
    tok = AutoTokenizer.from_pretrained(MODEL)
    system = HEAD.read_text(encoding="utf-8")
    sys_tokens = n_tokens(tok, render(tok, system, '', None))
    print(f"시스템 프롬프트 {sys_tokens}토큰(빈 질문 + 생성 프롬프트 포함)")
    worst_need, worst_q, excl = 0, 0, []
    report = {"system_tokens": sys_tokens, "head_sha256": prereg.sha256(HEAD), "inputs": {}, "per_intent": {}}
    for path in a.base:
        p = Path(path)
        if not p.exists():
            continue
        rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        per = defaultdict(list)
        for r in rows:
            full = n_tokens(tok, render(tok, system, r["question"], r["cypher"]))
            qtok = n_tokens(tok, r["question"])
            need = full + max(qtok * MARGIN_MULT, MARGIN_MIN)
            per[r["intent"]].append((full, need))
            worst_need, worst_q = max(worst_need, need), max(worst_q, qtok)
            if a.max_len and need > a.max_len:
                excl.append(r["id"])
        print(f"{p.name}: 원문 {len(rows)}")
        report["inputs"][p.name] = {"sha256": prereg.sha256(p), "rows": len(rows)}
        for k, v in sorted(per.items(), key=lambda x: -max(n for _, n in x[1])):
            fulls = sorted(f for f, _ in v)
            p99 = fulls[min(len(fulls) - 1, int(len(fulls) * 0.99))]
            print(f"  {k}: 최대 {fulls[-1]} · p99 {p99} · 여유 포함 최대 {max(n for _, n in v)}")
            report["per_intent"].setdefault(p.name, {})[k] = {"max": fulls[-1], "p99": p99,
                                                              "max_need": max(n for _, n in v)}
    print(f"학습 최대 길이 후보(여유 포함 최대): {worst_need}, 가장 긴 원문 질문 {worst_q}토큰")
    report.update({"max_need": worst_need, "max_question_tokens": worst_q,
                   "margin": {"mult": MARGIN_MULT, "min": MARGIN_MIN}})
    if a.report:
        with REPORT.open("w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
        print(f"→ {REPORT} sha256 {prereg.sha256(REPORT)[:12]}")
    if a.max_len:
        print(f"--max-len {a.max_len}를 넘는 원문 {len(excl)}개")
        if a.write_exclude:
            (OUT / "length_exclude.json").write_text(json.dumps({"max_len": a.max_len, "ids": sorted(set(excl))},
                                                                ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
            print(f"→ {OUT / 'length_exclude.json'}")


if __name__ == "__main__":
    main()
