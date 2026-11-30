"""API 추출 결과(`scripts/extract.py check --resolved`) → `REFERENCES {source:'extracted'}` · `INTERPRETS` · `APPLIES`.

PLAN 704행 · 부록 B1 판정 C(LLM) · D2, AMENDMENTS 4(구법 근거 넷) · 5(엣지 합치기). 판정 C가 LLM이라 AMENDMENTS 5 (b)의
regex 엣지는 만들지 않는다.

- 대상 문서: 참조조문 필드가 없는 판례(`ref_text`가 빔) · 해석례 · 심판. 필드 있는 판례는 `source:'field'` 엣지가 있어
  추출 엣지를 만들지 않는다(셈은 한다)
- 엣지: 항목의 `refs` uid마다 조 · 항으로 올린 대상(`graph.article_or_paragraph`). 해석례 is_key 항목은 `INTERPRETS`도,
  심판 is_key 항목은 `APPLIES`도 만든다. 같은 문서 · 같은 대상으로 합칠 때 historical은 모두 참일 때만 참(`Graph.edge`)
- 구법 근거(`grounds`, 조문 단위): (1) refs.py 표시 (2) (1)이 아니고 text가 "구" 표기 + 그 조문 법령 가족 이름으로 시작
  (3) extract.py `historical_inferred` (4) 문서 날짜 < 그 조문 법령의 전부개정 공포일(`PROMULGATION`, 표에 없는 법령 ·
  빈 날짜는 쓰지 않음). 하나라도 참이면 historical
- 근거 셈 단위(citation): (문서, 항목 text, `art:` 조문). 같은 키는 근거별 OR로 합친다(`scripts/amend5_regex_mixed.py`
  표본 셈과 같은 단위). 합치기는 셈에만 쓰고 엣지는 항목마다 만든다(is_key는 그 항목 값)
- 화면 · stats에는 건수만 남긴다(문서 본문 · 인용 text 없음)
"""

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from mfds.load.graph import Graph, article_or_paragraph

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "data" / "cache" / "extract" / "results_resolved.jsonl"
# 2026-11-28 배치 결과(PLAN 1106행): results.jsonl f03bb0bf0d3f…. 해석 결과는 refs.py AMENDMENTS 12 판으로 다시 만든 것
# (2026-11-30, `extract.py check results.jsonl --all --resolved`, 13문서 16항목 변화, AMENDMENTS 13). 이전 판(잠금 refs)
# 7ddc37a69ee669e7b67e878d94c36e8290a9f807f9345a2c91e73702104c1ea1은 results_resolved_v1refs.jsonl · 외장 백업 2에 있다.
EXPECTED_RESOLVED = "f505d023e844b38b2b3322a6a62400bd0785c073c640ac9911b768c66bef6b11"
EXPECTED_RESULTS = "f03bb0bf0d3fb127e0dcb2cf0f4dcb57c31393b7b90a32c6271a9774f35958a5"
# docs/schema.md "추출 엣지의 구법 표시" 공포일 표(AMENDMENTS 4). 약사법 시행규칙은 식약처 법령 사전에 없다(AMENDMENTS 5 (a))
PROMULGATION = {"식품위생법": "20090206", "식품위생법 시행령": "20090806", "식품위생법 시행규칙": "20090812",
                "약사법": "20070411", "약사법 시행규칙": "20080115", "의료기기법": "20110407", "화장품법": "20110804"}
OLD_HEAD = re.compile(r"^구\s?「?\s?")   # 근거 (2): amend5_regex_mixed.py glued()와 같은 정규식
OLD_MARK = re.compile(r"구\s?「?$")      # 근거 (3) 형태 셈: extract.OLD_MARK와 같은 정규식(테스트로 대조)
P = "extracted."


def extract_module():
    """`scripts/extract.py`를 `extract`라는 이름 하나로 불러온다(테스트 · amend5 스크립트와 같은 모듈 객체).
    extract가 `mfds.load.build`를 import하므로 함수 안에서 늦게 부른다."""
    p = str(ROOT / "scripts")
    if p not in sys.path:
        sys.path.insert(0, p)
    import extract
    return extract


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def read_resolved(path: Path, expected: str | None = EXPECTED_RESOLVED, config: str | None = None) -> list[dict]:
    """해석 결과 행. 파일 해시(전체 64자) · 설정 해시 · uid 중복을 확인하고 어긋나면 멈춘다."""
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"추출 해석 결과가 없다: {path}")
    if expected and sha256(path) != expected:
        raise SystemExit(f"{path.name} sha256이 기록값과 다르다(기록 {expected[:12]}, 지금 {sha256(path)[:12]})")
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    if config:
        bad = Counter(r.get("config", "")[:12] for r in rows if r.get("config") != config)
        if bad:
            raise SystemExit(f"설정 해시가 extract.CONFIG_HASH({config[:12]})와 다른 행: {dict(bad)}")
    dup = [u for u, n in Counter(r["uid"] for r in rows).items() if n > 1]
    if dup:
        raise SystemExit(f"같은 문서가 두 번 있다: {dup[:3]}")
    return rows


