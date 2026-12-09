# AMENDMENTS 24 초안: 어댑터 B 학습 데이터 규칙 · 규모 · 도구 해시(교사 시험 전 고정)

- 기록: `eval/prereg.py amend --kind rule`에 아래 블록을 `--content`로, 아래 "파일 목록 · G0 대조 코드"의 `FILES`(12개)를 `--files`로 넘긴다. 둘 다 이 초안 파일에서 읽어 인자 목록으로 넘긴다(셸 따옴표를 거치지 않음):
  `python -c "import re,subprocess,sys; t=open('docs/amend-draft-ft-trial-20261208.md',encoding='utf-8').read(); c=re.search(r'## 항목 24 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','rule','--content',c,'--files',*ns['FILES']],check=True)"`
- 계기: D1 플랜 1-d. 잠긴 `docs/finetune-data.md`(2주차 D4 잠금)를 구현하며 정한 해석 · 규모 · 시험 판정 규칙과 도구 · 원문 해시를 **교사 시험(외부 API) 전에** 고정한다. 전환 판정(finetune-data 5절)이 이 버전의 수치로만 나오게 하려는 것이다.
- 기록 조건(순서):
  1. (사용자) 이 초안과 1-e 반영분을 커밋한다.
  2. (사용자 확인 뒤) `python scripts/ft_data.py format-check --yes` 1회.
  3. 출력 마지막 줄(장부용 한 줄)을 항목 5의 `<<형식 확인 뒤 채움>>` 자리에 그대로 붙이고, `docs/api-cost.md`에 지출 기록 한 줄을 적는다. 설정을 고쳤다면 `configs/ft/paraphrase.yaml`도 함께. "판단 필요"로 멈춰 `reasoning_field`를 `absent_ok`로 바꿨다면 항목 5에 "추론 토큰 필드 판단:" 문단을 더한다.
  4. (사용자) 커밋 → G0 → 기록 → 커밋.
- 항목 번호 24는 지금 항목 수 23에서 온 값이다.
- `data/ft/` · `models/ft/`는 git 밖이다. 이 항목의 `new_hashes`(64자, `prereg.sha256`: .json · .jsonl은 줄 끝을 LF로 맞춘 뒤 잼)가 원문 · 근거 파일의 기준값이고, 같은 파일을 백업 세트 `ft`에 담는다.
- 블록의 수치는 손으로 옮기지 않았다. 아래 코드의 `facts()` 출력을 붙였고, G0가 다시 만들어 대조한다.

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`, `PYTHONIOENCODING=utf-8`), 저장소 루트, Neo4j 켬.

0. `pytest -q` 통과. 기대값 716 통과 · 1 건너뜀(2026-12-09 실측). 건너뜀이 1보다 많으면 Neo4j가 꺼진 것이라 통과로 보지 않는다.
1. `git status --porcelain` 출력 없음.
2. 항목 수 23: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`.
3. 아래 대조 코드의 `g0(block)`이 0을 돌려준다:
   `python -c "import re,sys; t=open('docs/amend-draft-ft-trial-20261208.md',encoding='utf-8').read(); c=re.search(r'## 항목 24 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); sys.exit(ns['g0'](c))"`
   - 디스크 해시: `FILES` 12개의 `prereg.sha256` 앞 12자가 `TOOLS`와 같고, 그 12자가 블록에 들어 있다.
   - 자리 표시자 `<<…>>`가 블록에 남아 있지 않다.
   - 장부용 한 줄(`ft_data.LEDGER_RE`)이 블록에 정확히 하나 있다. 그 줄의 해시 넷(`ft_data.py` · 지시문 파일 · 설정 파일 sha256, 설정 `config_sha`)이 지금 다시 계산한 값과 같고, 모드가 `ft_data.reasoning_mode(설정)`과 같다. 모드가 `absent_ok`이면 "추론 토큰 필드 판단:" 문단이 있다. 설정에 `reasoning_field`가 없거나 값이 틀리면 죽지 않고 위반으로 센다.
   - `lengths_report.json`의 입력 해시가 지금 `base_*.jsonl` 해시와 같다(원문을 다시 만들고 `--report`를 다시 돌리지 않은 경우를 잡음).
   - `data/ft/length_exclude.json`이 없다.
   - `facts()`가 파일에서 다시 만든 라벨 붙은 수치 문자열이 모두 블록에 있다.
   - 사전 실행(커밋 · 형식 확인 전): `sys.exit(ns['g0'](c, True))`. 자리 표시자 · 장부용 한 줄 · 판단 문단 검사만 건너뛴다.
4. 그래프 결과 해시 `e7e6810aa821`: `python scripts/graph_hash.py --evalset eval/evalset/v1-r1`.
5. `python eval/prereg.py check` 통과.
6. 본 생성(`paraphrase`) 직전에도 3번을 다시 돌린다(기록 뒤에는 자리 표시자가 없으므로 본 실행 그대로).

## 항목 24 기록할 문구

