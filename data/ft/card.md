# 어댑터 B 학습 데이터 카드 (바꿔 쓰기 경로)

이 파일은 `scripts/ft_filter.py card`가 `data/ft/d2_stats.json`에서 만든다. 건수 · 해시만 담고 문장은 담지 않는다.

## 원천 → 생성 → 필터 → 최종

- 원문(기본 문장): 1052 (`data/ft/base_paraphrase.jsonl`, sha256 94a2780bf33b)
- 교사 바꿔 쓰기 받은 문장: 5260 (원문당 최대 5, 짧은 응답 원문 0 · 0개 원문 0; 입력 `data\ft\paraphrase_attempts.jsonl` sha256 250445bee3a7)
- 필터 탈락 문장: 320 (코드별, 한 문장이 여러 코드에 걸릴 수 있음: form_ko_en 2, intent_direction 26, intent_return 9, intent_scope 1, length 1, same 279, slot_article_law 2)
- 코드 오타: 고른 899 · 넣음 899 · 자리 없음 0
- 평가 문항과 근접 중복 제거: 0 (원문 0 · 바꿔 쓰기 0, 원문이 빠지고 바꿔 쓰기만 남은 원문 0)
- no_query: 맞추기 전 594 (9.9%) → 뺀 바꿔 쓰기 0 → 594 (9.9%)
- **최종 5992** (train 5413 · val 579; 원문 1052 · 바꿔 쓰기 4940; 오타 든 문장 899) → `data/ft/train_final.jsonl` sha256 51c2f727be5f

## 교사 · 설정

- 교사: deepseek `deepseek-flash`, temperature 1.0, 원문당 5
- 지시문 `configs/prompts/ft_paraphrase.md` sha256 ebe39256c393 · 설정 `configs/ft/paraphrase.yaml` sha256 3d87572addc8 · config_sha 28ac0da3d652
- D2 도구 `scripts/ft_filter.py` sha256 d3febf26a42e(실행 시점)

## 검수

- 교사 시험 자연스러움 판정(사용자): 어색 3/50 (`eval/ft_trial_judgments.csv`)
- D2 표본 100(사용자): 슬롯 보존 X 0 · 뜻 달라짐 1 (`eval/ft_d2_sample_judgments.csv`, 뜻 달라짐은 보고만)

## 의도별

| 의도 | 원문 | 받은 바꿔 쓰기 | 남은 바꿔 쓰기 | intent_* 탈락률 | 최종 |
|---|---|---|---|---|---|
| admin_rules_based_on_article | 40 | 200 | 197 | 0.0% | 237 |
| age_limit_of_ingredient | 40 | 200 | 186 | 0.0% | 226 |
| annex_of_law | 32 | 160 | 148 | 0.0% | 180 |
| article_text | 40 | 200 | 190 | 0.0% | 230 |
| articles_by_title_keyword | 40 | 200 | 199 | 0.0% | 239 |
| articles_cited_by_article | 40 | 200 | 168 | 12.0% | 208 |
| cases_referencing_article | 40 | 200 | 198 | 0.0% | 238 |
| combination_components | 40 | 200 | 178 | 1.0% | 218 |
| dispositions_by_article_list | 40 | 200 | 184 | 0.0% | 224 |
| dispositions_count_by_industry | 40 | 200 | 195 | 0.0% | 235 |
| dur_rules_of_ingredient | 40 | 200 | 181 | 0.0% | 221 |
| ingredient_by_alias | 40 | 200 | 184 | 0.0% | 224 |
| law_decree_and_rule | 20 | 100 | 95 | 0.0% | 115 |
| m1_delegated_articles | 40 | 200 | 194 | 0.0% | 234 |
| m2_case_ref_delegated | 40 | 200 | 195 | 0.5% | 235 |
| m2_disposition_basis_delegated | 40 | 200 | 197 | 0.0% | 237 |
| no_query | 105 | 525 | 489 | 0.0% | 594 |
| paragraph_text | 40 | 200 | 186 | 0.0% | 226 |
| parent_act_article | 40 | 200 | 192 | 0.0% | 232 |
| pregnancy_grade_of_ingredient | 40 | 200 | 185 | 0.0% | 225 |
| t2_pair_contraindication | 113 | 565 | 530 | 0.0% | 643 |
| t6_delegated_count | 40 | 200 | 199 | 0.5% | 239 |
| t6_dispositions_by_article | 16 | 80 | 74 | 0.0% | 90 |
| t6_dispositions_by_industry_type | 6 | 30 | 29 | 3.3% | 35 |
| t6_pair_rules_by_ingredient | 40 | 200 | 167 | 3.5% | 207 |

## 근접 중복 비교 대상

- 평가 문항(dev · test · 거절 · 구어체 jsonl, 자기 슬롯으로 가림) 3839, 평가 틀 문자열 85
- 구어체 `eval/evalset/v1/colloquial/strings.json` 1280문장: v1-r1 구어체 jsonl 문장과 같은 집합이라 jsonl 쪽 슬롯으로 가린 문장을 썼다(jsonl에 없는 문장 0).

## 한계

- 코드 오타는 슬롯 밖 한글에만 넣었다(12-10 사용자 결정). PLAN C1 756행은 슬롯 오타도 허용하는 문장이라 이와 다르며, 법령명 · 성분명 같은 슬롯 오타에는 강해지지 않는다.
- 교사 요청 문구의 사소한 점 2가지(약칭 안내 줄의 조사, 영문 성분 원문에 한글명 미전달)는 고치려면 새 AMENDMENTS가 필요해 그대로 보냈다. 시험의 성분 표기 불일치는 0/30이었다.
- 자연스러움 판정에서 어색 3/50 가운데 2건이 위반 문구를 그대로 품은 처분 의도(m2_disposition_basis_delegated)였다(시트의 이 의도 2/2). 본 생성에서도 이 의도의 어색 비율이 높을 수 있다.
- 뜻이 달라지는 바꿔 쓰기는 슬롯 검사와 의도 표현 규칙이 막고, 표본 100은 놓친 비율을 잰다(문장을 빼지 않음).
- admin_rules_based_on_article은 잠긴 의도 정의가 '조문을 근거로 한 고시'인데 정답 Cypher는 종류를 거르지 않아 행정규칙 전체(고시 · 예규 · 훈령)를 돌려준다. 원문도 '고시' · '행정규칙'이 반반이라, '고시'로 물어도 예규 · 훈령까지 답하도록 학습된다(원문 단계의 문제라 D2에서 고치지 않음).
- D2 표본 판정 5건은 판정 뒤 정정했다(정정 전 슬롯 보존 X 2 · 뜻 달라짐 4). 약칭 2건은 그래프 등록 약칭, 뜻 3건은 원문과 같은 범위이거나 위 고시 · 행정규칙 건이다. 정정 이유는 docs/week3-notes.md 3-6절.
