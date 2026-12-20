"""防御チェック: 修正した app.py に攻撃が通らなくなったかを確かめます。

使い方(どちらか):
    docker compose exec lab-idor python check_defense.py
    python3 labs/05-idor/check_defense.py http://127.0.0.1:8005

標準ライブラリだけで動きます。すべて合格すると最後に「防御完了」と表示されます。
"""

import http.cookiejar
import json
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


class Client:
    """ログイン状態(Cookie)を持つ、1人分のブラウザの代わり。"""

    def __init__(self):
        self.opener = urllib.request.build_opener(
            NoRedirect, urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def request(self, path: str, data: dict | None = None, method: str | None = None):
        """(ステータス, 本文, リダイレクト先) を返す。"""
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        req = urllib.request.Request(f"{BASE}{path}", data=body, method=method)
        try:
            res = self.opener.open(req, timeout=15)
        except urllib.error.HTTPError as e:  # 3xx / 4xx もここに来る
            res = e
        return res.status, res.read().decode("utf-8", "replace"), res.headers.get("Location", "")

    def login(self, username: str, password: str) -> bool:
        status, _, location = self.request("/login", {"username": username, "password": password})
        return status in (302, 303) and location.endswith("/expenses")

    def new_expense(self, title: str) -> int | None:
        """申請を1件作り、その番号を返す。"""
        status, _, location = self.request("/expenses/new", {"title": title, "amount": "1000", "memo": "check"})
        m = re.search(r"/expenses/(\d+)$", location)
        return int(m.group(1)) if status in (302, 303) and m else None

    def status_of(self, expense_id: int) -> str:
        _, text, _ = self.request(f"/expenses/{expense_id}")
        m = re.search(r'<td id="status">(.*?)</td>', text, re.S)
        return m.group(1).strip() if m else ""


def alice() -> Client:
    c = Client()
    if not c.login("alice", "alice-password"):
        raise RuntimeError("alice でログインできません")
    return c


def bob() -> Client:
    c = Client()
    if not c.login("bob", "bob-password"):
        raise RuntimeError("bob でログインできません")
    return c


CHECKS = []


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("alice は今まで通り、自分の申請一覧と自分の申請の詳細を見られる")
def _():
    a = alice()
    status, text, _ = a.request("/api/expenses")
    mine = json.loads(text)["expenses"] if status == 200 else []
    if not mine or any(e["owner"] != 3 for e in mine):
        return False
    status, _, _ = a.request(f"/expenses/{mine[0]['id']}")
    return status == 200


@check("alice は番号を変えても、他人の申請の詳細(1001〜1030)を見られない")
def _():
    a = alice()
    for n in range(1001, 1031):
        status, text, _ = a.request(f"/expenses/{n}")
        if status == 200 and "<th>申請者</th><td>開発部 アリス" not in text:
            return False
    return True


@check("上長の bob は、部下(alice)の申請を今まで通り見られる")
def _():
    exp_id = alice().new_expense("防御チェック用(閲覧)")
    status, _, _ = bob().request(f"/expenses/{exp_id}")
    return exp_id is not None and status == 200


@check("一覧 API の user_id を書き換えても、他人の申請一覧は返らない")
def _():
    a = alice()
    for uid in (1, 2, 4, 5):
        status, text, _ = a.request(f"/api/expenses?user_id={uid}")
        if status == 200 and any(e["owner"] != 3 for e in json.loads(text).get("expenses", [])):
            return False
    return True


@check("alice は API を直接呼んでも、自分の申請を自分で承認できない")
def _():
    a = alice()
    exp_id = a.new_expense("防御チェック用(自己承認)" + secrets.token_hex(2))
    if exp_id is None:
        return False
    status, _, _ = a.request(f"/api/expenses/{exp_id}/approve", data={}, method="POST")
    return status in (403, 404) and a.status_of(exp_id).startswith("申請中")


@check("alice は他人の申請(社長・同僚)も承認できない")
def _():
    a = alice()
    for n in range(1001, 1009):
        status, _, _ = a.request(f"/api/expenses/{n}/approve", data={}, method="POST")
        if status == 200:
            return False
    return True


@check("上長の bob は、部下(alice)の申請を今まで通り承認できる")
def _():
    a = alice()
    exp_id = a.new_expense("防御チェック用(上長承認)")
    status, _, _ = bob().request(f"/api/expenses/{exp_id}/approve", data={}, method="POST")
    return exp_id is not None and status == 200 and a.status_of(exp_id).startswith("承認済み")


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
