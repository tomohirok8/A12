#!/bin/sh
# TeamDesk(127.0.0.1:8010)を起動します。
# --reload: app.py を書き換えると自動で再起動します(防御編で使います)
# --no-debugger: Werkzeug のデバッガ(任意コード実行が可能)は無効にします
exec flask --app server run --host 0.0.0.0 --port 8010 --reload --no-debugger
