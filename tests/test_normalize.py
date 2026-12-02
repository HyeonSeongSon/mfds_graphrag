"""mfds/pipeline/normalize.py: 사전 힌트 · 캐시 키 · 폴백 정책 · cache_only. 서버는 가짜(requests.post monkeypatch)로 대신한다."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mfds.pipeline import normalize as N  # noqa: E402

DICT = (
    "# mode: public\n# source: test\n"
    "uid\tko_name\tsource_en\n"
    "ing:warfarin\t와파린\tWarfarin\n"
    "ing:(micronized)progesterone\t프로게스테론\tProgesterone\n"     # source_en과 uid가 다른 행
    "ing:amiloride\t아밀로라이드\tdev\n"                              # source_en이 엉뚱한 값인 행
    "ing:ibuprofen\t이부프로펜\tIbuprofen\n"
    "ing:xyz\tabc\tonly-latin\n"                                       # 한글이 없는 이름은 건너뜀
)


class FakeResp:
    def __init__(self, content="공문서체 질문입니까?", finish="stop", status=200):
        self.status_code = status
        self._d = {"choices": [{"message": {"content": content}, "finish_reason": finish}]}

    def json(self):
        return self._d


@pytest.fixture
def env(tmp_path, monkeypatch):
    """캐시 · 사전 · 프롬프트를 임시 경로로, 서버는 가짜로. calls에 post 본문이 쌓인다."""
    (tmp_path / "dict.tsv").write_text(DICT, encoding="utf-8")
    (tmp_path / "p.md").write_text("시스템 프롬프트", encoding="utf-8")
    monkeypatch.setattr(N, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(N, "DICT_TSV", tmp_path / "dict.tsv")
    st = {"calls": [], "resp": FakeResp()}

    def post(url, json=None, timeout=None):
        st["calls"].append({"url": url, "body": json})
        r = st["resp"]
        if isinstance(r, Exception):
            raise r
        return r

    import requests
    monkeypatch.setattr(requests, "post", post)
    cfg = {"query_normalizer": True, "normalizer_server": "http://x:1", "normalizer_model": "m" * 64,
           "normalizer_temperature": 0, "normalizer_max_tokens": 256, "normalizer_prompt": str(tmp_path / "p.md")}
    st["cfg"] = cfg
    st["tmp"] = tmp_path
    return st


ITEM = {"id": "c1", "orig_id": "dev:t2:1"}


def test_real_dictionary_names_never_carry_the_uid_prefix() -> None:
    p = ROOT / "data" / "aliases" / "ingredient_ko.tsv"
    if not p.exists():
        pytest.skip("성분 한글명 사전 없음")
    ko, sha = N.load_dict(str(p))
    assert len(ko) > 1000 and len(sha) == 64 and all(not v.startswith("ing:") for v in ko.values())


def test_load_dict_maps_hangul_names_to_graph_name(env) -> None:
    ko, sha = N.load_dict()
    assert ko["프로게스테론"] == "(micronized)progesterone"   # source_en(Progesterone)이 아니라 uid에서 뗀 이름
    assert ko["아밀로라이드"] == "amiloride"                  # source_en이 'dev'여도 영향 없음
    assert "abc" not in ko and len(sha) == 64


def test_hints_longest_first_no_overlap_and_text_order() -> None:
    ko = {"와파린": "warfarin", "와파": "short", "이부프로펜": "ibuprofen"}
    assert N.hints("이부프로펜이랑 와파린 같이 먹어도 돼요?", ko) == [("이부프로펜", "ibuprofen"), ("와파린", "warfarin")]
    assert N.hints("성분 이야기 아님", ko) == []
    assert N.hints("와파린 와파린 두 번", ko) == [("와파린", "warfarin")]    # 같은 이름은 한 번만 안내


def test_user_message_with_and_without_hint() -> None:
    assert N.user_message("질문입니다", []) == "질문: 질문입니다"
    m = N.user_message("질문입니다", [("와파린", "warfarin")])
    assert "- 와파린 → warfarin" in m and m.endswith("질문: 질문입니다")


def test_non_colloquial_item_passes_through_without_server(env) -> None:
    assert N.apply(env["cfg"], {"id": "x"}, "원문") == "원문"
    assert env["calls"] == []


def test_apply_generates_then_hits_cache(env) -> None:
    env["resp"] = FakeResp("  와파린(warfarin)과 이부프로펜(ibuprofen)은 병용금기입니까?  ")
    t = "와파린이랑 이부프로펜 같이 먹어도 돼요?"
    assert N.apply(env["cfg"], ITEM, t) == "와파린(warfarin)과 이부프로펜(ibuprofen)은 병용금기입니까?"
    assert N.apply(env["cfg"], ITEM, t) == "와파린(warfarin)과 이부프로펜(ibuprofen)은 병용금기입니까?"
    assert len(env["calls"]) == 1
    body = env["calls"][0]["body"]
    assert body["temperature"] == 0 and body["max_tokens"] == 256 and body["chat_template_kwargs"] == {"enable_thinking": False}
    assert body["messages"][0] == {"role": "system", "content": "시스템 프롬프트"}
    assert "- 와파린 → warfarin" in body["messages"][1]["content"] and "- 이부프로펜 → ibuprofen" in body["messages"][1]["content"]
    ent = N.cache_entry(env["cfg"], t)
    assert ent["fallback"] is None and ent["hints"] == [["와파린", "warfarin"], ["이부프로펜", "ibuprofen"]]


def test_cache_key_changes_with_each_component(env, monkeypatch) -> None:
    cfg, t = env["cfg"], "질문"
    base = N.cache_key(cfg, t)
    assert N.cache_key(dict(cfg), t) == base
    assert N.cache_key({**cfg, "normalizer_model": "n" * 64}, t) != base
    assert N.cache_key({**cfg, "normalizer_temperature": 0.2}, t) != base
    assert N.cache_key({**cfg, "normalizer_max_tokens": 512}, t) != base
    assert N.cache_key({**cfg, "normalizer_server": "http://other:2"}, t) == base       # 서버 주소는 키에 안 들어감
    assert N.cache_key({**cfg, "normalizer_cache_only": True}, t) == base               # cache_only도
    assert N.cache_key(cfg, "다른 질문") != base
    env["tmp"].joinpath("p.md").write_text("바뀐 프롬프트", encoding="utf-8")
    assert N.cache_key(cfg, t) != base
    env["tmp"].joinpath("p.md").write_text("시스템 프롬프트", encoding="utf-8")
    assert N.cache_key(cfg, t) == base
    env["tmp"].joinpath("dict.tsv").write_text(DICT + "ing:foo\t푸\tFoo\n", encoding="utf-8")   # 사전 해시
    N._load_dict.cache_clear()
    assert N.cache_key(cfg, t) != base
    N._load_dict.cache_clear()
    env["tmp"].joinpath("dict.tsv").write_text(DICT, encoding="utf-8")
    N._load_dict.cache_clear()
    assert N.cache_key(cfg, t) == base
    monkeypatch.setattr(N, "code_sha256", lambda: "0" * 64)                                # normalize.py 자신의 해시
    assert N.cache_key(cfg, t) != base


def test_code_hash_ignores_line_endings() -> None:
    assert N._lf_sha256(b"a\r\nb\r\n") == N._lf_sha256(b"a\nb\n")
    assert len(N.code_sha256()) == 64


def test_cache_only_miss_raises_infra_cachemiss_without_server(env) -> None:
    cfg = {**env["cfg"], "normalizer_cache_only": True}
    with pytest.raises(N.CacheMiss) as e:
        N.apply(cfg, ITEM, "질문")
    assert e.value.infra is True and isinstance(e.value, N.NormalizeError)
    assert env["calls"] == []
    # 미리 채워 두면 같은 설정이 서버 없이 적중
    N.apply({**cfg, "normalizer_cache_only": False}, ITEM, "질문")
    assert N.apply(cfg, ITEM, "질문") == "공문서체 질문입니까?" and len(env["calls"]) == 1


@pytest.mark.parametrize("content,finish,why", [
    ("", "stop", "empty"),
    ("   \n ", "stop", "empty"),
    ("부분 응답", "length", "truncated"),
    ("가" * 300, "stop", "too_long"),
    ("한 줄\n둘째 줄\n셋째 줄\n넷째 줄", "stop", "too_many_lines"),
    ("<think>생각</think>질문입니까?", "stop", "think_leak"),
])
def test_format_failure_falls_back_to_original_and_is_cached(env, content, finish, why) -> None:
    env["resp"] = FakeResp(content, finish)
    t = "원문 질문이에요"
    assert N.apply(env["cfg"], ITEM, t) == t
    assert N.cache_entry(env["cfg"], t)["fallback"] == why
    assert N.apply(env["cfg"], ITEM, t) == t and len(env["calls"]) == 1      # 폴백도 캐시 → 8B · 재실행이 같은 입력


def test_identical_output_is_not_a_fallback(env) -> None:
    t = "법령 제10조의 위임 사항은 무엇입니까?"
    env["resp"] = FakeResp(t)
    assert N.apply(env["cfg"], ITEM, t) == t
    assert N.cache_entry(env["cfg"], t)["fallback"] is None                  # 입력을 그대로 돌려준 정상 결과


def test_label_and_quotes_are_stripped(env) -> None:
    env["resp"] = FakeResp('정규화한 질문: "약사법 제44조가 위임한 사항은 무엇입니까?"')
    assert N.apply(env["cfg"], ITEM, "약사법 제44조 위임한 게 뭐예요") == "약사법 제44조가 위임한 사항은 무엇입니까?"


def test_http_error_is_infra_and_not_cached(env) -> None:
    env["resp"] = FakeResp(status=500)
    with pytest.raises(N.NormalizeError) as e:
        N.apply(env["cfg"], ITEM, "질문")
    assert e.value.infra is True and N.cache_entry(env["cfg"], "질문") is None


def test_connection_error_propagates_as_requests_exception(env) -> None:
    import requests
    env["resp"] = requests.ConnectionError("down")
    with pytest.raises(requests.ConnectionError):
        N.apply(env["cfg"], ITEM, "질문")
    assert N.cache_entry(env["cfg"], "질문") is None


def test_missing_config_key_is_a_bug_not_infra(env) -> None:
    cfg = {k: v for k, v in env["cfg"].items() if k != "normalizer_max_tokens"}
    with pytest.raises(KeyError):
        N.apply(cfg, ITEM, "질문")


def test_run_py_hook_converts_cachemiss_to_exec_error(env) -> None:
    sys.path.insert(0, str(ROOT / "eval"))
    import run as R
    assert R._is_infra(N.CacheMiss("x")) and R._is_infra(N.NormalizeError("x"))
