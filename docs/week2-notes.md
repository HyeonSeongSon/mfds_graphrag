# 2주차 메모 (D3 12-02 ~ D5 12-04, 하루 연기 일정)

결과를 보기 전에 정하는 기준은 이 문서에 먼저 적고 커밋한 뒤 실행한다. 결과 수치는 그대로 적고 해석은 D4에 한다.

## 정규화 켤지 말지 기준 (12-02, 결과 보기 전)
PREREG 4-2-1이 구어체 주장 행 입력을 dev로 정하라고 하므로 위치 비교와 같은 수준의 사전 기준을 둔다.
순서: 이 기준을 적고 확정 · 커밋 → 켬 행 실행 → 기준대로 결정 → (켬이면) 위치 비교.

**타임라인(사실 그대로, `git show de96104:docs/week2-notes.md`로 확인 가능):**
- 13:53:54 커밋 `de96104`: 기준 초안. 이미 들어 있던 것: 최소 차이 4문항(4/70 = 5.7%p), 기본값 끔, **T5 보류 조건(4문항, 20%p)**, **검색 hit@5 보류 조건(5.7%p 이상 하락)**,
  위치 규칙 1 · 2(건수 차이 2건 이상일 때만).
- 13:56경: 끔 기준 행 실행(결과 17.1%, T5 12/20). 초안 커밋 뒤, 보강 커밋 전이다.
- 14:19:52 커밋 `719a237`: 기준 보강. 새로 생긴 것은 다음뿐이다: ① **위치 규칙 1의 T5 가드(4건) — 초안에 없던 유일한 새 수치 임계값**, ② "건수 차이 2건 미만이면 동점" 문구 명확화,
  ③ hit@5 보류 조건의 범위 고정(`vector` · 합산 · n. 5.7%p의 환산 건수 8은 초안의 5.7%p를 옮긴 것), ④ n 기입, 해시 칸, 확정 줄. 보강분은 검토 지적에서 나왔다.
- 켤지 말지 절의 수치(4문항 / 5.7%p / T5 4문항)는 초안 그대로다. 위치 규칙 1의 T5 가드는 최소 `answer`의 `none` 결과(오거절 9건, T5 10/20)가 있는 상태에서 정했지만
  앞/뒤 비교 결과는 아직 없었으므로 결정에는 영향이 없다.

- **확정 상태: 확정. 사용자 확정: 2026-12-02 15:10 KST (두 절 모두). 이 줄을 추가한 커밋이 확정 커밋이다. 이후 기준을 고치지 않는다.**
  이 줄은 아래 두 절(켤지 말지 · 위치 비교) 모두를 덮는다. 시각은 사용자가 확정을 말한 메시지를 받은 시각(시스템 시계)이며, 기존 커밋 시각(`2609df1`)과 무관하다.
  확정 커밋 해시는 문서에 적지 않고 `git log`로 확인한다. 기준을 바꿔야 하면 이 줄 뒤에 정정 절을 추가하고 AMENDMENTS에 남긴다(본문을 고쳐 쓰지 않는다).
- **순서 확인:** 켬 행 옆 파일(`.meta.json`)의 `git_commit`이 확정 커밋의 자손이어야 한다(`git merge-base --is-ancestor <확정 커밋> <meta의 git_commit>`).
  켬 행 meta의 `prompt_sha256` · `model_file_sha256`은 끔 기준 행의 값과 같아야 한다. 끔 기준 행(`data/runs/t2c_4b/dev_colloquial_off.meta.json`)의 값:
  `git_commit` de961047a502 · `git_dirty` 0 · `prompt_sha256`(`configs/prompts/text2cypher.md`) 3c7c634bb030 · `model_file_sha256` 6c80e5d6c692.
  다르면(예: 12-03 오전 프롬프트 확정으로 `text2cypher.md`가 바뀌면) 끔 행을 다시 돌려 새 기준 행으로 쓴다.
  **코드 · 프롬프트 파일 동일성:** meta에는 코드 해시가 없고 `prompt_sha256`은 `text2cypher.md`만 덮으므로 다음도 확인한다:
  `git diff <끔 행 git_commit> <켬 행 git_commit> -- eval/run.py eval/score.py eval/score_cypher.py eval/cypher_exec.py eval/stats.py configs/prompts/text2cypher.md configs/prompts/text2cypher_head.md configs/prompts/fewshot_examples.yaml`가 비어 있어야 한다
  (`text2cypher_head.md` · `fewshot_examples.yaml`은 `de96104`에 `text2cypher.md`와 함께 들어간 파일이다. `run.py`는 12-03 오전까지 결함 수정이 가능하므로 바뀔 수 있다).
  비어 있지 않으면 끔 행을 다시 돌린다. 켬 행 meta의 `git_dirty`가 0이 아니면 위 파일들이 작업 트리에서도 커밋과 같은지 `git diff -- <같은 파일들>`로 같이 본다.
- 지표: 구어체 dev Text2Cypher 실행 90문항(T2 30 + T4 30 + T6 10 + T5 20, 실행 레코드 수로 확인) 중 T5를 뺀 70문항(T2 · T4 · T6)의 실행 정확도
  (`score_cypher.py`), 켬 행 vs 끔 기준 행(같은 프롬프트 · 같은 모델). T5 20문항은 `score_refusal`의 거절 정확도로 따로 채점되어 70문항 정확도에 들어가지 않는다.
- 노이즈: 이 문항 수의 95% 신뢰구간 반폭 ±5.2%p(PREREG 58행의 dev Text2Cypher 70문항 값, 양자화 간 비교용이라 거친 기준) = 약 3.6문항.
- 최소 차이: 켬이 끔보다 4문항 이상(4/70 = 5.7%p) 높을 때만 켠다. 그보다 작으면 노이즈로 보고 켜지 않는다.
  느슨한 선별이다(PREREG도 dev는 "느슨하게 거르는" 용도). ±5.2%p는 불일치율 5% 가정이라 정규화로 입력이 바뀌면 실제 신뢰구간은 더 넓고,
  4문항 이상이 노이즈를 넘었다는 증거는 아니다. 결정 기록에 "켬만 맞은 문항 수 · 끔만 맞은 문항 수"(`score_cypher.py --compare 켬:끔`의 불일치 쌍)를 함께 적는다.
- 동점 · 미달 기본값: 끔.
- T5 보류 조건: 켬의 T5 거절 정확도가 끔보다 4문항(n=20 기준 20%p) 이상 떨어지면 70문항 결과와 상관없이 결정을 보류하고 사용자에게 올린다.
- 검색 hit@5 보류 조건(범위 고정): 방식은 `vector`(이 시점에 확실히 있는 방식), 대상은 구어체 dev 검색 문항 전체 합산(실행 레코드 140: T1 30 · T2 양성 22 ·
  T3 30 · T4 30 · T7 28. T4-M4 dev 6문항은 정답 미확정이라 채점에서 빠지므로 채점 분모는 `score.py` 출력의 n(약 134)이다), 켬 − 끔 hit@5가 score 출력의 채점 n 기준 −5.7%p(약 8문항) 이하이면, 그리고 위 Text2Cypher에서 켬이 4문항 이상 높을 때, 결정을 보류하고 사용자에게 올린다.
  유형별로는 읽지 않는다(유형당 약 30문항이라 2건 차이가 5.7%p를 넘어 늘 보류가 걸림). 유형별 hit@5는 참고로 적는다. 결정에는 쓰지 않는다.
- **켬 행 시도 횟수(결정: 횟수 제한 없음 + 모든 시도 기록):** 첫 켬 정확도를 본 뒤 `normalize.md`를 고치면 **새 켬 행으로 기록**한다.
  결정 기록에 시도 횟수와 각 행의 `normalize.md` 해시 · 정확도(T2 · T4 · T6 70문항, T5)를 모두 적고 "N번째 시도"임을 밝힌다(+4문항이 나올 때까지 시도해서 고른 것은 선택 편향이므로).
  **결정에 쓰는 행은 12-03 저녁에 동결할 `normalize.md`와 해시가 같은 행이다**(켬으로 평가한 프롬프트와 동결 프롬프트가 어긋나지 않게).
  각 켬 행을 돌리는 동안에는 `normalize.md` · 정규화 모델 · 온도를 고치지 않는다.
- **시작 시점 해시는 손으로 적지 않는다:** 켬 dev config에 `hash_files: [configs/prompts/normalize.md, mfds/pipeline/normalize.py]`를 넣어 실행 옆 파일 `meta.json`의
  `hash_files`(`file:<경로>` 해시)와 `meta.config`(config 사본)의 `normalizer_model`(정규화 모델 파일 해시) · 정규화 온도 · `max_tokens`를 결정 기록에 옮겨 적는다
  (meta의 `model_file_sha256`은 Cypher 모델 파일(4B)의 해시이고 온도는 meta에 별도 키가 없다. Cypher 호출 온도는 `chat()`에 0으로 고정돼 있고, 정규화 온도는 `normalizer_*` config 키다. Cypher 쪽 `model_file_sha256`은 위 "순서 확인"의 끔 행과 같은지 보는 용도다). 결정 기록에 meta의 `git_dirty` 값도 같이 적는다
  (켬 dev 실행 때 `normalize.py`가 커밋 전일 수 있어 `git_commit`만으로는 코드가 커밋과 같다고 할 수 없다. 위 파일 해시가 그 간극을 메운다).

## 정규화 위치(경로 분류 앞 · 뒤) 비교 기준 (켬으로 정한 경우에만, 결과 보기 전)
(위 확정 줄이 이 절도 덮는다. 위치 규칙도 14:19 보강 때 바뀌었다: T5 가드와 2건 미만 동점 문구 추가. 이 비교의 실행 옆 파일 `git_commit`도 확정 커밋의 자손이어야 한다.)
두 위치의 차이는 경로 분류가 보는 문장뿐이고 검색 입력은 둘 다 정규화 문장이라 `cite_hit`은 같을 수 있다. 그래서 경로 분류의 오류를 직접 잰다.

1. `false_refusal`(비거절 문항을 거절한 건수, 구어체 dev 비거절 유형별 `k`를 합산)이 낮은 쪽. **건수 차이가 2건 미만이면 동점으로 보고 규칙 2로 간다.**
   규칙 1의 승자가 T5 `refuse_ok`에서 4건(20%p) 이상 뒤지면 결정을 보류하고 사용자에게 올린다(규칙 1이 T5 손해를 가리지 않게).
2. 규칙 1이 동점이면 구어체 거절 행(T5)의 `refuse_ok`가 높은 쪽. **건수 차이가 2건 미만이면 동점으로 보고 규칙 3으로 간다.**
3. 그래도 같으면 `before_route`.

- 결정 전에 적는 n(실행 레코드 수로 확인할 것): 구어체 dev 답변 문항 178 = 비거절 158(T1 30 · T2 30 · T3 30 · T4 30 · T6 10 · T7 28) + 거절(T5) 20 — 12-02 `select()`로 센 값.
- 비거절 158 중 오거절은 한 자릿수일 가능성이 커서 규칙 1 · 2가 대부분 동점이 되고 결과는 규칙 3(`before_route`)으로 떨어질 수 있다. 설계상 문제는 아니다.
- 비교하는 동안 `route.md` 프롬프트와 `route.py`를 고치지 않는다. 시작 시점 해시는 손으로 적지 않고, 비교용 answer config에 `hash_files: [configs/prompts/route.md, mfds/pipeline/route.py]`를 넣어 meta의 `hash_files` · `git_dirty` 값을 결정 기록에 옮겨 적는다. `cite_hit`은 참고만 한다.
- 최소 `answer`는 `vector` 기본 검색, `route == refuse`이면 인용을 비운다.

## 12-02 실측 (결과 값, 해석은 D4)
- 4B Q4 few-shot(`configs/run/t2c_4b.yaml`, 프롬프트 약 2,270 토큰), dev: 본 70문항 54.3%(T2 66.7% · T4-M1 62.5% · T4-M2 75% · T4-M3 0 · T4-M4 0 · T6 70%),
  거절 20문항 60%. 문항당 중앙값 1.9초(접두 캐시 적용). `<think>` 누출 0. 서버 `n_ctx_slot` 8192.
- 구어체 dev Text2Cypher 90문항, 정규화 끔(기준 행, `data/runs/t2c_4b/dev_colloquial_off.jsonl`): T2 · T4 · T6 70문항 17.1%(12/70),
  T5 거절 60%(12/20).
- 8B Q4 `-ngl 24`(GPU 약 4.7GB), dev 6문항: 문항당 12.2~25.6초(T2, 출력 약 130 토큰, 약 10 tok/s), 프롬프트 접두 캐시가 먹어 새 프롬프트 토큰은 30~40개.
  PLAN의 8B Cypher 15초 가정과 맞다(출력이 긴 문항은 더 걸림).

## 12-02 검색 dev (vector · graph · hybrid · 최빈 조문, hit@5, `score.py`, 구어체 아님)
설정: 벡터 k=20 행(별표 청크는 별표 uid로 합침) → 조문 단위, 그래프 시작 노드(법령 · 조문 · 성분 · 벡터 상위 10) 2홉, hybrid RRF k=60(조문 단위 결합).
실행 레코드: main 147 · 구어체 140, 상태 오류 0. T4-M4 dev는 정답 미확정(`m4_resolved_retrieval.json`은 test 30문항만).

| 유형 (n) | vector | graph | hybrid | 최빈 조문 |
|---|---|---|---|---|
| T1 (30) | 0.100 | 0.333 | 0.300 | 0.200 |
| T2 양성 (22) | 1.000 | 1.000 | 1.000 | 0.000 |
| T3 (29) | 0.276 | 0.552 | 0.448 | 0.138 |
| T4-M1 (8) | 0.250 | 0.625 | 0.250 | 해당 없음 |
| T4-M2 (8) | 0.000 | 0.500 | 0.000 | 해당 없음 |
| T4-M3 (8) | 1.000 | 1.000 | 1.000 | 해당 없음 |
| T7 (28) | 0.357 | 0.536 | 0.357 | 0.286 |

