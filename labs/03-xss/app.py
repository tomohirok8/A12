"""クロスサイトスクリプティング(XSS)演習ラボ(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

防御編では、このファイルの「TODO(防御)」と書かれた3か所を修正します。
"""

import json
import os
import secrets
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote_plus, urlsplit

from flask import Flask, redirect, render_template, request, session, url_for
from markupsafe import Markup, escape

from flags import FLAG_REFLECTED, FLAG_STORED

HERE = Path(__file__).resolve().parent

app = Flask(__name__)
app.secret_key = os.urandom(32)

# TODO(防御)3: セッション Cookie に HttpOnly が付いていないため、
#              JavaScript(document.cookie)から読み取れてしまいます。
#              True にして、スクリプトから Cookie を読めないようにしてください。
app.config["SESSION_COOKIE_HTTPONLY"] = False

# 管理者のパスワードは起動のたびにランダムに決まります(推測やブルートフォースでは突破できません)
ADMIN_PASSWORD = secrets.token_urlsafe(24)
USERS = {
    "alice": {"password": "alice-password", "role": "user"},
    "admin": {"password": ADMIN_PASSWORD, "role": "admin"},
}

ARTICLES = [
    ("パスワードの決め方", "推測されにくい長いパスフレーズを使い、サービスごとに変えましょう。"),
    ("パスワード管理ツールの使い方", "社内で許可されたパスワード管理ツールの導入手順です。"),
    ("不審なメールを受け取ったら", "リンクを開かず、情報システム部に転送してください。"),
    ("リモートワークの注意点", "公共の Wi-Fi では VPN を必ず使いましょう。"),
]

_lock = threading.Lock()
POSTS: list[dict] = []
INBOX: list[dict] = []  # 「攻撃者のサーバー」に届いたデータ


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def reset_posts() -> None:
    with _lock:
        POSTS.clear()
        POSTS.extend(
            [
                {"author": "admin", "body": "社内掲示板へようこそ。<b>太字</b>や<i>斜体</i>も使えます。", "time": now()},
                {"author": "alice", "body": "来週の勉強会、楽しみにしています!", "time": now()},
            ]
        )


reset_posts()


# ---------------------------------------------------------------------------
# ログイン
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        user = USERS.get(username)
        if user is not None and secrets.compare_digest(user["password"], password):
            session["user"] = {"username": username, "role": user["role"]}
            return redirect(url_for("board"))
        error = "ユーザー名またはパスワードが違います。"
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/admin")
def admin():
    user = session.get("user")
    if user is None or user["role"] != "admin":
        return render_template("admin.html", flag=None, user=user), 403
    return render_template("admin.html", flag=FLAG_STORED, user=user)


# ---------------------------------------------------------------------------
# 課題1: 記事検索(反射型 XSS)
# ---------------------------------------------------------------------------
def search_message(q: str, count: int) -> Markup:
    """検索結果の見出しを作る。"""
    # TODO(防御)1: 入力 q をそのまま HTML として組み立て、Markup で「安全な HTML」扱いにしているため、
    #              q に書かれたタグやスクリプトがブラウザで実行されてしまいます。
    #              q をエスケープしてから埋め込んでください(markupsafe の escape が使えます)。
    return Markup(f"「{q}」の検索結果: {count} 件")


@app.route("/search")
def search():
    q = request.args.get("q", "")
    results, message = [], None
    if q:
        results = [a for a in ARTICLES if q in a[0] or q in a[1]]
        message = search_message(q, len(results))
    return render_template("search.html", q=q, results=results, message=message)


# ---------------------------------------------------------------------------
# 課題2: 掲示板(格納型 XSS)
# ---------------------------------------------------------------------------
def render_post_body(body: str) -> Markup:
    """投稿の本文を表示用の HTML にする。"""
    # TODO(防御)2: <b> や <i> で装飾できるように、投稿された HTML をそのまま表示しています。
    #              これでは <script> や onerror 属性も実行されてしまいます。
    #              全体をエスケープしたうえで、許可するタグ(<b> <i>)だけを戻してください。
    return Markup(body)


@app.route("/board", methods=["GET", "POST"])
def board():
    user = session.get("user")
    if request.method == "POST":
        if user is None:
            return redirect(url_for("login"))
        body = request.form.get("body", "").strip()[:2000]
        if body:
            with _lock:
                POSTS.append({"author": user["username"], "body": body, "time": now()})
        return redirect(url_for("board"))
    with _lock:
        posts = [{**p, "html": render_post_body(p["body"])} for p in POSTS]
    return render_template("board.html", posts=posts, user=user)


@app.route("/board/reset", methods=["POST"])
def board_reset():
    reset_posts()
    return redirect(url_for("board"))


# ---------------------------------------------------------------------------
# 管理者にページを見てもらう(管理者役のブラウザ = bot.py が開きます)
# ---------------------------------------------------------------------------
def run_bot(path: str) -> dict:
    env = {**os.environ, "ADMIN_PASSWORD": ADMIN_PASSWORD}
    try:
        proc = subprocess.run(
            [sys.executable, str(HERE / "bot.py"), path],
            env=env, cwd=HERE, capture_output=True, text=True, timeout=45,
        )
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception as e:
        return {"ok": False, "dialogs": [], "error": f"ボットを実行できませんでした: {e}"}


def to_lab_path(url: str) -> str | None:
    """報告された URL から、このラボの中のパス(/search?q=... など)を取り出す。"""
    parts = urlsplit(url.strip())
    if parts.scheme and parts.scheme not in ("http", "https"):
        return None
    if not parts.path.startswith("/"):
        return None
    path = parts.path + (f"?{parts.query}" if parts.query else "") + (f"#{parts.fragment}" if parts.fragment else "")
    return path


@app.route("/report", methods=["GET", "POST"])
def report():
    result, flag, path, error = None, None, None, None
    url = request.values.get("url", "")
    if request.method == "POST":
        path = to_lab_path(url)
        if path is None:
            error = "このラボのページの URL(http://127.0.0.1:8003/... または /... の形)を入力してください。"
        else:
            result = run_bot(path)
            if result.get("dialogs"):
                flag = FLAG_REFLECTED
    return render_template("report.html", url=url, path=path, result=result, flag=flag, error=error)


# ---------------------------------------------------------------------------
# 「攻撃者のサーバー」(学習のため、このアプリの中に同居させています)
# ---------------------------------------------------------------------------
@app.route("/attacker/collect")
def attacker_collect():
    with _lock:
        INBOX.append({"time": now(), "query": unquote_plus(request.query_string.decode("utf-8", "replace"))[:4000]})
    return "", 204, {"Access-Control-Allow-Origin": "*"}


@app.route("/attacker")
def attacker():
    with _lock:
        inbox = list(reversed(INBOX))
    return render_template("attacker.html", inbox=inbox)


@app.route("/attacker/clear", methods=["POST"])
def attacker_clear():
    with _lock:
        INBOX.clear()
    return redirect(url_for("attacker"))


# ---------------------------------------------------------------------------
# 発展: DOM ベース XSS(static/welcome.js を見てください)
# ---------------------------------------------------------------------------
@app.route("/welcome")
def welcome():
    return render_template("welcome.html")


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
