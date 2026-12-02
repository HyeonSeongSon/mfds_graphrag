"""구어체 질의 정규화(PREREG 4-2-1 · 4-5, 2주차 D4): 일반인 말투 질문을 공문서체 질문으로 바꾼다.

**표준 라이브러리 + `requests`만 쓰는 독립 파일**이다(다른 `mfds.pipeline` 모듈 · `eval/run.py`를 import하지 않는다). 12-03 저녁 동결 뒤
`llm.py` 같은 파일이 바뀌어도 동결한 config 해시가 어긋나지 않게 하기 위해서다. `mfds/pipeline/__init__.py`는 비어 있다.

    apply(cfg, item, text, ctx=None) -> str        # 정규화한 문장(공문서 문항 · 구어체가 아니면 text 그대로)
    cache_entry(cfg, text) -> dict | None          # 서버 호출 없이 캐시 항목만 조회(폴백 집계 · 사전 채움 검증용)

단계:
1. 사전 힌트(결정적): 질문 속 성분 한글명(`data/aliases/ingredient_ko.tsv`)을 그래프 이름(사전 uid에서 `ing:`을 뗀 값 = `Ingredient.name`)과 짝지어
   목록으로 만든다. `source_en`은 쓰지 않는다(그래프 이름과 어긋나는 행이 있다).
2. LLM 바꿔 쓰기: `cfg["normalizer_server"]`의 4B에 `configs/prompts/normalize.md`(시스템) + 힌트 + 원문(온도 · max_tokens는 cfg).
3. 결과 검증: 응답은 왔지만 형식이 틀리면(빈 응답 · 잘림 · 과장 길이 · 줄바꿈 다수 · think 누출) **`error`로 두지 않고 원문을 입력으로 쓰고**
   캐시에 `fallback` 사유를 남긴다(온도 0이라 재시도해도 같은 결과이고, `error`가 쌓이면 `run.py`가 연속 3건에서 실행을 멈춘다). 서버 연결 ·
   HTTP 오류 · 타임아웃은 폴백이 아니라 인프라 예외(`requests` 예외 · `NormalizeError`, 재시도 후 `error`).

캐시 `data/cache/normalize/<sha256>.json`. 키 = (프롬프트 해시 · 사전 해시 · 정규화 모델 파일 해시(`cfg["normalizer_model"]`) · temperature ·
max_tokens · 이 파일 자신의 sha256 · 원문). `cfg["normalizer_cache_only"]`가 참이면 미스에서 `CacheMiss`(조용히 다른 모델이 정규화하지 않게).

cfg 키(모두 `normalizer_` 접두): `server`, `model`(64자 sha256), `temperature`, `max_tokens`, `cache_only`(없으면 거짓), `prompt`(없으면 기본 경로).
`cfg["query_normalizer"]`는 `run.py` · `systems.py`가 이 모듈을 부를지 정하는 스위치이며 여기서는 읽지 않는다.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "cache" / "normalize"
DICT_TSV = ROOT / "data" / "aliases" / "ingredient_ko.tsv"
PROMPT_DEFAULT = "configs/prompts/normalize.md"

MAX_LEN_FACTOR = 3        # 결과 길이 한도 = 원문 길이 × 3 + MAX_LEN_PAD
MAX_LEN_PAD = 50
MAX_LINES = 3             # 결과 줄 수 한도(질문 한두 문장)
_HANGUL = re.compile("[가-힣]")
_LABEL = re.compile(r"^\s*(정규화\s*(한|된)?\s*(질문|문장)|질문|답변)\s*[:：]\s*")


class NormalizeError(Exception):
    """재시도할 만한 인프라 성격의 실패(HTTP 오류 · 캐시 미스). `run.py`의 `_is_infra`가 `infra = True`로 알아본다."""
    infra = True


class CacheMiss(NormalizeError):
    """`normalizer_cache_only`인데 캐시에 없음(사전 채움 누락 신호)."""


# ---------------------------------------------------------------- 해시


def _lf_sha256(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


@lru_cache(maxsize=1)
def code_sha256() -> str:
    """이 파일 자신의 sha256(줄 끝 CRLF → LF). 힌트 규칙 · 형식 검증이 이 파일 안에 있어 캐시 키에 넣는다."""
    return _lf_sha256(Path(__file__).read_bytes())


# ---------------------------------------------------------------- 사전 힌트


def load_dict(path: str | None = None) -> tuple[dict[str, str], str | None]:
    """(한글명 → 그래프 이름, 사전 파일 sha256). 한글이 든 이름만. 없으면 (빈 사전, None). 경로를 안 주면 `DICT_TSV`."""
    return _load_dict(str(path or DICT_TSV))


@lru_cache(maxsize=4)
def _load_dict(path: str) -> tuple[dict[str, str], str | None]:
    p = Path(path)
    if not p.exists():
        return {}, None
    raw = p.read_bytes()
    lines = [x for x in raw.decode("utf-8").splitlines() if x and not x.startswith("#")]
    out: dict[str, str] = {}
    for line in lines[1:]:          # 머리줄(uid · ko_name · source_en) 건너뜀
        cols = line.split("\t")
        if len(cols) < 2 or not _HANGUL.search(cols[1]):
            continue
        uid = cols[0]
        out.setdefault(cols[1].strip(), uid[4:] if uid.startswith("ing:") else uid)
    return out, _lf_sha256(raw)


def hints(text: str, ko: dict[str, str] | None = None) -> list[tuple[str, str]]:
    """질문 속 성분 한글명 → 그래프 이름. 긴 이름 우선, 이미 잡힌 구간과 겹치면 버린다. 질문에 나온 순서로 반환."""
    if ko is None:
        ko = load_dict()[0]
    taken: list[tuple[int, int]] = []
    first: dict[str, int] = {}
    for name in sorted(ko, key=lambda n: (-len(n), n)):
        start = text.find(name)
        while start != -1:
            end = start + len(name)
            if all(end <= a or start >= b for a, b in taken):
                taken.append((start, end))      # 이름이 나온 모든 자리를 막아야 짧은 이름이 그 안에 다시 걸리지 않는다
                first.setdefault(name, start)   # 안내는 이름당 한 번(처음 나온 자리)
            start = text.find(name, end if name else start + 1)
    return [(n, ko[n]) for n, _ in sorted(first.items(), key=lambda kv: kv[1])]


def user_message(text: str, hint: list[tuple[str, str]]) -> str:
    if not hint:
        return f"질문: {text}"
    lines = "\n".join(f"- {n} → {g}" for n, g in hint)
    return f"성분 힌트(한글명 → 그래프 이름):\n{lines}\n\n질문: {text}"


# ---------------------------------------------------------------- 결과 검증


def validate(text: str, out: str, finish_reason: str | None) -> tuple[str, str | None]:
    """(입력으로 쓸 문장, 폴백 사유). 사유가 있으면 문장은 원문이다."""
    if finish_reason == "length":
        return text, "truncated"
    s = _LABEL.sub("", (out or "").strip()).strip().strip('"“”').strip()
    if not s:
        return text, "empty"
    if "<think>" in s or "</think>" in s:
        return text, "think_leak"
    if len(s) > MAX_LEN_FACTOR * len(text) + MAX_LEN_PAD:
        return text, "too_long"
    if len([ln for ln in s.splitlines() if ln.strip()]) > MAX_LINES:
        return text, "too_many_lines"
    return " ".join(s.split()), None


# ---------------------------------------------------------------- 캐시


def _cfg(cfg: dict, key: str):
    return cfg[f"normalizer_{key}"]       # 없으면 KeyError(코드 · 설정 버그는 터뜨린다)


def _prompt_path(cfg: dict) -> Path:
    return ROOT / (cfg.get("normalizer_prompt") or PROMPT_DEFAULT)


def cache_key(cfg: dict, text: str) -> str:
    payload = {
        "prompt": _lf_sha256(_prompt_path(cfg).read_bytes()),
        "dict": load_dict()[1],
        "model": _cfg(cfg, "model"),
        "temperature": _cfg(cfg, "temperature"),
        "max_tokens": _cfg(cfg, "max_tokens"),
        "code": code_sha256(),
        "text": text,
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _path(key: str) -> Path:
    return CACHE_DIR / f"{key}.json"


def _read(key: str) -> dict | None:
    p = _path(key)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _write(key: str, entry: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _path(key).with_suffix(".tmp")
    tmp.write_text(json.dumps(entry, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    os.replace(tmp, _path(key))


def cache_entry(cfg: dict, text: str) -> dict | None:
    """서버를 부르지 않고 캐시 항목 `{text, fallback, hints, output}`만 조회."""
    return _read(cache_key(cfg, text))


# ---------------------------------------------------------------- 생성


def _generate(cfg: dict, text: str) -> dict:
    import requests
    prompt = _prompt_path(cfg).read_text(encoding="utf-8")
    hint = hints(text)
    body = {"messages": [{"role": "system", "content": prompt}, {"role": "user", "content": user_message(text, hint)}],
            "temperature": _cfg(cfg, "temperature"), "max_tokens": _cfg(cfg, "max_tokens"),
            "chat_template_kwargs": {"enable_thinking": False}}
    r = requests.post(f"{str(_cfg(cfg, 'server')).rstrip('/')}/v1/chat/completions", json=body, timeout=300)
    if r.status_code != 200:
        raise NormalizeError(f"HTTP {r.status_code}")
    ch = r.json()["choices"][0]
    out = (ch.get("message") or {}).get("content") or ""
    norm, why = validate(text, out, ch.get("finish_reason"))
    return {"text": norm, "fallback": why, "hints": [list(h) for h in hint], "output": out}


def apply(cfg: dict, item: dict, text: str, ctx=None) -> str:
    """구어체 문항(`orig_id`가 있는 것)이면 정규화한 문장, 아니면 text 그대로."""
    if not item.get("orig_id"):
        return text
    key = cache_key(cfg, text)
    entry = _read(key)
    if entry is None:
        if cfg.get("normalizer_cache_only"):
            raise CacheMiss(f"normalize cache miss: {key[:12]}")
        entry = _generate(cfg, text)
        _write(key, entry)
    return entry["text"]
