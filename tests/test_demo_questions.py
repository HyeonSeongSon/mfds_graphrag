"""데모 질문 자동 판정(scripts/demo_questions.py judge). 서버 · Neo4j 없이 돈다."""

import copy
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import demo_questions as D  # noqa: E402

SPEC = {"cite": ["art:013453:13"], "graph": ["art:013453:13"]}
REC = {"status": "ok", "input_text": "정규화 문장", "subgraph": ["art:013453:13", "par:013453:13:1"],
       "route": {"route": "cypher", "intent": "x"}, "cypher": {"status": "ok", "uids": ["art:013453:13"]},
       "answer": {"answer": "시행령 제13조입니다.", "citations": ["par:013453:13:1"], "verdict": None, "refuse": False}}


def fails(spec=SPEC, normalized="정규화 문장", **change) -> set[str]:
    rec = copy.deepcopy(REC)
    for k, v in change.items():
        (rec["answer"] if k in rec["answer"] else rec)[k] = v
    return {k for k, ok in D.judge(spec, rec, normalized).items() if not ok}


def test_paragraph_citation_passes_as_article_unit() -> None:
    assert fails() == set()


def test_search_only_hit_is_not_graph_tracing() -> None:
    assert fails(cypher={"status": "empty", "uids": []}) == {"그래프 추적"}
    assert fails(cypher=None, route={"route": "search", "intent": "x"}) == {"그래프 추적"}


def test_japanese_refusal_and_outside_citation_fail() -> None:
    assert fails(answer="제13조에 있きます.") == {"일본어 없음"}
    assert "거절 아님" in fails(refuse=True)
    assert fails(citations=["art:013453:13", "art:013453:99"]) == {"인용이 subgraph 안"}
    assert {"인용이 subgraph 안", "기대 근거 인용"} <= fails(citations=[])


def test_silent_missing_normalization_fails() -> None:
    assert fails(normalized=None) == {"정규화 걸림"}
    assert fails(normalized="다른 문장") == {"정규화 걸림"}


def test_verdict_and_question_file() -> None:
    assert fails({"cite": ["art:013453:13"], "verdict": "금기"}) == {"verdict"}
    specs = yaml.safe_load(D.QUESTIONS.read_text(encoding="utf-8"))
    assert {"consumer1", "consumer2", "multi1"} <= set(specs) and not specs["multi1"]["use"]
    assert all(v["question"] and v["cite"] for v in specs.values())
