"""管理者役のブラウザ(ボット)。

演習のために「管理者がリンクを開く」「管理者が掲示板を見る」動きを再現します。
app.py の /report から、次のように別プロセスで呼び出されます。

    python bot.py /search?q=...

動き:
  1. ヘッドレスの Chromium を起動し、管理者としてログインする
  2. 指定されたページ(このラボの中のページだけ)を開き、数秒待つ
  3. そのあいだに alert() などのダイアログが出たかを JSON で出力する

安全のため、ボットのブラウザはこのラボ(127.0.0.1:5000)以外への通信をすべて遮断します。
"""

import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5000"


def allowed(url: str) -> bool:
    return url == BASE or url.startswith(BASE + "/") or url.startswith(("data:", "about:"))


def visit(path: str) -> dict:
    dialogs: list[str] = []
    with sync_playwright() as p:
        # コンテナ内では Chromium のサンドボックスが使えないため無効にしています
        browser = p.chromium.launch(args=["--no-sandbox"])
        try:
            context = browser.new_context()
            # ラボの外への通信は遮断する(攻撃用のスクリプトが外部に送信しようとしても届かない)
            context.route(
                "**/*",
                lambda route: route.continue_() if allowed(route.request.url) else route.abort(),
            )
            page = context.new_page()
            page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))

            # 1. 管理者としてログイン
            # (ページを開かずにログインだけ行い、セッション Cookie をこのブラウザに保存する)
            # (裏ステージでは BOT_LOGIN_PATH で、裏ステージのスタッフ用ログインを使います)
            login_path = os.environ.get("BOT_LOGIN_PATH", "/login")
            res = context.request.post(
                f"{BASE}{login_path}",
                form={"username": "admin", "password": os.environ["ADMIN_PASSWORD"]},
                max_redirects=0,
            )
            if res.status != 302:
                raise RuntimeError("管理者としてログインできませんでした")

            # 2. 報告されたページを開いて、しばらく眺める
            page.goto(BASE + path, wait_until="load", timeout=10_000)
            page.wait_for_timeout(2_500)
            return {"ok": True, "dialogs": dialogs}
        finally:
            browser.close()


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "/"
    try:
        result = visit(path)
    except Exception as e:  # タイムアウトなど
        result = {"ok": False, "dialogs": [], "error": str(e).splitlines()[0]}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
