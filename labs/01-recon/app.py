"""偵察と情報収集 演習ラボ(わざと情報を出しすぎているアプリ)

⚠️ このアプリには意図的に不備があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

架空の会社「株式会社ヤマネコ物産」のコーポレートサイトです。
あなたはこの会社から書面で依頼を受けた診断担当として、公開されている情報だけを手がかりに
  課題1: 公開してはいけない「隠しページ」を見つけます
  課題2: サイトを動かしているソフトウェアとバージョン、裏にあるデータベースを突き止めて報告します

防御編では、このファイルと templates/base.html の「TODO(防御)」と書かれた箇所を修正します。
"""

import os
import traceback

from flask import Flask, Response, jsonify, render_template, request

app = Flask(__name__)
# templates/ を書き換えたら、再起動しなくてもすぐ反映されるようにします(防御編で使います)
app.config["TEMPLATES_AUTO_RELOAD"] = True
# JSON の日本語を \uXXXX にせず、そのまま返します
app.json.ensure_ascii = False

SITE_URL = "http://127.0.0.1:8001"
FLAG_DIR = os.environ.get("FLAG_DIR", "/opt/recon")

# サイトを動かしている(架空の)CMS と、裏にある(架空の)データベース。
# 実際にはデータベースにはつながっておらず、商品データはこのファイルの中にあります。
CMS_NAME = "Mikan CMS"
CMS_VERSION = "2.3.1"
DB_ENGINE = "PostgreSQL 13.4"
DB_HOST = "db01.yamaneko.internal"
DATABASE_URL = f"postgresql://shop_app:********@{DB_HOST}:5432/shop"

PRODUCTS = {
    1: {"id": 1, "name": "ヤマネコ印の缶詰(さば味噌)", "price": 380},
    2: {"id": 2, "name": "ヤマネコ印の缶詰(いわし)", "price": 350},
    3: {"id": 3, "name": "山の木の実ミックス", "price": 980},
    4: {"id": 4, "name": "ヤマネコ物産 オリジナル手ぬぐい", "price": 1200},
}


@app.context_processor
def site_info():
    return {"cms_name": CMS_NAME, "cms_version": CMS_VERSION}


# ---------------------------------------------------------------------------
# TODO(防御)1: すべての応答の HTTP ヘッダーに、ソフトウェアの名前とバージョンが出ています。
#   - X-Powered-By: Mikan CMS/2.3.1      ← このアプリが付けています
#   - Server: Werkzeug/3.x Python/3.13.x ← Web サーバー(Werkzeug)が付けています
#   バージョンが分かると、攻撃者はそのバージョンの既知の脆弱性をすぐに調べられます。
#   X-Powered-By は付けないようにし、Server は名前もバージョンも出さない値にしましょう。
#   (ヒント: Werkzeug の Server ヘッダーは、次の 2 つの値をつないで作られます)
#       from werkzeug.serving import WSGIRequestHandler
#       WSGIRequestHandler.server_version  … "Werkzeug/3.x"
#       WSGIRequestHandler.sys_version     … "Python/3.13.x"
# ---------------------------------------------------------------------------
@app.after_request
def add_headers(resp):
    resp.headers["X-Powered-By"] = f"{CMS_NAME}/{CMS_VERSION}"
    return resp


# ---------------------------------------------------------------------------
# 公開ページ
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/recruit")
def recruit():
    return render_template("recruit.html")


@app.route("/products")
def products():
    return render_template("products.html", products=PRODUCTS.values())


@app.route("/sitemap.xml")
def sitemap():
    pages = ["/", "/about", "/products", "/recruit"]
    urls = "".join(f"  <url><loc>{SITE_URL}{p}</loc></url>\n" for p in pages)
    xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'
    return Response(xml, mimetype="application/xml")


@app.route("/admin")
def admin():
    """管理画面(社内ネットワークからだけ開ける、という想定。このラボではいつも拒否します)。"""
    return render_template("message.html", title="403 Forbidden",
                           message="管理画面は社内ネットワークからのみ利用できます。"), 403