- 단위 5개 미만 문항 수(main 147 / 구어체 140): vector 7 / 1, graph 2 / 3, hybrid 1 / 0. 문항당 중앙 시간: vector 0.19초 · graph 0.02초 · hybrid 0.02초(질의 벡터 캐시 적중 뒤).
- 자기 자신 점검: 색인 안 조문 · 항 · 별표 텍스트(앞 500자) 20개를 질의로 넣으면 조문 단위 1위가 20/20. `check_leak.py --vector ... --graph --evalset eval/evalset/v1-r1` 제외 uid 0.
- hybrid(RRF)가 graph보다 낮은 유형이 있다(T4-M1 · M2). 노드 단위 결합과 비교는 D4에 한다.

## 12-02 최소 answer(경로 분류 + vector 상위 5 인용), 구어체 dev 178문항, `normalize_position: none`
- 경로 분류(4B, JSON 스키마 출력 정상 · 형식 오류 0): search 113 · cypher 46 · refuse 19. 경로 분류 1회 약 0.25초(프롬프트 약 420 토큰).
- `false_refusal` k 합산: 비거절 158 중 9(T1 4 · T2 1 · T4-M2 1 · T7 3, 나머지 0). T5 `refuse_ok` 10/20.
- 위치 비교(`before_route` vs `after_route`)는 정규화(`normalize.py`) 구현과 켤지 결정 뒤에 한다(12-03).

## 12-02 그래프 검색 dev 오답 원인 분석 (변경 전, 코드 · 설정 그대로, `scripts/diag_graph.py`)
정답 조문 단위가 어디에 있는지로 가른 건수(main dev, 정답 확정 문항). hit = 앞 5 안.

| 유형 (n) | hit | 6~20위 | 2홉 안인데 20위 밖 | 3홉에야 닿음 | 4홉 | 닿지 않음 | 법령 · 조문 · 성분 시작 노드가 있는 문항 |
|---|---|---|---|---|---|---|---|
| T1 (30) | 10 | 5 | 1 | 12 | 0 | 2 | 6 |
| T3 (30) | 16 | 4 | 5 | 4 | 0 | 1 | 23 |
| T7 (29) | 15 | 4 | 4 | 3 | 1 | 2 | 9 |
| T4-M1 (8) | 5 | 3 | 0 | 0 | 0 | 0 | 8 |
| T4-M2 (8) | 4 | 0 | 0 | 1 | 1 | 2 | 0 |

- 읽는 법(해석은 D4): ① T1 · T7은 법령 · 조문이 질문에 없어 벡터 상위 10(대부분 Disposition)만 시작 노드다. 오답의 대부분이 3홉에야 닿는다(홉 수 · 시작 노드 문제).
  ② T3 · M1 · T7의 일부는 닿는데 순위 밖이다(점수 · 가중치 문제: 벡터 시작 노드 가중치가 코사인이라 서로 거의 같음).
  ③ M2(판례 질문)는 법령 · 조문 · 성분 시작 노드가 0개다. 판례 번호(법원 + 사건번호)를 시작 노드로 찾지 않아서다(`text2cypher_lookup`의 Case 속성).
  ④ 어느 방법으로도 닿지 않는 문항은 T1 2 · T3 1 · T7 2 · M2 2.
- 손볼 수 있는 값 후보(사전 기준 없이 고르지 않음): 판례 · 처분 조회 시작 노드, 홉 수(3)와 거리 감쇠, 벡터 시작 노드 가중치(순위 기반), 허브 조문 감점. 다음 단계에서 기준을 먼저 적고 시도한다.

## 정규화 켤지 말지 결정 (켬 행 1번째 시도, 확정 기준대로)
**결정: 켠다.** 켬 − 끔 = +17문항(+24.3%p) ≥ 4문항이고 두 보류 조건 모두 해당 없음. 켬 행은 이번이 **1번째 시도**(`normalize.md`를 고친 적 없음, 아래 해시가 동결할 값).

- 실행 조건: 켬 행 `data/runs/t2c_4b/dev_colloquial_on1.jsonl`(`configs/run/t2c_4b_norm.yaml`). meta `git_commit` 3b1f414 · `git_dirty` 0 · 확정 커밋 `1e3577c`의 자손.
  `prompt_sha256` 3c7c634bb030 · `model_file_sha256` 6c80e5d6c692(끔 기준 행과 같음). 끔 행 `git_commit` de961047a502에서 켬 행까지 코드 · 프롬프트 파일 `git diff`(`eval/run.py` · `score.py` · `score_cypher.py` ·
  `cypher_exec.py` · `stats.py` · `text2cypher.md` · `text2cypher_head.md` · `fewshot_examples.yaml`) 비어 있음 → 끔 기준 행을 그대로 쓴다.
- 시작 시점 해시(meta `hash_files`): `normalize.md` c62810928c3c · `normalize.py` 55efa1f1ae0d · `ingredient_ko.tsv` 2dfcf688ffd6. `normalizer_model` 6c80e5d6c692(4B Q4) · 온도 0 · `max_tokens` 512.
- 정확도(T2 · T4 · T6 70문항, `score_cypher.py --compare on:off`): 끔 17.1%(12/70) → 켬 41.4%(29/70), 차이 +24.3%p [+12.9, +35.7] (p=0.0005, 짝 검정).
  **켬만 맞은 문항 20 · 끔만 맞은 문항 3.** 유형별(켬 − 끔): T2 0.0% → 60.0%(켬만 18 · 끔만 0), T4-M1 25.0% → 25.0%(0 · 0), T4-M2 62.5% → 50.0%(0 · 1), T4-M3 0 → 0,
  T4-M4 0 → 0, T6 50.0% → 50.0%(2 · 2). 개선은 거의 T2(성분 한글명)에서 나왔다. **LLM 바꿔 쓰기와 사전 힌트를 따로 떼어 본 비교(절제 실험)는 하지 않았다.** 어느 쪽 효과인지는 말하지 않는다.
- T5 보류 조건: 거절 정확도 켬 12/20 · 끔 12/20, 차이 0건(4건 이상 하락 아님) → 해당 없음.
- hit@5 보류 조건(`vector`, 구어체 dev 합산, 채점 n 133): 끔 54/133 → 켬 51/133, 차이 −3건(−2.3%p), −5.7%p(약 8건)보다 작게 하락 → 해당 없음(Text2Cypher +4 이상 조건과 무관하게 이미 미충족).
  유형별(참고): T1 4 → 3, T2 22 → 22, T3 6 → 5, T4-M1 2 → 2, T4-M2 0 → 0, T4-M3 8 → 8, T7 12 → 11.
- 폴백(정규화 응답 형식 오류로 원문 사용): Text2Cypher 90문항 0건, 검색 140문항 2건(1.4%, `dev:t3:022:c` · `dev:t7:018:c`, 둘 다 `max_tokens`에 걸려 잘림), 답변 178문항 2건(1.1%, 같은 두 문항). 5% 관문 통과.
  정규화 서버 오류 0. 자동 점검(178문항): 법령명 · 조문 번호 · 사건번호 누락 0, 질문형 종결 163/176, T1 · T3 · T7 긴 문항 13건에서 날짜 · 금액 등 숫자가 요약되며 빠짐.
- 눈으로 본 결함(유형당 2개 20개 표본): T4-M3 한 건 나이대 조건 누락, T4-M4 두 건 "내용이 들어가 있는/언급하는" → "관련된"으로 약화, T1 한 건 원문에 없는 주체 추가, T7 한 건 문구 추가,
  T4-M1 한 건 "시행령" → "대통령령". 이 결과를 보고 `normalize.md`를 고치지 않았다(첫 시도 그대로 결정).
- 다음: 위치 비교(경로 분류 앞 · 뒤)를 `answer_4b_before.yaml` · `answer_4b_after.yaml`로 한다. 정규화를 켰으므로 `normalize_position`은 `before_route` 또는 `after_route`가 된다.

## 정규화 위치 결정 (확정 기준 규칙 1 · 2 · 3 그대로)
**결정: `before_route`**(경로 분류도 정규화 문장을 본다). `configs/pipeline.yaml`의 `normalize_position`을 `before_route`로 바꿨다.

- n(실행 레코드로 확인): 구어체 dev 답변 178 = 비거절 158 + 거절(T5) 20. 채점(`score.py`)의 `false_refusal` 분모는 151이다(비거절 158에서 정답 미확정 T4-M4 6 등 7건이 빠짐. 빠진 7건의 내역은 확인하지 않았고, 기록 전체 158로 센 오거절도 4 대 9로 같다).
- 실행: `configs/run/answer_4b_before.yaml` · `answer_4b_after.yaml`(최소 `answer`: 경로 분류 + `vector` 상위 5 인용, `route == refuse`이면 인용 비움), 정규화 캐시 적중. 두 행 모두 meta `git_commit` 955955e · `git_dirty` 0 ·
  상태 `ok` 178 · 재시도 0. 시작 시점 해시(meta `hash_files`): `route.md` 6271dca5adda · `route.py` 69006e468b77(두 행 같음, 비교 중 고치지 않음), `normalize.md` c62810928c3c · `normalize.py` 55efa1f1ae0d · `ingredient_ko.tsv` 2dfcf688ffd6.
- 규칙 1 `false_refusal`(비거절을 거절한 건수, 유형별 `k` 합산 · 채점 분모 151): `before_route` 4건(T1 1 · T3 2 · T4-M3 1) · `after_route` 9건(T1 4 · T2 1 · T4-M2 1 · T7 3).
  기록 전체(비거절 158)로 세도 4 대 9. 차이 5건 ≥ 2건 → **낮은 쪽 `before_route`**.
  T5 가드: 규칙 1의 승자 `before_route`의 T5 `refuse_ok` 9/20, `after_route` 10/20 → 1건 뒤짐(4건 미만) → 보류 아님.
- 규칙 2 · 3은 쓰지 않았다(규칙 1에서 결정). 참고 `cite_hit`(결정에 쓰지 않음): T1 0.067 대 0.100 · T2 1.000 대 0.955 · T3 0.138 대 0.172 · T4-M3 0.875 대 1.000, 나머지 같음.
- 해석 주의: 두 위치의 `false_refusal` 차이는 5건(151 중 약 3%p)으로 작고 dev 한 번의 결과다. 정규화 문장이 경로 분류기(4B)에 더 안정적인 입력이라는 것까지 보인 것은 아니다.
  T5 거절은 두 위치 모두 절반(9~10/20)이라 경로 분류의 범위 밖 판별 자체가 약하다(이 결정과 별개의 한계).
- D5 오전 동결 체크리스트 한 줄: "`configs/pipeline.yaml`의 `normalize_position`이 `before_route`(이 기록)와 같은가".

## 그래프 검색 개선 · 기본 검색 방식 결정 기준 (D4, 결과 보기 전에 적는다)
**순서:** 이 기준을 적고 커밋 → 시도 실행 → 기준대로 채택 → 기본 검색 방식 결정. 시도를 돌린 뒤에는 이 절을 고치지 않는다(바꿔야 하면 정정 절을 뒤에 추가).

**기준선(D0, 변경 전 코드 · 설정, 같은 코드로 다시 돌린 행 `data/runs/d0/`, 구어체는 정규화 켬 `*_norm.yaml`).** 유형별 hit@5 건수 k/n(`score.py`, 채점 n):

| 행 | T1 | T2 | T3 | T4-M1 | T4-M2 | T4-M3 | T7 | 합산 |
|---|---|---|---|---|---|---|---|---|
| main vector | 3/30 | 22/22 | 8/29 | 2/8 | 0/8 | 8/8 | 10/28 | 53/133 |
| main graph | 10/30 | 22/22 | 16/29 | 5/8 | 4/8 | 8/8 | 15/28 | **80/133** |
| main hybrid | 9/30 | 22/22 | 13/29 | 2/8 | 0/8 | 8/8 | 10/28 | 64/133 |
| 구어체(켬) vector | 3/30 | 22/22 | 5/29 | 2/8 | 0/8 | 8/8 | 11/28 | 51/133 |
| 구어체(켬) graph | 5/30 | 22/22 | 12/29 | 5/8 | 3/8 | 8/8 | 14/28 | **69/133** |
| 구어체(켬) hybrid | 6/30 | 22/22 | 7/29 | 3/8 | 0/8 | 8/8 | 13/28 | 59/133 |

**시도(최대 3회, 각 시도는 기준선에 대한 독립 변경 한 가지, 값은 지금 정해 두고 돌려 보며 바꾸지 않는다, 누적 · 조합하지 않는다):**
1. `graph.hops: 3`(설정만). 근거: 오답 원인 분석에서 T1 12 · T3 4 · T7 3건이 3홉에야 닿는다.
2. 허브 조문 감점: 근거 노드의 최종 점수 = 점수 ÷ max(1, 차수)^`hub_exponent`, `hub_exponent: 0.5`. **차수 = 구조 엣지(`HAS_ARTICLE` · `HAS_PARAGRAPH` · `HAS_ITEM` · `HAS_ANNEX`)를 뺀, 이웃 노드의 중복 제거 개수**(같은 이웃이 다른 엣지 유형으로 이어져도 1로 센다; 구법 엣지는 그래프 적재 때 이미 빠져 있다). **감점은 확장으로 도달한 기여(거리 ≥ 1)에만 적용하고, 시작 노드 자신의 거리 0 기여는 제외한다**(질문에 적힌 조문 · 벡터 시작 노드로 잡힌 조문이 허브라는 이유로 이웃 조문보다 아래로 내려가지 않게 하고, 허브가 겹쳐 올라오는 문제만 겨냥한다). 구조 엣지를 빼는 이유는 감점 대상이 "항이 많은 긴 조문"이 아니라 인용 · 근거 · 위임 엣지(`BASED_ON` · `BASED_ON_LAW` · `DELEGATES_TO` · `CITES_CASE` 등)가 몰리는 허브이기 때문이다. 근거: 오답 원인 분석 ②(닿는데 순위 밖: T1 5 · T3 4+5 · T7 4+4 · M1 3건이 6위 이하 또는 2홉 안인데 20위 밖)는 여러 시작 노드가 겹치는 허브 조문이 위로 올라오는 점수 문제일 수 있다.
3. 벡터 시작 노드 가중치 순위 감쇠: 가중치 = 코사인 × `vector_rank_decay`^순위(순위 0부터), `vector_rank_decay: 0.8`. 근거: 벡터 시작 노드 가중치가 서로 거의 같아 점수 구분이 약하다.
**Case 시작 노드(M2)는 시도하지 않는다.** 이 기준을 적다 발견한 설계 결함이다(결과 보기 전, 커밋 전에 고침): dev T4-M2 8문항 중 사건번호가 질문에 있는 것은 4문항(`m2_case_ref_delegated`)뿐이고 나머지 4문항(`m2_disposition_basis_delegated`)은 처분 문구만 있다. 사건번호 모양은 T1 · T3 · T7 질문에 없어 효과가 M2에 한정되므로 M2가 기준선 4/8에서 최대 8/8이 되어도 main 합산은 84로 채택 조건 (a)의 85에 닿을 수 없다. M2 표적 수정은 별도 기준이 필요하므로 D5 이후 과제로 둔다(아래).
허브 조문 감점 외 다른 변경(확장 엣지 제한 등)도 시도 상한 3회 때문에 하지 않는다.

