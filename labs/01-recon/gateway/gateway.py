"""偵察と情報収集 演習ラボの「中継役」(リバースプロキシ)

偵察の対象(ヤマネコ物産のサイト、lab-recon)は、外(インターネットやあなたのパソコンの LAN)と
通信できない Docker の内部ネットワーク(recon-internal)だけに置いています。
偵察の練習で、うっかり外部のサイトや他人の機械に通信してしまうことがないようにするためです。

この中継役だけが内部ネットワークとあなたのブラウザの両方につながり、
http://127.0.0.1:8001 に来たリクエストを、そのままサイトに受け渡します。
偵察の練習のため、サイトが返した HTTP ヘッダーは書き換えずにそのまま返し、
中継役自身の Server ヘッダーは付けません(このファイルはわざと脆弱にはしていません)。
"""

import http.client
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM_HOST = os.environ.get("UPSTREAM_HOST", "lab-recon")
UPSTREAM_PORT = int(os.environ.get("UPSTREAM_PORT", "8001"))
LISTEN_PORT = int(os.environ.get("LISTEN_PORT", "8001"))
MAX_BODY = 1_000_000
# 中継してはいけない(接続ごとの)ヘッダー
HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
}


class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def send_response(self, code, message=None):
        # 標準の send_response は中継役自身の Server / Date ヘッダーを足すので、ステータス行だけ送ります
        self.send_response_only(code, message)

    def _forward(self):
        if self.path == "/gateway-healthz":
            return self._reply(200, b"ok")
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self._reply(413, "送信データが大きすぎます。".encode())
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_BY_HOP}
        conn = http.client.HTTPConnection(UPSTREAM_HOST, UPSTREAM_PORT, timeout=30)
        try:
            conn.request(self.command, self.path, body=body, headers=headers)
            res = conn.getresponse()
            data = res.read()
        except OSError:
            return self._reply(502, "ラボのサイトに接続できません。起動中なら数秒待ってから再読み込みしてください。".encode())
        finally:
            conn.close()
        self.send_response(res.status, res.reason)
        for k, v in res.getheaders():
            if k.lower() not in HOP_BY_HOP and k.lower() != "content-length":
                self.send_header(k, v)
        if self.command == "HEAD":
            # HEAD には本文がないので、サイトが返した Content-Length をそのまま伝えます
            self.send_header("Content-Length", res.getheader("Content-Length") or "0")
        else:
            self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _reply(self, status: int, data: bytes):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_HEAD = do_OPTIONS = _forward

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print(f"中継役: 0.0.0.0:{LISTEN_PORT} → {UPSTREAM_HOST}:{UPSTREAM_PORT}")
    ThreadingHTTPServer(("0.0.0.0", LISTEN_PORT), Proxy).serve_forever()
