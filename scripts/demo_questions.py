"""데모 질문을 운영 구성(Q5 · 정규화 포함)으로 돌려 합격 조건을 본다(4주차 [DQ] · [G7]).

    python scripts/demo_questions.py --index eval|full --out data/runs/demo/<이름>.jsonl [--only multi2 ...]

- 질문 · 합격 조건: `configs/demo_questions.yaml`. `--only`가 없으면 `use: true`인 질문만 돈다.
- 파이프라인은 고치지 않고 부르기만 한다. 설정은 `answer_q5_final_test.yaml`(28 동결)을 메모리에서만 읽어 `normalizer_cache_only`를 끈다.
- 정규화: `normalize.apply`는 문항에 `orig_id`가 없으면 오류 없이 원문을 쓴다. 그래서 모든 질문에 `orig_id`를 넣고, 정규화 캐시 항목이
  실제로 있는지 확인한다(서빙은 들어온 질문이 구어체인지 구분할 수 없으므로 모두 정규화한다).
- 필요한 것: llama 서버(8082, Q5) · 임베딩 서버(8083) · Neo4j. `--index`는 지금 DB에 맞는 것을 준다(색인 행 수 · 노드 수를 출력).
- `human`이 있는 질문은 답의 뜻을 사람이 읽고 따로 판정한다. 출력 파일이 이미 있으면 멈춘다.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
from mfds.pipeline.retrieve import article_unit  # noqa: E402

QUESTIONS = ROOT / "configs" / "demo_questions.yaml"
CONFIG = ROOT / "configs" / "run" / "answer_q5_final_test.yaml"
KANA = re.compile("[぀-ヿ]")


def judge(spec: dict, rec: dict, normalized: str | None) -> dict[str, bool]:
    """자동 판정. normalized: 정규화 캐시 항목의 문장(항목이 없으면 None)."""
    a = rec.get("answer") or {}
    cites = a.get("citations") or []
    units = {article_unit(u) for u in cites}
    out = {"상태 ok": rec.get("status") == "ok",
           "거절 아님": a.get("refuse") is False,
           "정규화 걸림": normalized is not None and rec.get("input_text") == normalized,
           "인용이 subgraph 안": bool(cites) and set(cites) <= set(rec.get("subgraph") or []),
           "기대 근거 인용": set(spec["cite"]) <= units,
           "일본어 없음": not KANA.search(a.get("answer") or "")}
    if "verdict" in spec:
        out["verdict"] = a.get("verdict") == spec["verdict"]
    if "graph" in spec:   # 검색 덕분에 맞힌 것은 그래프 추적이 아니다
        cy = rec.get("cypher") or {}
        out["그래프 추적"] = ((rec.get("route") or {}).get("route") == "cypher" and cy.get("status") == "ok"
                          and set(spec["graph"]) <= {article_unit(u) for u in cy.get("uids") or []})
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    import yaml
    specs = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", choices=["eval", "full"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", nargs="+", choices=sorted(specs))
    args = ap.parse_args()
    if args.out.exists():
        raise SystemExit(f"{args.out.as_posix()}가 이미 있다(덮어쓰지 않음)")
    import run as R
    from mfds.pipeline import normalize, systems
    from mfds.pipeline.vector import VectorIndex
    cfg = {**yaml.safe_load(CONFIG.read_text(encoding="utf-8")), "normalizer_cache_only": False}
    ctx = R.Ctx(cfg, R.DEFAULT_LIMITS["local"], ROOT / "eval" / "evalset" / "v1-r1")
    index = VectorIndex.load(args.index)
    ctx.cache["vindex"] = index
    nodes = ctx.driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"]
    print(f"# 색인 {args.index} {len(index.uids):,}행 · 그래프 노드 {nodes:,}")
    rows = []
    for name in args.only or [k for k, v in specs.items() if v["use"]]:
        spec = specs[name]
        q = spec["question"]
        t = time.perf_counter()
        rec = systems.answer({"id": f"demo:{name}", "orig_id": f"demo:{name}", "type": "demo", "question": q}, q, ctx, "answer")
        sec = round(time.perf_counter() - t, 2)
        entry = normalize.cache_entry(cfg, q)
        check = judge(spec, rec, entry["text"] if entry else None)
        rows.append({"id": f"demo:{name}", "name": name, "question": q, "index": args.index, "index_rows": len(index.uids),
                     "graph_nodes": nodes, "t_sec": sec, "fallback": entry["fallback"] if entry else "항목 없음",
                     "check": check, "record": rec})
        a, cy = rec.get("answer") or {}, rec.get("cypher") or {}
        print(f"\n## {name} — 자동 판정 {'통과' if all(check.values()) else '불합격'}, {sec}초\n  질문: {q}\n  정규화: {rec.get('input_text')} "
              f"(fallback {rows[-1]['fallback']})\n  경로: {rec.get('route')}\n  답: {a.get('answer')}\n  verdict {a.get('verdict')} · 인용 {a.get('citations')}")
        if cy:
            print(f"  조회: {cy.get('status')} {cy.get('uids')}\n    " + str(cy.get("query")).replace("\n", "\n    "))
        print("  " + " · ".join(f"{k} {'O' if v else 'X'}" for k, v in check.items()))
        if "human" in spec:
            print(f"  사람 판정 필요: {spec['human']}")
    ctx.close()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in rows), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