**채택 조건(모두 만족):**
(a) main dev 합산이 기준선 80/133보다 **+5건 이상**(즉 85 이상).
(b) 구어체(켬) dev 합산이 기준선 69/133에서 **2건 이상 나빠지지 않음**(68 이상).
(c) **어느 유형이든 기준선보다 3건 이상 나빠지면 자동 채택하지 않고 사용자에게 올린다**(main · 구어체 모두 본다). 유형별 증감은 판정이 아니라 보고이고 이 (c)는 이상 신호다
(T4-M1 · M2 · M3는 n=8이라 2건이 25%라서 2건 규칙은 쓰지 않는다).
조건을 만족한 시도 중 main 합산이 가장 높은 것을 채택한다(동률은 구어체 합산, 그래도 같으면 번호가 앞선 시도). 만족한 시도가 없으면 현재 설정 유지. 시간 상한 2시간에 닿으면 그때까지의 결과로 같은 규칙을 적용한다.
이 수치는 dev에서 본 것이며 test에 일반화된다는 주장이 아니다(한계로 적는다). 이유 둘: ① 세 시도 중 조건을 만족한 최고값을 고르므로 dev에서 낙관적으로 나온다 ② 구어체 문항은 main 문항의 말투 변형이라 (a)와 (b)는 서로 다른 문항이 아니라 같은 문항을 두 번 본 값이다(구어체 조건 (b)는 말투가 바뀌어도 나빠지지 않는지 보는 가드이고 일반화 증거가 아니다).

**기본 검색 방식 결정(`configs/pipeline.yaml`의 `answer.retrieval`):** 채택 결과를 반영한 vector · graph · hybrid를 같은 dev 표로 다시 내서, main dev 합산이 가장 높은 방식을 고르되 **현재 값(`vector`, main 53/133)과 3건 이상 차이일 때만** 바꾼다(2건 이하는 노이즈로 보고 유지).
구어체(켬) dev 합산을 보조로 같이 내고, 두 합산의 1위가 서로 다른 방식이면 결정하지 않고 사용자에게 올린다. 위치 비교(`before_route`)는 경로 분류 입력만 다르므로 이 결정과 독립이다.

**D 기준 관련 후속 과제(D5 이후, 이번 D의 시도 · 판정에는 들어가지 않는다):**
- hybrid가 graph보다 낮다(main 64 대 80, 구어체 59 대 69). `docs/PLAN.md` 718행은 기본 검색 방식 예상을 하이브리드로 두었으나 dev에서는 graph가 앞선다. 조문 단위 RRF 결합(vector · graph 두 목록을 조문 단위로 바꾼 뒤 결합)이 원인일 수 있으나 확인하지 않았다.
- M2(판례) 표적 수정: Case 노드의 `court` · `case_no` 문자열을 질문에서 직접 찾아 시작 노드로 쓰는 안(정규식 대신, ingredient 시작 노드처럼). `GraphData.load`가 Case 속성을 새로 읽어야 하므로 생성자 시그니처가 바뀌고 `tests/test_pipeline_graph.py`에 영향이 있다. M2 전용 기준을 먼저 적고 한다.
- 평가 도구는 `scripts/d_eval.py`(`python scripts/d_eval.py data/runs/d0`). 실행 행 `data/runs/`는 git 밖이라 이 도구와 이 절의 표로 다시 낸다.

**구현 규칙(시도 전에 고정):** 새 설정 키 `graph.hub_exponent`(기본 0)와 `graph.vector_rank_decay`(기본 1.0)는 **키가 없거나 기본값이면 기준선과 동작이 같아야 한다**(감점 0 · 감쇠 1.0). `pipeline.yaml`에는 시도 때만 값을 쓰고, 채택되지 않은 시도의 값은 되돌린다. `tests/test_pipeline_graph.py`에 "키가 없거나 기본값이면 `expand` · 시작 노드 가중치가 변경 전과 같다" 테스트를 넣어 D0 기준선 행이 코드 수정 뒤에도 유효하게 한다.
**위험(알고 시도한다):** 최빈 조문 기준선이 T1 0.200 · T3 0.138 · T7 0.286이라 정답 조문 상당수가 이미 자주 인용되는 허브일 수 있다. 시도 2는 그런 문항을 끌어내릴 수 있고, 채택 조건 (c)(유형 3건 이상 악화 → 사용자에게 올림)가 이를 잡는다.

**시도 운영 규칙(시도 전에 고정):**
- **실행 순서는 번호 순(1 → 2 → 3).** 2시간 상한에 닿으면 그때까지 **끝낸** 시도에만 채택 조건을 적용하고 나머지는 하지 않은 것으로 적는다. 시간은 시도 1 시작부터 잰다.
- **설정 식별:** 검색 시스템은 실행 config가 아니라 `configs/pipeline.yaml`을 직접 읽고, 실행 행 meta에는 `hops` · `hub_exponent` 같은 값이 남지 않는다(기준선 행 `data/runs/d0/graph_main.meta.json`도 `hash_files` null · `git_dirty` 2). 그래서 **시도마다 변경(코드 · `pipeline.yaml` 값)을 사용자가 커밋한 뒤에 돌리고** 행 meta의 `git_commit` · `git_dirty 0` · `hash_files`(`configs/pipeline.yaml` · `graph.py` · `retrieve.py` 해시)로 식별한다. 시도 결과 표에 시도별 `pipeline.yaml` 값과 커밋 해시를 같이 적는다.
- **독립 유지:** 각 시도는 기준선 `pipeline.yaml`에서 시작한다. 시도를 돌린 뒤 다음 시도 전에 `pipeline.yaml`의 시도 값을 기준선(`hops: 2`, 새 키 기본값)으로 되돌려 커밋하고, `git diff 29e07c0 -- configs/pipeline.yaml`에 그 시도 외 변경이 없음을 확인한 뒤 돌린다(코드 변경은 기본값 동치 테스트가 보장). 기준선 행은 `git_commit 29e07c0`, `git_dirty 2`로 돌았고, 현재 `graph.py` · `retrieve.py` · `pipeline.yaml`은 `29e07c0`과 같다(`git diff` 비어 있음). 다만 당시 dirty 2건의 내용은 확인하지 못했다(그 시점 작업 트리 상태는 meta에 남지 않는다). 기준선 재현이 필요하면 `29e07c0`의 코드로 `scripts/d_eval.py` 표를 다시 낼 수 있다.
- **시도용 config:** `configs/run/{graph,hybrid}_d.yaml`(main), `{graph,hybrid}_norm_d.yaml`(구어체, 정규화 켬, `normalizer_cache_only: true`: 캐시 미스면 새로 만들지 않고 멈춘다. 4B가 아닌 모델이 떠 있을 때 잘못된 정규화 문장이 캐시에 들어가는 일을 막는다). 기준선 행의 config(`graph.yaml` · `graph_norm.yaml` 등)와 해시가 충돌하지 않는다. vector는 그래프 변경과 무관하므로 기준선 행(`data/runs/d0`)을 그대로 쓴다.
- **시간 점검:** 시도 1은 먼저 `--limit 5`로 실행 시간을 재서 133 + 133문항이 상한 안에 들어오는지 본다(3홉 BFS는 허브에서 그래프 큰 부분을 시작 노드마다 훑을 수 있다). 지금은 문항당 약 0.02초다.

## 그래프 검색 개선 시도 결과 (D4, 위 기준대로)
기준선: main 80/133, 구어체(켬) 69/133. 행은 `data/runs/d1*`(git 밖), 표는 `python scripts/d_eval.py data/runs/d1 graph`로 낸다.

| 시도 | 변경(`pipeline.yaml`) | 커밋 | main T1/T2/T3/M1/M2/M3/T7 → 합산 | 구어체 합산 | 채택 |
|---|---|---|---|---|---|
| 기준선 | `hops: 2` | 29e07c0 | 10/22/16/5/4/8/15 → **80** | **69** | — |
| 1 | `hops: 3` | 6be6499 (`git_dirty 0`, `hash_files` 기록) | 10/22/15/4/4/8/16 → **79** (−1) | **69** (0) | 아니오: (a) 85 이상에 −6 모자람 |
| 2 | `hub_exponent: 0.5` | a5b144e (`git_dirty 0`) | 6/22/13/5/3/7/11 → **67** (−13) | **60** (−9) | 아니오: (a) 미달, (b) 위반(68 미만), (c) 이상 신호 |
| 3 | `vector_rank_decay: 0.8` | 2a3238d (`git_dirty 0`) | 11/22/15/7/4/8/15 → **82** (+2) | **76** (+7) | 아니오: (a) 85 이상에 −3 모자람 |

- 시도 1 유형별 증감(main): T3 −1 · M1 −1 · T7 +1, 나머지 0. 구어체: T3 +1 · M2 −1, 나머지 0. 어느 유형도 3건 이상 나빠지지 않아 (c)에 걸리지 않는다.
- 해석(검증하지 않음): 12-02 원인 분석에서 3홉에야 닿는 것으로 센 T1 12건이 3홉을 열어도 앞 5개에 들지 못했다. 거리 감쇠 `1/(1+d)`에서 3홉 기여는 1/4이라 닿아도 순위 밖일 가능성이 크다. 이 해석은 이번 행으로 확인하지 못했고 시도 2 · 3의 결과와 함께 본다.
- 새 키 `graph.hub_exponent`(기본 0) · `graph.vector_rank_decay`(기본 1.0)를 `graph.py` · `systems.py`에 구현했고, 기본값에서 main dev 147 레코드의 `ranked`가 `data/runs/d0/graph_main.jsonl`과 모두 같은 것을 확인했다(기본값 동치 테스트도 추가).

- 시도 2 유형별 증감(main): T1 −4 · T3 −3 · M2 −1 · M3 −1 · T7 −4(나머지 0). 구어체: T1 −2 · T3 −4 · T7 −3(나머지 0). **(c)(유형 3건 이상 악화)에 걸리지만 (a) · (b)도 못 채워 채택 대상이 아니다**(사용자에게 올릴 이상 신호로 보고한다).
- 해석(검증하지 않음): 정답 조문 상당수가 인용 · 근거 엣지가 많은 허브(최빈 조문 기준선이 T1 0.200 · T3 0.138 · T7 0.286이던 것과 같은 방향)라서 감점이 정답을 끌어내렸다. "허브가 오답으로 올라온다"는 가설은 이 dev 행에서는 지지되지 않았다.
- 시도 3은 시도 2의 `hub_exponent`를 뺀 기준선 `pipeline.yaml`에 `vector_rank_decay: 0.8`만 더해 돌린다(`git diff 29e07c0 -- configs/pipeline.yaml`에 그 한 줄만 나온다).

- 시도 3 유형별 증감(main): T1 +1 · T3 −1 · M1 +2, 나머지 0. 구어체: T1 +3 · T3 +1 · M1 +1 · T7 +2, 나머지 0. 어느 유형도 나빠진 것이 3건 이상이 아니라 (c)는 해당 없고 (b)도 통과(구어체 오히려 +7)지만 **(a) main +5건 이상(85)에 3건 모자라 채택하지 않는다.**
  기준은 결과 보기 전에 정했으므로 "구어체가 +7이니 채택"으로 바꾸지 않는다. 구어체 +7과 M1 +2는 후속 검토 후보로 적어 둔다(D5 이후: 감쇠 값(0.8)을 바꿔 보는 것은 dev를 더 들여다보는 일이라 새 기준을 먼저 적고 한다).
- **결론: 세 시도 모두 채택 조건을 만족하지 못해 그래프 검색은 현재 설정(`hops: 2`, 새 키 기본값) 그대로 둔다.** `pipeline.yaml`에서 시도 값을 모두 뺐고 `git diff 29e07c0 -- configs/pipeline.yaml`에는 아래 기본 검색 방식 한 줄만 나온다. 기준선 행(`data/runs/d0`)이 그대로 최종 표다(코드는 기본값에서 `ranked`가 기준선과 같음을 확인).

### 기본 검색 방식 결정(기준대로)
| 방식 | main 합산 | 구어체(켬) 합산 |
|---|---|---|
| vector | 53/133 | 51/133 |
| graph | **80/133** | **69/133** |
| hybrid | 64/133 | 59/133 |

main 합산 1위는 graph이고 현재 값(`vector`)보다 27건 높아 3건 이상 차이 조건을 충족한다. 구어체 합산도 1위가 graph라 두 합산이 같은 방향이다(사용자에게 올릴 상황 아님). **결정: `configs/pipeline.yaml`의 `answer.retrieval`을 `graph`로 바꾼다.** 이 값은 D5 오전 `pipeline.yaml` 해시와 함께 동결 항목에 기록한다. 위치 비교(`before_route`)와 독립이다.
한계: dev 수치이며 test 일반화 주장이 아니다. hybrid가 graph보다 낮은 점은 위 후속 과제에 적었다.

