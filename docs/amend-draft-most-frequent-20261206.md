# AMENDMENTS 20 초안: 최빈 조문 기준선 test 동결(PREREG 4-5 300 · 301행)

- 기록: `python eval/prereg.py amend --kind rule --content "<아래 한 줄>" --files configs/run/most_frequent_test.yaml eval/cypher_exec.py eval/run.py eval/score.py eval/score_cypher.py eval/stats.py`
  - 6개 파일이다: test config 1 + CODE_FILES 5. 파일마다 sha256 64자가 `new_hashes`에 남는다.
  - config 해시(`config_sha256`, `frozen_amendment` 줄을 뺀 내용)는 파일 sha256과 달라 블록에 손으로 적는다.
  - 이 config는 프롬프트 · `hash_files`가 없어 `--freeze-hashes`가 config + CODE_FILES 5개만 낸다.
- 계기: E-15 채점(2026-12-06) 중 PREREG 300 · 301행의 최빈 조문 기준선 행에 test 실행 · 동결 config가 없음을 찾았다(dev만 2026-12-02 실행). 핵심 성과 2 동결(12-07 오전) 전에 채운다.
- 기록 조건: config · 이 초안을 커밋한 뒤 아래 G0를 통과하고 사용자가 확정한다. 기록 뒤 config에 `frozen_amendment: 20`을 넣고 커밋한 다음 test 1행을 돈다.
- 항목 번호 20은 항목 수 19에서 온 값이다. 기록 직후 `amend` 출력의 `"id"`가 20이어야 한다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`), 저장소 루트. **Neo4j를 켠다**(G0-4와 test 실행이 동결 그래프를 읽는다).

0. `pytest -q` 통과(Neo4j 켬, 통과 · 건너뜀 수를 적는다).
1. `git status --porcelain` 출력 없음.
2. 항목 수 19: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`.
3. `--freeze-hashes` 값이 모두 블록 + `--files` 6개의 64자에 있음:
   `python -c "import re,subprocess,sys,pathlib; sys.path.insert(0,'eval'); import prereg; q=chr(96)*3; t=open('docs/amend-draft-most-frequent-20261206.md',encoding='utf-8').read(); b=re.search(r'^## 항목 \d+ 기록할 문구\n.*?'+q+r'\n(.*?)\n'+q,t,re.S|re.M).group(1); fs=re.search(r'--files ([^'+chr(96)+r']+)'+chr(96),t).group(1).split(); body=b+' '+' '.join(prereg.sha256(pathlib.Path(f)) for f in fs); out=subprocess.run([sys.executable,'eval/run.py','--config','configs/run/most_frequent_test.yaml','--freeze-hashes'],capture_output=True,text=True,check=True).stdout.splitlines(); m=[l.split()[0] for l in out if l.strip() and l.split()[1][:12] not in body]; print('G0-3 files',len(fs),'missing:',m or 0); sys.exit(1 if m or len(fs)!=6 else 0)"`
4. 그래프 해시가 16 (1)과 같음: `python scripts/graph_hash.py --content`의 결과 해시 `e7e6810aa821` · 내용 해시 `77c915368730`. 다르면 기록하지 않고 사용자 판단을 받는다.
5. `python eval/prereg.py check` 통과.

## 항목 20 기록할 문구

