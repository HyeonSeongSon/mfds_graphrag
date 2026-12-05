# AMENDMENTS 18 초안: 2주차 D5 서브그래프 파일 · 8B 답변 test · API 답변 test 동결

- 기록: `python eval/prereg.py amend --kind rule --content "<아래 한 줄>" --files configs/prompts/answer.md data/runs/subgraph/answer_4b_graph/dev_colloquial.jsonl data/runs/subgraph/answer_4b_graph/dev_main.jsonl data/runs/subgraph/answer_4b_graph/dev_refusal.jsonl data/runs/subgraph/answer_4b_graph/test_colloquial.jsonl data/runs/subgraph/answer_4b_graph/test_main.jsonl data/runs/subgraph/answer_4b_graph/test_refusal.jsonl eval/cypher_exec.py eval/run.py eval/score.py eval/score_cypher.py eval/stats.py mfds/pipeline/answer.py mfds/pipeline/llm.py mfds/pipeline/systems.py scripts/api_answer_batch.py`
  - 16개 파일이다.
    - 두 config `hash_files`의 합집합 8개: 서브그래프 test 파일 3개, `answer.md`, `answer.py`, `llm.py`, `systems.py`, `api_answer_batch.py`
      - `answer.md`는 `prompt_file`과 같은 파일이라 프롬프트 해시도 여기서 함께 남는다.
    - 실행 · 채점 코드(`CODE_FILES`) 5개
    - 서브그래프 dev 파일 3개: test config 밖이지만 AMENDMENTS 17 (9)가 "서브그래프 파일 전부의 sha256 · 건수"를 18 범위로 넘겼고, 3주차 양자화 dev 선별의 입력이라 함께 묶는다.
  - `--files`는 파일마다 sha256 64자 전체를 항목의 `new_hashes`에 남긴다. test 가드(`eval/run.py` `test_guard`)와 `api_answer_batch.py prepare`의 가드는 항목 전체(`json.dumps`)에서 앞 12자를 찾으므로 `new_hashes`도 대조 대상이다.
  - **서브그래프 파일은 `data/runs/` 아래라 `.gitignore`(30행) 대상이다.** git이 변경을 보지 못하므로, config `hash_files`와 이 항목의 `--files`가 유일한 보호다.
  - 블록 본문에 손으로 적어야 하는 값은 세 가지다.
    - config 해시: `config_sha256`(`frozen_amendment` 줄을 뺀 내용)이라 파일 sha256과 다르다.
    - 서브그래프 파일 건수: 해시만으로는 읽을 수 없다.
    - 저장소 밖 값: 8B gguf 64자.
  - 그 밖의 해시는 읽기 편하라고 12자로 적는다.
- 계기
  - AMENDMENTS 17 (8) · (9): 4B 답변 test · dev 다시 만들기 → `subgraph_file.py export --amendment 17` · `verify` → AMENDMENTS 18. 18 범위는 "서브그래프 파일 전부의 sha256 · 건수, 8B 파일 모드 · API 배치 config의 `--freeze-hashes`(`scripts/api_answer_batch.py` 포함)".
  - PREREG 4-5 312행 문항별 서브그래프 파일, 4-6 8B · API 답변.
  - 8B 답변 test와 API 답변 test의 가드는 config · 프롬프트 · `CODE_FILES` · `hash_files` 해시가 모두 `frozen_amendment` 항목 하나에 있어야 풀린다. 그래서 17과 같은 값(`eval/*.py`, `answer.py` 등)도 이 항목에 다시 적는다.
- 기록 조건
  - 준비물(config 2개 `7b74e7c`, 이 초안)을 커밋한 뒤 기록한다.
  - 기록 전에 아래 블록을 사용자가 확정하고, 아래 G0를 모두 통과해야 한다.
  - 기록 뒤 두 config에 `frozen_amendment: 18`을 넣고 `eval/AMENDMENTS.md`와 함께 커밋한다. 설정 해시는 그 줄을 빼고 재므로 블록 (2) · (3)은 그대로다.
- 항목 번호 18은 지금 항목 수 17에서 온 값이다(`id = 항목 수 + 1`). 2026-12-05 확인 기준은 HEAD `7b74e7c`, 항목 수 17이다.
  - 기록 직전에 G0-2로 다시 확인하고, 기록 직후 `amend`가 출력하는 `"id"`가 18이어야 한다.
  - 번호가 어긋나면 test 가드가 "AMENDMENTS 항목 N이 없다" 또는 "해시가 없음"으로 멈춘다. 조용히 통과하지 않는다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬으로, 저장소 루트에서 돌린다.
