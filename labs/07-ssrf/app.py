"""SSRF(サーバーサイドリクエストフォージェリ)演習ラボ(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください

防御編では、このファイルの「TODO(防御)」と書かれた3か所を修正します。

構成(docker-compose.yml):
   このアプリ(リンク共有ボード)は、外から 127.0.0.1:8007 で開けます。
   同じ Docker の内部ネットワークに、外からは直接開けない2つのサーバーがあります。
     - wiki.internal:8080   社内 Wiki
     - metadata.internal    クラウドのメタデータサービス(を模したもの)
"""

import html
import ipaddress  # noqa: F401  (防御編で使います)
import re
import socket  # noqa: F401  (防御編で使います)
import threading
from datetime import datetime
from urllib.parse import urljoin, urlparse  # noqa: F401  (urljoin は防御編で使います)

import requests
from flask import Flask, abort, redirect, render_template, request

app = Flask(__name__)

MAX_BYTES = 100_000  # 取得するページの大きさの上限
TIMEOUT = 3  # 秒
MAX_REDIRECTS = 3  # 防御編で使います

# ---------------------------------------------------------------------------
# データ(起動のたびに初期化されます)
# ---------------------------------------------------------------------------
_lock = threading.Lock()
POSTS: list[dict] = [
    {
        "id": 2,
        "author": "総務 佐藤",
        "url": "https://www.ipa.go.jp/security/",
        "title": "情報セキュリティ | IPA 独立行政法人 情報処理推進機構",
        "description": "情報セキュリティに関する注意喚起や、安全なウェブサイトの作り方などの資料。",
        "raw": None,
        "error": None,
        "at": "09:12",
    },
    {
        "id": 1,
        "author": "開発部 アリス",
        "url": "https://owasp.org/Top10/",
        "title": "OWASP Top 10",
        "description": "Web アプリケーションの代表的なセキュリティリスク 10 項目。",
        "raw": None,
        "error": None,
        "at": "08:47",
    },
]
_next_id = 3


# ---------------------------------------------------------------------------
# URL の確認
# ---------------------------------------------------------------------------
# 去年の監査で「クラウドのメタデータサービスに接続できるのは危ない」と指摘されたので、
# メタデータサービスだけはブロックしています。
BLOCKED_HOSTS = ["169.254.169.254", "metadata.internal"]


def is_allowed_url(url: str) -> str | None:
    """接続してよい URL なら None、だめなら理由のメッセージを返す。"""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return "http:// か https:// で始まる URL を入力してください。"
    # TODO(防御)1: 「危ない宛先」を列挙して禁止する方式(ブロックリスト)では、
    #              列挙し漏れた社内のサーバー(wiki.internal など)にはそのまま接続できてしまいます。
    #              ホスト名を IP アドレスに解決し(socket.getaddrinfo)、その IP アドレスが
    #              インターネット上の普通のアドレス(ipaddress.ip_address(...).is_global)でなければ
    #              拒否してください。127.0.0.1(このサーバー自身)、10.x / 172.16〜31.x / 192.168.x(社内)、
    #              169.254.x(メタデータサービス)などが拒否されます。
    #              ついでに、ポートも 80 / 443(指定なし)だけに絞りましょう。
    if parsed.hostname in BLOCKED_HOSTS:
        return f"{parsed.hostname} への接続は禁止されています。"
    return None


class FetchError(Exception):
    pass


def fetch(url: str) -> requests.Response:
    """URL のページを取得する。"""
    # TODO(防御)2: allow_redirects=True だと、リダイレクト先(Location)を「確認なしで」たどってしまいます。
    #              最初の URL が確認を通っても、その先が metadata.internal なら素通りです。
    #              allow_redirects=False にし、リダイレクトのたびに、行き先(urljoin(url, Location))を
    #              is_allowed_url() で確かめ直してから進んでください(最大 MAX_REDIRECTS 回まで)。
    return requests.get(
        url,
        timeout=TIMEOUT,
        allow_redirects=True,
        stream=True,
        headers={"User-Agent": "A12-LinkPreview/1.0"},
    )


def read_text(res: requests.Response) -> str:
    data = res.raw.read(MAX_BYTES, decode_content=True)
    res.close()
    return data.decode(res.encoding or "utf-8", "replace")


def extract(text: str, pattern: str) -> str:
    m = re.search(pattern, text, re.I | re.S)
    return html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()[:120] if m else ""


def make_preview(url: str) -> dict:
    """URL を取得して、プレビュー(タイトル・説明・取得した内容)を作る。"""
    preview = {"url": url, "title": "", "description": "", "raw": None, "error": None}
    error = is_allowed_url(url)
    if error:
        preview["error"] = error
        return preview
    try:
        res = fetch(url)
        text = read_text(res)
    except requests.RequestException as e:
        # 接続できなかった理由をそのまま表示します(原因調査に便利なので…)
        preview["error"] = f"取得できませんでした: {e}"
        return preview
    except FetchError as e:
        preview["error"] = str(e)
        return preview
    preview["title"] = extract(text, r"<title[^>]*>(.*?)</title>")
    preview["description"] = extract(text, r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']')
    # タイトルが取れなかったときのために、取得した内容の先頭も表示します
    preview["raw"] = f"HTTP {res.status_code}\n\n{text[:3000]}"
    return preview


# ---------------------------------------------------------------------------
# 画面
# ---------------------------------------------------------------------------
@app.route("/", methods=["GET", "POST"])
def index():
    global _next_id
    if request.method == "POST":
        url = request.form.get("url", "").strip()[:500]
        author = request.form.get("author", "").strip()[:20] or "名無し"
        if url:
            post = {**make_preview(url), "author": author, "at": datetime.now().strftime("%H:%M")}
            with _lock:
                post["id"] = _next_id
                _next_id += 1
                POSTS.insert(0, post)
            return redirect(f"/#post-{post['id']}", code=303)
    with _lock:
        posts = list(POSTS)
    return render_template("index.html", posts=posts)


@app.route("/go")
def go():
    """ボードのリンクは、ここを経由して外部のページへ移動する(どのリンクが読まれたかをログに残すため)。"""
    url = request.args.get("url", "")
    app.logger.info("リンクのクリック: %s", url)
    # TODO(防御)3: どんな URL にでも転送してしまう「オープンリダイレクト」です。
    #              攻撃者は http://127.0.0.1:8007/go?url=<好きな URL> を、確認を通る「踏み台」に使えます。
    #              ボードに投稿された URL(POSTS の url)だけに転送し、それ以外は abort(400) してください。
    if not url:
        abort(400)
    return redirect(url, code=302)


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