```
최빈 조문 기준선 test 동결(PREREG 4-5 300 · 301행 최빈 조문 기준선 행, PLAN 1176행 해석 기록, 2026-12-06 사용자 확인, 핵심 성과 2 동결 전): (1) 계기 · 시점: PREREG 300 · 301행은 T1 · T3 · T7에 최빈 조문 기준선 행을 두도록 정했으나, E-15 채점(2026-12-06) 중 이 행의 test 실행과 동결 config가 없음을 찾았다(dev만 2026-12-02 실행, AMENDMENTS 16 · 17에 빠짐). 이 기록은 검색 · Text2Cypher · 답변 test 점수를 본 뒤에 한다. 그래도 결과에 손댈 여지가 없는 이유: 이 시스템은 유형마다 평가용 그래프에서 정한 조문 5개를 모든 문항에 똑같이 내며 질문 문장을 읽지 않는다. 쿼리(eval/run.py MOST_FREQUENT_Q · MOST_FREQUENT_TAIL)는 2026-11-30 커밋 e35a1ae 뒤로 바뀌지 않았고, eval/run.py 8dff91cca046은 첫 test 실행 전에 AMENDMENTS 16 · 17 · 18로 동결한 값과 같다. 평가용 그래프는 2026-12-06 확인 결과 해시 e7e6810aa821 · 내용 해시 77c915368730로 16 (1)과 같고, 지금 코드 · 그래프로 dev를 다시 돌린 순위가 2026-12-02 dev 기록과 89/89 같다. (2) 정의(PLAN 1176행 '내 해석', 사용자가 정하지 않음, 동결 기록에 넣기로 한 것을 여기 적음): 근거 엣지 끝을 조문 단위로 올려(항 → 그 조문) 서로 다른 문서 수로 센다. T1 = 식품 처분(Disposition source food) BASED_ON, T7 = 의약품 처분(source drug) BASED_ON, T3 = 판례(Case) REFERENCES 중 구법 표시(historical) 제외 · 모든 source. 순서는 문서 수 내림차순, 같으면 uid 오름차순, 상위 5. (3) 고정 순위(지금 그래프에서 나온 값, test에서도 이 목록이어야 함): T1 art:001805:36 · art:001805:75 · art:001805:37 · art:009353:4 · art:009353:32. T3 art:002025:2 · art:002025:4 · art:002025:60 · art:002025:67 · art:001783:2. T7 art:002015:13 · art:008741:22 · art:001783:31 · art:001783:62 · art:001783:38. (4) config: configs/run/most_frequent_test.yaml 27a83c74ce8d(키는 dev config most_frequent.yaml과 같음: task retrieval · system most_frequent · backend local). 실행 · 채점 코드 eval/run.py 8dff91cca046 · eval/score.py 240482fe5da1(AMENDMENTS 19) · eval/score_cypher.py 135386e8dc12 · eval/cypher_exec.py a0bed96dd191 · eval/stats.py aa093174202e. (5) 실행 · 보고: 이 기록 뒤 config에 frozen_amendment: 20을 넣고 커밋한 다음, Neo4j(위 그래프 해시)로 test --set main(headline) 1행만 돈다(data/runs/most_frequent/test.jsonl). 순위가 입력과 무관해 가림 보조 행 · 구어체 행은 같은 목록이므로 따로 돌리지 않는다. 채점은 eval/score.py로 다른 방식과 같은 제외 · 정답 규칙을 써서 T1 · T3 · T7 hit@5(와 보조 지표)를 기술 통계 행으로 보고한다. 이 행과 검색 방식의 McNemar 비교는 사전 등록된 주장이 아니므로 하지 않는다. (6) 이 기록 뒤 위 파일 · config를 바꾸면 test 가드가 막는다.
```

## 기록 뒤 확인
1. `amend` 출력의 `"id"`가 20이다.
2. `configs/run/most_frequent_test.yaml`에 `frozen_amendment: 20`을 넣은 뒤 `--freeze-hashes`의 config 값이 `27a83c74ce8d`로 그대로이고, 모든 값이 항목 20 본문에 있다.
3. 커밋(`eval/AMENDMENTS.md` · config) 뒤 `git status --porcelain`이 비어 있다.
4. `python eval/run.py --config configs/run/most_frequent_test.yaml --split test --set main --out data/runs/most_frequent/test.jsonl`(Neo4j 켬). 유형마다 순위가 블록 (3)의 목록과 같은지 확인한다.
5. 채점: `python eval/score.py --evalset eval/evalset/v1-r1 --split test --m4-answers eval/evalset/v1-r1/m4_resolved_retrieval.json --judgments eval/label_audit_judgments.csv --retrieval most_frequent=data/runs/most_frequent/test.jsonl --out data/runs/score_test/retrieval_most_frequent.json`
