"""서브그래프(PLAN B3): 근거 상위 5개 본문 + 각 노드의 1홉 이웃(상위 · 하위 위임 조문, 근거 고시) 요약을 `[근거 ID] 제목: 본문` 줄로.

답변 모델 입력이자 문항별 서브그래프 파일(PREREG 312행)의 내용이다. 같은 노드 정보에서 늘 같은 글이 나오게(결정적) 만든다.

- 본문 줄(텍스트 규칙은 `scripts/embed_texts.py`와 같은 법령명 접두):
  - 조문: 항이 있으면 머리 줄 `[art:…] [법령명] 제N조(제목)` 아래에 항마다 `[par:…] 제M항 본문`(원문자 항 번호는 뺀다. 항 텍스트에 호가
    들어 있어 항을 이으면 조문 본문을 덮는다). 항이 없으면 `[art:…] [법령명] 제N조(제목): 본문`.
  - 별표: `[anx:…] [법령명] 별표 N 제목: <청크>`. 청크는 `embed_texts`와 같은 1,000자 자르기에서 질의와 가장 가까운 것 하나.
  - 고시 조문: `[admart:…] [고시명] 제N조(제목): 본문`. DurRule: `[dur:…] text`.
- 이웃 요약 줄: `[uid] (관계) 머리: 본문 앞 N자`. 조문은 (상위 위임) · (하위 위임) · (근거 고시), 고시 조문은 (상위 근거).
  종류마다 `per_kind`개까지 uid 순으로 고른다.
- 질의 결과 줄(cypher 경로): ID 없는 `(질의 결과) 개수: N` · `(질의 결과) 판정: …`. 인용 대상이 아니다.
- 예산(`configs/pipeline.yaml`의 `subgraph`): 질의 결과 줄 → 본문(노드마다 `body_chars`) → 이웃(라운드로빈) 순서로 채우고
  `max_chars`(줄바꿈 포함 글 길이)를 넘는 것은 버린다(수를 기록). 토큰이 아니라 글자 수로 자른다(서버 없이 결정적).

노드 읽기(`fetch`)는 Neo4j, 렌더(`render`)는 순수 함수다.
"""

from __future__ import annotations

import re

CHUNK = 1000                                   # scripts/embed_texts.py CHUNK와 같다
CIRCLED = re.compile(r"^\s*[①-⑳]\s*")
ELLIPSIS = "…"
DEFAULTS = {"max_chars": 4500, "body_chars": 1500, "neighbor_chars": 120, "per_kind": 3}
REL_ORDER = ("상위 위임", "하위 위임", "근거 고시", "상위 근거")


def settings(pcfg: dict | None) -> dict:
    return {**DEFAULTS, **((pcfg or {}).get("subgraph") or {})}


def _s(x) -> str:
    return (x or "").strip()


def _one_line(x: str) -> str:
    return re.sub(r"\s*\n\s*", " ", _s(x))


def _clip(x: str, n: int) -> str:
    return x if len(x) <= n else x[: max(0, n - 1)] + ELLIPSIS


HEAD = re.compile(r"^(제\s*\d+\s*조(?:\s*의\s*\d+)?(?:\s*\([^()\n]*\))?)\s*(.*)$", re.S)


def split_head(text: str) -> tuple[str, str]:
    """조문 · 고시 조문 텍스트 → (머리 `제N조(의M)(제목)`, 나머지 본문). 머리 형식이 아니면 첫 줄을 머리로 본다."""
    t = _s(text)
    m = HEAD.match(t)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    head, _, rest = t.partition("\n")
    return head.strip(), rest.strip()


def chunks(text: str) -> list[str]:
    body = _s(text)
    return [body[i:i + CHUNK] for i in range(0, len(body), CHUNK)]


# ---------------------------------------------------------------- 렌더(순수)


def body_lines(node: dict, body_chars: int) -> list[tuple[str | None, str]]:
    """노드 하나 → [(근거 ID 또는 None, 줄)]. 본문 합계를 body_chars로 자른다."""
    kind, uid = node["kind"], node["uid"]
    if kind == "article":
        head = f"[{node['law']}] {node['head']}"
        paras = node.get("paras") or []
        if paras:
            out, left = [(uid, f"[{uid}] {head}")], body_chars
            for p in paras:
                if left <= 0:
                    break
                txt = _clip(_one_line(CIRCLED.sub("", _s(p["text"]))), left)
                out.append((p["uid"], f"[{p['uid']}] 제{p['no']}항 {txt}"))
                left -= len(txt)
            return out
        body = _clip(_one_line(node.get("body") or ""), body_chars)
        return [(uid, f"[{uid}] {head}" + (f": {body}" if body else ""))]
    if kind == "annex":
        no = str(node["no"]).replace("-", "의")
        body = _clip(_one_line(node.get("chunk") or ""), body_chars)
        return [(uid, f"[{uid}] [{node['law']}] 별표 {no} {_s(node.get('title'))}: {body}")]
    if kind == "admart":
        body = _clip(_one_line(node.get("body") or ""), body_chars)
        return [(uid, f"[{uid}] [{node['law']}] {node['head']}" + (f": {body}" if body else ""))]
    if kind == "dur":
        return [(uid, f"[{uid}] {_clip(_one_line(node.get('text') or ''), body_chars)}")]
    return [(uid, f"[{uid}]")]   # 그래프에서 못 찾은 노드(있으면 안 됨, fetch가 기록)


