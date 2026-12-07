# AMENDMENTS 21 초안: "시스템" 행 · 그래프 적중 귀속 계산 방법 고정(PREREG 4-5 294 · 306~308행)

- 기록: `eval/prereg.py amend --kind rule --files scripts/graph_attribution.py scripts/system_row.py tests/test_graph_attribution.py tests/test_system_row.py`에 아래 블록을 `--content`로 넘긴다.
  - 블록에 큰따옴표(`"시스템"`)가 있으므로 셸 명령줄에 붙여 넣지 않는다. 이 초안 파일에서 블록을 읽어 인자 목록으로 넘긴다:
    `python -c "import re,subprocess,sys; t=open('docs/amend-draft-system-attribution-20261206.md',encoding='utf-8').read(); c=re.search(r'## 항목 21 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','rule','--content',c,'--files','scripts/graph_attribution.py','scripts/system_row.py','tests/test_graph_attribution.py','tests/test_system_row.py'],check=True)"`
  - 4개 파일의 sha256 64자가 `new_hashes`에 남는다. 두 스크립트는 기록 뒤 고치지 않고, 결과 JSON · 옆 파일에 스크립트 sha256을 적는다.
- 계기: 2026-12-06 E-15 채점 뒤, PREREG 294행 "시스템" 행과 306~308행 그래프 적중 귀속이 `score.py` 출력에 없음을 찾았다. 핵심 성과 2 동결(PREREG 310행 "위 두 보조 정보와 함께") 전에 채운다. 사용자 결정(2026-12-06): 둘 다 PREREG 정의대로 계산한다.
- 2026-12-07 검토 반영(커밋 554e257 초안 대비):
  - 시스템 행 순위는 4B graph 답변 기록의 `subgraph_doc.units`에 이미 남아 있다. 재구성 순위와 공문서 886/886 · 구어체 852/852가 순서까지 같다. 스크립트는 기록된 값을 쓰고, 재구성과 다르면 멈춘다. 이전 초안의 간접 확인 값 "651 / 882"는 652가 맞다(본문에서 뺐다).
  - 법령 경로 귀속 · 법령(가중 끔)은 설정 구조에서 0으로 정해진다(아래 (3)). "0에 가까울 것으로 예상"을 고쳤다.
  - 법령 분류에서 "벡터로 잡힌 Law"를 뺐다(PREREG 306행 문구대로. 벡터 색인에 Law 라벨이 없어 값은 같다).
  - 법령(가중 끔) 판정을 "처음 정답 G가 빠짐"에서 "적중이 사라짐(앞 5개에 정답 조문이 하나도 없음)"으로 고쳤다(308행 문구).
  - 보고에 최소 홉 거리별 수를 더했다. PLAN 717행 인용을 원문대로 고쳤다. 입력 범위를 바로 적었다.
- **"기타" 분류의 구성(사용자 확정):** 성분 → 기타, 벡터로 잡힌 조문 → 조문은 2026-12-06 추천안을 사용자가 받아들였다('둘 다 PREREG대로'). 그 밖의 벡터 라벨(Annex 별표 · AdminArticle 고시 조문 · DurRule · AdminAppeal 심판 · Interpretation 해석례)을 기타로 묶는 것은 2026-12-07 검토 뒤 사용자가 확정했다('이대로 확정').
- 기록 조건: 스크립트 · 테스트 · 이 초안을 커밋한 뒤 G0를 통과하고 사용자가 확정한다. **이 기록 뒤에 처음으로** 시스템 행 순위 파일을 만들고 채점하며, 귀속을 계산한다(기록 전에는 순위 대조만 했다).
- 항목 번호 21은 항목 수 20에서 온 값이다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬, 저장소 루트, **Neo4j 켬**(G0-0 · G0-4 · 귀속 계산이 동결 그래프를 읽는다). 임베딩 서버는 필요 없다(질의 벡터 캐시만 읽음).

0. `pytest -q` 통과(2026-12-06 Neo4j 켬: 606 통과 · 1 건너뜀. 2026-12-07 검토 반영으로 두 테스트 파일에 4개를 더함).
1. `git status --porcelain` 출력 없음.
2. 항목 수 20.
3. `pytest -q tests/test_system_row.py tests/test_graph_attribution.py` 통과(15개).
4. 순위 재현 대조: `python scripts/graph_attribution.py --run graph=data/runs/graph/test.jsonl --run hybrid=data/runs/hybrid/test.jsonl --check-only` → graph · hybrid 모두 "대조 문항 376, 순위 재현 불일치 0"(귀속은 계산하지 않음).
5. 지금 파일의 sha256 앞 12자가 블록 값과 같다: `system_row.py` e4a921919f4f · `graph_attribution.py` 54a36b787e1c · `test_system_row.py` 98f551b96c6f · `test_graph_attribution.py` 3f29fd96ab8b.
6. `python eval/prereg.py check` 통과.

