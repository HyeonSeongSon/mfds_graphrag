"""외장 백업 목록 · 대조(PLAN "백업(재발 방지)" 표 1 ~ 5). 건수 · 크기 · 해시만 출력한다(파일 내용은 읽어 해시만 계산).

    python scripts/backup_manifest.py make 1                 # 백업 1 대상 → data/backups/backup1.sha256
    python scripts/backup_manifest.py verify 1 E:\\mfds-backup1  # 복사한 곳에서 다시 계산해 대조
    python scripts/backup_manifest.py make colloquial --tag ood      # 시점마다 목록을 따로 남김(덮어쓰지 않음)
    python scripts/backup_manifest.py verify colloquial D:\\mfds_backup1 --tag ood

- 목록 파일은 `sha256sum` 형식(`<sha256>  <저장소 기준 경로>`)이라 Git Bash의 `sha256sum -c`로도 대조할 수 있다.
- 복사할 때는 저장소 기준 경로를 그대로 둔다(예: `<백업 폴더>/data/raw/20261105/...`). 목록 파일도 같이 복사한다.
- `data/backups/`는 git 제외다. 목록 파일 자체의 sha256은 PLAN 변경 이력에 적는다.
- 백업 2 ~ 5 대상은 그 시점에 `SETS`에 더한다(각 백업에는 그 시점까지 새로 생긴 것만 더함).
- `--tag`를 주면 목록 파일이 `backup{세트}_{태그}.sha256`이 되고, 같은 이름이 이미 있으면 `make`가 멈춘다.
  `verify`에도 같은 태그를 준다. 태그가 없으면 `backup{세트}.sha256`(지금 동작 그대로).
"""

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "backups"
# PLAN 백업 표 1: 11-24 밤 잠금 직후 — 스냅숏, data/raw/manual/, 평가셋 v1 · 제외 목록 · M4 후보.
# 라벨 검수 파일은 판정 중이라 바뀌지만, 원문이 든 git 제외 파일이라 그때그때의 사본으로 함께 둔다.
SETS = {
    "1": ["data/raw/20261105", "data/raw/20261029", "data/raw/manual", "eval/evalset/v1", "eval/exclusion_ids.json",
          "eval/label_audit.csv"],
    # PREREG 4-2-1 "외장 백업": 구어체 생성 직후 · 검수 직후 · 재생성 직후. review.csv(원문 · 판정 입력)는 git 밖이라
    # 백업이 유일한 사본이고, 판정 CSV는 커밋되지만 같은 시점 사본으로 함께 둔다. 없는 대상은 건너뛰지 않고 멈춘다.
    # PLAN 백업 표 2: 추출 적재 뒤 — API 추출 결과(data/cache/extract) · 임베딩 캐시(data/cache/embed). API 비용 · 밤 하나
    "2": ["data/cache"],
    "colloquial": ["eval/evalset/v1/colloquial", "eval/colloquial_judgments.csv", "eval/colloquial_errors.csv"],
    # PREREG 4-2 · :413 재생성(AMENDMENTS 13, 구성 고정): v1-r1(jsonl은 git 밖) · 새 추출 해석 · 이전(잠금 refs) 추출 해석.
    # v1 디렉터리 · exclusion_ids.json은 백업 1 · colloquial에 이미 있고 바뀌지 않았다.
    "r1": ["eval/evalset/v1-r1", "data/cache/extract/results_resolved.jsonl",
           "data/cache/extract/results_resolved_v1refs.jsonl"],
    # PLAN 백업 표 3(2주차 D4 저녁 동결 직후): 평가용 그래프 dump(F.0, d4freeze) · 성분 한글명 사전(고정판 + dev 추가분) ·
    # 정답 Cypher 결과 파일(해시는 AMENDMENTS) · 기준 4B Q4 파일 자체 · 모델 해시 목록(AMENDMENTS 11이 든 eval/AMENDMENTS.md).
    # 구어체 세트는 `colloquial` · `r1` 세트에 이미 있어 "새로 생긴 것만" 규칙에 따라 중복하지 않는다.
    "3": ["data/neo4j/backups/d4freeze", "data/aliases/ingredient_ko.tsv", "data/aliases/ingredient_ko_dev.tsv",
          "data/runs/gold/t2c_gold_v1-r1.json", "models/qwen3-4b/qwen3-4b-Q4_K_M.gguf", "eval/AMENDMENTS.md"],
    # PLAN 백업 표 4(12-07, 핵심 성과 2 동결 뒤): test 기준선 결과 · 문항별 서브그래프 파일(GPU 약 15시간). `data/runs` 전체
    # (실행 기록 · 옆 meta · 채점 결과 `score_test/` · 서브그래프 파일 `subgraph/`, 모두 git 밖)와 동결 해시(AMENDMENTS 18 · 21 · 23)가
    # 든 장부. 디렉터리 단위라 백업 3의 `data/runs/gold/t2c_gold_v1-r1.json` 한 파일이 겹친다.
    "4": ["data/runs", "eval/AMENDMENTS.md"],
    # 질의 정규화 캐시(켬으로 결정, 2주차 D4): test 사전 채움 결과가 든다. 캐시 키에 모델 · 프롬프트 · 코드 해시가 있어 이 사본이
    # 밤 `cache_only` 실행의 입력 그대로다. test 채움 직후 · D5 retrieval · answer 채움 직후에 `--tag`로 따로 만든다.
    "norm": ["data/cache/normalize"],
    # 어댑터 B 학습 데이터(3주차 D1, AMENDMENTS 24): 시점마다 `--tag`로 만든다 — `trial`(교사 시험 직후) · `paraphrase`(전체 바꿔
    # 쓰기 직후) · `template`(템플릿 경로 전환 시). 교사(DeepSeek) 출력은 다시 만들 수 없고, `data/ft`는 git 밖이라(처분 위반 문구가
    # 든 판정 시트 · 원문 포함) 이 백업이 유일한 사본이다. 장부(AMENDMENTS 24 해시)를 같은 시점 사본으로 함께 둔다.
    # 작은 시험 · 렌더 비교 결과(models/ft/smoke_b, git 밖)는 24가 해시하는 근거인데 다시 돌려도 같은 값이 나오지 않아(스텝 시간 등) 함께 둔다.
    "ft": ["data/ft", "eval/AMENDMENTS.md", "models/ft/smoke_b/smoke_report.json", "models/ft/smoke_b/render_compare.json"],
    # PLAN 백업 표 5(3주차 주말, 양자화 test 뒤): LoRA 어댑터(safetensors · GGUF) · 양자화본 · 판정 · 양자화 표 결과(학습 4 ~ 8시간).
    # 어댑터 B (a)의 lora 폴더 · LoRA GGUF · train_report, 렌더 재확인(recheck_a), 베이스 Q8 · Q5 · Q3 · imatrix Q4와 병합 Q4 GGUF
    # (AMENDMENTS 11 · 26 해시), imatrix 보정 텍스트 · imatrix(data/imatrix), 백업 4 뒤 새로 생긴 실행 기록(data/runs/quant ·
    # t2c_4b_lora, 나머지 data/runs는 백업 4와 같음을 대조함)과 장부. fp16 GGUF · 병합 bf16 safetensors는 넣지 않는다
    # (HF 원본 + 같은 빌드 · merge_lora.py로 다시 만듦, week2-notes 8B gguf 백업 결정과 같은 이유). 기준 Q4는 세트 3에 있다.
    "5": ["models/ft/adapter_b_a/lora", "models/ft/adapter_b_a/lora-f16.gguf", "models/ft/adapter_b_a/train_report.json",
          "models/ft/recheck_a", "models/qwen3-4b/qwen3-4b-Q8_0.gguf", "models/qwen3-4b/qwen3-4b-Q5_K_M.gguf",
          "models/qwen3-4b/qwen3-4b-Q3_K_M.gguf", "models/qwen3-4b/qwen3-4b-imatrix-Q4_K_M.gguf",
          "models/ft/adapter_b_a/merged-Q4_K_M.gguf", "models/ft/adapter_b_a/merged/merge_report.json", "data/imatrix",
          "data/runs/quant", "data/runs/t2c_4b_lora", "eval/AMENDMENTS.md"],
    # PLAN 백업 표 6(12-15, 핵심 성과 3 동결 뒤 · 전체 그래프 재적재 전): 최종 로컬 실행 · 문항별 서브그래프 · API 답변(배치 폴더
    # `*.batch/` 포함: 비용의 근거인 캐시 쓰기 토큰이 state.json에만 있음) · 채점 결과 2개(AMENDMENTS 28 ~ 30), 지우기 직전 평가용
    # 그래프 dump(w4d3)와 장부. 정규화 캐시(Q5)는 `norm` 세트를 같은 태그로 따로 만든다.
    "6": ["data/runs/answer_q5_final", "data/runs/answer_api_final", "data/runs/subgraph/answer_q5_final",
          "data/runs/score_test/answers_main_final.json", "data/runs/score_test/answers_colloquial_final.json",
          "data/neo4j/backups/w4d3", "eval/AMENDMENTS.md"],
    # 데모 질문 기록(4주차 [DQ] · [G7]) · 답변 실패 진단. 재적재 전 값은 평가용 그래프를 복원해야 다시 잴 수 있다. `--tag`로 시점마다 만든다.
    "demo": ["data/runs/demo", "data/runs/diag_answer"],
}


