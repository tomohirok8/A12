"""防御チェック: ログと監視の不備が直ったかを確かめます。

使い方:
    docker compose exec lab-logging python check_defense.py

コンテナの中で実行してください(アプリのログファイル /tmp/teamdesk/app.log を直接読んで確かめます)。
app.py を保存すると自動で再起動するので、作り直しは不要です。
すべて合格すると最後に「防御完了」と表示されます。
"""

import http.cookiejar
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8010").rstrip("/")
LOG_PATH = os.path.join(os.environ.get("TEAMDESK_LOG_DIR", "/tmp/teamdesk"), "app.log")


def new_opener():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def request(path: str, *, data: dict | None = None, opener=None):
    """(ステータスコード, 本文) を返す。"""
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(f"{BASE}{path}", data=body)
    try:
        res = (opener or new_opener()).open(req, timeout=10)
    except urllib.error.HTTPError as e:
        res = e
    return res.status, res.read().decode("utf-8", "replace")


def analyst():
    opener = new_opener()
    request("/login", data={"username": "analyst", "password": "analyst-password"}, opener=opener)
    return opener


def log_lines() -> list[str]:
    time.sleep(0.3)  # 書き込みを待つ
    with open(LOG_PATH, encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()


def fail_login(username: str) -> None:
    request("/login", data={"username": username, "password": "wrong-" + secrets.token_hex(4)})


CHECKS = []
NOTES: list[str] = []


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("セキュリティ担当(analyst)は、今まで通りログインしてログを見られる")
def _():
    status, text = request("/logs", opener=analyst())
    return status == 200 and "アプリのログ" in text


@check("ログイン成功が、ユーザー名とアクセス元 IP つきで記録されている")
def _():
    analyst()
    return any("event=login_success" in l and "analyst" in l and "ip=" in l for l in log_lines()[-20:])


@check("ログイン失敗が、ユーザー名とアクセス元 IP つきで記録されている(TODO 1)")
def _():
    name = "check_" + secrets.token_hex(4)
    fail_login(name)
    lines = [l for l in log_lines() if name in l]
    if not lines:
        NOTES.append("→ ログイン失敗の行が見つかりません")
        return False
    ok = any("event=login_failure" in l and re.search(r"ip=\S+", l) for l in lines)
    if not ok:
        NOTES.append(f"→ 見つかった行: {lines[-1]}")
    return ok


@check("改行を含むユーザー名で、ログににせの行を書き足せない(TODO 2)")
def _():
    marker = secrets.token_hex(4)
    forged = f"2026-01-01 00:00:00 INFO event=login_success user=admin ip=10.20.1.5 forged={marker}"
    for sep in ("\n", "\r\n"):
        fail_login("check" + sep + forged)
    bad = [l for l in log_lines() if marker in l and l.lstrip("\r").startswith("2026-01-01 00:00:00")]
    if bad:
        NOTES.append(f"→ にせの行が書き込まれました: {bad[-1].strip()}")
    return not bad


@check("パスワード再設定の申し込みは、今まで通り受け付けられる")
def _():
    status, text = request("/forgot", data={"username": "analyst"})
    return status == 200 and "送信しました" in text


@check("ログから、パスワード再設定に使えるトークンが読み取れない(TODO 3)")
def _():
    request("/forgot", data={"username": "analyst"})
    tokens = set(re.findall(r"token=([A-Za-z0-9_\-]{16,})", "\n".join(log_lines())))
    usable = [t for t in tokens if request("/reset?" + urllib.parse.urlencode({"token": t}))[0] == 200]
    if usable:
        NOTES.append(f"→ ログに書かれたトークンのうち {len(usable)} 個が、まだ使えます")
    return not usable


@check("同じ IP から何度もログインに失敗すると、監視アラートが出る(TODO 4)")
def _():
    opener = analyst()
    before = request("/alerts", opener=opener)[1].count("brute_force")
    for _ in range(6):
        fail_login("check_" + secrets.token_hex(3))
    after = request("/alerts", opener=opener)[1].count("brute_force")
    if after <= before:
        NOTES.append("→ /alerts に brute_force のアラートが増えませんでした")
    return after > before


@check("アラートが出たことも、ログに記録されている")
def _():
    return any("event=alert" in l and "brute_force" in l for l in log_lines()[-40:])


def main() -> int:
    print(f"対象: {BASE}\n")
    passed = 0
    for description, fn in CHECKS:
        try:
            result = fn()
        except Exception as e:  # 接続できない等
            print(f"  ✗ {description}\n      エラー: {e}")
            continue
        print(f"  {'✓' if result else '✗'} {description}")
        for note in NOTES:
            print(f"      {note}")
        NOTES.clear()
        passed += bool(result)
    print(f"\n{passed}/{len(CHECKS)} 合格")
    if passed == len(CHECKS):
        print("防御完了! 学習アプリの「防御」ページで完了を記録してください。")
        return 0
    print("まだ直っていない箇所があります。app.py の TODO(防御) を見直してください。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
