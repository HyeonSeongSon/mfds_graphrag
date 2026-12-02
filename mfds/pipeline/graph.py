"""그래프 검색: 평가용 그래프를 한 번에 메모리로 읽어 인접 리스트로 두고, 시작 노드에서 1~2홉 확장한 뒤 **근거 노드 종류만** 순위에 올린다.

시작 노드(종류를 기록해 PREREG 4-5 귀속에 쓴다):
  ① `law` · `article`: `refs.Resolver`로 질문 속 법령명 · 조문(조문 없는 법령명은 `Resolver.pattern` + `by_key`로 Law 노드),
  ② `ingredient`: 성분명(Ingredient `name` · `aliases` · `base`) + 한글명 사전(`data/aliases/ingredient_ko.tsv`),
  ③ `vector:<라벨>`: 모든 노드 종류에 대한 벡터 상위 N(필터 없음, PLAN B2). 라벨이 Case · Disposition이면 `case_disposition`으로 묶어 적는다.
확장: 구법 참조(`historical`) 엣지는 처음부터 뺀다. 방향은 양쪽. `no_expand_labels`(기본 Law · AdminRule)는 도달해도 그 너머로 넓히지 않는다
(법령 하나가 수백 조문을 거느려 넘치기 때문. 시작 노드면 한 홉만 넓힌다는 설정은 `expand_law_start`).
점수 = Σ 시작 노드 가중치 / (1 + 거리). `hub_exponent`가 0보다 크면 확장으로 도달한 기여(거리 ≥ 1)를 max(1, 차수)^hub_exponent로 나눈다
(차수 = 구조 엣지를 뺀 이웃 노드 수, 시작 노드 자신의 거리 0 기여는 감점하지 않는다. 기본 0 = 감점 없음). 순위 목록은 근거 종류 노드만(Article · Paragraph · Annex · AdminArticle · DurRule).
"""

from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path

from mfds.pipeline.vector import EVIDENCE

ROOT = Path(__file__).resolve().parents[2]
CASE_DISP = {"Case", "Disposition"}
STRUCTURAL = frozenset({"HAS_ARTICLE", "HAS_PARAGRAPH", "HAS_ITEM", "HAS_ANNEX"})   # 허브 차수에서 뺀다(구조 엣지)


def read_ko_dict(path: Path | None = None) -> dict[str, set[str]]:
    """성분 한글명 사전(`data/aliases/ingredient_ko.tsv`: uid · ko_name · …, `#` 줄 · 머리줄 제외) → uid → 한글명 모음. 없으면 빈 사전."""
    path = path or ROOT / "data" / "aliases" / "ingredient_ko.tsv"
    out: dict[str, set[str]] = defaultdict(set)
    if not path.exists():
        return out
    lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    for line in lines[1:]:
        parts = line.split("	")
        if len(parts) >= 2:
            out[parts[0]].add(parts[1])
    return out


