# AMENDMENTS 17 초안: 2주차 D5 오전 동결(파이프라인 설정 · 경로 분류 · 답변 프롬프트 · 기본 검색 방식 · 검색 색인 · 검색 · 4B 답변 test 설정)

- 기록: `python eval/prereg.py amend --kind rule --content "<아래 한 줄>" --files configs/pipeline.yaml configs/prompts/answer.md configs/prompts/normalize.md configs/prompts/route.md configs/prompts/text2cypher.md data/aliases/ingredient_ko.tsv data/cache/embed/eval_index.json data/cache/embed/eval_index.npy data/cache/embed/eval_texts.jsonl eval/cypher_exec.py eval/run.py eval/score.py eval/score_cypher.py eval/stats.py mfds/pipeline/answer.py mfds/pipeline/embed_client.py mfds/pipeline/graph.py mfds/pipeline/llm.py mfds/pipeline/normalize.py mfds/pipeline/retrieve.py mfds/pipeline/route.py mfds/pipeline/subgraph.py mfds/pipeline/systems.py mfds/pipeline/vector.py mfds/refs.py scripts/embed_index.py scripts/embed_server.py scripts/prefill_normalize.py scripts/subgraph_file.py`
  - 29개 파일이다.
    - config `hash_files` 합집합 21개
    - 경로 분류 프롬프트(`prompt_file`) `route.md`
    - 실행 · 채점 코드(`CODE_FILES`) 5개
    - `subgraph_file.py`
    - 색인 입력 텍스트 `eval_texts.jsonl`
  - `--files`는 파일마다 sha256 64자 전체를 항목의 `new_hashes`에 남긴다. test 가드(`eval/run.py` `test_guard`)와 `subgraph_file.py --amendment`는 항목 전체(`json.dumps`)에서 앞 12자를 찾으므로, `new_hashes`도 대조 대상이다.
  - 블록 본문에 손으로 적어야 하는 값은 두 가지다.
    - config 해시: `config_sha256`(`frozen_amendment` 줄을 뺀 내용)이라 파일 sha256과 다르다.
    - 저장소 밖 값: 임베딩 가중치 64자, 4B gguf.
  - 그 밖의 해시는 읽기 편하라고 12자로 적는다.
- 계기
  - PREREG 4-7 386행 "D5 오전의 파이프라인 설정 · 질의 경로 분류 프롬프트 · 답변 프롬프트 해시", PLAN 154행 D5 오전 파이프라인 동결
  - PREREG 313행 기본 검색 방식 "2주차 D4 dev로 정하고 동결 때 기록"
  - 검색 test와 4B 답변 test의 test 가드(`freeze_hashes`)는 config · 프롬프트 · `CODE_FILES` · `hash_files` 해시가 모두 `frozen_amendment` 항목 하나에 있어야 풀린다. 그래서 16과 같은 값(`eval/*.py` 등)도 이 항목에 다시 적는다.
- 기록 조건
  - 준비물(이 초안 · `configs/run/` 새 config 11개)을 커밋한 뒤 기록한다.
  - 기록 전에 아래 블록을 사용자가 확정하고, 아래 G0를 모두 통과해야 한다.
  - 기록 뒤 test config 10개에 `frozen_amendment: 17`을 넣고 `eval/AMENDMENTS.md`와 함께 커밋한다. 설정 해시는 그 줄을 빼고 재므로 블록 (7)은 그대로다.
- 항목 번호 17은 지금 항목 수 16에서 온 값이다(`id = 항목 수 + 1`). 2026-12-04 확인 기준은 HEAD `1d616e0`, 항목 수 16이다.
  - 기록 직전에 G0-2로 다시 확인하고, 기록 직후 `amend`가 출력하는 `"id"`가 17이어야 한다.
  - 번호가 어긋나면 test 가드가 "AMENDMENTS 항목 N이 없다" 또는 "해시가 없음"으로 멈춘다. 조용히 통과하지 않는다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬으로, 저장소 루트에서 돌린다.
- PowerShell: `conda activate mfds-graphrag` 뒤 `python`, 또는 `C:\Users\kikki\miniconda3\envs\mfds-graphrag\python.exe`
- Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`
- Bash에서 그냥 `python`을 쓰면 Windows 스토어 별칭으로 잡혀 아무것도 출력하지 않고 끝난다(exit 49). `mfds-train` 환경에는 pytest가 없다.

**필요한 서버:**
- Neo4j: 평가용 그래프
- 임베딩 서버 8083: `mfds-train` 환경 `scripts/embed_server.py --port 8083`

하나라도 실패하면 기록하지 않는다. "블록"은 아래 "`## 항목 N 기록할 문구`" 절 아래 첫 코드 펜스의 내용이다. 기대 해시는 블록 안 숫자를 쓰고, 이 절에는 고정하지 않는다.

