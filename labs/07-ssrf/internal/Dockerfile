# SSRF 演習ラボの内部サーバー(社内 Wiki・メタデータサービス)
# どちらを動かすかは docker-compose.yml の command で指定します
FROM python:3.13-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --no-create-home labuser
USER labuser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
