#!/bin/sh
# ヤマネコ物産のサイト(内部ネットワーク上の 0.0.0.0:8001)を起動します。
# あなたのブラウザからは、中継役(recon-gateway)を通して http://127.0.0.1:8001 で開きます。
# --reload: app.py を書き換えると自動で再起動します(防御編で使います)
# --no-debugger: Werkzeug のデバッガ(任意コード実行が可能)は無効にします
exec flask --app server run --host 0.0.0.0 --port 8001 --reload --no-debugger
