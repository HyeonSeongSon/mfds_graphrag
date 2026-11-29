"""성분 한글명 사전 고정(PREREG 4-2-1 "성분 한글명 사전 고정") → `data/aliases/ingredient_ko.tsv`.

원자료: 공공데이터포털 `식품의약품안전처_의약품안전사용서비스(DUR)성분정보`(`DURIrdntInfoService03`)의
병용금기 · 특정연령대금기 · 임부금기 3종 조회(고시 별표 1~3과 짝, `mfds/collect/dur.py`). 키는 `.env`의 `DATA_GO_KR_KEY`.

    python scripts/build_ingredient_ko.py fetch [--snapshot data/raw/YYYYMMDD]
    python scripts/build_ingredient_ko.py build --dur-raw data/raw/YYYYMMDD     # 공공 모드
    python scripts/build_ingredient_ko.py build --fallback                     # 대체 모드(PREREG 220)

- `fetch`: 쪽마다 받아 조회마다 모은 수가 `totalCount`와 같은지 본다. 통과하면 그때의 `manifest.tsv` sha256을
  `manifest.sha256`(sha256sum 형식 한 줄)에 써서 원자료 해시로 확정한다. 이어받기로 manifest에 행이 덧붙어도 이 값이 기준이다.
- `build`: 네트워크 없이 원자료 → 사전. 같은 입력이면 같은 바이트(시계를 읽지 않음, `# fetched:`는 manifest의 fetched_at).
  - 성분 uid: 스냅숏 DUR 고시 본문을 `mfds/load/parse_dur.py`로 읽은 `ing:` 노드 전부(복합제 구성 성분 포함).
  - 두 모드 공통: 노드마다 영문 `name`과 `aliases`를 한 줄씩(`source_en` = 그 이름).
  - 공공 모드: 원자료의 (영문명, 한글명) 쌍을 `mfds.ingredients.normalize`로 정규화해 ① uid가 노드에 있으면 붙이고,
    ② 없으면 이름 · 별칭이 노드의 이름 · `aliases`와 같은 노드, 그것도 없으면 염 제거형(`base`, 없으면 이름)이 같은 노드가
    **하나뿐**일 때 붙인다(여럿이면 버리고 셈). 복합제 `A + B`는 복합제 uid에 한글명 전체를 붙이고(① 만), 한글명을 `+`로 나눈
    개수가 같으면 순서대로 구성 성분에 ① · ② 규칙으로 붙인다. 개수가 다르면 구성 성분 행은 버리고 센다.
    원자료가 완전하지 않으면(확정 해시 · 파일 해시 · `totalCount` 중 하나라도 어긋남) 멈춘다. 일부만 받은 자료로 만들지 않는다.
  - 대체 모드: 영문 이름 · `aliases` 행만. 원자료 = `parse_dur.find_body`가 고른 DUR 고시 본문 XML 한 파일.
  - `--dev-names data/aliases/ingredient_ko_dev.tsv`(선택, PREREG 219): 구어체 dev 문장에서 본 이름을 사전 고정 전에 더한다.
    머리줄 `uid\\tko_name\\treason\\tseen_in`, `#` 주석. 행은 `source_en` = `dev`로 붙는다. uid가 스냅숏 노드에 없거나
    한글이 없거나 같은 (uid, 이름)이 두 번이면 멈춘다. 파일 경로 · sha256(LF 정규화, `eval/prereg.py`와 같은 규칙)을
    머리 주석과 해시 보고에 남긴다.
- 해시: manifest 확정 검사 · 원자료 · DUR 본문은 바이트 그대로, 스크립트 · dev 보충 파일은 LF 정규화.
- 출력 형식: UTF-8 · LF, `#` 머리 주석(mode · source · snapshot · fetched · raw_sha256), 머리줄 `uid\\tko_name\\tsource_en`,
  (uid, ko_name, source_en) 정렬. 소비자는 `eval/colloquial.py` `read_dict`(`#` 줄을 건너뜀).
- 화면에는 건수와 해시만 찍는다(이름 · 키는 찍지 않음).
"""

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "eval"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from prereg import sha256 as file_sha  # noqa: E402  텍스트 파일은 LF 정규화 해시(AMENDMENTS와 같은 규칙)
from mfds.collect.common import Collector, FetchError, env, snapshot_dir  # noqa: E402
from mfds.collect.drugdisp import service_key  # noqa: E402
from mfds.ingredients import Ingredient, normalize  # noqa: E402
from mfds.load import parse_dur  # noqa: E402

