"""mfds/load/extracted.py: 추출 엣지 적재(AMENDMENTS 4 근거 넷 · 5 합치기, 항목 6 테스트에서 regex 셋을 뺀 것).

합성 해석 결과와 고정 자료 법령 사전을 쓴다. 표본 재현 · 실데이터 셈은 git 밖 파일이 있을 때만 돈다.
"""

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pytest
import yaml
from lxml import etree

from mfds.load import extracted as E
from mfds.load.build import build_graph, load_exclusion
from mfds.load.graph import Graph
from mfds.refs import LawDict, article_set

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_load import BODIES, FIX, LAYOUT  # noqa: E402

X = E.extract_module()
SCHEMA = yaml.safe_load((ROOT / "schema" / "schema.yaml").read_text(encoding="utf-8"))
YAKSA, ENF, FOOD = "001783", "004138", "001805"
SNAP = X.SNAPSHOT
SAMPLE = ROOT / "data" / "cache" / "extract" / "sample_resolved.jsonl"
REAL = E.DEFAULT


@pytest.fixture(scope="module")
def ctx():
    laws = LawDict.from_xml(FIX / "law_list_mfds.xml", [FIX / "lsstmd_yaksa.xml"], [FIX / "law_list_all_p1.xml"])
    return X.Ctx(laws, article_set([FIX / f for f in BODIES.values()]))


@pytest.fixture(scope="module")
def gr(ctx):
    return E.Grounds(ctx.laws, ctx.family_rx)


def item(text, refs, hist=(), inf=(), is_key=False, law="", span=None):
    arts = list(dict.fromkeys(E.art_of(u) for u in refs if not u.startswith("anx:")))
    return {"text": text, "law": law, "is_key": is_key, "refs": list(refs), "article_uids": arts,
            "historical": list(hist), "historical_inferred": list(inf), "span": span, "path": "", "assist": []}


A31 = f"art:{YAKSA}:31"
P31 = f"par:{YAKSA}:31:1"


# ---- 근거 ----

def test_grounds_one_to_four(gr):
    assert gr.missing == ["약사법 시행규칙"]  # 식약처 법령 사전에 없어 적용 조문 없음(AMENDMENTS 5 (a))
    assert gr.cuts[YAKSA] == "20070411" and ENF not in gr.cuts  # 표에 없는 법령(약사법 시행령)
    assert gr.of(item("약사법 제31조", [A31], hist=[A31]), A31, "") == ("(1)",)
    # (2): (1)이 아닐 때만, 붙여 씀 · 띄움
    assert gr.of(item("구「약사법」 제31조", [A31]), A31, "") == ("(2)",)
    assert gr.of(item("구약사법 제31조", [A31]), A31, "") == ("(2)",)
    assert gr.of(item("구 약사법 제31조", [A31]), A31, "") == ("(2)",)
    assert gr.of(item("구 약사법(2007. 4. 11. 개정되기 전의 것) 제31조", [A31], hist=[A31]), A31, "") == ("(1)",)
    assert gr.of(item("구 식품위생법 제31조", [A31]), A31, "") == ()  # 다른 가족 이름
    assert E.head_form("구「약사법」 제31조", gr.rx(A31)) == "붙여 씀"
    assert E.head_form("구약사법 제31조", gr.rx(A31)) == "붙여 씀"
    assert E.head_form("구 약사법 제31조", gr.rx(A31)) == "띄움"
    assert E.head_form("구 「약사법」 제31조", gr.rx(A31)) == "띄움"
    assert gr.of(item("같은 법 제31조", [A31], inf=[A31]), A31, "") == ("(3)",)
    # (4): 공포일보다 앞선 날짜만(당일은 아님), 빈 날짜 · 표에 없는 법령은 쓰지 않음
    x = item("약사법 제31조", [A31])
    assert gr.of(x, A31, "20070410") == ("(4)",)
    assert gr.of(x, A31, "20070411") == () and gr.of(x, A31, "") == ()
    assert gr.of(item("약사법 시행령 제3조", [f"art:{ENF}:3"]), f"art:{ENF}:3", "19990101") == ()
    assert gr.of(item("약사법 제31조", [A31], hist=[A31]), A31, "20000101") == ("(1)", "(4)")


def test_mark_form_agrees_with_old_before(ctx, gr):
    rx = gr.rx(A31)
    cases = ["구 약사법(2011. 6. 7. 개정되기 전의 것) 제5조, 같은 법 제31조", "구「약사법」 제5조 및 같은 법 제31조",
             "구약사법 제5조와 같은 법 제31조", "약사법 제5조, 같은 법 제31조", "구 약사법 제5조 … 약사법 제7조, 같은 법 제31조",
             "구 「약사법」 제5조 같은 법 제31조", "식품위생법 제5조 같은 법 제31조"]
    forms = []
    for t in cases:
        pos = t.rindex("같은 법")
        assert bool(E.mark_form(t, pos, rx)) == X.old_before(ctx, t, pos, YAKSA), t
        forms.append(E.mark_form(t, pos, rx))
    assert forms == ["띄움", "붙여 씀", "붙여 씀", None, None, "띄움", None]
    assert E.OLD_MARK.pattern == X.OLD_MARK.pattern


