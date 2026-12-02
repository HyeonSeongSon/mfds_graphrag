"""질의 임베딩 클라이언트: 로컬 임베딩 서버(`scripts/embed_server.py`)를 부르고 질의 벡터를 디스크에 캐시한다.

캐시 키 = sha256(리비전 · 접두어 · 질의). 같은 질의는 서버 없이(적중) 바로 나온다. 캐시 폴더는 test 기준선이 끝난 뒤
백업 4에 넣는다(동결 목록 밖, 모델 리비전 · 가중치 · 색인 해시를 동결한다). 표준 라이브러리 + numpy + requests만 쓴다.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "cache" / "embed" / "query_cache"
DEFAULT_SERVER = "http://127.0.0.1:8083"


class EmbedError(Exception):
    infra = True  # 서버 응답 이상(run.py `_is_infra`)


def cache_key(text: str, prefix: str, revision: str) -> str:
    return hashlib.sha256(f"{revision}\n{prefix}\n{text}".encode("utf-8")).hexdigest()


def embed_query(text: str, *, prefix: str, revision: str, server: str = DEFAULT_SERVER,
                cache: Path = CACHE, timeout: float = 120.0) -> np.ndarray:
    """질의 → L2 정규화한 float32 벡터. 접두어는 호출 쪽(색인 메타의 `query_prefix`)이 넘긴다."""
    path = cache / f"{cache_key(text, prefix, revision)}.npy"
    if path.exists():
        return np.load(path)
    import requests
    r = requests.post(f"{server.rstrip('/')}/embed", json={"texts": [prefix + text]}, timeout=timeout)
    if r.status_code != 200:
        raise EmbedError(f"HTTP {r.status_code}")
    body = r.json()
    if body.get("revision") != revision:
        raise EmbedError("revision_mismatch")
    v = np.asarray(body["vectors"][0], dtype=np.float32)
    cache.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.npy")
    np.save(tmp, v)
    tmp.replace(path)
    return v