SOURCE = "durirdnt"
SERVICE = "식품의약품안전처_의약품안전사용서비스(DUR)성분정보"
API = "https://apis.data.go.kr/1471000/DURIrdntInfoService03"
PAGE = 100
# 조회 → (영문 필드, 한글 필드) 목록. 병용금기는 상대 성분 쌍도 있다(공공데이터포털 Swagger, 2026-11-29 확인)
OPS = {
    "getUsjntTabooInfoList02": [("INGR_ENG_NAME", "INGR_KOR_NAME"), ("MIXTURE_INGR_ENG_NAME", "MIXTURE_INGR_KOR_NAME")],
    "getSpcifyAgrdeTabooInfoList02": [("INGR_ENG_NAME", "INGR_NAME")],
    "getPwnmTabooInfoList02": [("INGR_ENG_NAME", "INGR_NAME")],
}
SNAPSHOT = ROOT / "data" / "raw" / "20261105"
OUT = ROOT / "data" / "aliases" / "ingredient_ko.tsv"
HEADER = ("uid", "ko_name", "source_en")
DEV_HEADER = ("uid", "ko_name", "reason", "seen_in")
DEV_SOURCE = "dev"
KST = timezone(timedelta(hours=9))
_HANGUL = re.compile(r"[가-힣]")
_WS = re.compile(r"\s+")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    """바이트 그대로의 sha256. manifest 확정 검사(`manifest.sha256`과 맞춤) · 원자료 페이지 · DUR 본문 XML에 쓴다.
    git이 관리하는 텍스트(스크립트 · dev 보충 파일)는 `file_sha`(LF 정규화)를 쓴다."""
    return sha256_bytes(p.read_bytes())


def rel(p: Path) -> str:
    p = p.resolve()
    return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.as_posix()


def kst_date(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(KST).date().isoformat()


def date_span(dates: list[str]) -> str:
    lo, hi = min(dates), max(dates)
    return lo if lo == hi else f"{lo} ~ {hi}"


# ---- 응답 검사 ------------------------------------------------------------------------

def check_response(content: bytes) -> dict:
    """정상 JSON 응답의 body를 돌려준다. 오류 응답은 원인 코드로 FetchError.

    - 게이트웨이 오류(미승인 키 등)는 HTTP 403과 함께 `OpenAPI_ServiceResponse.cmmMsgHeader`로 온다(JSON · XML 모두)
    - 정상 응답은 최상위 `header`/`body` 또는 `response`로 한 겹 싸인 형태 둘 다 받는다
    """
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, UnicodeDecodeError):
        data = None
    if data is None:
        try:
            root = etree.fromstring(content)
        except etree.XMLSyntaxError:
            raise FetchError("JSON도 XML도 아닌 응답") from None
        if root.tag == "OpenAPI_ServiceResponse":
            raise FetchError("오류 응답: " + " ".join(
                (root.findtext(f".//{t}") or "").strip() for t in ("errMsg", "returnReasonCode", "returnAuthMsg")))
        raise FetchError(f"XML 응답(json 요청): {root.findtext('.//resultCode')} {root.findtext('.//resultMsg')}")
    if not isinstance(data, dict):
        raise FetchError("JSON 객체가 아닌 응답")
    if "OpenAPI_ServiceResponse" in data:
        h = (data["OpenAPI_ServiceResponse"] or {}).get("cmmMsgHeader") or {}
        raise FetchError("오류 응답: " + " ".join(str(h.get(t, "")) for t in ("errMsg", "returnReasonCode", "returnAuthMsg")))
    root = data.get("response", data)
    head = root.get("header") or {}
    if str(head.get("resultCode")) != "00":
        raise FetchError(f"오류 응답: {head.get('resultCode')} {head.get('resultMsg')}")
    if not isinstance(root.get("body"), dict):
        raise FetchError("body 없음")
    return root["body"]


