"""SSRF(サーバーサイドリクエストフォージェリ)演習ラボ: 模範解答

⚠️ ネタバレ注意。app.py の TODO(防御) 3か所を修正した版です。
   使い方: cp labs/07-ssrf/solution/app.py labs/07-ssrf/app.py

構成(docker-compose.yml):
   このアプリ(リンク共有ボード)は、外から 127.0.0.1:8007 で開けます。
   同じ Docker の内部ネットワークに、外からは直接開けない2つのサーバーがあります。
     - wiki.internal:8080   社内 Wiki
     - metadata.internal    クラウドのメタデータサービス(を模したもの)
"""

import html
import ipaddress
import re
import socket
import threading
from datetime import datetime
from urllib.parse import urljoin, urlparse

import requests
from flask import Flask, abort, redirect, render_template, request

app = Flask(__name__)

MAX_BYTES = 100_000  # 取得するページの大きさの上限
TIMEOUT = 3  # 秒
MAX_REDIRECTS = 3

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
def is_allowed_url(url: str) -> str | None:
    """接続してよい URL なら None、だめなら理由のメッセージを返す。"""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return "http:// か https:// で始まる URL を入力してください。"
    # 防御1: 「禁止する宛先」を並べるのではなく、「許す宛先」の条件を決める(許可リストの考え方)。
    #        ホスト名を実際の IP アドレスに解決し、インターネット上の普通のアドレスだけを許す。
    #        127.0.0.1・社内(10.x / 172.16〜31.x / 192.168.x)・169.254.x などはすべて拒否される
    try:
        port = parsed.port
    except ValueError:
        return "URL のポート番号が正しくありません。"
    if port not in (None, 80, 443):
        return "ポート 80 / 443 以外には接続できません。"
    try:
        infos = socket.getaddrinfo(parsed.hostname, port or 443, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return "ホスト名を解決できませんでした。"
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global:
            # どの内部アドレスだったかは、攻撃者のヒントになるので表示しない
            return "社内・内部のアドレスには接続できません。"
    return None


class FetchError(Exception):
    pass


def fetch(url: str) -> requests.Response:
    """URL のページを取得する。"""
    # 防御2: リダイレクトを自動でたどらず、行き先を毎回確かめ直してから進む
    for _ in range(MAX_REDIRECTS + 1):
        res = requests.get(
            url,
            timeout=TIMEOUT,
            allow_redirects=False,
            stream=True,
            headers={"User-Agent": "A12-LinkPreview/1.0"},
        )
        if not res.is_redirect:
            return res
        res.close()
        url = urljoin(url, res.headers["Location"])
        error = is_allowed_url(url)
        if error:
            raise FetchError(f"リダイレクト先に接続できません: {error}")
    raise FetchError("リダイレクトが多すぎます。")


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
        # おまけ: 接続できなかった理由(接続拒否・タイムアウトなど)を詳しく見せると、
        #         内部のポートの開き具合を探る手がかりになるので、利用者には一般的な文言だけを返す
        app.logger.warning("プレビューの取得に失敗: %s: %s", url, e)
        preview["error"] = "ページを取得できませんでした。"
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
    # 防御3: ボードに投稿された URL にだけ転送する(オープンリダイレクトをなくす)
    with _lock:
        known = any(p["url"] == url and not p["error"] for p in POSTS)
    if not known:
        abort(400)
    return redirect(url, code=302)


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
