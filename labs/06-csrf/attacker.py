"""攻撃者のサイト(本物の攻撃なら https://evil.example/ のような、攻撃者自身のドメイン)

このラボでは 127.0.0.1:8016 で動き、次のことができます。
  - 罠のページ(HTML)を書いて保存し、/t/<名前> で公開する
  - 罠のページの URL を被害者アリスに「送る」(被害者役のボット bot.py が開きます)
  - evil.example 宛てのメールを受け取る受信箱

銀行(127.0.0.1:8006)とはポート番号が違うので「別のオリジン」です。
ブラウザの同一オリジンポリシーにより、このサイトの JavaScript は銀行のページの中身や応答を読めません。
それでも CSRF が成立してしまうことを体験するのが、このラボの目的です。

※ このサイトはセッション(Cookie)を使いません。Cookie はポート番号で区別されないため、
  銀行のログイン Cookie と混ざらないようにしています。
"""

import json
import os
import re
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, abort, redirect, render_template, request, url_for

HERE = Path(__file__).resolve().parent
ORIGIN = "http://127.0.0.1:8016"

app = Flask(__name__, template_folder="attacker_templates")

SAMPLE_TRAP = """<!doctype html>
<html lang="ja">
<head><meta charset="utf-8"><title>🎁 当選のお知らせ</title></head>
<body>
  <h1>🎉 おめでとうございます!</h1>
  <p>あなたは抽選で選ばれました。景品の受け取り手続きを進めています…</p>

  <!-- ここに罠を書きます。
       このページを開いたアリスのブラウザから、銀行(http://127.0.0.1:8006)に
       リクエストを送らせるには、どうすればよいでしょう? -->
</body>
</html>
"""

_lock = threading.Lock()
TRAPS: dict[str, str] = {"trap": SAMPLE_TRAP}
MAILS: list[dict] = []


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


@app.route("/")
def index():
    name = request.args.get("name", "trap")
    with _lock:
        html = TRAPS.get(name, SAMPLE_TRAP)
        names = sorted(TRAPS)
    return render_template("editor.html", name=name, html=html, names=names, origin=ORIGIN)


@app.route("/save", methods=["POST"])
def save():
    name = request.form.get("name", "").strip()
    if not re.fullmatch(r"[a-z0-9-]{1,30}", name):
        return render_template("error.html", message="名前は英小文字・数字・ハイフン(30 文字まで)にしてください。"), 400
    with _lock:
        TRAPS[name] = request.form.get("html", "")[:20_000]
    return redirect(url_for("index", name=name, saved=1))


@app.route("/t/<name>")
def trap(name: str):
    """保存した罠のページを、そのまま HTML として返す。"""
    with _lock:
        html = TRAPS.get(name)
    if html is None:
        abort(404)
    return Response(html, mimetype="text/html")


# ---------------------------------------------------------------------------
# 被害者アリスにリンクを送る(被害者役のブラウザ = bot.py が開きます)
# ---------------------------------------------------------------------------
def run_bot(url: str) -> dict:
    try:
        proc = subprocess.run(
            [sys.executable, str(HERE / "bot.py"), url],
            env=os.environ.copy(), cwd=HERE, capture_output=True, text=True, timeout=60,
        )
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception as e:
        return {"ok": False, "requests": [], "error": f"ボットを実行できませんでした: {e}"}


@app.route("/send", methods=["GET", "POST"])
def send():
    url = request.values.get("url", f"{ORIGIN}/t/trap").strip()
    result, error = None, None
    if request.method == "POST":
        if not url.startswith(ORIGIN + "/"):
            error = f"このサイト({ORIGIN}/...)のページの URL を入力してください。"
        else:
            result = run_bot(url)
    return render_template("send.html", url=url, result=result, error=error, origin=ORIGIN)


# ---------------------------------------------------------------------------
# 攻撃者の受信箱(evil.example 宛てのメール)
# ---------------------------------------------------------------------------
@app.route("/mail")
def mail():
    with _lock:
        mails = list(reversed(MAILS))
    return render_template("mail.html", mails=mails)


@app.route("/mail/receive", methods=["POST"])
def mail_receive():
    # 銀行(同じコンテナの中)からだけ受け付けます
    if request.remote_addr != "127.0.0.1":
        abort(403)
    data = request.get_json(silent=True) or {}
    with _lock:
        MAILS.append({"time": now(), **{k: str(data.get(k, ""))[:2000] for k in ("to", "subject", "body")}})
    return "", 204


@app.route("/mail/clear", methods=["POST"])
def mail_clear():
    with _lock:
        MAILS.clear()
    return redirect(url_for("mail"))


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