def manifest_path(set_name: str, tag: str | None = None) -> Path:
    return OUT / (f"backup{set_name}_{tag}.sha256" if tag else f"backup{set_name}.sha256")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def files_of(root: Path, targets: list[str]) -> list[str]:
    """대상(파일 · 폴더) 아래 모든 파일의 저장소 기준 경로, 정렬. 없는 대상은 오류."""
    out = []
    for t in targets:
        p = root / t
        if not p.exists():
            raise SystemExit(f"대상 없음: {t}")
        out += [t] if p.is_file() else [q.relative_to(root).as_posix() for q in p.rglob("*") if q.is_file()]
    return sorted(set(out))


def make(root: Path, targets: list[str]) -> tuple[str, int]:
    """목록 본문과 총 바이트."""
    rel = files_of(root, targets)
    lines = [f"{sha256(root / r)}  {r}" for r in rel]
    return "\n".join(lines) + "\n", sum((root / r).stat().st_size for r in rel)


def parse(text: str) -> dict[str, str]:
    return {line[66:]: line[:64] for line in text.splitlines() if line.strip()}


def verify(expected: dict[str, str], dest: Path) -> dict[str, int]:
    r = {"같음": 0, "다름": 0, "없음": 0}
    for rel, h in expected.items():
        p = dest / rel
        r["없음" if not p.is_file() else ("같음" if sha256(p) == h else "다름")] += 1
    return r


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["make", "verify"])
    ap.add_argument("set", choices=sorted(SETS))
    ap.add_argument("dest", nargs="?", help="verify: 백업을 복사한 폴더(저장소 기준 경로가 그대로 있는 곳)")
    ap.add_argument("--tag", help="목록 파일 이름 꼬리(예: ood · review). make · verify에 같은 값")
    args = ap.parse_args()
    if args.tag and not args.tag.replace("-", "").replace("_", "").isalnum():
        raise SystemExit("--tag는 글자 · 숫자 · - · _만")
    mpath = manifest_path(args.set, args.tag)
    if args.cmd == "make":
        if args.tag and mpath.exists():
            raise SystemExit(f"{mpath.name}가 이미 있다(그 시점 목록을 덮어쓰지 않는다, 새 태그를 쓴다)")
        text, size = make(ROOT, SETS[args.set])
        OUT.mkdir(parents=True, exist_ok=True)
        mpath.write_text(text, encoding="utf-8", newline="\n")
        n = len(parse(text))
        print(f"# 백업 {args.set}: 파일 {n:,}, {size / 2**20:.1f} MiB")
        for t in SETS[args.set]:
            print(f"  {t}")
        print(f"## 목록 {mpath.relative_to(ROOT).as_posix()}, sha256 {sha256(mpath)}")
        return
    if not args.dest:
        raise SystemExit("verify에는 백업 폴더 경로가 필요하다")
    if not mpath.exists():
        raise SystemExit(f"{mpath.name}가 없다")
    r = verify(parse(mpath.read_text(encoding="utf-8")), Path(args.dest))
    print(f"# 백업 {args.set} 대조({args.dest}): " + ", ".join(f"{k} {v:,}" for k, v in r.items()))
    print(f"## 결과: {'통과' if not r['다름'] and not r['없음'] else '실패'}")
    if r["다름"] or r["없음"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
