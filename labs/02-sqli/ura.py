"""SQL インジェクション演習ラボの「裏ステージ」(わざと脆弱に作った会員サイト)

⚠️ このファイルには意図的に脆弱性があります。localhost でのみ起動してください。

本編(app.py)とは別のデータベース・別のログイン状態で動きます。
- 裏課題1: /ura/check      … 結果が「使える/使われている」だけのユーザー名チェック(ブラインド SQLi)
- 裏課題2: /ura/password   … 登録時は安全に保存した値を、後で文字列連結に使ってしまう(二次 SQLi)
"""

import os
import sqlite3

from flask import Blueprint, g, redirect, render_template, request, session, url_for

from ura_seed import FLAG_SECOND, hash_password, init_ura_db

URA_DB_PATH = os.environ.get("LAB_URA_DB_PATH", "/tmp/sqli-ura.db")

bp = Blueprint("ura", __name__, url_prefix="/ura")

init_ura_db(URA_DB_PATH)


def get_db() -> sqlite3.Connection:
    if "ura_db" not in g:
        g.ura_db = sqlite3.connect(URA_DB_PATH)
        g.ura_db.row_factory = sqlite3.Row
    return g.ura_db


@bp.teardown_app_request
def close_db(_exc):
    db = g.pop("ura_db", None)
    if db is not None:
        db.close()


def current_member():
    return session.get("ura_member")


@bp.app_context_processor
def inject_member():
    return {"ura_member": current_member()}


@bp.route("/")
def index():
    return render_template("ura/index.html")


# ---------------------------------------------------------------------------
# 裏課題1: ユーザー名の重複チェック(ブラインド SQL インジェクション)
# ---------------------------------------------------------------------------
@bp.route("/check")
def check():
    username = request.args.get("username")
    result = None
    if username is not None:
        # 脆弱: 入力を文字列連結で SQL に埋め込んでいる。
        # 画面には SQL 文も結果の中身もエラーの詳細も出さないので、本編より攻撃しにくい……はず。
        sql = f"SELECT 1 FROM members WHERE username = '{username}'"
        try:
            taken = get_db().execute(sql).fetchone() is not None
            result = "taken" if taken else "available"
        except sqlite3.Error:
            result = "error"
    return render_template("ura/check.html", username=username or "", result=result)


# ---------------------------------------------------------------------------
# 裏課題2: 会員登録・ログイン・パスワード変更(二次 SQL インジェクション)
# ---------------------------------------------------------------------------
@bp.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if not (1 <= len(username) <= 40) or len(password) < 4:
            error = "ユーザー名は1〜40文字、パスワードは4文字以上にしてください。"
        else:
            salt = os.urandom(8).hex()
            try:
                # 登録はパラメータ化クエリなので安全。入力はそのままの形で保存される
                get_db().execute(
                    "INSERT INTO members (username, salt, password_hash, role) VALUES (?, ?, ?, 'member')",
                    (username, salt, hash_password(password, salt)),
                )
                get_db().commit()
                return redirect(url_for("ura.login", registered=1))
            except sqlite3.IntegrityError:
                error = "このユーザー名は既に使われています。"
    return render_template("ura/register.html", error=error)


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        # ログインもパラメータ化クエリなので、本編の ' OR 1=1 -- は通じない
        row = get_db().execute(
            "SELECT username, salt, password_hash, role FROM members WHERE username = ?", (username,)
        ).fetchone()
        if row and hash_password(password, row["salt"]) == row["password_hash"]:
            session["ura_member"] = {"username": row["username"], "role": row["role"]}
            return redirect(url_for("ura.mypage"))
        error = "ユーザー名またはパスワードが違います。"
    return render_template("ura/login.html", error=error, registered=request.args.get("registered"))


@bp.route("/mypage")
def mypage():
    member = current_member()
    if member is None:
        return redirect(url_for("ura.login"))
    flag = FLAG_SECOND if member["role"] == "admin" else None
    return render_template("ura/mypage.html", member=member, flag=flag)


@bp.route("/password", methods=["GET", "POST"])
def change_password():
    member = current_member()
    if member is None:
        return redirect(url_for("ura.login"))
    message = None
    if request.method == "POST":
        new_password = request.form.get("new_password", "")
        if len(new_password) < 4:
            message = "パスワードは4文字以上にしてください。"
        else:
            salt = os.urandom(8).hex()
            # 脆弱: 新しいパスワードはパラメータで渡しているが、ユーザー名は
            # 「自分のデータベースから来た値だから安全」と思い込んで文字列連結している。
            sql = (
                "UPDATE members SET salt = ?, password_hash = ? "
                f"WHERE username = '{member['username']}'"
            )
            try:
                get_db().execute(sql, (salt, hash_password(new_password, salt)))
                get_db().commit()
                message = "パスワードを変更しました。"
            except sqlite3.Error:
                message = "パスワードを変更できませんでした。"
    return render_template("ura/password.html", member=member, message=message)


@bp.route("/logout")
def logout():
    session.pop("ura_member", None)
    return redirect(url_for("ura.index"))