class GraphData:
    def __init__(self, labels: dict[str, str], edges: list[tuple[str, str, str]], laws: dict[str, tuple[str, str]] | None = None,
                 ingredients: dict[str, set[str]] | None = None, ko: dict[str, set[str]] | None = None) -> None:
        """labels: uid → 라벨, edges: (출발, 유형, 도착)(구법 엣지 제외 후), laws: law uid → (이름, 약칭),
        ingredients: 성분 uid → 이름 모음(name · aliases · base, 소문자), ko: 성분 uid → 한글명 모음."""
        self.labels = labels
        self.adj: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for a, t, b in edges:
            if a in labels and b in labels:
                self.adj[a].append((b, t))
                self.adj[b].append((a, t))
        self.laws = laws or {}
        self.ing_names: dict[str, str] = {}
        for uid, names in (ingredients or {}).items():
            for n in names:
                if len(n) >= 4:
                    self.ing_names.setdefault(n, uid)
        for uid, names in (ko or {}).items():
            for n in names:
                if len(n) >= 2 and uid in labels:
                    self.ing_names.setdefault(n.lower(), uid)

    @classmethod
    def load(cls, driver, ko: dict[str, set[str]] | None = None) -> "GraphData":
        from neo4j import READ_ACCESS
        with driver.session(default_access_mode=READ_ACCESS) as s:
            labels = {r["uid"]: r["l"] for r in s.run("MATCH (n) RETURN n.uid AS uid, labels(n)[0] AS l")}
            edges = [(r["a"], r["t"], r["b"]) for r in s.run(
                "MATCH (a)-[r]->(b) WHERE coalesce(r.historical, false) = false RETURN a.uid AS a, type(r) AS t, b.uid AS b")]
            laws = {r["uid"]: (r["name"], r["abbr"] or "") for r in s.run("MATCH (l:Law) RETURN l.uid AS uid, l.name AS name, l.abbr AS abbr")}
            ings: dict[str, set[str]] = {}
            for r in s.run("MATCH (i:Ingredient) RETURN i.uid AS uid, i.name AS name, i.aliases AS aliases, i.base AS base"):
                names = {str(r["name"] or "").lower(), str(r["base"] or "").lower()}
                al = r["aliases"]
                names |= {str(x).lower() for x in (al if isinstance(al, list) else [al] if al else [])}
                ings[r["uid"]] = {n for n in names if n}
        return cls(labels, edges, laws, ings, ko)

    # ------------------------------------------------------------ 시작 노드

    def ingredient_starts(self, text: str) -> list[str]:
        low = text.lower()
        return sorted({uid for n, uid in self.ing_names.items() if n in low})

    def law_article_starts(self, text: str, resolver) -> list[tuple[str, str]]:
        """(uid, 종류 `article` | `law`). 조문(항 · 호는 조로 올림) 먼저, 조문 없는 법령명은 Law 노드."""
        out: list[tuple[str, str]] = []
        seen: set[str] = set()
        res = resolver.resolve(text)
        for u in res.article_uids:
            if u in self.labels and u not in seen:
                seen.add(u)
                out.append((u, "article"))
        from mfds.refs import norm_text
        for m in resolver.pattern.finditer(norm_text(text)):
            name = m.group("law")
            if not name:
                continue
            lid = resolver.by_key.get(name.replace(" ", ""))
            u = f"law:{lid}" if lid else None
            if u and u in self.labels and u not in seen:
                seen.add(u)
                out.append((u, "law"))
        return out

    # ------------------------------------------------------------ 확장

    def degree(self, u: str) -> int:
        """허브 차수: 구조 엣지(STRUCTURAL)를 뺀 이웃 노드의 중복 제거 개수."""
        cache = self.__dict__.setdefault("_deg", {})
        if u not in cache:
            cache[u] = len({v for v, t in self.adj.get(u, ()) if t not in STRUCTURAL})
        return cache[u]

    def expand(self, starts: list[tuple[str, str, float]], hops: int = 2, no_expand_labels: frozenset[str] = frozenset({"Law", "AdminRule"}),
               expand_law_start: bool = False, hub_exponent: float = 0.0) -> tuple[list[tuple[str, float, str]], dict]:
        """starts: (uid, 종류, 가중치). 반환: [(uid, 점수, 가장 크게 기여한 시작 종류)](근거 종류만, 점수 내림차순), 시작 종류 집계."""
        score: dict[str, float] = defaultdict(float)
        best: dict[str, tuple[float, str]] = {}
        for s, kind, w in starts:
            if s not in self.labels:
                continue
            dist = {s: 0}
            q = deque([s])
            while q:
                u = q.popleft()
                d = dist[u]
                if d >= hops:
                    continue
                if self.labels[u] in no_expand_labels and not (u == s and expand_law_start):
                    continue
                for v, _t in self.adj.get(u, ()):
                    if v not in dist:
                        dist[v] = d + 1
                        q.append(v)
            for v, d in dist.items():
                if self.labels[v] in EVIDENCE:
                    c = w / (1 + d)
                    if hub_exponent and d >= 1:
                        c /= max(1, self.degree(v)) ** hub_exponent
                    score[v] += c
                    if v not in best or c > best[v][0]:
                        best[v] = (c, kind)
        ranked = sorted(score, key=lambda v: (-score[v], v))
        return [(v, score[v], best[v][1]) for v in ranked], {"starts": len(starts)}
