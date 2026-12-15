# 4주차 검토용 테스트 리스트

PLAN "4주차 실행 플랜 (일자별, 43차)"이 계획대로 구현 · 실행됐는지 검토할 때 쓴다. 날짜 · 순서대로 놓았으니 단계를 마칠 때 해당 묶음을 체크한다.

- **형식:** `- [ ] [ID] 항목 — 합격 기준 — 증거(파일 경로나 명령 출력) — 확인자`. 확인자는 **나**(Claude) 또는 **사용자**. 다른 항목은 이 `[ID]`로만 가리킨다.
- **ID 머리글자:** Z 무효 항목, P 준비 · 28, L 밤 로컬 실행, J 판단 시점, A 서브그래프 · 29 · API, K 핵심 성과 3 · 30, DQ 데모 질문, G 재적재, V 서빙, B compose · 번들, M README · 덱 · 영상, F 마감. 다른 이름과 겹치지 않게 S+숫자(민감도 행 `S1` · `S2`), R+숫자(PLAN 규칙 R1 ~ R4), D+숫자(4주차 작업 단위 D1 ~ D5)는 쓰지 않는다. 28 초안의 게이트 `G0`는 그 문서 안의 이름이다.
- **실행 환경:** PowerShell, 저장소 루트, `mfds-graphrag` 환경의 파이썬, `$env:PYTHONIOENCODING='utf-8'`. 그래프를 보는 항목은 Docker Desktop · Neo4j를 켠다.
- **체크는 test 실행 · API prepare 도중에 하지 않는다.** 이 파일은 git 추적 파일이라, 고치면 작업 트리가 dirty가 되어 가드가 다음 행을 막는다(R4). 실행 중 값은 git 밖(`data/runs/` 아래 메모)에 적어 두고, 실행이 끝난 뒤 옮긴다.
- 실패한 항목은 다음 단계로 넘어가기 전에 사용자에게 알린다.

## 0. 결과를 무효로 만드는 항목 (해당 시점마다 먼저 확인)

12-15 재적재 뒤 다시 확인: [Z1] ~ [Z8] 모두 통과. [Z1] · [Z4] · [Z6]은 적용 기간(test 실행 · prepare · 30 기록 전)이 끝나 체크했다. **[Z2] · [Z3] · [Z5]는 서빙 작업과 마감([V1] · [F5])에서 다시 보므로 열어 둔다.**

- [x] **[Z1] 가드 전 clean (R4)** — test 실행 행마다 · API `prepare` 직전 `git status --porcelain` 출력 없음. 실행 뒤에는 meta `git_dirty` 0([L7] · [A9]) — 명령 출력 · meta — 나
- [ ] **[Z2] 동결 해시 그대로 (R2 · R3)** — test 가드와 같은 검사가 두 설정 모두 통과: `freeze_hashes`(설정 · 프롬프트 · 채점 코드 · `hash_files` 전부, `eval_index.*` 포함)의 앞 12자가 각 설정의 `frozen_amendment` 항목에 모두 있음. 28 기록 뒤에는 최종 설정, 29 기록 뒤에는 두 설정 — 아래 두 명령이 각각 `ok`를 출력(멈추면 실패) — 나
  ```
  python -c "import sys,yaml,pathlib; sys.path.insert(0,'eval'); import run; p=sys.argv[1]; c=yaml.safe_load(open(p,encoding='utf-8')); run.test_guard(c['system'], pathlib.Path(p), c, 0); print(p,'ok')" configs/run/answer_q5_final_test.yaml
  python -c "import sys,yaml,pathlib; sys.path.insert(0,'eval'); import run; p=sys.argv[1]; c=yaml.safe_load(open(p,encoding='utf-8')); run.test_guard(c['system'], pathlib.Path(p), c, 0); print(p,'ok')" configs/run/answer_api_final_test.yaml
  ```