## 12-03 서브그래프 · 답변 생성(PLAN B3, D3 남은 일)
구현: `mfds/pipeline/subgraph.py`(새) · `answer.py`(최소판을 다시 씀) · `systems.answer` · `vector.py`(색인 `ids` = 별표 청크 번호, `chunk_scores`) · `route.py`(timeout 인자, 동작 같음), `configs/prompts/answer.md`(새), `configs/pipeline.yaml` `subgraph`, `scripts/subgraph_file.py` · `scripts/api_answer_batch.py`(새), `configs/run/answer_4b.yaml`(새 키) · `answer_8b_file_dev.yaml`(새). `eval/*.py`(CODE_FILES)와 D4 test 설정의 `hash_files` 대상은 고치지 않았다(`git diff 56a3cad`로 확인).
- **서브그래프 형식:** 근거 상위 5 조문 단위의 본문 줄 `[근거 ID] [법령명] 제N조(제목): 본문`(항이 있으면 머리 줄 + 항마다 `[par:…] 제M항 …`, 항 텍스트에 호가 들어 있어 항을 이으면 조문을 덮음; 별표는 질의와 가장 가까운 1,000자 청크) + 1홉 이웃 요약(`(상위 위임)` · `(하위 위임)` · `(근거 고시)` · 고시 조문의 `(상위 근거)`, 종류마다 3개, uid 순) + cypher 경로의 ID 없는 `(질의 결과)` 줄. 예산은 글자 수(서버 없이 결정적): `max_chars` 3,900 · 본문 1,500 · 이웃 120자. dev main 165에서 4,500자일 때 서브그래프 최대 3,447토큰(Qwen `/tokenize`, 글자당 최대 0.777)이라 3,900으로 줄였다 → 최대 main 2,998 · 거절 3,115 · 구어체 3,046토큰(PLAN B3 "약 3천").
- **답변:** 스키마 `{answer, citations, verdict(금기 | 해당없음 | null), number(정수 | null), refuse}`를 로컬 llama.cpp `json_schema`와 API strict에 같게 쓴다(둘 다 통과 확인). 답변 프롬프트에는 원래 질문(구어체면 구어체), 서브그래프 · 검색 · Text2Cypher는 정규화 문장(PREREG 344행). 한도는 `ctx.limits`(답변 · Text2Cypher), 경로 분류는 출력 128(12-02 위치 비교 결정 때 값) · `timeout_s`.
- **경로:** `refuse` → 빈 서브그래프(`text` "")로 답변 모델을 부른다(거절도 모델의 답). 결과: 서브그래프 파일에 4B 경로 분류가 들어가므로 8B · API도 4B의 분류를 받고, 거절 세트 거절 정확도는 4B 경로 분류에 크게 좌우되며, 거절로 잘못 분류된 정상 질문은 모든 구성에서 빈 근거로 답한다(PREREG 312 · 343행 같은 서브그래프 설계의 결과, 보고서 한계에 적는다). `cypher` → D4 동결 `text2cypher.md`로 쿼리 → 읽기 전용 실행 → `cypher_exec.extract`(경로 분류 intent가 extract 이름일 때) 또는 같은 규칙의 일반 해석(근거 접두 `art: par: item: anx: admart: dur:`, 숫자 · 판정은 정확히 1개일 때만) → 근거 uid를 조문 단위로 앞에, 기본 검색으로 채움. 쿼리 없음 · 오류 · 잘림 · 빈 결과는 search와 같다. dev에서 경로 분류 intent가 extract 이름과 맞은 문항은 0(모두 일반 해석, 예: `DrugInteraction` · `cite` · `count`).
- **서브그래프 파일(PREREG 312행 "문항별 서브그래프 파일"의 형식 해석):** split × set(× input) 별 jsonl 한 파일, 줄마다 한 문항(`scripts/subgraph_file.py export`). `doc_status`(ok · route_format_error)와 `answer_status_4b`를 나눠, 파일 모드는 문서가 없는 줄(경로 분류 형식 오류)만 `format_error`를 물려받고 4B 답변 실패는 물려받지 않는다. 재시도 뒤 `error`가 있으면 export가 멈춘다(인프라 실패는 상속하지 않음). 파일 모드 config `subgraph_files`는 키 `<split>_<set>[_<input>]` 매핑이다.
- **dev 실측(4B, 12-03, `data/runs/answer_4b_p3/v2/`, 모두 status ok · 재시도 0):** 문항당 평균 main 4.68초(최대 9.6, 165) · 거절 2.58초(20) · 구어체 4.72초(178). 경로 main search 102 · cypher 63, 구어체 search 114 · cypher 50 · refuse 14. 인용률(dev, 참고): main T1 0.233 · T2 1.000 · T3 0.414 · T4-M1 0.750 · M2 0.375 · M3 0.875 · T7 0.464, T2 음성 판정 8/8, T6 숫자 7/10, 거절 세트 거절 15/20, 근거 없는 인용 main · 거절 4/228. 구어체 T1 0.200 · T2 0.818 · T3 0.172 · T7 0.500, 판정 5/8, 숫자 5/10, 거절 13/20. 프롬프트 조정 1회(대괄호째 인용 · 병용 아닌 질문의 verdict, 첫 dev 165 뒤): 대괄호 인용 0건, 병용 아닌 질문의 verdict 43 → 10.
- **결정성 · 같은 입력:** 기록된 단위로 서브그래프를 다시 만들면 main 165/165 같은 글. 파일 모드(4B, dev 10)는 만드는 실행과 프롬프트 토큰 수 10/10 같음(같은 메시지, 단위 테스트로 바이트 동일 확인), 채점 칸(citations · verdict · number · refuse) 10/10 같음, 답 본문 문장은 3/10만 같음(temperature 0에서도 llama-server 캐시 · 슬롯 상태로 갈릴 수 있어 보고만 한다).
- 낮 dev 파일 `data/runs/subgraph/day_1203/`(dev_main sha256 fee24bed8000 · dev_refusal 7a2b28de3503 · dev_colloquial 454abf85a56b)은 조정 중인 코드로 만든 것이라 **8B 시간 실측 전용**이다. 3주차 양자화 dev 선별에는 17 뒤 동결 코드로 다시 만든 dev 파일만 쓴다.

## 12-03 저녁 동결 · 밤 실행 체크리스트 (F 준비 결과)
**준비된 것(커밋 대상):** test 설정 3개(`configs/run/t2c_4b_test.yaml` · `t2c_8b_test.yaml` · `t2c_4b_test_raw.yaml`, 모두 `frozen_amendment: 16`), `docs/finetune-data.md` 잠금 초안, `docs/amend-draft-d4-freeze-20261203.md`(AMENDMENTS 16 기록 문구 + 가드 대조 시뮬레이션: 세 설정의 `freeze_hashes` 전부가 항목 본문에 있음),
`scripts/backup_manifest.py` 세트 `3` · `norm` + 테스트. 그래프 동결 값은 `docs/neo4j-dump.md`. 정규화 위치 `before_route`, `answer.retrieval` `graph`는 `configs/pipeline.yaml`(해시는 D5 오전 동결 항목).

**순서(G):**
1. 준비물 커밋 `56a3cad`(2026-12-02). pytest 558 통과 · 1 건너뜀(12-02 재확인 값, F 보고와 같음, 12-03 G0-0에서 다시 확인). 12-03 저녁에는 초안 `docs/amend-draft-d4-freeze-20261203.md`의 기록 직전 게이트 G0(0 pytest · 1 clean · 2 항목 수 · 3 `--freeze-hashes` 대조 · 4 finetune-data · 정답 JSON · dump 대조 · 5 `prereg.py check`)를 돌리고, 실패하면 초안의 분기 (a) · (b1) · (b2)를 따른다. 12-03 낮에 초안 블록 (4)에 API 답변 한도 줄을 더했다(PREREG 4-5 333행 · 4-7 386행이 D4 저녁 기록 대상으로 정한 값: 모델 ID `gpt-6.1-sol` · 응답 모델 이름 · 최대 출력 16,000 · 600초 · 생각 수준 low(사용자 결정) · Batch 24h · temperature 미지정(값 0 불허) · json_schema strict, 확인 호출 1회 결과). 해시 대상이 아니라 G0-3 · G0-4 값은 그대로이며(재확인 통과), 이 수정도 G0 전에 커밋한다. 동결 뒤에는 `eval/*.py` · `normalize.py` · `normalize.md` · `prefill_normalize.py` · 프롬프트 · test 설정 · `ingredient_ko.tsv` · `docs/finetune-data.md`를 고치지 않는다(고치면 가드가 막고, 필요하면 AMENDMENTS에 먼저 적는다).
2. G0 통과 뒤, 사용자가 초안 문구를 확정하고 `python eval/prereg.py amend --kind rule …`(초안 파일의 명령)로 항목 16을 기록 → `eval/AMENDMENTS.md` 커밋. **기록 전에 항목 수가 15인지 확인**하고(`python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`), 기록 직후 출력된 `"id"`가 16인지 본다(어긋나면 초안 분기 (a): 세 test 설정의 `frozen_amendment` · 초안 번호 · `docs/finetune-data.md` 52행 번호와 블록 (7) 해시까지 고치고 다시 커밋). 기록 뒤 확인 1~2(초안 "기록 뒤 확인").
3. 4B 서버(8082) 확인(`/props`의 모델 파일이 4B Q4_K_M) → `python scripts/prefill_normalize.py --config configs/run/t2c_4b_test.yaml --task cypher --split test`(폴백 건수 · id는 보고만, 서버 오류가 있을 때만 중단).
4. `python scripts/prefill_normalize.py --verify-config configs/run/t2c_4b_test.yaml configs/run/t2c_8b_test.yaml --split test` → CacheMiss 0.
5. 백업 목록(읽기만, 외장 복사는 병행, 세트 `3`은 AMENDMENTS를 담으므로 항목 16 커밋 뒤에 만든다): `python scripts/backup_manifest.py make norm --tag 1203` · `python scripts/backup_manifest.py make 3 --tag d4`(**항상 `--tag`**: 태그 없는 `make`는 기존 목록을 덮어쓴다). `verify`에도 같은 태그.
6. `git status --porcelain` 비어 있음 확인 → ④ 4B 주장 행 → ⑤ 4B `_raw` 보조 행 → ⑥ 서버를 8B로 교체 → 8B 행. 각 단계 사이에 저장소 clean 확인. 서버는 `scripts/serve_llama.ps1`(4B `-Model 4b`, 8B `-Model 8b`, `-Ngl`은 기본값 그대로)로 띄우고, 각 행 시작 때 서버 로그의 `n_ctx_slot` 8192와 GPU에 올린 층 수를 저장소 밖 메모에 적는다(AMENDMENTS 16 블록 (4), 아침에 결과 기록으로 옮김). 8B 행 시작 시각과 예상 종료 시각(시작 + 약 8시간)을 적어 둔다(D5 오전 일정의 시작점).
- **밤 동안 저장소에 쓰지 않는다**(문서 포함: `git status --porcelain`이 test 실행마다 검사된다). 쓴 것은 ④ 전에 커밋한다. `data/cache/normalize`는 ④ 시작 뒤에 고치거나 지우지 않는다.
- 미완 파일(E의 `subgraph.py` 등)은 12-03 낮에 만든다(서브그래프 · 답변 구현). 동결 전에 테스트가 통과하는 상태로 커밋하거나 `git stash -u`(새 파일 포함)로 치운다.
- **D5(12-04) 오전:** `pipeline.yaml` · `route.md` · 답변 프롬프트 해시 동결 항목 기록, `normalize_position`이 `before_route`인지, `answer.retrieval`이 `graph`인지 확인, OpenAI 한도 확인, retrieval · answer test 사전 채움 뒤 `make norm --tag 1204`.
  - 다음 동결 항목은 17이다. 기록 전에 항목 수가 16인지 확인한다(D4와 같은 번호 의존).
  - 8B 행이 끝나기 전에는 AMENDMENTS 17 기록 · 커밋을 하지 않는다(test 가드는 실행 시작 때만 `git status`를 보지만, 밤 동안 쓰지 않는다는 규칙을 이어 간다).
  - D5 오전 동결(`pipeline.yaml` · `route.md` · 답변 프롬프트)이 retrieval · answer test 사전 채움보다 먼저다. 그래서 8B 예상 종료 시각이 D5 일정의 시작점이 되고, 늦어지면 D5 일정을 그만큼 민다.
  - **8B 행 직후(서버가 아직 8B):** `python eval/run.py --config configs/run/answer_8b_file_dev.yaml --split dev --set main --limit 10 --out data/runs/answer_8b_file_dev/dev10.jsonl`로 8B 답변 시간(`t_sec` · `timings`)을 재고 PLAN GPU 시간표의 8B 답변 25초 가정과 D5 일정을 다시 계산한다. 그다음 서버를 4B로 바꾼다.
  - **17 · 18 해시 범위:** test 가드는 `freeze_hashes` 전체(config · prompt · CODE_FILES · `hash_files` 전부)를 본다. 17에는 4B 답변 test config(검색 3종 × main · 거절, graph 구어체 주장 행, raw 보조 행)와 검색 test config 각각의 `--freeze-hashes` 출력 전부를 적는다. 검색 test config의 `hash_files`에도 `vector.py` · `graph.py` · `systems.py` · `retrieve.py` · `embed_client.py` · `pipeline.yaml`을 넣는다. 답변 test config 이름에는 `test`를 넣고 `normalizer_*`는 D4와 같게, `normalize_position` 키는 쓰지 않는다(raw 보조 행만 `none`).
  - **순서:** config 확정 → 커밋 → `--freeze-hashes` → 초안(`docs/amend-draft-…`) · G0식 대조 → 항목 기록 → `frozen_amendment` → 커밋 → 정규화 사전 채움(`--task answer`, `--verify-config` CacheMiss 0) → `make norm --tag 1204` → test. 17과 18 사이에는 `answer.py` · `subgraph.py` · `systems.py` · `llm.py` · `answer.md` · `pipeline.yaml`을 고치지 않는다.
  - **D5 실행 순서:** 17 뒤 서버 4B로 4B 답변 test 행 전부 + 동결 코드로 4B graph dev 다시(`configs/run/answer_4b_graph_dev.yaml`, 17 test config와 `hash_files` 같음, `normalizer_cache_only: false`만 다름, 17 전에 커밋) → split × set별 `subgraph_file.py export --amendment 17` · `verify` → `api_answer_batch.py` 커밋 · dev 3문항 API 시험(사용자 확인 뒤) → 8B 파일 모드 test config · API config(각 1개, `subgraph_files` 매핑의 파일 전부와 `api_answer_batch.py`를 `hash_files`에) 확정 · 커밋 → AMENDMENTS 18(서브그래프 파일 전부의 sha256 · 건수 + 두 config의 `--freeze-hashes` 전부) → 서버를 8B로 교체 → 8B 답변 test · API 배치 제출. 실행 사이마다 저장소 clean.

