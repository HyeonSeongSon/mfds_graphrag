# AMENDMENTS 29 초안: 최종 파이프라인 서브그래프 파일 · API 답변 test 동결(핵심 성과 3 API 행)

- 계기
  - AMENDMENTS 28 (6): 로컬 세 행에서 내보낸 서브그래프 파일의 sha256 · 건수, API 설정 해시, 채점 명령 전문을 29에 기록한 뒤 API 배치를 돌린다.
  - PREREG 4-5 312 · 314행(문항별 서브그래프 파일, 핵심 성과 3은 같은 파일을 로컬 · API에 똑같이 넣음), 343 · 344행(API 대비 비율).
  - 2주차 18과 같은 자리다(17 → 실행 → export → 18 → 배치). 형식도 18 초안을 따르되 8B 부분(gguf · `serve_llama.ps1` · 8B 행)은 없다.
- 기록 명령: 블록은 이 파일에서 읽어 인자 목록으로 넘긴다(셸 따옴표를 거치지 않음).
  `python -c "import re,subprocess,sys; q=chr(96)*3; t=open('docs/amend-draft-final-api-20261215.md',encoding='utf-8').read(); c=re.search(r'^## 항목 29 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); F='configs/prompts/answer.md data/runs/subgraph/answer_q5_final/test_colloquial.jsonl data/runs/subgraph/answer_q5_final/test_main.jsonl data/runs/subgraph/answer_q5_final/test_refusal.jsonl eval/cypher_exec.py eval/run.py eval/score.py eval/score_cypher.py eval/stats.py mfds/pipeline/answer.py mfds/pipeline/llm.py mfds/pipeline/systems.py scripts/api_answer_batch.py scripts/subgraph_file.py'.split(); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','rule','--content',c,'--files',*F],check=True)"`
  - 14개 파일이다.
    - API 설정 `hash_files` 8개: 서브그래프 test 파일 3개, `answer.md`(`prompt_file`과 같은 파일), `answer.py`, `llm.py`, `systems.py`, `api_answer_batch.py`
    - 실행 · 채점 코드(`CODE_FILES`) 5개
    - `scripts/subgraph_file.py`: 서브그래프 파일을 만든 도구(17 값과 같음)
  - `--files`는 파일마다 sha256 64자 전체를 `new_hashes`에 남긴다. test 가드는 항목 전체에서 앞 12자를 찾는다.
  - **서브그래프 파일은 `data/runs/` 아래라 `.gitignore` 대상이다.** git이 변경을 보지 못하므로 설정 `hash_files`와 이 항목의 `--files`가 유일한 보호다.
  - 설정 해시는 `config_sha256`(`frozen_amendment` 줄 제외)이라 블록에 12자로 적었다.
- `frozen_amendment: 29`는 `configs/run/answer_api_final_test.yaml`에 이미 들어 있다. 18과 달리 기록 뒤에 설정을 고치지 않는다.
- 항목 번호 29는 지금 항목 수 28에서 온 값이다(`id = 항목 수 + 1`, 2026-12-15 확인, HEAD `78f3ffe`).
- 순서
  1. (사용자) 이 초안 · `docs/week4-notes.md` · `docs/week4-checks.md`를 커밋한다.
  2. 사용자가 아래 블록을 확정한다 → G0 → 기록 → 기록 뒤 확인 → (사용자) `eval/AMENDMENTS.md` 커밋.
  3. 아래 "배치 실행"으로 넘어간다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(`PYTHONIOENCODING=utf-8`), 저장소 루트. 필요한 서버는 Neo4j(Docker Desktop)뿐이고 G0-0에만 쓴다. Bash에서 그냥 `python`을 쓰면 Windows 스토어 별칭으로 잡히므로 `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`를 쓴다.

하나라도 실패하면 기록하지 않는다. "블록"은 아래 "`## 항목 N 기록할 문구`" 절 아래 첫 코드 펜스의 내용이다.

