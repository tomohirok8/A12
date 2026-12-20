"""裏ステージ「シェルを消しても残る穴」(OS コマンドインジェクション・上級編)

本編では、文字列で組み立てたコマンドを shell=True で動かしたことが原因でした。
「だったらシェルを使わずに、引数をリスト渡しすれば安全だろう」——この裏ステージは、
その思い込みが崩れる 2 つの経路を体験します。

⚠️ 本編と同じく、これは意図的に脆弱なラボです。127.0.0.1 からの学習専用で、
   外部に公開しないでください。app.py(本編・防御編)には手を加えていません。
"""

import shlex
import subprocess

from flask import Blueprint, render_template, request

ura = Blueprint("ura", __name__, url_prefix="/ura")

# 本編と同じく、長時間かかる処理は打ち切ります。
TIMEOUT = 8

# 裏課題1・2で読み出す対象(Dockerfile で配置。ローカル検証では環境変数で差し替え可)。
import os

ADMIN_FILE = os.environ.get("URA_ADMIN_FILE", "/opt/netdiag/admin.txt")
BACKUP_FLAG_FILE = os.environ.get("URA_BACKUP_FILE", "/opt/netdiag/backup.txt")

# 記号ブロックリスト(開発者が「これで安全」と思い込んで足したもの)。
# ——リスト渡しではシェルを経由しないので、そもそも意味がありません(おとり)。
_BLOCKED = (";", "&", "|", "`", "$(", "${", ">", "<", "\n")


def _run(cmd: list[str]) -> tuple[int, str]:
    """コマンドをリスト渡し(shell=False)で実行し、終了コードと出力を返します。"""
    try:
        done = subprocess.run(
            cmd,
            shell=False,  # ← 本編と違い、シェルは使っていません
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return 124, "(時間切れで打ち切りました)"
    except FileNotFoundError:
        return 127, "(コマンドが見つかりません)"
    out = (done.stdout or "") + (done.stderr or "")
    return done.returncode, out.strip()


@ura.route("/", methods=["GET"])
def index():
    return render_template("ura.html", tab="index")


@ura.route("/fetch", methods=["GET", "POST"])
def fetch():
    """裏課題1: URL ヘルスチェック(本文つき)。

    curl をリスト渡しで呼ぶので、本編の `;` や `$( )` は効きません(試してみてください)。
    ——けれど「どんな URL を渡すか」は何も絞っていません。
    """
    result = None
    if request.method == "POST":
        url = (request.form.get("url") or "").strip()
        if not url:
            result = {"error": "URL を入力してください。"}
        elif any(b in url for b in _BLOCKED):
            # おとりのブロックリスト。シェルを使っていないので本当は無意味です。
            result = {"error": "使用できない記号が含まれています。", "url": url}
        else:
            code, out = _run(["curl", "-sS", "--max-time", "5", url])
            result = {"url": url, "code": code, "out": out}
    return render_template("ura.html", tab="fetch", result=result)


@ura.route("/backup", methods=["GET", "POST"])
def backup():
    """裏課題2: 指定したファイルをまとめてバックアップ(tar)。

    こちらもリスト渡しで tar を呼ぶので、シェルの記号は効きません。
    ——けれど渡された文字列をそのまま tar の引数に並べていて、オプションとの境目
    (`--`)を置いていません。
    """
    result = None
    if request.method == "POST":
        paths = (request.form.get("paths") or "").strip()
        if not paths:
            result = {"error": "バックアップするパスを入力してください。"}
        elif any(b in paths for b in _BLOCKED):
            result = {"error": "使用できない記号が含まれています。", "paths": paths}
        else:
            # paths を空白で分割して、そのまま tar の引数に足します(-- を置いていない)。
            cmd = ["tar", "-cf", "/tmp/ura-backup.tar", "-C", "/", "etc/hostname"]
            cmd += shlex.split(paths)
            code, out = _run(cmd)
            result = {"paths": paths, "code": code, "out": out}
    return render_template("ura.html", tab="backup", result=result)
