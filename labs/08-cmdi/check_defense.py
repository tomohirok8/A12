"""防御チェック: 修正した app.py に攻撃が通らなくなったかを確かめます。

使い方:
    docker compose exec lab-cmdi python check_defense.py

コンテナの中で実行してください(コマンドが実行されたかどうかを、コンテナの中のファイルで確かめます)。
すべて合格すると最後に「防御完了」と表示されます。
"""

import html
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8008").rstrip("/")
# シェルが計算したときだけ現れる目印。入力がそのまま表示されただけでは「CMDI$((1000+337))」のままなので区別できる
MARK_CMD = "echo CMDI$((1000+337))"
MARK = "CMDI1337"


def post(path: str, host: str) -> str:
    body = urllib.parse.urlencode({"host": host}).encode()
    try:
        res = urllib.request.urlopen(urllib.request.Request(f"{BASE}{path}", data=body), timeout=40)
    except urllib.error.HTTPError as e:
        res = e
    return html.unescape(res.read().decode("utf-8", "replace"))


def ping_page(host: str) -> str:
    return post("/", host)


def injected_on_ping_page(payloads: list[str]) -> bool:
    """どれか 1 つでも、混ぜたコマンドが実行されて目印が表示されたら True。"""
    return any(MARK in ping_page(p) for p in payloads)


def injected_on_monitor(make_payload) -> bool:
    """死活監視は結果を表示しないので、混ぜたコマンドにファイルを作らせて、できたかどうかで確かめる。"""
    for variant in range(4):
        path = f"/tmp/cmdi-check-{secrets.token_hex(4)}"
        post("/monitor", make_payload(path, variant))
        if os.path.exists(path):
            os.remove(path)
            return True
    return False


CHECKS = []


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("ping 診断は、今まで通り 127.0.0.1 と localhost に ping できる")
def _():
    return all("transmitted" in ping_page(h) for h in ("127.0.0.1", "localhost"))


@check("ping 診断で ; && || | を使ってコマンドをつなげられない(課題1)")
def _():
    return not injected_on_ping_page(
        [
            f"127.0.0.1; {MARK_CMD}",
            f"127.0.0.1 && {MARK_CMD}",
            f"no-such-host || {MARK_CMD}",
            f"127.0.0.1 | {MARK_CMD}",
        ]
    )


@check("ping 診断で $( ) ・ ` ` ・ 改行 を使ってコマンドを実行できない")
def _():
    return not injected_on_ping_page(
        [
            f"$({MARK_CMD})",
            f"`{MARK_CMD}`",
            f"127.0.0.1\n{MARK_CMD}",
        ]
    )


@check("ping のオプションを入力に混ぜられない(-c 3 -i 0.2 127.0.0.1 などが拒否される)")
def _():
    text = ping_page("-c 3 -i 0.2 127.0.0.1")
    if "3 packets transmitted" in text:
        return False
    sys.path.insert(0, "/lab")
    import app as lab  # 修正した app.py を読み込む

    ok = ["127.0.0.1", "localhost", "example.com", "a12-lab.internal", "::1"]
    ng = ["", "-h", "--help", "-c 1000", "127.0.0.1 -f", "a b", "$(id)", "127.0.0.1;id", "x" * 300]
    return all(lab.validate_host(h) is None for h in ok) and all(lab.validate_host(h) for h in ng)


@check("run_ping はシェルを使わず、引数をリストで渡してコマンドを実行している")
def _():
    sys.path.insert(0, "/lab")
    import app as lab

    calls = []
    real = subprocess.Popen

    class Spy(real):
        def __init__(self, args, *a, **kw):
            calls.append((args, kw.get("shell", False)))
            super().__init__(args, *a, **kw)

    subprocess.Popen = Spy
    try:
        lab.run_ping("127.0.0.1", 1)
    finally:
        subprocess.Popen = real
    return bool(calls) and all(isinstance(args, (list, tuple)) and not shell for args, shell in calls)


@check("死活監視は、今まで通り 127.0.0.1 の応答を確かめられる")
def _():
    text = post("/monitor", "127.0.0.1")
    return "応答あり" in text


@check("死活監視で $( ) ・改行 を使ってコマンドを実行できない(課題2)")
def _():
    return not injected_on_monitor(
        lambda path, v: [
            f"127.0.0.1 $(touch {path})",
            f"127.0.0.1\ntouch {path}",
            f"127.0.0.1 $(touch${{IFS}}{path})",
            f"127.0.0.1\r\ntouch {path}",
        ][v]
    )


@check("死活監視で ; & | ` を使ってもコマンドを実行できない")
def _():
    return not injected_on_monitor(
        lambda path, v: [
            f"127.0.0.1; touch {path}",
            f"127.0.0.1 && touch {path}",
            f"127.0.0.1 | touch {path}",
            f"`touch {path}`",
        ][v]
    )


@check("死活監視で sleep を混ぜても待たされない(時間差を使ったブラインド攻撃が通らない)")
def _():
    start = time.monotonic()
    post("/monitor", "127.0.0.1 $(sleep 4)")
    return time.monotonic() - start < 3.5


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
        passed += bool(result)
    print(f"\n{passed}/{len(CHECKS)} 合格")
    if passed == len(CHECKS):
        print("防御完了! 学習アプリの「防御」ページで完了を記録してください。")
        return 0
    print("まだ攻撃が通る箇所があります。app.py の TODO(防御) を見直してください。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
