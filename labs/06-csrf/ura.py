"""CSRF ラボの「裏ステージ」(わざと甘い対策を入れた銀行の追加機能)

⚠️ このファイルには意図的に脆弱性があります。localhost でのみ起動してください。

本編(app.py)の銀行と同じログイン状態・同じ口座を使います。攻撃者のサイト(8016)と
被害者役のボット(bot.py)も本編と同じものを使います。
本編は「CSRF 対策が何も無い POST」でした。裏ステージは、一見「対策してある」2つの操作を突きます。
- 裏課題1: /ura/quickpay  … 状態を変える操作を GET で実装している(トークンでは守れない)
- 裏課題2: /ura/pay       … トークンはあるが「送信された値 == Cookie の値」しか見ない(double submit の誤り)
"""

import secrets

from flask import Blueprint, abort, g, make_response, redirect, render_template, request, url_for

import app as bank
from ura_flags import FLAG_DOUBLE, FLAG_GET

bp = Blueprint("ura", __name__, url_prefix="/ura")

URA_CSRF_COOKIE = "ura_csrf"


def login_required():
    if g.get("user") is None:
        abort(401)


def do_transfer(src: dict, to_account: str, amount: int, memo: str) -> str | None:
    """本編の口座・残高・履歴を使って振込を行う。エラー文言を返す(成功なら None)。"""
    with bank._lock:
        dest = bank.by_account(to_account)
        if dest is None:
            return "振込先の口座番号が見つかりません。"
        if dest is src:
            return "自分の口座には振り込めません。"
        if not 1 <= amount <= src["balance"]:
            return f"金額は 1〜{src['balance']:,} 円の範囲で入力してください。"
        src["balance"] -= amount
        dest["balance"] += amount
        bank.TRANSFERS.append(
            {"time": bank.now(), "from": src["account"], "to": dest["account"], "amount": amount, "memo": memo}
        )
    return None


@bp.route("/")
def index():
    return render_template("ura/index.html")


# ---------------------------------------------------------------------------
# 裏課題1: 状態を変える GET(クイック送金リンク)
#
# 「ワンクリックで送金できる便利機能」。GET なので、本編のようなフォームの
# CSRF トークンを付けようがない。<img src> だけで発火してしまう。
# ---------------------------------------------------------------------------
@bp.route("/quickpay")
def quickpay():
    login_required()
    to = request.args.get("to", "").strip()
    try:
        amount = int(request.args.get("amount", ""))
    except ValueError:
        amount = 0
    error = do_transfer(g.user, to, amount, "クイック送金")
    return render_template("ura/quickpay.html", error=error, to=to, amount=amount)


# ---------------------------------------------------------------------------
# 裏課題2: double submit cookie の誤り(確定送金)
#
# フォームには Cookie と同じトークンを埋め込み、サーバーは「フォームの値 == Cookie の値」
# だけを確かめる。Cookie はポートで区別されないので、攻撃者のサイトから同じ値を
# セットして同じ値をフォームで送れば、このチェックは通ってしまう。
# ---------------------------------------------------------------------------
@bp.route("/pay", methods=["GET", "POST"])
def pay():
    login_required()
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        cookie = request.cookies.get(URA_CSRF_COOKIE, "")
        # 脆弱: サーバー側のセッションと突き合わせず、送られてきた2つが一致するかだけを見ている
        if not sent or not cookie or sent != cookie:
            abort(403)
        to = request.form.get("to", "").strip()
        try:
            amount = int(request.form.get("amount", ""))
        except ValueError:
            amount = 0
        error = do_transfer(g.user, to, amount, "確定送金")
        return render_template("ura/pay.html", error=error, done=error is None, token=cookie)
    # GET: フォームを表示し、Cookie とフォームに同じトークンを仕込む
    token = request.cookies.get(URA_CSRF_COOKIE) or secrets.token_urlsafe(18)
    resp = make_response(render_template("ura/pay.html", error=None, done=False, token=token))
    resp.set_cookie(URA_CSRF_COOKIE, token, samesite="Lax")  # HttpOnly を付けていない点も甘い
    return resp


# ---------------------------------------------------------------------------
# 攻撃者マロリーが入金を確認する画面
# ---------------------------------------------------------------------------
@bp.route("/receipts")
def receipts():
    login_required()
    me = g.user
    with bank._lock:
        history = [t for t in bank.TRANSFERS if me["account"] in (t["from"], t["to"])]
        names = {u["account"]: u["name"] for u in bank.USERS.values()}
    got_get = me["username"] == "mallory" and any(
        t["from"] == "1001" and t["to"] == "2001" and t["memo"] == "クイック送金" for t in history
    )
    got_double = me["username"] == "mallory" and any(
        t["from"] == "1001" and t["to"] == "2001" and t["memo"] == "確定送金" for t in history
    )
    return render_template(
        "ura/receipts.html",
        history=list(reversed(history)),
        names=names,
        flag_get=FLAG_GET if got_get else None,
        flag_double=FLAG_DOUBLE if got_double else None,
    )
