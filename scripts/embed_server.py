"""질의 임베딩 서버(PLAN B2, 2주차 D3). `mfds-train` 환경(torch · transformers)에서 돌린다. 표준 라이브러리 HTTP.

    conda run -n mfds-train python scripts/embed_server.py [--port 8083] [--device cpu]

- CPU fp32가 기본이다(GPU를 llama-server에 남김). 모델 · 리비전 · 가중치 해시는 `scripts/embed_index.py` 상수를 쓰고 가중치
  해시가 다르면 멈춘다. 색인과 같은 방식(마지막 층 CLS · L2 정규화 · fp32 · max_length 8192)이다.
- 접두어는 클라이언트가 붙인다(`mfds/pipeline/embed_client.py`가 색인 메타의 `query_prefix`를 붙임). 서버는 받은 텍스트 그대로 임베딩한다.
- `POST /embed` `{"texts": [...]}` → `{"vectors": [[...1024...], ...], "revision": "..."}`, `GET /health`.
"""

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import embed_index as E  # noqa: E402


def load(device: str):
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, AutoTokenizer

    path = Path(snapshot_download(E.MODEL, revision=E.REVISION, local_files_only=True))
    if E.sha_file(path / "model.safetensors") != E.WEIGHTS_SHA256:
        raise SystemExit("모델 가중치 해시가 고정값과 다름")
    tok = AutoTokenizer.from_pretrained(path)
    model = AutoModel.from_pretrained(path, dtype=torch.float32, attn_implementation="sdpa").to(device).eval()

    def embed(texts: list[str]) -> list[list[float]]:
        with torch.inference_mode():
            enc = tok(texts, padding=True, truncation=True, max_length=E.MAX_LENGTH, return_tensors="pt").to(device)
            cls = model(**enc).last_hidden_state[:, 0]
            return torch.nn.functional.normalize(cls, dim=-1).float().cpu().numpy().tolist()
    return embed


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8083)
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    embed = load(a.device)

    class H(BaseHTTPRequestHandler):
        def _send(self, code: int, obj: dict) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            self._send(200, {"status": "ok", "revision": E.REVISION}) if self.path == "/health" else self._send(404, {})

        def do_POST(self):  # noqa: N802
            if self.path != "/embed":
                return self._send(404, {})
            try:
                texts = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))["texts"]
                self._send(200, {"vectors": embed(texts), "revision": E.REVISION})
            except Exception as e:  # noqa: BLE001
                self._send(500, {"error": type(e).__name__})

        def log_message(self, *args):  # 질문 내용을 로그에 남기지 않는다
            pass

    print(f"# 임베딩 서버 {E.MODEL} {E.REVISION[:12]} {a.device} 포트 {a.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()


if __name__ == "__main__":
    main()
