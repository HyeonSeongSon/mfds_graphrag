# AMENDMENTS 23 초안: 핵심 성과 2 동결(검색 결론 · 라벨 오류 상한 해석 · E-15 결과 파일 95개)

- 기록: `eval/prereg.py amend --kind output`에 아래 블록을 `--content`로, 아래 "파일 목록 · G0 대조 코드"의 `FILES`(95개)를 `--files`로 넘긴다. 둘 다 이 초안 파일에서 읽어 인자 목록으로 넘긴다(셸 따옴표를 거치지 않음):
  `python -c "import re,subprocess,sys; t=open('docs/amend-draft-core2-freeze-20261207.md',encoding='utf-8').read(); c=re.search(r'## 항목 23 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','output','--content',c,'--files',*ns['FILES']],check=True)"`
- 계기: PLAN 86 · 154행(12-07 "핵심 성과 2 수치로 동결"), 핵심 성과 2의 범위는 PLAN 129행(검색 비교). 2026-12-07 E-17 검토(사용자 리뷰 두 번)에서 구어체 T4-M4 버그를 AMENDMENTS 22로 고쳤고, 라벨 오류 상한 적용 방식과 동결 범위(E-15 전체)를 사용자가 정했다.
- 기록 조건: notes · PLAN 40차 · `backup_manifest.py` 세트 4 · 이 초안을 커밋한 뒤 G0를 통과하고 사용자가 확정한다.
- 항목 번호 23은 지금 항목 수 22에서 온 값이다.
- `data/runs/`는 git 밖이다. 이 항목의 `new_hashes`(64자, `prereg.sha256`: .json · .jsonl은 줄 끝을 LF로 맞춘 뒤 잼)가 결과 파일의 기준값이고, 같은 파일을 백업 4(`backup_manifest.py` 세트 4)에 담는다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`, `PYTHONIOENCODING=utf-8`), 저장소 루트, Neo4j 켬.

0. `pytest -q` 통과. 기대값 611 통과 · 1 건너뜀. 건너뜀이 1보다 많으면 Neo4j가 꺼진 것이라 통과로 보지 않는다.
1. `git status --porcelain` 출력 없음.
2. 항목 수 22: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`.
3. ~ 5. 아래 대조 코드의 `g0(block)`이 0을 돌려준다(도구 해시 · 파일 95개 · 수치 · 상한 안 목록):
   `python -c "import re,sys; t=open('docs/amend-draft-core2-freeze-20261207.md',encoding='utf-8').read(); c=re.search(r'## 항목 23 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); sys.exit(ns['g0'](c))"`
   - G0-3 **디스크 도구 해시**(블록 글자가 아니라 파일을 잰다): `eval/score.py` 84f4a2ece25e · `eval/score_cypher.py` 135386e8dc12 · `scripts/graph_attribution.py` 54a36b787e1c.
   - G0-4 `FILES` 95개가 모두 있고, 그 디렉터리의 test 실행 기록 중 목록 밖의 것이 없다.
   - G0-5 블록의 수치 문자열이 결과 JSON에서 같은 형식으로 다시 만든 값과 같고 블록 안에 있다. "라벨 오류 상한 안" 목록을 결과 JSON 전체에서 다시 뽑아 블록 목록과 집합이 같다.
   - (2026-12-07 커밋 전 사전 확인: 0 · 위반 없음)
6. `python eval/prereg.py check` 통과.

## 항목 23 기록할 문구

