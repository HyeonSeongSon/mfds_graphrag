# AMENDMENTS 30 초안: 핵심 성과 3 결과 동결(최종 파이프라인 로컬 ÷ API 비율)

- 기록: `eval/prereg.py amend --kind output`에 아래 블록을 `--content`로, 아래 "파일 목록 · G0 대조 코드"의 `FILES`(17개)를 `--files`로 넘긴다. 둘 다 이 초안 파일에서 읽어 인자 목록으로 넘긴다(셸 따옴표를 거치지 않음):
  `python -c "import re,subprocess,sys; t=open('docs/amend-draft-core3-freeze-20261215.md',encoding='utf-8').read(); c=re.search(r'## 항목 30 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','output','--content',c,'--files',*ns['FILES']],check=True)"`
- 계기: PLAN 43차 817 · 1309행, AMENDMENTS 28 (6) · 29 (5)("결과를 30(kind output)으로 동결"). 핵심 성과 2를 23, 핵심 성과 1을 27로 동결한 것과 같은 자리다.
- 동결할 파일 17개: 채점 결과 2, 로컬 기록 9(세 행의 jsonl · meta · 서버 확인 json), API 기록 6(세 행의 jsonl · meta).
  - 서브그래프 세 파일은 29가 이미 해시했으므로 다시 넣지 않고 G0-3에서 29 값과 같은지만 본다.
  - 로그 · pid · API 배치 폴더(`*.batch/`)는 넣지 않는다(23과 같음).
- **백업:** `data/runs/`는 git 밖이고, 17개 파일은 아직 외부 사본이 없다. 백업 6에 넣는다. 비용의 근거인 캐시 쓰기 토큰은 `data/runs/answer_api_final/*.batch/state.json`에만 있으므로 **`*.batch/` 폴더도 백업 6에 넣는다.**
- 기록 조건: 이 초안 · `docs/api-cost.md` · `docs/week4-notes.md` · `docs/week4-checks.md`를 커밋한 뒤 G0를 통과하고 사용자가 블록을 확정한다.
  - 블록에 "2026-12-15 사용자 확인"이 있다. 확정이 12-15(KST)를 넘기거나 문구를 고치면 초안 수정 → 커밋 → G0 처음부터.
- 항목 번호 30은 지금 항목 수 29에서 온 값이다(2026-12-15 확인).

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`, `PYTHONIOENCODING=utf-8`), 저장소 루트, Neo4j 켬(G0-0에만 필요). 하나라도 실패하면 기록하지 않는다.

0. `pytest -q`가 890 통과 · 2 건너뜀. 건너뜀이 2보다 많으면 Neo4j가 꺼진 것이라 통과로 보지 않는다.
1. `git status --porcelain` 출력 없음.
2. 항목 수 29: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`.
3. 실행하는 동안 동결이 지켜졌는지와 도구 · 입력
   - `docs/week4-checks.md`의 명령 그대로: [Z2] 두 설정 `ok`, [Z3] 색인 세 파일 `ee0daf6051e3` · `e94580a90780` · `65b9f0e9e80e`, [Z4] `0be716f` 뒤 `changed: 0`.
   - 아래 `g0`: `score.py` · `stats.py` · 서브그래프 세 파일이 29의 `new_hashes`와 같고, m4 · 라벨 검수 · 구어체 판정 파일의 앞 12자가 29 본문에 있다.
4. 아래 `g0`: `FILES` 17개가 모두 있고, 두 실행 폴더 바로 아래에 목록 밖의 `test*` 파일이 없다(`*.batch`는 폴더라 대상이 아님). meta의 커밋 · 미커밋 0 · 설정 해시 · 건수 · 재시도와 로컬 · API 문항 id가 맞는다.
5. 아래 `g0`: 블록의 수치를 결과 파일에서 **세트 · 유형 이름을 붙인 문자열로** 다시 만들어 블록에 있는지 본다. 대조한 문자열을 지운 뒤 **남은 숫자를 모두 출력**하며, 행 번호 · 항목 번호 · 날짜처럼 설명되는 것만 남았는지 사람이 본다.
   `python -c "import re,sys; t=open('docs/amend-draft-core3-freeze-20261215.md',encoding='utf-8').read(); c=re.search(r'## 항목 30 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); sys.exit(ns['g0'](c))"`
