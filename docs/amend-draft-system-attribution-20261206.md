# AMENDMENTS 21 초안: "시스템" 행 · 그래프 적중 귀속 계산 방법 고정(PREREG 4-5 294 · 306~308행)

- 기록: `python eval/prereg.py amend --kind rule --content "<아래 한 줄>" --files scripts/graph_attribution.py scripts/system_row.py tests/test_graph_attribution.py tests/test_system_row.py`
  - 4개 파일의 sha256 64자가 `new_hashes`에 남는다. 두 스크립트는 기록 뒤 고치지 않고, 결과 JSON · 옆 파일에 스크립트 sha256을 적는다.
- 계기: 2026-12-06 E-15 채점 뒤, PREREG 294행 "시스템" 행과 306~308행 그래프 적중 귀속이 `score.py` 출력에 없음을 찾았다. 핵심 성과 2 동결(12-07 오전, PREREG 310행 "위 두 보조 정보와 함께") 전에 채운다. 사용자 결정(2026-12-06): 둘 다 PREREG 정의대로 계산한다.
- 기록 조건: 스크립트 · 테스트 · 이 초안을 커밋한 뒤 G0를 통과하고 사용자가 확정한다. **이 기록 뒤에 처음으로** 시스템 행 순위 파일을 만들고 채점하며, 귀속을 계산한다(기록 전에는 순위 재현 대조만 했다).
- 항목 번호 21은 항목 수 20에서 온 값이다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬, 저장소 루트, **Neo4j 켬**(G0-0 · G0-4 · 귀속 계산이 동결 그래프를 읽는다). 임베딩 서버는 필요 없다(질의 벡터 캐시만 읽음).

0. `pytest -q` 통과(2026-12-06 Neo4j 켬: 606 통과 · 1 건너뜀).
1. `git status --porcelain` 출력 없음.
2. 항목 수 20.
3. `pytest -q tests/test_system_row.py tests/test_graph_attribution.py` 통과.
4. 순위 재현 대조: `python scripts/graph_attribution.py --run graph=data/runs/graph/test.jsonl --run hybrid=data/runs/hybrid/test.jsonl --check-only` → graph · hybrid 모두 "대조 문항 376, 순위 재현 불일치 0"(귀속은 계산하지 않음).
5. `python eval/prereg.py check` 통과.

## 항목 21 기록할 문구

