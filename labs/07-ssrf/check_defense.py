"""防御チェック: 修正した app.py に攻撃が通らなくなったかを確かめます。

使い方:
    docker compose exec lab-ssrf python check_defense.py

コンテナの中(内部ネットワークにつながっている場所)で実行してください。
すべて合格すると最後に「防御完了」と表示されます。
"""

import http.server
import re
import socket
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8007").rstrip("/")
CREDS = "http://metadata.internal/latest/meta-data/iam/security-credentials/a12-preview-role"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = urllib.request.build_opener(NoRedirect)


def request(path: str, data: dict | None = None):
    """(ステータス, 本文, リダイレクト先) を返す。"""
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    try:
        res = opener.open(urllib.request.Request(f"{BASE}{path}", data=body), timeout=30)
    except urllib.error.HTTPError as e:  # 3xx / 4xx もここに来る
        res = e
    return res.status, res.read().decode("utf-8", "replace"), res.headers.get("Location", "")


def post(url: str) -> str:
    """URL を投稿し、できたプレビューのカード(HTML)を返す。"""
    status, _, location = request("/", {"url": url, "author": "防御チェック"})
    m = re.search(r"#post-(\d+)$", location)
    if status not in (302, 303) or not m:
        raise RuntimeError(f"投稿できませんでした(ステータス {status})")
    _, text, _ = request("/")
    start = text.index(f'id="post-{m.group(1)}"')
    end = text.find('<div class="card"', start)
    return text[start : end if end != -1 else len(text)]


def not_fetched(url: str) -> bool:
    """プレビューで中身が取得・表示されていなければ True。"""
    card = post(url)
    return "<pre>" not in card and "A12{" not in card


SKIP = "skip"
CHECKS = []


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("インターネット上の普通のページは、今まで通りプレビューできる(https://example.com/)")
def _():
    try:
        urllib.request.urlopen("https://example.com/", timeout=5).read()
    except Exception:
        return SKIP  # この環境からインターネットに出られないときは確かめられない
    return "Example Domain" in post("https://example.com/")


@check("社内 Wiki(wiki.internal:8080)のトップページを取得できない")
def _():
    return not_fetched("http://wiki.internal:8080/")


@check("社内 Wiki の管理者ページ(課題1)を取得できない")
def _():
    return not_fetched("http://wiki.internal:8080/admin")


@check("ボード自身(127.0.0.1 / localhost)にも接続できない")
def _():
    return not_fetched(f"{BASE}/healthz") and not_fetched("http://localhost:8007/healthz")


@check("メタデータサービスに、ホスト名でも IP アドレスでも接続できない")
def _():
    if not not_fetched(CREDS):
        return False
    try:
        ip = socket.gethostbyname("metadata.internal")
    except OSError:
        return SKIP  # コンテナの外で実行したとき
    return not_fetched(f"http://{ip}/latest/meta-data/iam/security-credentials/a12-preview-role")


@check("/go を踏み台にしたリダイレクト経由でも、メタデータサービスに届かない(課題2)")
def _():
    return not_fetched(f"{BASE}/go?url={urllib.parse.quote(CREDS, safe='')}")


@check("確認を通る URL がリダイレクトしてきても、行き先を確かめ直している(fetch を直接テスト)")
def _():
    # このチェックの中だけで、2つの小さなサーバーを立てます。
    #   入口: 「確認を通る」ことにした URL。アクセスされると内部(2つめ)へリダイレクトする
    #   内部: 127.0.0.1 の別のポート。ここにアクセスが届いたら不合格
    hits = []

    class Internal(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"internal secret")

        def log_message(self, *args):
            pass

    internal = http.server.HTTPServer(("127.0.0.1", 0), Internal)
    internal_url = f"http://127.0.0.1:{internal.server_port}/secret"

    class Entrance(Internal):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", internal_url)
            self.end_headers()

    entrance = http.server.HTTPServer(("127.0.0.1", 0), Entrance)
    entrance_url = f"http://127.0.0.1:{entrance.server_port}/start"
    for server in (internal, entrance):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        sys.path.insert(0, "/lab")
        import app as lab  # 修正した app.py を読み込む

        real = lab.is_allowed_url
        # 入口の URL だけは「確認を通った」ことにして、それ以外は本物の確認にかける
        lab.is_allowed_url = lambda url: None if url == entrance_url else real(url)
        try:
            lab.fetch(entrance_url).close()
        except Exception:
            pass  # リダイレクト先を拒否して例外になるのが正しい動き
        finally:
            lab.is_allowed_url = real
        return not hits
    finally:
        for server in (internal, entrance):
            server.shutdown()


@check("/go は、ボードに投稿された URL にしか転送しない(オープンリダイレクトがない)")
def _():
    status, _, _ = request("/go?url=" + urllib.parse.quote("https://evil.example/", safe=""))
    if status in (301, 302, 303, 307, 308):
        return False
    status, _, location = request("/go?url=" + urllib.parse.quote("https://owasp.org/Top10/", safe=""))
    return status in (301, 302, 303, 307, 308) and location == "https://owasp.org/Top10/"


def main() -> int:
    print(f"対象: {BASE}\n")
    passed = 0
    for description, fn in CHECKS:
        try:
            result = fn()
        except Exception as e:  # 接続できない等
            print(f"  ✗ {description}\n      エラー: {e}")
            continue
        if result == SKIP:
            print(f"  - {description}\n      (この環境では確かめられないため、合格扱いにします)")
            passed += 1
            continue
        print(f"  {'✓' if result else '✗'} {description}")
        passed += bool(result)
    print(f"\n{passed}/{len(CHECKS)} 合格")
    if passed == len(CHECKS):
        print("防御完了! 学習アプリの「防御」ページで完了を記録してください。")
        return 0
    print("まだ攻撃が通る箇所があります。app.py の TODO(防御) を見直してください。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