- [ ] **[Z3] eval_* sha 그대로 (R3)** — `eval_index.json` `ee0daf6051e3` · `eval_index.npy` `e94580a90780` · `eval_texts.jsonl` `65b9f0e9e80e`(17 기록 값) — `python -c "import sys,pathlib; sys.path.insert(0,'eval'); import prereg; print({f: prereg.sha256(pathlib.Path('data/cache/embed/'+f))[:12] for f in ['eval_index.json','eval_index.npy','eval_texts.jsonl']})"` — 나
- [x] **[Z4] 해시 대상 파일을 고친 커밋 없음 (R2)** — 30 기록 전까지 `changed: 0`. 대상은 손으로 적지 않고 AMENDMENTS 17 · 18 · 28 · 29의 `new_hashes` 키와 네 설정 파일 · 그 `hash_files`에서 뽑는다(12-14 기준 43개, `scripts/subgraph_file.py` 포함) — `python -c "import sys,yaml,subprocess; sys.path.insert(0,'eval'); import prereg; E={e['id']:e for e in prereg.amendments_entries()}; ks=set(); [ks.update((E[i].get('new_hashes') or {}).keys()) for i in (17,18,28,29) if i in E]; cs=['configs/run/answer_4b_graph_test.yaml','configs/run/answer_api_test.yaml','configs/run/answer_q5_final_test.yaml','configs/run/answer_api_final_test.yaml']; [ks.update([c,*(yaml.safe_load(open(c,encoding='utf-8')).get('hash_files') or [])]) for c in cs]; r=subprocess.run(['git','diff','--name-only',sys.argv[1],'HEAD','--',*sorted(ks)],capture_output=True,text=True).stdout; print(len(ks), 'changed:', r.split() or 0)" <28 기록 커밋>` — 나
- [ ] **[Z5] 잠금 파일 그대로** — `python eval/prereg.py check` 종료 코드 0, "기록 없는 변경" 0줄. **이 명령은 잠금 대상(PREREG · 평가셋 생성 코드 · refs · ingredients · disposition · collect/dur · schema)과 `prereg.py`만 본다.** 파이프라인 · 설정 · 색인은 [Z2] · [Z4]가 본다 — 명령 출력 — 나
- [x] **[Z6] 서버 확인 ok 전에는 행을 돌리지 않음** — 행마다 `test_<행>.server_check.json`이 `ok: true`이고 그 `at`이 그 행 meta `started`보다 앞섬. 글자로 비교하지 않고 시각으로 바꿔 비교한다: 28 초안은 `at`을 UTC(`+00:00`)로 쓰고 meta `started`도 UTC다. 시간대 없는 `at`(3주차 형식)은 KST(+09:00)로 읽는다 — `python -c "import json,datetime as d; K=d.timezone(d.timedelta(hours=9)); t=lambda s: (lambda x: x if x.tzinfo else x.replace(tzinfo=K))(d.datetime.fromisoformat(s)); [print(r, (c:=json.load(open(f'data/runs/answer_q5_final/test_{r}.server_check.json',encoding='utf-8')))['ok'], t(c['at']) < t(json.load(open(f'data/runs/answer_q5_final/{m}.meta.json',encoding='utf-8'))['started'])) for r,m in [('main','test'),('refusal','test_refusal'),('colloquial','test_colloquial')]]"`가 세 줄 모두 `True True` — 나
- [x] **[Z7] 29 명령 = 실제 명령** — [K1] — 나
- [x] **[Z8] 재적재 전 평가용 그래프 보존** — `--wipe` 전에 [G1] · [G2] · [G3] · [G8] 통과 — 나

## 1. 12-14 낮: 문서화 · AMENDMENTS 28

