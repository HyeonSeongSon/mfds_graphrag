"""그래프 검색 dev 오답 원인 분석(읽기 전용, 2주차 D3). 정답 조문(단위)이 순위 안 / 밖 / 홉 수로만 닿는지 / 닿지 않는지 가른다.

    python scripts/diag_graph.py     # Neo4j · 임베딩 서버 필요. 코드 · 설정을 바꾸지 않고 건수만 출력한다.
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'eval'))
import run as R, score as S
from mfds.pipeline import systems as SY, retrieve
from mfds.pipeline.vector import EVIDENCE
ev = R.ROOT / 'eval/evalset/v1-r1'
m4 = json.load(open(ev / 'm4_resolved_retrieval.json', encoding='utf-8'))
items, _ = R.select(ev, 'dev', 'retrieval', 'main', 'headline', None)
ctx = R.Ctx({'embed_server': 'http://127.0.0.1:8083'}, R.DEFAULT_LIMITS['local'], ev, m4)
p = SY._pipeline(ctx)['graph']; g = SY._graph(ctx); w = p['weights']
rows = []
def reach(starts, hops):
    from collections import deque
    best = {}
    for s, kind, wt in starts:
        dist = {s: 0}; q = deque([s])
        while q:
            u = q.popleft(); d = dist[u]
            if d >= hops: continue
            if g.labels[u] in p['no_expand_labels'] and not (u == s and p['expand_law_start']): continue
            for v, _t in g.adj.get(u, ()):
                if v not in dist: dist[v] = d + 1; q.append(v)
        for v, d in dist.items():
            if v not in best or d < best[v][0]: best[v] = (d, kind)
    return best
out = collections.defaultdict(list)
for it in items:
    gd = S.gold(it, m4)
    if gd is None or gd.status == 'pending': continue
    gold = gd.cur if gd.status != 'all_deleted' else gd.orig
    text = it['question']
    starts = [(u, k, w[k]) for u, k in g.law_article_starts(text, SY._resolver(ctx))]
    starts += [(u, 'ingredient', w['ingredient']) for u in g.ingredient_starts(text)]
    vr = SY.vector_ranked(text, ctx, all_kinds=True)[:p['vector_starts']]
    vk = [(u, sc, lab) for u, sc, lab in vr]
    starts += [(u, SY._start_kind(lab), max(sc, 0)) for u, sc, lab in vr]
    hits, _ = g.expand(starts, hops=p['hops'], no_expand_labels=frozenset(p['no_expand_labels']), expand_law_start=p['expand_law_start'])
    units = retrieve.to_units([u for u, _, _ in hits])
    rank = next((i + 1 for i, u in enumerate(units) if u in gold), None)
    # 도달 가능성(전 종류, 단위 변환)
    r2 = reach(starts, 2); r3 = reach(starts, 3); r4 = reach(starts, 4)
    def has(r): return any(retrieve.article_unit(u) in gold and g.labels[u] in EVIDENCE for u in r)
    kinds = collections.Counter(k for _, k, _ in starts)
    nlaw = sum(1 for _, k, _ in starts if k in ('law', 'article', 'ingredient'))
    # 벡터 시작 노드 중 정답 근처(전 종류 라벨 분포)
    vlabels = collections.Counter(lab for _, _, lab in vk)
    cat = 'hit' if rank and rank <= 5 else ('rank6-20' if rank and rank <= 20 else ('reach2_rank>20' if rank else ('reach3' if has(r3) else ('reach4' if has(r4) else 'unreachable'))))
    out[it['type']].append((it['id'], cat, rank, len(gold), nlaw, dict(vlabels)))
for t, rs in sorted(out.items()):
    c = collections.Counter(r[1] for r in rs)
    print(t, len(rs), dict(c), 'explicit_starts(law/art/ing)>0:', sum(1 for r in rs if r[4] > 0))
print()
for t in ('T1', 'T3', 'T7', 'T4-M1', 'T4-M2'):
    for r in out.get(t, [])[:4]:
        print(t, r)
