"""アクセス制御ラボの「裏ステージ」(わざと脆弱に作った人事ポータル)

⚠️ このファイルには意図的に脆弱性があります。localhost でのみ起動してください。

本編(app.py)とは別のユーザー・別のログイン状態で動きます。
本編は「他人の“もの”を見る/操作する(オブジェクト単位の IDOR)」でした。
裏ステージは、アクセス制御の弱点のうち別の2種類を扱います。
- 裏課題1: /ura/api/profile  … 更新 API が受け取ったキーを無条件に適用(マスアサインメント)
- 裏課題2: /ura/api/salaries … 画面に出していないだけで、権限チェックのない管理機能(強制ブラウジング)
"""

import secrets
import threading

from flask import Blueprint, abort, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ura_flags import FLAG_FUNC, FLAG_MASS

bp = Blueprint("ura", __name__, url_prefix="/ura")

# role: employee(一般社員)/ manager(上長)/ exec(役員)
_URA_USERS = [
    {"id": 101, "username": "carol", "name": "総務部 キャロル", "dept": "総務部", "role": "employee", "salary": 4200000, "pw": "carol-password"},
    {"id": 102, "username": "dave", "name": "開発部 デイブ", "dept": "開発部", "role": "employee", "salary": 5400000, "pw": secrets.token_urlsafe(18)},
    {"id": 103, "username": "erika", "name": "人事部 エリカ", "dept": "人事部", "role": "manager", "salary": 7200000, "pw": secrets.token_urlsafe(18)},
    {"id": 1, "username": "shacho", "name": "社長 山田", "dept": "経営", "role": "exec", "salary": 24000000, "pw": secrets.token_urlsafe(24)},
]
URA_USERS = {u["id"]: dict(u) for u in _URA_USERS}
for u in URA_USERS.values():
    u["hash"] = generate_password_hash(u.pop("pw"))
URA_BY_NAME = {u["username"]: u for u in URA_USERS.values()}

_lock = threading.Lock()

# 更新 API で、本来クライアントが触ってよいのはこの2つだけ(裏課題1の防御の答え)
ALLOWED_PROFILE_FIELDS = {"name", "dept"}


def ura_user():
    uid = session.get("ura_uid")
    return URA_USERS.get(uid) if uid else None


@bp.app_context_processor
def _inject():
    return {"me": ura_user()}


def login_required():
    if ura_user() is None:
        abort(401)


@bp.errorhandler(401)
def _unauth(_e):
    if request.path.startswith("/ura/api/"):
        return jsonify(error="ログインしてください"), 401
    return redirect(url_for("ura.login"))


@bp.route("/")
def index():
    return render_template("ura/index.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = URA_BY_NAME.get(request.form.get("username", "").strip())
        if user and check_password_hash(user["hash"], request.form.get("password", "")):
            session["ura_uid"] = user["id"]
            return redirect(url_for("ura.profile"))
        error = "ユーザー名またはパスワードが違います。"
    return render_template("ura/login.html", error=error)


@bp.route("/logout")
def logout():
    session.pop("ura_uid", None)
    return redirect(url_for("ura.index"))


@bp.route("/profile")
def profile():
    login_required()
    me = ura_user()
    # 役員(exec)だけが見られる「役員メモ」。昇格できればフラグが見える(裏課題1)
    exec_memo = FLAG_MASS if me["role"] == "exec" else None
    return render_template("ura/profile.html", me=me, exec_memo=exec_memo)


@bp.route("/api/me")
def api_me():
    login_required()
    me = ura_user()
    return jsonify({k: me[k] for k in ("id", "username", "name", "dept", "role")})


@bp.route("/api/profile", methods=["POST"])
def api_profile():
    login_required()
    me = ura_user()
    data = request.get_json(silent=True)
    if data is None:
        data = request.form.to_dict()
    # 脆弱: 受け取ったキーをそのまま適用している。role など、画面のフォームにない項目まで書き換えられる。
    with _lock:
        for key, value in data.items():
            if key in ("id", "username", "hash"):
                continue  # ここだけは守っているつもり
            me[key] = value
    return jsonify({k: me[k] for k in ("id", "username", "name", "dept", "role")})


# 管理機能: 全社員の給与一覧(人事・役員向けのつもり)。
# 画面のナビには出していないが、ログインさえしていれば誰でも呼べてしまう(裏課題2)。
@bp.route("/api/salaries")
def api_salaries():
    login_required()
    # 脆弱: role をまったく確認していない(本来は exec/manager だけに許すべき)
    with _lock:
        rows = [{"name": u["name"], "dept": u["dept"], "role": u["role"], "salary": u["salary"]} for u in URA_USERS.values()]
    return jsonify(note=f"社外秘・人事部管理用。 {FLAG_FUNC}", salaries=rows)


@bp.route("/healthz-ura")
def healthz():
    return {"status": "ok"}
