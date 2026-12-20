"""ログと監視 演習ラボ: 模範解答(TODO(防御) 1〜4 を直したもの)

⚠️ このアプリには意図的に不備があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

社内ポータル「TeamDesk」です。あなたはこの会社のセキュリティ担当(analyst)として、
  課題1: 先月のログから、不正ログインの痕跡を見つけて報告します
  課題2: いま動いているアプリのログに残ってはいけないものが残っていないかを調べます

「防御1〜4」と書かれた箇所が、修正したところです。
"""

import json
import logging
import os
import secrets
import threading
import time
from collections import defaultdict, deque

from flask import Flask, abort, g, redirect, render_template, request, session

app = Flask(__name__)
app.secret_key = secrets.token_bytes(32)  # 起動のたびに変わります

APP_URL = "http://127.0.0.1:8010"
LOG_DIR = os.environ.get("TEAMDESK_LOG_DIR", "/tmp/teamdesk")
LOG_PATH = os.path.join(LOG_DIR, "app.log")
INCIDENT_LOG = os.environ.get("INCIDENT_LOG", "/srv/teamdesk/incident-2026-11.log")
FLAG_DIR = os.environ.get("FLAG_DIR", "/opt/teamdesk")

# ---------------------------------------------------------------------------
# アプリのログ(ファイルに 1 行ずつ書きます。/logs の画面で見られます)
# ---------------------------------------------------------------------------
os.makedirs(LOG_DIR, exist_ok=True)
log = logging.getLogger("teamdesk")
if not log.handlers:
    handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)

# アカウント。admin のパスワードは起動のたびにランダムに決まります(推測では突破できません)
USERS = {
    "analyst": {"password": "analyst-password", "role": "analyst", "name": "セキュリティ担当(あなた)"},
    "admin": {"password": secrets.token_urlsafe(24), "role": "admin", "name": "システム管理者"},
}

RESET_TOKENS: dict[str, tuple[str, float]] = {}  # パスワード再設定のトークン → (ユーザー名, 有効期限)
RESET_LIFETIME = 60 * 60  # 秒

ALERTS: list[dict] = []  # 監視の画面(/alerts)に出すアラート
FAILURES: dict[str, deque] = defaultdict(deque)  # アクセス元 IP ごとの、ログイン失敗の時刻
ALERT_THRESHOLD = 5  # この回数以上
ALERT_WINDOW = 5 * 60  # この秒数のあいだに失敗したらアラート

_lock = threading.Lock()
_started = False


def client_ip() -> str:
    return request.remote_addr or "-"


# ---------------------------------------------------------------------------
# パスワード再設定
# ---------------------------------------------------------------------------
def send_reset_mail(username: str, ip: str) -> None:
    """パスワード再設定の URL を作って、本人にメールで送る(この演習ではメール送信は省略)。"""
    token = secrets.token_urlsafe(24)
    RESET_TOKENS[token] = (username, time.time() + RESET_LIFETIME)
    url = f"{APP_URL}/reset?token={token}"
    # (ここで url をメールで送ります)

    # 防御3: 秘密(トークン・URL)はログに書かない。「誰が・どこから申し込んだか」だけを残す
    log.info("event=password_reset_request user=%s ip=%s", safe(username), ip)


@app.before_request
def startup_events():
    """起動してから最初のリクエストで、「管理者がパスワードの再設定を申し込んだ」できごとを再現します。"""
    global _started
    with _lock:
        if _started:
            return
        _started = True
    log.info("event=app_start version=TeamDesk/1.4.2")
    send_reset_mail("admin", "10.20.1.5")


# ---------------------------------------------------------------------------
# ログイン
# ---------------------------------------------------------------------------
def record_login_failure(username: str, ip: str) -> None:
    # 防御1・2: ip も記録し、利用者の入力はエスケープしてから書く
    log.warning("event=login_failure user=%s ip=%s", safe(username), ip)

    # 防御4: 同じ IP から短い時間にたくさん失敗したらアラートを出す
    now = time.time()
    with _lock:
        q = FAILURES[ip]
        q.append(now)
        while q and q[0] < now - ALERT_WINDOW:
            q.popleft()
        count = len(q)
        if count >= ALERT_THRESHOLD:
            q.clear()  # 同じ攻撃で何度もアラートを出さないよう、数え直す
    if count >= ALERT_THRESHOLD:
        add_alert("brute_force", ip, f"{ALERT_WINDOW // 60} 分間に {count} 回ログインに失敗しました")


