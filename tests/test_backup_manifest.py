"""scripts/backup_manifest.py: 목록 생성(폴더 · 파일 대상), sha256sum 형식, 대조(같음 · 다름 · 없음)."""

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backup_manifest as M  # noqa: E402


def _tree(root: Path) -> None:
    (root / "a" / "b").mkdir(parents=True)
    (root / "a" / "b" / "x.txt").write_bytes(b"x")
    (root / "a" / "y.txt").write_bytes(b"yy")
    (root / "z.json").write_bytes(b"{}")


def test_make_lists_folder_and_file_targets(tmp_path: Path) -> None:
    _tree(tmp_path)
    text, size = M.make(tmp_path, ["a", "z.json"])
    got = M.parse(text)
    assert sorted(got) == ["a/b/x.txt", "a/y.txt", "z.json"] and size == 5
    assert got["a/y.txt"] == M.sha256(tmp_path / "a" / "y.txt")
    assert text.splitlines()[0][64:66] == "  "  # sha256sum 형식


def test_missing_target_fails(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        M.files_of(tmp_path, ["nope"])


def test_verify_counts_same_changed_missing(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    _tree(src)
    exp = M.parse(M.make(src, ["a", "z.json"])[0])
    shutil.copytree(src, dst)
    assert M.verify(exp, dst) == {"같음": 3, "다름": 0, "없음": 0}
    (dst / "a" / "y.txt").write_bytes(b"changed")
    (dst / "z.json").unlink()
    assert M.verify(exp, dst) == {"같음": 1, "다름": 1, "없음": 1}


def _main(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["backup_manifest.py", *argv])
    M.main()


def test_colloquial_set_and_tags(monkeypatch, tmp_path: Path, capsys) -> None:
    src, out = tmp_path / "repo", tmp_path / "repo" / "data" / "backups"
    (src / "eval" / "evalset" / "v1" / "colloquial").mkdir(parents=True)
    (src / "eval" / "evalset" / "v1" / "colloquial" / "review.csv").write_bytes(b"r")
    (src / "eval" / "evalset" / "v1" / "colloquial" / "test_abc.jsonl").write_bytes(b"t")
    for n in ("colloquial_judgments.csv", "colloquial_errors.csv"):
        (src / "eval" / n).write_bytes(b"j")
    monkeypatch.setattr(M, "ROOT", src)
    monkeypatch.setattr(M, "OUT", out)
    assert M.manifest_path("1") == out / "backup1.sha256"  # 태그 없으면 지금 이름 그대로
    _main(monkeypatch, "make", "colloquial", "--tag", "ood")
    got = M.parse((out / "backupcolloquial_ood.sha256").read_text(encoding="utf-8"))
    assert sorted(got) == ["eval/colloquial_errors.csv", "eval/colloquial_judgments.csv",
                           "eval/evalset/v1/colloquial/review.csv", "eval/evalset/v1/colloquial/test_abc.jsonl"]
    with pytest.raises(SystemExit):  # 같은 태그 목록은 덮어쓰지 않음
        _main(monkeypatch, "make", "colloquial", "--tag", "ood")
    (src / "eval" / "evalset" / "v1" / "colloquial" / "review.csv").write_bytes(b"changed")
    _main(monkeypatch, "make", "colloquial", "--tag", "review")
    dst = tmp_path / "dst"
    shutil.copytree(src / "eval", dst / "eval")
    _main(monkeypatch, "verify", "colloquial", str(dst), "--tag", "review")  # 새 목록과는 같음
    with pytest.raises(SystemExit):  # ood 목록과는 review.csv가 다름
        _main(monkeypatch, "verify", "colloquial", str(dst), "--tag", "ood")
    with pytest.raises(SystemExit):  # 없는 태그
        _main(monkeypatch, "verify", "colloquial", str(dst), "--tag", "none")
    with pytest.raises(SystemExit):
        _main(monkeypatch, "make", "colloquial", "--tag", "../x")


def test_set3_and_norm_are_defined_and_missing_targets_stop(monkeypatch, tmp_path: Path) -> None:
    assert {"3", "norm"} <= set(M.SETS)
    assert "data/neo4j/backups/d4freeze" in M.SETS["3"] and "models/qwen3-4b/qwen3-4b-Q4_K_M.gguf" in M.SETS["3"]
    assert M.SETS["norm"] == ["data/cache/normalize"]
    with pytest.raises(SystemExit):                    # 대상이 하나라도 없으면 멈춘다(건너뛰지 않음)
        M.files_of(tmp_path, M.SETS["3"])


def test_norm_set_lists_cache_files_with_tag(monkeypatch, tmp_path: Path, capsys) -> None:
    src, out = tmp_path / "repo", tmp_path / "repo" / "data" / "backups"
    (src / "data" / "cache" / "normalize").mkdir(parents=True)
    (src / "data" / "cache" / "normalize" / "abc.json").write_bytes(b"{}")
    monkeypatch.setattr(M, "ROOT", src)
    monkeypatch.setattr(M, "OUT", out)
    _main(monkeypatch, "make", "norm", "--tag", "1203")
    assert (out / "backupnorm_1203.sha256").is_file()
    with pytest.raises(SystemExit):                    # 같은 태그 두 번째는 덮어쓰지 않고 멈춤
        _main(monkeypatch, "make", "norm", "--tag", "1203")


def test_ft_set_lists_data_ft_and_ledger_with_tag(monkeypatch, tmp_path: Path) -> None:
    assert M.SETS["ft"] == ["data/ft", "eval/AMENDMENTS.md", "models/ft/smoke_b/smoke_report.json",
                            "models/ft/smoke_b/render_compare.json"]
    src, out = tmp_path / "repo", tmp_path / "repo" / "data" / "backups"
    (src / "data" / "ft").mkdir(parents=True)
    (src / "data" / "ft" / "base_paraphrase.jsonl").write_bytes(b"{}\n")
    (src / "data" / "ft" / "trial_attempts.jsonl").write_bytes(b"{}\n")
    (src / "eval").mkdir()
    (src / "eval" / "AMENDMENTS.md").write_bytes(b"ledger")
    (src / "models" / "ft" / "smoke_b").mkdir(parents=True)
    for n in ("smoke_report.json", "render_compare.json"):
        (src / "models" / "ft" / "smoke_b" / n).write_bytes(b"{}")
    monkeypatch.setattr(M, "ROOT", src)
    monkeypatch.setattr(M, "OUT", out)
    _main(monkeypatch, "make", "ft", "--tag", "trial")
    got = M.parse((out / "backupft_trial.sha256").read_text(encoding="utf-8"))
    assert sorted(got) == ["data/ft/base_paraphrase.jsonl", "data/ft/trial_attempts.jsonl", "eval/AMENDMENTS.md",
                           "models/ft/smoke_b/render_compare.json", "models/ft/smoke_b/smoke_report.json"]
    with pytest.raises(SystemExit):                    # 같은 태그는 덮어쓰지 않음
        _main(monkeypatch, "make", "ft", "--tag", "trial")
    dst = tmp_path / "dst"
    shutil.copytree(src / "data" / "ft", dst / "data" / "ft")
    shutil.copytree(src / "eval", dst / "eval")
    shutil.copytree(src / "models", dst / "models")
    _main(monkeypatch, "verify", "ft", str(dst), "--tag", "trial")


def test_set5_lists_adapter_quants_and_new_runs(tmp_path: Path) -> None:
    s5 = M.SETS["5"]
    assert {"models/ft/adapter_b_a/lora", "models/ft/adapter_b_a/lora-f16.gguf", "models/qwen3-4b/qwen3-4b-Q8_0.gguf",
            "models/qwen3-4b/qwen3-4b-imatrix-Q4_K_M.gguf", "data/runs/quant", "data/imatrix"} <= set(s5)
    assert not any(x.endswith("f16.gguf") and "lora" not in x for x in s5)   # fp16 GGUF는 넣지 않음
    assert "models/qwen3-4b/qwen3-4b-Q4_K_M.gguf" not in s5                    # 기준 Q4는 세트 3
    with pytest.raises(SystemExit):
        M.files_of(tmp_path, s5)


def test_set6_lists_final_runs_batches_and_dump(tmp_path: Path) -> None:
    s6 = M.SETS["6"]
    assert {"data/runs/answer_q5_final", "data/runs/subgraph/answer_q5_final", "data/neo4j/backups/w4d3",
            "data/runs/score_test/answers_main_final.json", "data/runs/score_test/answers_colloquial_final.json"} <= set(s6)
    with pytest.raises(SystemExit):
        M.files_of(tmp_path, s6)
    state = tmp_path / "data/runs/answer_api_final/test.jsonl.batch/state.json"   # 배치 폴더까지 목록에 든다
    state.parent.mkdir(parents=True)
    state.write_text("{}", encoding="utf-8")
    assert M.SETS["demo"] == ["data/runs/demo", "data/runs/diag_answer"]
    assert M.files_of(tmp_path, ["data/runs/answer_api_final"]) == ["data/runs/answer_api_final/test.jsonl.batch/state.json"]