**문서화 (커밋 1 전)**
- [x] [P1] PLAN 변경이 허용 범위 안 — `git diff -U0 f44c7db -- docs/PLAN.md`의 hunk가 다음 7개뿐: ① 일정표 12-14 ~ 12-21 행 6줄 교체 ② 4주차 표 D1 행(42차) ③ "4주차 실행 플랜" 새 절 추가(약 55줄) ④ 부록 D1 "구성"(42차) ⑤ 부록 D2 compose · 번들 두 줄(43차 embed) ⑥ 41차 "여유일 12-21" 줄 ⑦ 끝에 42 · 43차 추가 — diff 출력 — 나
- [x] [P2] 정정 표시는 원문을 지우지 않음 — ⑥은 옛 줄 전체가 새 줄 안에 그대로 있음: `python -c "import subprocess,re; d=subprocess.run(['git','diff','-U0','f44c7db','--','docs/PLAN.md'],capture_output=True,text=True,encoding='utf-8').stdout; [print(o[:40], o in n) for h in re.split(r'^@@.*\n',d,flags=re.M)[1:] for o,n in zip([l[1:].rstrip(chr(13)) for l in h.splitlines() if l.startswith('-')],[l[1:].rstrip(chr(13)) for l in h.splitlines() if l.startswith('+')]) if '주말까지 써서' in o]"`가 `True` 한 줄을 냄(일정표 12-21 행은 ①에 든 정상 교체라 대상 아님). 42차 "미정" 줄은 `Select-String -Path docs/PLAN.md -Pattern '43차에서 정함'` 줄에 "미정(D1 작업 전" 원문이 함께 있음 — 명령 출력 — 나
- [x] [P3] 저장소 새 문서가 있음 — `docs/week4-notes.md` · `docs/week4-checks.md` · `docs/amend-draft-final-pipeline-20261214.md` — `ls` — 나
- [x] [P4] vault 문서가 있음 — `wiki/dev-tasks/mfds-graphrag-week4-schedule-20261214.md` · `wiki/decisions/mfds-graphrag-w4d1-adapter-swap-demo-20261214.md`, index.md에 두 링크 — vault `ls` · `Select-String` — 나
- [x] [P5] vault log 형식 — 이번 작업 항목이 모두 `## [2026-12-14] save | …` 형식 — `Select-String -Path log.md -Pattern '^## \[2026-12-14\]'` — 나

**설정 · 테스트**
- [x] [P6] 최종 설정이 17과 세 값만 다름 — 머리 주석 3줄 외에 `model_file`(Q5) · `normalizer_model`(`28696206529a…`) · `frozen_amendment`(28)만 다름(6줄 바뀜) — `git diff --no-index configs/run/answer_4b_graph_test.yaml configs/run/answer_q5_final_test.yaml` — 나
- [x] [P7] API 설정이 18과 경로 · 번호만 다름 — 머리 주석 외에 서브그래프 경로 6줄(`answer_q5_final/`)과 `frozen_amendment`(29)만 다름 — `git diff --no-index configs/run/answer_api_test.yaml configs/run/answer_api_final_test.yaml` — 나
- [x] [P8] 정규화 모델이 Q5 (R1, PREREG 299행) — `True` — `python -c "import yaml,sys,pathlib; sys.path.insert(0,'eval'); import prereg; c=yaml.safe_load(open('configs/run/answer_q5_final_test.yaml',encoding='utf-8')); print(c['normalizer_model']==prereg.sha256(pathlib.Path(c['model_file'])))"` — 나
- [x] [P9] 정규화 설정 테스트 — 전부 통과(12-14: 15) — `python -m pytest tests/test_normalization_config.py -q` — 나
- [x] [P10] 넓힌 규칙이 실제로 잡아냄 — scratch 사본에서 `normalizer_model`을 Q8 sha로 바꾸면 `problems()`가 그 파일을 보고함(저장소에 파일을 남기지 않음) — 명령 출력 — 나

**28 기록**
- [x] [P11] 커밋 1 — 준비물 7개(PLAN · notes · checks · 초안 · 설정 두 개 · 테스트)가 커밋됨 — `git log -1 --stat` — 사용자
- [x] [P12] G0 0 ~ 6 — pytest 890 통과 · 2 건너뜀(Neo4j 켬), clean, 항목 수 27, G0-3 missing 0, 그래프 결과 해시 `e7e6810aa821` · G0-4 파일 모두 블록에 있음, check 통과, prefill `--report` 없음 1,102 — 28 초안 명령 출력 — 나
- [x] [P13] 블록 확정 — 사용자가 28 블록 문구를 확정함 — 대화 기록 — 사용자
- [x] [P14] 28 기록 — id 28, [Z2] 최종 설정 `ok`, `prereg check` 통과 — `amend` 출력 · [Z2] — 나
- [x] [P15] 커밋 2 뒤 clean — 출력 없음 — `git status --porcelain` — 사용자 · 나

