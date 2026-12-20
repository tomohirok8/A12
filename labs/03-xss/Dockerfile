# 管理者役のブラウザ(ボット)を動かすため、Chromium 入りの Playwright 公式イメージを使います。
# イメージのバージョンと requirements.txt の playwright のバージョンは揃えてください。
FROM mcr.microsoft.com/playwright/python:v1.66.1-noble
WORKDIR /lab
COPY requirements.txt .
RUN pip install --no-cache-dir --break-system-packages -r requirements.txt
COPY . .
USER pwuser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
EXPOSE 5000
# --reload: app.py を書き換えると自動で再起動します(防御編で使います)
# --no-debugger: Werkzeug のデバッガ(任意コード実行が可能)は無効にします
CMD ["flask", "--app", "server", "run", "--host", "0.0.0.0", "--port", "5000", "--reload", "--no-debugger"]