6. **다시 채점:** 29 본문의 채점 명령 두 개를 `--out`만 임시 폴더로 바꿔 돌린 결과가 동결할 파일과 바이트까지 같다.
   `python -c "import re,sys; t=open('docs/amend-draft-core3-freeze-20261215.md',encoding='utf-8').read(); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); sys.exit(ns['rescore']())"`
7. `python eval/prereg.py check` 통과.

분기
- 번호가 다르면(항목 수 ≠ 29) 이 초안의 30과 29(기대값)를 고친다. 수치 · 문구가 다르면 블록을 고친다. 둘 다 커밋하고 G0를 처음부터 다시 한다.
- **결과 파일 · 도구 · 입력이 다르거나 다시 채점한 값이 다르면 기록을 중단하고 사용자 판단을 받는다.**

## 항목 30 기록할 문구

```
핵심 성과 3 결과 동결(최종 파이프라인 로컬 ÷ API 정답 근거 인용률 · 해석 문구 · test 결과 파일 고정, PLAN 43차, PREREG 4-5 328 ~ 344행, 2026-12-15 사용자 확인): (1) 계기 · 시점: AMENDMENTS 28(로컬 설정)과 29(서브그래프 파일 · API 설정 · 채점 명령)로 동결한 실행의 test 결과를 모두 본 뒤 하는 기록이다. 이 기록 뒤 작업은 아래 값을 바꾸지 않는다. 표 전체는 docs/week4-notes.md 2절이다. (2) 결과: 로컬은 운영점 Q5 + 베이스 4B few-shot, API는 gpt-6.1-sol이고 같은 서브그래프 파일로 답했다. 값은 로컬 적중/대상 · API 적중/대상 = 로컬 ÷ API 비율 [문항 단위 짝 부트스트랩 95% 구간]이다. 공문서 전체 427/847 · 390/847 = 1.095 [1.031, 1.164], 구어체 전체 397/842 · 340/842 = 1.168 [1.098, 1.242]. 인용 정밀도(로컬 vs API): 공문서 전체 0.380 vs 0.319(n 846, 중립 1 제외), 구어체 전체 0.312 vs 0.278(n 842, 중립 0 제외). 유형별: 공문서 T1 68/200 · 59/200 = 1.153 [0.958, 1.400], 공문서 T2 양성 140/150 · 150/150 = 0.933 [0.893, 0.973], 공문서 T3 63/176 · 34/176 = 1.853 [1.467, 2.462], 공문서 T4-M1 41/60 · 58/60 = 0.707 [0.586, 0.821], 공문서 T4-M2 13/60 · 10/60 = 1.300 [0.733, 2.571], 공문서 T4-M3 28/50 · 6/50 = 4.667 [2.667, 13.500], 공문서 T4-M4 10/30 · 19/30 = 0.526 [0.286, 0.800], 공문서 T7 64/121 · 54/121 = 1.185 [1.043, 1.364]; 구어체 T1 65/200 · 43/200 = 1.512 [1.240, 1.906], 구어체 T2 양성 138/150 · 149/150 = 0.926 [0.880, 0.966], 구어체 T3 46/174 · 20/174 = 2.300 [1.680, 3.500], 구어체 T4-M1 34/60 · 45/60 = 0.756 [0.612, 0.907], 구어체 T4-M2 9/60 · 5/60 = 1.800 [1.000, 5.000], 구어체 T4-M3 24/50 · 1/50 = 24.000 [6.667, 30.000], 구어체 T4-M4 17/29 · 20/29 = 0.850 [0.611, 1.111], 구어체 T7 64/119 · 57/119 = 1.123 [1.016, 1.259]. 구어체 T4-M3은 비율과 구간을 모두 해석하지 않는다: API 적중이 1건이라 부트스트랩 표본의 약 36%가 분모 0으로 구간 계산에서 빠진다(eval/stats.py paired_ratio). 민감도 행 S1 · S2는 두 세트의 전체와 모든 유형에서 기본 행과 같다(API 최종 실패 0 · 벤더 정책 거절 0 · 잘림 0). API 실패 · 정책 거절로 짝에서 뺀 문항이 0이라 5% 기준에 걸린 유형도 없다. 로컬 상태: main ok 985 · truncated 1, 거절 ok 149 · truncated 1, 구어체 ok 1,100 · truncated 2. API 상태: main ok 986, 거절 ok 150, 구어체 ok 1,102. 로컬 · API 모두 재시도 0 · 실행 실패 0 · 형식 오류 0이다. 로컬의 잘림은 오답으로 채점했다(330행). 문항 수: 주 평가 954(175 · 344행)에 T7 121이 들어 있고 그중 인용률 대상이 공문서 847이다(954 − T2 음성 50 − T6 50 − 검수 제외 T3 7). 구어체 842는 954 − 생성 때 자동 검사로 뺀 T3 2(AMENDMENTS 8) − T2 음성 50 − T6 50 − 채점 때 제외 9(T3 7 · T7 2) − M4 정답 미확정 1이다(344행이 요구한 n과 제외 수). 전체에 T7을 넣는 것은 2주차 답변 비교와 같고, T7을 뺀 26 (5)의 결정은 양자화 비교에만 해당한다. 보조 지표(로컬 · API, 검정하지 않은 기술 통계): 거절 세트 거절 정확도 공문서 105/150 · 150/150, 구어체 104/150 · 150/150; T2 음성 판정 공문서 38/50 · 46/50, 구어체 31/50 · 41/50; T6 숫자 공문서 37/50 · 41/50, 구어체 30/50 · 32/50; 일반 문항 오거절(거절 세트 제외) 공문서 13/973 · 385/973, 구어체 23/942 · 414/942; 근거 없는 인용(거절 세트 제외, 건수/인용 수) 공문서 58/1,601 · 0/1,197, 구어체 79/1,808 · 0/1,031. (3) 해석(결과를 본 뒤 정한 문구): ① 비율이 1을 넘은 것을 '로컬이 API보다 정확하다'나 '낫다'로 쓰지 않는다. API는 일반 문항의 39.6%(공문서) · 43.9%(구어체)에 refuse=true로 답했고 335행대로 모델의 답이라 오답으로 채점했다. API는 천장 역할을 하지 못했다(2주차와 같음, docs/week2-notes.md 540행). ② 비율이 1보다 작은 유형을 빠짐없이 적는다: 공문서 T2 양성 0.933 [0.893, 0.973], 공문서 T4-M1 0.707 [0.586, 0.821], 공문서 T4-M4 0.526 [0.286, 0.800], 구어체 T2 양성 0.926 [0.880, 0.966], 구어체 T4-M1 0.756 [0.612, 0.907]은 구간 상한도 1보다 작고, 구어체 T4-M4 0.850 [0.611, 1.111]은 구간이 1을 포함한다. 이 유형들을 'API의 거절이 적은 유형'으로 묶지 않는다(공문서 T4-M4의 API 오거절률은 11/30 = 36.7%). ③ 거절 세트 정확도 · T2 음성 · T6은 두 세트 모두 API 값이 더 높고, 근거 없는 인용은 API가 0건이다(검정하지 않은 기술 통계, 구어체 T6은 두 문항 차이). ④ PREREG 343행은 이 비교를 비율과 95% 구간으로 보고하게 했고 검정은 정하지 않았다. '낫다'는 검정에서 유의할 때만 쓴다는 다른 비교의 문구 규칙(286 · 295 · 353행)을 여기에도 따른다. 새 검정은 추가하지 않는다. ⑤ README · 덱에는 비율을 혼자 쓰지 않고 95% 구간과 API 오거절률을 같은 자리에 적는다. ⑥ 거절 문항을 뺀 비율 같은 새 분석은 사전 등록하지 않은 사후 분석이라 하지 않는다. (4) 한계: 구어체 행은 운영 구성(정규화 Q5) 수치이고 2주차 · 양자화 구어체 행과 정규화 입력이 다르다(28 (2)). 경로 분류와 서브그래프 파일이 2주차와 달라 2주차 비율과 직접 비교하지 않으며, API는 로컬의 경로 분류를 물려받는다(29 (1)). T4는 유형마다 29 ~ 60문항이라 구간이 넓다. T7은 기술 통계다. (5) 29 정정(규칙 · 설정 · 채점에는 영향 없음): ① 29 (1)이 '2주차 비율'로 적은 값은 구어체 값이다. 2주차 공문서 4B 1.036 · 8B 1.142, 2주차 구어체 4B 1.143 · 8B 1.229(docs/week2-notes.md 516 · 530행). ② 29 (2)의 비용은 캐시 쓰기 요금($1.25, 일반 입력 $1.00 대신)을 빠뜨렸다. 한도 추정 7.05 · 8.65달러는 고치면 8.37 · 9.97달러, 2주차 배치 7.06달러는 고치면 8.38달러, 남은 크레딧 추정 36.00달러는 고치면 34.68달러다. 고친 추정도 남은 크레딧의 절반(약 17.3달러) 안이라 한도 판단은 그대로다. 이번 배치의 실제 계산값은 8.37달러다(docs/api-cost.md 2026-12-15 줄). (6) 만든 도구 · 파일: eval/score.py 84f4a2ece25e · eval/stats.py aa093174202e, 명령은 29 (4) 그대로. 로컬 기록은 커밋 0be716f · 설정 807021466cf9, API 기록은 prepare 커밋 ec2be39 · 설정 5e6c496dd04e, 모두 미커밋 0. 동결 파일 17개(new_hashes, prereg.sha256 = .json · .jsonl은 LF 정규화 뒤 sha256): data/runs/score_test/answers_main_final.json 4018cffbc77c · answers_colloquial_final.json d9e20d04dbda, data/runs/answer_q5_final/의 test · test_refusal · test_colloquial 각 jsonl · meta와 test_main · test_refusal · test_colloquial의 server_check.json, data/runs/answer_api_final/의 test · test_refusal · test_colloquial 각 jsonl · meta. 서브그래프 파일 3개는 29의 해시를 그대로 쓴다. 기록 시점에 외부 사본이 없고 백업 6에 넣을 예정이다(API 배치 폴더 *.batch/ 포함, 캐시 쓰기 토큰은 그 안의 state.json에만 있음). (7) 이 기록 뒤: 결과 파일이나 위 해석을 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다. PLAN 43차 R2의 '30 기록 전에는 고치지 않는다'는 시점 제한만 끝나고, 28 (7) · 29 (6)의 장부 선기록 의무는 남는다. docs/week4-checks.md [V1] · [F5]가 [Z2](동결 해시 그대로) 통과를 요구하므로 서빙 쪽 차이는 계속 api/에서 감싼다. 평가용 색인 eval_index.*도 덮어쓰지 않는다(R3).
```