def safe(value: str) -> str:
    """改行などの制御文字をエスケープし、引用符で囲む(ログインジェクション対策)。"""
    return json.dumps(value, ensure_ascii=False)


def add_alert(kind: str, ip: str, detail: str) -> None:
    ALERTS.append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, "ip": ip, "detail": detail})
    log.warning("event=alert type=%s ip=%s", kind, ip)


@app.before_request
def load_user():
    username = session.get("user")
    g.user = {"username": username, **USERS[username]} if username in USERS else None


def require_role(*roles: str) -> None:
    if g.user is None:
        abort(redirect("/login"))
    if g.user["role"] not in roles:
        abort(403)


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
        if user and secrets.compare_digest(user["password"], password):
            session.clear()
            session["user"] = username
            log.info("event=login_success user=%s ip=%s", username, client_ip())
            return redirect("/")
        record_login_failure(username, client_ip())
        error = "ユーザー名またはパスワードが違います"
    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    if g.user:
        log.info("event=logout user=%s ip=%s", g.user["username"], client_ip())
    session.clear()
    return redirect("/")


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    sent = False
    if request.method == "POST":
        username = request.form.get("username", "")
        if username in USERS:
            send_reset_mail(username, client_ip())
        sent = True  # アカウントの有無を教えないよう、いつも同じ表示にする
    return render_template("forgot.html", sent=sent)


@app.route("/reset", methods=["GET", "POST"])
def reset():
    token = request.values.get("token", "")
    entry = RESET_TOKENS.get(token)
    if not entry or entry[1] < time.time():
        return render_template("error.html", message="再設定の URL が正しくないか、期限が切れています。"), 400
    username = entry[0]
    if request.method == "POST":
        new_password = request.form.get("password", "")
        if len(new_password) < 8:
            return render_template("reset.html", token=token, username=username, error="8 文字以上にしてください")
        USERS[username]["password"] = new_password
        del RESET_TOKENS[token]  # 1 回使ったトークンは無効にする
        log.info("event=password_reset_done user=%s ip=%s", username, client_ip())
        return render_template("error.html", message=f"{username} のパスワードを変更しました。ログインしてください。")
    return render_template("reset.html", token=token, username=username, error=None)


# ---------------------------------------------------------------------------
# セキュリティ担当の画面
# ---------------------------------------------------------------------------
def read_flag(name: str) -> str:
    with open(os.path.join(FLAG_DIR, name), encoding="utf-8") as f:
        return f.read().strip()


@app.route("/incident", methods=["GET", "POST"])
def incident():
    """課題1: 先月のログを調べて報告する。"""
    require_role("analyst", "admin")
    result = None
    if request.method == "POST":
        ip = request.form.get("ip", "").strip()
        account = request.form.get("account", "").strip().lower()
        kind = request.form.get("kind", "")
        wrong = []
        if ip != "203.0.113.77":
            wrong.append("攻撃元の IP")
        if account != "sato":
            wrong.append("乗っ取られたアカウント")
        if kind != "spray":
            wrong.append("攻撃の種類")
        result = {"ok": not wrong, "wrong": wrong, "flag": read_flag("incident-flag.txt") if not wrong else None}
    return render_template("incident.html", result=result)


@app.route("/incident/log")
def incident_log():
    require_role("analyst", "admin")
    with open(INCIDENT_LOG, encoding="utf-8") as f:
        return f.read(), 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/logs")
def logs():
    """いま動いているアプリのログ(新しい 200 行)。"""
    require_role("analyst", "admin")
    with open(LOG_PATH, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()[-200:]
    return render_template("logs.html", lines=lines)


@app.route("/alerts")
def alerts():
    require_role("analyst", "admin")
    return render_template("alerts.html", alerts=list(reversed(ALERTS)))


@app.route("/admin")
def admin():
    require_role("admin")
    return render_template("admin.html", flag=read_flag("admin-flag.txt"))


@app.route("/healthz")
def healthz():
    return "ok"