- PowerShell: `conda activate mfds-graphrag` 뒤 `python`, 또는 `C:\Users\kikki\miniconda3\envs\mfds-graphrag\python.exe`
- Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`
- Bash에서 그냥 `python`을 쓰면 Windows 스토어 별칭으로 잡혀 아무것도 출력하지 않고 끝난다(exit 49). `mfds-train` 환경에는 pytest가 없다.

**필요한 서버:** 없다. 파일 모드라 Neo4j · 임베딩 서버 · llama 서버를 쓰지 않는다.

하나라도 실패하면 기록하지 않는다. "블록"은 아래 "`## 항목 N 기록할 문구`" 절 아래 첫 코드 펜스의 내용이다. 기대 해시는 블록 안 숫자를 쓰고, 이 절에는 고정하지 않는다.

0. `pytest -q` 통과(통과 · 건너뜀 수를 적는다).
1. `git status --porcelain` 출력 없음.
2. 항목 수 = 블록 번호 − 1(지금은 17): `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`. 다르면 분기 (a).
3. **config 2개의 `--freeze-hashes` 값이 모두 항목 본문에 있음.**
   - 항목 본문은 기록 뒤 블록 + `new_hashes`이므로, 기록 전에는 블록 + `--files` 16개를 지금 잰 64자로 흉내 낸다.
   - config 해시는 블록에만 있다. `--files`가 16개가 아니어도 실패다.
   - 빠지면 분기 (b1).
   `python -c "import re,subprocess,sys,pathlib; sys.path.insert(0,'eval'); import prereg; q=chr(96)*3; D='docs/amend-draft-d5-8b-api-20261205.md'; C='configs/run'; t=open(D,encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); fs=re.search(r'--files ([^'+chr(96)+r']+)'+chr(96),t).group(1).split(); body=b+' '+' '.join(prereg.sha256(pathlib.Path(f)) for f in fs); cs=['answer_8b_file_test','answer_api_test']; m=[(c,l.split()[0]) for c in cs for l in subprocess.run([sys.executable,'eval/run.py','--config',C+'/'+c+'.yaml','--freeze-hashes'],capture_output=True,text=True,check=True).stdout.splitlines() if l.strip() and l.split()[1][:12] not in body]; print('G0-3 files',len(fs),'missing:',m or 0); sys.exit(1 if m or len(fs)!=16 else 0)"`
4. **가드 밖 값 대조.** 블록 (1) · (2) · (3)을 기준으로 한다.
   - 서브그래프 파일 6개마다 `sha256 앞 12자(줄 수` 형태가 블록에 있음. 줄 수는 쉼표를 넣어 적는다(예: `7f921df36b66(1,102줄`).
   - 8B gguf sha256 64자 전체가 블록에 있고, 앞 12자가 AMENDMENTS 11 값 `d98cdcbd03e1`과 같음.
   - `serve_llama.ps1` 앞 12자가 16 (4) 값 `30efdb746f79`과 같고 블록 (2)에 있음.
   - `subgraph_file.py` 앞 12자가 17 값 `3f91cb26c5c7`과 같고 블록 (1)에 있음.
   - `api_answer_batch.py` 상수(`MODEL` · `EFFORT` · `MAX_OUT` · `WINDOW` · `RETRIES`)가 블록 (3)의 글과 같음.
   - 어긋나면: 서브그래프 파일 · gguf는 분기 (b2), 나머지는 분기 (b1).
   `python -c "import re,sys,json,pathlib; sys.path.insert(0,'eval'); sys.path.insert(0,'scripts'); sys.path.insert(0,'.'); import prereg, api_answer_batch as B; P=pathlib.Path; q=chr(96)*3; D='docs/amend-draft-d5-8b-api-20261205.md'; t=open(D,encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); s2=b.split(' (2) 8B 답변 test')[1].split(' (3) API 답변 test')[0]; s3=b.split(' (3) API 답변 test')[1].split(' (4) ')[0]; S='data/runs/subgraph/answer_4b_graph/'; sub={n:prereg.sha256(P(S+n+'.jsonl'))[:12]+'('+format(sum(1 for _ in open(S+n+'.jsonl',encoding='utf-8')),',')+'줄' for n in ['test_main','test_refusal','test_colloquial','dev_main','dev_refusal','dev_colloquial']}; g=prereg.sha256(P('models/qwen3-8b/Qwen3-8B-Q4_K_M.gguf')); s=prereg.sha256(P('scripts/serve_llama.ps1'))[:12]; f=prereg.sha256(P('scripts/subgraph_file.py'))[:12]; r={**{'sub:'+n:v in b for n,v in sub.items()},'gguf_8b':g in s2 and g[:12]=='d98cdcbd03e1','serve(2)':s=='30efdb746f79' and s in s2,'subgraph_file':f=='3f91cb26c5c7' and f in b,'api_consts':all(x in s3 for x in ['모델 '+B.MODEL,'reasoning_effort '+B.EFFORT,'max_completion_tokens '+str(B.MAX_OUT),'completion_window '+B.WINDOW,'재시도 '+str(B.RETRIES)])}; print('G0-4',r); sys.exit(0 if all(r.values()) else 1)"`
   **서브그래프 파일이 기록과 같은지:** 6개 파일마다 `python scripts/subgraph_file.py verify --file data/runs/subgraph/answer_4b_graph/<파일> --run data/runs/answer_4b_graph/<기록> --amendment 17`이 "같음" · rc 0이어야 한다. 짝은 `test_main`↔`test`, `test_refusal`↔`test_refusal`, `test_colloquial`↔`test_colloquial`, `dev_main`↔`dev`, `dev_refusal`↔`dev_refusal`, `dev_colloquial`↔`dev_colloquial`이다. 어긋나면 분기 (b2).
