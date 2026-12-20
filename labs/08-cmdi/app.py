"""OS コマンドインジェクション演習ラボ(わざと脆弱に作ったアプリ)

⚠️ このアプリには意図的に脆弱性があります。攻撃に成功すると、このコンテナの中で任意のコマンドが動きます。
   - localhost でのみ起動してください(docker-compose.yml で 127.0.0.1 に限定済み)
   - インターネットや社内ネットワークに公開しないでください
   - このコンテナは、外部と通信できない Docker の内部ネットワークだけに置いています。
     あなたのブラウザからは、中継役(cmdi-gateway)を通して http://127.0.0.1:8008 で開けます。

防御編では、このファイルの「TODO(防御)」と書かれた3か所を修正します。
"""

import ipaddress  # noqa: F401  (防御編で使います)
import os
import re  # noqa: F401  (防御編で使います)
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


def validate_host(host: str) -> str | None:
    """診断してよいホストなら None、だめなら理由のメッセージを返す。"""
    if not host:
        return "ホスト名か IP アドレスを入力してください。"
    # TODO(防御)2: 入力をほとんど確かめていません。シェルを使わなくなっても(TODO 1)、
    #              「-」で始まる入力は ping のオプションとして読まれてしまいます(例: -c 100000)。
    #              「許す形」を決めて、それ以外はすべて拒否してください(許可リストの考え方)。
    #                - ipaddress.ip_address(host) で読める IP アドレスなら OK
    #                - そうでなければ、ホスト名の形(英数字とハイフンのラベルを「.」でつないだもの、
    #                  先頭はハイフン以外、全体で 253 文字まで)に re.fullmatch で一致すれば OK
    #                - それ以外(空白・記号・「-」始まりなど)は拒否
    if len(host) > 253:
        return "長すぎます。"
    return None


def run_ping(host: str, count: int) -> tuple[int, str, str]:
    """ping を実行して (終了コード, 出力, 実行したコマンドの表示用文字列) を返す。"""
    # TODO(防御)1: 入力を文字列としてコマンドにつなげ、シェル(shell=True)に渡しています。
    #              シェルは ; や | や $( ) を「コマンドの区切り・組み立て」として解釈するので、
    #              入力に混ぜたコマンドがそのまま実行されます。
    #              コマンドは ["ping", "-c", str(count), "-W", "1", "--", host] のような「リスト」にして、
    #              shell=True を付けずに run_command() に渡してください。
    #              「--」は「ここから先はオプションではない」という印です。
    command = f"ping -c {count} -W 1 {host}"
    code, out = run_command(command, shell=True)
    return code, out, command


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
        # TODO(防御)3: 去年の診断で「; や | でコマンドをつなげられる」と指摘されたので、
        #              その記号だけを禁止しています(ブロックリスト)。しかし $( ) や改行など、
        #              シェルがコマンドとして解釈する書き方はほかにもあり、すり抜けられます。
        #              ブロックリストをやめて validate_host() で確かめ、ping は run_ping(host, 1) で
        #              (シェルを使わずに)実行してください。トークンは ping には不要なので渡しません。
        blocked = [c for c in (";", "&", "|", "`") if c in host]
        if not host:
            entry["error"] = "ホスト名か IP アドレスを入力してください。"
        elif blocked:
            entry["error"] = f"使えない記号が含まれています: {' '.join(blocked)}"
        else:
            start = time.monotonic()
            code, _ = run_command(
                f"ping -c 1 -W 1 {host} > /dev/null 2>&1",
                shell=True,
                env={**os.environ, "MONITOR_TOKEN": MONITOR_TOKEN},  # 通知スクリプト用
            )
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