# ---- 엣지 ----

def base_graph() -> tuple[Graph, set[str]]:
    g = Graph()
    g.node("case:1", {"ref_text": "", "date": "20200101"})
    g.node("case:2", {"ref_text": "약사법 제31조", "date": "20200101"})
    g.node("expc:1", {"date": "20000101"})
    g.node("decc:1", {"date": "20200101"})
    g.node("decc:2", {"date": ""})
    return g, {A31, P31, f"art:{YAKSA}:5"}


def rows_main():
    return [
        {"uid": "case:2", "kind": "prec", "items": [item("약사법 제31조", [A31], hist=[A31])]},  # 필드 있음: 셈만
        {"uid": "case:1", "kind": "prec", "items": [
            item("약사법 제31조제1항", [P31]),
            item("구 약사법(… 개정되기 전의 것) 제31조제1항제2호", [f"item:{YAKSA}:31:1:2"], hist=[A31]),
            item("약사법 별표 1", [f"anx:{YAKSA}:1"]),
            item("약사법 제99조", [f"art:{YAKSA}:99"])]},
        {"uid": "expc:1", "kind": "expc", "items": [item("약사법 제31조", [A31], is_key=True)]},
        {"uid": "decc:1", "kind": "decc", "items": [
            item("약사법 제5조", [f"art:{YAKSA}:5"], is_key=False),
            item("약사법 제5조", [f"art:{YAKSA}:5"], is_key=True),
            item("같은 법 제31조", [A31], hist=[A31]),
            item("같은 법 제31조", [A31], hist=[A31], inf=[])]},
        {"uid": "decc:2", "kind": "decc", "items": [item("같은 법 제31조", [A31], hist=[A31]),
                                                    item("같은 법 제31조", [A31], inf=[A31])]},
    ]


def test_build_edges_grounds_and_counts(gr):
    base, known = base_graph()
    out = E.build(rows_main(), base, known, gr)
    e = out.edges
    st = {k[len(E.P):]: v for k, v in out.stats.items()}
    # 필드 있는 판례: 추출 엣지 없음, 셈은 함
    assert not any(k[1] == "case:2" for k in e)
    assert st["문서 건너뜀(필드 있는 판례)"] == 1 and st["근거별 citation 건너뜀(필드 있는 판례) (1)"] == 1
    # 호 → 항으로 올림, 같은 문서 · 같은 대상의 현행 + 구법 인용은 AND → 거짓, 섞임 1
    assert e[("REFERENCES", "case:1", P31, "")] == {"source": "extracted", "historical": False}
    assert st["엣지 REFERENCES 합치며 섞임(거짓으로)"] == 1
    assert st["별표 참조(엣지 아님)"] == 1 and st["대상 노드 없음(엣지 아님)"] == 1
    # 해석례 is_key → INTERPRETS(같은 근거: (4) 2000-01-01 < 2007-04-11)
    assert e[("REFERENCES", "expc:1", A31, "")]["historical"] is True
    assert e[("INTERPRETS", "expc:1", A31, "")] == {"historical": True}
    # 같은 text 두 항목: is_key만 다르면 APPLIES는 참인 항목에서 생기고, citation은 1
    assert e[("APPLIES", "decc:1", f"art:{YAKSA}:5", "")] == {"historical": False}
    assert not any(k[0] in ("INTERPRETS", "APPLIES") and k[1].startswith("case:") for k in e)
    # 같은 text 두 항목에서 근거가 (1)과 (3)으로 갈리면 셈은 (1) + (3) 하나, 엣지는 둘 다 구법이라 참
    assert st["근거 citation 대상 (1) + (3)"] == 1
    assert e[("REFERENCES", "decc:2", A31, "")]["historical"] is True
    assert st["대상 문서 중 날짜 없음(근거 (4) 안 씀)"] == 1
    # 대상 citation(문서, text, 조문): case:1 31(현행 text) · 31(구 text) · 99, expc:1 31, decc:1 5 · 31, decc:2 31
    assert st["근거 citation 대상 전체"] == 7
    assert st["근거 citation 대상 없음"] == 3 and st["근거 citation 대상 (1)"] == 2 and st["근거 citation 대상 (4)"] == 1
    assert st["(4) 공포일 표 법령 중 사전에 없음(적용 조문 없음): 약사법 시행규칙"] == 1