```
핵심 성과 2 동결(검색 비교 결론 · 라벨 오류 상한 해석 · E-15 test 결과 파일 고정, PLAN 86 · 154 · 129행, PREREG 4-5 · 4-2 라벨 검수, 2026-12-07 E-17 사용자 검토 · 결정): (1) 계기 · 시점: 2주차 test 기준선(AMENDMENTS 17 · 18 실행, 19 · 20 · 21 · 22 채점 · 계산)의 모든 test 결과를 본 뒤 하는 기록이다. 핵심 성과 2는 검색 비교(graph · vector · hybrid 유형별 hit@5, 조문 가림 헤드라인, T1 · T3)이고, 이 기록 뒤 3주차 이후 작업은 아래 값을 바꾸지 않는다. 수치 · 표 전체는 docs/week2-notes.md E-15 절(12-07 보완)에 있다. (2) 라벨 오류 상한 해석(PREREG 176행 '오류율 신뢰구간 상한보다 작은 차이는 주장하지 않습니다'의 비교 대상, 결과를 본 뒤 2026-12-07 사용자 결정): 차이의 점추정을 상한과 비교하고 구간 하한을 옆에 적는다. 근거는 PREREG 177행('목표 검출 차이 10%p를 주장할 수 있는 것은 0/50 또는 4/100 이하일 때')과 test 전에 쓴 AMENDMENTS 14('T3 단독 헤드라인 차이 주장은 11.2%p 이상일 때만')다. 상한: 공문서 T1 7.1%p(0/50) · T3 11.2%p(5/100), 구어체 T1 7.1 · T3 11.2(바꿔 쓰기 검수 7.1과 정답 라벨 11.2 중 큰 값), T1 + T3 합산 11.2(PREREG가 정하지 않아 큰 값). p < 0.05이면서 |차이|가 상한보다 작은 비교는 '라벨 오류 상한 안'으로 적고 '낫다'로 쓰지 않는다. 검색 · 답변 · 말투 강건성 결과 JSON 전체에서 스크립트로 뽑은 목록 11건(T7은 검정하지 않아 대상 아님. Text2Cypher는 정답이 템플릿 결과라 라벨 검수 상한 대상이 아니며, 구어체 검수 상한 7.1%p 아래의 유의한 차이도 없음): retrieval_main graph − hybrid T1+T3 +9.6%p · retrieval_main_law_masked graph − hybrid T3 +8.5 · 같은 행 T1+T3 +6.4 · after22/retrieval_colloquial graph − hybrid T1+T3 +8.6 · after22/retrieval_colloquial_raw graph − hybrid T3 +9.2 · 같은 행 T1+T3 +4.3 · answers_main_4b hybrid − vector T3 +5.7 · graph − hybrid T3 +10.2 · 4B − 8B T3 -8.5 · after22/answers_colloquial_4b 4B − 8B T3 -5.7 · robust_headline_ref(말투 강건성 헤드라인 입력 참고값) hybrid T1 -6.5. 목록의 대상은 T1 · T3 · 합산이다. 구어체 T2 · T4 등의 검색 · 답변 비교에도 구어체 검수 상한 7.1%p(AMENDMENTS 9, Text2Cypher 묶음)가 걸리며, 그 아래의 유의한 차이는 없다. (3) 확정 결론(조문 가림 헤드라인, 차이 [짝 부트스트랩 95% 구간], 양측 정확 McNemar, PREREG 285행 고정 순서 관문: 아래 ③ 주장은 같은 유형의 ① · ②가 모두 나은 방향으로 유의해 허용된 것): 공문서 T1(n 200) ① graph − vector +0.260 [+0.195, +0.330] p<0.0001 낫다, ② hybrid − vector +0.210 [+0.155, +0.270] p<0.0001 낫다, ③ graph − hybrid +0.050 [+0.000, +0.100] p=0.0755 유의한 차이를 검출하지 못함(구간 상한이 정확히 +10.0%p라 '10%p 이상 개선은 구간 밖' 문구는 붙이지 않음). 공문서 T3(n 176) ① +0.307 [+0.233, +0.381] · ② +0.159 [+0.102, +0.216] · ③ +0.148 [+0.097, +0.205], 모두 p<0.0001 낫다(② · ③은 점추정이 상한 11.2를 넘고 구간 하한은 그 아래). 구어체 주장 행(정규화 입력, '일반 사용자 질문에서 낫다'는 이 행으로만) T1 ① +0.200 [+0.130, +0.270] p<0.0001 · ② +0.175 [+0.115, +0.235] p<0.0001 낫다, ③ +0.025 [-0.025, +0.075] p=0.4421 유의한 차이를 검출하지 못함(10%p 이상의 개선은 95% 신뢰구간 밖, 동등성 주장 아님), T3(n 174) ① +0.305 [+0.236, +0.379] p<0.0001 · ② +0.149 [+0.098, +0.207] p<0.0001 · ③ +0.155 [+0.098, +0.213] p<0.0001 낫다(② · ③ 구간 하한은 상한 아래). T1 + T3 합산 보조(헤드라인 근거 아님, 방향 같음): 공문서 n 376 ① +0.282 [+0.231, +0.332] p<0.0001 · ② +0.186 [+0.146, +0.229] p<0.0001 차이 검출, ③ +0.096 [+0.059, +0.133] p<0.0001은 라벨 오류 상한 안. 구어체 n 374 ① +0.249 [+0.198, +0.302] p<0.0001 · ② +0.163 [+0.123, +0.206] p<0.0001 차이 검출, ③ +0.086 [+0.048, +0.126] p<0.0001은 라벨 오류 상한 안. 유형별 결과는 미리 정한 개별 가설이며 유형 간 다중 비교 보정은 하지 않았다(PREREG 310행). 헤드라인은 T1 · T3를 늘 나란히 적는다. (4) 함께 두는 보조 정보 · 한계: 가림 보조 행(법령명 단서 이득 graph T1 +0.020 · T3 +0.051 = 헤드라인 − 조문 + 법령명 가림). 그래프 적중 귀속(graph T1 + T3 적중 188 중 처분 · 판례 경로 포함 0.702, 법령 0은 expand_law_start false 설정 구조에서 정해지는 값이며 법령명 단서가 도움이 안 됐다는 뜻이 아님). 최빈 조문 기준선(질문을 읽지 않는 고정 목록)이 T1 0.470으로 graph 0.435보다 높다(T1 hit@5의 한계, T3는 0.267). 시스템 행(경로 포함 파이프라인) 공문서 T1 0.425 · T3 0.574, 구어체 T1 0.385 · T3 0.477(graph 검색보다 낮은 문항은 모두 refuse 경로). T7은 기술 통계(공문서 graph 0.554 [0.465, 0.639], 구어체 graph 0.571, 문항 독립 가정 95% 구간, 독립 단위 112는 공문서 주 평가 121 기준이며 구어체 119는 따로 세지 않음). 층별: 우위는 대표 조문 사례가 그래프에 남은 층에서 나온다. 말투 강건성(PREREG 298행, 조문 + 법령명 가림 − 구어체 raw): 말투가 바뀌어 떨어진 경우는 검출되지 않았다(유의한 것은 hybrid T1 -0.080 [-0.135, -0.025] p=0.0052 하나로 구어체 쪽이 높음). 표본: 공문서 T1 + T3 376(PREREG 예상 383 − 라벨 검수 제외 T3 7, AMENDMENTS 14 (5)), 구어체 374(T3 183 − 바꿔 쓰기 생성 실패 2(AMENDMENTS 8) − 제외 7). T2 · T4는 구조 질의로 따로 설명하고 헤드라인 근거로 쓰지 않는다. (5) 결과를 만든 도구: retrieval_main · _unmasked · _law_masked · robust는 eval/score.py 34981d86ab54(16), answers_main_4b · _8b · retrieval_most_frequent · retrieval_system은 240482fe5da1(19), after22/ 5개 · robust_headline_ref는 84f4a2ece25e(22)로 만들었다. 16 · 19 버전 결과 8개는 AMENDMENTS 22 G0에서 22 버전으로 다시 채점해 같음을 확인했다. t2c_main · t2c_colloquial은 eval/score_cypher.py 135386e8dc12, graph_attribution은 scripts/graph_attribution.py 54a36b787e1c(21). (6) 동결 파일 95개(new_hashes, prereg.sha256 = .json · .jsonl은 LF 정규화 뒤 sha256): data/runs/score_test/ 채점 결과 17(retrieval_main · _unmasked · _law_masked · retrieval_most_frequent · retrieval_system · robust · robust_headline_ref · graph_attribution · t2c_main · t2c_colloquial · answers_main_4b · answers_main_8b, after22/ retrieval_colloquial · retrieval_colloquial_raw · retrieval_system_colloquial · answers_colloquial_4b · answers_colloquial_8b)와 test 실행 기록 jsonl 39 · 옆 meta 39(graph · vector · hybrid 각 test · test_unmasked · test_law_masked · test_colloquial · test_colloquial_raw, most_frequent test, system_graph test · test_colloquial, t2c_4b test · test_colloquial · test_colloquial_raw · test_refusal, t2c_8b test · test_colloquial · test_refusal, answer_4b_graph test · test_colloquial · test_colloquial_raw · test_refusal, answer_4b_vector · answer_4b_hybrid test · test_refusal, answer_8b_file · answer_api test · test_colloquial · test_refusal). AMENDMENTS 21이 해시한 jsonl 5개도 다시 넣는다(값 같음). score_test/ 바로 아래의 AMENDMENTS 22 수정 전 구어체 결과 5개와 retrieval_main_after19.json(19 확인용 사본)은 넣지 않고 쓰지 않는다. (7) 이 기록 뒤 결과 파일 · 위 해석을 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다.
```