def neighbor_line(nb: dict, chars: int) -> tuple[str, str]:
    rel, uid = nb["rel"], nb["uid"]
    if nb.get("kind") == "rule":
        return uid, f"[{uid}] ({rel}) {nb['name']}"
    head = f"[{nb['law']}] {nb['head']}"
    body = _clip(_one_line(nb.get("body") or ""), chars)
    return uid, f"[{uid}] ({rel}) {head}" + (f": {body}" if body else "")


def _join_len(lines: list[str]) -> int:
    return sum(len(x) for x in lines) + max(0, len(lines) - 1)


def render(units: list[str], nodes: dict[str, dict], neighbors: dict[str, list[dict]], cfg: dict,
           extra: list[str] | None = None) -> dict:
    """units: 조문 단위 상위 목록(앞 5개), nodes: uid → 노드 정보, neighbors: uid → 이웃 목록, extra: 질의 결과 줄.
    반환: {units, ids, text, n_chars, dropped: {body, neighbors}}."""
    max_chars, per_kind = cfg["max_chars"], cfg["per_kind"]
    used: list[str] = []
    out_extra = []
    for line in extra or []:
        if _join_len(used + [line]) <= max_chars:
            used.append(line)
            out_extra.append(line)
    blocks: list[list[tuple[str | None, str]]] = []
    dropped_body = 0
    for u in units:
        lines = body_lines(nodes.get(u) or {"kind": "missing", "uid": u}, cfg["body_chars"])
        room = max_chars - _join_len(used) - (1 if used else 0)
        if room <= 0:
            dropped_body += 1
            blocks.append([])
            continue
        kept: list[tuple[str | None, str]] = []
        for i, (uid, line) in enumerate(lines):
            need = len(line) + (1 if kept else 0)
            if need <= room:
                kept.append((uid, line))
                room -= need
            elif i == 0 or room > 40:  # 머리 줄은 잘라서라도 남기고, 항 줄은 자리가 조금이라도 있으면 잘라 넣는다
                cut = room - (1 if kept else 0)
                if cut > 20:
                    kept.append((uid, _clip(line, cut)))
                room = 0
                break
            else:
                break
        if not kept:
            dropped_body += 1
        blocks.append(kept)
        used += [line for _, line in kept]
    # 이웃: 단위마다 관계 순서 · uid 순으로 per_kind개, 라운드로빈으로 예산 안에서
    queues: list[list[tuple[str, str]]] = []
    seen = {uid for b in blocks for uid, _ in b if uid}
    for u in units:
        q = []
        nbs = neighbors.get(u) or []
        for rel in REL_ORDER:
            cand = sorted((n for n in nbs if n["rel"] == rel), key=lambda n: n["uid"])[:per_kind]
            q += [neighbor_line(n, cfg["neighbor_chars"]) for n in cand]
        queues.append(q)
    picked: list[list[tuple[str, str]]] = [[] for _ in units]
    dropped_nb = 0
    total = _join_len(used)
    pos = [0] * len(units)
    while any(pos[i] < len(queues[i]) for i in range(len(units))):
        for i in range(len(units)):
            if pos[i] >= len(queues[i]):
                continue
            uid, line = queues[i][pos[i]]
            pos[i] += 1
            if uid in seen:
                continue
            if total + len(line) + 1 <= max_chars:
                picked[i].append((uid, line))
                seen.add(uid)
                total += len(line) + 1
            else:
                dropped_nb += 1
    lines: list[str] = list(out_extra)
    ids: list[str] = []
    for b, nb in zip(blocks, picked):
        for uid, line in b + nb:
            lines.append(line)
            if uid and uid not in ids:
                ids.append(uid)
    text = "\n".join(lines)
    return {"units": list(units), "ids": ids, "text": text, "n_chars": len(text),
            "dropped": {"body": dropped_body, "neighbors": dropped_nb}}


def empty() -> dict:
    """refuse 경로 · 근거 없음: 빈 문서(`text` ""). 파일의 `doc_status`는 ok다(문서 없음 null과 다르다)."""
    return {"units": [], "ids": [], "text": "", "n_chars": 0, "dropped": {"body": 0, "neighbors": 0}}


# ---------------------------------------------------------------- 노드 읽기(Neo4j)