def test_build_stops_on_unknown_document(gr):
    base, known = base_graph()
    with pytest.raises(SystemExit, match="그래프에 없다"):
        E.build([{"uid": "expc:9", "kind": "expc", "items": []}], base, known, gr)


def test_form_counts(gr):
    base, known = base_graph()
    t = "구「약사법」 제5조 및 같은 법 제31조"
    rows = [{"uid": "decc:1", "kind": "decc", "items": [
        item("구「약사법」 제5조", [f"art:{YAKSA}:5"]),
        item("같은 법 제31조", [A31], inf=[A31], span=[t.index("같은 법"), len(t)]),
        item("법 제31조", [A31], inf=[A31], law="구 약사법", span=[0, 3]),
        item("제31조", [A31], inf=[A31], span=None)]}]
    st = E.build(rows, base, known, gr, {"decc:1": t}, X.segment_start).stats
    assert st[E.P + "근거 (2) 형태 대상 붙여 씀"] == 1
    assert st[E.P + "근거 (3) 형태 대상 붙여 씀"] == 1
    assert st[E.P + "근거 (3) 형태 대상 모델 law '구 '"] == 1
    assert st[E.P + "근거 (3) 형태 대상 형태 못 정함"] == 1


def test_read_resolved_checks(tmp_path):
    p = tmp_path / "r.jsonl"
    rows = [{"uid": "expc:1", "kind": "expc", "config": "c", "items": []}]
    p.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert E.read_resolved(p, E.sha256(p), "c") == rows
    with pytest.raises(SystemExit, match="sha256"):
        E.read_resolved(p, "0" * 64, "c")
    with pytest.raises(SystemExit, match="설정 해시"):
        E.read_resolved(p, None, "d")
    p.write_text("".join(json.dumps(r) + "\n" for r in rows * 2), encoding="utf-8")
    with pytest.raises(SystemExit, match="두 번"):
        E.read_resolved(p, None, "c")
    with pytest.raises(SystemExit, match="없다"):
        E.read_resolved(tmp_path / "none.jsonl")


# ---- build_graph · CLI ----

@pytest.fixture()
def snap(tmp_path):
    import shutil
    for dst, src in LAYOUT.items():
        (tmp_path / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIX / src, tmp_path / dst)
    return tmp_path


def test_build_graph_with_extracted_matches_schema(snap, tmp_path, monkeypatch):
    rows = [{"uid": "case:612927", "kind": "prec", "config": X.CONFIG_HASH, "items": [item("약사법 제31조", [A31])]},
            {"uid": "case:618489", "kind": "prec", "config": X.CONFIG_HASH, "items": [item("약사법 제31조", [A31])]},
            {"uid": "expc:314666", "kind": "expc", "config": X.CONFIG_HASH,
             "items": [item("약사법 제31조제1항", [P31], is_key=True)]},
            {"uid": "decc:260117", "kind": "decc", "config": X.CONFIG_HASH,
             "items": [item("약사법 제31조", [A31], is_key=True)]}]
    p = tmp_path / "resolved.jsonl"
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    with pytest.raises(SystemExit, match="sha256"):  # 기록값과 다른 파일은 멈춤
        build_graph(snap, p)
    monkeypatch.setattr(E, "EXPECTED_RESOLVED", E.sha256(p))
    g = build_graph(snap, p)[0]
    types = SCHEMA["edges"]
    ext = {k: v for k, v in g.edges.items() if k[0] in ("INTERPRETS", "APPLIES")
           or (k[0] == "REFERENCES" and v.get("source") == "extracted")}
    assert {k[0] for k in ext} == {"REFERENCES", "INTERPRETS", "APPLIES"}
    assert not any(k[1] == "case:618489" for k in ext)  # 필드 있는 판례
    for (t, s, d, _), props in ext.items():
        assert set(props) <= set(types[t]["props"])
        frm = types[t]["from"]
        assert g.nodes[s][0] in (frm if isinstance(frm, list) else [frm]) and g.nodes[d][0] in types[t]["to"]
    base = build_graph(snap)[0]  # 추출 없이는 지금과 같음
    assert {k: v for k, v in g.edges.items() if k not in ext} == base.edges
    # eval 제외: 제외 노드에 닿는 추출 엣지가 빠진다
    ex = tmp_path / "ex.json"
    ex.write_text(json.dumps({"disposition": [], "case": ["612927"], "drug_disposition": []}), encoding="utf-8")
    g.exclude(load_exclusion(ex))
    assert not any(k[1] == "case:612927" for k in g.edges)


def test_cli_stops_on_other_snapshot(snap, monkeypatch):
    from mfds.load import __main__ as cli
    monkeypatch.setattr(sys, "argv", ["mfds.load", "--snapshot", str(snap), "--mode", "full", "--dry-run"])
    with pytest.raises(SystemExit, match="기준이다"):
        cli.main()


# ---- 표본 재현 · 실데이터(git 밖 파일이 있을 때만) ----

