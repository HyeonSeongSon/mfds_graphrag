# AMENDMENTS 27 초안: 3주차 결과 동결(어댑터 B 채택 판정 · 핵심 성과 1 · 양자화 표)

- 기록: `eval/prereg.py amend --kind output`에 아래 블록을 `--content`로, 아래 "파일 목록 · G0 대조 코드"의 `FILES`(77개)를 `--files`로 넘긴다. 둘 다 이 초안 파일에서 읽어 인자 목록으로 넘긴다(셸 따옴표를 거치지 않음):
  `python -c "import re,subprocess,sys; t=open('docs/amend-draft-core1-quant-freeze-20261212.md',encoding='utf-8').read(); c=re.search(r'## 항목 27 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); subprocess.run([sys.executable,'eval/prereg.py','amend','--kind','output','--content',c,'--files',*ns['FILES']],check=True)"`
- 계기: PLAN 169행 3주차 완료 항목("어댑터 B 채택 여부, 핵심 성과 1, 양자화 표")과 91행(12-12 ~ 13 "핵심 성과 1 · 양자화 표"). 핵심 성과 2를 AMENDMENTS 23으로 동결한 것과 같은 형식이다.
- 기록 조건: `quant_dev.py`(report 명령) · 테스트 · `eval/quant_test_table.json` · 이 초안 · notes를 커밋한 뒤 G0를 통과하고 사용자가 블록을 확정한다.
- 항목 번호 27은 지금 항목 수 26에서 온 값이다.
- `data/runs/`는 git 밖이다. 이 항목의 `new_hashes`가 결과 파일의 기준값이다. 같은 파일은 백업 5(`backup5_1212`, Google Drive)에 이미 있다(`eval/quant_test_table.json`은 git에 있음).

## 기록 직전 게이트(G0)

**실행 환경:** `mfds-graphrag` 환경의 파이썬(Bash: `/c/Users/kikki/miniconda3/envs/mfds-graphrag/python.exe`, `PYTHONIOENCODING=utf-8`), 저장소 루트, Neo4j 켬.

0. `pytest -q` 통과. 기대값 888 통과 · 2 건너뜀(커밋 전 사전 확인). 건너뜀이 2보다 많으면 Neo4j가 꺼진 것이라 통과로 보지 않는다.
1. `git status --porcelain` 출력 없음.
2. 항목 수 26: `python -c "import sys; sys.path.insert(0,'eval'); import prereg; print(len(prereg.amendments_entries()))"`.
3. ~ 5. 아래 대조 코드의 `g0(block)`이 0을 돌려준다:
   `python -c "import re,sys; t=open('docs/amend-draft-core1-quant-freeze-20261212.md',encoding='utf-8').read(); c=re.search(r'## 항목 27 기록할 문구\n\n.{3}\n(.+?)\n.{3}\n',t,re.S).group(1); ns={}; exec(re.search(r'## 파일 목록 · G0 대조 코드\n\n.{3}python\n(.+?)\n.{3}\n',t,re.S).group(1),ns); sys.exit(ns['g0'](c))"`
   - G0-3 디스크 도구 해시: `eval/score.py` 84f4a2ece25e · `eval/score_cypher.py` 135386e8dc12 · `scripts/quant_dev.py` 3dcec0152bfc.
   - G0-4 `FILES` 77개가 모두 있고, `data/runs/t2c_4b_lora/test*`와 `data/runs/quant/<q8 · q4 · iq4 · q5>/*test*`(서버 로그 제외) 중 목록 밖 파일이 없다. 양자화 표의 입력 파일 해시가 지금 파일과 같다.
   - G0-5 블록의 수치 문자열 43개가 결과 JSON에서 같은 형식으로 다시 만든 값과 같고 블록 안에 있다. 운영점 q5 · 대체 규칙 · 주장 후보 없음 · 순서 [q4, iq4]를 확인한다.
6. `python eval/prereg.py check` 통과.

## 항목 27 기록할 문구