## 파일 목록 · G0 대조 코드

```python
import json, re, shlex, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, "eval")
import prereg

Q5, API, SC = "data/runs/answer_q5_final", "data/runs/answer_api_final", "data/runs/score_test"
ROWS = {"main": "test", "refusal": "test_refusal", "colloquial": "test_colloquial"}
N = {"main": 986, "refusal": 150, "colloquial": 1102}
FILES = [f"{SC}/answers_main_final.json", f"{SC}/answers_colloquial_final.json"]
FILES += [f"{Q5}/{f}{x}" for f in ROWS.values() for x in (".jsonl", ".meta.json")]
FILES += [f"{Q5}/test_{r}.server_check.json" for r in ROWS]
FILES += [f"{API}/{f}{x}" for f in ROWS.values() for x in (".jsonl", ".meta.json")]
SAME29 = ["eval/score.py", "eval/stats.py"] + [f"data/runs/subgraph/answer_q5_final/test_{r}.jsonl" for r in ROWS]
INPUTS = ["eval/evalset/v1-r1/m4_resolved_retrieval.json", "eval/label_audit_judgments.csv", "eval/colloquial_judgments.csv"]
META = {Q5: ("0be716f", "807021466cf9"), API: ("ec2be39", "5e6c496dd04e")}
SETS = {"공문서": "main", "구어체": "colloquial"}
TYPES = ["T1", "T2", "T3", "T4-M1", "T4-M2", "T4-M3", "T4-M4", "T7"]
LABEL = {"T2": "T2 양성"}
REFS = {"행 번호": r"(?:PREREG |PLAN 43차 |4-5 )*\d{2,4}(?: [·~] \d{2,4})*행", "파일 이름": r"docs/[\w.-]+", "날짜": r"2026-\d\d-\d\d",
        "장부 항목": r"(?:AMENDMENTS )?(?<![\d.])(?:8|2[3-9]|30)(?: \(\d\))?(?=[(로와은의이가과), ]|$)(?! ~)", "절 번호": r"\(\d\)", "주차": r"\d주차|43차"}


def J(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def L(p):
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def entry29():
    e = prereg.amendments_entries()[28]
    assert e["id"] == 29
    return e


def kn(m):
    return f"{m['k']}/{m['n']}"


def ci(b):
    return f"{b['ratio']:.3f} [{b['lo']:.3f}, {b['hi']:.3f}]"


def usd(run, scale=None, out=1, write=True):
    """배치 비용(달러): 입력 $1 · 캐시 쓰기 $1.25 · 캐시 읽기 $0.05 · 출력 $5. 캐시 쓰기 토큰은 배치 폴더 state.json에만 있다."""
    total = 0.0
    for f in ROWS.values():
        k = scale[f] if scale else 1
        for r in J(f"{run}/{f}.jsonl.batch/state.json")["results"].values():
            u = r["info"]["usage"]
            d = u.get("prompt_tokens_details") or {}
            w, c = d.get("cache_write_tokens") or 0, d.get("cached_tokens") or 0
            total += (k * (u["prompt_tokens"] - c + (0.25 * w if write else 0) + 0.05 * c) + 5 * out * u["completion_tokens"]) / 1e6
    return total


def chars(run, f):
    return sum(len(m["content"]) for x in L(f"{run}/{f}.jsonl.batch/requests.jsonl") for m in x["body"]["messages"])


def EXPECT():
    out = {}
    for name, key in SETS.items():
        j = J(f"{SC}/answers_{key}_final.json")
        lo, ap, rr = j["answers"]["local"], j["answers"]["api"], j["api_ratio"]
        for t in TYPES:
            s = f"{name} {LABEL.get(t, t)}"
            c = ci(rr[t]["base"])
            out[f"{s} 건수 · 비율"] = f"{s} {kn(lo[t]['cite_hit'])} · {kn(ap[t]['cite_hit'])} = {c}"
            if rr[t]["base"]["ratio"] < 1:
                out[f"{s} 1 미만"] = f"{s} {c}"
        tot = [(sum(a[t]["cite_hit"]["k"] for t in TYPES), sum(a[t]["cite_hit"]["n"] for t in TYPES)) for a in (lo, ap)]
        b = rr["전체"]["base"]
        assert tot[0][1] == tot[1][1] == b["n"] and abs(tot[0][0] / tot[1][0] - b["ratio"]) < 1e-9
        out[f"{name} 전체"] = f"{name} 전체 {tot[0][0]}/{tot[0][1]} · {tot[1][0]}/{tot[1][1]} = {ci(b)}"
        p = b["precision"]
        out[f"{name} 정밀도"] = f"{name} 전체 {p['local'][0]:.3f} vs {p['api'][0]:.3f}(n {p['n']}, 중립 {p['neutral_dropped']} 제외)"
        for t, r in rr.items():
            assert r["dropped"] == 0 and not r["descriptive_only"], (name, t)
            assert all(r[s][k] == r["base"][k] for s in ("S1", "S2") for k in ("ratio", "lo", "hi", "n")), (name, t)
        gen = [t for t in lo if t[0] == "T" and t != "T5"]
        fr = [(sum(a[t]["false_refusal"]["k"] for t in gen), sum(a[t]["false_refusal"]["n"] for t in gen)) for a in (lo, ap)]
        un = [(sum(a[t]["unsupported"]["unsupported"] for t in gen), sum(a[t]["unsupported"]["citations"] for t in gen)) for a in (lo, ap)]
        out[f"{name} 거절 정확도"] = ("거절 세트 거절 정확도", f"{name} {kn(lo['T5']['refuse_ok'])} · {kn(ap['T5']['refuse_ok'])}")
        out[f"{name} T2 음성"] = ("T2 음성 판정", f"{name} {kn(lo['T2']['verdict_ok'])} · {kn(ap['T2']['verdict_ok'])}")
        out[f"{name} T6"] = ("T6 숫자", f"{name} {kn(lo['T6']['number_ok'])} · {kn(ap['T6']['number_ok'])}")
        out[f"{name} 오거절"] = ("일반 문항 오거절", f"{name} {fr[0][0]}/{fr[0][1]} · {fr[1][0]}/{fr[1][1]}")
        out[f"{name} 근거 없는 인용"] = ("근거 없는 인용(거절", f"{name} {un[0][0]}/{un[0][1]:,} · {un[1][0]}/{un[1][1]:,}")
        out[f"{name} API 오거절률"] = f"{100 * fr[1][0] / fr[1][1]:.1f}%({name})"
    m4 = J(f"{SC}/answers_main_final.json")["answers"]["api"]["T4-M4"]["false_refusal"]
    out["M4 오거절"] = f"공문서 T4-M4의 API 오거절률은 {kn(m4)} = {100 * m4['value']:.1f}%"
    out["분모 0"] = f"표본의 약 {100 * (49 / 50) ** 50:.0f}%"
    nm = {"main": "main", "refusal": "거절", "colloquial": "구어체"}
    for who, run in (("로컬", Q5), ("API", API)):
        sts = {r: J(f"{run}/{f}.meta.json")["status_counts"] for r, f in ROWS.items()}
        out[f"{who} 상태"] = f"{who} 상태: " + ", ".join(nm[r] + " " + " · ".join(f"{k} {v:,}" for k, v in s.items()) for r, s in sts.items())
    jm, jc = J(f"{SC}/answers_main_final.json"), J(f"{SC}/answers_colloquial_final.json")
    nt = jm["answers"]["local"]
    neg, t6 = nt["T2"]["verdict_ok"]["n"], nt["T6"]["number_ok"]["n"]
    ex = [i for i in jm["exclusions"]["ids"] if not i.endswith(":c")]
    exc = [i for i in jc["exclusions"]["ids"] if i.endswith(":c")]
    e3, e7 = sum(":t3:" in i for i in exc), sum(":t7:" in i for i in exc)
    n1, n2 = jm["api_ratio"]["전체"]["base"]["n"], jc["api_ratio"]["전체"]["base"]["n"]
    pend = jc["answers"]["local"]["T4-M4"]["counts"]["정답 미확정"]
    assert all(":t3:" in i for i in ex) and 954 - neg - t6 - len(ex) == n1
    assert 954 - 2 - neg - t6 - len(exc) - pend == n2
    out["공문서 n"] = f"T7 {nt['T7']['cite_hit']['n']}이 들어 있고 그중 인용률 대상이 공문서 {n1}이다(954 − T2 음성 {neg} − T6 {t6} − 검수 제외 T3 {len(ex)})"
    out["구어체 n"] = (f"구어체 {n2}는 954 − 생성 때 자동 검사로 뺀 T3 2(AMENDMENTS 8) − T2 음성 {neg} − T6 {t6} − 채점 때 제외 {len(exc)}"
                    f"(T3 {e3} · T7 {e7}) − M4 정답 미확정 {pend}이다")
    for name, d, k in (("공문서", SC, "main"), ("구어체", f"{SC}/after22", "colloquial")):
        r = [J(f"{d}/answers_{k}_{m}.json")["api_ratio"]["전체"]["base"]["ratio"] for m in ("4b", "8b")]
        out[f"2주차 {name}"] = f"2주차 {name} 4B {r[0]:.3f} · 8B {r[1]:.3f}"
    W2 = "data/runs/answer_api"
    sc = {f: chars(API, f) / chars(W2, f) for f in ROWS.values()}
    tot = sum(chars(API, f) for f in ROWS.values()) / sum(chars(W2, f) for f in ROWS.values())
    flat = {f: tot for f in ROWS.values()}
    old, new = [usd(W2, flat, k, False) for k in (1, 2)], [usd(W2, sc, k) for k in (1, 2)]
    w0, w1 = usd(W2, write=False), usd(W2)
    out["추정 정정"] = f"한도 추정 {old[0]:.2f} · {old[1]:.2f}달러는 고치면 {new[0]:.2f} · {new[1]:.2f}달러"
    out["2주차 비용"] = f"2주차 배치 {w0:.2f}달러는 고치면 {w1:.2f}달러"
    left = round(43.06 - w1, 2)
    assert new[1] <= left / 2
    out["잔액"] = f"남은 크레딧 추정 {43.06 - w0:.2f}달러는 고치면 {left:.2f}달러"
    out["절반"] = f"절반(약 {left / 2:.1f}달러)"
    out["이번 비용"] = f"실제 계산값은 {usd(API):.2f}달러"
    for f in ("eval/score.py", "eval/stats.py"):
        out[f] = f"{f} {prereg.sha256(Path(f))[:12]}"
    out["결과 해시"] = " · ".join(f"{p} {prereg.sha256(Path(SC) / Path(p).name)[:12]}" for p in (FILES[0], "answers_colloquial_final.json"))
    out["로컬 커밋"] = f"로컬 기록은 커밋 {META[Q5][0]} · 설정 {META[Q5][1]}"
    out["API 커밋"] = f"API 기록은 prepare 커밋 {META[API][0]} · 설정 {META[API][1]}"
    out["파일 수"] = f"동결 파일 {len(FILES)}개"
    return out


def g0(block):
    bad, e = [], entry29()
    bad += [f"29와 다른 해시 {f}" for f in SAME29 if prereg.sha256(Path(f)) != e["new_hashes"][f]]
    bad += [f"29 본문에 없는 입력 {f}" for f in INPUTS if prereg.sha256(Path(f))[:12] not in e["content"]]
    if len(FILES) != 17 or len(set(FILES)) != 17:
        bad.append(f"FILES {len(FILES)}")
    bad += [f"없음 {f}" for f in FILES if not Path(f).is_file()]
    extra = {p.as_posix() for d in (Q5, API) for p in Path(d).glob("test*") if p.is_file()}
    bad += [f"목록 밖 test 파일 {x}" for x in sorted(extra - set(FILES))]
    for r, f in ROWS.items():
        ids = {}
        for run, (commit, cfg) in META.items():
            m, rec = J(f"{run}/{f}.meta.json"), [x["id"] for x in L(f"{run}/{f}.jsonl")]
            ids[run] = set(rec)
            if not (m["git_commit"].startswith(commit) and m["git_dirty"] == 0 and m["config_sha256"].startswith(cfg)
                    and m["n_records"] == len(rec) == len(set(rec)) == N[r] and m["retries_total"] == 0
                    and not m["partial"] and not m["stopped"] and set(m["status_counts"]) <= {"ok", "truncated"}):
                bad.append(f"meta {run}/{f}")
        if ids[Q5] != ids[API]:
            bad.append(f"문항 id 다름 {f}")
        if J(f"{Q5}/test_{r}.server_check.json")["ok"] is not True:
            bad.append(f"서버 확인 {r}")
    exp, rest = EXPECT(), block
    for k, s in exp.items():
        if isinstance(s, tuple):   # 보조 지표: 지표 이름이 시작하는 절(다음 ';' 또는 절 끝) 안에서 찾는다
            seg = re.search(re.escape(s[0]) + r"[^;]*?(?:;|\. \(3\))", block)
            ok, s = bool(seg and s[1] in seg.group(0)), s[1]
        else:
            ok = s in block
        if not ok:
            bad.append(f"블록에 없음 {k}: {s}")
        rest = rest.replace(s, " ▢ ")
    print(f"G0-3 해시 {len(SAME29) + len(INPUTS)} · G0-4 파일 {len(FILES)} · G0-5 수치 {len(exp)}")
    print("위반:", bad or 0)
    print("대조하지 않은 숫자(사람이 확인):")
    for name, pat in REFS.items():   # 원문을 가리키는 번호는 종류별로 모아 보여 준다
        hit = [m.group(0) for m in re.finditer(pat, rest)]
        rest = re.sub(pat, " ", rest)
        print(f"   {name} {len(hit)}:", " | ".join(dict.fromkeys(hit)))
    for m in re.finditer(r"(?<![A-Za-z\d.])\d[\d,.]*", rest):
        print("    …" + rest[max(0, m.start() - 22):m.end() + 14])
    return 1 if bad else 0


def rescore():
    cmds = re.findall(r"python (eval/score\.py .*?\.json)(?= [;.])", entry29()["content"])
    assert len(cmds) == 2
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for c in cmds:
            a = shlex.split(c)
            i = a.index("--out") + 1
            src, a[i] = a[i], str(Path(tmp) / Path(a[i]).name)
            subprocess.run([sys.executable, *a], check=True, capture_output=True)
            same = Path(a[i]).read_bytes() == Path(src).read_bytes()
            print("G0-6", src, "같음" if same else "다름")
            bad += not same
    return 1 if bad else 0
```

## 기록 뒤 확인

1. `amend` 출력의 `"id"`가 30, kind output, `new_hashes` 17개(null 0)이고 값이 모두 `prereg.sha256(파일)`과 같다.
2. 기록된 본문이 블록과 글자까지 같다.
3. `python eval/prereg.py check` 통과.
4. `git status`에 `eval/AMENDMENTS.md` 하나만 있고 1줄 추가다.
5. (사용자) `eval/AMENDMENTS.md` 커밋.
6. notes 2절(G0 값 · 기록 결과) · checks [K9] · [Z7] · vault를 갱신한다 → (사용자) notes · checks 커밋 → `git status --porcelain`이 비어 있다.
