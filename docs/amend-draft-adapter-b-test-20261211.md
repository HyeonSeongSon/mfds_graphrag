# AMENDMENTS 25 초안: 어댑터 B test 동결(LoRA GGUF · 기동 스크립트 · test 설정 · 내부 검증 도구)

- 계기: PREREG 4-6 "어댑터 B 채택(3주차)"은 test 한 번으로만 판정한다. `eval/run.py`의 test 가드(`test_guard`)는 세 가지를 모두 만족할 때만 test를 돌린다. 이 항목은 어댑터 B test 전(D1 플랜 905 ~ 914행)에 그 조건을 채운다.
  - 설정의 `frozen_amendment` 항목이 있다.
  - 그 항목에 `freeze_hashes`의 모든 값(설정 · 프롬프트 · 코드 5개 · `hash_files`)이 앞 12자로 들어 있다.
  - `git status --porcelain`이 0줄이다(:136).
  두 test 설정(`configs/run/t2c_4b_lora_test.yaml` · `t2c_4b_lora_test_raw.yaml`)은 이미 `frozen_amendment: 25`를 담고 있다. 이 줄은 설정 해시에서 빠진다.
- 항목 번호 25는 지금 항목 수 24에서 온 값이다(`id = 항목 수 + 1`, 2026-12-11 확인).
- 전체 순서
  1. (사용자) 준비물을 커밋한다(커밋 1). 대상: 설정 4개(dev 2 · test 2), `tests/test_adapter_configs.py`, 이 초안, `docs/week3-notes.md` 4-3.
  2. 사용자가 아래 블록을 확정한다 → G0 → 기록 → 기록 뒤 확인 → (사용자) `eval/AMENDMENTS.md` 커밋(커밋 2).
  3. test 네 행을 돌린다(블록 (9)). **행 사이에 git 추적 파일을 고치지 않는다**(가드가 dirty로 다음 행을 막음). 행별 서버 확인은 gitignore된 `data/runs/` 아래에 남긴다.
  4. 네 행이 끝난 뒤 채점 → notes · vault 기록 → (사용자) 커밋 3.
- 기록 명령: 블록은 이 파일에서 읽어 인자 목록으로 넘긴다(셸 따옴표를 거치지 않음).
  `python -c "import re,subprocess,sys; q=chr(96)*3; t=open('docs/amend-draft-adapter-b-test-20261211.md',encoding='utf-8').read(); c=re.search(r'^## 항목 25 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); F='models/ft/adapter_b_a/lora-f16.gguf tools/llama.cpp/src-b11913/convert_lora_to_gguf.py scripts/serve_llama_lora.ps1 scripts/ft_val.py scripts/prefill_normalize.py configs/prompts/text2cypher_head.md eval/run.py eval/score.py eval/score_cypher.py eval/cypher_exec.py eval/stats.py configs/prompts/normalize.md data/aliases/ingredient_ko.tsv mfds/pipeline/normalize.py'.split(); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','rule','--content',c,'--files',*F],check=True)"`
  - `--files`는 해시를 `new_hashes`에 64자 전체 값으로 남긴다.
  - 설정 해시는 `config_sha256`(frozen_amendment 줄 제외)이라 블록 본문에 12자로 적었다.
  - `models/ft/` · `tools/`는 git 밖이다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(`PYTHONIOENCODING=utf-8`), 저장소 루트, Neo4j 켬. 하나라도 실패하면 기록하지 않는다.