5. `python eval/prereg.py check` 통과.
- 손으로 `Get-FileHash`로 대조하지 않는다. `prereg.sha256`은 텍스트 파일을 LF로 맞춰 잰다.
- 8B gguf(약 5GB)를 읽으므로 G0-4는 1분쯤 걸린다.

분기(N = G0-2에서 읽은 항목 수 + 1):
- **(a) 번호가 어긋남(항목 수 ≠ 블록 번호 − 1):**
  - 이 초안 안의 모든 18(제목 · 머리말 · 절 제목 · 블록 · 기록 뒤 확인의 id · `frozen_amendment`)을 N으로, 기대값 17을 N−1로 고친다. "2026-12-05 확인 기준"은 사실 기록이라 두고 "G0에서 N−1 확인"을 덧붙인다.
  - 두 config의 `frozen_amendment`는 기록 뒤에 넣으므로 고칠 것이 없다.
  - 커밋하고 G0를 처음부터 다시 한다.
- **(b1) 저장소 안 값이 어긋남:** 코드 · 프롬프트 · config · `serve_llama.ps1` · `subgraph_file.py` · `api_answer_batch.py` 상수가 해당한다.
  - 바뀐 파일의 새 해시로 블록의 해당 값을 고친다.
  - 커밋하고, 무엇이 왜 바뀌었는지 사용자에게 알린 뒤 G0를 처음부터 다시 한다.
- **(b2) 서브그래프 파일 · 8B gguf가 어긋남:**
  - 기록을 중단하고 사용자 판단을 받는다. 숫자만 고쳐 쓰지 않는다.
  - 서브그래프 파일이 바뀌었으면 4B 답변 기록과 8B · API 입력이 서로 다른 문서 위에 있게 된다.

## 항목 18 기록할 문구

