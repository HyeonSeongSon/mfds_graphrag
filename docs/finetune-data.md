# 파인튜닝 데이터 설계 (어댑터 B: Text2Cypher) — 2주차 D4 저녁 잠금

이 문서는 첫 test 실행 전에 잠그고(PREREG 4-7 "2주차 D4 저녁"), 해시를 AMENDMENTS에 기록한다. 잠근 뒤 바꾸면 바꾼 이유와 새 해시를 AMENDMENTS에 먼저 적는다.
생성은 3주차 D1~D2에 한다. 이 문서는 **무엇을 어떻게 만들고 무엇을 뺄지**를 고정한다(생성 결과가 아니다). 어댑터 A는 4주 범위 밖이다.
설계의 출처는 `docs/PLAN.md` 5절과 `eval/PREREG.md` 4-2 · 4-3 · 4-4 · 4-6이며, 아래는 잠금 시점의 정의다.

## 1. 학습 의도와 뺄 것

- 학습 의도: `schema/intents.yaml`의 `use: train` 의도(템플릿은 3주차 D1에 만든다)와, held-out이 아닌 평가 의도 8개(`t2_pair_contraindication` · `m1_delegated_articles` · `m2_case_ref_delegated` · `m2_disposition_basis_delegated` · `t6_*` 4개)의 평가 템플릿.
- held-out 의도(학습 · 기준선 few-shot에서 모두 뺀다, 1주차 D4 잠금): `m3_pair_and_pregnancy` · `m3_pair_and_age` · `m4_citing_articles`.
  (현행 `intents.yaml`의 `heldout_intents`가 기준이다. 기준선 few-shot 8개는 held-out이 아닌 평가 의도 8개마다 하나다.)
- held-out 법: 의료기기법 계열(`Law.name`이 '의료기기법'으로 시작)의 노드는 학습 슬롯으로 쓰지 않는다.

## 2. 학습 슬롯 풀 정의

슬롯 값은 그래프에서 층화 추출한다. 풀에서 **뺀다**:

1. 평가셋 `eval/evalset/v1-r1`의 모든 슬롯(dev · test · 구어체 · 거절 문항). dev 슬롯이 학습 · 예시에 들어가면 dev 정확도가 부풀려지므로 dev도 뺀다.
2. `eval/exclusion_ids.json`의 `slots` · `case` · `disposition` · `drug_disposition` 항목(dev · test 원천의 묶음 전체, 근접 중복, 같은 업소 이웃, T2 · T4 · T6 슬롯 조합, 거절 세트에 쓴 타 부처 법령명 · 없는 조문 번호).
3. held-out 법(의료기기법 계열)의 노드.
4. 정답 Cypher 템플릿 결과가 비었거나 200행을 넘는 슬롯(정답이 비지 않는 슬롯 위주, T2형 음성은 일부만).

기준선 few-shot의 슬롯 선택 코드는 `scripts/fewshot_pool.py pool`(시드 20261202)이며 학습 슬롯 풀 정의의 1 · 2 · 3 · 4를 그대로 구현한다. 제외 값 1,633개, 의도마다 하나씩 8개를 골랐다(2026-12-03 점검 재실행에서 같은 결과).

## 3. 데이터 구성

1. 학습용 의도마다 Cypher 템플릿을 만든다. 평가용 의도는 잠긴 정답 템플릿(`schema/eval_cypher/`)을 그대로 쓴다.
2. 위 슬롯 풀에서 슬롯 값을 층화 추출한다.
3. 의도마다 기본 문장 2~3개를 직접 쓴다. **평가 문항 문장과는 따로 작성한다**(평가 틀 `schema/eval_questions/`의 문장을 베끼지 않는다). 바꿔 쓰기 5~10개(소비자 말투 · 약칭 · 오타)를 추가한다.
4. 정답 Cypher는 템플릿이라 구조상 정답이다. 실행은 스키마 유효성 확인용이다. 바꿔 쓴 질문의 뜻이 달라지는 위험은 슬롯 보존 검사와 사용자 표본 100 검수로 막는다.
5. **`NO_QUERY`는 범위 밖 질문(식약처 소관 밖 주제)에만 학습한다.** 타 부처 법령 · 없는 조문 질문은 일반 쿼리를 짜게 하고(결과가 비면 정상) `NO_QUERY`로 가르치지 않는다(PREREG 4-3 거절 세트 채점과 같은 기준). 학습용 범위 밖 틀은 `schema/eval_questions/`의 거절 틀과 따로 작성하고, 거절 세트에 쓴 주제 · 타 부처 법령명 · 없는 조문 번호(제외 목록)는 쓰지 않는다.
6. 학습 내부 검증 split은 이 데이터에서 따로 뗀다.

