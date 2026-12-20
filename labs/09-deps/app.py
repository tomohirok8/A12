"""脆弱な依存ライブラリ演習ラボ(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

このアプリのコード自体は「ライブラリの使い方の説明どおり」に書かれています。
脆弱性は、アプリが使っている**古いバージョンのライブラリ**(requirements.txt)の中にあります。

防御編では、requirements.txt と、このファイルの「TODO(防御)」と書かれた箇所を修正します。
"""

import os
import secrets
import time
from importlib import metadata

import minijwt
from flask import Flask, g, make_response, redirect, render_template, request, send_file
from safefiles import UnsafePathError, safe_join

app = Flask(__name__)

APP_NAME = "DocShare"
APP_VERSION = "2.3.0"
ROOT = os.environ.get("DOCSHARE_ROOT", "/srv/docshare")
FILES_DIR = os.path.join(ROOT, "files")  # 社員に公開している資料
ADMIN_FLAG_PATH = os.environ.get("ADMIN_FLAG_PATH", "/opt/docshare/admin-flag.txt")

# JWT の署名に使う鍵。起動のたびにランダムに決まります(推測では突破できません)
JWT_SECRET = secrets.token_hex(32)
COOKIE = "docshare_token"
TOKEN_LIFETIME = 60 * 60  # 秒

# ゲスト用アカウント(社外の協力会社向け。資料の閲覧だけができる)
USERS = {"guest": {"password": "guest", "role": "guest", "name": "ゲスト(協力会社)"}}

# 「利用しているオープンソース」のページに載せるライブラリ
OSS = ["flask", "a12-safefiles", "a12-minijwt"]


def version_of(dist: str) -> str:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return "?"


# ---------------------------------------------------------------------------
# ログイン状態(JWT を Cookie に入れて持ち回る)
# ---------------------------------------------------------------------------
def issue_token(username: str) -> str:
    user = USERS[username]
    payload = {"sub": username, "role": user["role"], "exp": int(time.time()) + TOKEN_LIFETIME}
    return minijwt.encode(payload, JWT_SECRET, algorithm="HS256")


@app.before_request
def load_user():
    g.user = None
    token = request.cookies.get(COOKIE)
    if not token:
        return
    try:
        # TODO(防御)3: minijwt 1.0.0 に更新すると、algorithms(このアプリで使うアルゴリズム)の指定が必須になり、
        #              このままでは TypeError でアプリが動かなくなります(CHANGELOG を読みましょう)。
        #              このアプリは HS256 だけを使うので、algorithms=["HS256"] を指定してください。
        claims = minijwt.decode(token, JWT_SECRET)
    except minijwt.InvalidTokenError:
        return
    g.user = {"username": claims.get("sub"), "role": claims.get("role")}


@app.after_request
def add_headers(response):
    # TODO(防御)4: 応答ヘッダーで、使っているライブラリとバージョンを誰にでも教えてしまっています。
    #              攻撃者はこれを見て、既知の脆弱性を調べに行きます(偵察)。
    #              バージョンを隠すだけでは脆弱性は直りませんが、攻撃者に手がかりを与えないため、
    #              X-Powered-By ヘッダーを付けないようにしてください。
    response.headers["X-Powered-By"] = (
        f"{APP_NAME}/{APP_VERSION} (Flask/{version_of('flask')}; "
        f"safefiles/{version_of('a12-safefiles')}; minijwt/{version_of('a12-minijwt')})"
    )
    return response


# ---------------------------------------------------------------------------
# 画面
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    files = sorted(f for f in os.listdir(FILES_DIR) if os.path.isfile(os.path.join(FILES_DIR, f)))
    return render_template("index.html", files=files)


@app.route("/download")
def download():
    """資料のダウンロード。ファイル名は safefiles で安全につなげている(つもり)。"""
    name = request.args.get("name", "")
    try:
        path = safe_join(FILES_DIR, name)
    except UnsafePathError as e:
        return render_template("error.html", message=f"このファイル名は使えません({e})"), 400
    if not os.path.isfile(path):
        return render_template("error.html", message="ファイルが見つかりません。"), 404
    return send_file(path, mimetype="text/plain; charset=utf-8")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        user = USERS.get(username)
        if user and secrets.compare_digest(user["password"], request.form.get("password", "")):
            response = make_response(redirect("/", code=303))
            response.set_cookie(COOKIE, issue_token(username), httponly=True, samesite="Lax", max_age=TOKEN_LIFETIME)
            return response
        error = "ユーザー名またはパスワードが違います。"
    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    response = make_response(redirect("/", code=303))
    response.delete_cookie(COOKIE)
    return response


@app.route("/admin")
def admin():
    """管理者だけが開けるページ。"""
    if not g.user:
        return redirect("/login")
    if g.user["role"] != "admin":
        return render_template("error.html", message="このページは管理者(role が admin の利用者)だけが開けます。"), 403
    with open(ADMIN_FLAG_PATH, encoding="utf-8") as f:
        flag = f.read().strip()
    return render_template("admin.html", flag=flag)


@app.route("/licenses")
def licenses():
    """利用しているオープンソースの一覧(ライセンス表記)。"""
    libs = [{"name": name, "version": version_of(name)} for name in OSS]
    return render_template("licenses.html", libs=libs, app_version=APP_VERSION)


@app.route("/healthz")
def healthz():
    return {"status": "ok"}


@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", message="ページが見つかりません。"), 404
