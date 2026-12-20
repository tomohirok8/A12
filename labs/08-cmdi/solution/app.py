"""OS コマンドインジェクション演習ラボ: 模範解答

⚠️ ネタバレ注意。app.py の TODO(防御) 3か所を修正した版です。
   使い方: cp labs/08-cmdi/solution/app.py labs/08-cmdi/app.py
"""

import ipaddress
import os
import re
import signal
import subprocess
import threading
import time
from datetime import datetime

from flask import Flask, abort, redirect, render_template, request, send_from_directory

app = Flask(__name__)

TIMEOUT = 10  # 秒。これより長くかかるコマンドは止めます
REPORT_DIR = "/tmp/reports"  # 診断レポートの保存先
os.makedirs(REPORT_DIR, exist_ok=True)

# 死活監視の結果を通知 API に送るためのトークン(環境変数で受け取ります)。
# ほかの処理から見えないように、受け取ったら環境変数からは消しておきます。
MONITOR_TOKEN = os.environ.pop("MONITOR_TOKEN", "")

# ---------------------------------------------------------------------------
# データ(起動のたびに初期化されます)
# ---------------------------------------------------------------------------
_lock = threading.Lock()
MONITOR_LOG: list[dict] = []


# ---------------------------------------------------------------------------
# コマンドの実行
# ---------------------------------------------------------------------------
def run_command(cmd, *, shell: bool = False, env: dict | None = None) -> tuple[int, str]:
    """コマンドを実行して (終了コード, 出力) を返す。

    cmd が文字列で shell=True ならシェル(/bin/sh)に渡し、リストならそのままプログラムを起動する。
    時間切れのときは、子プロセスもまとめて止める。
    """
    proc = subprocess.Popen(
        cmd,
        shell=shell,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )
    try:
        out, _ = proc.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        return -1, (out or "") + f"\n({TIMEOUT} 秒たっても終わらないので止めました)"
    return proc.returncode, out


# ホスト名の形: 英数字とハイフンからなるラベル(1〜63 文字、先頭と末尾はハイフン以外)を「.」でつないだもの
HOSTNAME_RE = re.compile(r"(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*")


def validate_host(host: str) -> str | None:
    """診断してよいホストなら None、だめなら理由のメッセージを返す。"""
    if not host:
        return "ホスト名か IP アドレスを入力してください。"
    # 防御2: 「禁止する記号」を並べるのではなく、「許す形」を決めて、それ以外はすべて拒否する(許可リスト)
    if len(host) > 253:
        return "長すぎます。"
    try:
        ipaddress.ip_address(host)
        return None  # 127.0.0.1 や ::1 のような IP アドレス
    except ValueError:
        pass
    if HOSTNAME_RE.fullmatch(host):
        return None  # localhost や example.com のようなホスト名
    # どこが悪かったかを細かく教えると、攻撃者のヒントになるので一般的な文言だけを返す
    return "ホスト名か IP アドレスの形で入力してください。"


def run_ping(host: str, count: int) -> tuple[int, str, str]:
    """ping を実行して (終了コード, 出力, 実行したコマンドの表示用文字列) を返す。"""
    # 防御1: シェルを通さず、プログラム名と引数を「リスト」で渡す。
    #        入力はどんな文字を含んでいても「ping への 1 つの引数」でしかなく、コマンドとして解釈されない。
    #        「--」は「ここから先はオプションではない」という印(念のため。validate_host でも「-」始まりは拒否済み)
    args = ["ping", "-c", str(count), "-W", "1", "--", host]
    code, out = run_command(args)
    return code, out, " ".join(args)


# ---------------------------------------------------------------------------
# 画面
# ---------------------------------------------------------------------------
@app.route("/", methods=["GET", "POST"])
def index():
    """ネットワーク診断(ping)。結果をそのまま表示する。"""
    result = None
    if request.method == "POST":
        host = request.form.get("host", "").strip()
        error = validate_host(host)
        if error:
            result = {"host": host, "error": error}
        else:
            code, out, command = run_ping(host, 2)
            result = {"host": host, "command": command, "output": out, "ok": code == 0}
            if request.form.get("save"):
                name = datetime.now().strftime("report-%Y%m%d-%H%M%S.txt")
                with open(os.path.join(REPORT_DIR, name), "w", encoding="utf-8") as f:
                    f.write(f"$ {command}\n{out}")
                result["report"] = name
    return render_template("index.html", result=result, reports=list_reports())


@app.route("/monitor", methods=["GET", "POST"])
def monitor():
    """死活監視。結果は「応答あり/なし」と所要時間だけを表示する(ping の出力は見せない)。"""
    if request.method == "POST":
        host = request.form.get("host", "").strip()
        entry = {"host": host, "at": datetime.now().strftime("%H:%M:%S"), "error": None, "ok": False, "elapsed": 0.0}
        # 防御3: 記号のブロックリストをやめ、ping 診断と同じ確認(許可リスト)と実行方法(シェルなし)にそろえる。
        #        トークンは ping には不要なので渡さない(最小権限: 子プロセスに秘密を引き継がない)
        error = validate_host(host)
        if error:
            entry["error"] = error
        else:
            start = time.monotonic()
            code, _, _ = run_ping(host, 1)
            entry["ok"] = code == 0
            entry["elapsed"] = time.monotonic() - start
        with _lock:
            MONITOR_LOG.insert(0, entry)
            del MONITOR_LOG[20:]
        return redirect("/monitor", code=303)
    with _lock:
        log = list(MONITOR_LOG)
    return render_template("monitor.html", log=log, token_set=bool(MONITOR_TOKEN))


def list_reports() -> list[str]:
    try:
        return sorted(os.listdir(REPORT_DIR), reverse=True)[:10]
    except OSError:
        return []


@app.route("/reports/<path:name>")
def report(name):
    """保存した診断レポートをダウンロードする。"""
    if not os.path.isfile(os.path.join(REPORT_DIR, os.path.basename(name))):
        abort(404)
    return send_from_directory(REPORT_DIR, os.path.basename(name), mimetype="text/plain")


@app.route("/healthz")
def healthz():
    return {"status": "ok"}
