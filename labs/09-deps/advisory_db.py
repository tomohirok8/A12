"""模擬の脆弱性データベース(http://127.0.0.1:8019)

本物の NVD・JVN・GitHub Advisory Database・OSV のような「既知の脆弱性の情報」を調べるサイトの代わりです。
このラボは手元で完結させるため、データ(advisories.json)はすべて架空のパッケージと架空の脆弱性です。
このサイトはわざと脆弱にはしていません。攻撃の対象ではありません。
"""

from flask import Flask, abort, render_template, request

from audit import is_affected, load_advisories, parse_version

app = Flask(__name__, template_folder="db_templates")


@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    version = request.args.get("version", "").strip()
    advisories = load_advisories()
    if q:
        words = q.lower().split()
        advisories = [
            a
            for a in advisories
            if all(w in f"{a['package']} {a['id']} {a['title']} {a['summary']}".lower() for w in words)
        ]
    version_error = None
    if version:
        try:
            parse_version(version)
            for a in advisories:
                a["applies"] = is_affected(version, a["affected"])
        except ValueError:
            version_error = "バージョンは 1.2.3 のように数字と「.」で入力してください。"
    return render_template("db_index.html", advisories=advisories, q=q, version=version, version_error=version_error)


@app.route("/advisories/<adv_id>")
def detail(adv_id):
    for adv in load_advisories():
        if adv["id"] == adv_id:
            return render_template("db_detail.html", adv=adv)
    abort(404)


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