```
어댑터 B 학습 데이터 규칙 · 규모 · 도구 해시(교사 시험 전 고정, docs/finetune-data.md 잠금의 해석, D1 플랜 1-d, PLAN 5절 · 부록 C1 · C2, PREREG 4-2-1 · 4-4 · 4-7): (1) 시험 규모 · 판정 표본: base가 의도마다 원문 1개를 시드(20261207)로 골라 trial: true로 적은 25원문을 원문당 5개씩 받는다(125문장). 시험 원문 · 표기는 trial 단계에서 바꾸지 않으므로 보낸 원문은 아래 원문 파일 해시와 같다. 자동 검사는 125문장 전부로 하되 슬롯 보존 탈락률의 분모는 no_query를 뺀 120(24원문 × 5)이다. 자연스러움 판정 50문장은 슬롯 검사 결과와 상관없이 125문장에서 시드로 의도마다 2개씩 고른다. 어떤 의도에서 받은 문장이 2개보다 적으면 다른 의도에서 시드 순서로 채우고, 전체가 50보다 적으면 받은 문장을 모두 판정하며 기준은 판정 수에 대한 20%로 적용한다. 판정 시트는 data/ft/trial_sheet.csv(git 밖, 처분 위반 문구 포함)이고 id와 판정만 eval/ft_trial_judgments.csv로 내보낸다. 전환 기준은 잠긴 그대로 셋 중 하나라도 넘으면 템플릿 경로다: 슬롯 보존 탈락 20% 초과, 사용자 판정 '어색한 한국어' 20% 초과(50문장 중 11 이상), 다양성 30% 초과. (2) 규모: 원문 = (슬롯 조합, 틀) 하나로 만든 기본 문장 하나. 바꿔 쓰기 경로는 원문당 바꿔 쓰기 5(시험 · 본 생성 같음), 의도당 원문 min(40, 조합 × 틀)(조합이 40 이상이면 조합 40개에 틀 하나씩 돌아가며, 40 미만이면 조합마다 틀을 돌아가며 40까지)이고, 예외는 t2(금기 쌍 전부 + 음성 약 25%, 조합마다 틀 하나) · m1(대통령령 20 + 총리령 20, 조합마다 틀 하나)이다. 실측: 바꿔 쓰기 경로 원문 1,052 · 바꿔 쓰기 경로 no_query 105(10.0%) · 바꿔 쓰기 경로 t2 양성 85 · 음성 28 · 바꿔 쓰기 경로 m1 대통령령 20 · 총리령 20 · 바꿔 쓰기 경로 검증 split 102 · 바꿔 쓰기 경로 예상 문장 6,312(원문 + 바꿔 쓰기 5). 템플릿 경로(시험에서 전환될 때)는 의도마다 조합 min(96, 후보)(m1은 대통령령 · 총리령 각 min(48, 후보), t2는 바꿔 쓰기 경로와 같은 조합)에 조합마다 틀 전부를 쓰고, no_query는 직접 쓴 원문 105에 범위 밖 틀 10 × 학습용 주제 50을 시드 순서로 더해 전체의 10%(허용 9 ~ 11%)로 맞춘다. 실측: 템플릿 경로 원문 4,490 · 템플릿 경로 no_query 449(10.0%) · 템플릿 경로 t2 양성 255 · 음성 84 · 템플릿 경로 m1 대통령령 144 · 총리령 96 · 템플릿 경로 검증 split 455. 템플릿 경로 원문은 이미 4,500 아래이고 근접 중복 제거 뒤 더 줄어든다(D1 규칙 '필터 뒤 4,500건 아래로 예상되면 24에 적는다'). 바꿔 쓰기 경로는 필터 뒤 약 5천으로 보고 실제 값은 D2 데이터 카드에 적는다. 학습 시간 추정의 '학습 4,500건 가정'은 바꿔 쓰기 경로 기준이며, 템플릿 경로로 가면 실제 학습 건수로 다시 추정한다. 코드 오타는 두 경로 모두 문장을 더하지 않고 통과 문장 약 15%를 바꾼다. split: 조합이 10개 미만인 의도(t6 조문별 · 업종 유형)는 모두 학습, 나머지는 조합 단위 90 / 10, no_query는 직접 쓴 원문 단위, 템플릿 경로의 틀 × 주제는 주제 단위로 90 / 10. 바꿔 쓰기 경로 no_query 비율: D2 필터 뒤 11%를 넘으면 no_query 바꿔 쓰기를 시드 순서로 줄여 10%로 맞추고(원문 105는 남김), 9% 아래면 그대로 두고 카드에 적는다. 의도별 후보(제외 뒤) admin_rules_based_on_article 639 · age_limit_of_ingredient 158 · annex_of_law 16 · article_text 3378 · articles_by_title_keyword 258 · articles_cited_by_article 2701 · cases_referencing_article 129 · combination_components 90 · dispositions_by_article_list 32 · dispositions_count_by_industry 23 · dur_rules_of_ingredient 1200 · ingredient_by_alias 47 · law_decree_and_rule 10 · m1_delegated_articles 791 · m2_case_ref_delegated 174 · m2_disposition_basis_delegated 298 · paragraph_text 7719 · parent_act_article 1548 · pregnancy_grade_of_ingredient 1044 · t2_pair_contraindication 85 · t6_delegated_count 681 · t6_dispositions_by_article 8 · t6_dispositions_by_industry_type 3 · t6_pair_rules_by_ingredient 236(제외 값 1,633 · 평가 쌍 · 의료기기법 계열 · 아래 9번 조건 적용 뒤, 결과 조건 확인 전). (3) 슬롯 보존 · 다양성: 탈락으로 세는 코드는 slot_*(조문 · 항 · 법령 · 성분 · 판례 · 처분 · 제목 키워드 · 별칭 · 업종 · target_kind)과 사전 밖 성분 이름이다. 따로 세되 탈락으로 세지 않는 코드는 길이(바꿔 쓰기 질문이 max(원문 질문 글자 수 × 2, 원문 + 40자)를 넘거나 원문의 1/3보다 짧음) · 원문 동일 · mask · 성분 표기 불일치(원문에서 정한 영문 · 한글(영문) · 한글만과 다름, 전체와 표기별로 출력하며 30% 기준은 전체에 적용)이고, D2에서 뺀다. 다양성 = 같은 원문의 다른 바꿔 쓰기와 슬롯을 가린 문자 5-gram Jaccard가 0.8 이상인 문장의 비율이고, 분모는 받은 바꿔 쓰기가 2개 이상인 원문의 받은 문장 수(no_query 포함, 최대 125)다. 가림 범위는 슬롯 검사가 인정하는 표기와 같다. (4) 평가 의도의 해석 · 후보 쿼리: finetune-data 3절 1번 '평가용 의도는 잠긴 정답 템플릿을 그대로 쓴다'는, 학습 정답 Cypher를 uid 파라미터 대신 속성 조회형으로 쓰고 표본마다 cypher_exec.extract 결과가 uid 정답 템플릿(schema/eval_cypher/) 결과와 같음을 확인하는 것으로 해석한다(모델은 uid를 모른다). 후보 쿼리 보완: m1은 대통령령 · 총리령 위임을 나눠 뽑는다(fewshot_pool.candidates()는 대통령령만). t6_delegated_count는 슬롯이 조문 하나이고 두 종류 위임 조문 전체가 후보이며 정답은 합산이다. t6 조문별 처분은 그 조문의 항에 걸린 처분을 포함한다(제외 뒤 2 → 8). t2 음성 쌍은 pair 규칙에 나오는 성분 중 제외 값 · 복합(+)이 아니고 둘 사이에 pair 규칙이 없는 쌍을 시드로 뽑으며, 두 성분 uid가 모두 찾아지고 verdict '해당없음' · rule_ids []이면 통과한다(비어 있지 않음 조건의 예외). 시험 125문장은 본 생성에서 같은 25원문의 바꿔 쓰기로 그대로 쓰고 다시 보내지 않는다(템플릿 경로에서는 쓰지 않는다). (5) 교사 설정(finetune-data 5절, PREREG 4-2-1 '모두 다른 벤더'): DeepSeek deepseek-flash(약관이 출력물로 다른 모델 학습을 허용, 평가 · 구어체 바꿔 쓰기 벤더와 다름), 표준 API api.deepseek.com/chat/completions, temperature 1.0, max_tokens 2048(근거: 가장 긴 원문 질문 138토큰(Qwen3 토크나이저 근사) × 5 × 여유 2 ≈ 1,380 + JSON 틀 몫), response_format json_object, thinking disabled, 원문당 5, 시드 20261207, 재시도 첫 호출 포함 4회(상태 0 · 429 · 500 · 502 · 503 · 504, 대기 5 · 20 · 60초), reasoning_field absent_ok(아래 판단). 지시문 configs/prompts/ft_paraphrase.md: 정확히 5개, 반드시 남길 표기는 글자 그대로(법령명은 적힌 약칭만 허용, 다른 법령으로 바꾸지 않음, 번호 · 사건번호 · 위반 문구 · 업종 · 처분 유형 · 낱말 그대로), 성분 이름은 적힌 표기(영문 · 한글(영문) · 한글) 그대로 · 음역 금지, 뜻 · 반환 종류 · 범위 유지, 오타 · 답 · 새 정보 금지, 존댓말 · 반말 · 짧은 · 긴 질문을 섞음. 교사에게 넘기는 것은 원문, 의도별 teacher_note(train_intents.yaml), 반드시 남길 표기(법령 정식 이름 · 약칭, 성분은 원문 표기, 하위 법령은 두 표기 중 하나)다. 해시: 지시문 파일 ebe39256c393 · 설정 파일 3d87572addc8 · config_sha 28ac0da3d652(출력에 영향을 주는 base_url · path · model · per_original · request만). 형식 확인(24 기록 직전 1회, 범위 밖 고정 문장 1개를 실제 경로 request_body → generate로 보냄, 추론 토큰 필드를 0으로 읽지 않음): 형식 확인: 모드 absent_ok · 호출 1회 · 상태 200 · 종료 stop · 문장 5 · 추론 토큰 필드 없음(사용자 판단 채택) · reasoning_content 없음 · 입력 553(캐시 384) · 출력 128 · 비용 $0.000103 · ft_data.py sha256 0b9aed621019 · 지시문 파일 sha256 ebe39256c393 · 설정 파일 sha256 3d87572addc8 · 설정 config_sha 28ac0da3d652. 추론 토큰 필드 판단: 2026-12-10 01시대 첫 형식 확인(reasoning_field required, 호출 1회)은 상태 200 · 종료 stop · 문장 5 · 문제 없음이었으나 '판단 필요'로 멈췄다. 응답 message 키는 content · role뿐이고 reasoning_content 키가 없었으며, usage 키는 prompt_tokens · completion_tokens · total_tokens · prompt_tokens_details · prompt_cache_hit_tokens · prompt_cache_miss_tokens뿐으로 completion_tokens_details(추론 토큰)가 없었다(입력 553(캐시 0) · 출력 122). 주 근거는 reasoning_content가 없다는 것이다(DeepSeek은 생각 모드 응답의 추론을 이 키로 준다고 알려져 있으나 이 환경에서 생각이 켜진 응답을 받아 본 적은 없다). 보조 근거로 출력 122토큰 / message.content 197자(JSON 구문 포함) = 약 0.62토큰/자는 받은 본문 길이에 맞는 양이다. 한계: 고정 문장 하나의 짧은 응답이라 이 비율은 짧은 생각을 가려내지 못하고, 토크나이저마다 글자당 토큰 수가 달라 기준값으로 쓰지 않는다. 사용자가 2026-12-10에 '추론 토큰 필드가 없고 reasoning_content도 없으면 생각이 꺼진 것으로 본다'는 규칙을 받아들여 reasoning_field를 absent_ok로 바꾸고, 바뀐 설정으로 형식 확인을 다시 했다(위 장부 줄). absent_ok에서도 reasoning_content가 비어 있지 않거나 추론 토큰 > 0이면 멈추고, 필드 없는 응답 수는 본 생성 화면 합계에 참고로 출력한다. (6) 도구 · 원문 · 근거 해시(new_hashes, prereg.sha256 앞 12자): 시험 · 본 생성 도구 scripts/ft_data.py 0b9aed621019 · configs/ft/train_intents.yaml 39608af6c30d · configs/prompts/ft_paraphrase.md ebe39256c393 · configs/ft/paraphrase.yaml 3d87572addc8 · scripts/fewshot_pool.py 6692d062cde3(guard · 슬롯 추출이 제외 값 · 후보 쿼리를 가져다 씀), 원문(git 밖) data/ft/base_paraphrase.jsonl 94a2780bf33b · data/ft/base_template.jsonl 35fd25b7c87e, 학습 쪽 scripts/ft_train.py 22df7f1149a7 · scripts/ft_lengths.py 782193ce52c4, 근거(git 밖, 블록 수치의 출처) data/ft/lengths_report.json cdd33547c5fc · models/ft/smoke_b/smoke_report.json 0a56fbb21dde · models/ft/smoke_b/render_compare.json 35288d82c8e4. 학습 쪽 파일은 학습 형식 · 최대 길이 · 손실 범위를 결과를 보기 전에 고정하려고 넣었다. smoke_report · render_compare는 다시 돌리면 같은 값이 나오지 않으므로 백업 세트 ft에 담는다. scripts/serve_llama_lora.ps1은 넣지 않는다(12-09 사용자 결정, 어댑터 B test 전 AMENDMENTS에서 LoRA GGUF · 어댑터 설정과 함께 기록). D2 필터 · 오타 · 근접 중복 코드는 scripts/ft_filter.py에 따로 두어 이 해시가 바뀌지 않는다. 시험 전과 본 생성 직전에 이 초안의 같은 g0로 다시 대조한다. (7) 슬롯 검사 · 반환 규칙 · 호출 처리: 슬롯 검사는 평가 세트 검사(colloquial.py)를 바꾸지 않고 새로 두며, 기존 부분 일치보다 조인다: target_kind(대통령령이면 대통령령 · 시행령 중 하나, 총리령이면 총리령 · 시행규칙 중 하나가 있어야 하고 반대쪽 표기가 있으면 탈락, m1에만), 조문 · 항 번호의 앞뒤 경계(앞에 숫자가 붙으면 다른 번호라 '제144조'는 '44조'로 통과하지 않음, 뒤에 '의<숫자>'면 가지조문으로 탈락), 조문 번호 바로 앞 법령명이 슬롯 법령의 하위 법령이면 탈락(법령 슬롯만 있는 의도에는 적용하지 않음), 리터럴 슬롯(target_kind)은 제외 값과 비교하지 않음, 의도별 하위 법령 범위는 슬롯 검사가 아니라 D2 필터. 원문 자가 검사: base의 모든 원문이 슬롯 검사(슬롯 뒤 조사가 받침과 맞음 포함)를 통과해야 한다(바꿔 쓰기 경로 원문 자가 검사 실패 0 · 템플릿 경로 원문 자가 검사 실패 0). 반환 규칙(PLAN B4): 학습 Cypher는 속성으로 노드를 찾고, 목록은 RETURN DISTINCT x.uid AS uid LIMIT 200, 개수형은 RETURN count(DISTINCT …) AS n, t2는 한 행(ing_a · ing_b · verdict · rule_ids)이며 본문 · 등급 · 이름 같은 속성 값은 반환하지 않는다. 호출 처리(12-08 결정): 동시 호출 수만큼만 제출한다. finish_reason stop · content_filter인 200 응답만 기록하고, 400 'Content Exists Risk'는 예외로 문장 0개로 기록한다. 그 밖의 200이 아닌 응답(재시도 뒤)과 finish_reason=length는 탈락으로 세지 않고 실행을 멈추며, 원인을 해결한 뒤 같은 설정으로 이어서 돌린다. 비정상 본문은 재시도한다. 정상 응답인데 JSON이 깨졌거나 5개보다 적으면 시험에서는 모자란 수를 슬롯 탈락으로 세고 본 생성에서는 받은 만큼만 써서 모자란 수를 원문별로 기록하며(다시 요청하지 않음), 5개보다 많으면 앞 5개만 쓴다. 멈춘 응답도 토큰을 합산하고 _halted.jsonl에 남긴다. 생각이 켜진 응답(stop인데 message.reasoning_content가 비어 있지 않거나 추론 토큰 > 0)은 기록하지 않고 새 제출을 멈춘다(12-09 사용자 결정, 이유 reasoning_on, _halted에는 문장 · reasoning_content 본문 없이 id · 이유 · finish_reason · usage · 글자 수 · 해시만). 추론 토큰 필드가 없는 stop 응답은 reasoning_field required이면 멈추고(reasoning_field_missing) absent_ok이면 정상으로 기록하며 건수만 출력한다. content_filter 200 응답과 400 'Content Exists Risk'는 모드와 상관없이 기록하고 멈추지 않는다. 화면 합계는 입력 · 캐시 · 출력 · 추론 토큰, 필드 없는 응답 수, 멈춘 이유별 수다. 이어 돌릴 때 이미 받은 기록이 지금 설정(config_sha) · 원문 입력(input_sha: 질문 · teacher_note · 남길 표기)과 다르면 멈춘다. --accept-sha(앞 12자 이상)로 넘길 수 있는 것은 이전 지시문 · 설정 해시뿐이고, 넘기는 해시는 새 AMENDMENTS에 먼저 적는다(운영 규칙). input_sha는 넘길 수 없다. 시험 · 본 생성이 파일을 쓸 때마다 guard(제외 값 · held-out 법(슬롯과 정답 조문의 법령) · held-out 의도)를 부른다. 24 기록 뒤에는 이미 있는 출력 파일을 덮어쓰지 않는다(--force는 기록 전에만). (8) 이후 규칙: 기록한 뒤 해시 대상 파일을 고쳐야 하면 새 AMENDMENTS에 이유와 새 해시를 먼저 적고 실행한다. 전환 판정은 기록한 해시 버전이 낸 수치로만 하며, 그 뒤 검사기를 고쳐도 판정은 바뀌지 않는다. 시험의 성분 문장 표기 불일치율이 30%를 넘으면 전체 바꿔 쓰기 전에 표기 유지 문구만 고친 두 번째 지시문(configs/prompts/ft_paraphrase_ing.md, 원래 지시문은 그대로)을 만들고, 새 AMENDMENTS(두 번째 지시문 해시 · 이유 · 시험 불일치율)를 적은 뒤, paraphrase --group ingredient --prompt <두 번째 지시문>으로 성분 의도 원문(시험분 제외)을, --group other로 나머지를 원래 지시문으로 돌린다. 해시 비교는 가장 최근 AMENDMENTS 값으로 하고 시험분 판정은 바꾸지 않는다. 30% 이하면 그대로 가고 D2에서 불일치 문장을 뺀다. (9) 나머지 설계 결정: D2에서 빼는 것(바꿔 쓰기 문장에만 적용, 원문과 템플릿 경로 문장은 base 검사를 이미 거침)은 슬롯 보존 실패 · 길이 · 원문 동일 · mask · 의도 표현 다섯 가지(반환 종류 · DUR 유형 · 방향 규칙 · 하위 법령 범위 · 성분 표기 불일치)다. 하위 법령 범위는 '둘 다' 의도(m2_disposition_basis_delegated · t6_delegated_count · law_decree_and_rule)에서 한쪽만 지목하면 탈락, 시행령만인 의도(m2_case_ref_delegated)는 시행령 · 대통령령이 있어야 하고 시행규칙 · 총리령이 있으면 탈락이다. 의도 표현 규칙은 전환 판정에 쓰지 않으며 처분 출처 · 핵심어는 틀과 교사 지시문에만 둔다. 구체 규칙은 D2 플랜에서 정하고 week3-notes · 카드에 적는다. 그 뒤 오타 · 근접 중복 제거 · 표본 100 · 카드는 두 경로 모두 한다. 후보 · 정답: 행 수는 LIMIT 없는 count(DISTINCT …)로 따로 세어 1 ~ 200(집계형 n > 0, t2 음성은 위 예외), 후보는 섞기 전에 uid로 정렬, 조합 목표 40(잠긴 약 5천 건에 맞추려 32에서 올림). m2 처분은 후보 쿼리를 새로 쓴다: 평가셋 생성기와 같은 조건(조문 표기 · 가림 문구 제외, 정규화한 위반 문구 유일), 80자 조건 없음, 줄바꿈 든 문구 제외, 작은따옴표 이스케이프. m2 판례 시작 노드 여럿 10건 제외(바꿔 쓰기 경로 확인분). held-out 법(Law.name이 '의료기기법'으로 시작)은 슬롯과 정답 조문의 법령 모두로 본다(PREREG 4-4). 별칭 슬롯은 가리키는 성분 uid로 풀어 제외 값과 비교하고, 별칭 후보에 base를 포함한다(47). Cypher 검사: 시작 노드(anchor) 검사(슬롯마다 노드 하나 · 슬롯 uid와 같음), 정적 검사(반환 규칙, 조문 패턴의 number + branch, CITES · REFERENCES의 구법 제외, $ 파라미터 · uid 리터럴 · 쓰기 구문 · apoc · LOAD CSV 없음), 항 · 호 올림 범위(articles_cited_by_article은 조문과 그 항 · 호에서 출발해 대상 항 · 호를 조문으로 올리고 구법 · 자기 자신을 빼며 대상 법령은 제한하지 않음, cases_referencing_article · admin_rules_based_on_article · 처분 의도는 그 조문의 항에 걸린 것 포함). 원문 쪽: 성분 슬롯은 구성 성분 3개 이하 · 이름 60자 이하(274자 질문 사례), 제목 낱말 끝이 조사면 뺀다. 동결 few-shot 문장 틀 8개를 학습 틀에 넣는다(PREREG 378 '학습용 문장 틀'을 조사 이형태만 받침에 맞추고 나머지는 글자 그대로로 해석, 동결 파일은 그대로, m1 틀은 대통령령 쪽만). 조사 처리: 은/는 · 이/가 · 을/를 · 과/와 · 으로/로 · 이랑/랑 · 이나/나를 받침으로 고르고, 영문 표기는 어미 표 → 사전 한글명 → 조사 없는 틀 순서(그리스 문자 등 어미 표에 없는 끝은 한글명 경로), 한글 표기는 한글명 받침, 숫자는 한국어 읽기 받침, 끝 괄호는 건너뛴다. 사전 한글명 = 한글이 든 항목만 정렬해 첫 번째. 성분 이름 표기 비율은 영문 50 · 한글(영문) 40 · 한글만 10이다(근거: 영문은 공문서 평가 문항 형식이고 채택 판정이 공문서 행 기준, 한글(영문)은 구어체 주장 행의 정규화 입력 형식(configs/prompts/normalize.md), 한글만은 정규화 없는 보조 행 대비. 12-09 사용자 확정, 수치 자체를 정한 근거 문서는 없음). 사전에 한글명이 없는 성분은 영문, t2는 두 성분에 같은 표기. 시험 원문의 표기는 한글명이 있는 성분에서만 3 · 3 · 1에 가깝게 순서대로 배정한다(시험 원문 25(성분 표기 영문 3 · 한글(영문) 2 · 한글만 1)). 나머지는 시드 배정이다(시험 외 성분 원문 307(영문 194 · 한글(영문) 89 · 한글만 24)). 표기 불일치 문장은 D2에서 뺀다. 1-e 확인 결과(12-09, 사용자 확정, 원문 두 파일은 이 반영 뒤 다시 만든 것): age_limit_of_ingredient 틀 1 · 2가 '몇 살부터' · '어린이에게'로 범위를 좁혀 정답(연령 금기 규칙 전부)과 어긋나 바꿨다. no_query에서 법 · 제도 요건을 묻는 11개(전입신고 · 운전면허 갱신 · 드론 · 전동킥보드 헬멧 · 연차 · 최저시급 · 육아휴직 급여 · 청년 월세 · 기초연금 · 출입국 서류 · 비자)와 refusal.yaml topics '가상자산 과세'와 같은 영역 1개(비트코인 시세)를 뺐다. 법령명이 없어 일반 쿼리로 옮길 수 없으므로 삭제만 했고, 바꿔 쓰기 경로 no_query 비율(PLAN '약 10%')을 지키려고 새 문장 12개로 보충해 105개를 유지했다. 템플릿 경로 주제 3개를 틀과 어울리게 바꿨다(환율 변동 → 재테크 공부, 공룡 화석 → 박물관 관람, 우주 탐사 → 프라모델 조립). 한글명 '염화인듐(111ln)'(소문자 l)은 식약처 DUR 원천의 오타라 사전은 원천 그대로 두고 train_intents.yaml exclude_ingredient_uids로 복합제 uid 하나만 학습 슬롯에서 뺐다(원천 표기 오류 슬롯 제외 combination_components · dur_rules_of_ingredient · pregnancy_grade_of_ingredient 각 1, 단일 성분은 정렬상 '염화인듐(111In)'이 골라져 해당 없음). 처분 위반 문구 슬롯은 ★ few-shot 틀이 문구 전체를 인용하므로 길이 제한을 두지 않았고, 지시문은 바꾸지 않았다. 새 틀 2 · 보충 문장 12 · 바꾼 주제 3은 다른 틀과 같이 작업 도구(Claude)가 쓰고 사용자가 확정했다. 학습 쪽: 학습 최대 길이 2048(C2의 1024에서 바뀜, 실제 토큰 분포로 확정; 시스템 토큰 1,163 · 여유 포함 최대 1,745 = 원문 전체 토큰 + max(질문 토큰 × 2, 60)의 최대 · 가장 긴 원문 질문 138토큰, 질문 글자 수는 바꿔 쓰기 경로 가장 긴 원문 질문 147자 · 템플릿 경로 가장 긴 원문 질문 187자), 잘림 0건 검사, 길이로 뺀 원문 없음(length_exclude.json 없음). 작은 시험 설정 (b) 최대 길이 2,048 · 배치 2 × 누적 8: 시작 사용 928MiB · torch 예약 최대 4,700MiB · nvidia-smi 최대 5,749MiB · 긴 표본 스텝 42.0~55.7초 · 보통 스텝 26.0~26.2초 · (a) 4.08시간 · (b) 4.08시간 추정(학습 4,500건 가정) · 작은 시험 통과. 대화 템플릿 렌더 비교: 렌더 같음 7/7 · 전체 문자열 시작 일치 7/7(학습 프롬프트가 평가 서빙 프롬프트와 같음). 학습 베이스는 로컬 원본 models/qwen3-4b/hf를 load_in_4bit로 읽는다(C2의 Unsloth 4bit 모델 대신). (b)는 r 32 · lr 1e-4만 바꾸고 alpha는 16으로 둔다. 옵티마이저는 기본값. TRL 대신 HF Trainer에 직접 라벨을 건다(프롬프트 토큰 경계 확인, 손실은 어시스턴트 답에만). LoRA → GGUF 변환 예행 통과(132MB, llama-server /lora-adapters scale 1.0). 학습 밤에는 GPU를 쓰는 앱을 끈다(여유 약 250MiB). 리뷰 중 평가 자료를 본 기록(건수만, 각 쓰임): held-out m4 구어체 dev 6문장의 '인용 · 참조' 유무(12-07, 0, 규칙 근거로 쓰지 않음), 평가 · 구어체 dev · test의 '식품' 유무(12-07, 근거로 쓰지 않음), 구어체 dev '둘 다' 의도 범위 규칙 탈락 6문장 중 5(12-08, 하위 법령 범위를 20% 판정에서 빼는 근거로 씀, 허용어를 dev 말투에 맞춰 늘리는 데에는 쓰지 않음), 구어체 dev 성분 슬롯 표기(12-08, 70개 중 사전 한글명 58 · 영문 0, 근거로 쓰지 않음), 공문서 dev T2 성분 표기(12-08, 30문항 · 슬롯 60개 모두 영문, 표기 비율의 영문 비중 참고), schema/eval_questions/refusal.yaml topics 30개(12-09 1-e, no_query · 주제와 겹치는지 대조에 씀, test 문장은 보지 않음). 1-e 채점 보조로 사용자가 data/ft/review_frames.md(틀, 예시 원문 25, no_query, 범위 밖 틀 · 주제. 평가 문장 없음)를 외부 모델에 넣어 채점본을 받았다(12-09). 채점본 판정은 이 작업에서 지시문 · refusal.yaml · 사전과 대조해 보완했고, 채점본이 제안한 문장은 쓰지 않았다. 이후 설계 · 확인에 test 문장은 쓰지 않는다. (10) 일정 · 학습 설정 규칙: 잠긴 문서는 시험 생성을 12-07로 적었으나 실제로는 12-07에 핵심 성과 2 동결 · 백업 4 · D1 계획 검토, 12-08에 구현, 12-09에 작은 시험 · 렌더 비교 · 변환 예행과 1-e 확인을 했다. 예정: 24 기록 → 교사 시험 · 판정 → 바꿔 쓰기(또는 템플릿 경로) → D2(12-10 예정) → 학습(12-10 밤 예정) → 어댑터 B 평가(12-11 예정) → 양자화(12-12 ~ 13 예정). 실제 날짜는 week3-notes와 PLAN에 적는다. 학습 설정 규칙(12-09 사용자 확정, 결정권자 사용자): (c)는 생략한다. 기본은 (a)만 돌리고, (b)는 다음 두 조건을 모두 만족할 때만 (a) 뒤에 돌린다: ① (a)의 실측 학습 시간이 4시간 이하다. ② (a) 종료 시각 + (a) 소요 시간이 12-11 07:00 이내다. 근거: ①은 PLAN 765행 '첫 학습이 4시간을 넘으면 (a)만'과 같다. 07:00은 12-11 오전 LoRA → GGUF 변환과 어댑터 B dev 전에 GPU를 비우기 위한 시각이다. (b) 시간은 같은 데이터 · 에폭이라 (a) 실측으로 둔다(r 32라 조금 더 걸릴 수 있음). 위 작은 시험 추정은 참고 정보이며 판정 조건이 아니다.
```