## 항목 21 기록할 문구

```
"시스템" 행 · 그래프 적중 귀속 계산 방법 고정(PREREG 4-5 294행 시스템 행 · 306~308행 그래프 적중 귀속 · 310행 헤드라인 보조 정보, 2026-12-06 사용자 결정 '둘 다 PREREG대로', 핵심 성과 2 동결 전): (1) 계기 · 시점: E-15 채점(2026-12-06) 뒤 두 항목이 eval/score.py 출력에 없음을 찾았다. 이 기록은 검색 · Text2Cypher · 답변 · 최빈 조문 test 점수를 본 뒤에 한다. 두 계산 모두 새 모델 실행 없이 이미 있는 test 기록(동결 코드 · 동결 그래프로 만든 것)을 읽고, 귀속은 여기에 더해 동결 그래프(Neo4j) · 평가 세트 · 검수 판정 · 벡터 색인 · 질의 벡터 캐시를 읽는다. 방법을 이 항목에 먼저 고정한 뒤 처음 계산한다(기록 전에는 아래 (2) · (3)의 순위 대조만 했고 적중 · 귀속 값은 보지 않았다). (2) 시스템 행(scripts/system_row.py e4a921919f4f, 테스트 tests/test_system_row.py 98f551b96c6f): 순위 = 4B graph 답변 test 기록(answer_4b_graph test · test_colloquial, config 2bc7b2dbbbb9)의 subgraph_doc.units. 이 값은 answer.run이 만든 파이프라인 검색 순위(PLAN 717행 'cypher 경로는 Text2Cypher 결과의 근거 ID를 목록 맨 앞에 두고 나머지를 기본 검색으로 채운다') 앞 5개로, 서브그래프 글자 예산(3,900자)으로 본문이 잘리기 전 순위다. 경로 분류 형식 오류면 subgraph_doc이 없고 refuse면 빈 서브그래프라 둘 다 빈 목록(적중 없음). 대조: 같은 답변 기록의 경로 · Cypher uid와 graph 검색 test 기록(graph test · test_colloquial, config 408f4b7992e7, 같은 동결 코드 · 같은 입력 · 같은 정규화 캐시)의 순위로 mfds.pipeline.answer.merge(경로가 cypher면 Cypher uid, to_units(기본 검색 순위))를 다시 만든 값과 문항마다 같아야 하며 다르면 멈춘다(2026-12-07 대조: 공문서 886/886 · 구어체 852/852 순서까지 일치). 행: 공문서 main headline(886) · 구어체 주장 행(정규화 입력, 852). 출력 data/runs/system_graph/test.jsonl · test_colloquial.jsonl(+ 옆 파일에 두 원천 기록 경로 · sha256 · config 해시, 스크립트 sha256, 대조 결과). 채점은 eval/score.py(AMENDMENTS 19 240482fe5da1)로 다른 검색 행과 같은 제외 · 정답 규칙, 기술 통계 행으로 보고한다(검색 방식과의 McNemar는 사전 등록된 주장이 아니므로 하지 않는다). (3) 그래프 적중 귀속(scripts/graph_attribution.py 54a36b787e1c, 테스트 tests/test_graph_attribution.py 3f29fd96ab8b): 대상은 graph · hybrid 검색 test 헤드라인 입력의 T1 · T3 적중(score.py와 같은 정답 · 제외: 현행 정답, 검수 틀림 · 정답 빔 · 전부 삭제 제외, 조문 단위 앞 5개). 문항마다 앞 5개에서 처음 나온 정답 조문 G 하나를 귀속한다. 시작 노드는 동결 graph_ranked와 같은 방법으로 다시 만들고(질문 속 조문 article · 법령명 law · 성분 ingredient · 모든 노드 종류 벡터 상위 10, 질의 벡터는 캐시만 읽음), 다시 만든 시작 노드로 GraphData.expand를 돌린 순위가 기록된 순위와 같아야 한다(2026-12-06 대조: graph · hybrid 모두 376문항 불일치 0). 시작 노드마다 expand와 같은 규칙(2홉, 구법 엣지 없음, Law · AdminRule은 넓히지 않음, expand_law_start false)으로 너비 우선 거리를 재고, 근거 종류 노드 중 조문 단위가 G인 노드까지의 최소 거리를 구해, 전체 최소 거리 d*로 닿은 시작 노드의 분류를 모두 적는다(307행 동률 복수 귀속). d*=0(시작 노드가 곧 G의 조문 단위)이면 다른 경로가 1홉으로 닿아도 d*=0인 시작 노드만 센다. 분류: 처분 · 판례 = 벡터로 잡힌 Case · Disposition, 조문 = 질문 속 조문 + 벡터로 잡힌 Article · Paragraph, 법령 = 질문의 법령명으로 잡힌 Law 노드만(306행 문구), 기타 = 성분 + 그 밖의 벡터 라벨(Annex 별표 · AdminArticle 고시 조문 · DurRule · AdminAppeal 심판 · Interpretation 해석례, 라벨별 수를 함께 적음). 해석 근거: 성분 → 기타 · 벡터로 잡힌 조문 → 조문은 2026-12-06 사용자 결정, 기타의 라벨 구성은 2026-12-07 사용자 확정('이대로 확정'). 순위 가중 방식의 법령(308행): law 시작 노드 가중치를 0으로 두고 다시 순위를 매겼을 때 적중이 사라지는(앞 5개에 정답 조문이 하나도 남지 않는) 문항을 '법령(가중 끔)'으로 따로 센다. 지금 설정(expand_law_start false)에서 Law 시작 노드는 넓혀지지 않고 Law는 순위에 오르는 근거 종류도 아니어서, 가중치와 무관하게 순위에 기여하지 않는다. 따라서 법령 경로 귀속 · 법령(가중 끔)은 측정으로 얻는 값이 아니라 설정 구조에서 0으로 정해지며, 보고에 이 점을 함께 적는다('법령명 단서가 도움이 안 됐다'는 뜻이 아니다. 법령명 단서의 이득은 가림 보조 행의 헤드라인 vs 조문 + 법령명 가림 차이가 잰다). 그래도 정의대로 잰다. hybrid는 G가 그래프 확장으로 닿으면 위 경로 귀속, 닿지 않으면 '벡터 순위만'으로 따로 센다. 보고: 유형(T1 · T3 · 합산)별 적중 수, 분류별 '그 분류를 포함한 적중' 수 · 비율(합이 100%를 넘을 수 있음)과 '그 분류 하나로만' 수 · 비율, 법령(가중 끔) 수 · 비율, 최소 홉 거리 d*(0 · 1 · 2 · 닿지 않음)별 수. 출력 data/runs/score_test/graph_attribution.json(문항별 상세 포함). 귀속은 설명용 보조 정보이고 검정하지 않는다. (4) 이 기록 뒤 두 스크립트 · 테스트를 바꾸면 이 항목의 해시와 달라지므로, 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다.
```

