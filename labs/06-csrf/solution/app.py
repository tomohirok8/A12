"""CSRF(クロスサイトリクエストフォージェリ)演習ラボ「A12 ネット銀行」(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

攻撃者のサイト(罠のページを置く場所)は attacker.py で、127.0.0.1:8016 で動いています。
模範解答: TODO(防御) の3か所を修正し、多層防御として SameSite と Sec-Fetch-Site のチェックも加えた版です。
使い方は README.md の「模範解答を試す」を参照してください。
"""

import json
import os
import re
import secrets
import threading
import time
import urllib.request
from datetime import datetime

from flask import Flask, abort, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from flags import FLAG_TAKEOVER, FLAG_TRANSFER

app = Flask(__name__)
# ログイン状態は Flask の署名付きセッション(Cookie)で管理しています。
# Cookie は同じホスト(127.0.0.1)の他のラボと混ざらないよう、名前を変えています。
app.secret_key = os.urandom(32)
app.config.update(SESSION_COOKIE_NAME="bank_session", SESSION_COOKIE_HTTPONLY=True)
# (多層防御)SameSite=Lax: 別サイトから送られる POST には、ログイン Cookie を付けないようブラウザに指示する。
# ただし、このラボの罠のページ(127.0.0.1:8016)は、ポート番号が違うだけの「同じサイト」なので、
# SameSite では防げない。だから CSRF トークンと Origin のチェックが主役になる。
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# 被害者アリスのパスワードは起動のたびにランダムに決まります(run.sh が決めて渡します)
VICTIM_PASSWORD = os.environ.get("VICTIM_PASSWORD") or secrets.token_urlsafe(24)
# パスワード再設定のメールのうち、攻撃者のドメイン宛てのものは攻撃者のサイトの受信箱に届きます
ATTACKER_SITE = os.environ.get("ATTACKER_SITE", "http://127.0.0.1:8016")
ATTACKER_MAIL_DOMAIN = "@evil.example"

# ---------------------------------------------------------------------------
# データ(起動のたびに、またはトップページの「ラボを初期化」で初期化されます)
# ---------------------------------------------------------------------------
_lock = threading.RLock()
USERS: dict[str, dict] = {}
TRANSFERS: list[dict] = []
RESET_TOKENS: dict[str, dict] = {}


def reset_state() -> None:
    with _lock:
        USERS.clear()
        USERS.update(
            {
                "alice": {
                    "username": "alice",
                    "name": "アリス",
                    "account": "1001",
                    "balance": 1_000_000,
                    "email": "alice@a12-bank.example",
                    "hash": generate_password_hash(VICTIM_PASSWORD),
                },
                "mallory": {
                    "username": "mallory",
                    "name": "マロリー",
                    "account": "2001",
                    "balance": 1_000,
                    "email": "mallory@evil.example",
                    "hash": generate_password_hash("mallory-password"),
                },
            }
        )
        TRANSFERS.clear()
        RESET_TOKENS.clear()


reset_state()


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def by_account(account: str) -> dict | None:
    return next((u for u in USERS.values() if u["account"] == account), None)


# ---------------------------------------------------------------------------
# ログイン状態と CSRF トークン
# ---------------------------------------------------------------------------
@app.before_request
def load_user():
    g.user = USERS.get(session.get("user", ""))


@app.before_request
def check_origin():
    """状態を変えるリクエスト(POST)が、この銀行のページから送られたものかを確かめる(多層防御)。"""
    # 防御3: 別のオリジンのページから送られた POST は、トークンを見る前に断る
    if request.method != "POST":
        return None
    origin = request.headers.get("Origin")
    if origin is not None and origin != request.host_url.rstrip("/"):
        abort(403)
    # (多層防御)Sec-Fetch-Site: ブラウザが「どこから送られたリクエストか」を教えてくれるヘッダ。
    #  same-origin(この銀行のページから)と none(アドレスバーに直接入力など)以外は断る。
    #  ヘッダがない場合(古いブラウザや curl など)は、CSRF トークンのチェックに任せる。
    site = request.headers.get("Sec-Fetch-Site")
    if site is not None and site not in ("same-origin", "none"):
        abort(403)
    return None


def csrf_token() -> str:
    """このセッション専用の CSRF トークン(推測できない乱数)。フォームの hidden に埋め込みます。"""
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def verify_csrf() -> None:
    """フォームから送られてきた CSRF トークンが、セッションのものと一致するかを確かめる。"""
    sent = request.form.get("csrf_token")
    expected = session.get("csrf")
    # 防御2: トークンが「ない」場合も拒否する(送られてきたときだけ比べる、はすり抜けられる)
    # secrets.compare_digest は、比較にかかる時間から中身を推測されにくい比較方法
    if not sent or not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
        abort(403)


@app.context_processor
def inject():
    return {"user": g.get("user"), "csrf_token": csrf_token}


def login_required() -> None:
    if g.user is None:
        abort(401)


@app.errorhandler(401)
def unauthorized(_e):
    return redirect(url_for("login"))


@app.errorhandler(403)
def forbidden(_e):
    return render_template(
        "error.html", code=403, message="リクエストを受け付けられませんでした(CSRF 対策のチェックで拒否しました)。"
    ), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, message="ページが見つかりません。"), 404