## 12-03 밤 test 실행 결과 · 8B 답변 시간 실측 (12-04 기록)
저장소 밖 실행 메모(scratchpad `night_1203_memo.txt`)와 각 기록의 `.meta.json`에서 옮겼다. 모든 행은 HEAD `1d616e0`(AMENDMENTS 16 기록 커밋), `git_dirty` 0, 재시도 0, 멈춤 없음, `partial` False다. **점수는 아직 보지 않았다**(AMENDMENTS 17 뒤 채점).

**서버 조건(AMENDMENTS 16 블록 (4)이 요구한 기록):**
- 4B: `scripts/serve_llama.ps1 -Model 4b`(기본 `-ngl 99`), `/props` 모델 `qwen3-4b-Q4_K_M.gguf` · `n_ctx` 8192 · 슬롯 1, 로그 `n_ctx_slot = 8192`, VRAM 4,529 / 6,144 MiB
- 8B: `-Model 8b`(기본 `-ngl 24`, 나머지 층 CPU), `/props` 모델 `Qwen3-8B-Q4_K_M.gguf` · `n_ctx` 8192 · 슬롯 1, 로그 `n_ctx_slot = 8192`, VRAM 4,812 / 6,144 MiB
- 사전 채움(`--task cypher`, test 600): 서버 오류 0, 폴백 1(`test:refusal:other_ministry_law:040:c`, 정규화 출력이 `max_tokens`에서 잘림)

**Text2Cypher test 7행(시간은 KST, 문항당 평균 `t_sec`):**

| 행 | config(해시) | 시간 | 기록 | 상태 | 문항당 |
|---|---|---|---|---|---|
| 4B 구어체 주장 행 | `t2c_4b_test.yaml` fce1e52d48af | 17:02 ~ 17:19 | 600 | ok 600 | 1.63초 |
| 4B 공문서 | 같음 | 17:19 ~ 17:33 | 450 | ok 450 | 1.87초 |
| 4B 거절 세트 | 같음 | 17:33 ~ 17:34 | 150 | ok 150 | 0.71초 |
| 4B 구어체 raw 보조 행 | `t2c_4b_test_raw.yaml` 1cab4718fedb | 17:34 ~ 17:51 | 600 | ok 600 | 1.65초 |
| 8B 공문서 | `t2c_8b_test.yaml` da1db119bda6 | 17:51 ~ 19:35 | 450 | ok 447 · truncated 3 | 13.89초 |
| 8B 거절 세트 | 같음 | 19:35 ~ 19:47 | 150 | ok 150 | 4.69초 |
| 8B 구어체 주장 행 | 같음 | 19:47 ~ 21:42 | 600 | ok 599 · truncated 1 | 11.42초 |

- 전체 17:02 ~ 21:42, 약 4.7시간(PLAN 추정 약 8시간). 문항당 시간이 가정(4B Cypher 5초 · 8B 15초)보다 짧았다.
- `truncated` 4건은 PREREG 4-6대로 모델의 답(오답)이다. 구성별 수로 보고한다.
- 로그의 Neo4j `UnknownPropertyKey` · `UnknownLabel` · `UnknownRelationshipType` 경고는 모델이 만든 쿼리가 없는 속성 · 레이블을 쓴 경우다. 실행 오류가 아니며 결과 채점에서 드러난다.

**8B 답변 시간 실측(dev 10문항, 파일 모드, `configs/run/answer_8b_file_dev.yaml` 423770c90f4e, 21:42 ~ 21:44):**
- 10건 모두 ok, 재시도 0. 문항당 평균 14.1초(10.9 ~ 19.2초). 4B 같은 문항 평균은 약 4.6초다.
- 시간 구성(평균): 프롬프트 새 토큰 약 2,330개 처리 2.8초, 출력 118토큰 생성 11.2초(약 10.5토큰/초). 출력 생성이 대부분이다.
- PLAN 가정 25초 → 14초로 고쳤다(PLAN 39차). 입력은 낮 dev 파일 `day_1203`(조정 중 코드)이라 시간 실측 전용이고 품질 비교에 쓰지 않는다(10문항이 모두 T1).

**D5 GPU 재계산(PLAN 39차, 17에 정한 행 단위, test 문항 수는 `select()`로 셈):**
- 4B(17 뒤): 검색 test 3종(main 886 · 가림 보조 530 × 2 · 구어체 852 · 구어체 raw 852, CPU 질의 임베딩 약 0.5~1시간, 실측 전) + 정규화 사전 채움 약 0.5~0.9시간 + 4B 답변 3종 × main 986(약 3.9시간) · 거절 150(약 0.3시간) + graph 구어체 1,102 주장 · raw(각 약 1.4시간) + dev 다시 만들기 약 0.5시간 ≈ 8.5~9.4시간
- 8B(18 뒤): main 986(약 3.9시간) + 거절 150(약 0.6시간, 상한) + 구어체 1,102(약 4.3시간) ≈ 8.8시간
- 합계 약 17~18시간(38차 약 23시간). API 배치는 GPU와 따로 돈다.

**12-04 재개:** PC를 다시 켜서 서버가 모두 내려가 있었다. Docker · Neo4j, 임베딩 서버(8083, `mfds-train`), 4B 서버(8082, `/props` 4B · `n_ctx` 8192 · 슬롯 1, `n_ctx_slot = 8192`)를 다시 띄웠다. 8082가 밤 마지막 상태(8B)로 남는 문제는 이것으로 없어졌다.

**8B gguf 백업(12-04 결정):** 백업 3에 넣지 않는다. `Qwen3-8B-Q4_K_M.gguf`는 공식 파일 그대로(`Qwen/Qwen3-8B-GGUF` 리비전 `7c41481f57cb`, sha256 `d98cdcbd03e1` = HF LFS 해시, AMENDMENTS 11)라 같은 리비전을 다시 받아 해시를 대조하면 되고, 직접 만든 기준 4B Q4와 달리 다른 사본이 없는 파일이 아니다. 12-03에 만든 세트 `3` 목록(`backup3_d4.sha256`)과 어긋나지 않게 `backup_manifest.py`도 고치지 않는다. 12-04 로컬 파일 sha256 앞 12자 `d98cdcbd03e1`(기록값과 같음). 4B fp16(`8a5340078ec5`)도 같은 이유로 따로 백업하지 않는다(HF 원본 `models/qwen3-4b/hf` + 같은 빌드로 다시 변환).

## 12-04 ~ 12-06 D5 test 실행 결과 (AMENDMENTS 17 · 18 뒤, 12-06 기록)
저장소 밖 실행 메모 · 로그(scratchpad)와 각 기록의 `.meta.json`에서 옮겼다. 모든 행은 `git_dirty` 0 · `partial` False · 재시도 0 · 멈춤 없음이다. **점수는 아직 보지 않았다**(E-15 채점).

**17 뒤 준비(12-04):** AMENDMENTS 17 기록 · test config 10개에 `frozen_amendment: 17`(커밋 `72619a5`). 정규화 사전 채움은 4B 서버로 했다.
- `--task retrieval`(구어체 test 852): 서버 오류 0, 폴백 4(0.5%, 모두 정규화 출력 잘림): `test:t3:051:c` · `test:t3:133:c` · `test:t3:159:c` · `test:t7:116:c`
- `--task answer`(구어체 test 1,102): 서버 오류 0, 폴백 5(위 4건 + `test:refusal:other_ministry_law:040:c`, 모두 잘림)
- `--verify-config` CacheMiss 0 → `backup_manifest.py make norm --tag 1204`(`data/backups/backupnorm_1204.sha256`)

**서버 조건(AMENDMENTS 16 (4) · 18 (2)가 요구한 기록):**
- 4B(12-04 검색 · 답변 test, 12-05 dev 다시 만들기): `scripts/serve_llama.ps1 -Model 4b`(기본 `-ngl 99`), `/props` 모델 `qwen3-4b-Q4_K_M.gguf` · `n_ctx` 8192 · 슬롯 1, 로그 `n_ctx_slot = 8192`, VRAM 4,719 / 6,144 MiB(12-04). 실행 스크립트가 행마다 `/props`(4B)를 확인했다.
- 8B(12-05 ~ 06 답변 test): `-Model 8b`(기본 `-ngl 24`, 나머지 층 CPU), `/props` 모델 `Qwen3-8B-Q4_K_M.gguf` · `n_ctx` 8192 · 슬롯 1, 로그 `n_ctx_slot = 8192`, 시작 때 VRAM 4,948 / 6,144 MiB. GPU에 올린 층 수는 로그(verbosity 3)에 따로 찍히지 않아 `-ngl 24`로 적는다. 실행 스크립트가 행마다 `/props`(8B)를 확인했다. 8B 행 전에 4B 서버와 임베딩 서버(파일 모드에서 쓰지 않음)를 내렸고, 진행 상황을 게임 프로세스를 확인한 시점(17:59 · 20:44 · 23:06 · 23:39 · 00:47)마다 게임 프로세스는 없었다(속도 기록 해석용 메모, 그 사이 시간은 확인하지 않음).
- 임베딩 서버(8083, `mfds-train`)와 Neo4j는 검색 test · 4B 답변 test · dev 다시 만들기 동안 켜 두었다.

**검색 test 15행(C-7, 12-04 16:30 ~ 16:50, HEAD `72619a5`, 문항당 평균 `t_sec`):**

| 방식 | 행 | config(해시) | 기록 | 문항당 |
|---|---|---|---|---|
| graph | main headline · unmasked · law_masked · 구어체(정규화) | `graph_test.yaml` 408f4b7992e7 | 886 · 530 · 530 · 852 | 0.32 · 0.28 · 0.27 · 0.21초 |
| graph | 구어체 raw | `graph_test_raw.yaml` d9d799b23a59 | 852 | 0.26초 |
| vector | main headline · unmasked · law_masked · 구어체(정규화) | `vector_test.yaml` cadaf4f99fab | 886 · 530 · 530 · 852 | 0.02 · 0.01 · 0.01 · 0.02초 |
| vector | 구어체 raw | `vector_test_raw.yaml` e5b48fe90fb3 | 852 | 0.02초 |
| hybrid | main headline · unmasked · law_masked · 구어체(정규화) | `hybrid_test.yaml` b9b2b598a58a | 886 · 530 · 530 · 852 | 0.04초 |
| hybrid | 구어체 raw | `hybrid_test_raw.yaml` 3ac2f54197fc | 852 | 0.04초 |

**4B 답변 test 8행(C-8, 12-04 17:01 ~ 23:36, HEAD `72619a5`):**

| 행 | config(해시) | 시간 | 기록 | 상태 | 문항당 |
|---|---|---|---|---|---|
| graph main | `answer_4b_graph_test.yaml` 2bc7b2dbbbb9 | 17:01 ~ 18:14 | 986 | ok 985 · truncated 1 | 4.44초 |
| graph 거절 | 같음 | 18:14 ~ 18:20 | 150 | ok 150 | 2.61초 |
| vector main | `answer_4b_vector_test.yaml` 65ff19bd15ee | 18:20 ~ 19:31 | 986 | ok 982 · truncated 4 | 4.27초 |
| vector 거절 | 같음 | 19:31 ~ 19:37 | 150 | ok 150 | 2.44초 |
| hybrid main | `answer_4b_hybrid_test.yaml` f51d063cbbff | 19:37 ~ 20:48 | 986 | ok 985 · truncated 1 | 4.32초 |
| hybrid 거절 | 같음 | 20:48 ~ 20:54 | 150 | ok 150 | 2.54초 |
| graph 구어체(주장 행) | `answer_4b_graph_test.yaml` 2bc7b2dbbbb9 | 20:54 ~ 22:17 | 1,102 | ok 1,098 · truncated 4 | 4.48초 |
| graph 구어체 raw(보조 행) | `answer_4b_graph_test_raw.yaml` cb78b1304a02 | 22:17 ~ 23:36 | 1,102 | ok 1,099 · truncated 3 | 4.32초 |

- `truncated` id: graph main `test:t7:129`, vector main `test:t3:052` · `test:t7:043` · `test:t7:129` · `test:t6_delegated_count:002`, hybrid main `test:t7:129`, graph 구어체 `test:m3_pair_and_age:005:c` · `test:m4_citing_articles:013:c` · `test:t1:000:c` · `test:t3:093:c`, graph 구어체 raw `test:t1:000:c` · `test:t3:060:c` · `test:t3:093:c`. PREREG 4-6대로 모델의 답(오답)이고 구성별 수로 보고한다.

**4B graph dev 다시 만들기 3행(C-9, 12-05 13:38 ~ 14:04, `answer_4b_graph_dev.yaml` bfd6de29d163, HEAD `72619a5`):** main 165(12.3분, 4.46초) · 거절 20(0.8분, 2.37초) · 구어체 178(13.4분, 4.49초), 모두 ok.