0. `pytest -q` 통과(통과 · 건너뜀 수를 적는다).
1. `git status --porcelain` 출력 없음.
2. 항목 수 = 블록 번호 − 1(지금은 16): `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`. 다르면 분기 (a).
3. **config 11개의 `--freeze-hashes` 값이 모두 항목 본문에 있음.**
   - 항목 본문은 기록 뒤 블록 + `new_hashes`이므로, 기록 전에는 블록 + `--files` 29개를 지금 잰 64자로 흉내 낸다.
   - config 해시는 블록에만 있다. `--files`가 29개가 아니어도 실패다.
   - 빠지면 분기 (b1).
   `python -c "import re,subprocess,sys,pathlib; sys.path.insert(0,'eval'); import prereg; q=chr(96)*3; D='docs/amend-draft-d5-freeze-20261204.md'; C='configs/run'; t=open(D,encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); fs=re.search(r'--files ([^'+chr(96)+r']+)'+chr(96),t).group(1).split(); body=b+' '+' '.join(prereg.sha256(pathlib.Path(f)) for f in fs); cs=['graph_test','graph_test_raw','vector_test','vector_test_raw','hybrid_test','hybrid_test_raw','answer_4b_graph_test','answer_4b_vector_test','answer_4b_hybrid_test','answer_4b_graph_test_raw','answer_4b_graph_dev']; m=[(c,l.split()[0]) for c in cs for l in subprocess.run([sys.executable,'eval/run.py','--config',C+'/'+c+'.yaml','--freeze-hashes'],capture_output=True,text=True,check=True).stdout.splitlines() if l.strip() and l.split()[1][:12] not in body]; print('G0-3 files',len(fs),'missing:',m or 0); sys.exit(1 if m or len(fs)!=29 else 0)"`
