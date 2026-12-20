"""社内 Wiki(SSRF 演習ラボの内部サーバー)

Docker の内部ネットワークだけに置かれ、外(あなたのブラウザ)からは直接開けません。
「社内ネットワークからしか来ないのだから、認証はいらない」という考えで作られています。
"""

from flask import Flask

from flags import FLAG_FINANCE, FLAG_WIKI

app = Flask(__name__)

PAGE = """<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><title>{title}</title>
<meta name="description" content="{description}"></head>
<body><h1>{title}</h1>{body}
<hr><p>社内 Wiki(社内ネットワーク専用。社外からはアクセスできません)</p></body></html>"""


def page(title: str, description: str, body: str) -> str:
    return PAGE.format(title=title, description=description, body=body)


@app.route("/")
def home():
    return page(
        "社内 Wiki トップ",
        "A12 株式会社の社内 Wiki。社内ネットワークからのみ閲覧できます。",
        """
<ul>
  <li><a href="/pages/onboarding">新入社員向けガイド</a></li>
  <li><a href="/pages/infra">インフラ構成メモ(開発部)</a></li>
  <li><a href="/admin">Wiki 管理者ページ</a>(社内ネットワークからのアクセスなので認証なし)</li>
</ul>
""",
    )


@app.route("/pages/onboarding")
def onboarding():
    return page(
        "新入社員向けガイド",
        "入社初日にやること。",
        "<ol><li>PC を受け取る</li><li>リンク共有ボードで自己紹介する</li><li>セキュリティ研修を受ける</li></ol>",
    )


@app.route("/pages/infra")
def infra():
    return page(
        "インフラ構成メモ(開発部)",
        "リンク共有ボードなど社内サービスのサーバー構成。",
        """
<h2>リンク共有ボード</h2>
<ul>
  <li>クラウド上のサーバーで動いている。クラウドの操作には、サーバーに割り当てた<strong>ロール a12-preview-role</strong> の一時的な認証情報を使う</li>
  <li>認証情報は、サーバーの中から<strong>メタデータサービス</strong>に問い合わせて取得する:
      <code>http://metadata.internal/latest/meta-data/iam/security-credentials/a12-preview-role</code></li>
  <li>2025年の監査で「プレビュー機能からメタデータサービスに接続できるのは危ない」と指摘された。
      <strong>ホスト名 metadata.internal と 169.254.169.254 をブロックリストに入れて対応済み</strong>(なので安全)</li>
  <li>ボードのリンクは <code>/go?url=...</code> を経由して外部のページに飛ぶ(どのリンクが読まれたかをログに残すため)</li>
</ul>
""",
    )


@app.route("/admin")
def admin():
    return page(
        "Wiki 管理者ページ",
        "Wiki の管理者向け設定。",
        f"""
<p>社内ネットワークからのアクセスは管理者として扱います。</p>
<table border="1">
  <tr><th>管理者用 API トークン</th><td>{FLAG_WIKI}</td></tr>
  <tr><th>バックアップ先</th><td>s3://a12-wiki-backup/(社内限定)</td></tr>
</table>
""",
    )


@app.route("/finance")
def finance():
    # 社外秘。社内ネットワークからのアクセスなので認証なしで出してしまう(裏課題1のターゲット)
    return page(
        "財務メモ(社外秘)",
        "来期の予算と、未公表の買収案件。",
        f"""
<p>このページは社外秘です。社内ネットワークからのアクセスなので認証なしで表示しています。</p>
<table border="1">
  <tr><th>社外秘 Wiki トークン</th><td>{FLAG_FINANCE}</td></tr>
  <tr><th>メモ</th><td>来期予算は確定前。リンク共有ボードには貼らないこと。</td></tr>
</table>
""",
    )


@app.route("/healthz")
def healthz():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
