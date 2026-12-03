"""mfds/pipeline/subgraph.py: 렌더 형식(조문 · 항 · 별표 · 고시 조문 · DurRule), 이웃 방향 표시, 예산 자르기 · 결정성. Neo4j 없이."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mfds.pipeline import subgraph as SG  # noqa: E402

CFG = {**SG.DEFAULTS}


def art(uid, law="식품위생법", head="제7조(기준)", body="본문", paras=None):
    return {"kind": "article", "uid": uid, "law": law, "head": head, "body": body, "paras": paras or []}


def test_split_head() -> None:
    assert SG.split_head("제2조(정의) 이 법에서 쓰는 말은\n1. 가") == ("제2조(정의)", "이 법에서 쓰는 말은\n1. 가")
    assert SG.split_head("제44조의2(제목)\n① 본문") == ("제44조의2(제목)", "① 본문")
    assert SG.split_head("제11조 (결강) 교육 중") == ("제11조 (결강)", "교육 중")
    assert SG.split_head("머리 없는 글\n둘째") == ("머리 없는 글", "둘째")


def test_render_lines_and_ids() -> None:
    nodes = {
        "art:1:7": art("art:1:7", paras=[{"uid": "par:1:7:1", "no": 1, "text": "① 첫째 항\n1. 호"},
                                          {"uid": "par:1:7:2", "no": 2, "text": "② 둘째 항"}]),
        "art:1:8": art("art:1:8", head="제8조(금지)", body="항 없는 본문\n둘째 줄"),
        "anx:1:1": {"kind": "annex", "uid": "anx:1:1", "law": "식품위생법 시행규칙", "no": "7-2", "title": "처분기준", "chunk": "청크"},
        "admart:9:3": {"kind": "admart", "uid": "admart:9:3", "law": "어떤 고시", "head": "제3조(목적)", "body": "고시 본문"},
        "dur:pair:a:b": {"kind": "dur", "uid": "dur:pair:a:b", "text": "a와 b는 병용금기"},
    }
    nbs = {"art:1:7": [{"rel": "하위 위임", "uid": "art:2:3", "kind": "article", "law": "식품위생법 시행령", "head": "제3조(위임)", "body": "x" * 500},
                       {"rel": "상위 위임", "uid": "art:0:1", "kind": "article", "law": "상위법", "head": "제1조", "body": ""},
                       {"rel": "근거 고시", "uid": "adm:5", "kind": "rule", "name": "어떤 고시"}]}
    doc = SG.render(list(nodes), nodes, nbs, CFG, ["(질의 결과) 개수: 3"])
    lines = doc["text"].split("\n")
    assert lines[0] == "(질의 결과) 개수: 3"
    assert lines[1] == "[art:1:7] [식품위생법] 제7조(기준)"
    assert lines[2] == "[par:1:7:1] 제1항 첫째 항 1. 호"                  # 원문자 뺌, 줄바꿈 → 공백
    assert lines[4] == "[art:0:1] (상위 위임) [상위법] 제1조"              # 이웃은 관계 순서(상위 → 하위 → 근거 고시)
    assert lines[5].startswith("[art:2:3] (하위 위임) [식품위생법 시행령] 제3조(위임): ") and lines[5].endswith(SG.ELLIPSIS)
    assert len(lines[5].split(": ", 1)[1]) == CFG["neighbor_chars"]
    assert lines[6] == "[adm:5] (근거 고시) 어떤 고시"
    assert "[art:1:8] [식품위생법] 제8조(금지): 항 없는 본문 둘째 줄" in lines
    assert "[anx:1:1] [식품위생법 시행규칙] 별표 7의2 처분기준: 청크" in lines
    assert "[admart:9:3] [어떤 고시] 제3조(목적): 고시 본문" in lines
    assert "[dur:pair:a:b] a와 b는 병용금기" in lines
    assert doc["ids"] == ["art:1:7", "par:1:7:1", "par:1:7:2", "art:0:1", "art:2:3", "adm:5", "art:1:8", "anx:1:1",
                          "admart:9:3", "dur:pair:a:b"]
    assert doc["n_chars"] == len(doc["text"]) and doc["dropped"] == {"body": 0, "neighbors": 0}
    assert SG.render(list(nodes), nodes, nbs, CFG, ["(질의 결과) 개수: 3"]) == doc   # 결정적


def test_budget_drops_neighbors_then_bodies() -> None:
    nodes = {f"art:1:{i}": art(f"art:1:{i}", head=f"제{i}조", body="가" * 300) for i in range(1, 6)}
    nbs = {u: [{"rel": "하위 위임", "uid": f"art:2:{i}{j}", "kind": "article", "law": "령", "head": "제1조", "body": "나" * 300}
               for j in range(3)] for i, u in enumerate(nodes)}
    cfg = {**CFG, "max_chars": 1700, "body_chars": 300}
    doc = SG.render(list(nodes), nodes, nbs, cfg)
    assert doc["n_chars"] <= 1700
    assert doc["dropped"]["body"] == 0 and doc["dropped"]["neighbors"] > 0      # 본문 5개는 다 들어가고 이웃이 잘림
    assert all(u in doc["ids"] for u in nodes)
    small = SG.render(list(nodes), nodes, nbs, {**cfg, "max_chars": 700})
    assert small["n_chars"] <= 700 and small["dropped"]["body"] >= 1        # 예산이 작으면 뒤 본문부터 빠짐
    assert small["ids"][0] == "art:1:1"


def test_paragraph_budget_and_duplicate_neighbors() -> None:
    paras = [{"uid": f"par:1:7:{i}", "no": i, "text": "다" * 100} for i in range(1, 6)]
    nodes = {"art:1:7": art("art:1:7", paras=paras), "art:1:9": art("art:1:9", head="제9조")}
    nbs = {"art:1:7": [{"rel": "하위 위임", "uid": "art:1:9", "kind": "article", "law": "식품위생법", "head": "제9조", "body": ""}]}
    doc = SG.render(list(nodes), nodes, nbs, {**CFG, "body_chars": 250})
    assert [i for i in doc["ids"] if i.startswith("par:")] == ["par:1:7:1", "par:1:7:2", "par:1:7:3"]  # 항 합계 250자에서 멈춤
    assert doc["text"].count("[art:1:9]") == 1          # 이미 본문으로 들어간 노드는 이웃 줄로 다시 넣지 않음


def test_empty_and_missing() -> None:
    e = SG.empty()
    assert e["text"] == "" and e["ids"] == [] and e["units"] == []
    doc = SG.render(["art:x:1"], {}, {}, CFG)
    assert doc["text"] == "[art:x:1]" and doc["ids"] == ["art:x:1"]


def test_chunks_match_embed_texts_rule() -> None:
    body = "가" * 2500
    assert [len(c) for c in SG.chunks(body)] == [1000, 1000, 500]
    assert SG.settings({"subgraph": {"max_chars": 10}})["max_chars"] == 10 and SG.settings(None) == SG.DEFAULTS
