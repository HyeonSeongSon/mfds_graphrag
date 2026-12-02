"""D(그래프 검색 개선) 평가 도우미. 저장소 루트에서: python scripts/d_eval.py <dir> [방식...]
<dir>/<방식>_main.jsonl(main dev 검색)과 <방식>_coll.jsonl(구어체 dev 검색)을 eval/score.py로 채점해
유형별 hit@5 k/n와 합산을 출력한다(docs/week2-notes.md의 D 기준 표와 시도 결과를 같은 도구로 낸다). 채점 결과 JSON은 <dir>/_main_score.json · _coll_score.json."""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
TYPES = ["T1", "T2", "T3", "T4-M1", "T4-M2", "T4-M3", "T7"]
d = sys.argv[1]; methods = sys.argv[2:] or ["vector", "graph", "hybrid"]
res = {}
for part, extra in (("main", []), ("coll", ["--colloquial", "--colloquial-judgments", "eval/colloquial_judgments.csv"])):
    out = f"{d}/_{part}_score.json"
    cmd = [PY, "eval/score.py", "--evalset", "eval/evalset/v1-r1", "--split", "dev", *extra, "--out", out]
    for m in methods:
        cmd += ["--retrieval", f"{m}={d}/{m}_{part}.jsonl"]
    subprocess.run(cmd, cwd=ROOT, capture_output=True, env={"PYTHONIOENCODING": "utf-8", **__import__("os").environ}, check=True)
    j = json.load(open(ROOT / out, encoding="utf-8"))["retrieval"]
    for m in methods:
        res[(part, m)] = {t: (j[m][t]["hit5"]["k"], j[m][t]["hit5"]["n"]) for t in TYPES}
print("%-14s" % "", *["%-7s" % t for t in TYPES], "합산")
for (part, m), r in res.items():
    k = sum(v[0] for v in r.values()); n = sum(v[1] for v in r.values())
    print("%-14s" % f"{part}:{m}", *["%-7s" % f"{r[t][0]}/{r[t][1]}" for t in TYPES], f"{k}/{n}")