4. **가드 밖 값 대조.** 블록 (4) · (5)를 기준으로 한다.
   - `subgraph_file.py`의 앞 12자가 블록에 있음
   - 임베딩 상수(`scripts/embed_index.py` `REVISION` · `WEIGHTS_SHA256`)가 블록 · 색인 메타와 같음
   - 디스크의 `model.safetensors` sha256이 `WEIGHTS_SHA256`과 같음
     - 경로: 기본 HF 캐시 `~/.cache/huggingface/hub/…/snapshots/<REVISION>/`
     - 서버는 로드할 때 한 번만 확인한다.
   - `eval_texts.jsonl`이 색인 메타 `texts_sha256`과 같음
   - 4B gguf 앞 12자가 블록과 AMENDMENTS 11 값 `6c80e5d6c692`과 같음
   - `serve_llama.ps1` 앞 12자가 16 (4) 값 `30efdb746f79`과 같고 블록 (5)에 있음
   - `pipeline.yaml`의 `normalize_position` · `answer.retrieval`이 `before_route` · `graph`
   - 어긋나면: `subgraph_file.py` · `serve_llama.ps1` · `pipeline.yaml`은 분기 (b1), 임베딩 · 텍스트 · gguf는 분기 (b2).
   `python -c "import re,sys,json,pathlib; sys.path.insert(0,'eval'); sys.path.insert(0,'scripts'); sys.path.insert(0,'.'); import prereg, embed_index as E; from mfds.pipeline import retrieve; P=pathlib.Path; q=chr(96)*3; D='docs/amend-draft-d5-freeze-20261204.md'; t=open(D,encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); s5=b.split(' (5) 답변 실행 설정')[1].split(' (6) 정규화')[0]; m=json.load(open('data/cache/embed/eval_index.json',encoding='utf-8')); st=P.home()/'.cache/huggingface/hub/models--dragonkue--snowflake-arctic-embed-l-v2.0-ko/snapshots'/E.REVISION/'model.safetensors'; g=prereg.sha256(P('models/qwen3-4b/qwen3-4b-Q4_K_M.gguf'))[:12]; s=prereg.sha256(P('scripts/serve_llama.ps1'))[:12]; pl=retrieve.load_pipeline(); r={'subgraph_file':prereg.sha256(P('scripts/subgraph_file.py'))[:12] in b,'revision':E.REVISION in b and m['revision']==E.REVISION,'weights_const':E.WEIGHTS_SHA256 in b and m['weights_sha256']==E.WEIGHTS_SHA256,'weights_disk':prereg.sha256(st)==E.WEIGHTS_SHA256,'texts':prereg.sha256(P('data/cache/embed/eval_texts.jsonl'))==m['texts_sha256'],'gguf_4b':g=='6c80e5d6c692' and g in b,'serve(5)':s=='30efdb746f79' and s in s5,'pipeline':(pl.get('normalize_position'),pl['answer']['retrieval'])==('before_route','graph')}; print('G0-4',r); sys.exit(0 if all(r.values()) else 1)"`
   **서빙 중인 임베딩 모델 확인**
   - 색인 문서 중 200자 이상에서 가장 짧은 3개를 접두어 없이 서버 `/embed`에 보낸다. 문서 접두어는 색인 메타 `doc_prefix` `''`이고, 서버는 받은 텍스트를 그대로 임베딩한다.
   - 색인 행과의 코사인이 모두 0.999 이상이어야 한다. 색인은 GPU fp32, 서버는 CPU fp32다.
   - `/health`의 revision은 상수라서 검증 수단이 아니다.
   - 어긋나면 분기 (b2).
   `python -c "import json,sys,numpy as np,requests; m=json.load(open('data/cache/embed/eval_index.json',encoding='utf-8')); V=np.load('data/cache/embed/eval_index.npy',mmap_mode='r'); ix={i:k for k,i in enumerate(m['ids'])}; T=[json.loads(l) for l in open('data/cache/embed/eval_texts.jsonl',encoding='utf-8')]; T=sorted([x for x in T if x['id'] in ix and len(x['text'])>=200],key=lambda x:(len(x['text']),x['id']))[:3]; r=requests.post('http://127.0.0.1:8083/embed',json={'texts':[m['doc_prefix']+x['text'] for x in T]},timeout=600).json(); c=[float(np.dot(np.asarray(v,np.float32),np.asarray(V[ix[x['id']]],np.float32))) for v,x in zip(r['vectors'],T)]; print('G0-4 embed',[(x['id'],round(s,6)) for x,s in zip(T,c)]); sys.exit(0 if min(c)>=0.999 else 1)"`
   **평가용 그래프:** `python scripts/graph_hash.py --evalset eval/evalset/v1-r1 --content`를 돌린다.
   - 결과 해시 `e7e6810aa821…`, 내용 해시 `77c915368730…`, 노드 46,975 · 엣지 89,292가 AMENDMENTS 16 (1)과 같아야 한다.
   - 검색 · 답변 test는 살아 있는 Neo4j를 읽는다.
   - 어긋나면 분기 (b2).
5. `python eval/prereg.py check` 통과.
- 손으로 `Get-FileHash`로 대조하지 않는다. `prereg.sha256`은 텍스트 파일을 LF로 맞춰 잰다.
- 큰 파일(`eval_index.npy` 192MB, gguf · safetensors 각 수 GB)을 읽으므로 G0-3 · G0-4는 몇 분 걸린다.

분기(N = G0-2에서 읽은 항목 수 + 1):
- **(a) 번호가 어긋남(항목 수 ≠ 블록 번호 − 1):**
  - 이 초안 안의 모든 17(제목 · 머리말 · 절 제목 · 기록 뒤 확인의 id)을 N으로, 기대값 16을 N−1로 고친다. "2026-12-04 확인 기준"은 사실 기록이라 두고 "G0에서 N−1 확인"을 덧붙인다.
  - `docs/week2-notes.md` D5 항목의 17 · 16도 N · N−1로, 18도 N+1로 고친다(해시 대상 아님).
  - test config의 `frozen_amendment`는 기록 뒤에 넣으므로 고칠 것이 없다.
  - 커밋하고 G0를 처음부터 다시 한다.
- **(b1) 저장소 안 값이 어긋남:** 코드 · 프롬프트 · config · `pipeline.yaml` · `subgraph_file.py` · `serve_llama.ps1`이 해당한다.
  - 바뀐 파일의 새 해시로 블록의 해당 값을 고친다.
  - 커밋하고, 무엇이 왜 바뀌었는지 사용자에게 알린 뒤 G0를 처음부터 다시 한다.