def items_of(body: dict) -> list[dict]:
    items = body.get("items") or []
    if isinstance(items, dict) and "item" in items:
        items = items["item"] or []
    if isinstance(items, dict):
        return [items]
    # 실제 JSON 응답은 `items: [{"item": {...}}, ...]`(2026-11-29 확인, Swagger의 items.item과 다름)
    return [x["item"] if isinstance(x, dict) and set(x) == {"item"} else x for x in items]


# ---- 받기 -----------------------------------------------------------------------------

def page_url(key: str, op: str, n: int) -> str:
    return f"{API}/{op}?serviceKey={key}&pageNo={n}&numOfRows={PAGE}&type=json"


def page_rel(op: str, n: int) -> str:
    return f"{SOURCE}/{op}/p{n:03d}.json"


def probe(c: Collector, key: str) -> int:
    """승인 확인 조회 1회(저장 안 함). 미승인 키는 HTTP 403 + 원인 코드라 `Collector`로는 원인이 안 보여 먼저 따로 본다."""
    r = c.session.get(f"{API}/{next(iter(OPS))}?serviceKey={key}&pageNo=1&numOfRows=1&type=json", timeout=c.timeout)
    c.requests += 1
    c.sleep(c.min_interval)
    return int(check_response(r.content)["totalCount"])


def fetch(c: Collector, key: str) -> dict[str, int]:
    """3종 조회 전량을 받는다. 조회마다 모은 수 = totalCount, DUR_SEQ가 있으면 고유한지 본다. 통과하면 manifest 해시 확정."""
    probe(c, key)
    totals = {}
    for op in OPS:
        total, items, n = None, [], 1
        while total is None or (n - 1) * PAGE < total:
            body = check_response(c.fetch(SOURCE, f"{op} p{n}", page_rel(op, n), page_url(key, op, n),
                                          check=check_response))
            t = int(body["totalCount"])
            if total is not None and t != total:
                raise FetchError(f"{op}: 쪽마다 totalCount가 다르다({total} → {t})")
            total = t
            items += items_of(body)
            n += 1
        if len(items) != total:
            raise FetchError(f"{op}: totalCount {total}인데 {len(items)}건")
        seqs = [str(i["DUR_SEQ"]) for i in items if i.get("DUR_SEQ") not in (None, "")]
        if len(set(seqs)) != len(seqs):
            raise FetchError(f"{op}: DUR_SEQ 중복")
        totals[op] = total
    digest = sha256_file(c.manifest)
    (c.snapshot / "manifest.sha256").write_text(f"{digest}  manifest.tsv\n", encoding="utf-8")
    return totals


# ---- 원자료 읽기 ----------------------------------------------------------------------