# ---------------------------------------------------------------------------
# トップ・ログイン
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = USERS.get(request.form.get("username", "").strip())
        if user and check_password_hash(user["hash"], request.form.get("password", "")):
            session.clear()
            session["user"] = user["username"]
            return redirect(url_for("mypage"))
        error = "ユーザー名またはパスワードが違います。"
    return render_template("login.html", error=error), (401 if error else 200)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/lab/reset", methods=["POST"])
def lab_reset():
    """ラボの状態(残高・履歴・パスワード・メールアドレス)をすべて初期状態に戻す。"""
    reset_state()
    session.clear()
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# マイページ
# ---------------------------------------------------------------------------
@app.route("/mypage")
def mypage():
    login_required()
    me = g.user
    with _lock:
        history = [t for t in TRANSFERS if me["account"] in (t["from"], t["to"])]
    # 課題1: 攻撃者マロリーの口座に、被害者アリスからの入金があればフラグを表示する
    stolen = me["username"] == "mallory" and any(t["from"] == "1001" and t["to"] == "2001" for t in history)
    return render_template(
        "mypage.html",
        history=list(reversed(history)),
        names={u["account"]: u["name"] for u in USERS.values()},
        flag_transfer=FLAG_TRANSFER if stolen else None,
        # 課題2: アリスのアカウントを乗っ取ってログインできたら、アリスだけに見えるメモにフラグがある
        flag_takeover=FLAG_TAKEOVER if me["username"] == "alice" else None,
        done=request.args.get("done"),
    )


# ---------------------------------------------------------------------------
# 課題1: 振込
# ---------------------------------------------------------------------------
@app.route("/transfer", methods=["GET", "POST"])
def transfer():
    login_required()
    error = None
    if request.method == "POST":
        # 防御1: 振込の処理をする前に、フォームの CSRF トークンを必ず確かめる
        verify_csrf()
        to = request.form.get("to", "").strip()
        memo = request.form.get("memo", "").strip()[:40]
        try:
            amount = int(request.form.get("amount", ""))
        except ValueError:
            amount = 0
        with _lock:
            me = g.user
            dest = by_account(to)
            if dest is None:
                error = "振込先の口座番号が見つかりません。"
            elif dest is me:
                error = "自分の口座には振り込めません。"
            elif not 1 <= amount <= me["balance"]:
                error = f"金額は 1〜{me['balance']:,} 円の範囲で入力してください。"
            else:
                me["balance"] -= amount
                dest["balance"] += amount
                TRANSFERS.append({"time": now(), "from": me["account"], "to": dest["account"], "amount": amount, "memo": memo})
                return redirect(url_for("mypage", done="transfer"))
    return render_template("transfer.html", error=error), (400 if error else 200)


# ---------------------------------------------------------------------------
# 課題2: 登録情報(メールアドレス)の変更 → パスワード再設定
# ---------------------------------------------------------------------------
@app.route("/settings")
def settings():
    login_required()
    return render_template("settings.html", done=request.args.get("done"), error=None)


@app.route("/settings/email", methods=["POST"])
def change_email():
    login_required()
    verify_csrf()
    email = request.form.get("email", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,40}@[A-Za-z0-9.-]{1,40}\.[A-Za-z]{2,10}", email):
        return render_template("settings.html", done=None, error="メールアドレスの形式が正しくありません。"), 400
    with _lock:
        g.user["email"] = email
    return redirect(url_for("settings", done="1"))


def send_mail(to: str, subject: str, body: str) -> None:
    """メールを送る(つもり)。攻撃者のドメイン宛てのものだけ、攻撃者のサイトの受信箱に届けます。"""
    if not to.endswith(ATTACKER_MAIL_DOMAIN):
        app.logger.info("メール送信(実際には送りません): to=%s subject=%s", to, subject)
        return
    data = json.dumps({"to": to, "subject": subject, "body": body}).encode()
    req = urllib.request.Request(
        f"{ATTACKER_SITE}/mail/receive", data=data, headers={"Content-Type": "application/json"}
    )
    try:
        urllib.request.urlopen(req, timeout=3).close()
    except OSError as e:
        app.logger.warning("攻撃者のサイトにメールを届けられませんでした: %s", e)


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    sent = False
    if request.method == "POST":
        user = USERS.get(request.form.get("username", "").strip())
        if user:
            token = secrets.token_urlsafe(24)
            with _lock:
                RESET_TOKENS[token] = {"user": user["username"], "expires": time.time() + 15 * 60}
            link = f"{request.host_url}reset?token={token}"
            send_mail(
                user["email"],
                "【A12 ネット銀行】パスワード再設定のご案内",
                f"{user['name']} 様\n\n次のリンクから 15 分以内にパスワードを再設定してください。\n{link}\n",
            )
        # 利用者が存在するかどうかを教えないよう、結果にかかわらず同じ表示にします
        sent = True
    return render_template("forgot.html", sent=sent)


@app.route("/reset", methods=["GET", "POST"])
def reset_password():
    token = request.values.get("token", "")
    with _lock:
        entry = RESET_TOKENS.get(token)
        if entry is None or entry["expires"] < time.time():
            return render_template("error.html", code=400, message="再設定のリンクが無効か、期限切れです。"), 400
        error = None
        if request.method == "POST":
            password = request.form.get("password", "")
            if len(password) < 8:
                error = "パスワードは 8 文字以上にしてください。"
            else:
                USERS[entry["user"]]["hash"] = generate_password_hash(password)
                del RESET_TOKENS[token]
                return redirect(url_for("login"))
    return render_template("reset.html", token=token, username=entry["user"], error=error)


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
