"""순위 목록 → 조문 단위 변환, RRF 결합, 파이프라인 설정 읽기.

조문 단위는 채점과 같은 함수(`eval/score.py`의 `article_unit`: 항 · 호 → 조문, 별표 청크 → 별표)를 쓴다. RRF(k=60)는 두 순위 목록을
**먼저 조문 단위로 바꾼 뒤** 결합한다(구현 세부, dev에서 노드 단위와 비교할 수 있음).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def article_unit(uid: str) -> str:
    if str(ROOT / "eval") not in sys.path:
        sys.path.insert(0, str(ROOT / "eval"))
    import score
    return score.article_unit(uid)


def to_units(ranked: list[str]) -> list[str]:
    """순서를 지키며 조문 단위로 바꾸고 중복을 뺀다."""
    out: list[str] = []
    seen: set[str] = set()
    for u in ranked:
        a = article_unit(u)
        if a not in seen:
            seen.add(a)
            out.append(a)
    return out


def rrf(lists: list[list[str]], k: int = 60) -> list[str]:
    """Reciprocal Rank Fusion: 점수 = Σ 1 / (k + 순위). 조문 단위 목록을 넣는다. 동점은 앞 목록의 순위를 따른다."""
    score: dict[str, float] = {}
    first: dict[str, tuple[int, int]] = {}
    for li, items in enumerate(lists):
        for r, u in enumerate(items, 1):
            score[u] = score.get(u, 0.0) + 1.0 / (k + r)
            first.setdefault(u, (li, r))
    return sorted(score, key=lambda u: (-score[u], first[u]))


def load_pipeline(path: Path | None = None) -> dict:
    import yaml
    return yaml.safe_load((path or ROOT / "configs" / "pipeline.yaml").read_text(encoding="utf-8"))
