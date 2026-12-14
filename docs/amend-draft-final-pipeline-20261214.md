# AMENDMENTS 28 초안: 최종 파이프라인 test 동결(핵심 성과 3 로컬 행, 운영점 Q5 + 베이스 4B few-shot)

- 계기: PREREG 4-5 "API 대비 비율(핵심 성과 3)"은 4주차 D3 최종 파이프라인이 만든 서브그래프 파일을 로컬 · API에 똑같이 넣는다(343 · 344 · 349행). 이 항목은 그 로컬 실행 전에 `eval/run.py` test 가드의 세 조건을 채운다.
  - 설정의 `frozen_amendment` 항목이 있다.
  - 그 항목에 `freeze_hashes`의 모든 값(설정 · 프롬프트 · 코드 5개 · `hash_files`)이 앞 12자로 들어 있다.
  - `git status --porcelain`이 0줄이다.
- 설정 `configs/run/answer_q5_final_test.yaml`은 `frozen_amendment: 28`을 담고 있다. 이 줄은 설정 해시에서 빠진다.
- 항목 번호 28은 지금 항목 수 27에서 온 값이다(`id = 항목 수 + 1`, 2026-12-14 확인).
- 순서(PLAN 43차 "4주차 실행 플랜"): 28(이 항목, 로컬 설정) → 밤 로컬 실행 → export · verify → 29(API 설정 · 서브그래프 해시, 2주차 18과 같은 자리) → API 배치 → 채점 → 30(결과 동결, kind output).
- 전체 순서
  1. (사용자) 준비물을 커밋한다(커밋 1). 대상: `docs/PLAN.md`(42 · 43차), `docs/week4-notes.md`, `docs/week4-checks.md`(4주차 검토용 테스트 리스트), 이 초안, 설정 두 개(`answer_q5_final_test.yaml` · `answer_api_final_test.yaml`), `tests/test_normalization_config.py`. 검토 리스트의 결과 칸은 test 실행 도중에 채우지 않는다(작업 트리가 dirty가 되면 가드가 다음 행을 막음).
  2. 사용자가 아래 블록을 확정한다 → G0 → 기록 → 기록 뒤 확인 → (사용자) `eval/AMENDMENTS.md` 커밋(커밋 2).
  3. 밤: 서버 기동 → 정규화 채움 → 미스 0 → 세 행 실행(아래 "밤 실행"). **행 사이에 git 추적 파일을 고치지 않는다.**
- 기록 명령: 블록은 이 파일에서 읽어 인자 목록으로 넘긴다(셸 따옴표를 거치지 않음).
  `python -c "import re,subprocess,sys; q=chr(96)*3; t=open('docs/amend-draft-final-pipeline-20261214.md',encoding='utf-8').read(); c=re.search(r'^## 항목 28 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); F='models/qwen3-4b/qwen3-4b-Q5_K_M.gguf scripts/serve_llama_quant.ps1 scripts/quant_dev.py eval/run.py eval/score.py eval/score_cypher.py eval/cypher_exec.py eval/stats.py configs/pipeline.yaml configs/prompts/answer.md configs/prompts/normalize.md configs/prompts/text2cypher.md configs/prompts/route.md data/aliases/ingredient_ko.tsv data/cache/embed/eval_index.json data/cache/embed/eval_index.npy mfds/pipeline/answer.py mfds/pipeline/embed_client.py mfds/pipeline/graph.py mfds/pipeline/llm.py mfds/pipeline/normalize.py mfds/pipeline/retrieve.py mfds/pipeline/route.py mfds/pipeline/subgraph.py mfds/pipeline/systems.py mfds/pipeline/vector.py mfds/refs.py scripts/embed_index.py scripts/embed_server.py scripts/prefill_normalize.py'.split(); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','rule','--content',c,'--files',*F],check=True)"`
  - `--files`는 해시를 `new_hashes`에 64자 전체 값으로 남긴다. 여기 든 파일은 모두 17 · 26 · 27에 기록된 값과 같아야 한다(G0-4).
  - 설정 해시는 `config_sha256`(frozen_amendment 줄 제외)이라 블록 본문에 12자로 적었다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(`PYTHONIOENCODING=utf-8`), 저장소 루트, Docker Desktop · Neo4j 켬. 하나라도 실패하면 기록하지 않는다.