def cut_dates(laws) -> tuple[dict[str, str], list[str]]:
    """(법령ID → 공포일, 사전에 없는 표 이름). 이름은 법령 정식 이름(`laws.title`)으로 맞춘다."""
    by_title = {t: lid for lid, t in laws.title.items()}
    cuts = {by_title[n]: d for n, d in PROMULGATION.items() if n in by_title}
    return cuts, sorted(n for n in PROMULGATION if n not in by_title)


def head_form(text: str, rx) -> str | None:
    """근거 (2)의 "구" 표기 형태: text가 "구" 표기 + 가족 이름으로 시작하면 붙여 씀 · 띄움, 아니면 None."""
    m = OLD_HEAD.match(text)
    if not (m and rx and rx.match(text, m.end())):
        return None
    return "띄움" if " " in m.group(0) else "붙여 씀"


def mark_form(text: str, pos: int, rx, lo: int = 0) -> str | None:
    """extract.old_before와 같은 판정에 형태를 붙인다: pos 앞(lo부터) 마지막 가족 이름 바로 앞 "구" 표기 → 붙여 씀 · 띄움."""
    if rx is None:
        return None
    last = None
    for m in rx.finditer(text, lo, pos):
        last = m
    if last is None:
        return None
    mark = OLD_MARK.search(text[max(lo, last.start() - 3):last.start()])
    if not mark:
        return None
    return "띄움" if " " in mark.group(0) else "붙여 씀"


class Grounds:
    """근거 판정 도구: 법령 사전 · 가족 이름 정규식 · 공포일 표."""

    def __init__(self, laws, family_rx: dict):
        self.laws, self.family_rx = laws, family_rx
        self.cuts, self.missing = cut_dates(laws)

    def rx(self, art: str):
        return self.family_rx.get(self.laws.root(art.split(":")[1]))

    def of(self, item: dict, art: str, date: str) -> tuple[str, ...]:
        """한 항목 · 한 조문(`art:법령:조`)의 근거 목록. 비면 현행."""
        lid = art.split(":")[1]
        out = []
        if art in item["historical"]:
            out.append("(1)")
        elif head_form(item["text"], self.rx(art)):
            out.append("(2)")
        if art in item["historical_inferred"]:
            out.append("(3)")
        if lid in self.cuts and date and date < self.cuts[lid]:
            out.append("(4)")
        return tuple(out)

    def form3(self, item: dict, art: str, text: str | None, segment_start) -> str:
        """근거 (3)의 형태(건수 보고용): 첫 자리 앞 마지막 가족 이름의 "구" 표기, 없으면 law 보조의 모델 law "구 "."""
        span = item.get("span")
        if text and span:
            a = span[0]
            f = mark_form(text, a, self.rx(art), segment_start(text, a))
            if f:
                return f
        if re.match(r"^\s*구\s", item.get("law") or ""):
            return "모델 law '구 '"
        return "형태 못 정함"


def art_of(uid: str) -> str:
    """조 · 항 · 호 uid → 조 uid(`art:법령:조`)."""
    _, law, art, *_ = uid.split(":")
    return f"art:{law}:{art}"