Q_ARTICLE = """
MATCH (l:Law)-[:HAS_ARTICLE]->(a:Article {uid: $u})
OPTIONAL MATCH (a)-[:HAS_PARAGRAPH]->(p:Paragraph)
WITH l, a, p ORDER BY p.no
RETURN l.name AS law, a.text AS text, collect(CASE WHEN p IS NULL THEN NULL ELSE {uid: p.uid, no: p.no, text: p.text} END) AS paras
"""
Q_ANNEX = "MATCH (o)-[:HAS_ANNEX]->(x:Annex {uid: $u}) WHERE o:Law OR o:AdminRule RETURN o.name AS law, x.no AS no, x.title AS title, x.text AS text"
Q_ADMART = "MATCH (r:AdminRule)-[:HAS_ARTICLE]->(a:AdminArticle {uid: $u}) RETURN r.name AS law, r.uid AS rule, a.text AS text"
Q_DUR = "MATCH (n:DurRule {uid: $u}) RETURN n.text AS text"
Q_ART_NB = """
MATCH (a:Article {uid: $u})
CALL (a) {
  MATCH (b:Article)-[:DELEGATES_TO]->(a) MATCH (l:Law)-[:HAS_ARTICLE]->(b) RETURN '상위 위임' AS rel, b.uid AS uid, l.name AS law, b.text AS text, null AS name
  UNION
  MATCH (a)-[:DELEGATES_TO]->(b:Article) MATCH (l:Law)-[:HAS_ARTICLE]->(b) RETURN '하위 위임' AS rel, b.uid AS uid, l.name AS law, b.text AS text, null AS name
  UNION
  MATCH (r:AdminRule)-[:BASED_ON_LAW]->(x) WHERE x = a OR (a)-[:HAS_PARAGRAPH]->(x)
  RETURN '근거 고시' AS rel, r.uid AS uid, null AS law, null AS text, r.name AS name
}
RETURN DISTINCT rel, uid, law, text, name
"""
Q_ADMART_NB = """
MATCH (r:AdminRule)-[:HAS_ARTICLE]->(:AdminArticle {uid: $u})
MATCH (r)-[:BASED_ON_LAW]->(x)
OPTIONAL MATCH (up:Article)-[:HAS_PARAGRAPH]->(x)
WITH coalesce(up, x) AS a WHERE a:Article
MATCH (l:Law)-[:HAS_ARTICLE]->(a)
RETURN DISTINCT '상위 근거' AS rel, a.uid AS uid, l.name AS law, a.text AS text, null AS name
"""


def _nb(r: dict) -> dict:
    if r.get("name") is not None:
        return {"rel": r["rel"], "uid": r["uid"], "kind": "rule", "name": _s(r["name"])}
    head, body = split_head(r.get("text") or "")
    return {"rel": r["rel"], "uid": r["uid"], "kind": "article", "law": r["law"], "head": head, "body": body}


def fetch(session, units: list[str], chunk_pick=None) -> tuple[dict[str, dict], dict[str, list[dict]], list[str]]:
    """units → (nodes, neighbors, 못 찾은 uid). chunk_pick(uid, n_chunks) → 별표 청크 번호(없으면 0)."""
    nodes: dict[str, dict] = {}
    nbs: dict[str, list[dict]] = {}
    missing: list[str] = []
    for u in units:
        pre = u.split(":", 1)[0]
        if pre == "art":
            r = session.run(Q_ARTICLE, u=u).single()
            if r is None:
                missing.append(u)
                continue
            head, body = split_head(r["text"] or "")
            nodes[u] = {"kind": "article", "uid": u, "law": r["law"], "head": head, "body": body,
                        "paras": [p for p in r["paras"] if p]}
            nbs[u] = [_nb(x) for x in session.run(Q_ART_NB, u=u).data()]
        elif pre == "anx":
            r = session.run(Q_ANNEX, u=u).single()
            if r is None:
                missing.append(u)
                continue
            cs = chunks(r["text"] or "")
            i = chunk_pick(u, len(cs)) if (chunk_pick and cs) else 0
            nodes[u] = {"kind": "annex", "uid": u, "law": r["law"], "no": r["no"], "title": r["title"],
                        "chunk": cs[i] if cs else "", "chunk_no": i, "n_chunks": len(cs)}
            nbs[u] = []
        elif pre == "admart":
            r = session.run(Q_ADMART, u=u).single()
            if r is None:
                missing.append(u)
                continue
            head, body = split_head(r["text"] or "")
            nodes[u] = {"kind": "admart", "uid": u, "law": r["law"], "head": head, "body": body}
            nbs[u] = [_nb(x) for x in session.run(Q_ADMART_NB, u=u).data()]
        elif pre == "dur":
            r = session.run(Q_DUR, u=u).single()
            if r is None:
                missing.append(u)
                continue
            nodes[u] = {"kind": "dur", "uid": u, "text": r["text"]}
            nbs[u] = []
        else:
            missing.append(u)
    return nodes, nbs, missing


def build(driver, units: list[str], pcfg: dict | None, chunk_pick=None, extra: list[str] | None = None) -> dict:
    """Neo4j에서 읽어 렌더. 반환 문서에 `missing`(못 찾은 단위)과 별표 청크 번호를 더한다."""
    from neo4j import READ_ACCESS
    cfg = settings(pcfg)
    with driver.session(default_access_mode=READ_ACCESS) as s:
        nodes, nbs, missing = fetch(s, units, chunk_pick)
    doc = render(units, nodes, nbs, cfg, extra)
    doc["missing"] = missing
    doc["annex_chunks"] = {u: n["chunk_no"] for u, n in nodes.items() if n["kind"] == "annex"}
    return doc