0. `pytest -q` 통과. 기대값 801 통과 · 1 건너뜀(아래 "준비 확인", 2026-12-11 실측). 건너뜀이 1보다 많으면 Neo4j가 꺼진 것이라 통과로 보지 않는다.
1. `git status --porcelain` 출력 없음.
2. 항목 수 24: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`. 다르면 분기 (a).
3. 두 test 설정의 `--freeze-hashes` 값 앞 12자가 모두 블록에 있다. 빠지면 분기 (b).
   `python -c "import re,subprocess,sys; q=chr(96)*3; t=open('docs/amend-draft-adapter-b-test-20261211.md',encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); cs=['configs/run/t2c_4b_lora_test.yaml','configs/run/t2c_4b_lora_test_raw.yaml']; m=[(c,l.split()[0]) for c in cs for l in subprocess.run([sys.executable,'eval/run.py','--config',c,'--freeze-hashes'],capture_output=True,text=True,check=True).stdout.splitlines() if l.strip() and l.split()[1][:12] not in b]; print('G0-3 missing:',m or 0); sys.exit(1 if m else 0)"`
4. 그래프 결과 해시 `e7e6810aa821`: `python scripts/graph_hash.py --evalset eval/evalset/v1-r1`. 블록에만 있는 git 밖 파일(변환 스크립트 · safetensors · `train_final.jsonl` · 베이스 비교 파일 두 개)의 `prereg.sha256` 앞 12자도 블록에 있어야 한다. 그래프가 다르면 분기 (c), 파일이 다르면 분기 (b).
   `python -c "import re,sys,pathlib; sys.path.insert(0,'eval'); import prereg; q=chr(96)*3; t=open('docs/amend-draft-adapter-b-test-20261211.md',encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); fs=['tools/llama.cpp/src-b11913/convert_lora_to_gguf.py','models/ft/adapter_b_a/lora/adapter_model.safetensors','data/ft/train_final.jsonl','data/runs/t2c_4b/test.jsonl','data/runs/t2c_4b/test_refusal.jsonl','scripts/ft_val.py']; r={f:prereg.sha256(pathlib.Path(f))[:12] in b for f in fs}; print('G0-4',r); sys.exit(0 if all(r.values()) else 1)"`
5. `python eval/prereg.py check` 통과.
- 손으로 `Get-FileHash`로 대조하지 않는다. 텍스트 파일은 LF로 맞춰 재야 한다(`prereg.sha256`).

분기
- (a) 항목 수 ≠ 24(다른 항목이 먼저 들어감): 세 가지를 N(= 항목 수 + 1)으로 고친다. 커밋하고 G0를 처음부터 다시 한다.
  - 두 test 설정의 `frozen_amendment`
  - 이 초안 안의 25(제목 · 번호 줄 · 절 제목 · 기록 명령 · 기록 뒤 확인)
  - `docs/week3-notes.md` 4-3의 25
  - 설정 해시는 그 줄을 빼고 재므로 블록 (6)은 그대로다.
- (b) 설정 · 코드 · 프롬프트 · 정규화 · 스크립트 · LoRA · 비교 파일 해시가 어긋남: 다음 순서로 처리한다.
  1. 바뀐 파일과 이유를 사용자에게 알린다.
  2. 사용자 판단을 받은 뒤에만 블록 값을 고친다.
  3. 커밋하고 G0를 처음부터 다시 한다.
  - LoRA GGUF · `train_final.jsonl` · 베이스 비교 파일이 다르면 숫자만 고치지 않고 기록을 중단한다(산출물이 바뀐 것이라 블록 (1) · (2) · (9)가 무효).
- (c) 그래프 해시가 다름: 기록을 중단하고 사용자 판단을 받는다(16 (1)의 "그래프가 바뀌면 베이스를 다시 돌린다").

## 항목 25 기록할 문구

```
어댑터 B test 동결(PREREG 4-6 "어댑터 B 채택(3주차)" · 378행 학습 형식, D1 플랜 905 ~ 914행, 2026-12-11 라벨, 사용자 확인): (1) 학습: 설정 (a) r 16 · alpha 16 · lr 2e-4 · 2에폭 · max_len 2048 · 배치 2 × 누적 8(scripts/ft_train.py, AMENDMENTS 24 해시), 데이터 data/ft/train_final.jsonl sha256 51c2f727be5f(D2 최종 5,992문장, train 5,413 · val 579, data/ft/card.md), 2026-12-10 20:17 ~ 12-11 01:14(KST), 실측 4.93시간(train_report.json hours), train_loss 0.0251, train split 잘림 0. 학습 설정 규칙(24 (10)): (b)는 다음 두 조건을 모두 만족할 때만 (a) 뒤에 돌린다. ① (a)의 실측 학습 시간이 4시간 이하다 → 4.93시간으로 불충족. ② (a) 종료 시각 + (a) 소요 시간이 12-11 07:00 이내다 → 약 06:10으로 충족. ①이 불충족이라 (b)는 돌리지 않았고 (c)는 24에서 생략했다. 고를 설정이 (a) 하나라 설정 선택 규칙(docs/week3-notes.md 4절)은 쓰지 않는다. (2) 산출물: models/ft/adapter_b_a/lora/adapter_model.safetensors sha256 98500fc08be4, LoRA → GGUF 변환은 변환 예행과 같은 명령(llama.cpp b11913 소스 convert_lora_to_gguf.py sha256 ddb143ac3402, conda env mfds-train, --base models/qwen3-4b/hf --outtype f16) → models/ft/adapter_b_a/lora-f16.gguf 66,095,168바이트(텐서 504) sha256 ad2aaef5c248. (3) 서버: scripts/serve_llama_lora.ps1 sha256 65476d219117로 띄운다(기준 4B Q4_K_M 6c80e5d6c692(AMENDMENTS 11) + --lora, 나머지 인자 -c 8192 · -np 1 · -fa on · -ctk q8_0 -ctv q8_0 · -ngl 99는 16의 4B 기동과 같음, tests/test_adapter_configs.py가 확인). PowerShell 실행 정책에 막히면 같은 인자로 llama-server.exe를 직접 띄운다. 요청마다 어댑터 강도를 바꾸지 않고 서버 전체에 scale 1로 둔다(이 실행은 Cypher 요청만 보냄, 정규화는 아래 (5)처럼 캐시만 읽음). 행별 확인: 행마다 시작 직전에 GET /lora-adapters · /props 모델 경로 · 서버 로그 n_ctx_slot과 GPU 층을 data/runs/t2c_4b_lora/<행>.server_check.json에 저장하고, 어댑터 1개 · 경로가 설정의 LoRA GGUF · scale 1 · 모델 기준 Q4 · n_ctx_slot 8192가 아니면 그 행을 돌리지 않는다. 행 사이에 git 추적 파일을 고치면 가드가 다음 행을 막으므로 notes에는 네 행이 끝난 뒤 옮긴다. (4) 프롬프트 · 코드: 시스템 프롬프트 configs/prompts/text2cypher_head.md 2bc353c6c0ac(학습 system과 같은 바이트, few-shot 없음). 채점 코드 eval/run.py 8dff91cca046 · eval/score_cypher.py 135386e8dc12 · eval/cypher_exec.py a0bed96dd191 · eval/stats.py aa093174202e는 16과 같고, eval/score.py 84f4a2ece25e는 22(구어체 T4-M4 정답 조회 수정)의 값이다. 실행 한도는 16 (4)의 local 값 그대로다. (5) 정규화: 주장 행은 16 (5)에서 4B 베이스가 만든 test 정규화 문장을 캐시로만 읽는다(normalizer_cache_only: true, 미스면 멈춤, LoRA 서버로 정규화하지 않음). normalizer_* 값 · normalize.md c62810928c3c · normalize.py 55efa1f1ae0d · ingredient_ko.tsv 2dfcf688ffd6 · scripts/prefill_normalize.py 8425cfea54e8은 16과 같다. (6) test 설정 해시(frozen_amendment 줄 제외): configs/run/t2c_4b_lora_test.yaml 14f06b45bdf3(주장 행: 공문서 · 거절 · 구어체 + 정규화 입력), configs/run/t2c_4b_lora_test_raw.yaml da010f6f6cf8(구어체 보조 행: 정규화 없이 원래 입력). 두 설정 모두 hash_files에 LoRA GGUF와 serve_llama_lora.ps1이 있다. dev 설정 t2c_4b_lora.yaml · t2c_4b_lora_norm.yaml과 값이 같고, 주장 행만 hash_files에 prefill_normalize.py가 더 있다. (7) 내부 검증 scripts/ft_val.py sha256 b2a1137c5be2: 학습 데이터 val split의 정확 일치. 기록 시점에는 실행하지 않았다. (b)를 돌리지 않아 설정 선택에 쓰지 않는 보고용이며, test 뒤 --tag a로 돌려 eval/ft_val_a.json을 보고한다. (8) dev 결과(탐색, 이 기록 전에 본 값, data/runs/t2c_4b_lora/ dev 기록, T2 · T4 · T6 70문항 주 지표, 베이스는 2주차 dev 기록): 공문서 베이스 4B few-shot 54.3% → 어댑터 51.4%(−2.9%p, p=0.83), 구어체 정규화 켬 41.4% → 41.4%(p=1.0), 정규화 끔 17.1% → 21.4%(p=0.55), 거절 20 60% → 80%(공문서) · 90%(켬) · 95%(끔). (9) 실행 범위와 판정: 순서는 주장 설정으로 공문서 450(--out data/runs/t2c_4b_lora/test.jsonl) → 거절 150(--set refusal, test_refusal.jsonl) → 구어체 600(--set colloquial, test_colloquial.jsonl) → 보조 설정으로 구어체 600(test_colloquial_raw.jsonl), 예상 약 75분. 구어체 보조 행은 줄이지 않는다(PREREG 369행 (2)는 돌리기 전에 정하게 함. PLAN 246행 판단 시점 '어댑터 B test가 그날 밤 양자화 dev 선별 전에 끝나지 않을 것 같음'에 해당하지 않아 6번은 적용하지 않음). 비교 대상은 2주차 베이스 4B few-shot test 기록 data/runs/t2c_4b/test.jsonl eca711396884 · test_refusal.jsonl 080942a3ac3b(23)와 8B 기록(추가 실행 없음, PREREG 353행). 채택(PREREG 345행): 같은 기준 Q4 파일 위에서 Text2Cypher 주 지표(450 전체)의 어댑터 B − 베이스 4B few-shot 점 추정 차이가 +10%p 이상이고 McNemar p < 0.05이면 채택한다(score_cypher.py adopt_rule). heldout_law와 held-out 의도는 문항 수가 155개 미만이면 기술 통계로만 보고한다. 구어체 행(PREREG 352행): 채택 판정은 위 공문서 행 기준 그대로이고, 구어체 Text2Cypher 450의 주 지표 · McNemar를 함께 보고한다. 구어체 행에서 베이스 대비 차이가 공문서 행보다 크면 그 점을 따로 적는다. 미채택이면 PREREG 346 ~ 351행을 따른다: test 판정은 한 번만 하고, 미채택 뒤 학습 데이터 · 설정을 바꿔 다시 학습한 어댑터는 같은 test에 대지 않고 dev 결과만 '탐색적'으로 보고한다. (10) 이 기록 뒤 위 파일 · 설정을 바꾸면 test 가드가 막는다. 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다.
```

## 기록 뒤 확인

1. `amend` 출력의 `"id"`가 25(분기 (a)를 탔으면 N)다.
2. 두 설정의 `python eval/run.py --config <설정> --freeze-hashes` 값 앞 12자가 모두 새 항목에 있다.
3. `python scripts/prefill_normalize.py --verify-config configs/run/t2c_4b_lora_test.yaml --split test` 결과가 CacheMiss 0이다.
4. (사용자) 커밋 2 뒤 `git status --porcelain`이 비어 있다.

## test 실행과 채점(기록 · 커밋 2 뒤)

- 서버(8082)를 띄우고 행마다 `<행>.server_check.json`을 저장한 뒤 실행한다(블록 (3)).
  ```
  python eval/run.py --config configs/run/t2c_4b_lora_test.yaml --split test --out data/runs/t2c_4b_lora/test.jsonl
  python eval/run.py --config configs/run/t2c_4b_lora_test.yaml --split test --set refusal --out data/runs/t2c_4b_lora/test_refusal.jsonl
  python eval/run.py --config configs/run/t2c_4b_lora_test.yaml --split test --set colloquial --out data/runs/t2c_4b_lora/test_colloquial.jsonl
  python eval/run.py --config configs/run/t2c_4b_lora_test_raw.yaml --split test --set colloquial --out data/runs/t2c_4b_lora/test_colloquial_raw.jsonl
  ```
- 채점(G = `data/runs/gold/t2c_gold_v1-r1.json`):
  ```
  python eval/score_cypher.py score --split test --gold G --run base=data/runs/t2c_4b/test.jsonl,data/runs/t2c_4b/test_refusal.jsonl --run lora=data/runs/t2c_4b_lora/test.jsonl,data/runs/t2c_4b_lora/test_refusal.jsonl --run 8b=data/runs/t2c_8b/test.jsonl,data/runs/t2c_8b/test_refusal.jsonl --compare lora:base --compare lora:8b --out data/runs/t2c_4b_lora/test_score.json
  python eval/score_cypher.py score --split test --colloquial --gold G --run base_on=data/runs/t2c_4b/test_colloquial.jsonl --run lora_on=data/runs/t2c_4b_lora/test_colloquial.jsonl --run base_raw=data/runs/t2c_4b/test_colloquial_raw.jsonl --run lora_raw=data/runs/t2c_4b_lora/test_colloquial_raw.jsonl --run 8b_on=data/runs/t2c_8b/test_colloquial.jsonl --compare lora_on:base_on --compare lora_raw:base_raw --compare lora_on:8b_on --out data/runs/t2c_4b_lora/test_colloquial_score.json
  ```
- 새 구어체 채점 결과의 `colloquial_exclusions`(ids · moved · lost · wrong)가 2주차 `data/runs/score_test/t2c_colloquial.json`의 같은 키와 같은지 비교한다. 제외 문항이 같아야 짝 비교가 맞다.

## 준비 확인(2026-12-11, 기록 전)

- `pytest -q`: 801 통과 · 1 건너뜀(이전 793 · 1에 `tests/test_adapter_configs.py` 8개를 더한 값). G0-0의 기대값이다.
- G0-3: missing 0(두 설정, 13 · 9개 값)
- G0-4: 그래프 결과 해시 e7e6810aa821, 파일 6개 모두 블록에 있음
- `prefill_normalize.py --verify-config configs/run/t2c_4b_lora_test.yaml --split test`: 성공 600 · CacheMiss 0
