"""クラウドのメタデータサービス(を模したもの。SSRF 演習ラボの内部サーバー)

本物のクラウド(AWS・GCP・Azure など)では、サーバーの中から 169.254.169.254 という特別なアドレスに
HTTP で問い合わせると、そのサーバーの情報や、クラウドを操作するための一時的な認証情報を取得できます。
ここでは AWS の古い方式(IMDSv1: トークン不要で GET するだけ)を真似ています。
Docker の内部ネットワークだけに置かれ、外(あなたのブラウザ)からは直接開けません。
"""

from flask import Flask, Response

from flags import FLAG_ADMIN_ROLE, FLAG_METADATA

app = Flask(__name__)
app.json.ensure_ascii = False  # 日本語をそのまま返す

ROLE = "a12-preview-role"
ADMIN_ROLE = "a12-admin-role"  # より強い権限のロール(裏課題2のターゲット)


def text(body: str) -> Response:
    return Response(body, mimetype="text/plain")


@app.route("/")
def root():
    return text("latest\n")


@app.route("/latest/")
def latest():
    return text("meta-data/\n")


@app.route("/latest/meta-data/")
def meta_data():
    return text("hostname\ninstance-id\nlocal-ipv4\niam/\n")


@app.route("/latest/meta-data/hostname")
def hostname():
    return text("link-preview-01.a12.internal\n")


@app.route("/latest/meta-data/instance-id")
def instance_id():
    return text("i-0a12a12a12a12a12a\n")


@app.route("/latest/meta-data/local-ipv4")
def local_ipv4():
    return text("10.0.12.7\n")


@app.route("/latest/meta-data/iam/")
def iam():
    return text("security-credentials/\n")


@app.route("/latest/meta-data/iam/security-credentials/")
def roles():
    return text(f"{ROLE}\n{ADMIN_ROLE}\n")


@app.route(f"/latest/meta-data/iam/security-credentials/{ROLE}")
def credentials():
    # 本物ならこの鍵で、ロールに許されたクラウドの操作(ストレージの読み書きなど)が外部からでもできてしまいます
    return {
        "Code": "Success",
        "Type": "AWS-HMAC",
        "AccessKeyId": "ASIAA12LABEXAMPLE0001",
        "SecretAccessKey": FLAG_METADATA,
        "Token": "演習用のダミーです。本物の認証情報ではありません。",
        "Expiration": "2099-12-31T23:59:59Z",
    }


@app.route(f"/latest/meta-data/iam/security-credentials/{ADMIN_ROLE}")
def admin_credentials():
    # 本物なら、このロールに許された強い操作(クラウド全体の管理など)が外部からでもできてしまう
    return {
        "Code": "Success",
        "Type": "AWS-HMAC",
        "AccessKeyId": "ASIAA12LABADMIN0002",
        "SecretAccessKey": FLAG_ADMIN_ROLE,
        "Token": "演習用のダミーです。本物の認証情報ではありません。",
        "Expiration": "2099-12-31T23:59:59Z",
    }


@app.route("/healthz")
def healthz():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)
