# 4주차 작업 메모 (최종 실행 · 핵심 성과 3 · 서빙 · 번들 · 포트폴리오)

PLAN "4주차 실행 플랜 (일자별, 43차)"과 AMENDMENTS 28 ~ 30이 "week4-notes에 적는다"고 한 것을 모은다. 단계별 검토 항목과 통과 기준은 `docs/week4-checks.md`. 건수 · 해시 · 시간만 적고 질문 · 답변 · 처분 위반 문구 같은 문장은 적지 않는다.

## 0. 실제 날짜

- 12-14: 4주차 일정 재수립(PLAN 42 · 43차), AMENDMENTS 28 초안(`docs/amend-draft-final-pipeline-20261214.md`) · 최종 실행 설정 `answer_q5_final_test.yaml` · API 설정 `answer_api_final_test.yaml` · 정규화 설정 테스트 규칙 넓힘. pytest(Docker 꺼짐) 868 통과 · 24 건너뜀, prereg check 통과

## 1. 최종 로컬 실행 (AMENDMENTS 28)

**기록 전 확인(12-14):**
- pytest(Neo4j 켬): 890 통과 · 2 건너뜀
- G0
  - 1: porcelain 0줄
  - 2: AMENDMENTS 27항목
  - 3: 빠진 파일 0
  - 4: 평가용 그래프 노드 46,975 · 엣지 89,292, 결과 해시 `e7e6810aa821`
  - 5: prereg check 통과
  - 6: 정규화 `--report` 1,102 중 캐시 0
- 기록: AMENDMENTS 28(kind rule, `at` 2026-12-14T06:46:04Z, `new_hashes` 30개)
- 커밋: 초안 커밋 `a3b7203`, 기록 커밋 `0be716f`
- 기록 뒤 test 가드 통과, check 통과

**서버(시간은 KST):**
- llama-server
  - 모델: Q5_K_M(`qwen3-4b-Q5_K_M.gguf` sha `28696206529a`), b11913
  - 인자: `-c 8192 -fa on -ctk q8_0 -ctv q8_0 -np 1 -ngl 99 -lv 4`, 8082번 포트
  - 로그: utf-8 `server.log`
  - 상태: 37/37층, `server_starts` 1(세 행 끝난 뒤에도 1)
- 임베딩 서버: `embed_server.py` 8083(mfds-train, CPU)
- GPU: 기동 전 다른 앱이 1,437MiB를 쓰고 있었다. 기동 뒤 4,994 / 6,144MiB
- 두 서버는 세 행이 끝난 뒤(19:15쯤) 내렸다.

**정규화 사전 채움(Q5, R1):** 15:51 ~ 16:08(17분, 캐시 파일 시각 기준)
- 채움 1,102, 서버 오류 0
- `--report`: 캐시 1,102 · 없음 0 · 폴백 0(0.0%)
- `--verify-config`: 1,102 성공, CacheMiss 0
- week2-notes의 추정치는 0.5 ~ 0.9시간이었다.

**세 행(`answer_q5_final_test.yaml` 807021466cf9, 커밋 `0be716f` · 미커밋 0, 시간은 KST, 문항당 평균 `t_sec`):**

| 행 | 시간 | 기록 | 상태 | 문항당 | 경로 search · cypher · refuse |
|---|---|---|---|---|---|
| main | 16:08 ~ 17:32 | 986 | ok 985 · truncated 1 | 5.10초 | 561 · 420 · 5 |
| 거절 | 17:32 ~ 17:40 | 150 | ok 149 · truncated 1 | 3.06초 | 62 · 14 · 74 |
| 구어체 | 17:40 ~ 19:15 | 1,102 | ok 1,100 · truncated 2 | 5.15초 | 634 · 374 · 94 |

- **세 행 공통**
  - 재시도 0, partial · stopped 없음, error 0이라 `--redo-errors`가 필요 없다.
  - meta: 모델 sha `28696206529a`, config sha `807021466cf9`, git_dirty 0
- **행별 서버 확인 json** `test_<행>.server_check.json`
  - 세 행 모두 `ok`: Q5 경로, n_ctx 8192, 슬롯 1, 37/37층, LoRA 없음, `server_starts` 1
  - `at`은 UTC로 적었고 세 행 모두 meta `started`보다 앞선다([Z6]).
  - `model_path`는 상대 경로(`models\qwen3-4b\qwen3-4b-Q5_K_M.gguf`)로 남았다. 3주차는 절대 경로였다. 판정은 `resolve()` 비교라 영향이 없다.