**서브그래프 파일(C-10, 12-05):** graph 4B 기록 6개(test 3 · dev 3)를 `subgraph_file.py export --amendment 17` → `verify` 모두 같음. 해시 · 줄 수 · 경로 분포는 AMENDMENTS 18 (1). 구어체는 refuse 경로가 많다(test 97 / 1,102, main 4 / 986). 8B · API가 이 4B 분류를 물려받는다.

**AMENDMENTS 18(12-05):** G0 모두 통과(pytest 594 통과 · 1 건너뜀, `--files` 16개 누락 0, 서브그래프 verify 6개 같음) → 기록(id 18) → 두 config에 `frozen_amendment: 18`(config 해시 그대로) → 커밋 `b41e3a6`.

**8B 답변 test 3행(D-14, 파일 모드, `answer_8b_file_test.yaml` ac9f9a07ac24, 모델 `d98cdcbd03e1`, HEAD `b41e3a6`):**

| 행 | 시간 | 기록 | 상태 | 문항당 |
|---|---|---|---|---|
| main | 12-05 16:20 ~ 20:06(225.5분) | 986 | ok 986 | 13.72초 |
| 거절 | 20:06 ~ 20:31(25.6분) | 150 | ok 150 | 10.22초 |
| 구어체 | 20:31 ~ 12-06 00:56(264.7분) | 1,102 | ok 1,101 · truncated 1(`test:t3:080:c`) | 14.41초 |

- 합계 515.8분(약 8.6시간). PLAN 39차 추정 약 8.8시간과 비슷하다.
- main 유형별 문항당 시간: T3 19.1초 · M4 17.8초 · M2 처분 근거 17.0초 · T7 15.5초 · T1 14.0초 · T6 5.8 ~ 12.0초 · T2 병용금기 7.9초. 서브그래프가 긴 유형이 느리다.

**API 답변 test 3배치(D-14, `answer_api_test.yaml` 52b3033c9dd1, `api_answer_batch.py` 509f5bd852ba, HEAD `b41e3a6`):**
- 제출 직전 콘솔 남은 크레딧 43.06달러(사용자 확인). `prepare` requests sha256 `17e3a4b8d14e` · `e95560a1b84f` · `6102f9c0750f`(D-12 dry-run과 같음, test 가드 통과).
- 12-05 16:23 KST 제출, 16:31 세 배치 모두 completed. main 986 · 거절 150 · 구어체 1,102 모두 ok(잘림 · 형식 오류 · 벤더 거절 · 최종 실패 0), 재시도 0. 그래서 민감도 행 S1 · S2에서 빼거나 다시 넣을 문항이 없다.
- **응답 모델 이름 목록:** `gpt-6.1-sol` 하나(2,238건 모두, PREREG 379행 기록 대상).
- 토큰: 입력 5,459,248(캐시 0) · 출력 319,738(생각 11,546 포함), 문항당 출력 최대 420. 배치 단가 계산 약 7.06달러(`docs/api-cost.md`).

**GPU 실측 합계:** 4B 약 7.1시간(12-04 16:30 ~ 23:36) + dev 다시 만들기 0.44시간, 8B 8.6시간. API는 GPU와 따로 8분.

## 12-06 E-15 test 채점 결과 (AMENDMENTS 19 뒤, 핵심 성과 2 동결 전)
채점 조건: 평가셋 `eval/evalset/v1-r1` test(`test.jsonl` 5231ef0bb698), `--judgments eval/label_audit_judgments.csv`(검수 틀림 · 정답 빔으로 뺀 id: 공문서 실행 14, 구어체 실행 16. 구어체 짝 `:c`까지 센 id 수이고, 문항으로는 공문서 T3 7 · 구어체 T3 7 + T7 2. 아래 "제외 내역"), `--m4-answers eval/evalset/v1-r1/m4_resolved_retrieval.json`, 구어체는 `--colloquial-judgments eval/colloquial_judgments.csv`. Text2Cypher `eval/score_cypher.py` 135386e8dc12 · 정답 파일 `t2c_gold_v1-r1.json` 57cac29af9f3(그래프 천장 불일치 0). 구간은 PREREG 4-5(짝 차이 = 짝 부트스트랩 백분위, 짝 없는 비율 = Wilson), p는 양측 정확 McNemar. 결과 JSON은 저장소 밖 `data/runs/score_test/`.

**결과를 만든 `score.py` 버전(12-07 정리):**

| 결과 | 만든 버전 | 다시 확인 |
|---|---|---|
| 검색 `retrieval_main` · `_unmasked` · `_law_masked`, `robust`(12-06 13:40) | 34981d86ab54(AMENDMENTS 16 동결) | AMENDMENTS 22 G0에서 22 버전과 같음(main은 19 때도 같음) |
| 답변 `answers_main_4b` · `_8b`, `retrieval_most_frequent`, `retrieval_system` | 240482fe5da1(19) | 22 G0에서 같음 |
| 구어체 5개 `after22/`(`retrieval_colloquial` · `_raw` · `retrieval_system_colloquial` · `answers_colloquial_4b` · `_8b`), `robust_headline_ref` | 84f4a2ece25e(22) | — |

- `score_test/` 바로 아래의 구어체 결과 5개는 AMENDMENTS 22 수정 전 값이다(구어체 T4-M4가 모두 빠짐). 지우지 않고 남기지만 보고 · 동결에는 쓰지 않는다.
- 이 절의 구어체 값은 모두 `after22/` 기준이다. T4-M4 밖의 값은 수정 전과 같다.

**채점 중 생긴 일:** 답변 채점이 동결된 `score.py`(34981d86ab54)의 항 보조 지표에서 모델이 만든 형식 깨진 인용 때문에 멈췄다. 답변 점수를 보기 전에 AMENDMENTS 19(fix, 안 B: 주 지표와 같게 읽음)로 고쳐 기록했고, 새 `score.py`로 다시 채점한 검색 결과가 수정 전과 같음을 확인한 뒤 답변을 처음 채점했다.

### 검색 test (hit@5, 질의 경로 없는 순수 순위 목록)

**헤드라인 행(조문 가림), 유형별 고정 순서 ① graph vs vector → ② hybrid vs vector → ③ graph vs hybrid:**

| 유형 (n) | graph | vector | hybrid | ① graph − vector | ② hybrid − vector | ③ graph − hybrid |
|---|---|---|---|---|---|---|
| T1 (200) | 0.435 [0.368, 0.504] | 0.175 [0.129, 0.234] | 0.385 [0.320, 0.454] | +0.260 [+0.195, +0.330] p<0.0001 | +0.210 [+0.155, +0.270] p<0.0001 | +0.050 [+0.000, +0.100] p=0.0755 |
| T3 (176) | 0.574 [0.500, 0.645] | 0.267 [0.207, 0.337] | 0.426 [0.355, 0.500] | +0.307 [+0.233, +0.381] p<0.0001 | +0.159 [+0.102, +0.216] p<0.0001 | +0.148 [+0.097, +0.205] p<0.0001 |

- **T1:** ① 그래프가 벡터보다 낫다(p<0.0001) → ② 하이브리드가 벡터보다 낫다(p<0.0001) → ③ 그래프 vs 하이브리드는 유의한 차이를 검출하지 못함(+0.050 [+0.000, +0.100], p=0.0755).
- **T3:** ① 그래프가 벡터보다 낫다 → ② 하이브리드가 벡터보다 낫다 → ③ 그래프가 하이브리드보다 낫다(+0.148 [+0.097, +0.205], p<0.0001).
- T1 + T3 합산 보조(n 376, 헤드라인 근거 아님): ① +0.282 [+0.231, +0.332] · ② +0.186 [+0.146, +0.229] · ③ +0.096 [+0.059, +0.133], 모두 p<0.0001. 두 유형의 방향이 같아 ① · ②는 "T1 + T3 합산 보조 분석에서 차이 검출"로 적을 수 있다. ③ +9.6%p는 합산 상한 11.2%p보다 작아 "라벨 오류 상한 안"으로 적는다(아래 "라벨 오류 상한 적용").
- T3 ② · ③은 점추정이 T3 상한 11.2%p를 넘지만 구간 하한(10.2 · 9.7)은 그 아래다(같은 절).
- 보조 지표(graph · vector · hybrid): T1 recall@5 0.407 · 0.168 · 0.360, MRR@5 0.357 · 0.074 · 0.220, hit@1 0.310 · 0.025 · 0.125. T3 recall@5 0.393 · 0.157 · 0.270, MRR@5 0.458 · 0.189 · 0.267, hit@1 0.392 · 0.148 · 0.176.
- 삭제 조문 인용 0(T1).

**T7 행(기술 통계, 문항 독립 가정 95% 구간, 독립 단위 112):** graph 0.554 [0.465, 0.639] · vector 0.372 [0.291, 0.461] · hybrid 0.496 [0.408, 0.584] (n 121).

**구조 질의(헤드라인 근거 아님):**

| 유형 (n) | graph | vector | hybrid | graph − vector |
|---|---|---|---|---|
| T2 양성 (150) | 1.000 | 1.000 | 1.000 | +0.000, p=1.0 |
| T4-M1 (60) | 0.717 | 0.283 | 0.383 | +0.433 [+0.300, +0.567] p<0.0001 |
| T4-M2 (60) | 0.217 | 0.067 | 0.050 | +0.150 [+0.017, +0.283] p=0.0490 |
| T4-M3 (50) | 0.940 | 0.980 | 0.980 | −0.040 [−0.100, +0.000] p=0.5000 |
| T4-M4 (30) | 0.700 | 0.233 | 0.333 | +0.467 [+0.300, +0.633] p=0.0001 |

**가림 보조 행(T1 · T3 · T7 hit@5, graph · vector · hybrid):**

| 입력 | T1 | T3 | T7 |
|---|---|---|---|
| 원문(가림 전) | 0.475 · 0.200 · 0.425 | 0.761 · 0.307 · 0.500 | 0.653 · 0.430 · 0.595 |
| 조문 가림(헤드라인) | 0.435 · 0.175 · 0.385 | 0.574 · 0.267 · 0.426 | 0.554 · 0.372 · 0.496 |
| 조문 + 법령명 가림 | 0.415 · 0.165 · 0.370 | 0.523 · 0.233 · 0.438 | 0.545 · 0.331 · 0.496 |

- 세 입력 모두 ① graph − vector는 T1 · T3에서 p<0.0001(원문 T1 +0.275 · T3 +0.455, 법령명 가림 T1 +0.250 · T3 +0.290). ③ graph − hybrid T1은 세 입력 모두 유의한 차이를 검출하지 못함(p 0.064 · 0.076 · 0.078). 법령명 가림 행의 ③ T3 +0.085 p=0.0015 · 합산 +0.064 p=0.0003은 라벨 오류 상한 안이다.

**층별 hit@5(헤드라인, graph · vector · hybrid, 기술 통계):**
- T1 대표 조문 처분 0건(n 9) 0.111 · 0.222 · 0.222 / 1건 이상(n 191) 0.450 · 0.173 · 0.393. 원문 조문 표기 층은 PREREG 305행대로 건수만 적는다: 읽힘 12 · 안 읽힘 188.
- T3 대표 조문 판례 0건(n 17) 0.294 · 0.294 · 0.294 / 1건 이상(n 159) 0.604 · 0.264 · 0.440. 원문 읽힘(n 91) 0.604 · 0.385 · 0.462 / 안 읽힘(n 85) 0.541 · 0.141 · 0.388.
- T7 처분 0건(n 27) 0.259 · 0.296 · 0.333 / 1건 이상(n 94) 0.638 · 0.394 · 0.543. 원문 읽힘(n 25) 0.560 · 0.440 · 0.440 / 안 읽힘(n 96) 0.552 · 0.354 · 0.510.
- 그래프 · 하이브리드의 우위는 대표 조문 사례가 그래프에 남은 층(1건 이상)에서 나온다. 0건 층은 n이 작다(T1 9 · T3 17).

**구어체 주장 행(정규화 입력, "일반 사용자 질문에서 낫다"는 이 행으로만):**

| 유형 (n) | graph | vector | hybrid | ① | ② | ③ |
|---|---|---|---|---|---|---|
| T1 (200) | 0.410 [0.344, 0.479] | 0.210 [0.159, 0.272] | 0.385 [0.320, 0.454] | +0.200 [+0.130, +0.270] p<0.0001 | +0.175 [+0.115, +0.235] p<0.0001 | +0.025 [−0.025, +0.075] p=0.4421 |
| T3 (174) | 0.523 [0.449, 0.596] | 0.218 [0.163, 0.285] | 0.368 [0.300, 0.442] | +0.305 [+0.236, +0.379] p<0.0001 | +0.149 [+0.098, +0.207] p<0.0001 | +0.155 [+0.098, +0.213] p<0.0001 |

- **결론:**
  - T1: ① · ② 낫다, ③ 유의한 차이를 검출하지 못함. 구간 상한 +7.5%p가 목표 검출 차이보다 작아 "10%p 이상의 개선은 95% 신뢰구간 밖"이다(PREREG 286행, 동등성 주장이 아님). 공문서 T1 ③은 구간 상한이 정확히 +10.0%p라 이 문구를 붙이지 않는다.
  - T3: ① · ② · ③ 모두 낫다.
