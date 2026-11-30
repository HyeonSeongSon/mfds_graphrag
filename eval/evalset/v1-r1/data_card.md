# 평가셋 v1-r1 (재생성 1, 구성 고정) 데이터 카드

- 만든 도구: `eval/regen_answers.py --out eval/evalset/v1-r1` (2026-11-30, refs.py AMENDMENTS 12 판, 정규화 sha256 6dba5b701b25)
- 원본: `eval/evalset/v1`(test.jsonl sha256 2910ce8292b2). 문항 구성 · 질문 · 제외 목록(`eval/exclusion_ids.json`) · 선택 당시
  메타(rep · rep_left · rep_law_articles · group_size · article_masked · source · members)는 v1 그대로다. 생성기
  (`build_evalset.py`)는 다시 돌리지 않았다(PREREG 4-2 라벨 검수 5% 초과 분기, 사용자 결정 "구성 고정", AMENDMENTS 13).
- 다시 계산한 것: T3 정답(`answer.uids` · `refs` · `deleted`)과 파생 메타(answer_deleted · answer_in_original ·
  law_name_left · law_family_left · heldout_law), T4-M2 m2_case 정답 · heldout_law. 가림 확인 두 가지를 다시 돌려 통과.
- 바뀐 문항(id만): T3 test 9(test:t3:011 · 016 · 025 · 046 · 058 · 059 · 079 · 096 · 195), T3 dev 2(dev:t3:000 · 001).
  T4-M2 m2_case 정답 변화 0. 그 밖의 유형 · refusal은 v1과 바이트까지 같다.
- 정답이 빈 문항(`meta.answer_empty`, 주 평가 · 라벨 검수 표본에서 뺌, 구어체 짝 포함): test:t3:058, dev:t3:000.
  answer_deleted가 all과 그 밖 사이에서 바뀐 문항 0(구어체 대상 집합 그대로).
- 구어체(`colloquial/test.jsonl` · `dev.jsonl`): 문장 · id는 v1 그대로, 바뀐 원래 문항의 answer · slots만 옮겨 적음(9행).
- 파일 sha256: test.jsonl 5231ef0bb698, dev.jsonl 673b41e0fe88, refusal.jsonl ad3852632b66(v1과 같음),
  colloquial/test.jsonl d54e41bc5653, colloquial/dev.jsonl 0a6277db3b31. m4_candidates/는 v1 사본(M4 후보는 refs.py를 쓰지 않음).
- 위 수치 밖의 문항 수 · 분포 · 제외 규모는 v1 `data_card.md`와 같다.