## 2. 12-14 밤: 최종 로컬 실행

- [x] [L1] 서버 로그가 utf-8 — `True`(UTF-16 BOM 아님) — `python -c "b=open('data/runs/answer_q5_final/server.log','rb').read(2); print(b not in (b'\xff\xfe', b'\xfe\xff'))"` — 나
- [x] [L2] 정규화 채움 — 서버 모델 sha 대조로 멈추지 않음, 서버 오류 0 — 채움 명령 출력 — 나
- [x] [L3] 정규화 캐시 미스 0 — 성공 1,102 · CacheMiss 0 — `python scripts/prefill_normalize.py --verify-config configs/run/answer_q5_final_test.yaml --split test` — 나
- [x] [L4] 폴백 보고 — 폴백 건수 · 비율을 notes 1절에 적음(판정 아님) — `… --task answer --split test --report` · notes — 나
- [x] [L5] 행별 서버 확인 세 파일 — 모두 `ok: true`, `layers` ["37","37"], `server_starts` 1, `n_ctx` 8192, `total_slots` 1, `lora_adapters` [] — `data/runs/answer_q5_final/test_{main,refusal,colloquial}.server_check.json` — 나
- [x] [L6] 행 건수 · meta — 986 · 150 · 1,102, `partial` · `stopped` 거짓, `git_commit` = 커밋 2, `model_file_sha256` `28696206529a`, `config_sha256` `807021466cf9`, `split` test, `set` 맞음 — 아래 L-meta 출력 — 나
- [x] [L7] **실행 상태 분포 기록** — 행마다 `status_counts`(ok · truncated · format_error · error)와 `git_dirty` 0을 notes 1절에 적음. error 0이 재적재 시작 조건([G1]). `truncated` · `format_error`는 실행 오류가 아니라 오답이라 다시 돌리지 않음(PREREG 4-5, 2주차 4B는 main truncated 1 · 구어체 4) — L-meta 출력 · notes — 나
- [x] [L8] error가 있으면 — `--redo-errors`(최대 2회) 여부를 사용자와 정하고 재시도 수를 보고 — meta `redo` · `retries_total` · notes — 사용자 · 나
- [x] [L9] 소요 시간 — `started` · `finished`를 notes 1절에 적고 추정 약 3.5 ~ 4시간과 비교 — L-meta 출력 — 나

L-meta 명령(2주차 기록 `answer_4b_graph`에 대어 형식을 확인함):
```
python -c "import json; [print(r, (m:=json.load(open(f'data/runs/answer_q5_final/{r}.meta.json',encoding='utf-8')))['n_records'], m['status_counts'], m['partial'], m['stopped'], m['git_dirty'], m['git_commit'][:7], m['model_file_sha256'][:12], m['config_sha256'][:12], m['split'], m['set'], m['started'], m['finished']) for r in ['test','test_refusal','test_colloquial']]"
```

## 3. 12-15 아침: 판단 시점

- [x] [J1] 판단 기록 — 로컬 실행 종료 시각, API 배치를 그날 안에 끝낼 수 있는지 판단, 표준 요금으로 바꿨는지(PLAN 93행, Sol 약 +8달러), 재적재를 미뤘는지를 notes 2절에 적음 — notes — 나

## 4. 12-15 오전: 서브그래프 · AMENDMENTS 29 · API 배치