0. `pytest -q`가 **890 통과 · 2 건너뜀**(28 G0-0과 같은 기준). 건너뜀이 2보다 많으면 Neo4j가 꺼진 것이라 통과로 보지 않는다(868 · 24는 불통과).
1. `git status --porcelain` 출력 없음.
2. 항목 수 28: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`. 다르면 분기 (a).
3. **API 설정의 `--freeze-hashes` 값이 모두 항목 본문에 있음.** 기록 전에는 블록 + `--files` 14개를 지금 잰 64자로 본문을 흉내 낸다. 파일 목록은 위 기록 명령에서 읽는다. 14개가 아니어도 실패다. 빠지면 분기 (b1), 빠진 것이 서브그래프 파일이면 분기 (b2).
   `python -c "import re,subprocess,sys,pathlib; sys.path.insert(0,'eval'); import prereg; q=chr(96)*3; D='docs/amend-draft-final-api-20261215.md'; C='configs/run'; t=open(D,encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); fs=re.search(r'F=\x27([^\x27]+)\x27',t).group(1).split(); body=b+' '+' '.join(prereg.sha256(pathlib.Path(f)) for f in fs); cs=['answer_api_final_test']; m=[(c,l.split()[0]) for c in cs for l in subprocess.run([sys.executable,'eval/run.py','--config',C+'/'+c+'.yaml','--freeze-hashes'],capture_output=True,text=True,check=True).stdout.splitlines() if l.strip() and l.split()[1][:12] not in body]; nb=[f for f in fs if prereg.sha256(pathlib.Path(f))[:12] not in b]; print('G0-3 files',len(fs),'missing:',m or 0,'not in block:',nb or 0); sys.exit(1 if m or nb or len(fs)!=14 else 0)"`
   - `--files`를 잰 값으로 본문을 만들기 때문에, 서브그래프 파일이 바뀌어도 `missing`은 0이다. 그래서 파일 14개의 앞 12자가 **블록 글에도** 있는지 `not in block`으로 함께 본다.
4. **가드 밖 값 대조.** 블록 (1) · (2)를 기준으로 한다.
   - 서브그래프 파일 3개마다 `sha256 앞 12자(줄 수줄` 형태가 블록에 있음(예: `ab811bbb027e(1,102줄`).
   - `subgraph_file.py` 앞 12자가 17 값 `3f91cb26c5c7`과 같고 블록에 있음.
   - `api_answer_batch.py` 상수(`MODEL` · `EFFORT` · `MAX_OUT` · `WINDOW` · `RETRIES`)가 블록 (2)의 글과 같음.
   - 어긋나면: 서브그래프 파일은 분기 (b2), 나머지는 분기 (b1).
   `python -c "import re,sys,pathlib; sys.path.insert(0,'eval'); sys.path.insert(0,'scripts'); sys.path.insert(0,'.'); import prereg, api_answer_batch as B; P=pathlib.Path; q=chr(96)*3; D='docs/amend-draft-final-api-20261215.md'; t=open(D,encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); s2=b.split(' (2) API 답변 test')[1].split(' (3) 해시')[0]; S='data/runs/subgraph/answer_q5_final/'; sub={n:prereg.sha256(P(S+n+'.jsonl'))[:12]+'('+format(sum(1 for _ in open(S+n+'.jsonl',encoding='utf-8')),',')+'줄' for n in ['test_main','test_refusal','test_colloquial']}; f=prereg.sha256(P('scripts/subgraph_file.py'))[:12]; r={**{'sub:'+n:v in b for n,v in sub.items()},'subgraph_file':f=='3f91cb26c5c7' and f in b,'api_consts':all(x in s2 for x in ['모델 '+B.MODEL,'reasoning_effort '+B.EFFORT,'max_completion_tokens '+str(B.MAX_OUT),'completion_window '+B.WINDOW,'재시도 '+str(B.RETRIES)])}; print('G0-4',r); sys.exit(0 if all(r.values()) else 1)"`
   **서브그래프 파일이 기록과 같은지:** 아래 세 명령이 모두 "같음" · rc 0이어야 한다. 어긋나면 분기 (b2).
   - `python scripts/subgraph_file.py verify --file data/runs/subgraph/answer_q5_final/test_main.jsonl --run data/runs/answer_q5_final/test.jsonl --amendment 28`
   - `python scripts/subgraph_file.py verify --file data/runs/subgraph/answer_q5_final/test_refusal.jsonl --run data/runs/answer_q5_final/test_refusal.jsonl --amendment 28`
   - `python scripts/subgraph_file.py verify --file data/runs/subgraph/answer_q5_final/test_colloquial.jsonl --run data/runs/answer_q5_final/test_colloquial.jsonl --amendment 28`
5. `python eval/prereg.py check` 통과.
- 손으로 `Get-FileHash`로 대조하지 않는다. `prereg.sha256`은 텍스트 파일을 LF로 맞춰 잰다.

분기(N = G0-2에서 읽은 항목 수 + 1)
- **(a) 번호가 어긋남(항목 수 ≠ 28):** 아래를 N으로 고친 뒤 커밋하고 G0를 처음부터 다시 한다.
  - 이 초안 안의 29: 제목 · 번호 줄 · 절 제목 · 블록 · 기록 뒤 확인의 id, 그리고 **기록 명령 정규식의 `## 항목 29 기록할 문구`**. 기대값 28은 N−1로 고친다(서브그래프의 `--amendment 28`은 28 항목을 가리키므로 그대로 둔다).
  - 설정의 `frozen_amendment` 값. 설정 해시는 이 줄을 빼고 재므로 그대로다.
  - PLAN 43차 · `docs/week4-notes.md`의 29 · 30.
  - **설정 머리 주석의 "AMENDMENTS 29" 두 곳은 고치지 않는다.** `config_sha256`은 주석까지 재므로, 주석을 고치면 블록의 설정 해시가 틀려진다.
- **(b1) 저장소 안 값이 어긋남:** 코드 · 프롬프트 · 설정 · `subgraph_file.py` · `api_answer_batch.py` 상수가 해당한다. 무엇이 왜 바뀌었는지 사용자에게 알리고, 블록의 해당 값을 고쳐 커밋한 뒤 G0를 처음부터 다시 한다.
- **(b2) 서브그래프 파일이 어긋남:** 기록을 중단하고 사용자 판단을 받는다. 숫자만 고쳐 쓰지 않는다. 파일이 바뀌었으면 로컬 답변과 API 입력이 서로 다른 문서 위에 있게 된다.

## 항목 29 기록할 문구

```
최종 파이프라인 서브그래프 파일 · API 답변 test 동결(핵심 성과 3 API 행, AMENDMENTS 28 (6)이 넘긴 29 범위, PREREG 4-5 312 · 314행 문항별 서브그래프 파일 · 343 · 344행 API 대비 비율, PLAN 4주차 D3 · 43차, 2026-12-15 사용자 확인, API 답변 배치 첫 실행 전): (1) 서브그래프 파일: scripts/subgraph_file.py 3f91cb26c5c7(17 값)로 export --amendment 28 뒤 verify 같음. 위치 data/runs/subgraph/answer_q5_final/. data/runs/는 .gitignore 대상이라 git이 변경을 보지 못하므로 이 항목의 sha256과 설정 hash_files가 유일한 보호다. test_main.jsonl da83da840dad(986줄, 경로 search 561 · cypher 420 · refuse 5) · test_refusal.jsonl 2a1b7f8b8e76(150줄, search 62 · cypher 14 · refuse 74) · test_colloquial.jsonl ab811bbb027e(1,102줄, search 634 · cypher 374 · refuse 94). 세 파일 모두 doc_status ok가 전체 건수와 같다(경로 분류 형식 오류로 문서가 없는 줄 0, 물려받을 format_error 0). 원천은 최종 로컬 실행 기록 data/runs/answer_q5_final/(configs/run/answer_q5_final_test.yaml 807021466cf9, 커밋 0be716f · 미커밋 0, 2026-12-14 실행, 로컬 답변 상태 ok 985 · truncated 1 / ok 149 · truncated 1 / ok 1,100 · truncated 2, 재시도 0). 줄의 키 이름 answer_status_4b는 도구가 정한 이름 그대로이고 값은 Q5 답변 상태다. dev 파일은 묶지 않는다: 28은 test만 동결해 dev 실행이 없고, 18의 dev 파일은 3주차 양자화 dev 선별의 입력이었다. 한계: API는 Q5의 경로 분류를 그대로 물려받는다(17 (5)와 같은 한계). Q5 분류는 18 파일(Q4)과 다르다: cypher가 main +52(368 → 420) · 구어체 +39(335 → 374) · 거절 세트 +14(0 → 14). 입력 문서가 2주차와 다르므로 이번 API 대비 비율을 2주차 비율(4B 1.143 · 8B 1.229)과 직접 비교하지 않는다. (2) API 답변 test configs/run/answer_api_final_test.yaml 5e6c496dd04e(frozen_amendment 줄 제외): 파일 모드(키 test_main · test_refusal · test_colloquial), 행 --set main · refusal · colloquial. answer_api_test.yaml(18)과 다른 값은 서브그래프 경로(subgraph_files · hash_files)와 frozen_amendment뿐이다(머리 주석 제외). scripts/api_answer_batch.py 509f5bd852ba(18 값과 같음)로 set마다 prepare → submit(OpenAI Batch API) → fetch → finish. 요청 설정은 스크립트 상수라 설정 해시가 아니라 이 스크립트 해시로 묶인다: 모델 gpt-6.1-sol · reasoning_effort low · max_completion_tokens 16000 · temperature 지정 안 함(이 모델은 값 0을 받지 않음) · completion_window 24h · 재시도 2(오류 · 만료 문항만 같은 요청으로 새 배치), /v1/chat/completions, response_format json_schema strict(answer.py SCHEMA, 로컬과 같은 메시지). 응답 모델 ID는 결과마다 기록한다. 요청 미리 보기(2026-12-15, 저장소 밖 dry-run, API 호출 없음): 요청 수 986 · 150 · 1,102(상속 0), 메시지 합 4,279,710 · 393,983 · 4,408,067자(합 9,081,760자, 2주차 9,097,225자의 0.9983배), requests.jsonl sha256 68625196c049 · 90162ccf2d9a · 208c3ebd82eb. 한도 추정: 2주차 약 7.06달러는 청구액이 아니라 토큰 × 배치 단가($1 / $5)로 계산한 값이다(입력 5,459,248토큰 약 5.46 + 출력 319,738토큰 약 1.60). 입력 몫에만 글자 비율을 곱해 약 7.05달러, 출력을 2배로 본 보수 가정 약 8.65달러. 기준은 18과 같다(추정치 ≤ 남은 크레딧의 절반). 남은 크레딧은 43.06 − 7.06 = 약 36.00으로 추정해 절반 약 18 안이다. 추정값이므로 배치 제출 직전에 사용자가 콘솔 값을 다시 확인한다. PLAN 93 · 815행의 표준 요금 전환은 해당 없다: 로컬 실행이 12-14에 끝났고, completion_window를 바꾸면 스크립트 해시가 달라져 가드가 막는다. (3) 해시(앞 12자, 설정 외): prompt(answer.md) bfb858eec472 · mfds/pipeline/answer.py 4308fc2e1a66 · mfds/pipeline/llm.py 4f169c3b1a5a · mfds/pipeline/systems.py d593a5b36d50 · scripts/api_answer_batch.py 509f5bd852ba · eval/run.py 8dff91cca046 · eval/score.py 84f4a2ece25e · eval/score_cypher.py 135386e8dc12 · eval/cypher_exec.py a0bed96dd191 · eval/stats.py aa093174202e. eval/score.py만 18 값(34981d86ab54)과 다르고 AMENDMENTS 19 · 22 수정 뒤 값이며 28과 같다. 나머지는 18 값과 같다. (4) 채점 명령 전문(API 결과를 보기 전에 고정): 공문서 python eval/score.py --evalset eval/evalset/v1-r1 --split test --m4-answers eval/evalset/v1-r1/m4_resolved_retrieval.json --judgments eval/label_audit_judgments.csv --answers local=data/runs/answer_q5_final/test.jsonl,data/runs/answer_q5_final/test_refusal.jsonl --answers api=data/runs/answer_api_final/test.jsonl,data/runs/answer_api_final/test_refusal.jsonl --ratio local:api --out data/runs/score_test/answers_main_final.json ; 구어체 python eval/score.py --evalset eval/evalset/v1-r1 --split test --m4-answers eval/evalset/v1-r1/m4_resolved_retrieval.json --judgments eval/label_audit_judgments.csv --colloquial --colloquial-judgments eval/colloquial_judgments.csv --answers local=data/runs/answer_q5_final/test_colloquial.jsonl --answers api=data/runs/answer_api_final/test_colloquial.jsonl --ratio local:api --out data/runs/score_test/answers_colloquial_final.json . 입력 sha256: m4_resolved_retrieval.json 9c31ca22745f · label_audit_judgments.csv eea663451dcf · colloquial_judgments.csv 075b46d0da59. 보고는 PREREG 328~344행 전부를 따르고, 아래는 그중 이번 비교에 걸리는 항목을 옮긴 것이다(원문이 우선): 실행 오류는 같은 요청으로 최대 2회 다시 보내고 구성별 재시도 수를 보고(329행). 잘림 · 형식 오류는 오답이고 구성별 수를 보고(330행). API 최종 실패 · 벤더 정책 거절은 짝에서 양쪽 모두 빼고 뺀 수 · 이유 · 유형을 보고(334행), 답변 JSON의 refuse=true는 모델의 답으로 채점(335행). 민감도 S1(API 제외 문항의 불리한 처리) · S2(API 잘림 문항 제외)는 두 행으로 따로 보고(336~338행). 5% 판정에 쓰는 뺀 문항 수는 기본 평가의 API 최종 실패 · 정책 거절만 세고 S2의 잘림은 넣지 않으며 S1 · S2로 다시 판정하지 않음(339행). 로컬의 남은 실패는 오답이고 수를 보고(340행). 뺀 문항이 한 유형에서 5%를 넘으면 그 유형은 기술 통계로만(341행), 전체에서 5%를 넘으면 헤드라인도 기술 통계로만 보고하고, 기술 통계가 된 유형이 있으면 그 유형을 뺀 범위의 비율을 헤드라인 옆에 함께 적음(342행). 비율은 로컬 주 지표 ÷ API 주 지표, 문항 단위 짝 부트스트랩 95% 구간(BOOTSTRAP_SEED 20261031 · BOOTSTRAP_N 1만 회), 인용 정밀도를 함께 둠(343행). 구어체 행은 자동 검사 · 검수 틀림 문항을 뺀 n과 제외 수를 적고, 거절 세트 구어체 짝을 같은 방식으로 넣고, T2 음성 판정 정확도와 T6 숫자 정확도를 보조 지표로 잼(344행). 해석 메모(규칙 아님): 2주차 API는 일반 문항 오거절률이 높아 비율이 1을 넘었다(docs/week2-notes.md 540행). 이번에도 같은 점을 함께 적는다. 구어체 행은 운영 구성(정규화 Q5) 수치이고 2주차 · 양자화 구어체 행과는 정규화 입력이 다르다(28 (2)). (5) 실행 순서: 이 기록을 커밋해 미커밋 0 → set마다 prepare(test 가드 통과, requests.jsonl sha256이 (2)의 미리 보기와 같아야 함. 다르면 제출하지 않음) → 사용자 콘솔 확인 · 지출 승인 → submit → status → fetch → finish로 data/runs/answer_api_final/test.jsonl · test_refusal.jsonl · test_colloquial.jsonl → (4)의 명령으로 채점 → 결과를 AMENDMENTS 30(kind output)으로 동결. 세 prepare가 끝나기 전에는 git 추적 파일을 고치거나 새 파일을 만들지 않는다(가드가 미커밋을 막음): docs/api-cost.md 지출 기록 줄과 api/ · ui/ 새 파일은 그 뒤에 쓴다. (6) 변경 금지: 이 기록 뒤 위 파일 · 설정을 바꾸면 test 가드가 막는다. 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다. 서브그래프 파일은 다시 만들지 않는다(로컬 답변과 API가 같은 문서 위에 있어야 함). 17 · 18 · 28 · 29 설정의 hash_files와 mfds/pipeline/*는 30 기록 전에 고치지 않는다(PLAN 43차 R2).
```

## 기록 뒤 확인

1. `amend` 출력의 `"id"`가 29(분기 (a)를 탔으면 N)이다.
2. API 설정의 `--freeze-hashes` 값 앞 12자가 모두 새 항목 본문에 있다. G0-3 명령에서 `body`를 `json.dumps(prereg.amendments_entries()[-1],ensure_ascii=False)`로 바꿔 돌린다(`import json` 추가).
3. `docs/week4-checks.md` [Z2] 두 설정이 모두 `ok`.
4. `python eval/prereg.py check` 통과.
5. (사용자) `eval/AMENDMENTS.md` 커밋 뒤 `git status --porcelain`이 비어 있다.

1 · 3 · 4 · 5가 [A5]의 네 조건이다.

## 배치 실행(기록 · 커밋 뒤)

1. **prepare 세 번.** API는 부르지 않는다.
   ```
   python scripts/api_answer_batch.py prepare --config configs/run/answer_api_final_test.yaml --split test --set main --out data/runs/answer_api_final/test.jsonl
   python scripts/api_answer_batch.py prepare --config configs/run/answer_api_final_test.yaml --split test --set refusal --out data/runs/answer_api_final/test_refusal.jsonl
   python scripts/api_answer_batch.py prepare --config configs/run/answer_api_final_test.yaml --split test --set colloquial --out data/runs/answer_api_final/test_colloquial.jsonl
   ```
   출력의 요청 수 · 상속 0 · sha256 앞 12자가 블록 (2)와 같아야 한다: 986 `68625196c049` · 150 `90162ccf2d9a` · 1,102 `208c3ebd82eb`.
2. **한도 확인 · 승인(사용자).** 콘솔 남은 크레딧이 추정치의 2배(약 14.10달러, 보수 가정 약 17.29달러) 이상인지 본다.
   - 값은 세 prepare가 **끝난 뒤** `docs/api-cost.md` "지출 기록"에 적는다([A6]). 먼저 적으면 prepare 가드가 미커밋 파일 때문에 멈춘다. `week4-checks.md`는 [A6]이 [A7](prepare)보다 앞에 있지만 실제 순서는 이쪽이다.
3. **submit → status → fetch → finish.** 세 `--out`마다 돌린다. 지출 승인 전에는 `submit`을 하지 않는다.
4. **채점.** 블록 (4)의 두 명령을 그대로 돌린다. [K1] 문자열 대조는 인터프리터 이름(`python` 또는 전체 경로) 뒤, `eval/score.py`부터 비교한다.
5. 결과 확인 뒤 AMENDMENTS 30(kind output) 초안으로 넘어간다.
