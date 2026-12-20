"""認証・セッション管理ラボの「裏ステージ」(わざと脆弱に作った会員ポータル)

⚠️ このファイルには意図的に脆弱性があります。localhost でのみ起動してください。

本編(app.py)とは別のユーザー・別のログイン状態で動きます。
- 裏課題1: /ura/forgot → /ura/reset … パスワード再設定トークンが推測できる
- 裏課題2: /ura/login(ログイン状態を保持)… 「ログインしたまま」Cookie を偽造できる
"""

import base64
import hashlib
import os
import secrets
import threading
from datetime import datetime

from flask import Blueprint, g, make_response, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ura_flags import FLAG_REMEMBER, FLAG_RESET

bp = Blueprint("ura", __name__, url_prefix="/ura")

URA_COOKIE = "ura_sid"
URA_REMEMBER = "ura_remember"

# 裏ステージ用の利用者。admin のパスワードは起動のたびにランダム(推測では突破できません)。
_USERS = {
    "carol": {"password": "carol-password", "role": "member"},
    "admin": {"password": secrets.token_urlsafe(24), "role": "admin"},
}
_PASSWORDS = {name: u["password"] for name, u in _USERS.items()}
USERS = {name: {"hash": generate_password_hash(u["password"]), "role": u["role"]} for name, u in _USERS.items()}

_lock = threading.Lock()
SESSIONS: dict[str, dict] = {}


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def start_session(username: str) -> str:
    sid = secrets.token_urlsafe(32)
    with _lock:
        SESSIONS[sid] = {"username": username, "role": USERS[username]["role"]}
    return sid


# ---------------------------------------------------------------------------
# 「ログインしたまま」トークン
#
# 脆弱: サーバーだけが知る秘密鍵を使わず、ユーザー名から計算できる値をそのまま
#       署名代わりにしている。誰でも同じ値を計算できるので、他人になりすませる。
# ---------------------------------------------------------------------------
def make_remember(username: str) -> str:
    tag = hashlib.md5(username.encode()).hexdigest()[:10]
    raw = f"{username}:{tag}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def read_remember(token: str) -> str | None:
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        username, tag = raw.rsplit(":", 1)
    except Exception:
        return None
    if username in USERS and hashlib.md5(username.encode()).hexdigest()[:10] == tag:
        return username
    return None


# ---------------------------------------------------------------------------
# パスワード再設定トークン
#
# 脆弱: 「安全そうに見える」トークンだが、ユーザー名だけから決まる固定値。
#       秘密も乱数も時刻も入っていないので、誰でも任意の利用者のトークンを計算できる。
# ---------------------------------------------------------------------------
def reset_token(username: str) -> str:
    return hashlib.md5(f"reset-{username}".encode()).hexdigest()[:12]


@bp.before_app_request
def _load_ura_user():
    g.ura_user = None
    sid = request.cookies.get(URA_COOKIE)
    if sid:
        g.ura_user = SESSIONS.get(sid)
    if g.ura_user is None:
        token = request.cookies.get(URA_REMEMBER)
        if token:
            username = read_remember(token)
            if username:
                g.ura_user = {"username": username, "role": USERS[username]["role"], "via": "remember"}


@bp.app_context_processor
def _inject():
    return {"ura_user": g.get("ura_user")}


@bp.route("/")
def index():
    return render_template("ura/index.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"
        user = USERS.get(username)
        if user is not None and check_password_hash(user["hash"], password):
            sid = start_session(username)
            res = make_response(redirect(url_for("ura.mypage")))
            res.set_cookie(URA_COOKIE, sid, httponly=True, samesite="Lax")
            if remember:
                res.set_cookie(URA_REMEMBER, make_remember(username), max_age=60 * 60 * 24 * 30, samesite="Lax")
            return res
        error = "ユーザー名またはパスワードが違います。"
    return render_template("ura/login.html", error=error)


@bp.route("/logout")
def logout():
    sid = request.cookies.get(URA_COOKIE)
    with _lock:
        SESSIONS.pop(sid, None)
    res = make_response(redirect(url_for("ura.index")))
    res.delete_cookie(URA_COOKIE)
    res.delete_cookie(URA_REMEMBER)
    return res


@bp.route("/mypage")
def mypage():
    if g.ura_user is None:
        return redirect(url_for("ura.login"))
    flag = FLAG_REMEMBER if g.ura_user["role"] == "admin" and g.ura_user.get("via") == "remember" else None
    return render_template("ura/mypage.html", flag=flag)


@bp.route("/admin")
def admin():
    if g.ura_user is None or g.ura_user["role"] != "admin":
        return render_template("ura/admin.html", flag=None), 403
    return render_template("ura/admin.html", flag=FLAG_RESET)


# パスワード再設定 --------------------------------------------------------------
@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    sent = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        # 学習用: 自分のアカウントのトークンだけは、メールの代わりに画面に表示する。
        # (本物のサービスでは、トークンは本人のメールにしか送られない)
        token = reset_token(username) if username in USERS else None
        sent = {"username": username, "token": token}
    return render_template("ura/forgot.html", sent=sent)


@bp.route("/reset", methods=["GET", "POST"])
def reset():
    username = request.values.get("username", "").strip()
    token = request.values.get("token", "").strip()
    valid = username in USERS and secrets.compare_digest(token, reset_token(username))
    message = None
    if request.method == "POST" and valid:
        new_password = request.form.get("new_password", "")
        if len(new_password) < 4:
            message = "パスワードは4文字以上にしてください。"
        else:
            with _lock:
                USERS[username]["hash"] = generate_password_hash(new_password)
            return render_template("ura/reset.html", username=username, token=token, valid=True, done=True)
    return render_template("ura/reset.html", username=username, token=token, valid=valid, message=message, done=False)


@bp.route("/healthz-ura")
def healthz():
    return {"status": "ok"}
