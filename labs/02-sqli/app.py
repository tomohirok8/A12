"""SQL インジェクション演習ラボ(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

防御編では、このファイルの「TODO(防御)」と書かれた2か所を修正します。
"""

import os
import sqlite3

from flask import Flask, g, redirect, render_template, request, session, url_for

from seed import init_db

DB_PATH = os.environ.get("LAB_DB_PATH", "/tmp/sqli-lab.db")

app = Flask(__name__)
app.secret_key = os.urandom(32)

init_db(DB_PATH)


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---------------------------------------------------------------------------
# 課題1: ログインフォーム
# ---------------------------------------------------------------------------
def find_user(username: str, password: str):
    """ユーザー名とパスワードが一致するユーザーを返す。見つからなければ None。

    戻り値: (ユーザー行 または None, 実行した SQL 文)
    """
    # TODO(防御): 入力を文字列連結で SQL に埋め込んでいるため脆弱です。
    #             プレースホルダ(?)を使ったパラメータ化クエリに書き換えてください。
    sql = (
        "SELECT id, username, role FROM users "
        f"WHERE username = '{username}' AND password = '{password}'"
    )
    row = get_db().execute(sql).fetchone()
    return row, sql


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    sql = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        try:
            user, sql = find_user(username, password)
        except sqlite3.Error as e:
            # 学習用にデータベースのエラーをそのまま表示しています。
            # 本番では詳細なエラーを利用者に見せてはいけません(攻撃のヒントになるため)。
            user, error = None, f"データベースエラー: {e}"
        if user is not None:
            session["user"] = {"username": user["username"], "role": user["role"]}
            return redirect(url_for("mypage"))
        if error is None:
            error = "ユーザー名またはパスワードが違います。"
    return render_template("login.html", error=error, sql=sql)


@app.route("/mypage")
def mypage():
    user = session.get("user")
    if user is None:
        return redirect(url_for("login"))
    flag = None
    if user["role"] == "admin":
        row = get_db().execute(
            "SELECT value FROM secrets WHERE name = ?", ("login_flag",)
        ).fetchone()
        flag = row["value"]
    return render_template("mypage.html", user=user, flag=flag)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# 課題2: 商品検索
# ---------------------------------------------------------------------------
def search_products(keyword: str):
    """商品名に keyword を含む、公開中の商品を返す。

    戻り値: (行のリスト, 実行した SQL 文)
    """
    # TODO(防御): ここも文字列連結です。パラメータ化クエリに書き換えてください。
    #             ヒント: LIKE の % は SQL 側ではなく、渡す値の側に付けます。
    sql = (
        "SELECT name, price FROM products "
        f"WHERE name LIKE '%{keyword}%' AND hidden = 0"
    )
    rows = get_db().execute(sql).fetchall()
    return rows, sql


@app.route("/search")
def search():
    keyword = request.args.get("q", "")
    rows, sql, error = [], None, None
    if keyword:
        try:
            rows, sql = search_products(keyword)
        except sqlite3.Error as e:
            error = f"データベースエラー: {e}"
    return render_template("search.html", q=keyword, rows=rows, sql=sql, error=error)


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