- [x] [A1] 서브그래프 내보내기 — 세 파일, 건수 = 986 · 150 · 1,102, **`doc_status` ok 수 = 전체 건수**(경로 분류 형식 오류로 문서가 없는 문항 0. 있으면 그 수를 29에 적음, 18과 같은 기준) — `subgraph_file.py export … --amendment 28` 출력 — 나
- [x] [A2] 서브그래프 검증 — 세 번 모두 통과 — `subgraph_file.py verify --file … --run … --amendment 28` — 나
- [x] [A3] 경로 일치 — [A1] 출력 경로 = `answer_api_final_test.yaml`의 `subgraph_files` · `hash_files` 세 경로 — 두 출력 비교 — 나
- [x] [A4] 29 블록 내용 — 서브그래프 sha256 · 건수 · doc_status 분포, API 설정 `--freeze-hashes` 전부(앞 12자), `--files`에 서브그래프 세 파일 · `scripts/subgraph_file.py` · `scripts/api_answer_batch.py`, **채점 명령 전문**(공문서 · 구어체, `--evalset eval/evalset/v1-r1 --m4-answers … --judgments … --ratio local:api`, 구어체 `--colloquial --colloquial-judgments eval/colloquial_judgments.csv`)이 API 결과를 보기 전에 들어 있음 — 29 초안 — 나
- [x] [A5] 29 기록 — G0 통과, id 29, [Z2] 두 설정 `ok`, `prereg check` 통과, 커밋 뒤 clean — `amend` 출력 · [Z2] — 나 · 사용자
- [x] [A6] **한도 확인** — 콘솔 남은 크레딧 ≥ 추정치 × 2(추정치는 2주차 실측 2,238건을 기준으로 계산. 약 7.06달러는 캐시 쓰기 요금을 빠뜨린 값이라 약 8.38달러로 정정해 다시 판정함), 콘솔 값 · 추정치 · 판단을 `docs/api-cost.md` "지출 기록"에 한 줄로 적음 — 콘솔(사용자) · api-cost.md — 사용자 · 나
- [x] [A7] prepare 가드 통과 — 세 행 모두 test 가드로 멈추지 않음(가드가 해시 · clean을 함께 봄), `requests.jsonl` sha256을 api-cost · notes에 적음. `api/` · `ui/` 새 파일을 prepare 전에 만들었다면 이 가드가 dirty로 막았을 것이므로, 이 항목이 R4("prepare 뒤에 서빙 작업")의 증거다 — prepare 출력 — 나
- [x] [A8] 지출 기록 — 금액(토큰 × 단가) · 누적을 `docs/api-cost.md` "지출 기록"에 적음 — api-cost.md — 나
- [x] [A9] 배치 결과 — 2,238건, ok · truncated · format_error · policy_refusal · error 건수, 재시도 수, 응답 모델 `gpt-6.1-sol`, meta `git_dirty` 0 — `finish` 뒤 meta — 나

## 5. 12-15: 핵심 성과 3 · AMENDMENTS 30

- [x] [K1] **채점 명령 = 29 명령** — 실제 실행한 명령 문자열이 29 블록의 문자열과 같음(경로 · evalset · m4 · judgments · ratio · colloquial 인자) — 셸 기록과 블록을 `python -c`로 문자열 비교 — 나
- [x] [K2] 비율 행 구성 — 결과 JSON `api_ratio`에 `base` · `S1` · `S2`가 **공문서 · 구어체 둘 다** 있음, 각 ratio · lo · hi · n. 부트스트랩 시드 20261031 · 1만 회(PREREG 343행) — 채점 JSON — 나
- [x] [K3] 민감도 두 행 분리 — `S1` · `S2`가 따로 있음(PREREG 336행, 한 행에 섞지 않음) — 채점 JSON — 나
- [x] [K4] 빠진 문항 5% 규칙 — 유형별 · 전체 `dropped_share`, 한 유형 5% 초과면 그 유형은 기술 통계, 전체 5% 초과면 헤드라인도 기술 통계로 표시 — 채점 JSON · notes — 나
- [x] [K5] 구어체 n — 구어체 행 n(자동 검사 제외 · 검수 `틀림` 문항을 뺀 수)과 제외 수를 notes에 적음(PREREG 344행). 제외 문항이 2주차 구어체 채점과 같은지 비교 — 채점 JSON `colloquial_exclusions` — 나
- [x] [K6] 구어체 해석 — 운영 구성(정규화 Q5) 수치이고, 2주차 · 양자화 구어체 행과는 정규화 입력이 다르다고 적음(28 (2)) — notes 2절 — 나
- [x] [K7] 인용 정밀도 — 비율과 함께 보고 — 채점 JSON · notes — 나
- [x] [K8] API 오거절 해석 — week2-notes 540행 내용을 함께 적음 — notes 2절 — 나
- [x] [K9] 30 기록 — id 30 · kind output, 결과 파일 해시, `prereg check` 통과 — `amend` 출력 — 나 · 사용자

