"""OS コマンドインジェクション演習ラボの「中継役」(リバースプロキシ)

ラボのアプリ(lab-cmdi)では、攻撃に成功すると任意のコマンドが実行できてしまいます。
そこでアプリは、外(インターネットやあなたのパソコンの LAN)と通信できない
Docker の内部ネットワーク(cmdi-internal)だけに置いています。

この中継役だけが内部ネットワークとあなたのブラウザの両方につながり、
http://127.0.0.1:8008 に来たリクエストを、そのままアプリに受け渡します。
コマンドは実行しません(このファイルはわざと脆弱にはしていません)。
"""

import http.client
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM_HOST = os.environ.get("UPSTREAM_HOST", "lab-cmdi")
UPSTREAM_PORT = int(os.environ.get("UPSTREAM_PORT", "8008"))
LISTEN_PORT = int(os.environ.get("LISTEN_PORT", "8008"))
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

    def _forward(self):
        if self.path == "/gateway-healthz":
            return self._reply(200, b"ok")
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self._reply(413, "送信データが大きすぎます。".encode())
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_BY_HOP}
        conn = http.client.HTTPConnection(UPSTREAM_HOST, UPSTREAM_PORT, timeout=60)
        try:
            conn.request(self.command, self.path, body=body, headers=headers)
            res = conn.getresponse()
            data = res.read()
        except OSError:
            return self._reply(502, "ラボのアプリに接続できません。起動中なら数秒待ってから再読み込みしてください。".encode())
        finally:
            conn.close()
        self.send_response(res.status, res.reason)
        for k, v in res.getheaders():
            if k.lower() not in HOP_BY_HOP and k.lower() != "content-length":
                self.send_header(k, v)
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

    do_GET = do_POST = do_HEAD = _forward

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print(f"中継役: 0.0.0.0:{LISTEN_PORT} → {UPSTREAM_HOST}:{UPSTREAM_PORT}")
    ThreadingHTTPServer(("0.0.0.0", LISTEN_PORT), Proxy).serve_forever()
