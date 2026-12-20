"""SSRF ラボの「裏ステージ」(リンク共有ボード v2 — 甘い URL フィルターを突く)

⚠️ このファイルには意図的に脆弱性があります。localhost でのみ起動してください。

本編(app.py)の事件を受けて、開発者は URL のチェックを「強化した」つもりです。
内部サーバー(wiki.internal / metadata.internal)は本編と同じものを使います。
- 裏課題1: /ura/preview … 承認済みドメインの許可リストを「文字列に含むか」で判定(ユーザー情報 @ で回避)
- 裏課題2: /ura/monitor … 内部ホストの拒否リストをホスト名の完全一致で判定(末尾ドットで回避)
"""

from urllib.parse import urlparse

import requests
from flask import Blueprint, render_template, request

import app as board

bp = Blueprint("ura", __name__, url_prefix="/ura")

# 承認済みの参照先(裏課題1)。本来は「解決したホスト名がこの集合に含まれるか」で見るべき。
APPROVED_DOMAINS = ["owasp.org", "ipa.go.jp", "mozilla.org", "a12.example"]

# 接続を禁止する内部ホスト(裏課題2)。本編の反省で wiki.internal も足した。
BLOCKED_HOSTS = {"metadata.internal", "169.254.169.254", "wiki.internal", "127.0.0.1", "localhost", "10.0.12.7"}


def _scheme_ok(parsed) -> bool:
    return parsed.scheme in ("http", "https") and bool(parsed.hostname)


def allow_preview(url: str) -> str | None:
    """裏課題1 のチェック。承認済みドメインを含む URL だけを許可する(つもり)。"""
    parsed = urlparse(url)
    if not _scheme_ok(parsed):
        return "http:// か https:// で始まる URL を入力してください。"
    # 脆弱: URL 文字列に承認済みドメインが「含まれるか」だけを見ている。
    #       解決先のホスト名は確かめていないので、ユーザー情報(user@host)などで欺ける。
    if not any(domain in url for domain in APPROVED_DOMAINS):
        return "承認済みのドメイン(owasp.org, ipa.go.jp など)を含む URL だけを共有できます。"
    return None


def allow_monitor(url: str) -> str | None:
    """裏課題2 のチェック。内部ホストへの接続を拒否する(つもり)。"""
    parsed = urlparse(url)
    if not _scheme_ok(parsed):
        return "http:// か https:// で始まる URL を入力してください。"
    # 脆弱: ホスト名の「完全一致」で拒否している。正規化していないので、末尾にドットを
    #       付けるなどの別表記で DNS は同じ宛先に解決されるのに、一致から外れてすり抜ける。
    if parsed.hostname in BLOCKED_HOSTS:
        return f"{parsed.hostname} への接続は禁止されています。"
    return None


def make_preview(url: str, check) -> dict:
    preview = {"url": url, "title": "", "description": "", "raw": None, "error": None}
    error = check(url)
    if error:
        preview["error"] = error
        return preview
    try:
        res = board.fetch(url)
        text = board.read_text(res)
    except requests.RequestException as e:
        preview["error"] = f"取得できませんでした: {e}"
        return preview
    preview["title"] = board.extract(text, r"<title[^>]*>(.*?)</title>")
    preview["description"] = board.extract(text, r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']')
    preview["raw"] = f"HTTP {res.status_code}\n\n{text[:3000]}"
    return preview


@bp.route("/")
def index():
    return render_template("ura/index.html")


@bp.route("/preview", methods=["GET", "POST"])
def preview():
    result = None
    url = request.values.get("url", "").strip()[:500]
    if request.method == "POST" and url:
        result = make_preview(url, allow_preview)
    return render_template("ura/preview.html", url=url, result=result)


@bp.route("/monitor", methods=["GET", "POST"])
def monitor():
    result = None
    url = request.values.get("url", "").strip()[:500]
    if request.method == "POST" and url:
        result = make_preview(url, allow_monitor)
    return render_template("ura/monitor.html", url=url, result=result)
