"""문항별 서브그래프 파일(PREREG 4-5 312행, PLAN 154행): 4B 답변 실행(만드는 실행)의 기록에서 split × set(× input)별 jsonl을 만든다.

    python scripts/subgraph_file.py export --run data/runs/<이름>/dev.jsonl --out-dir data/runs/subgraph/<이름> [--amendment 17]
    python scripts/subgraph_file.py verify --file data/runs/subgraph/<이름>/dev_main.jsonl --run data/runs/<이름>/dev.jsonl [--amendment 17]

- 파일 이름: `<split>_<set>.jsonl`, `--input`이 headline이 아니면 `<split>_<set>_<input>.jsonl`(파일 모드 config `subgraph_files`의 키와 같다).
- 줄(id 순, 키 정렬 JSON): `{id, split, set, input, question, input_text, route, cypher, doc_status, answer_status_4b, subgraph_doc}`.
  - `doc_status`: `ok`(문서 있음, 4B 답변이 잘리거나 형식 오류여도) · `route_format_error`(경로 분류 형식 오류라 문서 없음, `subgraph_doc` null).
    파일 모드는 `doc_status`만 보고, `answer_status_4b`(4B 답변 단계 상태)는 참고용이다.
- 멈추는 경우: meta에 `finished`가 없거나 `stopped`, 파일 모드 실행(`subgraph_files`), 기록 id 집합이 `run.select`로 다시 고른 집합과
  다름(`partial`은 보지 않음: 한 번 true면 계속 true라서), `error` 기록이 있음(인프라 실패는 상속하지 않는다: 4B를 다시 돌린 뒤
  내보낸다), 문서 칸이 없는 기록(최소판 실행).
- `--amendment N`: meta의 `hash_files` 값 전부와 `prompt_sha256`의 앞 12자가 AMENDMENTS 항목 N 본문에 있고 `git_dirty`가 0이어야 한다
  (동결한 코드 · 프롬프트로 만든 실행만 내보낸다).
- 출력: 건수(전체 · doc_status별 · answer_status_4b별 · 경로별)와 파일 sha256(LF 텍스트라 `prereg.sha256`과 같다). 본문은 출력하지 않는다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
import prereg  # noqa: E402
import run as R  # noqa: E402
import score as S  # noqa: E402
from mfds.pipeline.answer import file_key  # noqa: E402


class ExportError(SystemExit):
    pass


def check_meta(meta: dict) -> None:
    if meta.get("task") != "answer" or meta.get("system") != "answer":
        raise ExportError("답변(system answer) 실행이 아니다")
    if (meta.get("config") or {}).get("subgraph_files"):
        raise ExportError("파일 모드 실행이다(만드는 실행의 기록만 내보낸다)")
    if not meta.get("finished") or meta.get("stopped"):
        raise ExportError("끝나지 않았거나 멈춘 실행이다(finished 없음 또는 stopped)")


def check_amendment(meta: dict, n: int, entries=prereg.amendments_entries) -> None:
    entry = next((e for e in entries() if e.get("id") == int(n)), None)
    if entry is None:
        raise ExportError(f"AMENDMENTS 항목 {n}이 없다")
    body = json.dumps(entry, ensure_ascii=False)
    want = {f"file:{k}": v for k, v in (meta.get("hash_files") or {}).items()}
    if meta.get("prompt_sha256"):
        want["prompt"] = meta["prompt_sha256"]
    missing = [k for k, h in want.items() if h[:12] not in body]
    if missing:
        raise ExportError(f"AMENDMENTS 항목 {n}에 이 실행의 해시가 없다: {missing}")
    if meta.get("git_dirty") != 0:
        raise ExportError(f"미커밋 변경이 있던 실행이다(git_dirty {meta.get('git_dirty')})")


def build(run_path: Path, amendment: int | None = None, entries=prereg.amendments_entries) -> tuple[str, bytes, dict]:
    """(파일 이름, 내용 바이트, 건수). 조건이 어긋나면 ExportError."""
    meta = json.loads(S.meta_path(run_path).read_text(encoding="utf-8"))
    check_meta(meta)
    if amendment is not None:
        check_amendment(meta, amendment, entries)
    split, src, inp = meta["split"], meta["set"], meta["input"]
    ev = Path(meta["evalset"])
    ev = ev if ev.is_absolute() else ROOT / ev
    items, _ = R.select(ev, split, "answer", src, inp, None)
    recs = S.read_jsonl(run_path)
    by_id: dict[str, dict] = {}
    for r in recs:
        if r["id"] in by_id:
            raise ExportError(f"기록 id 중복: {r['id']}")
        by_id[r["id"]] = r
    want, got = {x["id"] for x in items}, set(by_id)
    if want != got:
        raise ExportError(f"기록 id 집합이 다시 고른 문항과 다르다: 빠짐 {sorted(want - got)[:10]} · 남음 {sorted(got - want)[:10]}")
    errs = sorted(i for i, r in by_id.items() if r.get("status") == "error")
    if errs:
        raise ExportError(f"error 기록 {len(errs)}개(인프라 실패는 상속하지 않음, 4B를 다시 돌린 뒤 내보낸다): {errs[:10]}")
    field = R.INPUTS[inp]
    rows, cnt = [], Counter()
    for x in sorted(items, key=lambda y: y["id"]):
        r = by_id[x["id"]]
        if "doc_status" not in r:
            raise ExportError(f"{x['id']}: doc_status 칸이 없다(최소판 실행의 기록)")
        ds = r["doc_status"]
        if ds not in ("ok", "route_format_error") or (ds == "ok") != (r.get("subgraph_doc") is not None):
            raise ExportError(f"{x['id']}: doc_status {ds}와 subgraph_doc이 맞지 않는다")
        rows.append({"id": x["id"], "split": split, "set": src, "input": inp, "question": x[field],
                     "input_text": r.get("input_text"), "route": r.get("route"), "cypher": r.get("cypher"),
                     "doc_status": ds, "answer_status_4b": r.get("status"), "subgraph_doc": r.get("subgraph_doc")})
        cnt[f"doc_status:{ds}"] += 1
        cnt[f"answer_status_4b:{r.get('status')}"] += 1
        cnt[f"route:{(r.get('route') or {}).get('route')}"] += 1
    data = "".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in rows).encode("utf-8")
    cnt["total"] = len(rows)
    return f"{file_key(split, src, inp)}.jsonl", data, dict(cnt)


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--run", required=True)
    e.add_argument("--out-dir", required=True)
    e.add_argument("--amendment", type=int)
    v = sub.add_parser("verify")
    v.add_argument("--file", required=True)
    v.add_argument("--run", required=True)
    v.add_argument("--amendment", type=int)
    a = ap.parse_args(argv)
    name, data, cnt = build(Path(a.run), a.amendment)
    sha = hashlib.sha256(data).hexdigest()
    if a.cmd == "export":
        out = Path(a.out_dir) / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        print(f"# {out.as_posix()}  sha256 {sha}")
    else:
        f = Path(a.file)
        cur = f.read_bytes()
        ok = cur == data and f.name == name
        print(f"# {f.as_posix()}  sha256 {hashlib.sha256(cur).hexdigest()}  {'같음' if ok else '다름(다시 만든 내용 ' + sha + ')'}")
        if not ok:
            raise SystemExit(1)
    for k in sorted(cnt):
        print(f"  {k}\t{cnt[k]}")


if __name__ == "__main__":
    main()