- **합산 보조**(n 374, 헤드라인 근거 아님): ① +0.249 [+0.198, +0.302] · ② +0.163 [+0.123, +0.206] · ③ +0.086 [+0.048, +0.126], 모두 p<0.0001. ① · ②는 "합산 보조 분석에서 차이 검출"이고, ③ +8.6%p는 합산 상한 11.2%p보다 작아 "라벨 오류 상한 안"이다. hit@5 graph 0.463 [0.413, 0.513] · vector 0.214 [0.175, 0.258] · hybrid 0.377 [0.329, 0.427].
- **표본:** T3 n 174 = 183 − 바꿔 쓰기 생성 실패 2(AMENDMENTS 8, `046` · `079`, 처음부터 구어체 짝 없음) − 라벨 검수 제외 7.
- **보조 지표**(graph · vector · hybrid)

  | 유형 | recall@5 | MRR@5 | hit@1 |
  |---|---|---|---|
  | T1 | 0.385 · 0.206 · 0.358 | 0.342 · 0.100 · 0.248 | 0.300 · 0.040 · 0.160 |
  | T3 | 0.353 · 0.129 · 0.220 | 0.397 · 0.139 · 0.214 | 0.310 · 0.092 · 0.132 |
  | T7 | 0.488 · 0.254 · 0.416 | 0.494 · 0.291 · 0.412 | 0.445 · 0.218 · 0.345 |

- **T7 행**(기술 통계, 문항 독립 가정 95% 구간, n 119. 독립 단위 112는 공문서 121 기준이며 구어체 119는 따로 세지 않았다): graph 0.571 [0.482, 0.657] · vector 0.412 [0.327, 0.502] · hybrid 0.504 [0.416, 0.592].
- **층별 hit@5**(graph · vector · hybrid, 기술 통계)
  - T1: 대표 조문 처분 0건(n 9) 0.000 · 0.333 · 0.222 / 1건 이상(n 191) 0.429 · 0.204 · 0.393. 원문 조문 표기 층은 건수만: 읽힘 12 · 안 읽힘 188.
  - T3: 0건(n 17) 0.294 · 0.294 · 0.353 / 1건 이상(n 157) 0.548 · 0.210 · 0.369. 원문 읽힘(n 90) 0.533 · 0.322 · 0.389 / 안 읽힘(n 84) 0.512 · 0.107 · 0.345.
  - T7: 0건(n 27) 0.333 · 0.370 · 0.407 / 1건 이상(n 92) 0.641 · 0.424 · 0.533. 원문 읽힘(n 23) 0.391 · 0.348 · 0.391 / 안 읽힘(n 96) 0.615 · 0.427 · 0.531.
- **구조 질의**(graph · vector · hybrid)
  - T2 1.000 · 1.000 · 1.000
  - T4-M1 0.717 · 0.267 · 0.417(graph − vector +0.450 p<0.0001)
  - T4-M2 0.283 · 0.050 · 0.083(+0.233 p=0.0013)
  - T4-M3 0.840 · 0.940 · 0.920(−0.100 [−0.200, −0.020] p=0.0625)
  - **T4-M4(n 29, AMENDMENTS 22 뒤)** 0.690 [0.508, 0.827] · 0.241 [0.122, 0.421] · 0.379 [0.227, 0.560]. graph − vector +0.448 [+0.276, +0.621] p=0.0002, hybrid − vector +0.138 p=0.1250, graph − hybrid +0.310 [+0.138, +0.483] p=0.0039.
  - n 29는 구어체 M4 30문항 중 원래 문항이 검색 정답 선정(`m4_resolved_retrieval.json`)에 있는 것이다. 구어체 M4는 Text2Cypher 선정에서 만들어져 한 문항이 다르다: `014`는 구어체 짝 없음, `032:c`는 정답 미확정.
- **구어체 raw 보조 행:** T1 0.450 · 0.210 · 0.450, T3 0.540 · 0.247 · 0.448, T7 0.630 · 0.487 · 0.580, T4-M4 0.690 · 0.241 · 0.345.
  - ① · ② T1 · T3 p<0.0001, ③ T1 +0.000 p=1.0 · T3 +0.092 p=0.0037(라벨 오류 상한 안) · 합산 +0.043 p=0.0328(라벨 오류 상한 안).
  - 정규화 입력 행보다 raw 행의 graph T1 · T3 값이 조금 높다(보조 행이라 주장에 쓰지 않음).

**말투 강건성(PREREG 298행, 공문서 조문 + 법령명 가림 − 구어체 raw, McNemar, 음수는 구어체 쪽이 높음):**

| 방식 | T1 (200) | T3 (174) | T7 (119, 기술 통계) |
|---|---|---|---|
| graph | −0.035 [−0.080, +0.010] p=0.2100 | −0.023 [−0.069, +0.023] p=0.4807 | −0.084 [−0.143, −0.025] |
| vector | −0.045 [−0.095, +0.005] p=0.1078 | −0.017 [−0.052, +0.017] p=0.5078 | −0.151 [−0.218, −0.084] |
| hybrid | **−0.080 [−0.135, −0.025] p=0.0052** | −0.017 [−0.075, +0.040] p=0.7011 | −0.084 [−0.160, −0.017] |

- 말투가 바뀌어 떨어진 경우는 검출되지 않았다. 유의한 것은 hybrid T1 하나이고, 구어체 쪽이 높은 방향이다.
- **헤드라인 입력(조문 가림)과의 참고 차이**(298행 "참고", `robust_headline_ref.json`, 같은 옵션 · 22 버전): graph T1 −0.015 p=0.7111 · T3 +0.029 p=0.3833, vector T1 −0.035 p=0.2295 · T3 +0.017 p=0.5488, hybrid T1 −0.065 [−0.120, −0.010] p=0.0294(라벨 오류 상한 안) · T3 −0.029 p=0.4049. T7은 graph −0.076 · vector −0.118 · hybrid −0.084다.
- 같은 옵션으로 기존 `robust.json`이 그대로 재현됨을 먼저 확인했다.

**제외 내역(PREREG 195 · 196행):**

| 제외 문항 | 코드 | 수 |
|---|---|---|
| T3 021 · 067 · 074 · 102 | resolve | 4 |
| T3 138 | answer | 1 |
| T3 156 | source_typo | 1 |
| T3 058 | 빈 정답 | 1 |
| 구어체 T7 046 · 060 | answer_broken(구어체 짝만) | 2 |

- 코드는 `eval/label_audit_errors.csv` · `eval/colloquial_errors.csv`에서 제외 id로 읽는다.
  - `par_unit`(따로 세는 코드)은 제외 사유가 아니라 거른다.
  - 빈 정답(JSON `answer_empty`)은 오류 코드와 상관없이 먼저 센다. `058`은 오류 파일에도 v1 resolve로 남아 있다.
  - 한 문항이 여러 판정 버전에 있으면 최신 판정으로 한 번만 센다. `156`은 v1 resolve → 재생성 1 source_typo다.
- 이 제외는 이 절의 모든 검색 · 답변 표에 똑같이 적용된다(PREREG 196행). 각 표의 n은 제외 뒤 값이다.
- 공문서 제외는 T3 7문항이다(틀림 판정 6 + 빈 정답 1). 구어체 짝(`:c`)도 함께 빠져, 구어체 제외는 T3 7 + T7 2 = 9다.
- JSON의 "옮긴 7 / 못 옮긴 5"는 **판정 행 수**다(v1 · 재생성 1 판정 틀림 12행 중 v1-r1로 옮겨진 7행). 문항 수와 다르다. 구어체 검수는 옮긴 2 / 못 옮긴 0이다.

### Text2Cypher test (결과 일치, 450문항 + 거절 150)

| 행 | 전체 | T2 | T4-M1 | T4-M2 | T4-M3 | T4-M4 | T6 | 학습한 의도 | held-out 의도 | 거절 |
|---|---|---|---|---|---|---|---|---|---|---|
| 4B 공문서 | 0.527 | 0.655 | 0.400 | 0.700 | 0.000 | 0.033 | 0.780 | 0.638 | 0.013 | 0.720 |
| 8B 공문서 | 0.551 | 0.660 | 0.333 | 0.767 | 0.020 | 0.067 | 0.940 | 0.662 | 0.037 | 0.780 |
| 4B 구어체(주장, 정규화) | 0.407 | 0.525 | 0.233 | 0.483 | 0.000 | 0.033 | 0.680 | 0.492 | 0.013 | 0.627 |
| 4B 구어체 raw(보조) | 0.176 | 0.110 | 0.100 | 0.467 | 0.000 | 0.067 | 0.420 | 0.208 | 0.025 | 0.727 |
| 8B 구어체 | 0.260 | 0.220 | 0.250 | 0.500 | 0.000 | 0.033 | 0.540 | 0.314 | 0.013 | 0.707 |

- 4B − 8B 공문서 전체 −0.024 [−0.053, +0.004] p=0.1439, 유의한 차이를 검출하지 못함. T6 −0.160 p=0.0078 · 거절 −0.060 p=0.0490은 8B가 높다.
- 4B − 8B 구어체 전체 +0.147 [+0.109, +0.187] p<0.0001(주로 T2 +0.305). 거절은 −0.080 p=0.0118.
- 4B 구어체 정규화 − raw 전체 +0.231 [+0.189, +0.276] p<0.0001(T2 +0.415, T6 +0.260), 거절은 −0.100 p=0.0041로 정규화 입력 쪽이 낮다. PREREG 299행이 짚은 위험(범위 밖 질문이 행정 용어로 바뀌어 거절 판정이 달라짐)과 같은 방향이며, 원인은 확인하지 않았다.
- 실행 상태: 4B 공문서 syntax_error 28, 8B 39 · truncated 3. `score_cypher.py` 출력의 "채택 조건" · "하한" 값은 3주차 어댑터 · 양자화 판정용이라 여기에는 해당하지 않는다. 8B 보조 비교(핵심 성과 1)는 3주차 어댑터 B 4B vs 8B로 하며, 위 베이스 4B vs 8B는 그 표에 함께 둔다(PREREG 347행).

### 답변 test (정답 근거 인용률, 앞 5개 인용)

**공문서 + 거절(짝 847, 짝에서 뺀 문항 0, 재시도 0):**

| 유형 (n) | 4B graph | 4B vector | 4B hybrid | 8B | API |
|---|---|---|---|---|---|
| T1 (200) | 0.295 | 0.075 | 0.155 | 0.295 | 0.315 |
| T3 (176) | 0.330 | 0.170 | 0.227 | 0.415 | 0.193 |
| T2 양성 (150) | 0.927 | 1.000 | 1.000 | 0.973 | 1.000 |
| T4-M1 (60) | 0.617 | 0.417 | 0.483 | 0.617 | 0.867 |
| T4-M2 (60) | 0.133 | 0.050 | 0.017 | 0.183 | 0.200 |
| T4-M3 (50) | 0.520 | 0.660 | 0.620 | 0.740 | 0.060 |
| T4-M4 (30) | 0.367 | 0.300 | 0.267 | 0.600 | 0.667 |
| T7 (121, 기술 통계) | 0.529 | 0.322 | 0.405 | 0.512 | 0.446 |

- 상태: 4B graph truncated 1, vector 4, hybrid 1, 8B · API 0. 입력: 4B는 검색 방식마다 자기 파이프라인 실행(경로 분류 → 검색 → 서브그래프), 8B · API는 4B graph 기록에서 내보낸 서브그래프 파일(AMENDMENTS 18 (1))이라 8B · API · 4B graph가 같은 문서 위에 있다.
- 검색 방식별 4B 답변: graph − vector T1 +0.220 [+0.160, +0.280] · T3 +0.159 [+0.097, +0.222](둘 다 p<0.0001), hybrid − vector T1 +0.080 p=0.0001 · T3 +0.057 p=0.0063(라벨 오류 상한 안), graph − hybrid T1 +0.140 p<0.0001 · T3 +0.102 p=0.0021(라벨 오류 상한 안). T2는 graph − vector −0.073 [−0.113, −0.033] p=0.0010(graph가 낮음).
- 4B graph − 8B: T1 +0.000 p=1.0(유의한 차이를 검출하지 못함), T3 −0.085 [−0.136, −0.040] p=0.0007(라벨 오류 상한 안), T4-M3 −0.220 p=0.0074, T4-M4 −0.233 p=0.0391, T2 −0.047 p=0.0923.
- **API 대비 비율(전체):** 4B 1.036 [0.974, 1.105] · 8B 1.142 [1.075, 1.215], n 847. API 최종 실패 · 정책 거절 · 잘림이 0이라 S1 · S2는 기본 행과 같다. 인용 정밀도(같은 짝, 중립 3 제외 844): 4B 0.393 vs API 0.308.
- 보조 지표(4B graph · 8B · API): 거절 세트 거절 정확도 0.660 · 0.660 · **1.000**, T6 숫자 0.82 · 0.82 · 0.86, T2 음성 판정 0.84 · 0.90 · 0.94, 근거 없는 주장 비율 T1 2.1% · 1.2% · 0%, T3 5.4% · 1.1% · 0%. 항 보조 지표 합산 T1 0.109 · 0.102 · 0.252, T3 0.178 · 0.215 · 0.196.

**구어체(주장 행 서브그래프 + 원래 구어체 질문, 짝 842, 뺀 문항 0, AMENDMENTS 22 뒤 `after22/`):**

| 유형 (n) | 4B graph | 4B raw(보조) | 8B | API |
|---|---|---|---|---|
| T1 (200) | 0.350 | 0.325 | 0.320 | 0.210 |
| T3 (174) | 0.287 | 0.259 | 0.345 | 0.126 |
| T2 양성 (150) | 0.893 | 0.853 | 0.973 | 1.000 |
| T4-M1 / M2 / M3 | 0.567 / 0.150 / 0.480 | 0.517 / 0.133 / 0.540 | 0.583 / 0.183 / 0.600 | 0.850 / 0.133 / 0.000 |
| T4-M4 (29) | 0.586 | 0.552 | 0.724 | 0.621 |
| T7 (119, 기술 통계) | 0.521 | 0.555 | 0.529 | 0.496 |

- **API 대비 비율(전체, n 842):** 4B 1.143 [1.069, 1.223] · 8B 1.229 [1.154, 1.311].
  - API 실패 · 정책 거절 · 잘림이 0이라 S1 · S2는 기본 행과 같다.
  - 수정 전 값(T4-M4가 빠진 n 813: 4B 1.154 · 8B 1.232)은 쓰지 않는다.