## 6. 12-15 밤: 재적재 · full 색인 · 백업 6

- [x] [DQ] **데모 질문 3개를 먼저 정함**(다단계는 재적재 전에 세 번 불합격해 바꿈, notes 3절 · `configs/demo_questions.yaml`) — 부록 D4대로 소비자 질문 2개(병용금기 · 건강기능식품 표시 · 광고) + 다단계 질문 1개(위임 추적)를 재적재 전에 notes 3절에 적음. **평가셋(dev · test · 거절 · 구어체) 문장이 아닌 새 문장.** 재적재 확인 · 오프라인 증거 · 영상에 같은 질문을 씀 — notes — 나 · 사용자
- [x] [G1] 시작 조건 — 로컬 세 행 error 0, 또는 다시 돌릴지 결정 끝([L7] · [L8]) — notes — 나
- [x] [G2] dump 전 그래프 — 결과 해시 `e7e6810aa821`, 노드 46,975 · 엣지 89,292(AMENDMENTS 13 · 16), 두 번 같음 — `python scripts/graph_hash.py --evalset eval/evalset/v1-r1 --content` 두 번(`--evalset` 기본값이 v1이라 꼭 붙임) — 나
- [x] [G3] dump — 파일 경로 · 크기 · sha256을 notes 3절과 PLAN 백업 표에 적음 — `docs/neo4j-dump.md` 절차 — 나
- [x] [G4] full 적재 — full 그래프의 노드 · 엣지 수 · 결과 해시 · 내용 해시를 notes 3절에 적음, 노드 > 46,975 · 엣지 > 89,292 — `graph_hash.py --evalset eval/evalset/v1-r1 --content` — 나
- [x] [G5] full 텍스트 · 색인 — `full_texts.jsonl` → `full_index.{npy,json}`, 색인 행 수(`uids` 길이) = 텍스트 줄 수(청크 포함)이고 평가용 47,005와 다름, sha256을 notes에 적음. `embed_texts`는 mfds-graphrag, `embed_index`는 mfds-train — `python -c "import json; print({n: len(json.load(open(f'data/cache/embed/{n}_index.json',encoding='utf-8'))['uids']) for n in ['eval','full']})"` — 나
- [x] [G6] eval_* 보존 — [Z3] 다시 — 명령 출력 — 나
- [x] [G7] 데모 질문 동작 — notes 3절에 적은 질문별 합격 조건(기대 근거 인용 포함)과 공통 조건을 만족. 못 미친 질문은 재적재 전 결과와 함께 적고 사용자가 정함 — 출력(문장은 notes에 남기지 않고 건수 · 근거 ID만) — 나
- [x] [G8] 백업 6 — `backup_manifest.py`에 세트 "6"(최종 실행 · 서브그래프 · API 결과(`answer_api_final/*.batch/` 포함) · 채점 결과 2개 · dump) 추가 → `python scripts/backup_manifest.py make 6 --tag <날짜>` → 외장 또는 Drive 복사 → `verify 6 <폴더> --tag <날짜>` 통과, 목록 파일 sha256을 PLAN 백업 표에 기록 — 명령 출력 · PLAN — 나 · 사용자

## 7. 12-15 ~ 16: 서빙 구현 · 측정

