"""クロスサイトスクリプティング(XSS)演習ラボ(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

模範解答: TODO(防御) の3か所を修正し、多層防御として CSP ヘッダも追加した版です。
使い方は README.md の「模範解答を試す」を参照してください。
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

# 防御3: HttpOnly を付けると、JavaScript(document.cookie)からセッション Cookie を読めなくなる
app.config["SESSION_COOKIE_HTTPONLY"] = True
# (おまけ)SameSite=Lax で、他サイトからのリクエストに Cookie が付きにくくなる(CSRF 対策にもなる)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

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


# 多層防御: Content-Security-Policy(CSP)
# 自分のサイトから読み込んだ .js ファイル以外のスクリプト(インラインの <script> や onerror など)を
# ブラウザに実行させない。エスケープ漏れがあっても、スクリプトの実行を防げる可能性が高くなる。
@app.after_request
def set_security_headers(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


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
    # 防御1: q をエスケープしてから埋め込む(< は &lt; などに変わり、タグとして解釈されない)
    # Markup.format は、埋め込む値を自動でエスケープしてくれる
    return Markup("「{}」の検索結果: {} 件").format(q, count)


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
    # 防御2: まず全体をエスケープし、許可する装飾タグ(属性なしの <b> <i>)だけを元に戻す
    # 「危険なものを消す(拒否リスト)」ではなく「安全なものだけ通す(許可リスト)」の考え方
    # 本格的に HTML を受け付けるなら、nh3 や DOMPurify などの実績あるサニタイザを使う
    html = str(escape(body))
    for tag in ("b", "i"):
        html = html.replace(f"&lt;{tag}&gt;", f"<{tag}>").replace(f"&lt;/{tag}&gt;", f"</{tag}>")
    return Markup(html)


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
