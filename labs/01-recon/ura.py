"""裏ステージ「置き忘れた裏口」(偵察と情報収集・上級編)

本編では robots.txt・エラー表示・HTML コメントから情報を集めました。この裏ステージは、
実務の偵察でよく見つかる2つの「置き忘れ」を体験します。

  - 裏課題1: 公開前のステージング環境に、環境設定のバックアップ(.env.bak)が置き忘れられている。
             よくあるファイル名を試す(ファイル名の推測)と、秘密ごと読めてしまう。
  - 裏課題2: 画面の JavaScript に、内部向け API のキーがそのまま書かれている。
             「クライアント側の秘密は秘密ではない」——そのキーで非公開の API を呼べてしまう。

⚠️ 本編と同じく学習専用(127.0.0.1)。app.py には手を加えていません。
"""

import os

from flask import Blueprint, Response, jsonify, render_template, request

ura = Blueprint("ura", __name__, url_prefix="/ura")

FLAG_DIR = os.environ.get("FLAG_DIR", "/opt/recon")

# 内部向け「メトリクス API」のキー。公開してはいけないが、app.js に書いてしまっている。
METRICS_KEY = "mk_7c3f9a2b1e8d"


def _flag(name: str) -> str:
    with open(os.path.join(FLAG_DIR, name), encoding="utf-8") as f:
        return f.read().strip()


@ura.route("/")
def index():
    return render_template("ura.html")


# 裏課題1: 公開前のステージングに置き忘れられた環境設定のバックアップ。
# よくあるファイル名(.env / .env.bak / config.bak など)を試すと見つかる。
_ENV_BAK = f"""# ヤマネコ物産 ステージング環境設定(本番公開前のバックアップ)
# ※ go-live 前に消すこと(田中)— 消し忘れています
APP_ENV=staging
DEBUG=True
SECRET_KEY=stg-5b1d9c0a7e3f4a2b
DATABASE_URL=postgresql://shop_app:stg-Pa55w0rd!@db01.yamaneko.internal:5432/shop
# 社内メトリクス API 用のキー(画面の app.js も同じ値を使っています)
METRICS_API_KEY={METRICS_KEY}
# 置き忘れフラグ
RECON_URA_FLAG="""


@ura.route("/.env.bak")
def env_bak():
    body = _ENV_BAK + _flag("ura-env-flag.txt") + "\n"
    return Response(body, mimetype="text/plain; charset=utf-8")


# 裏課題2: 画面の JavaScript。内部向け API を、キーをそのまま埋め込んで呼んでいる。
_APP_JS = f"""// ヤマネコ物産 ステージング ダッシュボード
// TODO: 本番までに METRICS_API_KEY をサーバー側に移す(クライアントに置かない)
const METRICS_API_KEY = "{METRICS_KEY}";

async function loadMetrics() {{
  // 内部向けの非公開 API。ナビには出していないが、キーさえ合えば誰でも呼べてしまう。
  const res = await fetch(`/ura/api/metrics?key=${{METRICS_API_KEY}}`);
  const data = await res.json();
  document.getElementById("metrics").textContent = JSON.stringify(data, null, 2);
}}
document.addEventListener("DOMContentLoaded", loadMetrics);
"""


@ura.route("/static/app.js")
def app_js():
    return Response(_APP_JS, mimetype="application/javascript; charset=utf-8")


@ura.route("/api/metrics")
def api_metrics():
    """内部向けメトリクス API(ナビには出していない非公開エンドポイント)。"""
    key = request.args.get("key", "")
    if key != METRICS_KEY:
        return jsonify({"error": "invalid or missing key"}), 403
    return jsonify({
        "site": "yamaneko-staging",
        "visitors_today": 128,
        "note": "内部向けメトリクス。クライアントに置いたキーで保護したつもりだった。",
        "flag": _flag("ura-js-flag.txt"),
    })