## 파일 목록 · G0 대조 코드

```python
import json, sys
from pathlib import Path
sys.path.insert(0, "eval")
import prereg

R = "data/runs"
RESULTS = [f"{R}/score_test/{n}.json" for n in (
    "retrieval_main", "retrieval_main_unmasked", "retrieval_main_law_masked", "retrieval_most_frequent", "retrieval_system",
    "robust", "robust_headline_ref", "graph_attribution", "t2c_main", "t2c_colloquial", "answers_main_4b", "answers_main_8b")]
RESULTS += [f"{R}/score_test/after22/{n}.json" for n in (
    "retrieval_colloquial", "retrieval_colloquial_raw", "retrieval_system_colloquial", "answers_colloquial_4b", "answers_colloquial_8b")]
RET5 = ["test", "test_unmasked", "test_law_masked", "test_colloquial", "test_colloquial_raw"]
RUNS = {"graph": RET5, "vector": RET5, "hybrid": RET5, "most_frequent": ["test"], "system_graph": ["test", "test_colloquial"],
        "t2c_4b": ["test", "test_colloquial", "test_colloquial_raw", "test_refusal"],
        "t2c_8b": ["test", "test_colloquial", "test_refusal"],
        "answer_4b_graph": ["test", "test_colloquial", "test_colloquial_raw", "test_refusal"],
        "answer_4b_vector": ["test", "test_refusal"], "answer_4b_hybrid": ["test", "test_refusal"],
        "answer_8b_file": ["test", "test_colloquial", "test_refusal"], "answer_api": ["test", "test_colloquial", "test_refusal"]}
FILES = RESULTS + [f"{R}/{d}/{s}{x}" for d, ss in RUNS.items() for s in ss for x in (".jsonl", ".meta.json")]
TOOLS = {"eval/score.py": "84f4a2ece25e", "eval/score_cypher.py": "135386e8dc12", "scripts/graph_attribution.py": "54a36b787e1c"}
BOUND = {"T1": 0.071, "T3": 0.112, "T1+T3": 0.112}
BOUND_LIST = {("retrieval_main", "graph vs hybrid T1+T3"), ("retrieval_main_law_masked", "graph vs hybrid T3"),
              ("retrieval_main_law_masked", "graph vs hybrid T1+T3"), ("after22/retrieval_colloquial", "graph vs hybrid T1+T3"),
              ("after22/retrieval_colloquial_raw", "graph vs hybrid T3"), ("after22/retrieval_colloquial_raw", "graph vs hybrid T1+T3"),
              ("answers_main_4b", "h4b vs v4b T3"), ("answers_main_4b", "g4b vs h4b T3"), ("answers_main_4b", "g4b vs 8b T3"),
              ("after22/answers_colloquial_4b", "g4b vs 8b T3"), ("robust_headline_ref", "hybrid T1")}


def J(n):
    return json.loads(Path(f"{R}/score_test/{n}.json").read_text(encoding="utf-8"))


def D(n, k):    # 비교 차이 [구간]
    d = J(n)["retrieval_compare"][k]
    return f"{d['diff']:+.3f} [{d['lo']:+.3f}, {d['hi']:+.3f}]"


def P(n, k):
    return f"p={J(n)['retrieval_compare'][k]['p']:.4f}"


def H(n, s, t, ci=False):   # hit@5
    d = J(n)["retrieval"][s][t]["hit5"]
    return f"{d['value']:.3f} [{d['lo']:.3f}, {d['hi']:.3f}]" if ci else f"{d['value']:.3f}"


def EXPECT():
    m, c = "retrieval_main", "after22/retrieval_colloquial"
    out = [D(m, f"{a} vs {b} {t}") for t in ("T1", "T3", "T1+T3") for a, b in (("graph", "vector"), ("hybrid", "vector"), ("graph", "hybrid"))]
    out += [D(c, f"{a} vs {b} {t}") for t in ("T1", "T3", "T1+T3") for a, b in (("graph", "vector"), ("hybrid", "vector"), ("graph", "hybrid"))]
    out += [P(m, "graph vs hybrid T1"), P(c, "graph vs hybrid T1")]
    gain = lambda t: J(m)["retrieval"]["graph"][t]["hit5"]["value"] - J("retrieval_main_law_masked")["retrieval"]["graph"][t]["hit5"]["value"]
    out += [f"T1 {gain('T1'):+.3f}", f"T3 {gain('T3'):+.3f}"]
    a = J("graph_attribution")["runs"]["graph"]["summary"]["T1+T3"]
    out += [f"적중 {a['hits']}", f"처분 · 판례 경로 포함 {a['포함']['처분 · 판례'][1]:.3f}"]
    assert a["포함"]["법령"][0] == 0 and a["법령(가중 끔)"][0] == 0
    out += [f"T1 {H('retrieval_most_frequent', 'most_frequent', 'T1')}", f"graph {H(m, 'graph', 'T1')}",
            f"T3는 {H('retrieval_most_frequent', 'most_frequent', 'T3')}"]
    out += [f"공문서 T1 {H('retrieval_system', 'system', 'T1')} · T3 {H('retrieval_system', 'system', 'T3')}",
            f"구어체 T1 {H('after22/retrieval_system_colloquial', 'system', 'T1')} · T3 {H('after22/retrieval_system_colloquial', 'system', 'T3')}"]
    out += [f"공문서 graph {H(m, 'graph', 'T7', True)}", f"구어체 graph {H(c, 'graph', 'T7')}"]
    rb = J("robust")["robust"]["hybrid"]["T1"]
    out += [f"hybrid T1 {rb['diff']:+.3f} [{rb['lo']:+.3f}, {rb['hi']:+.3f}] p={rb['p']:.4f}"]
    out += [f"n {J(m)['retrieval']['graph']['T1+T3']['hit5']['n']}", f"n {J(c)['retrieval']['graph']['T1+T3']['hit5']['n']}"]
    return out


def bound_list():
    found = set()
    for f in RESULTS:
        n = f.split("score_test/")[1][:-5]
        x = J(n)
        for sec in ("retrieval_compare", "answers_compare"):
            for k, v in (x.get(sec) or {}).items():
                t = k.split()[-1]
                if t in BOUND and v.get("p") is not None and v["p"] < 0.05 and abs(v["diff"]) < BOUND[t]:
                    found.add((n, k))
        for s, v in (x.get("robust") or {}).items():   # 말투 강건성(공문서 − 구어체 짝 비교)
            for t, d in v.items():
                if t in BOUND and isinstance(d, dict) and d.get("p") is not None and d["p"] < 0.05 and abs(d["diff"]) < BOUND[t]:
                    found.add((n, f"{s} {t}"))
    return found


def g0(block):
    bad = []
    for f, h in TOOLS.items():
        if not prereg.sha256(Path(f)).startswith(h):
            bad.append(f"도구 해시 {f}")
    if len(FILES) != 95 or len(set(FILES)) != 95:
        bad.append(f"FILES {len(FILES)}")
    bad += [f"없음 {f}" for f in FILES if not Path(f).exists()]
    for d in RUNS:
        extra = {p.as_posix() for p in Path(f"{R}/{d}").glob("test*") if p.suffix in (".jsonl", ".json")} - set(FILES)
        bad += [f"목록 밖 실행 기록 {e}" for e in sorted(extra)]
    exp = EXPECT()
    bad += [f"블록에 없음: {s}" for s in exp if s not in block]
    for n in ("retrieval_main", "after22/retrieval_colloquial"):   # 블록에 p<0.0001로 적은 비교(T1 ③ 제외)
        for t in ("T1", "T3", "T1+T3"):
            for a, b in (("graph", "vector"), ("hybrid", "vector"), ("graph", "hybrid")):
                k = f"{a} vs {b} {t}"
                if k != "graph vs hybrid T1" and not J(n)["retrieval_compare"][k]["p"] < 1e-4:
                    bad.append(f"p<0.0001 아님: {n} {k}")
    if bound_list() != BOUND_LIST:
        bad.append(f"상한 안 목록 다름: {sorted(bound_list() ^ BOUND_LIST)}")
    print(f"G0-3 도구 {len(TOOLS)} · G0-4 파일 {len(FILES)} · G0-5 수치 {len(exp)} · 상한 안 {len(BOUND_LIST)}")
    print("위반:", bad or 0)
    return 1 if bad else 0
```

## 기록 뒤 확인
1. `amend` 출력의 `"id"`가 23이고 `new_hashes`가 95개, null 값이 없다.
2. `new_hashes`의 각 값이 `prereg.sha256(파일)`과 같다(.json · .jsonl은 LF 정규화. `sha256sum` · `Get-FileHash` 값과 다를 수 있으니 그것으로 확인하지 않는다).
3. 커밋(`eval/AMENDMENTS.md`) 뒤 `git status --porcelain`이 비어 있다.
4. 백업 4: `python scripts/backup_manifest.py make 4 --tag 1207` → 사용자가 외장에 복사(저장소 기준 경로 유지, 목록 파일 `data/backups/backup4_1207.sha256` 포함) → `python scripts/backup_manifest.py verify 4 <외장 폴더> --tag 1207` → 목록 파일 sha256을 PLAN 40차에 더하고 커밋.
