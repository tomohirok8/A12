FROM python:3.13-slim
WORKDIR /lab
RUN pip install --no-cache-dir "flask==3.1.*"
COPY . .
# 調査用の過去のログ(読み取りのみ)と、フラグを置きます(root の持ち物・読み取りのみ)
RUN mkdir -p /srv/teamdesk /opt/teamdesk \
 && mv /lab/data/incident-2026-11.log /srv/teamdesk/incident-2026-11.log \
 && mv /lab/data/ura-incident.log /srv/teamdesk/ura-incident.log \
 && mv /lab/secret/incident-flag.txt /lab/secret/admin-flag.txt /lab/secret/ura-injection-flag.txt /lab/secret/ura-spray-flag.txt /opt/teamdesk/ \
 && chmod 755 /srv/teamdesk /opt/teamdesk \
 && chmod 444 /srv/teamdesk/* /opt/teamdesk/* \
 && rm -rf /lab/secret /lab/data /lab/solution \
 && useradd --no-create-home labuser
USER labuser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8010
CMD ["sh", "run.sh"]
