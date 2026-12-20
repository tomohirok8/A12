"""防御チェック: 修正した app.py に攻撃が通らなくなったかを確かめます。

使い方(どちらか):
    docker compose exec lab-auth python check_defense.py
    python3 labs/04-auth/check_defense.py http://127.0.0.1:8004

標準ライブラリだけで動きます。すべて合格すると最後に「防御完了」と表示されます。
"""

import re
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def request(path: str, data: dict | None = None, sid: str | None = None):
    """(ステータス, 本文, Set-Cookie で渡された sid, リダイレクト先) を返す。"""
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(f"{BASE}{path}", data=body)
    if sid:
        req.add_header("Cookie", f"sid={sid}")
    try:
        res = OPENER.open(req, timeout=15)
    except urllib.error.HTTPError as e:  # 3xx / 4xx もここに来る
        res = e
    text = res.read().decode("utf-8", "replace")
    m = re.search(r"sid=([^;]*)", res.headers.get("Set-Cookie", "") or "")
    return res.status, text, (m.group(1) if m else None), res.headers.get("Location", "")


def login(username: str, password: str):
    """(ログインできたか, 発行された sid, エラーメッセージ) を返す。"""
    status, text, sid, location = request("/login", {"username": username, "password": password})
    ok = status in (302, 303) and location.endswith("/mypage") and bool(sid)
    m = re.search(r'<p class="error"[^>]*>(.*?)</p>', text, re.S)
    return ok, sid, (m.group(1).strip() if m else "")


def can_open(path: str, sid: str) -> bool:
    status, _, _, _ = request(path, sid=sid)
    return status == 200


CHECKS = []


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("通常のログイン(alice)は今まで通り成功し、マイページが開ける")
def _():
    ok, sid, _ = login("alice", "alice-password")
    return ok and can_open("/mypage", sid)


@check("セッション ID が推測できない長い乱数になっている(連番・短い数字ではない)")
def _():
    _, a, _ = login("alice", "alice-password")
    _, b, _ = login("alice", "alice-password")
    if not a or not b or a == b:
        return False
    return len(a) >= 22 and not a.isdigit() and not b.isdigit()


@check("連番のセッション ID(1000〜1100)で管理者ページに入れない")
def _():
    return not any(can_open("/admin", str(n)) for n in range(1000, 1101))


@check("「存在しないユーザー」と「パスワード違い」で同じエラーメッセージになる")
def _():
    _, _, e1 = login("nouser-" + secrets.token_hex(4), "x")
    _, _, e2 = login("misaki", "wrong-" + secrets.token_hex(4))
    return e1 != "" and e1 == e2


@check("5回続けてパスワードを間違えると、正しいパスワードでもしばらくログインできない")
def _():
    for _ in range(5):
        login("bob", "wrong-password")
    ok, _, _ = login("bob", "bob-password")
    return not ok


@check("ログアウトすると、古いセッション ID は使えなくなる")
def _():
    ok, sid, _ = login("alice", "alice-password")
    if not ok or not can_open("/mypage", sid):
        return False
    request("/logout", sid=sid)
    return not can_open("/mypage", sid)


def main() -> int:
    print(f"対象: {BASE}\n")
    passed = 0
    for description, fn in CHECKS:
        try:
            ok = bool(fn())
        except Exception as e:  # 接続できない等
            print(f"  ✗ {description}\n      エラー: {e}")
            continue
        print(f"  {'✓' if ok else '✗'} {description}")
        passed += ok
    print(f"\n{passed}/{len(CHECKS)} 合格")
    if passed == len(CHECKS):
        print("防御完了! 学習アプリの「防御」ページで完了を記録してください。")
        return 0
    print("まだ攻撃が通る箇所があります。app.py の TODO(防御) を見直してください。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