## 기록 뒤 확인 · 실행
1. `amend` 출력의 `"id"`가 21이고 `new_hashes`에 4개 파일이 있다. 커밋(`eval/AMENDMENTS.md`) 뒤 `git status --porcelain`이 비어 있다.
2. 시스템 행:
   - `python scripts/system_row.py --answers data/runs/answer_4b_graph/test.jsonl --retrieval data/runs/graph/test.jsonl --out data/runs/system_graph/test.jsonl`
   - `python scripts/system_row.py --answers data/runs/answer_4b_graph/test_colloquial.jsonl --retrieval data/runs/graph/test_colloquial.jsonl --out data/runs/system_graph/test_colloquial.jsonl`
   - 옆 파일의 `tool_sha256`이 이 항목 값과 같고 `git_dirty` 0, `rebuild_check.mismatch` 0.
   - `python eval/score.py --evalset eval/evalset/v1-r1 --split test --m4-answers eval/evalset/v1-r1/m4_resolved_retrieval.json --judgments eval/label_audit_judgments.csv --retrieval system=data/runs/system_graph/test.jsonl --out data/runs/score_test/retrieval_system.json`
   - 구어체: 같은 명령에 `--colloquial --colloquial-judgments eval/colloquial_judgments.csv`, 입력 `test_colloquial.jsonl`, 출력 `retrieval_system_colloquial.json`.
3. 귀속: `python scripts/graph_attribution.py --run graph=data/runs/graph/test.jsonl --run hybrid=data/runs/hybrid/test.jsonl --out data/runs/score_test/graph_attribution.json`(Neo4j 켬). 결과 JSON의 `tool_sha256`이 이 항목 값과 같다. 법령 · 법령(가중 끔)이 0이 아니면 위 구조 설명과 어긋나므로 보고 전에 원인을 확인한다.
4. 결과를 week2-notes E-15 절에 더한다(최빈 조문 행과 함께). 귀속 표 옆에 "법령 0은 설정 구조에서 정해지는 값"을 적는다.
