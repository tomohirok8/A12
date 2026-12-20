FROM python:3.13-slim
# ping コマンドを入れます(このラボの「ネットワーク診断」で使います)
RUN apt-get update \
 && apt-get install -y --no-install-recommends iputils-ping curl tar \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /lab
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# 課題1のフラグ。サーバーの中の、Web からは見えない場所に置きます(root の持ち物・読み取りのみ)
RUN mkdir -p /opt/netdiag \
&& mv /lab/secret/flag.txt /opt/netdiag/flag.txt \
 && mv /lab/secret/ura_admin.txt /opt/netdiag/admin.txt \
 && mv /lab/secret/ura_backup.txt /opt/netdiag/backup.txt \
 && chmod 444 /opt/netdiag/flag.txt /opt/netdiag/admin.txt /opt/netdiag/backup.txt \
 && rm -rf /lab/secret \
 && useradd --no-create-home labuser
USER labuser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8008
# --reload: app.py を書き換えると自動で再起動します(防御編で使います)
# --no-debugger: Werkzeug のデバッガ(任意コード実行が可能)は無効にします
CMD ["flask", "--app", "server", "run", "--host", "0.0.0.0", "--port", "8008", "--reload", "--no-debugger"]
