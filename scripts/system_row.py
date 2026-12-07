"""'시스템' 행(PREREG 4-5 294행 "경로를 포함한 전체 파이프라인", AMENDMENTS 21): 파이프라인 검색 순위를 기존 test 기록에서 읽는다.

답변 파이프라인(`mfds.pipeline.answer.run`)의 검색 순위는
    units = merge(Text2Cypher 결과 uid(경로가 cypher일 때), to_units(기본 검색 순위))   # 앞 K=5개
이고, 4B graph 답변 test 기록의 `subgraph_doc.units`에 그대로 남아 있다(서브그래프 글자 예산으로 본문이 잘리기 전 순위).
이 값을 시스템 행 순위로 쓴다. 경로 분류 형식 오류면 `subgraph_doc`이 없고, refuse면 빈 서브그래프라 둘 다 빈 목록(적중 없음)이다.
읽은 순위가 다음 재구성과 문항마다 같은지도 확인하고, 하나라도 다르면 멈춘다:
- 경로 · Cypher uid: 같은 답변 기록(`route`, `cypher.uids`)
- 기본 검색(graph) 순위: 같은 동결 코드 · 같은 입력(공문서는 원문, 구어체는 같은 정규화 캐시)으로 돈 graph 검색 test 기록(`ranked`)
- `merge` · `to_units`: 동결 코드 그대로 import한다.
검색 기록에 있는 문항(검색 정답이 있는 유형)만 쓴다. 출력은 `eval/score.py --retrieval`이 읽는 형식이고, 옆 파일(meta)에 두 원천
기록의 경로 · sha256 · config 해시와 재구성 대조 결과를 적는다.

    python scripts/system_row.py --answers data/runs/answer_4b_graph/test.jsonl --retrieval data/runs/graph/test.jsonl \\
        --out data/runs/system_graph/test.jsonl
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
import prereg  # noqa: E402
from mfds.pipeline import answer as A  # noqa: E402
from mfds.pipeline import retrieve  # noqa: E402


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def meta_of(p: Path) -> dict:
    mp = p.with_suffix(".meta.json")
    if not mp.exists():
        raise SystemExit(f"{p.as_posix()}: 옆 파일 {mp.name}이 없다")
    m = json.loads(mp.read_text(encoding="utf-8"))
    if m.get("partial") or m.get("git_dirty"):
        raise SystemExit(f"{p.as_posix()}: partial 또는 미커밋 변경이 있는 실행은 쓰지 않는다")
    return m


def system_units(ans: dict | None, ranked: list[str]) -> tuple[list[str], str]:
    """답변 기록 하나 + 기본 검색 순위 → (파이프라인 순위 앞 K개, 경로)."""
    if ans is None:
        raise ValueError("답변 기록 없음")
    r = (ans.get("route") or {}).get("route")
    if r is None:
        return [], "format_error"
    if r == "refuse":
        return [], "refuse"
    front = ((ans.get("cypher") or {}).get("uids") or []) if r == "cypher" else []
    return A.merge(front, retrieve.to_units(ranked)), r


def recorded_units(ans: dict) -> list[str]:
    """답변 기록에 남은 파이프라인 순위(`subgraph_doc.units`). 형식 오류면 문서가 없어 빈 목록."""
    if "subgraph_doc" not in ans:
        raise ValueError(f"{ans.get('id')}: 답변 기록에 subgraph_doc 칸이 없다(파이프라인 실행 기록이 아님)")
    doc = ans["subgraph_doc"]
    return list(doc["units"]) if doc else []


def build(answers: list[dict], retrieval: list[dict]) -> tuple[list[dict], Counter]:
    by_id = {a["id"]: a for a in answers}
    out, routes = [], Counter()
    for rec in retrieval:
        ans = by_id.get(rec["id"])
        rebuilt, r = system_units(ans, rec.get("ranked") or [])
        units = recorded_units(ans)
        if units != rebuilt:
            raise ValueError(f"{rec['id']}: 기록된 순위 {units}와 재구성 {rebuilt}이 다르다")
        routes[r] += 1
        out.append({"id": rec["id"], "ranked": units, "route": r, "input": rec.get("input")})
    return out, routes


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", required=True)
    ap.add_argument("--retrieval", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    ap_, rp, out = Path(args.answers), Path(args.retrieval), Path(args.out)
    if out.exists():
        raise SystemExit(f"{out.as_posix()}: 출력이 이미 있다")
    am, rm = meta_of(ap_), meta_of(rp)
    if am.get("split") != rm.get("split") or am.get("set") != rm.get("set"):
        raise SystemExit("답변 · 검색 기록의 split · set이 다르다")
    recs, routes = build(read_jsonl(ap_), read_jsonl(rp))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = len(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines())
    meta = {"system": "system_row", "task": "retrieval", "derived": True, "split": rm.get("split"), "set": rm.get("set"),
            "input": rm.get("input"), "types": rm.get("types"), "partial": False, "git_commit": git, "git_dirty": dirty,
            "tool_sha256": prereg.sha256(Path(__file__)),
            "sources": {k: {"path": p.as_posix(), "sha256": prereg.sha256(p), "config_sha256": m.get("config_sha256"),
                            "git_commit": m.get("git_commit")} for k, p, m in (("answers", ap_, am), ("retrieval", rp, rm))},
            "routes": dict(routes), "ranked_from": "answers.subgraph_doc.units",
            "rebuild_check": {"compared": len(recs), "mismatch": 0}}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"# 기록 {len(recs):,}, 경로 {dict(routes)} → {out.as_posix()}")


if __name__ == "__main__":
    main()
