#!/bin/sh
# DocShare(127.0.0.1:8009)と、模擬の脆弱性データベース(127.0.0.1:8019)を、同じコンテナの中で起動します。
# --no-debugger: Werkzeug のデバッガ(任意コード実行が可能)は無効にします
set -e

# 模擬の脆弱性データベース(攻撃の対象ではありません)
flask --app advisory_db run --host 0.0.0.0 --port 8019 --no-debugger &

# DocShare(--reload: app.py を書き換えると自動で再起動します。防御編で使います)
exec flask --app server run --host 0.0.0.0 --port 8009 --reload --no-debugger
