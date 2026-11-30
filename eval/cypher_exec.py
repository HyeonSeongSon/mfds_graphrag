"""Text2Cypher 실행 · 결과 정규화(PLAN B4, PREREG 4-3). `eval/run.py`(모델 쿼리 실행)와 `eval/score_cypher.py`(정답 템플릿
실행 · 채점)가 같이 쓴다. 2주차 D4 저녁 동결 때 채점 코드로 해시를 기록한다.

## 실행(`execute`)
- 읽기 전용 세션(`READ_ACCESS`)에서 `begin_transaction(timeout=5)`로 돌리고 **커밋하지 않고 늘 롤백한다**. 이미 닫힌
  트랜잭션(타임아웃 등)의 롤백 예외는 삼키고 원래 상태 분류를 둔다.
- 결과는 `fetch(LIMIT + 1)`로 받아 앞 200행(`RESULT_ROW_MAX`)만 남기고, 201행째가 있으면 `over_limit`을 표시한다.
- 상태: `ok` · `syntax_error` · `timeout` · `runtime_error` · `forbidden`(쓰기 시도 · `LOAD CSV` · `apoc.`). 채점에서는 ok가
  아니면 모두 오답이다. DB 연결 실패(`ServiceUnavailable` · `SessionExpired`)는 문항 결과가 아니라 예외로 올린다(이어서 실행).

## 결과 해석(2026-11-30 사용자 결정, 결과를 보기 전. PREREG 4-3은 "정규 ID 집합이 같으면 정답"만 정함)
1. **정규 ID 집합:** 모든 칸을 펼쳐(노드는 `uid` 속성, 리스트 · 맵은 안까지) 그 의도 정답 종류(`KIND`)의 uid만 모은다.
   이름 · 번호 칸은 무시하고, 같은 종류 uid를 더 내면 집합이 달라 오답이다. 순서 · 중복 행은 무시한다.
2. **T6 숫자:** 결과 전체에서 숫자 값이 정확히 하나일 때 그 값. 없거나 둘 이상이면 답 없음(오답).
3. **T2:** (성분 uid 집합, 판정, DurRule uid 집합). 판정 문자열(`금기` · `해당없음`) 칸이 있으면 그 값, 없으면 규칙이
   있으면 금기(정답 템플릿과 같은 정의). 두 판정이 함께 나오면 답 없음. 성분 uid를 순서 없는 집합으로 보는 것은
   PREREG의 (uid, uid, …) 튜플보다 약간 느슨하다(사용자 결정, AMENDMENTS에 명시).
정답 템플릿 결과와 모델 결과는 **같은 함수(`extract`)**로 정규화한다.
"""

from __future__ import annotations

import re
import time
from typing import Any

LIMIT = 200          # PREREG RESULT_ROW_MAX(Text2Cypher 실행 결과 제한)
TIMEOUT_S = 5.0      # PLAN B4 시간 제한
NO_QUERY = "NO_QUERY"

# 의도 → 정답 uid 종류(접두어). M4 템플릿은 고시 조문(admart:)도 낸다(m4_resolved_t2c 36문항 중 6문항 · uid 9개).
KIND: dict[str, tuple[str, ...]] = {
    "m1_delegated_articles": ("art:",),
    "m2_case_ref_delegated": ("art:",),
    "m2_disposition_basis_delegated": ("art:",),
    "m3_pair_and_pregnancy": ("ing:",),
    "m3_pair_and_age": ("ing:",),
    "m4_citing_articles": ("art:", "admart:"),
}
T2 = "t2_pair_contraindication"
VERDICTS = ("금기", "해당없음")

STATUSES = ("ok", "syntax_error", "timeout", "runtime_error", "forbidden")


# ---------------------------------------------------------------- 출력 해석


_FENCE = re.compile(r"^\s*```[A-Za-z]*\s*\n?(.*?)\n?\s*```\s*$", re.S)


def strip_fences(text: str) -> str:
    """앞뒤 공백과 코드 울타리(```cypher … ```)를 뗀다(`scripts/bakeoff/run_probe.py`와 같은 동작)."""
    s = (text or "").strip()
    m = _FENCE.match(s)
    return m.group(1).strip() if m else s


def parse_output(text: str) -> str:
    """모델 출력 → `NO_QUERY` 또는 쿼리 문자열. 울타리 · 공백을 뗀 출력이 정확히 `NO_QUERY`일 때만 거절로 본다
    (다른 글과 섞이면 쿼리로 보고 실행한다)."""
    s = strip_fences(text)
    return NO_QUERY if s == NO_QUERY else s


_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
_BANNED = re.compile(r"load\s+csv|apoc\s*\.", re.I)


def forbidden(text: str) -> bool:
    """주석을 떼고 백틱을 푼 뒤(대소문자 무시) `LOAD CSV` · `apoc.`이 있는가."""
    s = _COMMENT.sub(" ", text).replace("`", "")
    return bool(_BANNED.search(s))


# ---------------------------------------------------------------- 값 정규화


