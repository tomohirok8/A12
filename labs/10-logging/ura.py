"""裏ステージ「ログは語る、でも嘘もつく」(ログと監視・上級編)

本編(ブルーチーム=守る側)のつづきです。今度のログには2つの落とし穴があります。

  - 裏課題1: 攻撃者がユーザー名欄に改行を入れ、「にせのログ行」を書き足して、
             無実のアカウントを犯人に仕立てています(ログインジェクション)。
             本物の攻撃元・乗っ取られたアカウントを見抜きます。
  - 裏課題2: 1つのIPあたりの失敗回数で見張る監視では見逃す「分散パスワードスプレー」。
             多数のIPから1回ずつ試す攻撃を、共通の痕跡から見つけます。

⚠️ 本編と同じく学習専用(127.0.0.1)。app.py には手を加えていません。
"""

import os

from flask import Blueprint, render_template, request

from app import FLAG_DIR, require_role

ura = Blueprint("ura", __name__, url_prefix="/ura")

URA_LOG = os.environ.get("URA_INCIDENT_LOG", "/srv/teamdesk/ura-incident.log")


def _flag(name: str) -> str:
    with open(os.path.join(FLAG_DIR, name), encoding="utf-8") as f:
        return f.read().strip()


@ura.route("/", methods=["GET"])
def index():
    require_role("analyst", "admin")
    return render_template("ura.html", forge=None, spray=None)


@ura.route("/log")
def log():
    require_role("analyst", "admin")
    with open(URA_LOG, encoding="utf-8") as f:
        return f.read(), 200, {"Content-Type": "text/plain; charset=utf-8"}


@ura.route("/forge", methods=["POST"])
def forge():
    """裏課題1: にせの行を見抜いて、本当の攻撃元と被害アカウントを報告する。"""
    require_role("analyst", "admin")
    ip = request.form.get("ip", "").strip()
    account = request.form.get("account", "").strip().lower()
    technique = request.form.get("technique", "")
    wrong = []
    if ip != "198.51.100.23":
        wrong.append("本当の攻撃元 IP(にせの行の IP ではありません)")
    if account != "kimura":
        wrong.append("本当に乗っ取られたアカウント(にせの行で名指しされた人ではありません)")
    if technique != "injection":
        wrong.append("にせの行を書き足した手口")
    forge = {"ok": not wrong, "wrong": wrong, "flag": _flag("ura-injection-flag.txt") if not wrong else None}
    return render_template("ura.html", forge=forge, spray=None)


@ura.route("/spray", methods=["POST"])
def spray():
    """裏課題2: しきい値では検知できない分散スプレーを、共通の痕跡から見つける。"""
    require_role("analyst", "admin")
    ua = request.form.get("ua", "").strip()
    account = request.form.get("account", "").strip().lower()
    ip_count = request.form.get("ip_count", "").strip()
    wrong = []
    if ua != "StealthProbe/2.0":
        wrong.append("全部の攻撃リクエストに共通していた User-Agent")
    if account != "yamada":
        wrong.append("最終的にログインに成功したアカウント")
    if ip_count != "12":
        wrong.append("攻撃に使われた別々の IP の数")
    spray = {"ok": not wrong, "wrong": wrong, "flag": _flag("ura-spray-flag.txt") if not wrong else None}
    return render_template("ura.html", forge=None, spray=spray)