- [ ] [V1] 파이프라인을 고치지 않고 감쌈 (R2) — [Z2] · [Z4] 통과, `api/app.py`가 `mfds.pipeline`을 import만 함 — 코드 · 명령 출력 — 나
- [ ] [V2] full 색인으로 답함 (R3) — `api` 기동 로그에 불러온 색인 이름과 행 수가 남고, 그 행 수 = [G5]의 full 행 수 ≠ 47,005(평가용). `api/app.py`가 `ctx.cache["vindex"] = VectorIndex.load("full")`을 넣음 — 기동 로그 · 코드 — 나
- [ ] [V3] 서빙 설정 이름 — 이름에 `test`가 없음(`serve_*.yaml`), [P9] 계속 통과 — `ls` · pytest — 나
- [ ] [V4] 서빙 서버 인자 — `-np 2 -c 16384 --lora models\ft\adapter_b_a\lora-f16.gguf --lora-init-without-apply`, `/props` total_slots 2 — 스크립트 · `/props` — 나
- [ ] [V5] 감사 로그 다섯 칸 — 요청마다 시각 · 질문 · 경로 · 인용 근거 ID · 응답 시간이 모두 있음(빈 칸 0) — `python -c`로 jsonl 키 검사 — 나
- [ ] [V6] 대기열 — 동시 3요청이면 2개가 처리되고 1개는 대기했다가 처리됨(`Semaphore(2)`), 세 번째 대기 시간 > 0 — 감사 로그 시각 · 대기 시간 — 나
- [ ] [V7] 프록시 공정성 — 운영 · 어댑터 켬 두 구성 모두 같은 프록시를 거치고, 차이는 LoRA 붙이기 켜고 끔뿐 — 코드 · 설정 — 나
- [ ] [V8] LoRA는 Cypher 요청에만 — 어댑터 켬에서 Cypher 프롬프트(`text2cypher_head.md`) 요청에만 `lora` scale 1, 경로 · 답변 요청에는 없음 — 프록시 로그 — 나
- [ ] [V9] **서로 다른 LoRA 동시 요청 판정** — 질문 10개로 (가) 혼자 (나) 같은 설정 두 요청 동시(대조군) (다) Cypher scale 1 + 답변 scale 0 동시를 temperature 0으로 보냄. (나) · (다) 각각에서 (가)와 **출력이 완전히 같은 비율**을 잼. (다)의 비율이 (나)보다 낮으면 섞인 것으로 보고 어댑터 켬은 동시 1만 보고. 두 비율과 판정을 `docs/d1-checks.md` · notes 4절에 적음 — 비율 출력 — 나
- [ ] [V10] KV 두 벌이 들어감 — 26 (3) 기준 그대로: `-lv 4` 시작 로그 37/37층 + 측정 중 llama-server 프로세스 공유 메모리 ≤ 평소값 110MiB + 16(`quant_dev.py vram --out …` 기록). 안 되면 동시 1만 보고한 사실을 적음 — server.log · vram.csv — 나
- [ ] [V11] 부하 측정 결과 — dev 100 × 동시 1 · 2 × {운영, 어댑터 켬}의 p50 · p95 · 처리량 · 대기 시간 표가 notes 4절에 있음(자른 칸은 이유와 함께) — notes — 나
- [ ] [V12] 어댑터 교체 시연 — `/lora-adapters`에 어댑터 1개가 실림(경로 = `lora-f16.gguf`), 같은 Cypher 질문 dev 5 ~ 10개를 scale 0 · 1로 보낸 응답(쿼리 · 실행 상태)을 git 밖 파일에 기록, 성능 수치는 주장하지 않는다고 notes에 적음 — `/lora-adapters` 출력 · 기록 파일 경로 — 나

## 8. 12-16 ~ 17: compose · 오프라인 번들