```
3주차 결과 동결(어댑터 B 채택 판정 · 핵심 성과 1 · 양자화 표 · test 결과 파일 고정, PLAN 169행 3주차 완료 항목, PREREG 4-5 345 ~ 353행 · 354 ~ 368행, 2026-12-12 사용자 확인): (1) 계기 · 시점: 어댑터 B test(AMENDMENTS 25 동결, 기록 커밋 f825782)와 양자화 test(26 동결, 기록 커밋 29fbaed)의 결과를 모두 본 뒤 하는 기록이다. 이 기록 뒤 4주차 작업은 아래 값 · 판정 · 운영점을 바꾸지 않는다. 표 전체는 docs/week3-notes.md 4-4 · 5-7 · 5-9(구어체 답변 짝 구간은 5-9), 양자화 표 JSON은 eval/quant_test_table.json이다. (2) 어댑터 B 채택 판정(PREREG 345 · 346행, Text2Cypher 공문서 450, 같은 기준 Q4 파일): 베이스 4B few-shot 237/450 → 어댑터 B (a) 272/450, 어댑터 − 베이스 +0.078 [+0.022, +0.131] p=0.0079(b 100 · c 65). McNemar p < 0.05는 충족하고 점 추정 +10%p 이상은 미달이라 미채택이다. 이후 Text2Cypher(양자화 운영점 지표 · 4주차 최종 파이프라인)는 베이스 4B few-shot(2주차 D4 동결 프롬프트 그대로)이고, test 판정은 다시 하지 않는다(350행). 거절 150(보조) 어댑터 − 베이스 +0.133 [+0.047, +0.220] p=0.0037. heldout_law 5 · held-out 의도 80은 155 미만이라 기술 통계다. (3) 핵심 성과 1(8B 보조 비교, PREREG 347 · 353행, 같은 450문항): 어댑터 B 4B − 8B few-shot +0.053 [-0.002, +0.107] p=0.0704. p < 0.05로 4B가 높지 않으므로 '8B보다 낫다'고 쓰지 않고 차이와 구간을 그대로 보고한다(유의한 차이를 검출하지 못함). 어댑터 B가 미채택이라는 점을 같은 표에 적는다. 2주차에 잰 베이스 4B few-shot − 8B -0.024 [-0.053, +0.004] p=0.1439(추가 실행 없음, AMENDMENTS 23 t2c_main). 8B는 248/450. 학습한 의도 370 · held-out 의도 80: 베이스 236/370 · 1/80, 어댑터 272/370 · 0/80, 8B 245/370 · 3/80. 4B 기준 Q4와 8B 공식 Q4_K_M 모두 imatrix 없음(docs/d1-checks.md)이라 PLAN 591행의 양자화 방식 차이 한계는 해당하지 않는다. 구어체 행(352행, 판정은 공문서 행 기준, 함께 보고): 주장 행(정규화 켬) 어댑터 − 베이스 +0.024 [-0.011, +0.062] p=0.2416로 공문서 행 차이보다 작아 352행의 '따로 적음' 조건이 아니다. 보조 행(원래 입력)은 어댑터 − 베이스 +0.082 [+0.040, +0.124] p=0.0002로 공문서 행 +0.078보다 0.4%p(문항 2개) 커서 352행에 따라 따로 적는다(352행은 '구어체 행'이라고만 하고 369행은 보조 행도 어댑터 B 구어체 행으로 부름). 주장 행 어댑터 − 8B +0.171 [+0.122, +0.220] p<0.0001. (4) 양자화 표 · dev 측정(PREREG 363 ~ 368행, 측정은 12-11 dev 선별 실행, 원자료는 AMENDMENTS 26의 eval/quant_dev_selection.json): 구성 · 적재 층 · VRAM 기준값 / 최대 / 차이(MiB) · 어댑터 공유 메모리 증가(MiB) · 생성 / 프롬프트 tok/s(dev 답변 165문항) = Q8 37/37 · 701.8 / 5,596 / 4,894.2 · 111.6 · 50.9 / 2,119; Q5 37/37 · 690.0 / 4,738 / 4,048.0 · 165.4 · 65.1 / 1,948; Q4 37/37 · 919.0 / 4,224 / 3,305.0 · 139.3 · 71.1 / 2,003; iQ4 37/37 · 822.0 / 4,049 / 3,227.0 · 137.0 · 71.3 / 1,999; Q3 37/37 · 862.0 / 3,651 / 2,789.0 · 110.0 · 64.9 / 1,796. VRAM 기록 간격은 약 1.1 ~ 1.6초였고(26 (4)(b)), 구성 간 비교는 차이(서버 몫)로 한다. 모든 구성이 전 층 GPU 적재라 368행의 오프로드 문구는 8B에만 쓰며, 속도는 같은 실행 환경에서 잰 운영 참고 측정값이고 효율 개선을 검정한 결과가 아니다(26 (4)(a)). 속도 · VRAM은 운영점 판정에 쓰지 않았다(367행). (5) 비열등성 판정 · 운영점(PREREG 360 · 361행, 답변 주 지표 = T7을 뺀 cite_hit 문항 단위 합산 n 726(26 (5)), Text2Cypher 주 지표 = 공문서 450 전체, (후보 − Q8) 짝 부트스트랩 95% 구간 · 양측 정확 McNemar): Q8 답변 0.506 · Text2Cypher 0.536. 고정 순서 첫 후보 기준 Q4: 답변 -0.033 [-0.054, -0.012] p=0.0018, Text2Cypher -0.009 [-0.033, +0.018] p=0.6177 → 두 하한 모두 기준(답변 −2%p, Text2Cypher −3%p보다 위) 미달이라 미통과. imatrix Q4: 답변 -0.040 [-0.061, -0.021] p=0.0001, Text2Cypher +0.036 [+0.016, +0.056] p=0.0009 → 앞 후보가 미통과라 비열등성을 주장하지 않고 기술 통계로만 적는다(답변 하한도 기준 미달). 통과한 후보가 없어 운영점 Q5_K_M(대체 구성, 361행)이다. Q5는 답변 -0.007 [-0.026, +0.012] p=0.5758, Text2Cypher +0.040 [+0.022, +0.060] p<0.0001이고, 358행대로 비열등성은 주장하지 않는다(답변 하한이 −2%p 아래). 각 구성 test 값: Q4 답변 0.472 · Text2Cypher 0.527, iQ4 답변 0.466 · Text2Cypher 0.571, Q5 답변 0.499 · Text2Cypher 0.576. 보고서에는 운영점이 사전 등록한 고정 순서 규칙(대체 규칙)으로 정해졌다고 적고, Q5를 'Q8과 비열등'이라고 쓰지 않는다. dev 선별(n 105, T7 제외)에서 두 Q4의 답변 차이는 0.0이었고 test에서 위처럼 벌어졌다(dev는 −5%p 거르기 단계). (6) 거절 세트 · 구어체 행(기술 통계, PREREG 362행, 판정에 쓰지 않음): 거절 150 답변 T5 refuse_ok · Text2Cypher 거절 전체 = Q8 0.660 · 0.687; Q4 0.640 · 0.720; iQ4 0.613 · 0.700; Q5 0.680 · 0.667. 구어체(Q8 · 기준 Q4 · imatrix Q4, 답변은 T7을 뺀 n 723, Text2Cypher는 n 450이고 정규화는 세 구성 모두 기준 Q4 캐시(26 (6))): 답변 · Text2Cypher 값 Q8 0.487(352/723) · 0.420; Q4 0.456(330/723) · 0.407; iQ4 0.444(321/723) · 0.411. (− Q8) 답변 Q4 -0.030 [-0.054, -0.007] p=0.0103 · iQ4 -0.043 [-0.066, -0.021] p=0.0003, Text2Cypher Q4 -0.013 [-0.031, +0.004] p=0.2379 · iQ4 -0.009 [-0.024, +0.007] p=0.3877. 구어체 행은 줄이지 않았다(26 (7)). 답변 · Text2Cypher 제외 목록은 2주차 채점 결과와 같다. (7) 결과를 만든 도구: 채점 eval/score.py 84f4a2ece25e · eval/score_cypher.py 135386e8dc12(25 · 26과 같음). eval/quant_test_result.json은 scripts/quant_dev.py fde8fad586c6(26) noninf로 만들었다. eval/quant_test_table.json은 quant_dev.py 3dcec0152bfc report로 만들었다(26 버전에 report 명령과 구어체 답변 짝 계산만 더했고, check · noninf는 같음). report는 check를 다시 돌리고, 구어체 답변 유형별 k · n이 answers_test_colloquial_score.json과 같음을 확인한 뒤 쓴다. (8) 동결 파일 77개(new_hashes, prereg.sha256 = .json · .jsonl은 LF 정규화 뒤 sha256): data/runs/t2c_4b_lora/의 test · test_refusal · test_colloquial · test_colloquial_raw 각 jsonl · meta.json · server_check.json 12와 test_score · test_colloquial_score 2. data/runs/quant/의 이번 test 기록 19행(q8 답변 · Text2Cypher 각 main · refusal · colloquial, q4 답변 세 행, iq4 답변 · Text2Cypher 각 세 행, q5 답변 · Text2Cypher 각 main · refusal) 각 jsonl · meta.json · server_check.json 57과 채점 4(answers_test_score · answers_test_colloquial_score · t2c_test_score · t2c_test_colloquial_score). eval/quant_test_result.json · eval/quant_test_table.json. 재사용한 기준 Q4 Text2Cypher 기록 3개(data/runs/t2c_4b/test*)는 23 · 26에 있어 넣지 않는다. (9) 이 기록 뒤 결과 파일 · 위 판정 · 해석 · 운영점을 바꿔야 하면 이유와 새 해시를 먼저 이 장부에 적는다.
```