```
"시스템" 행 · 그래프 적중 귀속 계산 방법 고정(PREREG 4-5 294행 시스템 행 · 306~308행 그래프 적중 귀속 · 310행 헤드라인 보조 정보, 2026-12-06 사용자 결정 '둘 다 PREREG대로', 핵심 성과 2 동결 전): (1) 계기 · 시점: E-15 채점(2026-12-06) 뒤 두 항목이 eval/score.py 출력에 없음을 찾았다. 이 기록은 검색 · Text2Cypher · 답변 · 최빈 조문 test 점수를 본 뒤에 한다. 두 계산 모두 새 모델 실행 없이 이미 있는 test 기록(동결 코드 · 동결 그래프로 만든 것)만 읽고, 방법을 이 항목에 먼저 고정한 뒤 처음 계산한다(기록 전에는 아래 (2) · (3)의 재현 대조만 했고 적중 · 귀속 값은 보지 않았다). (2) 시스템 행(scripts/system_row.py 9523a7f3916a, 테스트 tests/test_system_row.py a5b86ade0c34): 답변 파이프라인 검색 순위 = mfds.pipeline.answer.merge(경로가 cypher면 Text2Cypher 결과 uid, to_units(기본 검색 순위)) 앞 5개(answer.run과 같은 동결 함수). 경로 · Cypher uid는 4B graph 답변 test 기록(answer_4b_graph test · test_colloquial, config 2bc7b2dbbbb9), 기본 검색 순위는 graph 검색 test 기록(graph test · test_colloquial, config 408f4b7992e7, 같은 날 같은 동결 코드 · 같은 입력 · 같은 정규화 캐시)에서 읽는다. 경로가 refuse이거나 경로 분류 형식 오류면 빈 목록(적중 없음). 재현 확인(값 미확인): 재구성 순위의 조문 단위가 실제 서브그래프에 모두 있는 문항 공문서 651 / 882 · 구어체 646 / 825(refuse 제외), 나머지는 모두 4번째 · 5번째 자리만 빠져 서브그래프 글자 예산(3,900자)이 뒤쪽을 자른 것과 맞는다. hit@5는 예산으로 잘리기 전 순위로 잰다(PLAN 717행 'Cypher 결과를 맨 앞에 두고 기본 검색으로 채운' 순위). 행: 공문서 main headline(886) · 구어체 주장 행(정규화 입력, 852). 출력 data/runs/system_graph/test.jsonl · test_colloquial.jsonl(+ 옆 파일에 두 원천 기록 경로 · sha256 · config 해시, 스크립트 sha256). 채점은 eval/score.py(AMENDMENTS 19 240482fe5da1)로 다른 검색 행과 같은 제외 · 정답 규칙, 기술 통계 행으로 보고한다(검색 방식과의 McNemar는 사전 등록된 주장이 아니므로 하지 않는다). (3) 그래프 적중 귀속(scripts/graph_attribution.py ce853788958b, 테스트 tests/test_graph_attribution.py bd0ac0c55345): 대상은 graph · hybrid 검색 test 헤드라인 입력의 T1 · T3 적중(score.py와 같은 정답 · 제외: 현행 정답, 검수 틀림 · 정답 빔 · 전부 삭제 제외, 조문 단위 앞 5개). 문항마다 앞 5개에서 처음 나온 정답 조문 G 하나를 귀속한다. 시작 노드는 동결 graph_ranked와 같은 방법으로 다시 만들고(질문 속 조문 article · 법령명 law · 성분 ingredient · 모든 노드 종류 벡터 상위 10, 질의 벡터는 캐시만 읽음), 다시 만든 시작 노드로 GraphData.expand를 돌린 순위가 기록된 순위와 같아야 한다(2026-12-06 대조: graph · hybrid 모두 376문항 불일치 0). 시작 노드마다 expand와 같은 규칙(2홉, 구법 엣지 없음, Law · AdminRule은 넓히지 않음, expand_law_start false)으로 너비 우선 거리를 재고, 근거 종류 노드 중 조문 단위가 G인 노드까지의 최소 거리를 구해, 전체 최소 거리로 닿은 시작 노드의 분류를 모두 적는다(307행 동률 복수 귀속). 분류(해석, 사용자 승인): 처분 · 판례 = 벡터로 잡힌 Case · Disposition, 조문 = 질문 속 조문 + 벡터로 잡힌 Article · Paragraph · Item, 법령 = 질문 속 법령명 + 벡터로 잡힌 Law, 기타 = 성분 + 그 밖의 벡터 라벨(라벨별 수를 함께 적음). 순위 가중 방식의 법령(308행): law 시작 노드 가중치를 0으로 두고 다시 순위를 매겼을 때 G가 앞 5개에서 빠지는 적중을 '법령(가중 끔)'으로 따로 센다. 지금 설정(expand_law_start false)에서는 법령 시작 노드가 넓혀지지 않아 법령 경로 귀속 · 법령(가중 끔) 모두 0에 가까울 것으로 예상하며, 그래도 정의대로 잰다. hybrid는 G가 그래프 확장으로 닿으면 위 경로 귀속, 닿지 않으면 '벡터 순위만'으로 따로 센다. 보고: 유형(T1 · T3 · 합산)별 적중 수, 분류별 '그 분류를 포함한 적중' 수 · 비율(합이 100%를 넘을 수 있음)과 '그 분류 하나로만' 수 · 비율, 법령(가중 끔) 수 · 비율. 출력 data/runs/score_test/graph_attribution.json(문항별 상세 포함). 귀속은 설명용 보조 정보이고 검정하지 않는다. (4) 이 기록 뒤 두 스크립트 · 테스트를 바꾸면 이 항목의 해시와 달라지므로, 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다.
```

## 기록 뒤 확인 · 실행
1. `amend` 출력의 `"id"`가 21이고 `new_hashes`에 4개 파일이 있다. 커밋(`eval/AMENDMENTS.md`) 뒤 `git status --porcelain`이 비어 있다.
2. 시스템 행:
   - `python scripts/system_row.py --answers data/runs/answer_4b_graph/test.jsonl --retrieval data/runs/graph/test.jsonl --out data/runs/system_graph/test.jsonl`
   - `python scripts/system_row.py --answers data/runs/answer_4b_graph/test_colloquial.jsonl --retrieval data/runs/graph/test_colloquial.jsonl --out data/runs/system_graph/test_colloquial.jsonl`
   - 옆 파일의 `tool_sha256`이 이 항목 값과 같고 `git_dirty` 0.
   - `python eval/score.py --evalset eval/evalset/v1-r1 --split test --m4-answers eval/evalset/v1-r1/m4_resolved_retrieval.json --judgments eval/label_audit_judgments.csv --retrieval system=data/runs/system_graph/test.jsonl --out data/runs/score_test/retrieval_system.json`
   - 구어체: 같은 명령에 `--colloquial --colloquial-judgments eval/colloquial_judgments.csv`, 입력 `test_colloquial.jsonl`, 출력 `retrieval_system_colloquial.json`.
3. 귀속: `python scripts/graph_attribution.py --run graph=data/runs/graph/test.jsonl --run hybrid=data/runs/hybrid/test.jsonl --out data/runs/score_test/graph_attribution.json`(Neo4j 켬). 결과 JSON의 `tool_sha256`이 이 항목 값과 같다.
4. 결과를 week2-notes E-15 절에 더한다(최빈 조문 행과 함께).
