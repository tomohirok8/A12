# 演習ラボ 05: アクセス制御の不備 (IDOR)

わざと脆弱に作った小さな「経費精算システム」(Python / Flask)です。
進め方の詳しい説明は学習アプリの「演習ラボ」「防御」ページにあります。

> ⚠️ このアプリには意図的に脆弱性があります。**localhost 以外に公開しないでください。**
> `docker-compose.yml` ではポートを `127.0.0.1:8005` に限定しています。

## 起動と停止

リポジトリのルートで実行します。

```bash
docker compose up -d --build lab-idor   # 起動 → http://127.0.0.1:8005
docker compose down                     # 停止・破棄(データは毎回初期化されます)
```

## 課題

| 課題 | ゴール |
|------|--------|
| 1 | URL や API の番号を書き換えて、見てはいけない社長の社外秘の申請を開き、メモのフラグを取る |
| 2 | 上長にしか表示されない「承認」の API を直接呼び、自分の申請を自分で承認して、監査アラートのフラグを取る |

アカウント: `alice` / `alice-password`(一般社員)、`bob` / `bob-password`(alice の上長)

`flags.py` と `solution/` にはフラグと答えが書かれているので、終わるまで見ないでください。

## 防御

1. `app.py` の `TODO(防御)` と書かれた3か所を修正します(保存すると自動で再起動します)
2. 防御チェックを実行します

```bash
docker compose exec lab-idor python check_defense.py
```

すべて ✓ になれば完了です。

## 模範解答を試す

```bash
cp labs/05-idor/solution/app.py labs/05-idor/app.py   # 模範解答に置き換え
git checkout labs/05-idor/app.py                       # 脆弱な状態に戻す
```

## ファイル

| ファイル | 内容 |
|----------|------|
| `app.py` | 脆弱なアプリ本体。防御編で編集する |
| `flags.py` | フラグ(ネタバレ注意) |
| `static/app.js` | 画面の JavaScript。どんな API を呼んでいるかの手がかりになる |
| `check_defense.py` | 攻撃が通らなくなったかを確かめるチェックスクリプト |
| `solution/app.py` | 模範解答(ネタバレ注意) |
