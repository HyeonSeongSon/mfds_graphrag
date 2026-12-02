"""구어체 질의 정규화 캐시 사전 채움 · 보고 · 검증(2주차 D4). 밤 실행(`normalizer_cache_only: true`)이 서버 없이 캐시만 읽게 한다.

    # 채움(4B 서버가 떠 있어야 함). config 사본에서 normalizer_cache_only만 거짓으로 바꾼다(메모리에서만, 파일을 쓰지 않는다)
    python scripts/prefill_normalize.py --config configs/run/t2c_4b_test.yaml --task cypher --split test
    # 보고(서버 없음): 캐시의 폴백 건수 · id · 비율, 비어 있는 문항 수
    python scripts/prefill_normalize.py --config configs/run/t2c_4b_norm.yaml --task cypher --split dev --report
    # 검증(서버 없음): config마다 원래 config(cache_only)로 같은 문항을 조회해 CacheMiss 0건 확인
    python scripts/prefill_normalize.py --verify-config configs/run/t2c_4b_test.yaml configs/run/t2c_8b_test.yaml --split test

- 문항은 `run.select(evalset, split, task, "colloquial", "headline", None)[0]`, 입력은 `run.question(item, "headline")`: `run.py` 실행과 같은 문항 ·
  같은 입력이다(Text2Cypher는 M4 해결 목록 · 묶음 규칙이 `select()` 안에 있다). `--task`는 `cypher | retrieval | answer` 세 가지.
- 폴백 = 캐시 항목의 `fallback` 필드(정규화 응답이 형식 검증을 통과하지 못해 원문을 쓴 문항). `input_text == 원문`으로 세지 않는다(LLM이 입력을
  그대로 돌려준 정상 결과와 구분되지 않는다).
- 종료 코드: 서버 오류가 있으면 1. `--split dev`에서 폴백 비율이 5%를 넘으면 2(동결 전 관문). `--split test`는 폴백을 보고만 한다(동결 뒤라
  `normalize.md`를 고칠 수 없고, test 문장의 결과를 보고 고치지도 않는다). 검증에서 `CacheMiss`가 있으면 1.
- 이 스크립트는 `hash_files`에 들어가 동결 기록에 포함된다. 동결 뒤 변경하지 않는다.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

FALLBACK_MAX = 0.05
TASKS = ("cypher", "retrieval", "answer")


def _load_cfg(path: str) -> dict:
    import yaml
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def select_items(evalset: Path, split: str, task: str) -> list[tuple[dict, str]]:
    """(문항, 입력 문장). `run.py` 실행과 같은 `select()` · `question()`."""
    import run as R
    items = R.select(evalset, split, task, "colloquial", "headline", None)[0]
    return [(x, R.question(x, "headline")) for x in items]


def _is_infra(e: BaseException) -> bool:
    import run as R
    return R._is_infra(e)


def model_check(cfg: dict) -> None:
    """서버 `/props`의 모델 파일 sha256이 `normalizer_model`과 같은지(다르면 멈춘다)."""
    import requests
    r = requests.get(f"{cfg['normalizer_server'].rstrip('/')}/props", timeout=30)
    r.raise_for_status()
    path = Path(r.json()["model_path"])
    h = hashlib.sha256()
    with path.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    if h.hexdigest() != cfg["normalizer_model"]:
        raise SystemExit(f"서버 모델({path.name}) sha256이 normalizer_model과 다르다: {h.hexdigest()[:12]} ≠ {str(cfg['normalizer_model'])[:12]}")


def fill(cfg: dict, items: list[tuple[dict, str]]) -> dict:
    """캐시에 없는 문항을 서버로 정규화해 채운다. 반환: {done, errors: [id]}."""
    from mfds.pipeline import normalize
    c = copy.deepcopy(cfg)
    c["normalizer_cache_only"] = False
    done, errors = 0, []
    for item, text in items:
        try:
            normalize.apply(c, item, text)
            done += 1
        except Exception as e:  # noqa: BLE001
            if not _is_infra(e):
                raise
            errors.append(item["id"])
    return {"done": done, "errors": errors}


def report(cfg: dict, items: list[tuple[dict, str]]) -> dict:
    """서버 없이 캐시만 읽는 집계. 반환: {n, cached, missing, fallback: [id], fallback_reasons}."""
    from collections import Counter
    from mfds.pipeline import normalize
    n = cached = missing = 0
    fb, why = [], Counter()
    for item, text in items:
        if not item.get("orig_id"):
            continue
        n += 1
        ent = normalize.cache_entry(cfg, text)
        if ent is None:
            missing += 1
            continue
        cached += 1
        if ent.get("fallback"):
            fb.append(item["id"])
            why[ent["fallback"]] += 1
    return {"n": n, "cached": cached, "missing": missing, "fallback": fb, "fallback_reasons": dict(why)}


def verify(cfg: dict, items: list[tuple[dict, str]]) -> dict:
    """원래 config 그대로(`cache_only` 참) 같은 문항을 조회: CacheMiss 건수. 서버를 부르지 않는다(cache_only를 강제)."""
    from mfds.pipeline import normalize
    c = copy.deepcopy(cfg)
    c["normalizer_cache_only"] = True        # 키에 들어가지 않는 값. 검증이 서버로 새지 않게 한다
    ok, miss = 0, []
    for item, text in items:
        try:
            normalize.apply(c, item, text)
            ok += 1
        except normalize.CacheMiss:
            miss.append(item["id"])
    return {"ok": ok, "miss": miss}


def _print_report(r: dict, split: str) -> int:
    rate = len(r["fallback"]) / r["cached"] if r["cached"] else 0.0
    print(f"- 문항 {r['n']:,} · 캐시 {r['cached']:,} · 없음 {r['missing']:,} · 폴백 {len(r['fallback']):,} ({rate:.1%}) {r['fallback_reasons']}")
    if r["fallback"]:
        print("  폴백 id: " + ", ".join(r["fallback"]))
    if split == "dev" and rate > FALLBACK_MAX:
        print(f"## 폴백 비율이 {FALLBACK_MAX:.0%}를 넘음(dev): C를 시작하기 전에 사용자에게 올린다")
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--task", choices=TASKS)
    ap.add_argument("--split", choices=["dev", "test"], default="test")
    ap.add_argument("--evalset", default="eval/evalset/v1-r1")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--verify-config", nargs="+")
    ap.add_argument("--skip-model-check", action="store_true", help="모델 파일 대조를 건너뜀(시험용)")
    a = ap.parse_args(argv)
    ev = Path(a.evalset) if Path(a.evalset).is_absolute() else ROOT / a.evalset

    if a.verify_config:
        bad = 0
        for p in a.verify_config:
            cfg = _load_cfg(p)
            if not cfg.get("query_normalizer"):
                raise SystemExit(f"{p}: query_normalizer가 없는 config는 검증 대상이 아니다")
            r = verify(cfg, select_items(ev, a.split, cfg["task"]))
            print(f"# {p} ({cfg['task']}, {a.split}): 성공 {r['ok']:,}, CacheMiss {len(r['miss']):,}")
            if r["miss"]:
                print("  없음 id: " + ", ".join(r["miss"][:20]) + (" …" if len(r["miss"]) > 20 else ""))
                bad = 1
        return bad

    if not (a.config and a.task):
        ap.error("--config와 --task가 필요하다")
    cfg = _load_cfg(a.config)
    if not cfg.get("query_normalizer"):
        raise SystemExit(f"{a.config}: query_normalizer가 없는 config는 정규화를 쓰지 않는다")
    items = select_items(ev, a.split, a.task)
    print(f"# {a.config} · {a.task} · {a.split}: 문항 {len(items):,}")
    if not a.report:
        if not a.skip_model_check:
            model_check(cfg)
        r = fill(cfg, items)
        print(f"- 채움 완료 {r['done']:,}, 서버 오류 {len(r['errors']):,}")
        if r["errors"]:
            print("  서버 오류 id: " + ", ".join(r["errors"][:20]) + (" …" if len(r["errors"]) > 20 else ""))
    rep = report(cfg, items)
    code = _print_report(rep, a.split)
    if not a.report and r["errors"]:
        return 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
