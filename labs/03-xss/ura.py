"""XSS 演習ラボの「裏ステージ」(わざと脆弱に作った社内お知らせサイト)

⚠️ このファイルには意図的に脆弱性があります。localhost でのみ起動してください。

本編の開発者が「XSS 対策」として入れたつもりの2つの仕組みが、どちらも不完全です。
- 裏課題1: /ura/preview    … 危険な文字列を「消す」だけのフィルター(拒否リスト)
- 裏課題2: /ura/guestbook  … CSP で外部やインラインのスクリプトを止めたが、自分のサイトに穴がある
"""

import json
import os
import re
import threading
from datetime import datetime

from flask import Blueprint, Response, redirect, render_template, request, session, url_for
from markupsafe import Markup

from ura_flags import FLAG_CSP, FLAG_FILTER

bp = Blueprint("ura", __name__, url_prefix="/ura")

# 裏ステージのページに付ける CSP。server.py がこの値を Content-Security-Policy に置き換えます
# (本編の防御で app.py に CSP を足していても、裏ステージは裏ステージの設定で動くようにするため)
URA_CSP_HEADER = "X-A12-Ura-CSP"

_lock = threading.Lock()
GUESTBOOK: list[dict] = []


def now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def reset_guestbook() -> None:
    with _lock:
        GUESTBOOK.clear()
        GUESTBOOK.append({"name": "総務部", "body": "忘年会の出欠は金曜までに<b>総務部</b>へ。", "time": now()})


reset_guestbook()


@bp.route("/")
def index():
    return render_template("ura/index.html")


# ---------------------------------------------------------------------------
# 裏課題1: お知らせプレビュー(拒否リスト型フィルターの回避)
# ---------------------------------------------------------------------------
def naive_filter(text: str) -> str:
    """「危険そうな文字列」を消すフィルター。

    脆弱: 消すのは1回だけ・決め打ちのパターンだけ。消した結果どうなるかを確かめていない。
    """
    text = re.sub(r"<\s*/?\s*script[^>]*>", "", text, flags=re.I)  # <script> と </script> を消す
    text = re.sub(r"\bon\w+\s*=", "", text, flags=re.I)  # onerror= などのイベント属性を消す
    text = re.sub(r"javascript:", "", text, flags=re.I)  # javascript: を消す
    return text


@bp.route("/preview")
def preview():
    msg = request.args.get("msg", "")
    filtered = naive_filter(msg) if msg else ""
    return render_template("ura/preview.html", msg=msg, html=Markup(filtered))


# ---------------------------------------------------------------------------
# 裏課題2: ゲストブック(CSP の回避)
# ---------------------------------------------------------------------------
GUESTBOOK_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)


@bp.route("/guestbook", methods=["GET", "POST"])
def guestbook():
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:40] or "名無し"
        body = request.form.get("body", "").strip()[:2000]
        if body:
            with _lock:
                GUESTBOOK.append({"name": name, "body": body, "time": now()})
        return redirect(url_for("ura.guestbook"))
    with _lock:
        # 脆弱: 本文を HTML のまま表示している。「CSP があるからスクリプトは動かない」と考えている
        entries = [{**e, "html": Markup(e["body"])} for e in GUESTBOOK]
    resp = Response(render_template("ura/guestbook.html", entries=entries))
    resp.headers[URA_CSP_HEADER] = GUESTBOOK_CSP
    return resp


@bp.route("/guestbook/reset", methods=["POST"])
def guestbook_reset():
    reset_guestbook()
    return redirect(url_for("ura.guestbook"))


@bp.route("/api/weather")
def weather_api():
    """天気ウィジェット用の JSONP API(古いウィジェットのために残っている)"""
    callback = request.args.get("callback", "showWeather")
    # 脆弱: 先頭が英数字・ドット・アンダースコアかどうかしか見ていない(re.match は先頭だけを調べる)
    if not re.match(r"[\w.]+", callback):
        callback = "showWeather"
    data = {"city": "東京", "weather": "晴れ", "temp": 12}
    body = f"{callback}({json.dumps(data, ensure_ascii=False)});"
    return Response(body, mimetype="application/javascript")


@bp.route("/static/weather.js")
def weather_widget():
    js = (
        "function showWeather(d){var el=document.getElementById('weather');"
        "if(el){el.textContent='今日の'+d.city+': '+d.weather+' '+d.temp+'℃';}}"
    )
    return Response(js, mimetype="application/javascript")


# ---------------------------------------------------------------------------
# スタッフ用ページ(裏課題2のゴール)
# ---------------------------------------------------------------------------
@bp.route("/staff/login", methods=["GET", "POST"])
def staff_login():
    import app as main  # 本編の管理者パスワードを共用する

    error = None
    if request.method == "POST":
        if request.form.get("username") == "admin" and request.form.get("password") == main.ADMIN_PASSWORD:
            session["ura_staff"] = "admin"
            return redirect(url_for("ura.staff_memo"))
        error = "ユーザー名またはパスワードが違います。"
    return render_template("ura/staff_login.html", error=error)


@bp.route("/staff/memo")
def staff_memo():
    if session.get("ura_staff") != "admin":
        return render_template("ura/staff_memo.html", flag=None), 403
    return render_template("ura/staff_memo.html", flag=FLAG_CSP)


# ---------------------------------------------------------------------------
# 管理者に報告(裏ステージ用)
# ---------------------------------------------------------------------------
@bp.route("/report", methods=["GET", "POST"])
def report():
    import app as main  # 本編の管理者ボットを使う

    result, flag, error = None, None, None
    path = request.values.get("path", "")
    if request.method == "POST":
        if path.startswith("/ura/preview"):
            # 裏課題1: 管理者は本編のポータルにログインした状態で開く
            result = run_bot(main, path, "/login")
            if result.get("dialogs"):
                flag = FLAG_FILTER
        elif path.startswith("/ura/guestbook"):
            # 裏課題2: 管理者はスタッフ用ページにログインした状態でゲストブックを見回る
            result = run_bot(main, path, "/ura/staff/login")
        else:
            error = "/ura/preview?... か /ura/guestbook のどちらかを入力してください。"
    return render_template("ura/report.html", path=path, result=result, flag=flag, error=error)


def run_bot(main, path: str, login_path: str) -> dict:
    old = os.environ.get("BOT_LOGIN_PATH")
    os.environ["BOT_LOGIN_PATH"] = login_path
    try:
        return main.run_bot(path)
    finally:
        if old is None:
            os.environ.pop("BOT_LOGIN_PATH", None)
        else:
            os.environ["BOT_LOGIN_PATH"] = old