```
2주차 D5 동결(AMENDMENTS 17 (8) · (9)가 넘긴 18 범위, PREREG 4-5 312행 문항별 서브그래프 파일 · 4-6 8B · API 답변, 2026-12-05 라벨, 사용자 확인, 8B 답변 test · API 답변 배치 첫 실행 전): (1) 서브그래프 파일: scripts/subgraph_file.py 3f91cb26c5c7(17 값)로 export --amendment 17 뒤 verify 같음. 위치 data/runs/subgraph/answer_4b_graph/, 줄 형식 {id, split, set, input, question, input_text, route, cypher, doc_status, answer_status_4b, subgraph_doc}. data/runs/는 .gitignore 대상이라 git이 변경을 보지 못하므로 이 항목의 sha256과 config hash_files가 유일한 보호다. test 파일: test_main.jsonl 402f58df4423(986줄, 경로 search 614 · cypher 368 · refuse 4) · test_refusal.jsonl ccf0f3b91e8d(150줄, search 80 · refuse 70) · test_colloquial.jsonl 7f921df36b66(1,102줄, search 670 · cypher 335 · refuse 97). 원천은 4B graph test 기록(configs/run/answer_4b_graph_test.yaml 2bc7b2dbbbb9, 커밋 72619a5 · 미커밋 0, 2026-12-04 실행, 4B 답변 상태 ok 985 · truncated 1 / ok 150 / ok 1,098 · truncated 4). dev 파일: dev_main.jsonl ce5b0747c943(165줄, search 102 · cypher 63) · dev_refusal.jsonl a276cef46ab3(20줄, search 9 · refuse 11) · dev_colloquial.jsonl 27af1bf780ca(178줄, search 112 · cypher 52 · refuse 14). 원천은 4B graph dev 다시 만들기(configs/run/answer_4b_graph_dev.yaml bfd6de29d163, 커밋 72619a5 · 미커밋 0, 2026-12-05 실행, 모두 ok). dev 파일은 test config 밖이며 3주차 양자화 dev 선별의 입력으로 기록만 한다. 여섯 파일 모두 doc_status ok가 전체 건수와 같다(경로 분류 형식 오류로 문서가 없는 줄 0, 물려받을 format_error 0). 구어체 raw 기록(answer_4b_graph_test_raw.yaml)은 내보내지 않는다(파일 키 test_colloquial이 겹치고, 8B · API는 정규화 입력으로 만든 서브그래프로 답한다). 구어체는 refuse 경로가 main보다 많다(test 97/1,102, main 4/986). 8B · API가 이 4B 분류를 그대로 물려받는다(AMENDMENTS 17 (5) 한계). (2) 8B 답변 test configs/run/answer_8b_file_test.yaml ac9f9a07ac24: 파일 모드(키 test_main · test_refusal · test_colloquial), 행 --set main · refusal · colloquial. 모델 models/qwen3-8b/Qwen3-8B-Q4_K_M.gguf sha256 d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785(2026-12-05 계산, AMENDMENTS 11 값과 같음, 저장소 밖), llama.cpp b11913(AMENDMENTS 11). 서버 scripts/serve_llama.ps1 30efdb746f79 -Model 8b(기본 -ngl 24 · -c 8192 · -np 1 · -fa on · KV q8_0, 16 (4)와 같음). 로컬 한도는 eval/run.py DEFAULT_LIMITS local(응답 대기 300초 · max_tokens 2048 · 재시도 2, 연속 3문항 error면 중단). 답변 json_schema · 온도 · thinking은 17 (3) · (5)와 같은 answer.py 경로. config에는 경로 · 문자열만 들어가고 run.py는 서버가 실제로 올린 모델을 보지 않는다(4B 서버로 8B 행을 돌려도 meta에는 8B 해시가 찍히고 가드가 못 잡음). 그래서 8B 행마다 시작 전에 서버 /props의 model_path가 Qwen3-8B-Q4_K_M.gguf이고 n_ctx 8192 · total_slots 1인지 확인하고, 서버 로그의 n_ctx_slot과 GPU에 올린 층 수를 실행 메모에 적는다. (3) API 답변 test configs/run/answer_api_test.yaml 52b3033c9dd1: 파일 모드(서브그래프 키는 (2)와 같음). scripts/api_answer_batch.py 509f5bd852ba(커밋 63bd4c5 뒤 변경 없음)로 set마다 prepare → submit(OpenAI Batch API) → fetch → finish. 요청 설정은 스크립트 상수라 config 해시가 아니라 이 스크립트 해시로 묶인다: 모델 gpt-6.1-sol · reasoning_effort low · max_completion_tokens 16000 · temperature 지정 안 함(이 모델은 값 0을 받지 않음) · completion_window 24h · 재시도 2(오류 · 만료 문항만 같은 요청으로 새 배치), /v1/chat/completions, response_format json_schema strict(answer.py SCHEMA, 로컬과 같은 메시지). 응답 모델 ID는 결과마다 기록하고 실행 뒤 목록을 따로 적는다. test 요청 수 986 · 150 · 1,102(상속 0), 메시지 합 9,097,225자. 2026-12-05 dev 3문항 시험: 3/3 ok, 응답 모델 gpt-6.1-sol, 생각 토큰 0. 한도 추정 약 7.69달러(보수 가정 18.88) ≤ 21.53(남은 43.06의 절반, docs/api-cost.md 2bab9df). 배치 제출 직전에 콘솔 남은 크레딧을 다시 확인한다. (4) 두 config 공통 hash_files: 서브그래프 test 파일 3개(위 (1)), configs/prompts/answer.md bfb858eec472(prompt_file과 같은 파일) · mfds/pipeline/answer.py 4308fc2e1a66 · mfds/pipeline/llm.py 4f169c3b1a5a · mfds/pipeline/systems.py d593a5b36d50(넷 다 17과 같음). API config만 scripts/api_answer_batch.py를 더한다. 실행 · 채점 코드 eval/run.py 8dff91cca046 · eval/score.py 34981d86ab54 · eval/score_cypher.py 135386e8dc12 · eval/cypher_exec.py a0bed96dd191 · eval/stats.py aa093174202e(17과 같음, 가드가 이 항목에서 찾으므로 다시 적음). 파일 모드는 정규화 · 경로 분류 · 검색을 하지 않는다. 코드가 막는 키는 query_normalizer뿐이고(systems.py), retrieval · embed_server 등은 무시되므로 넣지 않았다. 검색 · 정규화 코드는 17에 동결돼 있고, 그 결과가 서브그래프 파일로 고정된다. (5) 실행 순서: 이 기록 뒤 두 config에 frozen_amendment: 18을 넣는다(config 해시는 그 줄을 빼고 재므로 위 값 그대로) → 커밋 → 서버를 8B로 교체하고 /props 확인 → 8B 답변 test main · 거절 · 구어체(data/runs/answer_8b_file/test.jsonl · test_refusal.jsonl · test_colloquial.jsonl). API 배치 3개(data/runs/answer_api/test.jsonl · test_refusal.jsonl · test_colloquial.jsonl)는 사용자 확인 뒤 제출하며 8B와 병렬로 돈다 → 채점. 실행 사이마다 저장소 clean. (6) 이 기록 뒤 위 파일 · config를 바꾸면 test 가드가 막는다. 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다. 서브그래프 파일은 다시 만들지 않는다(4B 답변 · 8B · API가 같은 문서 위에 있어야 함).
```

