"""被害者アリス役のブラウザ(ボット)。

演習のために「銀行にログインしたままのアリスが、届いたリンクを開く」動きを再現します。
attacker.py の /send から、次のように別プロセスで呼び出されます。

    python bot.py http://127.0.0.1:8016/t/trap

動き:
  1. ヘッドレスの Chromium を起動し、アリスとして銀行にログインする(ログイン Cookie がブラウザに保存される)
  2. 指定された罠のページを開き、数秒そのままにする
  3. そのあいだにアリスのブラウザが銀行へ送ったリクエストを JSON で出力する

安全のため、ボットのブラウザは銀行(127.0.0.1:8006)と攻撃者のサイト(127.0.0.1:8016)以外への通信をすべて遮断します。
"""

import json
import os
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

BANK = "http://127.0.0.1:8006"
ATTACKER = "http://127.0.0.1:8016"


def allowed(url: str) -> bool:
    return any(url == o or url.startswith(o + "/") for o in (BANK, ATTACKER)) or url.startswith(("data:", "about:", "blob:"))


def visit(url: str) -> dict:
    requests: list[dict] = []
    with sync_playwright() as p:
        # コンテナ内では Chromium のサンドボックスが使えないため無効にしています
        browser = p.chromium.launch(args=["--no-sandbox"])
        try:
            context = browser.new_context()
            context.route(
                "**/*",
                lambda route: route.continue_() if allowed(route.request.url) else route.abort(),
            )

            # 1. アリスとして銀行にログイン(ページは開かず、ログイン Cookie だけをこのブラウザに保存する)
            res = context.request.post(
                f"{BANK}/login",
                form={"username": "alice", "password": os.environ.get("VICTIM_PASSWORD", "")},
                max_redirects=0,
            )
            if res.status != 302:
                raise RuntimeError(
                    "アリスとして銀行にログインできませんでした。アリスのパスワードを変えた場合は、"
                    "銀行のトップページの「ラボを初期化」を押してください"
                )

            # 2. 罠のページを開いている間に、アリスのブラウザが銀行に送ったリクエストを記録する
            def on_response(response):
                req = response.request
                if req.url.startswith(BANK + "/") and req.resource_type in ("document", "fetch", "xhr", "image"):
                    parts = urlsplit(req.url)
                    requests.append(
                        {
                            "method": req.method,
                            "path": parts.path + (f"?{parts.query}" if parts.query else ""),
                            "status": response.status,
                            "body": (req.post_data or "")[:300],
                        }
                    )

            context.on("response", on_response)
            page = context.new_page()
            page.goto(url, wait_until="load", timeout=10_000)
            page.wait_for_timeout(4_000)
            return {"ok": True, "requests": requests}
        finally:
            browser.close()


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else ATTACKER + "/t/trap"
    try:
        result = visit(url)
    except Exception as e:  # タイムアウトなど
        result = {"ok": False, "requests": [], "error": str(e).splitlines()[0]}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