def canon_value(v: Any) -> Any:
    """드라이버 값 → JSON 가능 값. 노드 {uid, labels}, 관계 {type, uid}, 경로 {nodes, relationships}."""
    from neo4j.graph import Node, Path, Relationship

    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, Node):
        return {"uid": v.get("uid"), "labels": sorted(v.labels)}
    if isinstance(v, Relationship):
        return {"type": v.type, "uid": v.get("uid")}
    if isinstance(v, Path):
        return {"nodes": [canon_value(n) for n in v.nodes], "relationships": [canon_value(r) for r in v.relationships]}
    if isinstance(v, dict):
        return {str(k): canon_value(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [canon_value(x) for x in v]
    return str(v)  # 날짜 · 공간 값 등


def canon_rows(records) -> list[dict]:
    return [{k: canon_value(x) for k, x in r.items()} for r in records]


def leaves(v: Any):
    """정규화한 값의 잎(문자열 · 숫자 · bool · None)을 모두 낸다."""
    if isinstance(v, dict):
        for x in v.values():
            yield from leaves(x)
    elif isinstance(v, list):
        for x in v:
            yield from leaves(x)
    else:
        yield v


def is_empty(rows: list[dict]) -> bool:
    """빈 결과: 0행이거나 모든 행의 모든 값이 null(내 해석, 2026-11-30)."""
    return all(x is None for r in rows for x in r.values())


# ---------------------------------------------------------------- 결과 해석(정답 · 모델 공용)


def _strings(rows: list[dict]) -> list[str]:
    return [x for x in leaves(rows) if isinstance(x, str)]


def _numbers(rows: list[dict]) -> list[float]:
    return [x for x in leaves(rows) if isinstance(x, (int, float)) and not isinstance(x, bool)]


def extract(intent: str, rows: list[dict]):
    """결과 행 → 정규형. 집합 의도: 정렬한 uid 목록. T6: 숫자 또는 None. T2: {ings, verdict, rules} 또는 None."""
    if intent in KIND:
        return sorted({s for s in _strings(rows) if s.startswith(KIND[intent])})
    if intent.startswith("t6_"):
        nums = _numbers(rows)
        return nums[0] if len(nums) == 1 else None
    if intent == T2:
        ss = _strings(rows)
        rules = sorted({s for s in ss if s.startswith("dur:")})
        verdicts = {s for s in ss if s in VERDICTS}
        if len(verdicts) > 1:
            return None
        verdict = verdicts.pop() if verdicts else ("금기" if rules else "해당없음")
        return {"ings": sorted({s for s in ss if s.startswith("ing:")}), "verdict": verdict, "rules": rules}
    raise ValueError(f"모르는 의도: {intent}")


def same(intent: str, got, want) -> bool:
    """결과 일치(주 지표). 답 없음(None)은 늘 오답."""
    if got is None or want is None:
        return False
    if intent.startswith("t6_"):
        return float(got) == float(want)
    return got == want


def jaccard(got: list[str] | None, want: list[str] | None) -> float | None:
    """집합 의도의 부분 일치(보조). 둘 다 비면 1."""
    if got is None or want is None:
        return None
    a, b = set(got), set(want)
    return 1.0 if not a and not b else len(a & b) / len(a | b)


# ---------------------------------------------------------------- 실행


def _classify(e: Exception) -> str:
    code = getattr(e, "code", "") or ""
    if "Syntax" in code or type(e).__name__ == "CypherSyntaxError":
        return "syntax_error"
    if "TransactionTimedOut" in code or "Terminated" in code:
        return "timeout"
    if "AccessMode" in code or "ForbiddenOnReadOnlyDatabase" in code:
        return "forbidden"
    return "runtime_error"


def execute(driver, text: str, params: dict | None = None, timeout: float = TIMEOUT_S, limit: int = LIMIT) -> dict:
    """읽기 전용 · 시간 제한 · 행 제한 실행. 늘 롤백한다. DB 연결 실패는 예외로 올린다."""
    from neo4j import READ_ACCESS
    from neo4j.exceptions import ServiceUnavailable, SessionExpired

    t0 = time.perf_counter()
    out = {"status": "ok", "n_rows": 0, "over_limit": False, "rows": [], "error": None}
    if forbidden(text):
        return {**out, "status": "forbidden", "error": "banned_clause", "t_exec": 0.0}
    with driver.session(default_access_mode=READ_ACCESS) as s:
        tx = None
        try:
            tx = s.begin_transaction(timeout=timeout)
            recs = tx.run(text, params or {}).fetch(limit + 1)
            out["over_limit"] = len(recs) > limit
            out["rows"] = canon_rows(recs[:limit])
            out["n_rows"] = len(out["rows"])
        except (ServiceUnavailable, SessionExpired):
            raise
        except Exception as e:  # noqa: BLE001 모델 쿼리의 모든 실패는 상태로 남긴다
            out.update(status=_classify(e), error=(getattr(e, "code", None) or type(e).__name__), rows=[], n_rows=0)
        finally:
            if tx is not None:
                try:
                    tx.rollback()
                except Exception:  # noqa: BLE001 이미 닫힌 트랜잭션
                    pass
    out["t_exec"] = round(time.perf_counter() - t0, 4)
    return out