- [ ] [B1] 서비스 목록 — neo4j · embed · llama · api · ui — `docker compose config --services` — 나
- [ ] [B2] llama 이미지 빌드 — b11913(평가와 같은 빌드, PREREG 377행). 다르면 막힐 때 경로(소스 빌드 → 호스트 실행 + 방화벽)와 이유를 적음 — 컨테이너 안 `llama-server --version` — 나
- [ ] [B3] embed 컨테이너 오프라인 — HF 내려받기 시도 없음(`local_files_only=True`), CPU, 고정 리비전 모델 경로 — 컨테이너 로그 — 나
- [ ] [B4] 번들 구성 — 이미지 tar · 모델 GGUF · LoRA GGUF · Neo4j 플러그인 · 임베딩 모델 HF 캐시 · `full_index.*` · 설치 순서 문서, 각 sha256 목록 — 번들 폴더 목록 — 나
- [ ] [B5] 인터넷 끈 상태 기동 — 호스트 인터넷 차단 뒤 번들로 기동, [DQ] 데모 질문 3개가 답변 · 인용 근거를 냄 — 캡처 — 사용자 · 나
- [ ] [B6] **오프라인 증거 3종 저장 위치** — 세 파일이 정한 위치(notes 5절에 경로)에 있음: ① 데모 캡처 ② 컨테이너 안 외부 접속 실패 로그 ③ `docker network inspect` 출력 — 파일 목록 — 나
- [ ] [B7] network inspect 내용 — neo4j · embed · llama · api 네 서비스는 internal 네트워크에만 붙음, ui만 internal + bridge — [B6] ③ 파일 — 나
- [ ] [B8] 판단 시점(12-17 저녁) — 번들 증거가 없으면 12-21을 쓰기로 한 판단과 이유를 notes 5절에 적음 — notes — 나

## 9. 12-17 ~ 18: README · 영상 · 덱

- [ ] [M1] README 수치 = 동결 값 — 수치마다 27 · 23 · 30 동결 값과 같음(새로 계산한 값 0) — README와 AMENDMENTS 결과 파일 대조 — 나
- [ ] [M2] README 필수 네 가지 — ① 어댑터 B 미채택(기준 · 수치 · 95% 구간) ② "8B보다 낫다" 아님(+5.3%p [−0.2, +10.7] p=0.070) ③ 어댑터 교체는 시연 ④ 양자화 비열등성 표에 Q5 구어체 행 없음(최종 실행에는 있음) — README 검색 — 나
- [ ] [M3] README 순서 — 문제 → 구조도 → 데이터 규모 → 평가 설계 → 결과 표 3개 → 한계 → 재현 방법(부록 D4) — README — 나
- [ ] [M4] 잘못된 주장 0 — `Select-String -Path README.md -Pattern "8B보다 낫"` 등 0건 — 명령 출력 — 나
- [ ] [M5] 덱 em dash 0 — 덱 pptx 슬라이드 XML에서 U+2014 0개(vault 덱 문구 규칙) — `python -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); print(sum(z.read(n).decode('utf-8').count(chr(0x2014)) for n in z.namelist() if n.startswith('ppt/slides/slide')))" <덱.pptx>` — 나
- [ ] [M6] 덱 4쪽 — 표지 + 핵심 성과 1 ~ 3 각 1쪽, 디자인 시스템 문서 기준 — 덱 — 사용자
- [ ] [M7] 데모 영상 파일 — 파일이 있음(경로 · 길이 약 3분), 소비자 질문 2 → 다단계 1 → 네트워크 차단 장면, [DQ]의 질문과 같음 — 파일 — 사용자
- [ ] [M8] 개인정보 · 원문 — README · 덱 · notes에 처분 업체 정보 · 인명 · 평가 문항 문장 없음 — 검색 — 나

## 10. 12-21: 마감 전 전체 점검

- [ ] [F1] 플랜 항목 대비 산출물 — PLAN 43차 절의 일자별 항목마다 산출물 경로 또는 "자름"(자르는 순서 번호 · 이유 · 날짜). 자르지 않음 항목(핵심 성과 3 · 오프라인 기동 증거)은 산출물이 있음 — 표 — 나
- [ ] [F2] AMENDMENTS 사슬 — 항목 30(더 있으면 이유가 notes에), 사슬 오류 없음 — `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"` — 나
- [ ] [F3] 백업 5 Drive 내용 해시 — Drive에서 내려받아 `verify 3 · 5 --tag 1212` 통과, 또는 미대조 사유 — 명령 출력 · notes — 사용자 · 나
- [ ] [F4] week3-notes 6절 옛 문장 — 고침 — git diff — 나
- [ ] [F5] 최종 상태 — [Z2] · [Z5] 통과, clean, `git log origin/main..HEAD` 비어 있음(push 끝) — 명령 출력 — 사용자 · 나
- [ ] [F6] vault — index · log · 4주차 문서에 결과 · 결정 · 남은 일 반영 — vault — 나
