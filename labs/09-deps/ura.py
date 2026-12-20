"""裏ステージ「見落とした依存」(脆弱な依存ライブラリ・上級編)

本編では、使っているライブラリ(safefiles 1.2.0 / minijwt 0.9.1)自体の脆弱性でした。
この裏ステージは、もう一歩ふみこみます。

  - 裏課題1: 「安全」をうたうローダー a12-yamlsafe 0.6.0 が、信頼できない設定の
             «!include» タグを勝手に解決し、サーバー上のファイルを読み出してしまう。
  - 裏課題2: その危険なタグの実体は、yamlsafe が裏で使う依存ライブラリ a12-tagkit に
             ある(推移的依存)。«!env» で環境変数のトークンが漏れる。
             yamlsafe を直しても、tagkit を上げ忘れると穴は残ります。

⚠️ 本編と同じく意図的に脆弱なラボです。127.0.0.1 からの学習専用。app.py には手を加えていません。
"""

from importlib import metadata

import yamlsafe
from flask import Blueprint, render_template, request

ura = Blueprint("ura", __name__, url_prefix="/ura")

# このページで使っている「部品(依存ライブラリ)」。
# 本編と同じ流れで、バージョンを模擬脆弱性DB(http://127.0.0.1:8019)で調べられます。
COMPONENTS = ["a12-yamlsafe", "a12-tagkit"]


def _version_of(dist: str) -> str:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return "?"


def _components():
    return [{"name": n, "version": _version_of(n)} for n in COMPONENTS]


@ura.route("/", methods=["GET"])
def index():
    return render_template("ura.html", components=_components(), result=None, profile="")


@ura.route("/profile", methods=["GET", "POST"])
def profile():
    """プロファイル(設定)の読み込み。yamlsafe.load で安全に読んでいる(つもり)。"""
    result = None
    profile_text = (
        request.form.get("profile")
        if request.method == "POST"
        else "theme: dark\nlang: ja\nnotify: true"
    ) or ""
    if request.method == "POST":
        try:
            # 「safe」を名乗るローダーに任せているので安全だと思っている。
            data = yamlsafe.load(profile_text)
            result = {"ok": True, "data": data}
        except Exception as e:  # noqa: BLE001  学習用に理由をそのまま見せる
            result = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return render_template("ura.html", components=_components(), result=result, profile=profile_text)
