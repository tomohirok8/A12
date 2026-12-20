"""アクセス制御の不備 (IDOR) 演習ラボ(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

防御編では、このファイルの「TODO(防御)」と書かれた3か所を修正します。
"""

import os
import secrets
import threading
from datetime import date

from flask import Flask, abort, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from flags import FLAG_IDOR, FLAG_SELF_APPROVE

app = Flask(__name__)
# ログイン状態は Flask の署名付きセッションで管理しています(ここは正しい実装です)。
# このラボの問題は「誰がログインしているか」ではなく「その人に何を許すか」です。
app.secret_key = os.urandom(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
app.json.ensure_ascii = False  # API の日本語を読みやすく返す

# ---------------------------------------------------------------------------
# データ(起動のたびに初期化されます)
# ---------------------------------------------------------------------------
# id: 社員番号 / role: user(一般社員)・manager(上長)・exec(役員) / manager: 上長の社員番号
_USERS = [
    # 社長のパスワードは起動のたびにランダムに決まります(推測では突破できません)
    {"id": 1, "username": "shacho", "name": "社長 山田", "role": "exec", "manager": None, "pw": secrets.token_urlsafe(24)},
    {"id": 2, "username": "bob", "name": "開発部 課長 ボブ", "role": "manager", "manager": 1, "pw": "bob-password"},
    {"id": 3, "username": "alice", "name": "開発部 アリス", "role": "user", "manager": 2, "pw": "alice-password"},
    {"id": 4, "username": "misaki", "name": "開発部 美咲", "role": "user", "manager": 2, "pw": secrets.token_urlsafe(18)},
    {"id": 5, "username": "kenji", "name": "営業部 健二", "role": "user", "manager": 1, "pw": secrets.token_urlsafe(18)},
]
USERS = {u["id"]: {**{k: v for k, v in u.items() if k != "pw"}, "hash": generate_password_hash(u["pw"])} for u in _USERS}
BY_NAME = {u["username"]: u for u in USERS.values()}

_lock = threading.Lock()
EXPENSES: dict[int, dict] = {}
_next_id = 1001


def add_expense(owner: int, title: str, amount: int, memo: str, status: str = "申請中", approver: int | None = None) -> dict:
    global _next_id
    with _lock:
        exp = {
            "id": _next_id,
            "owner": owner,
            "title": title,
            "amount": amount,
            "memo": memo,
            "status": status,
            "approver": approver,
            "date": date.today().isoformat(),
        }
        EXPENSES[_next_id] = exp
        _next_id += 1
        return exp


# 起動時点の経費申請(番号は 1001 から順に振られます)
add_expense(1, "取引先との会食", 48000, "A社 社長と。領収書は秘書に渡した。", "承認済み", 1)
add_expense(4, "客先訪問の交通費", 1240, "電車往復。", "承認済み", 2)
add_expense(1, "海外出張(社外秘)", 1280000, f"買収予定の B社との極秘交渉。社内でも口外しないこと。 {FLAG_IDOR}", "承認済み", 1)
add_expense(5, "展示会の出展費", 350000, "来月の展示会。ブース代。", "申請中")
add_expense(3, "技術書の購入", 4800, "『Web セキュリティ入門』", "申請中")
add_expense(2, "部内勉強会のお菓子", 3000, "毎月恒例。", "承認済み", 1)
add_expense(4, "検証用スマホ", 89800, "動作確認用の端末。", "申請中")
add_expense(3, "終電後のタクシー代", 6200, "リリース作業で遅くなったため。", "承認済み", 2)


# ---------------------------------------------------------------------------
# ログイン
# ---------------------------------------------------------------------------
@app.before_request
def load_user():
    uid = session.get("uid")
    g.user = USERS.get(uid) if uid else None


@app.context_processor
def inject():
    return {"user": g.get("user"), "users": USERS}


def login_required():
    if g.user is None:
        abort(401)


@app.errorhandler(401)
def unauthorized(_e):
    if request.path.startswith("/api/"):
        return jsonify(error="ログインしてください"), 401
    return redirect(url_for("login"))


@app.errorhandler(403)
def forbidden(_e):
    if request.path.startswith("/api/"):
        return jsonify(error="権限がありません"), 403
    return render_template("error.html", code=403, message="この操作をする権限がありません。"), 403


@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith("/api/"):
        return jsonify(error="見つかりません"), 404
    return render_template("error.html", code=404, message="ページが見つかりません。"), 404


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = BY_NAME.get(request.form.get("username", "").strip())
        if user and check_password_hash(user["hash"], request.form.get("password", "")):
            session.clear()
            session["uid"] = user["id"]
            return redirect(url_for("expenses"))
        error = "ユーザー名またはパスワードが違います。"
    return render_template("login.html", error=error), (401 if error else 200)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# 権限の判定
# ---------------------------------------------------------------------------
def can_view(user: dict, exp: dict) -> bool:
    """この利用者がこの経費申請を見てよいなら True(本人か、申請者の上長)。"""
    return exp["owner"] == user["id"] or USERS[exp["owner"]]["manager"] == user["id"]


def can_approve(user: dict, exp: dict) -> bool:
    """この利用者がこの経費申請を承認してよいなら True(申請者の上長だけ。本人は不可)。"""
    return exp["owner"] != user["id"] and USERS[exp["owner"]]["manager"] == user["id"]


# ---------------------------------------------------------------------------
# 経費精算
# ---------------------------------------------------------------------------
@app.route("/expenses")
def expenses():
    login_required()
    # 一覧の中身は、ブラウザの JavaScript (static/app.js) が /api/expenses から取得して表示します
    return render_template("expenses.html")


@app.route("/expenses/new", methods=["GET", "POST"])
def new_expense():
    login_required()
    error = None
    if request.method == "POST":
        title = request.form.get("title", "").strip()[:60]
        memo = request.form.get("memo", "").strip()[:200]
        try:
            amount = int(request.form.get("amount", ""))
        except ValueError:
            amount = 0
        if not title or not 1 <= amount <= 10_000_000:
            error = "件名と金額(1〜10,000,000 円)を入力してください。"
        else:
            exp = add_expense(g.user["id"], title, amount, memo)
            return redirect(url_for("expense_detail", expense_id=exp["id"]))
    return render_template("new.html", error=error), (400 if error else 200)


@app.route("/expenses/<int:expense_id>")
def expense_detail(expense_id: int):
    login_required()
    exp = EXPENSES.get(expense_id)
    if exp is None:
        abort(404)
    # TODO(防御)1: ログインしているかしか確かめていないので、URL の番号を変えるだけで
    #              他人の経費申請(社外秘のメモまで)を見られてしまいます(IDOR)。
    #              can_view(g.user, exp) が False なら abort(404) してください。
    #              (403 ではなく 404 にすると、その番号の申請が「存在するかどうか」も隠せます)
    self_approved = exp["status"] == "承認済み" and exp["approver"] == exp["owner"] and USERS[exp["owner"]]["role"] == "user"
    return render_template(
        "detail.html",
        exp=exp,
        owner=USERS[exp["owner"]],
        approver=USERS.get(exp["approver"]),
        show_approve=exp["status"] == "申請中" and can_approve(g.user, exp),
        # 監査: 一般社員が自分の申請を自分で承認していたら警告を出す(課題2のフラグ)
        audit_flag=FLAG_SELF_APPROVE if self_approved else None,
    )


# ---------------------------------------------------------------------------
# API(ブラウザの JavaScript から呼ばれます)
# ---------------------------------------------------------------------------
def to_json(exp: dict) -> dict:
    return {k: exp[k] for k in ("id", "owner", "title", "amount", "status", "date")}


@app.route("/api/expenses")
def api_expenses():
    login_required()
    # TODO(防御)2: どの社員の一覧を返すかを、ブラウザが送ってくる user_id パラメータで決めています。
    #              ?user_id=1 のように書き換えれば、社長の申請一覧まで取れてしまいます。
    #              クライアントの送る ID は信用せず、ログイン中の利用者 g.user["id"] の申請だけを返してください。
    uid = request.args.get("user_id", type=int, default=g.user["id"])
    with _lock:
        items = [to_json(e) for e in EXPENSES.values() if e["owner"] == uid]
    return jsonify(user_id=uid, expenses=items)


@app.route("/api/expenses/<int:expense_id>/approve", methods=["POST"])
def api_approve(expense_id: int):
    login_required()
    exp = EXPENSES.get(expense_id)
    if exp is None:
        abort(404)
    # TODO(防御)3: 承認ボタンは上長の画面にしか表示していませんが、API 自体は誰が呼んでも承認できます。
    #              ボタンを隠すのは「見た目」だけで、アクセス制御にはなりません。
    #              can_approve(g.user, exp) が False なら abort(403) してください。
    with _lock:
        exp["status"] = "承認済み"
        exp["approver"] = g.user["id"]
    return jsonify(id=exp["id"], status=exp["status"], approver=g.user["username"])


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