- 규모: 약 5천 건. 데이터 카드에 원천 → 생성 → 필터별 탈락 → 최종 건수, 교사 모델 · 버전, 프롬프트 해시, 검수 결과를 적는다.

## 4. 근접 중복 제거(누수 방지, PREREG 4-4)

- 방법: 슬롯을 `<S>`로 가린 뒤 문자 5-gram Jaccard 0.8 이상이면 학습 문장을 버린다.
- 비교 대상: dev · test 평가 문항 문자열, 구어체 문장 전부(`eval/evalset/v1/colloquial/strings.json`(v1-r1의 colloquial/은 dev · test jsonl만 있다), 같은 방식), 거절 세트 문항, 평가 틀 `schema/eval_questions/`.
- 평가 문항 문자열이 든 파일은 저장소에 올리지 않고 해시만 AMENDMENTS에 둔다(`exclusion_ids.json` · v1-r1 jsonl과 같은 이유).

## 5. 교사 모델과 전환 기준(3주차 D1에 시험 생성, 기준은 지금 고정)

- 교사 모델: 약관 확인 결과로 정한다. 금지면 오픈 가중치 모델이나 템플릿만 쓰고 그 차이를 한계로 기록한다. 11-10 권고는 약관이 출력물로 다른 모델 학습을 명시적으로 허용하는 DeepSeek Flash다(`docs/api-cost.md` 6절). 교사는 평가 · 바꿔 쓰기와 **모두 다른 벤더**여야 한다(Google · Qwen 계열 불가, PREREG 4-2-1).
- 교사 시험 생성(3주차 D1, 12-07, PLAN 37차 하루 연기 반영): 의도마다 고르게 약 50건을 만든 뒤 아래 중 하나라도 넘으면 그 교사를 쓰지 않고 **템플릿만**(기본 문장 + 코드 오타) 쓴다. 전환하면 데이터 카드와 덱 한계에 적는다.
  - 슬롯 보존 자동 검사 탈락 20% 초과
  - (사용자) 자연스러움 판정에서 "어색한 한국어" 20% 초과(50건 중 11건 이상, 약 15분)
  - 다양성: 같은 원문에서 나온 바꿔 쓰기끼리 근접 중복(슬롯 가림 뒤 5-gram Jaccard 0.8 이상) 30% 초과

## 6. 기준선 few-shot 점검 결과(2026-12-03, 동결 전)

기준선 프롬프트(`configs/prompts/text2cypher.md`, 해시는 AMENDMENTS 16)의 few-shot 8개는 `configs/prompts/fewshot_examples.yaml`이며 `text2cypher_head.md`와 `scripts/fewshot_pool.py render`로 만든다(렌더 결과가 저장소 파일과 같음을 확인).

- `fewshot_pool.py verify`: 8개 모두 ok(예시 Cypher의 `cypher_exec.extract` 결과가 정답 템플릿 결과와 같고 비어 있지 않음; 정답 크기 1 · 1 · 1 · 8 · 2,256 · 2 · 2 · 5).
- `fewshot_pool.py check-overlap`(문자 3-gram, 임계 0.5): 8개 모두 통과, 최대 겹침 0.12~0.29(`t6_delegated_count` 0.29가 가장 큼).
- 이 점검은 예시 문장이 평가 문장을 베끼지 않았음을 보이는 것이고, 학습 데이터 근접 중복 기준(위 4절 5-gram Jaccard 0.8)과는 다른 느슨한 사전 점검이다.

## 7. 한계

- 슬롯 풀 정의는 dev를 뺀다(dev 정확도 보호). test 일반화 주장이 아니라 누수 방지 규칙이다.
- 교사 모델이 정해지기 전이라 생성 비용 · 다양성은 3주차 D1 시험 생성 뒤에 확정된다.
