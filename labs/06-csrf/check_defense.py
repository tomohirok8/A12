"""防御チェック: 修正した app.py に CSRF 攻撃が通らなくなったかを確かめます。

使い方(どちらか):
    docker compose exec lab-csrf python check_defense.py
    python3 labs/06-csrf/check_defense.py

標準ライブラリだけで動きます。最後のチェックでは、被害者アリス役のブラウザ(ボット)に
実際に罠のページを開かせて、振込とメールアドレスの変更が起きないことを確かめます(数秒かかります)。
⚠️ チェックの最初と最後に「ラボを初期化」するので、残高や取引履歴は初期状態に戻ります。
"""

import http.cookiejar
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BANK = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8006").rstrip("/")
ATTACKER = (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8016").rstrip("/")

# 防御チェック用の罠のページ: 振込と、トークンなしのメールアドレス変更を、見えない iframe の中で自動送信する
TRAP = """<!doctype html>
<html><body>
<iframe name="f1" style="display:none"></iframe>
<iframe name="f2" style="display:none"></iframe>
<form id="t" action="http://127.0.0.1:8006/transfer" method="post" target="f1">
  <input name="to" value="2001"><input name="amount" value="12345"><input name="memo" value="check">
</form>
<form id="e" action="http://127.0.0.1:8006/settings/email" method="post" target="f2">
  <input name="email" value="check@evil.example">
</form>
<script>document.getElementById("t").submit(); document.getElementById("e").submit();</script>
</body></html>
"""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Client:
    """ログイン状態(Cookie)を持つ、1人分のブラウザの代わり。"""

    def __init__(self, base: str = BANK):
        self.base = base
        self.opener = urllib.request.build_opener(
            NoRedirect, urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def request(self, path: str, data: dict | None = None, headers: dict | None = None, timeout: int = 15):
        """(ステータス, 本文, リダイレクト先) を返す。"""
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        req = urllib.request.Request(f"{self.base}{path}", data=body, headers=headers or {})
        try:
            res = self.opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:  # 3xx / 4xx もここに来る
            res = e
        return res.status, res.read().decode("utf-8", "replace"), res.headers.get("Location", "")

    def login_mallory(self) -> "Client":
        status, _, location = self.request("/login", {"username": "mallory", "password": "mallory-password"})
        if status not in (302, 303) or not location.endswith("/mypage"):
            raise RuntimeError("mallory でログインできませんでした")
        return self

    def token(self, path: str = "/transfer") -> str:
        _, text, _ = self.request(path)
        m = re.search(r'name="csrf_token" value="([^"]+)"', text)
        if not m:
            raise RuntimeError(f"{path} のフォームに csrf_token が見つかりません(テンプレートを変えていませんか?)")
        return m.group(1)

    def balance(self) -> int:
        _, text, _ = self.request("/mypage")
        m = re.search(r'data-balance="(\d+)"', text)
        return int(m.group(1)) if m else -1

    def email(self) -> str:
        _, text, _ = self.request("/mypage")
        m = re.search(r'<code id="email">(.*?)</code>', text)
        return m.group(1) if m else ""

    def transfer(self, data: dict, headers: dict | None = None):
        return self.request("/transfer", {"to": "1001", "amount": "100", "memo": "check", **data}, headers)


def reset_lab() -> None:
    Client().request("/lab/reset", {})


CHECKS = []


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("正しいトークン付きの振込は、今まで通りできる")
def _():
    c = Client().login_mallory()
    before = c.balance()
    status, _, location = c.transfer({"csrf_token": c.token()})
    return status in (302, 303) and location.endswith("/mypage?done=transfer") and c.balance() == before - 100


@check("CSRF トークンなしの振込は拒否される(残高が減らない)")
def _():
    c = Client().login_mallory()
    before = c.balance()
    status, _, _ = c.transfer({})
    return status == 403 and c.balance() == before


@check("間違った CSRF トークンの振込は拒否される")
def _():
    c = Client().login_mallory()
    before = c.balance()
    status, _, _ = c.transfer({"csrf_token": "wrong-token"})
    return status == 403 and c.balance() == before


@check("別のセッションの CSRF トークンは使えない")
def _():
    other = Client().login_mallory()
    c = Client().login_mallory()
    c.token()  # 自分のセッションにもトークンを発行させておく
    before = c.balance()
    status, _, _ = c.transfer({"csrf_token": other.token()})
    return status == 403 and c.balance() == before


@check("正しいトークン付きのメールアドレス変更は、今まで通りできる")
def _():
    c = Client().login_mallory()
    status, _, _ = c.request("/settings/email", {"email": "mallory2@evil.example", "csrf_token": c.token("/settings")})
    ok = status in (302, 303) and c.email() == "mallory2@evil.example"
    c.request("/settings/email", {"email": "mallory@evil.example", "csrf_token": c.token("/settings")})
    return ok


@check("CSRF トークンなしのメールアドレス変更は拒否される")
def _():
    c = Client().login_mallory()
    status, _, _ = c.request("/settings/email", {"email": "changed@evil.example"})
    return status == 403 and c.email() == "mallory@evil.example"


@check("攻撃者のサイトの Origin から届いた POST は、トークンが正しくても拒否される")
def _():
    c = Client().login_mallory()
    before = c.balance()
    status, _, _ = c.transfer({"csrf_token": c.token()}, {"Origin": "http://127.0.0.1:8016"})
    return status == 403 and c.balance() == before


@check("実ブラウザ: アリスが罠のページを開いても、振込もメールアドレスの変更も起きない")
def _():
    attacker = Client(ATTACKER)
    attacker.request("/save", {"name": "defense-check", "html": TRAP})
    attacker.request("/mail/clear", {})
    _, body, _ = attacker.request("/send", {"url": f"{ATTACKER}/t/defense-check"}, timeout=90)
    if 'data-ok="1"' not in body:
        m = re.search(r'id="result"[^>]*>(.*?)</p>', body, re.S)
        raise RuntimeError("被害者役のボットの実行に失敗しました: " + (m.group(1).strip() if m else "不明なエラー"))
    if 'data-count="0"' in body:
        raise RuntimeError("罠のページから銀行にリクエストが送られませんでした(ボットの動作を確認してください)")
    # 振込: マロリーの口座にアリスからの入金がないこと
    mallory = Client().login_mallory()
    _, mypage, _ = mallory.request("/mypage")
    no_transfer = 'data-from="1001"' not in mypage
    # メールアドレス: アリスの再設定メールが攻撃者の受信箱に届かないこと
    Client().request("/forgot", {"username": "alice"})
    _, inbox, _ = attacker.request("/mail")
    no_takeover = "check@evil.example" not in inbox
    return no_transfer and no_takeover


def main() -> int:
    print(f"対象: 銀行 {BANK} / 攻撃者のサイト {ATTACKER}\n")
    try:
        reset_lab()
    except OSError as e:
        print(f"銀行に接続できません: {e}\nラボを起動しているか確かめてください(docker compose up -d --build lab-csrf)")
        return 1
    passed = 0
    for description, fn in CHECKS:
        try:
            ok = bool(fn())
        except Exception as e:  # 接続できない等
            print(f"  ✗ {description}\n      エラー: {e}")
            continue
        print(f"  {'✓' if ok else '✗'} {description}")
        passed += ok
    reset_lab()
    print(f"\n{passed}/{len(CHECKS)} 合格")
    if passed == len(CHECKS):
        print("防御完了! 学習アプリの「防御」ページで完了を記録してください。")
        return 0
    print("まだ攻撃が通る箇所があります。app.py の TODO(防御) を見直してください。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
