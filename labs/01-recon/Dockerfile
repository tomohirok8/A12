FROM python:3.13-slim
WORKDIR /lab
RUN pip install --no-cache-dir "flask==3.1.*"
COPY . .
# フラグを置きます(root の持ち物・読み取りのみ)。答え(solution/)と中継役(gateway/)はイメージに入れません
RUN mkdir -p /opt/recon \
 && mv /lab/secret/notes-flag.txt /lab/secret/report-flag.txt /lab/secret/ura-env-flag.txt /lab/secret/ura-js-flag.txt /opt/recon/ \
 && chmod 755 /opt/recon \
 && chmod 444 /opt/recon/* \
 && rm -rf /lab/secret /lab/solution /lab/gateway \
 && useradd --no-create-home labuser
USER labuser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8001
CMD ["sh", "run.sh"]