- **(b2) 저장소 밖 값이 어긋남:** 그래프 · 임베딩 가중치 · 서빙 모델 코사인 · 색인 입력 텍스트 · 4B gguf가 해당한다.
  - 기록을 중단하고 사용자 판단을 받는다. 숫자만 고쳐 쓰지 않는다.
  - 그래프나 검색 색인이 바뀐 것이면 D4 dev 결정(기본 검색 방식 · 정규화)의 근거가 무효가 될 수 있다.

## 항목 17 기록할 문구

```
2주차 D5 오전 동결(PREREG 4-7 386행 "D5 오전의 파이프라인 설정 · 질의 경로 분류 프롬프트 · 답변 프롬프트 해시", PREREG 313행 기본 검색 방식, 2026-12-04 라벨, 사용자 확인, 검색 test · 4B 답변 test 첫 실행 전): (1) 파이프라인 설정 configs/pipeline.yaml d812eee5733a: 정규화 위치 normalize_position = before_route(AMENDMENTS 16 (5) 결정 그대로). 기본 검색 방식 answer.retrieval = graph(PREREG 313행 "2주차 D4 dev로 정하고 동결 때 기록"; 기준은 결과를 보기 전에 커밋한 docs/week2-notes.md "그래프 검색 개선 · 기본 검색 방식 결정 기준": main dev 합산 1위가 현재 값(vector)과 3건 이상 차이일 때만 바꿈. dev 합산 main graph 80 · hybrid 64 · vector 53 / 133, 구어체(정규화 켬) graph 69 · hybrid 59 · vector 51 / 133 → graph. PLAN 718행 예상(hybrid)과 다름. dev 수치이며 test 일반화 주장이 아님). 그래프 검색은 hops 2와 기본값 그대로(D4 시도 3개 모두 채택 조건 미달). 답변용 서브그래프 예산 max_chars 3,900 · body_chars 1,500 · neighbor_chars 120(글자 수 예산이라 서버 없이 결정적, dev 최대 약 3천 토큰). (2) 프롬프트: 질의 경로 분류 configs/prompts/route.md 6271dca5adda(경로 cypher · search · refuse, 출력 상한 128), 답변 configs/prompts/answer.md bfb858eec472, cypher 경로의 Text2Cypher configs/prompts/text2cypher.md 3c7c634bb030 · 정규화 configs/prompts/normalize.md c62810928c3c(둘 다 AMENDMENTS 16 값과 같음). (3) 코드: 답변 · 경로 mfds/pipeline/answer.py 4308fc2e1a66(답변 JSON 스키마 SCHEMA {answer, citations, verdict, number, refuse}, 로컬 llama.cpp json_schema와 API strict에 같게 씀. AMENDMENTS 16 (4)가 이 항목으로 넘긴 값) · mfds/pipeline/subgraph.py 2e02d1d33a73 · mfds/pipeline/route.py 92424cbaa225 · mfds/pipeline/llm.py 4f169c3b1a5a, 검색 mfds/pipeline/systems.py d593a5b36d50 · mfds/pipeline/retrieve.py 6fd3e561bf41 · mfds/pipeline/graph.py a1fd883fa342 · mfds/pipeline/vector.py 6b6b86660378 · mfds/pipeline/embed_client.py 2b2b625a7553 · mfds/refs.py 6dba5b701b25, 정규화 mfds/pipeline/normalize.py 55efa1f1ae0d · scripts/prefill_normalize.py 8425cfea54e8(16과 같음), 실행 · 채점 eval/run.py 8dff91cca046 · eval/score.py 34981d86ab54 · eval/score_cypher.py 135386e8dc12 · eval/cypher_exec.py a0bed96dd191 · eval/stats.py aa093174202e(16 (3)과 같음), 서브그래프 파일 도구 scripts/subgraph_file.py 3f91cb26c5c7(18의 입력 파일을 만든다). (4) 검색 색인 · 임베딩(PLAN 29차가 D4 동결 기록 대상으로 정했으나 AMENDMENTS 16에 빠져 있어, 이 값을 쓰는 검색 · 답변 test의 첫 실행 전인 이 항목에 기록): 벡터 색인 data/cache/embed/eval_index.npy e94580a90780(47,005 × 1024, float32, CLS + L2) · eval_index.json ee0daf6051e3, 색인 입력 텍스트 data/cache/embed/eval_texts.jsonl 65b9f0e9e80e(eval_index.json의 texts_sha256과 같음), 임베딩 모델 dragonkue/snowflake-arctic-embed-l-v2.0-ko 리비전 55ec6e9358a56d56af759bc8372e970caf8c305f, 가중치 model.safetensors sha256 0b874517f0fd02dd9510fa2733aacaad1def6086387c88d1a21f4041351e15b0(저장소 밖 HF 캐시, 기록 직전 디스크 값 대조), 문서 접두어 없음 · 질의 접두어 "query: " · max_length 8192 · fp32. 모델 · 리비전 · 가중치 상수 scripts/embed_index.py 3e598dbe2c2a, 질의 임베딩 서버 scripts/embed_server.py 1ff41c169962(로드할 때 가중치 sha256 확인, 응답 revision은 상수라 검증 수단이 아님). 서빙 중인 모델은 기록 직전 색인 문서 3개를 서버로 다시 임베딩해 색인 행과 코사인 0.999 이상으로 확인했다. 성분 한글명 사전 data/aliases/ingredient_ko.tsv 2dfcf688ffd6(16과 같음, 정규화와 graph 시작 노드에 쓰임). 평가용 그래프는 AMENDMENTS 16 (1) 그대로(기록 직전 결과 해시 e7e6810aa821 · 내용 해시 77c915368730 다시 확인). (5) 답변 실행 설정: 로컬 한도는 AMENDMENTS 16 (4)와 같음(eval/run.py DEFAULT_LIMITS local: 응답 대기 300초 · max_tokens 2048 · 재시도 2, 연속 3문항 error면 중단, Cypher 5.0초 · 200행). 경로 분류 출력 상한 128, 온도 0, thinking 끔. 서버 실행 조건은 16 (4)와 같음(scripts/serve_llama.ps1 30efdb746f79, 4B -ngl 99 · -c 8192 · -np 1). 모델 4B Q4_K_M sha256 6c80e5d6c692(AMENDMENTS 11, 정규화 모델과 같음); config에는 경로 · 문자열만 들어가므로 4B 행마다 시작 전에 서버 /props의 모델 파일과 n_ctx 8192를 확인한다. 구어체 답변은 답변 프롬프트에 원래 구어체 질문을, 경로 분류 · 검색 · Text2Cypher · 서브그래프에는 정규화 문장을 쓴다(PREREG 344행, before_route). 경로가 refuse이면 빈 서브그래프로 답변 모델을 부른다(거절도 모델의 답). 한계: 서브그래프 파일에 4B 경로 분류가 들어가므로 8B · API도 4B 분류를 물려받고, 거절 세트 거절 정확도는 4B 분류에 크게 좌우되며, 거절로 잘못 분류된 정상 질문은 모든 구성에서 빈 근거로 답한다(PREREG 312 · 343행 같은 서브그래프 설계의 결과, 보고서 한계에 적음). (6) 정규화: AMENDMENTS 16 (5)와 같은 구성(4B · 온도 0 · max_tokens 512 · thinking 끔, normalizer_* 값 D4와 같음)이고 검색 · 답변 test config는 normalizer_cache_only: true로 캐시만 읽는다. 정규화는 orig_id가 있는 구어체 문항에만 적용된다(공문서 행 입력은 바꾸지 않음). 이 기록 뒤 4B 서버로 scripts/prefill_normalize.py --task retrieval(graph_test.yaml) · --task answer(answer_4b_graph_test.yaml)를 한 번 돌려 test 정규화 문장을 채운다(폴백 건수 · id는 보고만, 서버 오류일 때만 중단). 캐시 키는 normalizer_* 값과 문장으로 정해지므로 세 검색 방식과 답변 3종이 같은 문장을 쓴다(PREREG 299행). --verify-config 6개 CacheMiss 0을 확인한 뒤 test를 돌린다. (7) config 해시(frozen_amendment 줄 제외, 기록 뒤 test config 10개에 frozen_amendment: 17을 넣는다): 검색 test configs/run/graph_test.yaml 408f4b7992e7 · configs/run/vector_test.yaml cadaf4f99fab · configs/run/hybrid_test.yaml b9b2b598a58a(공문서 main headline, 가림 보조 행 unmasked · law_masked(T1 · T3), 구어체 주장 행(정규화 입력)), configs/run/graph_test_raw.yaml d9d799b23a59 · configs/run/vector_test_raw.yaml e5b48fe90fb3 · configs/run/hybrid_test_raw.yaml 3ac2f54197fc(구어체 보조 행: 정규화 없이 원래 입력, PREREG 299행), 4B 답변 test configs/run/answer_4b_graph_test.yaml 2bc7b2dbbbb9(main · 거절 · 구어체 주장 행, 서브그래프 파일 원천) · configs/run/answer_4b_vector_test.yaml 65ff19bd15ee · configs/run/answer_4b_hybrid_test.yaml f51d063cbbff(main · 거절, 검색 3종 비교), configs/run/answer_4b_graph_test_raw.yaml cb78b1304a02(구어체 보조 행: normalize_position none, 원래 입력), dev 재생성 configs/run/answer_4b_graph_dev.yaml bfd6de29d163(test 가드 대상 아님, answer_4b_graph_test.yaml과 normalizer_cache_only(false)만 다름. 이 동결 코드로 4B graph dev 서브그래프 파일을 다시 만들어 3주차 양자화 dev 선별에 씀). 모든 config의 hash_files 해시는 위 (1)~(4)와 같다. (8) 실행 순서: 4B 서버로 검색 test 전부와 4B 답변 test 전부(main · 거절 · 구어체 · 구어체 raw) → 4B graph dev 다시 만들기 → split × set별 scripts/subgraph_file.py export --amendment 17 · verify → AMENDMENTS 18. 실행 사이마다 저장소 clean. (9) 이 기록 뒤 위 파일 · config를 바꾸면 test 가드가 막으며, 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다. 17과 18 사이에는 answer.py · subgraph.py · systems.py · llm.py · answer.md · pipeline.yaml을 고치지 않는다(18의 서브그래프 파일과 8B · API 답변이 같은 코드 위에 있어야 함). 18 범위: 서브그래프 파일 전부의 sha256 · 건수, 8B 파일 모드 · API 배치 config의 --freeze-hashes(scripts/api_answer_batch.py 포함).
```

