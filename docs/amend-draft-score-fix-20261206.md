# AMENDMENTS 19 초안: 답변 채점 항 보조 지표의 형식 깨진 인용 처리(`eval/score.py` 버그 수정)

- 기록: `python eval/prereg.py amend --kind fix --content "<아래 한 줄>" --files eval/score.py tests/test_score.py`
  - `--files`가 두 파일의 sha256 64자를 `new_hashes`에 남긴다. `score.py`의 새 해시가 이 항목의 핵심 값이다.
- 계기: 2026-12-06 E-15 답변 test 채점이 동결된 `score.py`(AMENDMENTS 16 `34981d86ab54`)에서 예외로 멈췄다. 사전등록 "수정 절차"대로, 답변 점수를 보기 전에 무엇을 · 왜 고쳤는지 먼저 적는다.
- 기록 조건: 수정 · 테스트 · 이 초안을 커밋한 뒤, 아래 G0를 통과하고 사용자가 확정한다.
- 항목 번호 19는 지금 항목 수 18에서 온 값이다(`id = 항목 수 + 1`). 기록 직후 `amend` 출력의 `"id"`가 19여야 한다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`), 저장소 루트. Neo4j를 켠다(켜지 않으면 Neo4j 테스트 16개가 건너뛰어진다).

0. `pytest -q` 통과(통과 · 건너뜀 수를 적는다. 2026-12-06 Neo4j 켬: 595 통과 · 1 건너뜀).
1. `git status --porcelain` 출력 없음.
2. 항목 수 18: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`. 다르면 이 초안의 19를 고친다.
3. `pytest -q tests/test_score.py -k malformed` 통과(이 수정의 테스트).
4. `score.py`가 16 값과 다름(수정이 들어갔음): `python -c "import sys,pathlib; sys.path.insert(0,'eval'); import prereg; h=prereg.sha256(pathlib.Path('eval/score.py')); print(h[:12]); sys.exit(0 if not h.startswith('34981d86ab54') else 1)"`
5. `python eval/prereg.py check` 통과.

## 항목 19 기록할 문구

```
답변 채점 항 보조 지표의 형식 깨진 인용 처리(eval/score.py 버그 수정, PREREG 4-5 317행 항 보조 지표 · 수정 절차, 2026-12-06 사용자 결정(안 B), 답변 test 점수를 보기 전): (1) 계기: 2026-12-06 E-15 답변 test 채점에서 eval/score.py(AMENDMENTS 16 동결 34981d86ab54)가 par_unit → mfds.load.graph.article_or_paragraph에서 ValueError로 멈췄다. 모델이 만든 형식이 깨진 인용(':' 없는 문자열 '1' · '질의 결과' 등, 항 번호가 빠진 par:법령:조, 자리가 모자란 item) 때문이며, 항 보조 지표 대상(정답 단위에 항이 있는 문항)에서만 이 경로를 탄다. dev 기록에는 이런 인용이 없어 동결 전에 드러나지 않았다. 검색 · Text2Cypher 채점은 이 함수를 쓰지 않아 영향이 없고 이미 끝났다. 답변 점수는 아직 아무것도 보지 않았다(첫 구성 계산 중 멈춤). 모델을 다시 돌리거나 문항을 빼는 것은 PREREG 4-5(329 · 330행: 재시도는 실행 오류에만, 잘림 · 형식 오류는 모델의 답)에 어긋나 하지 않는다. (2) 수정(사용자 선택 안 B): par_unit이 예외 대신 주 지표 단위 함수 article_unit으로 읽어, 그래프에 있는 조(art:)면 그 조, 아니면 None을 돌려준다. None이면 par_hit이 원래 문자열로 자리만 차지하고 적중하지 않는다(par_hit 설명 '조 · 항이 아닌 인용도 자리는 차지한다' 그대로). 그래서 같은 인용을 주 지표와 항 보조 지표가 같게 읽는다(예: 항 번호 없는 par:법령:52는 주 지표에서 art:법령:52이고 항 보조 지표에서도 그 조라, 조 단위 정답이면 적중, 항 단위 정답이면 빗나감). 정상 형식 인용의 처리와 다른 모든 지표(주 지표 정답 근거 인용률 · 인용 정밀도 · 근거 없는 주장 비율 · 거절 · T2 음성 판정 · T6 숫자 · API 대비 비율)는 바뀌지 않는다. 버린 안 A(깨진 인용은 모두 적중 없음)는 같은 인용을 두 지표가 다르게 읽어 택하지 않았다. (3) 테스트: tests/test_score.py에 test_malformed_citation_read_like_main_metric 1개 추가(항 번호 없는 par → 그 조, 그래프 밖 조 → None, ':' 없음 → None, 자리 모자란 item → 조, 조 정답 적중 · 항 정답 빗나감 · 깨진 인용 5개가 앞 5자리를 차지). 전체 pytest 595 통과 · 1 건너뜀(Neo4j 켬, 2026-12-06). (4) 파급(건수만, 점수 미확인): test 답변 기록 14개(4B graph · vector · hybrid 8, 8B 3, API 3)의 모든 인용 중 이 경로로 읽히는 깨진 인용 48개(조로 읽힘 25 · None 23, 4B 18 · 8B 30 · API 0). 이 중 항 보조 지표 대상 문항의 인용만 결과에 들어간다. 수정한 par_unit은 14개 기록의 모든 인용에서 예외 없이 돈다. (5) score.py 해시 34981d86ab54 → 이 항목 new_hashes의 값. AMENDMENTS 16 · 17 · 18로 동결한 test 실행(Text2Cypher · 검색 · 4B · 8B · API 답변)은 모두 끝나 다시 돌리지 않는다. 그 config의 test 가드는 이제 score.py 해시가 달라 막히므로, 다시 돌릴 일이 생기면 새 항목에 먼저 적는다. 3주차 이후 test config는 새 해시를 담은 항목으로 동결한다. (6) 이 기록 뒤 확인: 검색 test 본문 채점을 새 score.py로 다시 돌려 2026-12-06 수정 전 결과 JSON과 같음을 보인 뒤(이 함수가 검색에 쓰이지 않음), 답변 test 채점(4B 3종 · 8B · API, 공문서 · 거절 · 구어체, API 대비 비율)을 처음 한다.
```

## 기록 뒤 확인
1. `amend` 출력의 `"id"`가 19이고 `new_hashes`에 `eval/score.py` · `tests/test_score.py`가 있다.
2. 커밋(`eval/AMENDMENTS.md`) 뒤 `git status --porcelain`이 비어 있다.
3. 검색 test 본문(`retrieval_main`)을 새 `score.py`로 다시 채점해, 수정 전 결과 JSON(`data/runs/score_test/retrieval_main.json`)과 내용이 같음을 확인한다.
4. 답변 test 채점을 한다.
