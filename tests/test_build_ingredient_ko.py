import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_ingredient_ko as B  # noqa: E402
import colloquial as C  # noqa: E402
from mfds.collect.common import MANIFEST_COLUMNS, Collector, FetchError  # noqa: E402
from mfds.ingredients import normalize  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
PAIR, AGE, PREG = B.OPS
KEY = "SECRET%2BKEY%3D%3D"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@pytest.fixture
def snap(tmp_path):
    """DUR 고시 본문 하나와 manifest만 든 스냅숏."""
    s = tmp_path / "snap"
    body = s / "admrul" / "body" / "43553.xml"
    body.parent.mkdir(parents=True)
    shutil.copy(FIX / "admrul_dur.xml", body)
    row = ("admrul", "43553", "admrul/body/43553.xml", "https://x", sha(body.read_bytes()), "1",
           "2026-11-04T16:00:00+00:00", "")  # KST로는 11-05
    (s / "manifest.tsv").write_text("\t".join(MANIFEST_COLUMNS) + "\n" + "\t".join(row) + "\n", encoding="utf-8")
    return s


def page(items, total, wrap=False):
    body = {"numOfRows": B.PAGE, "pageNo": 1, "totalCount": total, "items": [{"item": x} for x in items]}  # 실제 모양
    data = {"header": {"resultCode": "00", "resultMsg": "NORMAL SERVICE."}, "body": body}
    return json.dumps({"response": data} if wrap else data, ensure_ascii=False).encode("utf-8")


def pair_item(en, ko, men="Ketoconazole", mko="케토코나졸"):
    return {"INGR_ENG_NAME": en, "INGR_KOR_NAME": ko, "MIXTURE_INGR_ENG_NAME": men, "MIXTURE_INGR_KOR_NAME": mko}


def one_item(en, ko, seq):
    return {"DUR_SEQ": seq, "INGR_ENG_NAME": en, "INGR_NAME": ko}


