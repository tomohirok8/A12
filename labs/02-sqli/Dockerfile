FROM python:3.13-slim
WORKDIR /lab
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --no-create-home labuser
USER labuser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 5000
# --reload: app.py を書き換えると自動で再起動します(防御編で使います)
# --no-debugger: Werkzeug のデバッガ(任意コード実行が可能)は無効にします
CMD ["flask", "--app", "server", "run", "--host", "0.0.0.0", "--port", "5000", "--reload", "--no-debugger"]