## 기록 뒤 확인
1. `amend` 출력의 `"id"`가 18이다(분기 (a)를 탔으면 N).
2. 두 config의 `--freeze-hashes` 값 앞 12자가 모두 새 항목 본문(`json.dumps`)에 있다. G0-3 명령에서 `body`를 `json.dumps(prereg.amendments_entries()[-1],ensure_ascii=False)`로 바꿔 돌린다.
3. 두 config에 `frozen_amendment: 18`을 넣는다. 그 뒤 `config_sha256` 값이 블록 (2) · (3)과 그대로인지 확인한다.
4. 커밋(`eval/AMENDMENTS.md` · config 2개) 뒤 `git status --porcelain`이 비어 있다.
5. **8B 행 직전에 8082가 8B 서버인지 확인한다.**
   - 왜 필요한가: `run.py`는 config `model_file` 해시만 기록하고, 서버가 실제로 올린 모델과 대조하지 않는다. 17의 사전 채움 확인과 반대 방향의 같은 문제다.
   - 확인 방법
     - 4B 서버를 내리고 `scripts/serve_llama.ps1 -Model 8b`(기본 `-Ngl` 24)로 띄운다.
     - `/props`의 `model_path`가 `Qwen3-8B-Q4_K_M.gguf`이고 `n_ctx` 8192 · `total_slots` 1인지 본다.
     - 서버 로그의 `n_ctx_slot` 8192와 GPU에 올린 층 수를 실행 메모에 적는다.
   - 실행 스크립트도 행마다 시작 전에 `/props`를 다시 보고, 다르면 멈춘다.
   - API에는 해당하지 않는다.
6. 8B 답변 test 3행을 돌린다. 행마다 저장소 clean과 `/props`(8B)를 확인한다.
   - `python eval/run.py --config configs/run/answer_8b_file_test.yaml --split test --set main --out data/runs/answer_8b_file/test.jsonl`
   - `--set refusal --out data/runs/answer_8b_file/test_refusal.jsonl`
   - `--set colloquial --out data/runs/answer_8b_file/test_colloquial.jsonl`
7. API 배치는 사용자가 콘솔 남은 크레딧을 확인한 뒤 set마다 `prepare` → (사용자 확인) → `submit`을 한다. `prepare`가 test 가드를 부르므로 1~4가 끝난 뒤에만 통과한다.
   - `python scripts/api_answer_batch.py prepare --config configs/run/answer_api_test.yaml --split test --set main --out data/runs/answer_api/test.jsonl`
   - `--set refusal --out data/runs/answer_api/test_refusal.jsonl`, `--set colloquial --out data/runs/answer_api/test_colloquial.jsonl`