def write_raw(raw: Path, pages: dict[str, list[bytes]], finalize=True):
    lines = ["\t".join(MANIFEST_COLUMNS)]
    for op, contents in pages.items():
        for n, content in enumerate(contents, 1):
            rel = B.page_rel(op, n)
            p = raw / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content)
            lines.append("\t".join((B.SOURCE, f"{op} p{n}", rel, "u?serviceKey=***", sha(content), str(len(content)),
                                    "2026-11-29T01:00:00+00:00", "")))
    (raw / "manifest.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if finalize:
        (raw / "manifest.sha256").write_text(f"{sha((raw / 'manifest.tsv').read_bytes())}  manifest.tsv\n")


def standard_raw(raw: Path, **kw):
    write_raw(raw, {
        PAIR: [page([pair_item("Itraconazole", "이트라코나졸"),
                     pair_item("Rifampin", "리팜핀"),  # 별칭 → rifampicin
                     pair_item("emtricitabine+tenofovir", "엠트리시타빈+테노포비르"),  # 복합제, 개수 같음
                     pair_item("lopinavir + ritonavir", "칼레트라")], 4)],  # 복합제, 개수 다름
        AGE: [page([one_item("Eslicarbazepine", "에슬리카르바제핀", "1"),  # 염 제거형 → eslicarbazepine acetate
                    one_item("Notaningredientium", "없는성분", "2")], 2)],
        PREG: [page([one_item("Simvastatin", "심바스타틴", "3")], 1, wrap=True)],
    }, **kw)


def ko_of(path: Path) -> dict[str, set[str]]:
    ko, _ = C.read_dict(path)
    return ko


# ---- 공공 모드 -------------------------------------------------------------------------

def test_public_matching(snap, tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "ko.tsv"
    standard_raw(raw)
    r = B.build(snap, out, raw)
    ko = ko_of(out)
    assert r["mode"] == "public"
    assert {"이트라코나졸"} <= ko["ing:itraconazole"]
    assert "케토코나졸" in ko["ing:ketoconazole"]
    assert "리팜핀" in ko["ing:rifampicin"]
    assert "에슬리카르바제핀" in ko["ing:eslicarbazepine acetate"]
    assert "심바스타틴" in ko["ing:simvastatin"]  # response로 싸인 응답도 읽음
    assert "엠트리시타빈+테노포비르" in ko["ing:emtricitabine + tenofovir"]
    assert "엠트리시타빈" in ko["ing:emtricitabine"] and "테노포비르" in ko["ing:tenofovir"]
    assert "칼레트라" in ko["ing:lopinavir + ritonavir"]
    assert "칼레트라" not in ko.get("ing:lopinavir", set())
    st = r["stats"]
    assert st["쌍 매칭 alias"] == 1 and st["쌍 매칭 base"] == 1
    assert st["복합제 한글 개수 다름(구성 성분 버림)"] == 1
    assert st["구성 성분 매칭 exact"] == 2
    assert st["매칭 못 한 영문명"] == 1
    assert st["원자료 행"] == 7
    assert st["겹침: 한 한글명이 2개 이상 uid"] == 0


def test_overlap_counts_korean_rows_only(snap, tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "ko.tsv"
    write_raw(raw, {PAIR: [page([pair_item("Itraconazole", "아졸", "Ketoconazole", "아졸"),
                                 pair_item("Itraconazole", "이트라코나졸")], 2)],
                    AGE: [page([], 0)], PREG: [page([], 0)]})
    st = B.build(snap, out, raw)["stats"]
    assert st["겹침: 한 한글명이 2개 이상 uid"] == 1  # 아졸 → 두 uid
    assert st["겹침: 한 uid에 한글명 2개 이상"] == 2  # itraconazole(아졸 · 이트라코나졸) · ketoconazole(아졸 · 케토코나졸)
    assert st["한글명 붙은 uid"] == 2
    assert st["한글명 없는 uid"] == st["스냅숏 Ingredient uid"] - 2


def test_ambiguous_alias_or_base_is_dropped():
    nodes = {"ing:x acetate": {"name": "x acetate", "aliases": [], "base": "x"},
             "ing:x sulfate": {"name": "x sulfate", "aliases": [], "base": "x"},
             "ing:a": {"name": "a", "aliases": ["z"]}, "ing:b": {"name": "b", "aliases": ["z"]}}
    idx = B.Index(nodes)
    assert idx.match(normalize("X")) == (None, "ambiguous")
    assert idx.match(normalize("z")) == (None, "ambiguous")
    assert idx.match(normalize("x acetate")) == ("ing:x acetate", "exact")
    rows, st = B.korean_rows(nodes, [("X", "엑스")])
    assert not rows and st["쌍 매칭 ambiguous"] == 1 and st["매칭 못 한 영문명"] == 1


def test_format_header_sort_and_determinism(snap, tmp_path):
    raw = tmp_path / "raw"
    standard_raw(raw)
    a, b = tmp_path / "a.tsv", tmp_path / "b.tsv"
    B.build(snap, a, raw)
    B.build(snap, b, raw)
    assert a.read_bytes() == b.read_bytes()
    text = a.read_text(encoding="utf-8")
    assert "\r" not in text
    lines = text.splitlines()
    meta = [x for x in lines if x.startswith("#")]
    assert meta[0] == "# mode: public"
    assert "# fetched: 2026-11-29" in meta  # manifest fetched_at(KST)에서
    assert f"# raw_sha256: {sha((raw / 'manifest.tsv').read_bytes())}" in meta
    body = [x for x in lines if not x.startswith("#")]
    assert body[0] == "uid\tko_name\tsource_en"
    rows = [tuple(x.split("\t")) for x in body[1:]]
    assert all(len(r) == 3 for r in rows)
    assert rows == sorted(set(rows))
    assert ("ing:itraconazole", "이트라코나졸", "Itraconazole") in rows
    assert ("ing:itraconazole", "itraconazole", "itraconazole") in rows  # 영문 행도 같이


def test_incomplete_raw_stops(snap, tmp_path):
    raw = tmp_path / "raw"
    standard_raw(raw, finalize=False)
    with pytest.raises(FetchError, match="manifest.sha256"):
        B.build(snap, tmp_path / "o.tsv", raw)
    standard_raw(raw)
    with (raw / "manifest.tsv").open("a", encoding="utf-8") as f:  # 확정 뒤 행이 덧붙음
        f.write("durirdnt\tx\tdurirdnt/x.json\tu\t0\t0\t2026-11-29T01:00:00+00:00\t\n")
    with pytest.raises(FetchError, match="확정 해시"):
        B.build(snap, tmp_path / "o.tsv", raw)
    standard_raw(raw)
    (raw / B.page_rel(AGE, 1)).write_bytes(page([], 2))
    with pytest.raises(FetchError, match="해시 불일치"):
        B.build(snap, tmp_path / "o.tsv", raw)


def test_short_of_totalcount_stops(snap, tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw, {PAIR: [page([pair_item("Itraconazole", "이트라코나졸")], 150)],  # 2쪽이어야 함
                    AGE: [page([], 0)], PREG: [page([], 0)]})
    with pytest.raises(FetchError, match="totalCount 150"):
        B.build(snap, tmp_path / "o.tsv", raw)
    write_raw(raw, {PAIR: [page([], 0)], AGE: [page([], 0)]})  # 한 조회가 없음
    with pytest.raises(FetchError, match="원자료 없음"):
        B.build(snap, tmp_path / "o.tsv", raw)


# ---- 대체 모드 -------------------------------------------------------------------------

def test_fallback(snap, tmp_path):
    out = tmp_path / "ko.tsv"
    r = B.build(snap, out, None)
    lines = out.read_text(encoding="utf-8").splitlines()
    body_sha = sha((snap / "admrul" / "body" / "43553.xml").read_bytes())
    assert r["mode"] == "fallback" and lines[0] == "# mode: fallback"
    assert f"# raw_sha256: {body_sha}" in lines
    assert "# fetched: 2026-11-05" in lines  # 스냅숏 manifest의 그 파일 행(KST)
    assert any(x.startswith("# source: ") and "43553.xml" in x for x in lines)
    ko = ko_of(out)
    assert ko["ing:rifampicin"] == {"rifampicin", "rifampin"}
    assert ko["ing:emtricitabine + tenofovir"] == {"emtricitabine + tenofovir"}
    assert len(ko) == r["stats"]["스냅숏 Ingredient uid"]
    assert r["stats"]["한글 행(uid, 한글명)"] == 0
    assert r["hashes"][B.rel(out)] == sha(out.read_bytes())


# ---- dev 보충(PREREG 219) --------------------------------------------------------------

def write_dev(path: Path, rows: list[tuple[str, ...]]) -> Path:
    lines = ["# 주석", "\t".join(B.DEV_HEADER)] + ["\t".join(r) for r in rows]
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))  # LF(윈도 텍스트 모드 CRLF 변환을 피함)
    return path


def test_dev_names_added_with_hash(snap, tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "ko.tsv"
    standard_raw(raw)
    base = B.build(snap, tmp_path / "base.tsv", raw)
    dev = write_dev(tmp_path / "dev.tsv", [("ing:itraconazole", "이트라코나솔", "variant:이트라코나졸", "dev:x:000"),
                                           ("ing:itraconazole", "이트라코나졸", "no_ko", "dev:x:001")])
    r = B.build(snap, out, raw, dev)
    ko = ko_of(out)
    assert {"이트라코나솔", "이트라코나졸"} <= ko["ing:itraconazole"]
    assert r["stats"]["dev 보충 행"] == 2 and r["stats"]["dev 보충 중 이미 있던 (uid, 한글명)"] == 1
    assert r["stats"]["한글 행(uid, 한글명)"] == base["stats"]["한글 행(uid, 한글명)"]  # 공공 통계는 그대로
    lines = out.read_text(encoding="utf-8").splitlines()
    assert f"# dev_names_sha256: {sha(dev.read_bytes())}" in lines
    assert "ing:itraconazole\t이트라코나솔\tdev" in lines
    assert r["hashes"][B.rel(dev)] == sha(dev.read_bytes())
    assert (tmp_path / "base.tsv").read_bytes() != out.read_bytes()


def test_dev_names_crlf_checkout_gives_same_dict(snap, tmp_path):
    """보충 파일이 CRLF로 체크아웃돼도 사전 바이트 · dev_names_sha256이 같고, 어느 칸에도 \\r이 남지 않는다."""
    raw = tmp_path / "raw"
    standard_raw(raw)
    rows = [("ing:itraconazole", "이트라코나솔", "variant:이트라코나졸", "dev:x:000,dev:x:001")]
    dev = write_dev(tmp_path / "dev.tsv", rows)  # 같은 경로(경로가 사전 머리 주석에 들어감)
    lf_bytes = dev.read_bytes()
    a, b = tmp_path / "a.tsv", tmp_path / "b.tsv"
    ra = B.build(snap, a, raw, dev)
    dev.write_bytes(lf_bytes.replace(b"\n", b"\r\n"))  # CRLF로 체크아웃된 것처럼
    assert b"\r\n" in dev.read_bytes()
    rb = B.build(snap, b, raw, dev)
    assert a.read_bytes() == b.read_bytes()
    assert ra["hashes"][B.rel(dev)] == rb["hashes"][B.rel(dev)] == sha(lf_bytes)
    crlf = dev
    got = B.dev_rows(crlf, B.snapshot_nodes(snap).nodes)
    assert got == {("ing:itraconazole", "이트라코나솔", B.DEV_SOURCE)}
    cols = B.read_dev(crlf)
    assert cols == [list(rows[0])]  # 마지막 칸 seen_in까지 \r 없이
    assert all("\r" not in c for r in cols for c in r) and all("\r" not in c for r in got for c in r)


@pytest.mark.parametrize("row,msg", [
    (("ing:nothing", "없음", "no_ko", "dev:x:000"), "없는 uid"),
    (("ing:itraconazole", "itra", "no_ko", "dev:x:000"), "한글이 없다"),
    (("ing:itraconazole", "이트라", "", "dev:x:000"), "빈 칸"),
])
def test_dev_names_bad_rows_stop(snap, tmp_path, row, msg):
    raw = tmp_path / "raw"
    standard_raw(raw)
    with pytest.raises(SystemExit, match=msg):
        B.build(snap, tmp_path / "o.tsv", raw, write_dev(tmp_path / "dev.tsv", [row]))
    dup = write_dev(tmp_path / "dup.tsv", [("ing:itraconazole", "이트라", "no_ko", "a"),
                                           ("ing:itraconazole", "이트라", "no_ko", "b")])
    with pytest.raises(SystemExit, match="두 번"):
        B.build(snap, tmp_path / "o.tsv", raw, dup)


@pytest.mark.skipif(not (B.SNAPSHOT / "admrul").exists(), reason="스냅숏 없음(git 제외)")
def test_repo_dev_names_valid():
    """저장소 보충 파일: 머리줄 · uid가 실제 스냅숏 노드에 있는지."""
    path = ROOT / "data" / "aliases" / "ingredient_ko_dev.tsv"
    rows = B.dev_rows(path, C.ingredient_nodes())
    assert len(rows) == 10


# ---- 응답 검사 · 받기 ------------------------------------------------------------------

def test_check_response_shapes():
    assert B.check_response(page([], 0))["totalCount"] == 0
    assert B.check_response(page([], 0, wrap=True))["totalCount"] == 0
    err = {"OpenAPI_ServiceResponse": {"cmmMsgHeader": {"errMsg": "SERVICE_KEY_IS_NOT_REGISTERED_ERROR",
                                                        "returnAuthMsg": "등록되지 않은 서비스키",
                                                        "returnReasonCode": "30"}}}
    with pytest.raises(FetchError, match="SERVICE_KEY_IS_NOT_REGISTERED_ERROR 30"):
        B.check_response(json.dumps(err).encode())
    xml = ("<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>SERVICE ERROR</errMsg>"
           "<returnAuthMsg>LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR</returnAuthMsg>"
           "<returnReasonCode>22</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>").encode()
    with pytest.raises(FetchError, match="22 LIMITED"):
        B.check_response(xml)
    with pytest.raises(FetchError, match="오류 응답: 03"):
        B.check_response(json.dumps({"header": {"resultCode": "03", "resultMsg": "NODATA"}}).encode())
    assert B.items_of({"items": {"item": {"a": 1}}}) == [{"a": 1}]
    assert B.items_of({"items": [{"a": 1}]}) == [{"a": 1}]
    assert B.items_of({"items": [{"item": {"a": 1}}, {"item": {"a": 2}}]}) == [{"a": 1}, {"a": 2}]  # 실제 응답 모양
    assert B.items_of({"items": ""}) == []


class Resp:
    def __init__(self, content, status=200):
        self.content, self.status_code = content, status


class FakeSession:
    def __init__(self, pages: dict[str, list[bytes]], probe: bytes | None = None, status=200):
        self.pages, self.probe, self.status, self.urls = pages, probe, status, []

    def get(self, url, timeout=None):
        self.urls.append(url)
        op = url.split("/")[-1].split("?")[0]
        if "numOfRows=1&" in url:
            return Resp(self.probe or page([], 1), self.status)
        n = int(url.split("pageNo=")[1].split("&")[0])
        return Resp(self.pages[op][n - 1])


def collector(path, session):
    return Collector(path, min_interval=0, session=session, sleep=lambda s: None)


def test_fetch_ok_and_key_not_saved(snap, tmp_path):
    many = [one_item(f"x{i}", f"엑스{i}", str(i)) for i in range(150)]
    pages = {PAIR: [page([pair_item("Itraconazole", "이트라코나졸")], 1)],
             AGE: [page(many[:100], 150), page(many[100:], 150)], PREG: [page([], 0)]}
    raw = tmp_path / "raw"
    totals = B.fetch(collector(raw, FakeSession(pages)), KEY)
    assert totals == {PAIR: 1, AGE: 150, PREG: 0}
    manifest = (raw / "manifest.tsv").read_text(encoding="utf-8")
    assert KEY not in manifest and "serviceKey=***" in manifest
    assert (raw / "manifest.sha256").read_text().split()[0] == sha((raw / "manifest.tsv").read_bytes())
    assert B.load_public(raw).totals == totals  # 받은 그대로 build가 읽힘
    assert not any(KEY in p.read_text(encoding="utf-8") for p in raw.rglob("*") if p.is_file())


def test_fetch_short_or_unregistered(tmp_path):
    pages = {PAIR: [page([pair_item("Itraconazole", "이트라코나졸")], 2)], AGE: [], PREG: []}
    with pytest.raises(FetchError, match="totalCount 2인데 1건"):
        B.fetch(collector(tmp_path / "a", FakeSession(pages)), KEY)
    assert not (tmp_path / "a" / "manifest.sha256").exists()
    err = json.dumps({"OpenAPI_ServiceResponse": {"cmmMsgHeader": {
        "errMsg": "SERVICE_KEY_IS_NOT_REGISTERED_ERROR", "returnReasonCode": "30"}}}).encode()
    s = FakeSession({}, probe=err, status=403)
    with pytest.raises(FetchError, match="SERVICE_KEY_IS_NOT_REGISTERED_ERROR"):
        B.fetch(collector(tmp_path / "b", s), KEY)
    assert len(s.urls) == 1  # 승인 확인 1회에서 멈춤
