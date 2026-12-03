"""벡터 검색: 외부 정확 색인(`data/cache/embed/eval_index.npy` · `.json`)을 numpy로 읽어 `index @ q` 정확 코사인으로 비교한다.

근거 노드 종류만 비교한다(PLAN B2): Article · Paragraph · Annex(별표 청크) · AdminArticle(고시 조문) · DurRule. 처분 · 판례 ·
해석례 · 심판 행은 순위에 올리지 않는다(조문 단위 변환에서 그대로 남아 벡터 기준선이 부당하게 낮아지기 때문).
상위 k개 행을 고른 뒤 별표 청크는 별표 uid로 합친다(색인 `uids`가 이미 별표 uid). 조문 단위 변환은 `retrieve.py`.
`all_kinds=True`는 그래프 검색의 시작 노드용(필터 없음).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = frozenset({"Article", "Paragraph", "Annex", "AdminArticle", "DurRule"})


class VectorIndex:
    def __init__(self, vectors: np.ndarray, uids: list[str], labels: list[str], meta: dict | None = None,
                 ids: list[str] | None = None) -> None:
        """ids: 행별 벡터 id(별표 청크는 `uid#순번`, `scripts/embed_texts.py`). 없으면 uids로 대신한다(청크 번호 0)."""
        if not (len(vectors) == len(uids) == len(labels)):
            raise ValueError("색인 행 수가 uid · 라벨 수와 다름")
        if ids is not None and len(ids) != len(uids):
            raise ValueError("색인 행 수가 ids 수와 다름")
        self.vectors, self.uids, self.labels, self.meta = vectors, uids, labels, meta or {}
        self.ids = list(ids) if ids is not None else list(uids)
        self.evidence = np.array([lab in EVIDENCE for lab in labels], dtype=bool)
        self._rows: dict[str, list[tuple[int, int]]] | None = None

    @classmethod
    def load(cls, name: str = "eval", root: Path | None = None) -> "VectorIndex":
        d = (root or ROOT / "data" / "cache" / "embed")
        meta = json.loads((d / f"{name}_index.json").read_text(encoding="utf-8"))
        vec = np.load(d / f"{name}_index.npy")
        return cls(vec, meta["uids"], meta["labels"], {k: v for k, v in meta.items() if k not in ("ids", "uids", "labels")},
                   ids=meta.get("ids"))

    def chunk_scores(self, q: np.ndarray, uid: str) -> list[tuple[int, float]]:
        """한 노드(별표)의 청크별 코사인: [(청크 번호, 점수)](점수 내림차순, 동점은 번호 순). 색인에 없으면 []."""
        if self._rows is None:
            rows: dict[str, list[tuple[int, int]]] = {}
            for i, (u, vid) in enumerate(zip(self.uids, self.ids)):
                no = int(vid.rsplit("#", 1)[1]) if "#" in vid and vid.rsplit("#", 1)[1].isdigit() else 0
                rows.setdefault(u, []).append((i, no))
            self._rows = rows
        got = self._rows.get(uid, [])
        if not got:
            return []
        idx = np.array([i for i, _ in got])
        s = self.vectors[idx] @ q.astype(self.vectors.dtype)
        out = [(no, float(sc)) for (_, no), sc in zip(got, s)]
        return sorted(out, key=lambda x: (-x[1], x[0]))

    @property
    def query_prefix(self) -> str:
        return self.meta.get("query_prefix", "")

    @property
    def revision(self) -> str:
        return self.meta.get("revision", "")

    def top(self, q: np.ndarray, k: int = 20, all_kinds: bool = False) -> list[tuple[str, float, str]]:
        """코사인 상위 k행 → (uid, 점수, 라벨) 목록(점수 내림차순). 같은 uid(별표 청크)는 가장 높은 행만 남긴다."""
        s = self.vectors @ q.astype(self.vectors.dtype)
        if not all_kinds:
            s = np.where(self.evidence, s, -np.inf)
        k = min(k, int(np.isfinite(s).sum()))
        if k <= 0:
            return []
        idx = np.argpartition(-s, k - 1)[:k]
        idx = idx[np.argsort(-s[idx], kind="stable")]
        out, seen = [], set()
        for i in idx:
            u = self.uids[i]
            if u in seen:
                continue
            seen.add(u)
            out.append((u, float(s[i]), self.labels[i]))
        return out