- **`truncated` id:** PREREG 4-6대로 모델의 답(오답)이다.
  - main `test:t3:052`
  - 거절 `test:refusal:out_of_scope:043`
  - 구어체 `test:m3_pair_and_age:005:c` · `test:t3:093:c`
- **GPU 실측 합계:** 사전 채움 0.28시간 + 세 행 3.12시간 = 약 3.4시간
  - 플랜 추정치 약 3.5 ~ 3.9시간보다 조금 짧다. 사전 채움이 추정(0.5 ~ 0.9시간)보다 빨랐기 때문이다.
  - 2주차 Q4 세 행은 2.7시간이었다.
  - 문항당 시간은 Q4 대비 약 1.15배(main 4.44 → 5.10초)로, 플랜의 ×1.1 보정과 비슷하다.
- **경로 분포가 2주차 Q4 기록과 다르다.** Q4 기록은 18 서브그래프 파일(main 614 · 368 · 4, 거절 80 · 0 · 70, 구어체 670 · 335 · 97)이다.
  - Q5는 Cypher로 보내는 문항이 main +52, 구어체 +39 늘었다.
  - 거절 세트에서도 14문항이 Cypher로 갔다(Q4는 0).
  - API는 이 분류를 그대로 물려받는다(17 (5) 한계와 같음). 29 초안과 핵심 성과 3 해석에 적는다.

**서브그래프 export · verify(`--amendment 28`, `data/runs/subgraph/answer_q5_final/`):**
- 세 파일 모두 verify 같음, doc_status ok가 전체 건수와 같음

| 파일 | 줄 | sha256 |
|---|---|---|
| `test_main.jsonl` | 986 | `da83da840dad45b8e3410bacfff5412a4c6abeb6c915b1b9170e3fb6a6e7f099` |
| `test_refusal.jsonl` | 150 | `2a1b7f8b8e769d442c78d950a3f8a5531ec42d2b78189a416ec745e4763e9286` |
| `test_colloquial.jsonl` | 1,102 | `ab811bbb027ee1649b341004da0e4181b8d850c3ca1607448331fabcdac1cda0` |

## 2. 핵심 성과 3 (AMENDMENTS 29 · 30)

**판단 기록(12-15, [J1]):**
- 로컬 실행 종료: 12-14 19:14 KST(구어체 meta `finished` 10:14:42 UTC). 1절의 "19:15쯤"은 서버를 내린 시각이다.
- API 배치: 그날 안에 끝낼 수 있다고 본다. 2주차 배치 3개(2,238건)는 제출 8분 뒤에 모두 끝났다.
- 표준 요금: 바꾸지 않았다(해당 없음). 로컬 실행이 늦지 않았고, `WINDOW`를 바꾸면 `api_answer_batch.py` 해시가 깨진다.
- 재적재: 미루지 않았다. 예정대로 12-15 밤이며, 이 줄을 쓴 시점에는 아직 하지 않았다.

**29 초안:** `docs/amend-draft-final-api-20261215.md`(아직 기록 전)

**요청 dry-run(12-15, 저장소 밖, API 호출 없음):** `api_answer_batch.prepare`를 가드만 빼고 불렀다. 실제 prepare의 sha256이 아래와 같아야 제출한다.

| set | 요청 | 메시지 글자 | `requests.jsonl` sha256 |
|---|---|---|---|
| main | 986 | 4,279,710 | `68625196c0498258f4e324f2acac26d4fb27ce6c07331e6521e1e6e106cdef36` |
| 거절 | 150 | 393,983 | `90162ccf2d9a75495b5640c9a29c425e7439ab4d63674f6a5a6f7a627c30eb23` |
| 구어체 | 1,102 | 4,408,067 | `208c3ebd82eb1d3341c63eb420bb230dbceb177fa87eb46e0b6242c3f4af731a` |

- 상속 0. 글자 합 9,081,760자로 2주차 9,097,225자의 0.9983배다(같은 방법으로 2주차 파일을 세면 9,097,225자가 그대로 나온다).
- 한도 추정: 약 7.05달러, 출력 2배 가정 약 8.65달러. 남은 크레딧 추정 약 36.00의 절반(약 18) 안이다. 제출 직전에 콘솔 값을 다시 본다.

## 3. 시연용 그래프 재적재 · full 색인

## 4. 서빙 · 부하 측정 · 어댑터 교체 시연

## 5. 오프라인 번들 · 증거

## 6. README · 데모 영상 · 덱

## 7. 한계
