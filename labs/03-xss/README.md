# 演習ラボ 03: クロスサイトスクリプティング (XSS)

わざと脆弱に作った小さな社内ポータル(Python / Flask)です。記事検索と掲示板があり、
管理者役のブラウザ(Playwright + Chromium のボット)が、報告されたページを管理者としてログインした状態で開きます。
進め方の詳しい説明は学習アプリの「演習ラボ」「防御」ページにあります。

> ⚠️ このアプリには意図的に脆弱性があります。**localhost 以外に公開しないでください。**
> `docker-compose.yml` ではポートを `127.0.0.1:8003` に限定しています。
> 管理者ボットのブラウザは、ラボ(コンテナ内の 127.0.0.1:5000)以外への通信をすべて遮断します。

## 起動と停止

リポジトリのルートで実行します。ボット用に Chromium 入りの公式イメージ(`mcr.microsoft.com/playwright/python`、
ダウンロード約 1GB)を使うので、初回のビルドは数分かかります。

```bash
docker compose up -d --build lab-xss   # 起動 → http://127.0.0.1:8003
docker compose down                    # 停止・破棄(データは毎回初期化されます)
```

## 課題

| 課題 | ページ | ゴール |
|------|--------|--------|
| 1 | `/search` → `/report` | 反射型 XSS の URL を管理者に開かせ、管理者のブラウザで alert を実行させる |
| 2 | `/board` → `/attacker` → `/admin` | 格納型 XSS で管理者のセッション Cookie を盗み、なりすまして管理者ページのフラグを取る |
| 発展 | `/welcome#...` | DOM ベース XSS(フラグなし) |

一般ユーザー: `alice` / `alice-password`。管理者のパスワードは起動のたびにランダムに決まります。

`flags.py` と `solution/` にはフラグと答えが書かれているので、終わるまで見ないでください。

## 防御

1. `app.py` の `TODO(防御)` と書かれた3か所を修正します(保存すると自動で再起動します)
2. 防御チェックを実行します

```bash
docker compose exec lab-xss python check_defense.py
```

すべて ✓ になれば完了です。

## 模範解答を試す

```bash
cp labs/03-xss/solution/app.py labs/03-xss/app.py   # 模範解答に置き換え
git checkout labs/03-xss/app.py                     # 脆弱な状態に戻す
```

## ファイル

| ファイル | 内容 |
|----------|------|
| `app.py` | 脆弱なアプリ本体。防御編で編集する |
| `bot.py` | 管理者役のブラウザ。`/report` から呼ばれ、ページを開いて alert が出たかを報告する |
| `static/welcome.js` | 発展課題(DOM ベース XSS)のスクリプト |
| `flags.py` | フラグ(ネタバレ注意) |
| `check_defense.py` | 攻撃が通らなくなったかを確かめるチェックスクリプト |
| `solution/app.py` | 模範解答(ネタバレ注意) |
