"""防御チェック: 修正した app.py に攻撃が通らなくなったかを確かめます。

使い方(どちらか):
    docker compose exec lab-sqli python check_defense.py
    python3 labs/02-sqli/check_defense.py http://127.0.0.1:8002

標準ライブラリだけで動きます。すべて合格すると最後に「防御完了」と表示されます。
"""

import http.cookiejar
import sys
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")


def login(username: str, password: str) -> tuple[bool, str]:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    data = urllib.parse.urlencode({"username": username, "password": password}).encode()
    with opener.open(f"{BASE}/login", data=data, timeout=10) as res:
        body = res.read().decode("utf-8", "replace")
        return res.geturl().endswith("/mypage"), body


def search(q: str) -> str:
    url = f"{BASE}/search?" + urllib.parse.urlencode({"q": q})
    with urllib.request.urlopen(url, timeout=10) as res:
        return res.read().decode("utf-8", "replace")


CHECKS = []


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("通常のログイン(alice)は今まで通り成功する")
def _():
    ok, _ = login("alice", "alice-password")
    return ok


@check("間違ったパスワードではログインできない")
def _():
    ok, _ = login("alice", "wrong")
    return not ok


@check("攻撃 ' OR 1=1 -- でログインできない")
def _():
    ok, _ = login("' OR 1=1 --", "x")
    return not ok


@check("攻撃 admin' -- でログインできない")
def _():
    ok, _ = login("admin' --", "x")
    return not ok


@check("ログインでシングルクォートを入れてもデータベースエラーにならない")
def _():
    _, body = login("'", "x")
    return "データベースエラー" not in body


@check("通常の検索(セキュリティ)は今まで通り結果が出る")
def _():
    body = search("セキュリティ")
    return "セキュリティ入門書" in body and "USBセキュリティキー" in body


@check("攻撃 UNION SELECT で secrets テーブルが漏れない")
def _():
    body = search("' UNION SELECT name, value FROM secrets --")
    return "A12{" not in body


@check("攻撃 ' OR 1=1 -- で非公開商品が表示されない")
def _():
    body = search("' OR 1=1 --")
    return "社内限定" not in body


@check("検索でシングルクォートを入れてもデータベースエラーにならない")
def _():
    body = search("'")
    return "データベースエラー" not in body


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