## 기록 뒤 확인
1. `amend` 출력의 `"id"`가 17이다(분기 (a)를 탔으면 N).
2. test config 10개의 `--freeze-hashes` 값 앞 12자가 모두 새 항목 본문(`json.dumps`)에 있다. G0-3 명령에서 `body`를 `json.dumps(prereg.amendments_entries()[-1],ensure_ascii=False)`로 바꿔 돌린다.
3. test config 10개(dev 제외)에 `frozen_amendment: 17`을 넣는다. 그 뒤 `config_sha256` 값이 블록 (7)과 그대로인지 확인한다.
4. 커밋(`eval/AMENDMENTS.md` · config 10개) 뒤 `git status --porcelain`이 비어 있다.
5. **사전 채움 직전에 8082가 4B 서버인지 확인한다.**
   - 왜 필요한가
     - `run.py`는 config `model_file` 해시만 기록하고, 서버가 실제로 올린 모델과 대조하지 않는다.
     - 정규화 캐시 키는 config의 `normalizer_model` 문자열이다(`normalize.py` 17행).
     - 그래서 8B 서버로 채우면 8B 문장이 4B 캐시로 저장되고, `--verify-config`도 CacheMiss 0으로 통과한다.
   - 확인 방법
     - `/props`의 `model_path`가 `qwen3-4b-Q4_K_M.gguf`이고 `n_ctx` 8192 · `total_slots` 1인지 본다.
     - 아니면 `scripts/serve_llama.ps1 -Model 4b`(기본 `-Ngl`)로 띄우고 다시 본다.
     - 서버 로그의 `n_ctx_slot` 8192와 GPU에 올린 층 수를 실행 메모에 적는다.
     - week2-notes 240행 D4 사전 채움 전 확인과 같은 형식이다.
6. 사전 채움을 한다.
   - `python scripts/prefill_normalize.py --config configs/run/graph_test.yaml --task retrieval --split test`
   - `python scripts/prefill_normalize.py --config configs/run/answer_4b_graph_test.yaml --task answer --split test`
   - 폴백 건수 · id는 보고만 한다.
7. `python scripts/prefill_normalize.py --verify-config configs/run/graph_test.yaml configs/run/vector_test.yaml configs/run/hybrid_test.yaml configs/run/answer_4b_graph_test.yaml configs/run/answer_4b_vector_test.yaml configs/run/answer_4b_hybrid_test.yaml --split test`에서 6개 모두 CacheMiss 0이어야 한다.
8. `python scripts/backup_manifest.py make norm --tag 1204`. 반드시 `--tag`를 붙인다.