- **T4-M4**
  - API 오거절률 0.310(4B · 8B 0)
  - 4B − 8B −0.138 [−0.276, −0.034] p=0.1250, 4B 주장 − raw +0.034 p=1.0. 둘 다 유의한 차이를 검출하지 못함.
  - 상태: 4B graph truncated 1(M4 문항)이 더해져 구어체 4B graph truncated는 모두 4다.
- 4B − 8B: T3 −0.057 p=0.0309(라벨 오류 상한 안), T2 −0.080 p=0.0075, T1 +0.030 p=0.1460. 4B 주장 − raw: 모든 유형에서 유의한 차이를 검출하지 못함.
- 보조: 거절 정확도 0.607 · 8B 0.627 · API 1.000, T6 숫자 0.66 · 0.66 · 0.66, T2 음성 판정 0.66 · 0.56 · 0.78.

**API가 천장 역할을 하지 못함(해석 메모, 규칙 변경 없음):** API는 일반 문항에서도 `refuse=true`로 답한 비율이 높았다(오거절률 공문서 T1 0.350 · T3 0.715 · T4-M3 0.940, 구어체 T1 0.545 · T3 0.799 · T4-M3 1.000, 4B · 8B는 0.00 ~ 0.06). PREREG 335행대로 모델의 답이라 오답으로 채점했고, 그 결과 로컬 ÷ API 비율이 1을 넘는다. API는 거절 세트 정확도 1.000 · 근거 없는 주장 0으로 가장 보수적이었다. 보고서에 한계로 적고, 4주차 핵심 성과 3(API 대비 비율) 해석에도 같은 점을 적는다.

### 처음 채점에 없던 PREREG 보고 항목 (12-06 ~ 12-07 채움, AMENDMENTS 20 · 21 뒤)
처음 채점 때 세 항목이 빠져 있었다: 최빈 조문 기준선 행(PREREG 300행), "시스템" 행(294행), 그래프 적중 귀속(306~308행). 세 항목 모두 위 검색 · Text2Cypher · 답변 test 점수를 본 뒤에 방법을 AMENDMENTS에 먼저 고정했다. 그다음 처음 실행 · 계산했다(20 · 21 본문에 이 순서를 적음). 셋 다 기술 통계 · 설명용 보조 정보이고, 검색 방식과의 McNemar는 사전 등록된 주장이 아니라 하지 않는다.

**최빈 조문 기준선 행(AMENDMENTS 20, config 27a83c74ce8d, 실행 커밋 5437ab9 · 미커밋 0, 헤드라인 1행):** 유형마다 평가용 그래프에서 가장 많이 근거가 된 조문 5개를 모든 문항에 똑같이 낸다(질문을 읽지 않음). 결과 `data/runs/score_test/retrieval_most_frequent.json`.

| 유형 (n) | 최빈 조문 | graph(헤드라인, 비교용) |
|---|---|---|
| T1 (200) | **0.470** [0.402, 0.539] (94) | 0.435 [0.368, 0.504] (87) |
| T3 (176) | 0.267 [0.207, 0.337] (47) | 0.574 [0.500, 0.645] (101) |
| T7 (121, 기술 통계) | **0.587** [0.498, 0.671] (71) | 0.554 [0.465, 0.639] (67) |
| T1 + T3 (376) | 0.375 [0.328, 0.425] | 0.500 |

- T1 · T7은 고정 목록의 점추정이 graph보다 높다. 처분 근거가 소수 조문(T1 `art:001805:36` · `:75` · `:37` 등)에 몰려 있다는 뜻이다. 순위 품질은 graph가 높다: T1 hit@1 0.100 vs 0.310, MRR@5 0.221 vs 0.357.
- T3는 고정 목록이 크게 낮다(0.267, vector와 같은 수준).
- **보고 원칙(핵심 성과 2 동결 때 적용):** T1 헤드라인(① graph − vector +0.260) 바로 옆에 이 행을 둔다. 그리고 "T1 hit@5는 질문을 읽지 않는 고정 목록도 0.470을 얻는 지표"라고 한계로 적는다. T3 우위는 이 한계와 무관하다.

**"시스템" 행(AMENDMENTS 21, `scripts/system_row.py` e4a921919f4f):** 순위는 4B graph 답변 test 기록의 `subgraph_doc.units`, 곧 경로 분류 → (cypher면 Text2Cypher 근거 ID를 맨 앞에) → graph 검색으로 채운 앞 5개다(서브그래프 예산으로 본문이 잘리기 전 순위). refuse · 형식 오류는 빈 목록이다. 재구성과의 대조는 공문서 886 · 구어체 852 문항 모두 불일치 0이었다. 경로는 공문서 search 614 · cypher 268 · refuse 4, 구어체 search 584 · cypher 241 · refuse 27이었다. 결과는 `retrieval_system.json` · `after22/retrieval_system_colloquial.json`(AMENDMENTS 22 뒤 다시 채점, T4-M4 밖은 수정 전과 같음).

| 행 | T1 (200) | T3 | T7 (기술 통계) | T1 + T3 |
|---|---|---|---|---|
| 공문서 시스템 | 0.425 [0.359, 0.494] | 0.574 [0.500, 0.645] (176) | 0.554 | 0.495 |
| 공문서 graph 검색 | 0.435 | 0.574 | 0.554 | 0.500 |
| 구어체 주장 행 시스템 | 0.385 [0.320, 0.454] | 0.477 [0.404, 0.551] (174) | 0.571 | 0.428 |
| 구어체 주장 행 graph 검색 | 0.410 | 0.523 | 0.571 | 0.463 |

- 시스템 행이 graph 검색보다 낮은 문항은 모두 경로가 refuse라 빈 목록이 된 경우였다. 공문서 T1 2건, 구어체 T1 5건 · T3 8건이다. cypher 경로가 적중 여부를 바꾼 문항은 없었다. 이 분해는 사전 등록에 없는 설명용 확인이다.
- 구조 질의(공문서): T4-M1 0.750 · M2 0.233 · M3 0.940 · M4 0.767(graph 검색 0.717 · 0.217 · 0.940 · 0.700). T2 1.000. 구어체 시스템 행 T4-M4(n 29, AMENDMENTS 22 뒤) 0.690(graph 검색과 같음).

**그래프 적중 귀속(AMENDMENTS 21, `scripts/graph_attribution.py` 54a36b787e1c, 결과 `graph_attribution.json`):**
- **방법:** graph · hybrid 헤드라인 T1 · T3 적중마다, 앞 5개에서 처음 나온 정답 조문에 최소 홉으로 닿은 시작 노드의 분류를 센다. 동률이면 모두 센다.
- **확인:** 시작 노드를 다시 만들어 돌린 순위가 기록과 376문항 모두 같았다. 적중 수도 위 채점과 같다(graph T1 87 · T3 101, hybrid T1 77 · T3 75).

| 분류 | graph T1 (87) | graph T3 (101) | graph 합산 (188) | hybrid T1 (77) | hybrid T3 (75) | hybrid 합산 (152) |
|---|---|---|---|---|---|---|
| 처분 · 판례 포함 / 하나로만 | 72.4% / 54.0% | 68.3% / 57.4% | 70.2% / 55.9% | 67.5% / 58.4% | 50.7% / 46.7% | 59.2% / 52.6% |
| 조문 포함 / 하나로만 | 36.8% / 25.3% | 35.6% / 29.7% | 36.2% / 27.7% | 33.8% / 28.6% | 48.0% / 46.7% | 40.8% / 37.5% |
| 기타 포함 | 13.8% | 7.9% | 10.6% | 7.8% | 4.0% | 5.9% |
| 법령 · 법령(가중 끔) | 0 · 0 | 0 · 0 | 0 · 0 | 0 · 0 | 0 · 0 | 0 · 0 |
| 벡터 순위만 | — | — | — | 2 | 1 | 3 (2.0%) |
| 최소 홉 0 / 1 / 2 | 17 / 70 / 0 | 28 / 73 / 0 | 45 / 143 / 0 | 18 / 55 / 2 | 34 / 39 / 1 | 52 / 94 / 3 |

- **법령 0은 측정으로 얻은 값이 아니라 설정 구조에서 정해지는 값이다.** `expand_law_start: false`라 Law 시작 노드는 넓혀지지 않는다. Law는 순위에 오르는 근거 종류도 아니어서 가중치와 무관하게 순위에 기여하지 않는다. "법령명 단서가 도움이 안 됐다"는 뜻이 아니다. 법령명 단서의 이득은 가림 보조 행의 헤드라인 − 조문 + 법령명 가림 차이가 잰다: graph T1 +0.020 · T3 +0.051.
- **처분 · 판례 경로:** 그래프 적중의 주된 경로다. graph 적중의 70%가 이 경로를 포함하고, 56%는 이 경로로만 닿았다.
- **조문 분류의 출처:** 모두 벡터로 잡힌 Article · Paragraph에서 왔다. 헤드라인 입력이 조문 번호를 가려서 질문 속 조문 시작 노드는 없었다. 홉 0(벡터가 정답 조문을 직접 잡음)은 처분 경로가 1홉으로 닿아도 "조문"으로만 센다.
- **기타 분류의 출처:** 성분은 없었고 모두 벡터 시작 노드였다. graph 합산 기준 해석례 12 · 고시 조문 5 · 심판 4다.
- **세부(graph 합산, 시작 노드 라벨):** Case 76 · Disposition 60 · Article 48 · Paragraph 41.

### 라벨 오류 상한 적용 (동결 기준, 2026-12-07)

PREREG 176행은 "오류율 신뢰구간 상한보다 작은 차이는 주장하지 않는다"고 정했다. 상한을 무엇과 비교할지는 결과를 본 뒤(12-07 E-17 검토) 사용자가 정했고, AMENDMENTS 23에 고정한다.

- **기준:** 차이의 **점추정**을 상한과 비교한다. 구간 하한은 옆에 함께 적는다.
  - PREREG 177행 "목표 검출 차이 10%p를 주장할 수 있는 것은 0/50 또는 4/100 이하일 때"가 차이의 크기를 상한과 맞대는 읽기다.
  - test 전에 쓴 AMENDMENTS 14도 "T3 단독 헤드라인 차이 주장은 11.2%p 이상일 때만"이라고 적었다.
- **행별 상한**
  - 공문서: T1 7.1%p(0/50), T3 11.2%p(5/100)
  - 구어체: T1 7.1, T3 11.2(바꿔 쓰기 검수 상한 7.1과 정답 라벨 상한 11.2 중 큰 값)
  - 합산 보조: 11.2. PREREG가 정하지 않아 큰 값을 쓴다.
- **헤드라인 · 구어체 주장 행**(%p, 차이 [구간])

  | 비교 | 상한 | 공문서 | 통과 | 구어체 | 통과 |
  |---|---|---|---|---|---|
  | T1 ① graph − vector | 7.1 | +26.0 [19.5, 33.0] | 예(하한도) | +20.0 [13.0, 27.0] | 예(하한도) |
  | T1 ② hybrid − vector | 7.1 | +21.0 [15.5, 27.0] | 예(하한도) | +17.5 [11.5, 23.5] | 예(하한도) |
  | T1 ③ graph − hybrid | 7.1 | +5.0 [0.0, 10.0] p=0.0755 | 유의하지 않음 | +2.5 [−2.5, 7.5] p=0.4421 | 유의하지 않음 |
  | T3 ① | 11.2 | +30.7 [23.3, 38.1] | 예(하한도) | +30.5 [23.6, 37.9] | 예(하한도) |
  | T3 ② | 11.2 | +15.9 [10.2, 21.6] | 예(하한은 아래) | +14.9 [9.8, 20.7] | 예(하한은 아래) |
  | T3 ③ | 11.2 | +14.8 [9.7, 20.5] | 예(하한은 아래) | +15.5 [9.8, 21.3] | 예(하한은 아래) |
  | 합산 ① | 11.2 | +28.2 [23.1, 33.2] | 예(하한도) | +24.9 [19.8, 30.2] | 예(하한도) |
  | 합산 ② | 11.2 | +18.6 [14.6, 22.9] | 예(하한도) | +16.3 [12.3, 20.6] | 예(하한도) |
  | 합산 ③ | 11.2 | +9.6 [5.9, 13.3] | **상한 안** | +8.6 [4.8, 12.6] | **상한 안** |

- **"라벨 오류 상한 안" 11건:** 검색 · 답변 · 말투 강건성 결과 JSON을 스크립트로 모두 훑어 뽑았다. 조건은 p < 0.05이면서 |차이| < 상한(T1 7.1, T3 · 합산 11.2)이다. 이 비교들은 유의하지만 "라벨 오류 상한 안"을 붙이고 "낫다"로 쓰지 않는다.
  - T7은 검정하지 않아 대상이 아니다.
  - Text2Cypher는 정답이 템플릿 결과라 라벨 검수 상한 대상이 아니다. 구어체 검수 상한 7.1%p 아래의 유의한 차이도 없다.

  | 결과 | 비교 | 차이 (%p) |
  |---|---|---|
  | 검색 헤드라인 | graph − hybrid 합산 | +9.6 |
  | 법령명 가림 보조 행 | graph − hybrid T3 · 합산 | +8.5 · +6.4 |
  | 구어체 주장 행 | graph − hybrid 합산 | +8.6 |
  | 구어체 raw 보조 행 | graph − hybrid T3 · 합산 | +9.2 · +4.3 |
  | 답변 공문서 | hybrid − vector T3 · graph − hybrid T3 · 4B − 8B T3 | +5.7 · +10.2 · −8.5 |
  | 답변 구어체 | 4B − 8B T3 | −5.7 |
  | 말투 강건성 헤드라인 입력 참고값 | hybrid T1(공문서 − 구어체) | −6.5 |

- **고정 문구:** 유형별 결과는 미리 정한 개별 가설이며, 유형 간 다중 비교 보정은 하지 않았다(PREREG 310행). 보고서 · 덱의 헤드라인은 T1 · T3 결과를 늘 나란히 적는다.