def _dates(want: set[str]) -> dict[str, str]:
    field = {"prec": "선고일자", "expc": "해석일자", "decc": "의결일자"}
    out = {}
    for kind, (prefix, idf, _) in X.KINDS.items():
        for p in (SNAP / "decisions" / kind / "body").glob("*.xml"):
            f = {e.tag: X.one_line(e.text) for e in etree.parse(str(p)).getroot()}
            uid = f"{prefix}:{f.get(idf) or p.stem}"
            if uid in want:
                out[uid] = f.get(field[kind], "")
    return out


@pytest.mark.skipif(not (SAMPLE.exists() and SNAP.exists()), reason="표본 · 스냅숏 없음(git 제외)")
def test_sample_reproduces_amendments4_counts():
    assert E.sha256(SAMPLE)[:12] == "b6a02318d021"
    rows = X.read_jsonl(SAMPLE)
    ctx = X.snapshot_ctx()
    gr = E.Grounds(ctx.laws, ctx.family_rx)
    dates = _dates({r["uid"] for r in rows})
    per: dict[tuple, set] = {}
    forms = Counter()
    for r in rows:
        for it in r["items"]:
            for a in it["article_uids"]:
                if a.startswith("art:"):
                    b = gr.of(it, a, dates.get(r["uid"], ""))
                    per.setdefault((r["uid"], it["text"], a), set()).update(b)
                    if "(2)" in b:
                        forms[E.head_form(it["text"], gr.rx(a))] += 1
    basis = Counter(" + ".join(sorted(b)) or "없음" for b in per.values())
    assert basis == {"없음": 412, "(1)": 19, "(1) + (4)": 2, "(4)": 29, "(3)": 14, "(2)": 4}
    edge = defaultdict(list)
    for (uid, _, a), b in per.items():
        edge[(uid, a)].append(bool(b))
    e = Counter("모두 표시" if all(v) else "섞임" if any(v) else "없음" for v in edge.values())
    assert len(edge) == 269 and e == {"모두 표시": 45, "섞임": 1, "없음": 223}
    assert sum(forms.values()) == 4  # (2) 형태 분해(AMENDMENTS 10에 적을 값)
    print("(2) 형태", dict(forms))


@pytest.mark.skipif(not (REAL.exists() and SNAP.exists()), reason="해석 결과 · 스냅숏 없음(git 제외)")
def test_real_citation_counts():
    rows = E.read_resolved(REAL, E.EXPECTED_RESOLVED, X.CONFIG_HASH)
    base = Graph()
    for kind, (prefix, idf, _) in X.KINDS.items():
        dfield = {"prec": "선고일자", "expc": "해석일자", "decc": "의결일자"}[kind]
        for p in (SNAP / "decisions" / kind / "body").glob("*.xml"):
            f = {e.tag: e.text for e in etree.parse(str(p)).getroot()}
            ref = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", f.get("참조조문") or "")).strip()
            base.node(f"{prefix}:{f.get(idf) or p.stem}", {"ref_text": ref, "date": f.get(dfield) or ""})
    ctx = X.snapshot_ctx()
    st = {k[len(E.P):]: v for k, v in E.build(rows, base, set(), E.Grounds(ctx.laws, ctx.family_rx)).stats.items()}
    skip = "건너뜀(필드 있는 판례)"
    assert st["문서 대상"] == 2242 and st[f"문서 {skip}"] == 723
    # refs.py AMENDMENTS 12 판으로 다시 해석한 값(AMENDMENTS 13). 잠금 refs 판(AMENDMENTS 10)은 대상 (446, 212) ·
    # 건너뜀 (228, 68) · 항목별 (680, 302, 22)였다. 차이: 사전 밖 법령 · 고시 이름 뒤 조문이 약사법 · 식품위생법 구법 조문으로
    # 잘못 붙던 (1) 7항목이 빠지고(대상 4 = 심판 1문서 4항목, 건너뜀 3), 판례 1항목이 약사법(1) → 약사법 시행령(3)으로 바뀜
    assert (st["근거별 citation 대상 (1)"], st["근거별 citation 대상 (3)"]) == (442, 212)
    assert (st[f"근거별 citation {skip} (1)"], st[f"근거별 citation {skip} (3)"]) == (225, 69)
    # 항목마다 그대로 센 값: 기준 단위와의 차이는 같은 text 항목 중복(1) 6과 별표 uid(3) 22(이 관계는 그대로)
    flat_h = sum(len(x["historical"]) for r in rows for x in r["items"])
    flat_i = sum(len(x["historical_inferred"]) for r in rows for x in r["items"])
    anx_i = sum(1 for r in rows for x in r["items"] for a in x["historical_inferred"] if a.startswith("anx:"))
    assert (flat_h, flat_i, anx_i) == (673, 303, 22)
