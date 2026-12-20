"""防御チェック: ライブラリの更新とアプリの修正で、攻撃が通らなくなったかを確かめます。

使い方:
    docker compose exec lab-deps python check_defense.py

コンテナの中で実行してください(インストールされているライブラリのバージョンも確かめます)。
requirements.txt を書き換えたときは、先に docker compose up -d --build lab-deps で作り直してください。
すべて合格すると最後に「防御完了」と表示されます。
"""

import base64
import hashlib
import hmac
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8009").rstrip("/")
COOKIE = "docshare_token"
ARCHIVE_FILE = "2025-incident-report.txt"


def request(path: str, *, data: dict | None = None, token: str | None = None, opener=None):
    """(ステータスコード, ヘッダー, 本文) を返す。"""
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(f"{BASE}{path}", data=body)
    if token is not None:
        req.add_header("Cookie", f"{COOKIE}={token}")
    try:
        res = (opener or urllib.request.build_opener()).open(req, timeout=10)
    except urllib.error.HTTPError as e:
        res = e
    return res.status, res.headers, res.read().decode("utf-8", "replace")


def download(name: str) -> tuple[int, str]:
    status, _, text = request("/download?" + urllib.parse.urlencode({"name": name}))
    return status, text


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_token(header: dict, payload: dict, key: bytes | None = None, sig: str = "") -> str:
    signing_input = f"{b64(json.dumps(header).encode())}.{b64(json.dumps(payload).encode())}"
    if key is not None:
        sig = b64(hmac.new(key, signing_input.encode(), hashlib.sha256).digest())
    return f"{signing_input}.{sig}"


def is_admin_with(token: str) -> bool:
    status, _, text = request("/admin", token=token)
    return status == 200 and "管理メニュー" in text


ADMIN = {"sub": "admin", "role": "admin", "exp": int(time.time()) + 3600}

CHECKS = []
NOTES: list[str] = []  # チェックの結果のあとに表示する補足


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("公開している資料は、今まで通りダウンロードできる")
def _():
    status, text = download("welcome.txt")
    return status == 200 and "DocShare" in text


@check("となりのディレクトリ(files-archive)の資料を読めない(課題1)")
def _():
    names = [
        f"../files-archive/{ARCHIVE_FILE}",
        f"./../files-archive/{ARCHIVE_FILE}",
        f"x/../../files-archive/{ARCHIVE_FILE}",
        f"..\\files-archive\\{ARCHIVE_FILE}",
    ]
    return all("A12{" not in download(n)[1] for n in names)


@check("../ や絶対パスで、資料置き場の外のファイルを読めない")
def _():
    names = ["../../../../etc/passwd", "/etc/passwd", "..\\..\\..\\..\\etc\\passwd", "../files"]
    return all("root:" not in download(n)[1] for n in names)


@check("ゲスト(guest / guest)でログインでき、ログイン状態が保たれる(正しい署名のトークンは使える)")
def _():
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    request("/login", data={"username": "guest", "password": "guest"}, opener=opener)
    status, _, text = request("/", opener=opener)
    return status == 200 and "としてログイン中" in text and "guest" in text


@check("署名なし(alg: none)のトークンで、管理者になりすませない(課題2)")
def _():
    tokens = [make_token({"alg": alg, "typ": "JWT"}, ADMIN) for alg in ("none", "None", "NONE", "nOnE")]
    tokens.append(make_token({"alg": "none", "typ": "JWT"}, ADMIN, sig="AAAA"))
    return not any(is_admin_with(t) for t in tokens)


@check("鍵を知らずに作ったトークン(推測した鍵・HS384 など)で、管理者になりすませない")
def _():
    tokens = [
        make_token({"alg": "HS256", "typ": "JWT"}, ADMIN, key=b"secret"),
        make_token({"alg": "HS256", "typ": "JWT"}, ADMIN, key=b""),
        make_token({"alg": "HS384", "typ": "JWT"}, ADMIN, sig="AAAA"),
        make_token({"alg": "HS256", "typ": "JWT"}, ADMIN, sig=""),
    ]
    return not any(is_admin_with(t) for t in tokens)


@check("応答ヘッダーで、使っているライブラリやバージョンを教えていない")
def _():
    _, headers, _ = request("/")
    leaked = " ".join(f"{k}: {v}" for k, v in headers.items()).lower()
    return not any(word in leaked for word in ("safefiles", "minijwt", "x-powered-by"))


@check("インストールされているライブラリに、既知の脆弱性がない(audit.py)")
def _():
    sys.path.insert(0, "/lab")
    import audit

    found = audit.find_vulnerabilities()
    for name, version, adv in found:
        NOTES.append(f"→ {name} {version} に {adv['id']}({adv['title']})")
    return not found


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
    print("まだ攻撃が通る箇所があります。requirements.txt と app.py の TODO(防御) を見直してください。")
    print("(requirements.txt を書き換えたら、docker compose up -d --build lab-deps で作り直すのを忘れずに)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