def build(rows: list[dict], base: Graph, known: set[str], grounds: Grounds, texts: dict[str, str] | None = None,
          segment_start=None) -> Graph:
    """해석 결과 행 → 추출 엣지 그래프(stats 포함). 행의 문서가 `base` 노드에 없으면 멈춘다."""
    out = Graph()
    st = out.stats
    texts = texts or {}
    seg = segment_start or (lambda text, pos: 0)
    for name in grounds.missing:
        st[f"{P}(4) 공포일 표 법령 중 사전에 없음(적용 조문 없음): {name}"] += 1
    cite: dict[tuple[str, str, str], list] = {}   # 키 → [묶음, 근거 집합, (2) 형태, (3) 형태, 약사법+시행규칙]
    flags: dict[tuple[str, str, str], list[bool]] = defaultdict(list)
    for r in rows:
        uid, kind = r["uid"], r["kind"]
        node = base.nodes.get(uid)
        if node is None:
            raise SystemExit(f"추출 결과 문서가 그래프에 없다: {uid}")
        props = node[1]
        target = not (kind == "prec" and props.get("ref_text"))
        group = "대상" if target else "건너뜀(필드 있는 판례)"
        st[f"{P}문서 {group}"] += 1
        date = props.get("date") or ""
        if target and not date:
            st[f"{P}대상 문서 중 날짜 없음(근거 (4) 안 씀)"] += 1
        for it in r["items"]:
            for a in it["article_uids"]:
                if not a.startswith("art:"):
                    continue
                b = grounds.of(it, a, date)
                key = (uid, it["text"], a)
                c = cite.setdefault(key, [group, set(), None, None, False])
                c[1] |= set(b)
                if "(2)" in b and c[2] is None:
                    c[2] = head_form(it["text"], grounds.rx(a))
                if "(3)" in b and c[3] is None:
                    c[3] = grounds.form3(it, a, texts.get(uid), seg)
                if grounds.laws.title.get(a.split(":")[1]) == "약사법" and "시행규칙" in it["text"]:
                    c[4] = True
            if not target:
                continue
            if kind == "prec" and it["is_key"]:
                st[f"{P}판례 is_key 참(쓰지 않음)"] += 1
            types = ["REFERENCES"]
            if it["is_key"] and kind == "expc":
                types.append("INTERPRETS")
            elif it["is_key"] and kind == "decc":
                types.append("APPLIES")
            for ref in it["refs"]:
                if ref.startswith("anx:"):
                    st[f"{P}별표 참조(엣지 아님)"] += 1
                    continue
                dst = article_or_paragraph(ref, known)
                if dst is None:
                    st[f"{P}대상 노드 없음(엣지 아님)"] += 1
                    continue
                h = bool(grounds.of(it, art_of(ref), date))
                for t in types:
                    out.edge(t, uid, dst, {"source": "extracted", "historical": h} if t == "REFERENCES"
                             else {"historical": h})
                    flags[(t, uid, dst)].append(h)
    for (group, bs, f2, f3, yaksa) in cite.values():
        st[f"{P}근거 citation {group} 전체"] += 1
        st[f"{P}근거 citation {group} {' + '.join(sorted(bs)) or '없음'}"] += 1
        for x in bs:
            st[f"{P}근거별 citation {group} {x}"] += 1
        if f2:
            st[f"{P}근거 (2) 형태 {group} {f2}"] += 1
        if f3:
            st[f"{P}근거 (3) 형태 {group} {f3}"] += 1
        if yaksa and group == "대상":
            st[f"{P}약사법 조문인데 항목 text에 시행규칙(AMENDMENTS 5 한계 셈)"] += 1
    for (t, s, d), fl in flags.items():
        final = out.edges[(t, s, d, "")]["historical"]
        assert final == all(fl), (t, s, d)
        st[f"{P}엣지 {t} historical {'참' if final else '거짓'}"] += 1
        if any(fl) and not all(fl):
            st[f"{P}엣지 {t} 합치며 섞임(거짓으로)"] += 1
    return out


def load(snapshot: Path, path: Path, base: Graph, known: set[str], laws, articles: set[str]) -> Graph:
    """`build_graph`용: 해석 결과 파일을 읽어 추출 엣지 그래프를 만든다. Ctx는 build_graph의 법령 사전 · 조문 집합으로.
    파일 해시는 부를 때의 `EXPECTED_RESOLVED`(모듈 값)와 대조한다."""
    X = extract_module()
    rows = read_resolved(path, EXPECTED_RESOLVED, X.CONFIG_HASH)
    ctx = X.Ctx(laws, articles)
    docs, _ = X.load_docs(Path(snapshot))  # 제외 목록은 extract 기본값(eval/exclusion_ids.json): 추출 때와 같은 문서 집합
    texts = {d["uid"]: d["text"] for d in docs}
    g = build(rows, base, known, Grounds(laws, ctx.family_rx), texts, X.segment_start)
    g.stats[f"{P}해석 결과 파일 sha256 앞 12자 {sha256(path)[:12]}"] += 1
    return g