# ---------------------------------------------------------------------------
# TODO(防御)3: 開発中のメモ(/dev-notes/)が、誰でも開ける状態で残っています。
#   しかも robots.txt に「検索エンジンは見ないで」と書いたせいで、かえって場所を教えています。
#   robots.txt は「お願い」であって、アクセスを止める仕組みではありません。
#   公開してはいけないページは、ルートごと消し(404 にする)、robots.txt からも消しましょう。
# ---------------------------------------------------------------------------
ROBOTS_TXT = f"""User-agent: *
Disallow: /dev-notes/
Disallow: /admin
Sitemap: {SITE_URL}/sitemap.xml
"""


@app.route("/robots.txt")
def robots():
    return Response(ROBOTS_TXT, mimetype="text/plain")


@app.route("/dev-notes/")
def dev_notes():
    return render_template("dev_notes.html", flag=read_flag("notes-flag.txt"),
                           db_engine=DB_ENGINE)


# ---------------------------------------------------------------------------
# 商品 API
# ---------------------------------------------------------------------------
class InvalidTextRepresentation(Exception):
    """PostgreSQL の「数値の列に数値でない値を入れた」エラーを、それらしくまねたもの。"""


def find_product(raw_id: str) -> dict | None:
    """商品をデータベースから探す(このラボではデータベースの代わりに PRODUCTS を使います)。"""
    sql = f"SELECT id, name, price FROM products WHERE id = '{raw_id}'"
    if not raw_id.isdigit():
        raise InvalidTextRepresentation(
            f'invalid input syntax for type integer: "{raw_id}"\n'
            f"QUERY: {sql}\n"
            f"CONNECTION: {DATABASE_URL}"
        )
    return PRODUCTS.get(int(raw_id))


@app.route("/api/products")
def api_products():
    raw_id = request.args.get("id", "")
    try:
        product = find_product(raw_id)
    except Exception:
        # TODO(防御)2: エラーの詳しい情報(スタックトレース、SQL、データベースの接続先、
        #              ソフトウェアのバージョン)を、そのまま利用者に返しています(デバッグ表示のまま)。
        #              利用者には「入力が正しくありません」のような短いメッセージと 400 だけを返し、
        #              詳しい情報はサーバーのログ(app.logger)にだけ残しましょう。
        return render_template(
            "debug_error.html",
            trace=traceback.format_exc(),
            settings={
                "DEBUG": "True",
                "CMS": f"{CMS_NAME} {CMS_VERSION}",
                "DB_ENGINE": DB_ENGINE,
                "DB_HOST": DB_HOST,
                "DATABASE_URL": DATABASE_URL,
                "APP_ROOT": os.path.dirname(os.path.abspath(__file__)),
            },
        ), 500
    if product is None:
        return jsonify({"error": "商品が見つかりません"}), 404
    return jsonify(product)


# ---------------------------------------------------------------------------
# 演習用: 偵察レポートの提出(この画面は診断の対象ではありません)
# ---------------------------------------------------------------------------
def read_flag(name: str) -> str:
    with open(os.path.join(FLAG_DIR, name), encoding="utf-8") as f:
        return f.read().strip()


@app.route("/report", methods=["GET", "POST"])
def report():
    """課題2: 調べた構成を報告する。"""
    result = None
    if request.method == "POST":
        cms = "".join(request.form.get("cms", "").lower().split())
        db = request.form.get("db", "")
        dbhost = request.form.get("dbhost", "").strip().lower().rstrip(".")
        wrong = []
        if "mikan" not in cms or "2.3.1" not in cms:
            wrong.append("CMS の名前とバージョン")
        if db != "postgresql":
            wrong.append("データベースの製品")
        if dbhost != DB_HOST:
            wrong.append("データベースサーバーのホスト名")
        result = {"ok": not wrong, "wrong": wrong, "flag": read_flag("report-flag.txt") if not wrong else None}
    return render_template("report.html", result=result)


@app.errorhandler(404)
def not_found(_e):
    return render_template("message.html", title="404 Not Found", message="ページが見つかりません。"), 404


@app.route("/healthz")
def healthz():
    return "ok"