def read_manifest(path: Path) -> dict[str, dict]:
    """파일 경로 → 마지막 행(같은 파일 행이 여럿이면 마지막)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    cols = lines[0].split("\t")
    rows = {}
    for line in lines[1:]:
        if line.strip():
            r = dict(zip(cols, line.split("\t")))
            rows[r["file"]] = r
    return rows


@dataclass
class PublicRaw:
    pairs: list[tuple[str, str]]  # (영문명, 한글명), 중복 제거 · 정렬
    totals: dict[str, int]
    rows: int
    manifest_sha256: str
    fetched: str


def load_public(raw_dir: Path) -> PublicRaw:
    """원자료가 완전한지 확인하고 (영문명, 한글명) 쌍을 모은다. 어긋나면 FetchError."""
    manifest = raw_dir / "manifest.tsv"
    fixed = raw_dir / "manifest.sha256"
    if not manifest.exists() or not fixed.exists():
        raise FetchError(f"{rel(raw_dir)}: manifest.tsv 또는 manifest.sha256 없음(fetch가 끝나지 않음)")
    digest = sha256_file(manifest)
    if fixed.read_text(encoding="utf-8").split()[0] != digest:
        raise FetchError("manifest.tsv가 확정 해시(manifest.sha256)와 다르다")
    rows = {f: r for f, r in read_manifest(manifest).items() if r["source"] == SOURCE}
    for f, r in rows.items():
        p = raw_dir / f
        if not p.exists() or sha256_file(p) != r["sha256"]:
            raise FetchError(f"파일 해시 불일치 또는 없음: {f}")
    pairs, totals, n_rows = set(), {}, 0
    for op, fields in OPS.items():
        pages = sorted(f for f in rows if f.startswith(f"{SOURCE}/{op}/"))
        if not pages:
            raise FetchError(f"{op}: 원자료 없음")
        total, items = None, []
        for f in pages:
            body = check_response((raw_dir / f).read_bytes())
            t = int(body["totalCount"])
            if total is not None and t != total:
                raise FetchError(f"{op}: 쪽마다 totalCount가 다르다")
            total = t
            items += items_of(body)
        want = [page_rel(op, n) for n in range(1, max(1, math.ceil(total / PAGE)) + 1)]
        if pages != want or len(items) != total:
            raise FetchError(f"{op}: totalCount {total}인데 쪽 {len(pages)}개 · 항목 {len(items)}건")
        totals[op] = total
        n_rows += len(items)
        for it in items:
            for en_f, ko_f in fields:
                en, ko = clean(it.get(en_f)), clean(it.get(ko_f))
                if en and ko:
                    pairs.add((en, ko))
    fetched = date_span([kst_date(r["fetched_at"]) for r in rows.values()])
    return PublicRaw(sorted(pairs), totals, n_rows, digest, fetched)


def clean(s) -> str:
    return _WS.sub(" ", unicodedata.normalize("NFKC", str(s or ""))).strip()


# ---- 스냅숏 성분 노드 -----------------------------------------------------------------

@dataclass
class Snapshot:
    nodes: dict[str, dict]  # uid → {name, aliases, base, is_combination}
    body: Path
    body_sha256: str
    body_fetched: str


def snapshot_nodes(snapshot: Path) -> Snapshot:
    body = parse_dur.find_body(sorted((snapshot / "admrul" / "body").glob("*.xml")))
    if body is None:
        raise SystemExit(f"{rel(snapshot)}: DUR 고시 본문을 찾지 못했다")
    g = parse_dur.parse(body)
    nodes = {uid: p for uid, (label, p) in g.nodes.items() if label == "Ingredient"}
    rows = read_manifest(snapshot / "manifest.tsv")
    r = rows.get(body.relative_to(snapshot).as_posix())
    fetched = kst_date(r["fetched_at"]) if r else ""
    return Snapshot(nodes, body, sha256_file(body), fetched)


# ---- 매칭 ------------------------------------------------------------------------------

@dataclass
class Index:
    nodes: dict[str, dict]
    by_key: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))  # 이름 · 별칭 → 단일 성분 uid
    by_base: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))  # 염 제거형(없으면 이름) → uid

    def __post_init__(self):
        for uid, p in self.nodes.items():
            if p.get("is_combination"):
                continue
            for k in (p["name"], *p.get("aliases", [])):
                self.by_key[k].add(uid)
            self.by_base[p.get("base") or p["name"]].add(uid)

    def match(self, ing: Ingredient) -> tuple[str | None, str]:
        """(uid, 단계). 단계: exact · alias · base · ambiguous · none."""
        if ing.uid in self.nodes:
            return ing.uid, "exact"
        if ing.components:
            return None, "none"
        cands = set().union(*(self.by_key.get(k, set()) for k in (ing.name, *ing.aliases)))
        if len(cands) == 1:
            return next(iter(cands)), "alias"
        if len(cands) > 1:
            return None, "ambiguous"
        cands = self.by_base.get(ing.base or ing.name, set())
        if len(cands) == 1:
            return next(iter(cands)), "base"
        return (None, "ambiguous") if cands else (None, "none")


def english_rows(nodes: dict[str, dict]) -> set[tuple[str, str, str]]:
    rows = set()
    for uid, p in nodes.items():
        for name in (p["name"], *p.get("aliases", [])):
            rows.add((uid, name, name))
    return rows


def korean_rows(nodes: dict[str, dict], pairs: list[tuple[str, str]]) -> tuple[set[tuple[str, str, str]], Counter]:
    idx = Index(nodes)
    rows: set[tuple[str, str, str]] = set()
    st: Counter = Counter()
    attached: dict[str, bool] = {}
    for en, ko in pairs:
        st["원자료 (영문, 한글) 쌍"] += 1
        ing = normalize(en)
        hit = False
        if ing is None:
            st["정규화 결과 없음(<삭제> 등)"] += 1
            attached.setdefault(en, False)
            continue
        uid, how = idx.match(ing)
        st[f"쌍 매칭 {how}"] += 1
        if uid:
            rows.add((uid, ko, en))
            hit = True
        if ing.components:
            st["복합제 쌍"] += 1
            kos = [clean(k) for k in ko.split("+") if clean(k)]
            if len(kos) != len(ing.components):
                st["복합제 한글 개수 다름(구성 성분 버림)"] += 1
            else:
                for comp, k in zip(ing.components, kos):
                    cu, chow = idx.match(comp)
                    st[f"구성 성분 매칭 {chow}"] += 1
                    if cu:
                        rows.add((cu, k, en))
                        hit = True
        attached[en] = attached.get(en, False) or hit
    st["매칭 못 한 영문명"] = sum(1 for v in attached.values() if not v)
    st["원자료 영문명"] = len(attached)
    return rows, st


def overlap_stats(rows: set[tuple[str, str, str]], nodes: dict[str, dict]) -> Counter:
    """공공 원자료에서 붙인 행 중 한글이 든 것만 센다(영문 이름 · alias 행이 섞이지 않게).
    고시 영문 이름 자체에 한글이 든 노드(`vitamin a(레티놀), β-carotene` 등)는 영문 행이라 세지 않는다."""
    ko_rows = {(u, k) for u, k, _ in rows if _HANGUL.search(k)}
    by_name, by_uid = defaultdict(set), defaultdict(set)
    for u, k in ko_rows:
        by_name[k].add(u)
        by_uid[u].add(k)
    return Counter({
        "한글 행(uid, 한글명)": len(ko_rows),
        "한글명 붙은 uid": len(by_uid),
        "한글명 없는 uid": len(set(nodes) - set(by_uid)),
        "겹침: 한 한글명이 2개 이상 uid": sum(1 for v in by_name.values() if len(v) > 1),
        "겹침: 한 uid에 한글명 2개 이상": sum(1 for v in by_uid.values() if len(v) > 1),
    })


def read_dev(path: Path) -> list[list[str]]:
    """dev 보충 파일의 데이터 행(칸 목록). 줄 끝은 CRLF · LF 모두 받는다(`read_text`가 \\r\\n → \\n)."""
    lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    if not lines or tuple(lines[0].split("\t")) != DEV_HEADER:
        raise SystemExit(f"{rel(path)}: 머리줄이 {DEV_HEADER}가 아니다")
    return [line.split("\t") for line in lines[1:]]


def dev_rows(path: Path, nodes: dict[str, dict]) -> set[tuple[str, str, str]]:
    """dev 보충 파일(PREREG 219) → (uid, 한글명, `dev`) 행. 잘못된 행이 하나라도 있으면 멈춘다."""
    rows: set[tuple[str, str, str]] = set()
    for n, cols in enumerate(read_dev(path), 2):
        if len(cols) != len(DEV_HEADER) or not all(c.strip() for c in cols):
            raise SystemExit(f"{rel(path)} {n}번째 행: 칸 수 · 빈 칸")
        uid, ko = cols[0], cols[1]
        if uid not in nodes:
            raise SystemExit(f"{rel(path)} {n}번째 행: 스냅숏에 없는 uid")
        if not _HANGUL.search(ko):
            raise SystemExit(f"{rel(path)} {n}번째 행: 한글명에 한글이 없다")
        if (uid, ko, DEV_SOURCE) in rows:
            raise SystemExit(f"{rel(path)} {n}번째 행: 같은 (uid, 한글명)이 두 번")
        rows.add((uid, ko, DEV_SOURCE))
    return rows


def render(rows: set[tuple[str, str, str]], meta: list[tuple[str, str]]) -> bytes:
    lines = [f"# {k}: {v}" for k, v in meta]
    lines.append("\t".join(HEADER))
    for r in sorted(rows):
        if any("\t" in x or "\n" in x for x in r):
            raise ValueError("탭 · 줄바꿈이 든 값")
        lines.append("\t".join(r))
    return ("\n".join(lines) + "\n").encode("utf-8")


# ---- 명령 ------------------------------------------------------------------------------

def build(snapshot: Path, out: Path, dur_raw: Path | None, dev_names: Path | None = None) -> dict:
    snap = snapshot_nodes(snapshot)
    rows = english_rows(snap.nodes)
    ko: set[tuple[str, str, str]] = set()
    st: Counter = Counter({"스냅숏 Ingredient uid": len(snap.nodes), "영문 행": len(rows)})
    if dur_raw is None:
        mode, raw_sha, fetched = "fallback", snap.body_sha256, snap.body_fetched
        source = f"{rel(snap.body)} (DUR 고시 본문, {parse_dur.DUR_RULE_NAME}) 영문 이름 · aliases만"
        raw_path = rel(snap.body)
    else:
        raw = load_public(dur_raw)
        ko, kst = korean_rows(snap.nodes, raw.pairs)
        rows |= ko
        st.update(kst)
        st["원자료 행"] = raw.rows
        for op, t in raw.totals.items():
            st[f"totalCount {op}"] = t
        mode, raw_sha, fetched = "public", raw.manifest_sha256, raw.fetched
        source = f"{SERVICE} {API} ({', '.join(OPS)})"
        raw_path = rel(dur_raw / "manifest.tsv")
    st.update(overlap_stats(ko, snap.nodes))  # 공공 원자료 행만 센다(dev 보충은 아래 따로)
    meta = [("mode", mode), ("source", source), ("snapshot", rel(snapshot)), ("fetched", fetched),
            ("raw", raw_path), ("raw_sha256", raw_sha)]
    hashes = {rel(Path(__file__)): file_sha(Path(__file__)), raw_path: raw_sha}
    if dev_names is not None:
        dev = dev_rows(dev_names, snap.nodes)
        known = {(u, k) for u, k, _ in rows}
        st["dev 보충 행"] = len(dev)
        st["dev 보충 중 이미 있던 (uid, 한글명)"] = sum(1 for u, k, _ in dev if (u, k) in known)
        rows |= dev
        dev_sha = file_sha(dev_names)  # LF 정규화: CRLF로 체크아웃돼도 사전 바이트가 같게
        meta += [("dev_names", rel(dev_names)), ("dev_names_sha256", dev_sha)]
        hashes[rel(dev_names)] = dev_sha
    data = render(rows, meta)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    hashes[rel(out)] = sha256_bytes(data)
    return {"mode": mode, "stats": st, "rows": len(rows), "source": source, "fetched": fetched, "hashes": hashes}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--snapshot", type=Path, default=None)
    b = sub.add_parser("build")
    g = b.add_mutually_exclusive_group(required=True)
    g.add_argument("--dur-raw", type=Path)
    g.add_argument("--fallback", action="store_true")
    b.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    b.add_argument("--out", type=Path, default=OUT)
    b.add_argument("--dev-names", type=Path, default=None, help="dev 보충 파일(PREREG 219, 사전 고정 전에만)")
    args = ap.parse_args(argv)
    if args.cmd == "fetch":
        c = Collector(args.snapshot or snapshot_dir())
        totals = fetch(c, service_key(env("DATA_GO_KR_KEY")))
        for op, t in totals.items():
            print(f"{op}: {t:,}건")
        print(f"이번 요청 {c.requests}회 → {rel(c.snapshot)}")
        print(f"manifest.tsv sha256 (확정, manifest.sha256): {sha256_file(c.manifest)}")
        return
    r = build(args.snapshot, args.out, None if args.fallback else args.dur_raw, args.dev_names)
    print(f"모드: {r['mode']}")
    print(f"출처: {r['source']}")
    print(f"받은 날짜: {r['fetched']}")
    for k, v in sorted(r["stats"].items()):
        print(f"  {k}: {v:,}")
    print(f"사전 행: {r['rows']:,}")
    for p, h in r["hashes"].items():
        print(f"sha256 {h}  {p}")


if __name__ == "__main__":
    main()
