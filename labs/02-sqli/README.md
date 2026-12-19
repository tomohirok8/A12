# 演習ラボ 02: SQL インジェクション

わざと脆弱に作った小さな Web ショップ(Python / Flask + SQLite)です。
進め方の詳しい説明は学習アプリの「演習ラボ」「防御」ページにあります。

> ⚠️ このアプリには意図的に脆弱性があります。**localhost 以外に公開しないでください。**
> `docker-compose.yml` ではポートを `127.0.0.1:8002` に限定しています。

## 起動と停止

リポジトリのルートで実行します。

```bash
docker compose up -d --build lab-sqli   # 起動 → http://127.0.0.1:8002
docker compose down                     # 停止・破棄(データは毎回初期化されます)
```

## 課題

| 課題 | ページ | ゴール |
|------|--------|--------|
| 1 | `/login` | パスワードを知らずに admin としてログインし、フラグを取る |
| 2 | `/search` | 検索結果に secrets テーブルの中身を表示させ、フラグを取る |

`seed.py` と `solution/` にはフラグと答えが書かれているので、終わるまで見ないでください。

## 防御

1. `app.py` の `TODO(防御)` と書かれた2か所を修正します(保存すると自動で再起動します)
2. 防御チェックを実行します

```bash
docker compose exec lab-sqli python check_defense.py
```

すべて ✓ になれば完了です。

## 模範解答を試す

```bash
cp labs/02-sqli/solution/app.py labs/02-sqli/app.py   # 模範解答に置き換え
git checkout labs/02-sqli/app.py                      # 脆弱な状態に戻す
```

## ファイル

| ファイル | 内容 |
|----------|------|
| `app.py` | 脆弱なアプリ本体。防御編で編集する |
| `seed.py` | データベースの初期データ(フラグ入り、ネタバレ注意) |
| `check_defense.py` | 攻撃が通らなくなったかを確かめるチェックスクリプト |
| `solution/app.py` | 模範解答(ネタバレ注意) |
