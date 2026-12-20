# 被害者役のブラウザ(ボット)を動かすため、Chromium 入りの Playwright 公式イメージを使います
# (テーマ3「XSS」のラボと同じイメージなので、XSS のラボを起動したことがあればダウンロードは不要です)。
# イメージのバージョンと requirements.txt の playwright のバージョンは揃えてください。
FROM mcr.microsoft.com/playwright/python:v1.66.1-noble
WORKDIR /lab
COPY requirements.txt .
RUN pip install --no-cache-dir --break-system-packages -r requirements.txt
COPY . .
USER pwuser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
EXPOSE 8006 8016
# 銀行(8006)と攻撃者のサイト(8016)の2つを起動します。中身は run.sh を見てください
CMD ["sh", "run.sh"]
