# AMENDMENTS 22 초안: 구어체 T4-M4 정답 조회 수정(`eval/score.py` 버그 수정)

- 기록: `eval/prereg.py amend --kind fix --files eval/score.py tests/test_score.py`에 아래 블록을 `--content`로 넘긴다. 블록은 이 초안 파일에서 읽어 인자 목록으로 넘긴다(셸 따옴표를 거치지 않음):
  `python -c "import re,subprocess,sys; t=open('docs/amend-draft-colloquial-m4-fix-20261207.md',encoding='utf-8').read(); c=re.search(r'## 항목 22 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','fix','--content',c,'--files','eval/score.py','tests/test_score.py'],check=True)"`
- 계기: 2026-12-07 E-17(핵심 성과 2 동결) 검토에서, 구어체 채점이 T4-M4 정답을 찾지 못해 구어체 T4-M4 문항을 모두 "정답 미확정"으로 빼고 있었음을 찾았다. 사전등록 "수정 절차"대로, 고친 값을 계산하기 전에 무엇을 · 왜 고쳤는지 먼저 적는다.
- 기록 조건: 수정 · 테스트 · 이 초안을 커밋한 뒤, 아래 G0를 통과하고 사용자가 확정한다. **이 기록 뒤에 처음으로** 구어체를 다시 채점한다.
- 항목 번호 22는 지금 항목 수 21에서 온 값이다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`, `PYTHONIOENCODING=utf-8`), 저장소 루트, Neo4j 켬.

0. `pytest -q` 통과. 기대값 611 통과 · 1 건너뜀(610 · 1에 이 수정의 테스트 1개를 더함). 건너뜀이 1보다 많으면 Neo4j가 꺼진 것이라 통과로 보지 않는다.
1. `git status --porcelain` 출력 없음.
2. 항목 수 21: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`.
3. `pytest -q tests/test_score.py -k colloquial_m4` 통과.
4. 파일 sha256 앞 12자가 블록 값과 같다: `eval/score.py` 84f4a2ece25e · `tests/test_score.py` f5300c0b28ad.
5. **공문서 결과가 바뀌지 않음:** 공문서(구어체 아님) 채점 8개를 새 `score.py`로 저장소 밖 임시 폴더에 다시 채점해, 기존 결과 JSON과 내용이 모두 같다. 대상: `retrieval_main` · `retrieval_main_unmasked` · `retrieval_main_law_masked` · `retrieval_system` · `retrieval_most_frequent` · `robust` · `answers_main_4b` · `answers_main_8b`(명령은 2026-12-06 · 12-07 채점과 같고 `--out`만 임시 폴더). 구어체 채점은 하지 않는다. (2026-12-07 커밋 전 사전 확인: 8개 모두 같음)
6. `python eval/prereg.py check` 통과.

## 항목 22 기록할 문구

```
구어체 T4-M4 정답 조회 수정(eval/score.py 버그 수정, PREREG 4-2-1 203행 '정답은 원래 문항의 정답(M4는 m4_resolved_*.json)을 그대로 씁니다' · 수정 절차, 2026-12-07 E-17 검토, 고친 구어체 값을 보기 전): (1) 계기 · 시점: 2026-12-07 핵심 성과 2 동결 검토에서, eval/score.py(AMENDMENTS 19 240482fe5da1)의 gold()가 T4-M4 정답을 m4_resolved_retrieval.json에서 문항 id로 찾는데, 구어체 문항 id에는 ':c'가 붙어 있어 구어체 T4-M4를 모두 '정답 미확정'으로 빼고 있었음을 찾았다. 실행 기록에는 구어체 T4-M4가 모두 있다. 영향은 구어체 채점뿐이다: 구어체 검색(주장 행 · raw 보조 행 · 시스템 행), 구어체 답변(4B · 4B raw · 8B · API), 구어체 API 대비 비율(4B 1.154 · 8B 1.232, n 813). 공문서 채점(검색 헤드라인 · 가림 보조 행 · 최빈 조문 · 시스템 행 · 답변 · API 대비 비율)과 말투 강건성(T1 · T3 · T7만)은 영향이 없고, T1 · T3 헤드라인도 영향이 없다. 이 기록 전에는 고친 구어체 값을 계산하지 않았다. 모델 실행은 다시 하지 않는다(기존 실행 기록을 다시 채점만 함). (2) 수정: gold()가 M4 정답을 item['orig_id'](구어체 짝)가 있으면 그것으로, 없으면 item['id']로 찾는다(eval/score.py 84f4a2ece25e, 테스트 tests/test_score.py f5300c0b28ad: 구어체 짝이 원래 문항 정답을 쓰고, 미선정이면 정답 미확정, 선정된 구어체 M4가 실행 기록에 없으면 멈춤). 구어체가 아닌 문항은 orig_id가 없어 결과가 그대로다(G0에서 공문서 채점 8개가 기존 결과와 같음을 확인). (3) 구어체 T4-M4 구성: 구어체 T4-M4 30문항은 Text2Cypher 선정(m4_resolved_t2c.json)의 원래 문항에서 만들어졌고, 검색 · 답변 정답 선정(m4_resolved_retrieval.json, 30)과 한 문항이 다르다: test:m4_citing_articles:014는 검색 정답에 있으나 구어체 짝이 없고, test:m4_citing_articles:032:c는 원래 문항이 검색 정답에 없어 정답 미확정으로 빠진다. 그래서 구어체 T4-M4 검색 · 답변 n은 29다. (4) 다시 채점: 이 기록 뒤 구어체 채점 5개를 같은 명령 · 같은 입력으로 다시 해 data/runs/score_test/after22/에 쓴다(retrieval_colloquial · retrieval_colloquial_raw · retrieval_system_colloquial · answers_colloquial_4b · answers_colloquial_8b). 기존 파일은 지우지 않고 '수정 전'으로 남기며, 보고 · 동결에는 after22 결과를 쓴다. 구어체 T1 · T3 · T7 · T2 · T4-M1 ~ M3 값은 바뀌지 않아야 하며(달라지면 멈추고 원인을 확인), 바뀌는 것은 T4-M4 행과 T4-M4가 들어가는 전체 · 비율 값이다.
```

## 기록 뒤 확인 · 실행
1. `amend` 출력의 `"id"`가 22이고 `new_hashes`에 `eval/score.py` · `tests/test_score.py`가 있다. 커밋(`eval/AMENDMENTS.md`) 뒤 `git status --porcelain`이 비어 있다.
2. 구어체 채점 5개를 같은 명령으로 `data/runs/score_test/after22/`에 다시 쓴다.
3. 수정 전 결과와 비교해, T4-M4 밖의 유형별 값(T1 · T3 · T7 · T2 · T4-M1 ~ M3, 그 비교 · 층별 값)이 같고 T4-M4 행만 새로 생겼거나 바뀌었는지 확인한다. 전체 · API 대비 비율은 T4-M4가 들어가 바뀐다.
4. 바뀐 값을 week2-notes E-15 절에 반영한다(구어체 T4-M4 행, 구어체 답변 전체 · API 대비 비율).
