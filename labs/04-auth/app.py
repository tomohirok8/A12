"""認証・セッション管理の不備 演習ラボ(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

防御編では、このファイルの「TODO(防御)」と書かれた4か所を修正します。
"""

import os
import secrets
import threading
import time
from datetime import datetime

from flask import Flask, abort, g, make_response, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from flags import FLAG_ADMIN, FLAG_BRUTE

app = Flask(__name__)
app.secret_key = os.urandom(32)

COOKIE_NAME = "sid"

# パスワードはハッシュ化して保存しています(ここは正しい実装です)。
# それでも「推測しやすいパスワード」と「何度でも試せるログイン」が重なると破られます。
_USERS = {
    "alice": ("alice-password", "user", "課題用のあなたのアカウントです。"),
    "bob": ("bob-password", "user", "来週の出張の準備をする。"),
    "misaki": (secrets.token_urlsafe(18), "user", "新しいプロジェクトの企画書を書く。"),
    "kenji": ("sakura123", "user", f"パスワードを忘れないようにメモ…いや、ここには書かない。 {FLAG_BRUTE}"),
    # 管理者のパスワードは起動のたびにランダムに決まります(推測では突破できません)
    "admin": (secrets.token_urlsafe(24), "admin", "管理者ページの確認を忘れずに。"),
}
USERS = {
    name: {"hash": generate_password_hash(pw), "role": role, "memo": memo}
    for name, (pw, role, memo) in _USERS.items()
}

_lock = threading.Lock()
SESSIONS: dict[str, dict] = {}  # セッション ID → ログイン中の利用者
FAILED: dict[str, list[float]] = {}  # ユーザー名 → ログインに失敗した時刻のリスト
LOGIN_LOG: list[dict] = []  # 管理者ページに表示するログイン履歴

_counter = 1000


# ---------------------------------------------------------------------------
# セッション管理
# ---------------------------------------------------------------------------
def new_session_id() -> str:
    """新しいセッション ID を発行する。"""
    global _counter
    # TODO(防御)1: セッション ID が連番なので、自分の ID から他人の ID を推測できてしまいます。
    #              secrets.token_urlsafe(32) などで、推測できない十分に長い乱数にしてください。
    with _lock:
        _counter += 1
        return str(_counter)


def start_session(username: str) -> str:
    sid = new_session_id()
    with _lock:
        SESSIONS[sid] = {"username": username, "role": USERS[username]["role"], "since": now()}
    return sid


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


# 起動時点で、何人かの社員(と管理者)がすでにログインしています
for _name in ("misaki", "admin", "bob"):
    start_session(_name)


@app.before_request
def load_user():
    sid = request.cookies.get(COOKIE_NAME)
    g.user = SESSIONS.get(sid) if sid else None


@app.context_processor
def inject_user():
    return {"user": g.get("user"), "sid": request.cookies.get(COOKIE_NAME)}


# ---------------------------------------------------------------------------
# ログイン
# ---------------------------------------------------------------------------
LOCK_THRESHOLD = 5  # 連続で何回失敗したらロックするか
LOCK_SECONDS = 60  # ロックする秒数(演習用に短くしています)


def is_locked(username: str) -> bool:
    """このユーザー名へのログインを一時的に止めるべきなら True。"""
    # TODO(防御)3: ログインに何度失敗しても止めないので、パスワードを総当たりされてしまいます。
    #              FAILED[username] に記録された「直近 LOCK_SECONDS 秒以内の失敗」が
    #              LOCK_THRESHOLD 回以上あれば True を返すようにしてください。
    #              (失敗の記録は login() の中ですでに行っています)
    return False


def authenticate(username: str, password: str) -> tuple[bool, str | None]:
    """ログインを試す。戻り値: (成功したか, 失敗したときに表示するメッセージ)"""
    if is_locked(username):
        return False, "ログインの失敗が続いたため、しばらくログインできません。時間をおいて試してください。"

    user = USERS.get(username)
    # TODO(防御)2: 「ユーザーが存在しない」と「パスワードが違う」でメッセージが違うため、
    #              どのユーザー名が登録されているかを調べられてしまいます(ユーザー列挙)。
    #              どちらの場合も同じメッセージを返すようにしてください。
    if user is None:
        return False, "そのユーザー名は登録されていません。"
    if not check_password_hash(user["hash"], password):
        return False, "パスワードが違います。"
    return True, None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/staff")
def staff():
    return render_template("staff.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        ok, error = authenticate(username, password)
        with _lock:
            LOGIN_LOG.append({"time": now(), "username": username[:40], "ok": ok, "ip": request.remote_addr})
            del LOGIN_LOG[:-200]
            if ok:
                FAILED.pop(username, None)
            else:
                FAILED.setdefault(username, []).append(time.time())
        if ok:
            sid = start_session(username)
            res = make_response(redirect(url_for("mypage")))
            res.set_cookie(COOKIE_NAME, sid, httponly=True, samesite="Lax")
            return res
    return render_template("login.html", error=error), (401 if error else 200)


@app.route("/logout")
def logout():
    sid = request.cookies.get(COOKIE_NAME)
    # TODO(防御)4: ブラウザの Cookie を消しているだけで、サーバー側のセッションが残っています。
    #              盗まれた・メモされたセッション ID はログアウト後も使えてしまいます。
    #              SESSIONS から sid を削除して、サーバー側でもセッションを無効にしてください。
    res = make_response(redirect(url_for("index")))
    res.delete_cookie(COOKIE_NAME)
    return res


@app.route("/mypage")
def mypage():
    if g.user is None:
        return redirect(url_for("login"))
    memo = USERS[g.user["username"]]["memo"]
    return render_template("mypage.html", memo=memo)


@app.route("/admin")
def admin():
    if g.user is None:
        return redirect(url_for("login"))
    if g.user["role"] != "admin":
        abort(403)
    with _lock:
        logs = list(reversed(LOGIN_LOG[-50:]))
        sessions = len(SESSIONS)
    return render_template("admin.html", flag=FLAG_ADMIN, logs=logs, sessions=sessions)


@app.errorhandler(403)
def forbidden(_e):
    return render_template("forbidden.html"), 403


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
