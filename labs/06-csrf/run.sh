#!/bin/sh
# 銀行(127.0.0.1:8006)と攻撃者のサイト(127.0.0.1:8016)を、同じコンテナの中で起動します。
#
# コンテナの中と外(あなたの PC)で同じポート番号を使っているので、
# 罠のページに書く URL(http://127.0.0.1:8006/...)は、被害者役のボットからもそのまま届きます。
set -e

# 被害者アリスのパスワードは起動のたびにランダムに決まります(推測では突破できません)。
# 銀行と、アリスとしてログインするボットの両方が使うので、ここで決めて環境変数で渡します。
VICTIM_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
export VICTIM_PASSWORD

# 攻撃者のサイト(--no-debugger: Werkzeug のデバッガ(任意コード実行が可能)は無効にします)
flask --app attacker run --host 0.0.0.0 --port 8016 --no-debugger &

# 銀行(--reload: app.py を書き換えると自動で再起動します。防御編で使います)
exec flask --app server run --host 0.0.0.0 --port 8006 --reload --no-debugger