## 파일 목록 · G0 대조 코드

```python
import json, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, "eval")
sys.path.insert(0, "scripts")
import prereg
import ft_data

FT = "data/ft"
SMOKE = "models/ft/smoke_b"
FILES = ["scripts/ft_data.py", "configs/ft/train_intents.yaml", "configs/prompts/ft_paraphrase.md",
         "configs/ft/paraphrase.yaml", "scripts/fewshot_pool.py",
         f"{FT}/base_paraphrase.jsonl", f"{FT}/base_template.jsonl",
         "scripts/ft_train.py", "scripts/ft_lengths.py",
         f"{FT}/lengths_report.json", f"{SMOKE}/smoke_report.json", f"{SMOKE}/render_compare.json"]
TOOLS = {"scripts/ft_data.py": "0b9aed621019", "configs/ft/train_intents.yaml": "39608af6c30d",
         "configs/prompts/ft_paraphrase.md": "ebe39256c393", "configs/ft/paraphrase.yaml": "3d87572addc8",
         "scripts/fewshot_pool.py": "6692d062cde3", f"{FT}/base_paraphrase.jsonl": "94a2780bf33b",
         f"{FT}/base_template.jsonl": "35fd25b7c87e", "scripts/ft_train.py": "22df7f1149a7",
         "scripts/ft_lengths.py": "782193ce52c4", f"{FT}/lengths_report.json": "cdd33547c5fc",
         f"{SMOKE}/smoke_report.json": "0a56fbb21dde", f"{SMOKE}/render_compare.json": "35288d82c8e4"}
PLACEHOLDER = re.compile(r"<<[^<>]*>>")
JUDGE_HEAD = "추론 토큰 필드 판단:"


def rows(mode):
    return [json.loads(x) for x in Path(f"{FT}/base_{mode}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


def J(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def pct(a, b):
    return f"{a / b * 100:.1f}%"


def facts():
    out = []
    for mode, name in (("paraphrase", "바꿔 쓰기 경로"), ("template", "템플릿 경로")):
        rs = rows(mode)
        nq = sum(r["intent"] == "no_query" for r in rs)
        val = sum(r["split"] == "val" for r in rs)
        out += [f"{name} 원문 {len(rs):,}", f"{name} no_query {nq}({pct(nq, len(rs))})", f"{name} 검증 split {val}",
                f"{name} 가장 긴 원문 질문 {max(len(r['question']) for r in rs)}자",
                f"{name} 원문 자가 검사 실패 {sum(bool(r['self_check']) for r in rs)}"]
        t2 = Counter(r["polarity"] for r in rs if r["intent"] == "t2_pair_contraindication")
        out.append(f"{name} t2 양성 {t2['pos']} · 음성 {t2['neg']}")
        m1 = Counter(r["slots"]["target_kind"]["value"] for r in rs if r["intent"] == "m1_delegated_articles")
        out.append(f"{name} m1 대통령령 {m1['대통령령']} · 총리령 {m1['총리령']}")
        if mode == "paraphrase":
            out.append(f"바꿔 쓰기 경로 예상 문장 {len(rs) * 6:,}(원문 + 바꿔 쓰기 5)")
            tr = [r for r in rs if r["trial"]]
            tf = Counter(v for r in tr for v in set(r["forms"].values()))
            out.append(f"시험 원문 {len(tr)}(성분 표기 영문 {tf['en']} · 한글(영문) {tf['ko_en']} · 한글만 {tf['ko']})")
            fm = Counter(next(iter(r["forms"].values())) for r in rs if r["forms"] and not r["trial"])
            n = sum(fm.values())
            out.append(f"시험 외 성분 원문 {n}(영문 {fm['en']} · 한글(영문) {fm['ko_en']} · 한글만 {fm['ko']})")
    st = J(f"{FT}/slots_paraphrase.json")["stats"]
    out.append("의도별 후보(제외 뒤) " + " · ".join(f"{k} {v['candidates']}" for k, v in st.items()))
    sx = [k for k, v in st.items() if v["excluded"].get("spec_excluded")]
    out.append(f"원천 표기 오류 슬롯 제외 {' · '.join(sx)} 각 1")
    an = sum(n for k, n in st["m2_case_ref_delegated"]["fail"].items() if k.startswith("anchor"))
    out.append(f"m2 판례 시작 노드 여럿 {an}건 제외(바꿔 쓰기 경로 확인분)")
    lr = J(f"{FT}/lengths_report.json")
    out += [f"시스템 토큰 {lr['system_tokens']:,}", f"여유 포함 최대 {lr['max_need']:,}",
            f"가장 긴 원문 질문 {lr['max_question_tokens']}토큰"]
    sm = J(f"{SMOKE}/smoke_report.json")
    pk, ty = sm["peak_step_s"], sm["typical_step_s"]
    out += [f"작은 시험 설정 ({sm['config']}) 최대 길이 {sm['max_len']:,} · 배치 {sm['batch']} × 누적 {sm['accum']}",
            f"시작 사용 {sm['nvidia_smi_used_at_start_mib']:,}MiB", f"torch 예약 최대 {sm['torch_max_reserved_mib']:,}MiB",
            f"nvidia-smi 최대 {sm['nvidia_smi_peak_mib']:,}MiB",
            f"긴 표본 스텝 {min(pk):.1f}~{max(pk):.1f}초", f"보통 스텝 {min(ty):.1f}~{max(ty):.1f}초",
            f"(a) {sm['est_hours_per_config']['a']:.2f}시간 · (b) {sm['est_hours_per_config']['b']:.2f}시간 추정"
            f"(학습 {sm['n_train_assumed']:,}건 가정)",
            f"작은 시험 {'통과' if sm['pass'] else '불통과'}"]
    rc = J(f"{SMOKE}/render_compare.json")
    out += [f"렌더 같음 {rc['train_prompt_equal']}/{rc['n']}", f"전체 문자열 시작 일치 {rc['train_full_startswith_served']}/{rc['n']}"]
    return out


def g0(block, pre=False):
    bad = []
    if len(FILES) != 12 or len(set(FILES)) != 12:
        bad.append(f"FILES {len(FILES)}")
    for f in FILES:
        if not Path(f).exists():
            bad.append(f"없음 {f}")
            continue
        h = prereg.sha256(Path(f))[:12]
        if TOOLS.get(f) != h:
            bad.append(f"해시 다름 {f} 디스크 {h} 목록 {TOOLS.get(f)}")
        if h not in block:
            bad.append(f"블록에 해시 없음 {f} {h}")
    lr = J(f"{FT}/lengths_report.json")
    for m in ("paraphrase", "template"):
        p = Path(f"{FT}/base_{m}.jsonl")
        if lr["inputs"].get(p.name, {}).get("sha256") != prereg.sha256(p):
            bad.append(f"lengths_report 입력 해시가 지금 {p.name}와 다름(--report 다시)")
    if Path(f"{FT}/length_exclude.json").exists():
        bad.append("length_exclude.json 있음")
    fs = facts()
    bad += [f"블록에 없음: {s}" for s in fs if s not in block]
    if not pre:
        bad += [f"자리 표시자 남음: {p}" for p in PLACEHOLDER.findall(block)]
        found = list(ft_data.LEDGER_RE.finditer(block))
        if len(found) != 1:
            bad.append(f"장부용 한 줄 {len(found)}개(1개여야 함)")
        else:
            m = found[0]
            cfg = ft_data.teacher_cfg()
            want = {"code": prereg.sha256(Path("scripts/ft_data.py"))[:12],
                    "prompt": prereg.sha256(Path(cfg["prompt_file"]))[:12],
                    "cfgfile": prereg.sha256(Path("configs/ft/paraphrase.yaml"))[:12],
                    "cfgsha": ft_data.config_sha(cfg)[:12]}
            bad += [f"장부 해시 다름 {k} 줄 {m[k]} 지금 {v}" for k, v in want.items() if m[k] != v]
            try:
                mode = ft_data.reasoning_mode(cfg)
            except SystemExit as e:
                mode = None
                bad.append(f"설정 모드 오류: {e}")
            if mode is not None and m["mode"] != mode:
                bad.append(f"장부 모드 {m['mode']} ≠ 설정 {mode}")
            if m["mode"] == "absent_ok" and JUDGE_HEAD not in block:
                bad.append(f"absent_ok인데 '{JUDGE_HEAD}' 문단 없음")
    print(f"G0-3 파일 {len(FILES)} · 수치 {len(fs)} · 사전 실행 {pre}")
    print("위반:", bad or 0)
    return 1 if bad else 0
```

## 기록 뒤 확인
1. `amend` 출력의 `"id"`가 24이고 `new_hashes`가 12개, null 값이 없다.
2. `new_hashes`의 각 값이 `prereg.sha256(파일)`과 같다(.json · .jsonl은 LF 정규화. `sha256sum` · `Get-FileHash` 값과 다를 수 있으니 그것으로 확인하지 않는다).
3. 커밋(`eval/AMENDMENTS.md`) 뒤 `git status --porcelain`이 비어 있다.
4. 이어서 D1 3단계(교사 시험 25회, 실행 전 사용자 확인) → `trial-report` → `python scripts/backup_manifest.py make ft --tag trial` → 외장 복사 → `verify`.
