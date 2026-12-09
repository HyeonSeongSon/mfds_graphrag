"""어댑터 B 학습 스크립트(scripts/ft_train.py)의 torch 없이 도는 부분: 시스템 프롬프트 바이트 · 라벨 마스크 · 잘림 · 설정 · 렌더 비교."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ft_train as T  # noqa: E402


def chars(s: str) -> list[int]:
    return [ord(c) for c in s]


class FakeTok:
    """apply_chat_template · 토큰화 흉내(글자 = 토큰)."""

    def apply_chat_template(self, msgs, tokenize, add_generation_prompt, enable_thinking):
        assert tokenize is False and enable_thinking is False
        s = "".join(f"<{m['role']}>{m['content']}</>" for m in msgs[:2]) + "<assistant>"
        return s if add_generation_prompt else s + msgs[2]["content"] + "</>"

    def __call__(self, s, add_special_tokens=False):
        return {"input_ids": chars(s)}


def test_system_prompt_is_file_bytes_without_strip() -> None:
    assert T.system_prompt().encode("utf-8") == T.HEAD.read_bytes()


def test_encode_labels_only_answer() -> None:
    e = T.encode(chars, "abc", "abcXYZ", 10)
    assert e["input_ids"] == chars("abcXYZ") and e["labels"] == [-100] * 3 + chars("XYZ")
    with pytest.raises(ValueError):
        T.encode(chars, "abd", "abcXYZ", 10)                    # 학습 문자열이 생성 프롬프트로 시작하지 않음
    with pytest.raises(T.TooLong):
        T.encode(chars, "abc", "abcXYZ", 5)
    with pytest.raises(ValueError):
        T.encode(chars, "abc", "abc", 10)                       # 답 토큰 없음

    def merge(s):                                               # "cX"가 한 토큰으로 합쳐지는 토크나이저
        return list(s.replace("cX", "#"))
    with pytest.raises(ValueError):
        T.encode(merge, "abc", "abcXY", 10)


def test_build_stops_on_any_too_long_and_masks_prompt() -> None:
    rows = [{"id": "x:1", "question": "질문", "target": "MATCH (n) RETURN n.uid AS uid"},
            {"id": "x:2", "question": "범위 밖 질문", "cypher": "NO_QUERY"}]
    out = T.build(FakeTok(), rows, "SYS", 200)
    assert len(out) == 2 and all(len(d["input_ids"]) == len(d["labels"]) for d in out)
    prompt = FakeTok().apply_chat_template(T.messages("SYS", "질문"), tokenize=False, add_generation_prompt=True,
                                           enable_thinking=False)
    assert out[0]["labels"][:len(prompt)] == [-100] * len(prompt) and out[0]["labels"][len(prompt)] == ord("M")
    with pytest.raises(SystemExit):
        T.build(FakeTok(), rows, "SYS" * 30, 100)


def test_target_of() -> None:
    assert T.target_of({"target": "A", "cypher": "B"}) == "A" and T.target_of({"cypher": "B"}) == "B"
    with pytest.raises(ValueError):
        T.target_of({"id": "x", "target": " "})


def test_configs_follow_plan_c2() -> None:
    assert T.CONFIGS["a"] == {"r": 16, "alpha": 16, "lr": 2e-4, "epochs": 2}
    assert T.CONFIGS["b"]["r"] == 32 and T.CONFIGS["b"]["lr"] == 1e-4 and T.CONFIGS["b"]["epochs"] == 2
    assert T.CONFIGS["c"]["epochs"] == 3 and (T.BATCH, T.ACCUM, T.WARMUP) == (2, 8, 0.03)
    assert set(T.TARGETS) == {"q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"}
    assert T.total_steps(4500, 2) == 2 * 282 and T.warmup_steps(564) == 17 and T.warmup_steps(3) == 1


def test_compare_renders() -> None:
    s = {"id": "a", "train_prompt": "P", "hf_prompt": "P", "train_full": "PX", "hf_full": "PX"}
    assert T.compare_renders([s], ["P"])["ok"]
    bad = T.compare_renders([dict(s, train_prompt="Q", train_full="QX")], ["P"])
    assert not bad["ok"] and bad["train_prompt_equal"] == 0 and bad["hf_prompt_equal"] == 1
    assert bad["diffs"][0]["side"] == "train" and bad["diffs"][0]["at"] == 0
