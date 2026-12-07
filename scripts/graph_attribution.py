"""그래프 적중 귀속(PREREG 4-5 306~308행, AMENDMENTS 21): graph · hybrid 검색 test의 T1 · T3 적중마다, 그 정답 조문에
처음 닿은 경로의 시작 노드 종류를 센다. 기록에 남은 `attr`(가장 크게 기여한 시작 종류 하나)는 PREREG 정의와 달라 쓰지 않는다.

정의(AMENDMENTS 21에 고정):
- 적중: `eval/score.py`와 같다(정답 = 현행 정답, 조문 단위 앞 5개, 검수 틀림 · 정답 빔 · 전부 삭제 제외). 문항마다 앞 5개에서
  처음 나온 정답 조문 G 하나를 귀속 대상으로 한다.
- 시작 노드: 동결 코드(`mfds.pipeline.systems.graph_ranked`)와 같은 방법으로 다시 만든다(질문 속 법령 · 조문 → `article` · `law`,
  성분 → `ingredient`, 모든 노드 종류 벡터 상위 N → 그 노드 라벨). 다시 만든 시작 노드로 `GraphData.expand`를 돌린 순위가 기록된
  순위와 문항마다 같아야 한다(다르면 멈춤, `--check-only`는 이 대조만 한다). 질의 벡터는 캐시만 읽는다(임베딩 서버를 부르지 않음).
- 거리: 시작 노드마다 `expand`와 같은 규칙(2홉, 구법 엣지 없음, Law · AdminRule은 넓히지 않음)으로 너비 우선 거리를 재고, 근거 종류
  노드 중 조문 단위가 G인 노드까지의 최소 거리 d_s를 구한다. d* = min d_s. d_s = d*인 시작 노드의 분류를 **모두** 적는다(동률 복수 귀속).
- 분류: 처분 · 판례 = 벡터로 잡힌 Case · Disposition. 조문 = 질문 속 조문(`article`) + 벡터로 잡힌 Article · Paragraph(· Item).
  법령 = 질문의 법령명으로 잡힌 Law 노드(`law`)만(PREREG 306행). 기타 = 성분(`ingredient`) + 그 밖의 벡터 라벨(벡터 색인 라벨 중
  Annex 별표 · AdminArticle 고시 조문 · DurRule · AdminAppeal 심판 · Interpretation 해석례, 라벨별 수를 함께 적음).
- 순위 가중 방식의 "법령"(308행): `law` 시작 노드 가중치를 0으로 두고 다시 순위를 매겼을 때 적중이 사라지는(앞 5개에 정답 조문이
  하나도 남지 않는) 문항을 "법령(가중 끔)"으로 따로 센다(경로 귀속에 더해 기록).
- 지금 설정(`expand_law_start: false`, Law는 근거 종류가 아님)에서는 Law 시작 노드가 넓혀지지도, 스스로 점수를 받지도 않으므로
  가중치와 무관하게 순위에 기여하지 않는다. 그래서 법령 경로 귀속 · 법령(가중 끔)은 측정으로 얻는 값이 아니라 설정 구조에서
  0으로 정해진다(그래도 정의대로 잰다). 법령명 단서의 이득은 가림 보조 행(헤드라인 vs 조문 + 법령명 가림)이 잰다.
- hybrid: G가 그래프 확장으로 닿으면 위 경로 귀속, 닿지 않으면 "벡터 순위만". 가중 끔 재순위는 그래프 쪽만 다시 매겨 RRF로 다시 합친다.
- 보고: 유형(T1 · T3)별 적중 수, 분류별 "그 분류를 포함한 적중" 수 · 비율(합이 100%를 넘을 수 있음), "그 분류 하나로만" 수 · 비율,
  법령(가중 끔) 수 · 비율, 최소 홉 거리 d*(0 · 1 · 2 · 닿지 않음)별 수. d*=0(시작 노드가 곧 G의 조문 단위)이면 다른 경로가 1홉으로
  닿아도 d*=0인 시작 노드만 센다. 문항별 상세는 출력 JSON.
- 입력: test 검색 기록 외에 동결 그래프(Neo4j), 평가 세트 · 검수 판정, 벡터 색인, 질의 벡터 캐시를 읽는다.

    python scripts/graph_attribution.py --run graph=data/runs/graph/test.jsonl --run hybrid=data/runs/hybrid/test.jsonl \\
        --out data/runs/score_test/graph_attribution.json [--check-only]
Neo4j(동결 그래프)가 필요하다.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
import prereg  # noqa: E402
import score as SC  # noqa: E402
from mfds.pipeline import retrieve, systems  # noqa: E402
from mfds.pipeline.graph import CASE_DISP  # noqa: E402
from mfds.pipeline.vector import EVIDENCE  # noqa: E402

CATS = ("처분 · 판례", "조문", "법령", "기타")
ARTICLE_LABELS = {"Article", "Paragraph", "Item"}
DEAD_EMBED = "http://127.0.0.1:9"  # 캐시에 없으면 연결 오류로 멈춘다


@dataclass
class Ctx:
    cfg: dict = field(default_factory=lambda: {"embed_server": DEAD_EMBED})
    cache: dict = field(default_factory=dict)
    _driver: Any = None

    @property
    def driver(self):
        if self._driver is None:
            from mfds.load import write
            self._driver = write.driver()
        return self._driver


def category(kind: str, label: str | None) -> str:
    if kind == "article":
        return "조문"
    if kind == "law":
        return "법령"
    if kind == "ingredient":
        return "기타"
    if label in CASE_DISP:
        return "처분 · 판례"
    if label in ARTICLE_LABELS:
        return "조문"
    return "기타"   # 법령은 질문의 법령명(`law`)만(PREREG 306행). 벡터 색인에는 Law 라벨이 없다.


def starts_for(text: str, ctx, law_weight: float | None = None) -> list[tuple[str, str, float, str, str | None]]:
    """(uid, 종류, 가중치, 분류, 벡터 라벨). 동결 `graph_ranked`와 같은 순서 · 가중치."""
    p, g = systems._pipeline(ctx)["graph"], systems._graph(ctx)
    w = dict(p["weights"])
    if law_weight is not None:
        w["law"] = law_weight
    out = [(u, kind, w[kind], category(kind, None), None) for u, kind in g.law_article_starts(text, systems._resolver(ctx))]
    out += [(u, "ingredient", w["ingredient"], "기타", None) for u in g.ingredient_starts(text)]
    decay = p.get("vector_rank_decay", 1.0)
    for rank, (u, sc, lab) in enumerate(systems.vector_ranked(text, ctx, all_kinds=True)[:p["vector_starts"]]):
        out.append((u, systems._start_kind(lab), max(sc, 0.0) * decay ** rank, category("vector", lab), lab))
    return out


def graph_rank(starts, ctx) -> list[str]:
    p, g = systems._pipeline(ctx)["graph"], systems._graph(ctx)
    hits, _ = g.expand([(u, k, w) for u, k, w, _c, _l in starts], hops=p["hops"],
                       no_expand_labels=frozenset(p["no_expand_labels"]), expand_law_start=p["expand_law_start"],
                       hub_exponent=p.get("hub_exponent", 0.0))
    return [u for u, _, _ in hits]


def hybrid_rank(text: str, g_ranked: list[str], ctx) -> list[str]:
    v = retrieve.to_units([u for u, _, _ in systems.vector_ranked(text, ctx)])
    return retrieve.rrf([v, retrieve.to_units(g_ranked)], systems._pipeline(ctx)["hybrid"]["rrf_k"])


def distances(s: str, ctx) -> dict[str, int]:
    """`GraphData.expand`의 너비 우선 규칙 그대로(시작 노드 하나)."""
    p, g = systems._pipeline(ctx)["graph"], systems._graph(ctx)
    no_exp = frozenset(p["no_expand_labels"])
    if s not in g.labels:
        return {}
    dist, q = {s: 0}, deque([s])
    while q:
        u = q.popleft()
        d = dist[u]
        if d >= p["hops"]:
            continue
        if g.labels[u] in no_exp and not (u == s and p["expand_law_start"]):
            continue
        for v, _t in g.adj.get(u, ()):
            if v not in dist:
                dist[v] = d + 1
                q.append(v)
    return dist


def attribute(target: str, starts, ctx) -> tuple[int | None, list[str], list[str]]:
    """G까지 최소 거리 d*, d*로 닿은 시작 노드의 분류(중복 제거, CATS 순) · 세부(종류/라벨)."""
    g = systems._graph(ctx)
    best: dict[int, list[tuple[str, str]]] = {}
    for u, kind, _w, cat, lab in starts:
        ds = [d for v, d in distances(u, ctx).items() if g.labels[v] in EVIDENCE and retrieve.article_unit(v) == target]
        if ds:
            best.setdefault(min(ds), []).append((cat, lab or kind))
    if not best:
        return None, [], []
    d = min(best)
    cats = [c for c in CATS if any(c == x for x, _ in best[d])]
    return d, cats, sorted({x for _, x in best[d]})


def first_gold(ranked: list[str], cur: set[str]) -> str | None:
    return next((u for u in SC.top_units(ranked) if u in cur), None)


def summarize(rows: list[dict]) -> dict:
    out = {}
    for t in ("T1", "T3", "T1+T3"):
        rs = [r for r in rows if r["hit"] and (t == "T1+T3" or r["type"] == t)]
        n = len(rs)
        inc = Counter(c for r in rs for c in r["cats"])
        only = Counter(r["cats"][0] for r in rs if len(r["cats"]) == 1)
        vec_only = sum(r["cats"] == ["벡터 순위만"] for r in rs)
        law_w = sum(r["law_weight_drop"] for r in rs)
        detail = Counter(x for r in rs for x in r["detail"])
        hops = Counter("닿지 않음" if r["d"] is None else str(r["d"]) for r in rs)
        out[t] = {"hits": n, "items": sum(1 for r in rows if t == "T1+T3" or r["type"] == t),
                  "포함": {c: [inc[c], inc[c] / n if n else None] for c in (*CATS, "벡터 순위만")},
                  "하나로만": {c: [only[c], only[c] / n if n else None] for c in (*CATS, "벡터 순위만")},
                  "법령(가중 끔)": [law_w, law_w / n if n else None], "벡터 순위만": vec_only,
                  "세부(종류 · 라벨)": dict(detail), "홉 거리": {k: hops[k] for k in ("0", "1", "2", "닿지 않음")}}
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--evalset", default="eval/evalset/v1-r1")
    ap.add_argument("--judgments", default="eval/label_audit_judgments.csv")
    ap.add_argument("--run", action="append", required=True, help="graph=… · hybrid=… (검색 test 기록, headline)")
    ap.add_argument("--out")
    ap.add_argument("--check-only", action="store_true", help="순위 재현 대조만(귀속 계산 · 출력 없음)")
    args = ap.parse_args()
    ev = ROOT / args.evalset
    items = [i for i in SC.load_items(ev, "test") if i["type"] in ("T1", "T3")]
    all_items = SC.load_items(ev, "test")
    excl = SC.audit_exclusions(ev.parent, ROOT / args.judgments, all_items)["ids"] | SC.empty_answer_ids(all_items)
    ctx = Ctx()
    res: dict = {"tool_sha256": prereg.sha256(Path(__file__)), "runs": {}}
    for spec in args.run:
        name, path = spec.split("=", 1)
        if name not in ("graph", "hybrid"):
            raise SystemExit(f"--run 이름은 graph · hybrid: {name}")
        p = ROOT / path
        meta = json.loads(p.with_suffix(".meta.json").read_text(encoding="utf-8"))
        if meta.get("partial") or meta.get("git_dirty") or meta.get("split") != "test" or meta.get("input") != "headline":
            raise SystemExit(f"{path}: test · headline · partial 아님 · 미커밋 0 기록만 쓴다")
        recs = {r["id"]: r for r in map(json.loads, p.read_text(encoding="utf-8").splitlines()) if r}
        rows, mismatch, compared = [], [], 0
        for it in items:
            if it["id"] in excl:
                continue
            gd = SC.gold(it)
            if gd is None or gd.status != "main":
                continue
            rec, text = recs[it["id"]], it["question"]
            starts = starts_for(text, ctx)
            g_ranked = graph_rank(starts, ctx)
            ranked = g_ranked if name == "graph" else hybrid_rank(text, g_ranked, ctx)
            compared += 1
            if ranked[:systems.RANKED_MAX] != rec["ranked"]:
                mismatch.append(it["id"])
                continue
            if args.check_only:
                continue
            target = first_gold(ranked, gd.cur)
            row = {"id": it["id"], "type": it["type"], "hit": target is not None, "target": target}
            if target is not None:
                d, cats, detail = attribute(target, starts, ctx)
                if d is None:  # hybrid에서 그래프 확장이 닿지 않은 적중
                    cats, detail = ["벡터 순위만"], ["vector_rank"]
                g0 = graph_rank(starts_for(text, ctx, law_weight=0.0), ctx)
                r0 = g0 if name == "graph" else hybrid_rank(text, g0, ctx)
                row.update({"d": d, "cats": cats, "detail": detail,
                            "law_weight_drop": first_gold(r0, gd.cur) is None})   # 적중이 사라짐(308행)
            rows.append(row)
        print(f"## {name}: 대조 문항 {compared:,}, 순위 재현 불일치 {len(mismatch)}"
              + (f" (예: {mismatch[:3]})" if mismatch else ""))
        if mismatch:
            raise SystemExit(2)
        if not args.check_only:
            res["runs"][name] = {"source": {"path": path, "sha256": prereg.sha256(p), "config_sha256": meta.get("config_sha256")},
                                 "summary": summarize(rows), "items": rows}
            for t, s in res["runs"][name]["summary"].items():
                inc = " · ".join(f"{c} {v[0]}" for c, v in s["포함"].items() if v[0])
                print(f"  {t}: 적중 {s['hits']}/{s['items']} · 포함 {inc} · 법령(가중 끔) {s['법령(가중 끔)'][0]}"
                      f" · 홉 거리 {s['홉 거리']}")
    if args.out and not args.check_only:
        Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"## 결과 {args.out}")


if __name__ == "__main__":
    main()