0. `pytest -q` 통과. 기대값은 아래 "준비 확인"의 실측값이다. 건너뜀이 그보다 많으면 Neo4j가 꺼진 것이라 통과로 보지 않는다.
1. `git status --porcelain` 출력 없음.
2. 항목 수 27: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`. 다르면 분기 (a).
3. 설정의 `--freeze-hashes` 값 앞 12자가 모두 블록에 있다. 빠지면 분기 (b).
   `python -c "import re,subprocess,sys; q=chr(96)*3; t=open('docs/amend-draft-final-pipeline-20261214.md',encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); m=[l.split()[0] for l in subprocess.run([sys.executable,'eval/run.py','--config','configs/run/answer_q5_final_test.yaml','--freeze-hashes'],capture_output=True,text=True,check=True).stdout.splitlines() if l.strip() and l.split()[1][:12] not in b]; print('G0-3 missing:',m or 0); sys.exit(1 if m else 0)"`
4. 그래프 결과 해시 `e7e6810aa821`: `python scripts/graph_hash.py --evalset eval/evalset/v1-r1`. 그리고 `--files`의 git 밖 파일(Q5 GGUF · `eval_index.*`)의 `prereg.sha256` 앞 12자가 블록에 있다. 그래프가 다르면 분기 (c), 파일이 다르면 분기 (b).
   `python -c "import re,sys,pathlib; sys.path.insert(0,'eval'); import prereg; q=chr(96)*3; t=open('docs/amend-draft-final-pipeline-20261214.md',encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); fs=['models/qwen3-4b/qwen3-4b-Q5_K_M.gguf','data/cache/embed/eval_index.json','data/cache/embed/eval_index.npy','scripts/serve_llama_quant.ps1','scripts/quant_dev.py']; r={f:prereg.sha256(pathlib.Path(f))[:12] in b for f in fs}; print('G0-4',r); sys.exit(0 if all(r.values()) else 1)"`
5. `python eval/prereg.py check` 통과.
6. 기록 전 정규화 미리 보기: `python scripts/prefill_normalize.py --config configs/run/answer_q5_final_test.yaml --task answer --split test --report`가 "문항 1,102 · 캐시 0 · 없음 1,102"를 낸다(Q5 캐시는 아직 비어 있음, 12-14 확인).
- 손으로 `Get-FileHash`로 대조하지 않는다. 텍스트 파일은 LF로 맞춰 재야 한다(`prereg.sha256`).

분기
- (a) 항목 수 ≠ 27: 세 가지를 N(= 항목 수 + 1)으로 고친다. 커밋하고 G0를 처음부터 다시 한다.
  - 설정의 `frozen_amendment`
  - 이 초안 안의 28(제목 · 번호 줄 · 절 제목 · 기록 명령 · 기록 뒤 확인)
  - PLAN 43차 · `docs/week4-notes.md`의 28 · 29 · 30
- (b) 설정 · 코드 · 프롬프트 · 스크립트 · GGUF · 색인 해시가 어긋남: 바뀐 파일과 이유를 사용자에게 알리고, 판단을 받은 뒤에만 블록 값을 고친다. 커밋하고 G0를 처음부터 다시 한다. Q5 GGUF · `eval_index.*`가 다르면 숫자만 고치지 않고 기록을 중단한다(운영점 파일 · 평가용 색인이 바뀐 것).
- (c) 그래프 해시가 다름: 기록을 중단하고 사용자 판단을 받는다(16 (1)).

## 항목 28 기록할 문구

```
최종 파이프라인 test 동결(핵심 성과 3 로컬 행, PREREG 4-5 343 · 344 · 349행 · 4-6, PLAN 4주차 D3 · 43차, 2026-12-14 사용자 결정 · 검토 반영): (1) 구성: 운영점 Q5_K_M(models/qwen3-4b/qwen3-4b-Q5_K_M.gguf 28696206529a, AMENDMENTS 26 (2) · 27의 대체 규칙 운영점) + 베이스 4B few-shot Cypher(어댑터 B 미채택, PREREG 349행 "최종 파이프라인(핵심 성과 3, 4주차 D3)은 '운영점 양자화 + 베이스 4B few-shot Cypher'"). 설정 configs/run/answer_q5_final_test.yaml 807021466cf9(frozen_amendment 줄 제외)는 answer_4b_graph_test.yaml(17)과 model_file · normalizer_model · frozen_amendment 세 값만 다르다(머리 주석 제외). 경로 분류 → 검색 graph → 서브그래프 → 답변 JSON, Cypher는 동결 text2cypher.md 3c7c634bb030 few-shot. 해시(앞 12자): prompt(route.md) 6271dca5adda · eval/run.py 8dff91cca046 · eval/score.py 84f4a2ece25e · eval/score_cypher.py 135386e8dc12 · eval/cypher_exec.py a0bed96dd191 · eval/stats.py aa093174202e · configs/pipeline.yaml d812eee5733a · configs/prompts/answer.md bfb858eec472 · configs/prompts/normalize.md c62810928c3c · configs/prompts/text2cypher.md 3c7c634bb030 · data/aliases/ingredient_ko.tsv 2dfcf688ffd6 · data/cache/embed/eval_index.json ee0daf6051e3 · data/cache/embed/eval_index.npy e94580a90780 · mfds/pipeline/answer.py 4308fc2e1a66 · embed_client.py 2b2b625a7553 · graph.py a1fd883fa342 · llm.py 4f169c3b1a5a · normalize.py 55efa1f1ae0d · retrieve.py 6fd3e561bf41 · route.py 92424cbaa225 · subgraph.py 2e02d1d33a73 · systems.py d593a5b36d50 · vector.py 6b6b86660378 · mfds/refs.py 6dba5b701b25 · scripts/embed_index.py 3e598dbe2c2a · scripts/embed_server.py 1ff41c169962 · scripts/prefill_normalize.py 8425cfea54e8. 설정 해시 외에는 모두 17의 값과 같다. 평가용 그래프 결과 해시 e7e6810aa821(16 (1)). (2) 정규화도 Q5(PLAN 43차 R1): PREREG 299행은 질의 정규화를 "로컬 4B 베이스, 질의 경로 분류와 같은 모델 · 양자화, thinking 끔"으로 정한다. 최종 실행은 경로 분류를 Q5가 하므로 normalizer_model을 Q5 sha 28696206529a로 두고, 실행 전에 Q5 서버로 정규화 캐시를 채운다(prefill_normalize.py, model_check가 서버 모델 파일 sha와 normalizer_model을 대조). AMENDMENTS 26 (6)이 normalizer_model을 기준 Q4 6c80e5d6c692로 둔 것은 Text2Cypher 양자화 비교만 잰 경우였고 26이 그 자리에 "운영 구성(정규화까지 같은 양자화 모델)과는 다르다"고 적었다. 그래서 이 실행의 구어체 행은 운영 구성의 수치이고, 2주차 4B 구어체 행 · 양자화 구어체 행과는 정규화 입력이 다르다. 정규화 캐시 채움은 test 구어체 1,102문항을 한 번 돌리며 폴백 건수 · id는 보고만 한다(prefill_normalize.py 종료 코드 규칙, test는 고치지 않음). (3) 정규화 설정 테스트 규칙 변경(tests/test_normalization_config.py 257d59b3f013, 해시 대상 아님): problems()는 configs/run/*test*.yaml의 normalizer_*(서버 제외)가 모두 같아야 통과시켰다(목적: 비교 실행끼리 정규화 입력을 같게). (2)는 이 목적에서 일부러 벗어나므로 규칙을 넓혔다: normalizer_model이 아닌 normalizer_* 값은 그대로 모두 같아야 하고, normalizer_model은 기준 Q4 sha(테스트 상수, 11 본문과 대조하는 테스트 있음) 또는 그 설정 model_file의 AMENDMENTS new_hashes 기록 sha(GGUF를 다시 해시하지 않음, 기록이 없으면 이 조건 불충족)면 통과한다. 단위 테스트에 다른 모델 sha · 기록 없는 model_file · 다른 normalizer_* 값이 걸리는 경우와 기록 없는 model_file에 기준 sha가 통과하는 경우를 넣었다. 설정을 하위 폴더로 옮겨 검사를 비켜 가는 방법은 쓰지 않았다. (4) 서버: 운영점 Q5를 serve_llama_quant.ps1 047b7a10722d와 같은 인자(-c 8192 -fa on -ctk q8_0 -ctv q8_0 -np 1 -ngl 99 -lv 4, llama.cpp b11913 llama-server.exe a554941be7c4)로 한 번 띄운다. 시작 로그는 utf-8 파일 data/runs/answer_q5_final/server.log로 남긴다(Windows PowerShell 5.1 Tee-Object · 리디렉션은 UTF-16이라 쓰지 않음). 행마다 시작 직전 서버 확인 json data/runs/answer_q5_final/test_<행>.server_check.json을 3주차(26 (7))와 같은 키(at · model_path · model_path_ok · n_ctx · total_slots · layers · lora_adapters · ok)에 server_starts를 더해 저장한다. at은 run meta의 started와 같은 UTC(+00:00 붙은 ISO 8601)로 쓴다(3주차 json의 at은 시간대 없는 KST였음): 층 수는 scripts/quant_dev.py 3dcec0152bfc의 layers_from_log(server.log 텍스트, 26과 같은 기준)로 읽어 37/37, server_starts 1(아니면 실행 중 서버가 다시 켜진 것), /props model_path가 Q5 파일, n_ctx 8192, total_slots 1, /lora-adapters 빈 목록. layers 값은 3주차 json과 같은 문자열 쌍(["37", "37"])으로 적는다(판정 영향 없음). 하나라도 다르면 ok false이고 그 행을 돌리지 않는다. (5) 행 · 순서 · 건수: --set main · refusal · colloquial(주장 행, 정규화 입력), 기록 경로 data/runs/answer_q5_final/test.jsonl · test_refusal.jsonl · test_colloquial.jsonl, evalset eval/evalset/v1-r1, 건수 986 · 150 · 1,102(26 (8)의 답변 건수 상수와 같음). 순서 main → refusal → colloquial. 행 사이에 git 추적 파일을 고치지 않는다. 끊기면 같은 경로로 이어 돌리고, 실행 오류는 PREREG 4-5대로 같은 요청 최대 2회 재시도(--redo-errors)하고 수를 보고한다. 로컬 쪽에 남은 실패는 오답이다. 시연용 그래프 재적재(--wipe)는 세 행의 error가 0이거나 다시 돌릴지 결정이 끝난 뒤에만 한다(그 뒤에는 평가용 그래프가 없음). (6) 다음 단계(이 항목 범위 밖): 세 행의 기록에서 subgraph_file.py export --amendment 28 · verify로 data/runs/subgraph/answer_q5_final/에 서브그래프 파일을 내보내고, 그 sha256 · 건수와 API 설정 configs/run/answer_api_final_test.yaml(answer_api_test.yaml(18)과 서브그래프 경로 · frozen_amendment만 다름)의 해시 · 채점 명령 전문을 29에 기록한 뒤 API 배치를 돌린다. 핵심 성과 3 결과는 30(kind output)으로 동결한다. 17 · 18 · 28 · 29 설정의 hash_files와 mfds/pipeline/*는 30 기록 전에 고치지 않는다(PLAN 43차 R2), 평가용 색인 eval_index.*는 덮어쓰지 않는다(R3, 전체 그래프 색인은 --name full). (7) 이 기록 뒤 위 파일 · 설정을 바꾸면 test 가드가 막는다. 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다.
```

## 기록 뒤 확인

1. `amend` 출력의 `"id"`가 28(분기 (a)를 탔으면 N)이다.
2. `python eval/run.py --config configs/run/answer_q5_final_test.yaml --freeze-hashes` 값 앞 12자가 모두 새 항목에 있다(G0-3 명령을 다시 돌림).
3. `python eval/prereg.py check` 통과.
4. (사용자) 커밋 2 뒤 `git status --porcelain`이 비어 있다.

## 밤 실행(기록 · 커밋 2 뒤)

**실행 환경:** PowerShell, 저장소 루트, `mfds-graphrag` 환경의 파이썬(`PYTHONIOENCODING=utf-8`), Docker Desktop · Neo4j(평가용 그래프) 켬, 임베딩 서버(8083) 켬. 다른 llama-server가 8082를 쓰고 있지 않아야 한다.

1. **서버 기동(utf-8 로그).** `Start-Process`의 리디렉션은 프로세스 출력 바이트를 그대로 쓴다. llama.cpp 로그는 stderr로 나온다.
   ```
   New-Item -ItemType Directory -Force data\runs\answer_q5_final | Out-Null
   Start-Process -FilePath tools\llama.cpp\b11913\llama-server.exe -ArgumentList '-m','models\qwen3-4b\qwen3-4b-Q5_K_M.gguf','--host','127.0.0.1','--port','8082','-c','8192','-fa','on','-ctk','q8_0','-ctv','q8_0','-np','1','-ngl','99','-lv','4' -RedirectStandardError data\runs\answer_q5_final\server.log -RedirectStandardOutput data\runs\answer_q5_final\server.out.log -NoNewWindow
   ```
   `file`이나 `Get-Content -Encoding utf8`로 `server.log`가 UTF-16이 아닌지 한 번 본다.
2. **정규화 채움 → 확인.**
   ```
   python scripts/prefill_normalize.py --config configs/run/answer_q5_final_test.yaml --task answer --split test
   python scripts/prefill_normalize.py --config configs/run/answer_q5_final_test.yaml --task answer --split test --report
   python scripts/prefill_normalize.py --verify-config configs/run/answer_q5_final_test.yaml --split test
   ```
   첫 명령은 서버 모델 파일 sha가 `normalizer_model`(Q5)과 다르면 멈춘다. 마지막 명령이 CacheMiss 0이어야 실행한다. 폴백 건수 · id는 notes에 적는다.
3. **행마다: 서버 확인 json → 실행.** `<행>`은 `main` · `refusal` · `colloquial`.
   ```
   python -c "import json,sys,pathlib,datetime,urllib.request as u; sys.path.insert(0,'scripts'); from quant_dev import layers_from_log; row=sys.argv[1]; d=pathlib.Path('data/runs/answer_q5_final'); L=layers_from_log((d/'server.log').read_text(encoding='utf-8',errors='replace')); g=lambda p: json.load(u.urlopen('http://127.0.0.1:8082'+p,timeout=30)); P=g('/props'); A=g('/lora-adapters'); n=P.get('n_ctx') or P['default_generation_settings']['n_ctx']; mp=P['model_path']; ok_p=pathlib.Path(mp).resolve()==pathlib.Path('models/qwen3-4b/qwen3-4b-Q5_K_M.gguf').resolve(); r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'model_path':mp,'model_path_ok':ok_p,'n_ctx':n,'total_slots':P['total_slots'],'layers':[str(L['layers_gpu']),str(L['layers_total'])],'lora_adapters':A,'server_starts':L['server_starts']}; r['ok']=ok_p and n==8192 and P['total_slots']==1 and L['layers_gpu']==L['layers_total']==37 and L['server_starts']==1 and A==[]; (d/f'test_{row}.server_check.json').write_text(json.dumps(r,ensure_ascii=False,indent=1),encoding='utf-8'); print(r); sys.exit(0 if r['ok'] else 1)" <행>
   ```
   ok가 아니면 그 행을 돌리지 않고 사용자에게 알린다. `/props`의 `n_ctx` 위치는 llama.cpp 판마다 다를 수 있어 두 곳을 본다. 첫 행 전에 출력을 3주차 json(`data/runs/quant/q5/test_answer_main.server_check.json`)과 대조한다.
   ```
   python eval/run.py --config configs/run/answer_q5_final_test.yaml --split test --set main --out data/runs/answer_q5_final/test.jsonl
   python eval/run.py --config configs/run/answer_q5_final_test.yaml --split test --set refusal --out data/runs/answer_q5_final/test_refusal.jsonl
   python eval/run.py --config configs/run/answer_q5_final_test.yaml --split test --set colloquial --out data/runs/answer_q5_final/test_colloquial.jsonl
   ```
   `--freeze-hashes`는 붙이지 않는다(붙이면 해시만 출력하고 끝남). `--evalset` 기본값이 `eval/evalset/v1-r1`이다.
4. **끝난 뒤:** 행별 건수(986 · 150 · 1,102) · error 수 · meta의 `git_dirty` 0 · started · finished를 notes 1절에 적는다. error가 있으면 `--redo-errors`(최대 2회)를 쓸지 사용자와 정한다. 서버는 이 창에서 `Stop-Process`로 끈다(이 실행으로 띄운 프로세스만).

## 준비 확인(2026-12-14, 기록 전)

- `tests/test_normalization_config.py`: 15 통과(규칙 넓힌 뒤, 새 설정 포함 실제 `*test*.yaml` 검사 통과).
- `pytest -q` 전체(Docker Desktop 꺼짐 상태): 868 통과 · 24 건너뜀(합 892 = 12-12 기준 888 · 2에 새 테스트 2개). Neo4j를 켠 G0-0 기대값은 **890 통과 · 2 건너뜀**이다(건너뜀 2는 12-12 기준과 같은 개수).
- `prereg check`: 통과(기준과 같음 26 · AMENDMENTS에 기록된 수정 2, 12-14 검토와 같음).
- 항목 수 27, `--freeze-hashes` 29값 중 설정 해시만 17과 다름(prompt 이하 28값은 17과 같음).
- G0-3 사전 확인: missing 0. G0-4 파일 부분 사전 확인: Q5 GGUF · `eval_index.*` · `serve_llama_quant.ps1` · `quant_dev.py` 모두 블록에 있음. 그래프 결과 해시는 Neo4j를 켠 G0에서 잰다.
- `prefill_normalize.py … --report`: 문항 1,102 · 캐시 0 · 없음 1,102(Q5 캐시 비어 있음, 정상).