## 파일 목록 · G0 대조 코드

```python
import json, sys
from pathlib import Path
sys.path.insert(0, "eval")
import prereg

L, QR = "data/runs/t2c_4b_lora", "data/runs/quant"
L_ROWS = ["test", "test_refusal", "test_colloquial", "test_colloquial_raw"]
FILES = [f"{L}/{r}{x}" for r in L_ROWS for x in (".jsonl", ".meta.json", ".server_check.json")]
FILES += [f"{L}/test_score.json", f"{L}/test_colloquial_score.json"]
Q_ROWS = {"q8": {"answer": ("main", "refusal", "colloquial"), "cypher": ("main", "refusal", "colloquial")},
          "q4": {"answer": ("main", "refusal", "colloquial")},
          "iq4": {"answer": ("main", "refusal", "colloquial"), "cypher": ("main", "refusal", "colloquial")},
          "q5": {"answer": ("main", "refusal"), "cypher": ("main", "refusal")}}
SUF = {"main": "", "refusal": "_refusal", "colloquial": "_colloquial"}
PRE = {"answer": "answer", "cypher": "t2c"}
for q, ts in Q_ROWS.items():
    for t, rows in ts.items():
        for r in rows:
            FILES += [f"{QR}/{q}/{PRE[t]}_test{SUF[r]}.jsonl", f"{QR}/{q}/{PRE[t]}_test{SUF[r]}.meta.json",
                      f"{QR}/{q}/test_{t}_{r}.server_check.json"]
FILES += [f"{QR}/{n}.json" for n in ("answers_test_score", "answers_test_colloquial_score", "t2c_test_score",
                                      "t2c_test_colloquial_score")]
FILES += ["eval/quant_test_result.json", "eval/quant_test_table.json"]
TOOLS = {"eval/score.py": "84f4a2ece25e", "eval/score_cypher.py": "135386e8dc12", "scripts/quant_dev.py": "3dcec0152bfc"}
NAME = {"q8": "Q8", "q5": "Q5", "q4": "Q4", "iq4": "iQ4", "q3": "Q3"}


def J(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def F(d):   # 차이 [구간] p
    p = "p<0.0001" if d["p"] < 1e-4 else f"p={d['p']:.4f}"
    return f"{d['diff']:+.3f} [{d['lo']:+.3f}, {d['hi']:+.3f}] {p}"


def KN(run, row):
    m = run[row]["main"]
    return f"{m['k']}/{m['n']}"


def EXPECT():
    out = {}
    a, c, w = J(f"{L}/test_score.json"), J(f"{L}/test_colloquial_score.json"), J("data/runs/score_test/t2c_main.json")
    out["lora_base"] = F(a["compare"]["lora:base"]["전체"])
    out["lora_base_bc"] = f"b {a['compare']['lora:base']['전체']['b']} · c {a['compare']['lora:base']['전체']['c']}"
    out["lora_base_ref"] = F(a["compare"]["lora:base"]["거절 전체"])
    out["lora_8b"] = F(a["compare"]["lora:8b"]["전체"])
    out["base_8b_w2"] = F(w["compare"]["4b:8b"]["전체"])
    for k in ("base", "lora", "8b"):
        out[f"n_{k}"] = KN(a["runs"][k], "전체")
        out[f"int_{k}"] = f"{KN(a['runs'][k], '학습한 의도')} · {KN(a['runs'][k], 'held-out 의도')}"
    out["col_on"] = F(c["compare"]["lora_on:base_on"]["전체"])
    out["col_raw"] = F(c["compare"]["lora_raw:base_raw"]["전체"])
    out["col_8b"] = F(c["compare"]["lora_on:8b_on"]["전체"])
    out["heldout_law"] = f"heldout_law {a['runs']['lora']['heldout_law=True']['main']['n']}"
    t = J("eval/quant_test_table.json")
    for q, r in t["rows"].items():
        out[f"mem_{q}"] = (f"{NAME[q]} {r['layers']} · {r['vram_base_mib']:,.1f} / {r['vram_max_mib']:,.0f} / {r['vram_delta_mib']:,.1f} · "
                           f"{r['adapter_shared_delta_mib']:.1f} · {r['gen_tok_s']:.1f} / {r['prompt_tok_s']:,}")
        if "test" in r:
            out[f"val_{q}"] = f"{NAME[q]} 답변 {r['test']['answer']:.3f} · Text2Cypher {r['test']['t2c']:.3f}"
            if r["test"]["vs_q8"]:
                out[f"ans_{q}"] = F(r["test"]["vs_q8"]["answer"])
                out[f"t2c_{q}"] = F(r["test"]["vs_q8"]["t2c"])
            out[f"ref_{q}"] = f"{NAME[q]} {r['refusal']['answer_refuse_ok']:.3f} · {r['refusal']['t2c']:.3f}"
        if "colloquial" in r:
            cc = r["colloquial"]
            out[f"colv_{q}"] = f"{NAME[q]} {cc['answer']['value']:.3f}({cc['answer']['k']}/{cc['answer']['n']}) · {cc['t2c']:.3f}"
            if cc["answer_vs_q8"]:
                out[f"cola_{q}"] = F(cc["answer_vs_q8"])
                out[f"colt_{q}"] = F(cc["t2c_vs_q8"])
    ns = {t["rows"][q]["test"]["vs_q8"]["answer"]["n"] for q in ("q4", "iq4", "q5")}
    assert len(ns) == 1, ns
    out["n_answer"] = f"합산 n {ns.pop()}"
    out["op"] = f"운영점 {NAME[t['operating_point']]}"
    assert t["operating_point"] == "q5" and t["by_fallback"] and t["claimed"] == [] and t["order"] == ["q4", "iq4"]
    return out


def g0(block):
    bad = []
    for f, h in TOOLS.items():
        if not prereg.sha256(Path(f)).startswith(h):
            bad.append(f"도구 해시 {f}")
    if len(FILES) != 77 or len(set(FILES)) != 77:
        bad.append(f"FILES {len(FILES)}")
    bad += [f"없음 {f}" for f in FILES if not Path(f).exists()]
    extra = {p.as_posix() for p in Path(L).glob("test*") if p.is_file()}
    for q in Q_ROWS:
        extra |= {p.as_posix() for p in Path(f"{QR}/{q}").glob("*test*") if p.is_file() and not p.name.endswith(".log")}
    bad += [f"목록 밖 test 파일 {e}" for e in sorted(extra - set(FILES))]
    t = J("eval/quant_test_table.json")
    for p, h in t["inputs"].items():   # 양자화 표가 지금 결과 파일로 만들어졌는지
        if not prereg.sha256(Path(p)).startswith(h) and not __import__("hashlib").sha256(Path(p).read_bytes()).hexdigest().startswith(h):
            bad.append(f"표 입력 해시 다름 {p}")
    exp = EXPECT()
    bad += [f"블록에 없음 {k}: {s}" for k, s in exp.items() if s not in block]
    print(f"G0-3 도구 {len(TOOLS)} · G0-4 파일 {len(FILES)} · G0-5 수치 {len(exp)}")
    print("위반:", bad or 0)
    return 1 if bad else 0
```

## 기록 뒤 확인

1. `amend` 출력의 `"id"`가 27이고 `new_hashes`가 77개, null 값이 없다.
2. `new_hashes`의 각 값이 `prereg.sha256(파일)`과 같다(.json · .jsonl은 LF 정규화).
3. 커밋(`eval/AMENDMENTS.md`) 뒤 `git status --porcelain`이 비어 있다.
4. 백업: 77개 중 git 밖 75개는 백업 5(`backup5_1212`)에 같은 바이트로 있다(`verify 5`로 로컬 확인 가능).

## 준비 확인(2026-12-12, 기록 전)

- `quant_dev.py report --commit 29fbaed`: 기록 확인 통과, 구어체 답변 유형별 k · n이 `answers_test_colloquial_score.json`과 같음, 운영점 q5.
- G0-3 ~ 5 사전 실행(커밋 전): 위반 0.
- `pytest -q`: 888 통과 · 2 건너뜀(이전 887에 `test_build_table_rows_and_colloquial_pool_exclude_t7` 추가). 추적 파일에 평가 문장 없음(평가셋 문장 조각 대조 0).
