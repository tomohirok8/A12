# 演習ラボ 09: 脆弱な依存ライブラリ

わざと脆弱に作った社内向けの資料共有アプリ「DocShare」(Python / Flask)です。アプリのコードはライブラリの説明どおりに書かれていますが、
使っているライブラリ(`requirements.txt`)が**既知の脆弱性のある古いバージョン**のままです。
進め方の詳しい説明は学習アプリの「演習ラボ」「防御」ページにあります。

> ⚠️ このアプリには意図的に脆弱性があります。**localhost 以外に公開しないでください。** ポートは `127.0.0.1` に限定しています。
> ライブラリ `safefiles` / `minijwt` と、脆弱性データベースの情報は、すべて**演習用の架空のもの**です(実在の CVE ではありません)。

## 起動と停止

リポジトリのルートで実行します。

```bash
docker compose up -d --build lab-deps   # 起動
docker compose down                     # 停止・破棄(データは毎回初期化されます)
```

| サイト | URL | 役割 |
|--------|-----|------|
| DocShare(`app.py`) | http://127.0.0.1:8009 | 攻撃の対象(わざと脆弱) |
| A12 脆弱性データベース(模擬)(`advisory_db.py`) | http://127.0.0.1:8019 | 既知の脆弱性を調べるサイトの代わり。攻撃の対象ではない |

コンテナは一般ユーザー(`labuser`)で動き、ファイルシステムは読み取り専用(書けるのは `/tmp` だけ)、特権なし、プロセス数とメモリに上限があります。
このラボでは攻撃でコマンドが動くことはないので、テーマ 8 のような内部ネットワークは使っていません。

## 課題

| 課題 | ゴール |
|------|--------|
| 1 | 使っているライブラリとバージョンを突き止め、既知の脆弱性で、公開されていないアーカイブの資料(フラグ)を読む |
| 2 | ゲスト(`guest` / `guest`)でログインし、JWT ライブラリの既知の脆弱性で管理者になりすまして、管理者のページ(フラグ)を開く |

`secret/` と `solution/` にはフラグと答えが書かれているので、終わるまで見ないでください(`packages/` の中は見てかまいません)。

### 裏ステージ(学習アプリで本編クリア + Lv 12 で解放)

`http://127.0.0.1:8009/ura/` に、新機能「プロファイルの読み込み」があります。「安全(safe)」をうたう設定ローダーを使っていますが、危険なタグを解決してしまい、その実体は**推移的依存**にあります。バージョンは本編と同じ模擬脆弱性DB(`http://127.0.0.1:8019/`)で調べられます。

| 裏課題 | ゴール |
|--------|--------|
| 1 | 「安全」を名乗る `a12-yamlsafe` の `!include` タグで、サーバー上のファイル `/opt/docshare/ura/notes.txt` を読み出す |
| 2 | 危険なタグの実体が**推移的依存** `a12-tagkit` にあることを突き止め、`!env` で環境変数 `URA_BUILD_TOKEN` を読み出す |

## 防御

1. `requirements.txt` の `TODO(防御)` 1・2 を直し、作り直します

   ```bash
   docker compose up -d --build lab-deps
   ```

2. `app.py` の `TODO(防御)` 3・4 を直します(保存すると自動で再起動します)
3. 監査ツールと防御チェックを実行します

```bash
docker compose exec lab-deps python audit.py           # 既知の脆弱性があるライブラリの一覧(pip-audit の演習版)
docker compose exec lab-deps python check_defense.py   # 攻撃が通らなくなったかの確認
```

すべて ✓ になれば完了です。

## 模範解答を試す

```bash
cp labs/09-deps/solution/requirements.txt labs/09-deps/requirements.txt   # 模範解答に置き換え
cp labs/09-deps/solution/app.py labs/09-deps/app.py
docker compose up -d --build lab-deps
git checkout labs/09-deps/requirements.txt labs/09-deps/app.py           # 脆弱な状態に戻す(戻したら再び --build)
```

## ファイル

| ファイル | 内容 |
|----------|------|
| `app.py` | DocShare 本体。防御編で編集する |
| `requirements.txt` | 使うライブラリとバージョン。防御編で編集する |
| `packages/` | 社内パッケージ置き場(架空のライブラリ `safefiles`・`minijwt` の古い版と修正版、CHANGELOG。裏ステージ用に `a12-yamlsafe`・`a12-tagkit` の 0.x と 1.0.0 も) |
| `ura-requirements.txt` | 裏ステージが使う架空ライブラリ(`a12-yamlsafe` 0.6.0 / `a12-tagkit` 0.3.0) |
| `server.py` | 起動用。本編(`app.py`)に裏ステージを足す |
| `ura.py` | 裏ステージ(ネタバレ注意)。`app.py` は変更しない |
| `advisories.json` | 模擬の脆弱性データベースのデータ |
| `advisory_db.py`、`db_templates/` | 模擬の脆弱性データベースのサイト(脆弱にはしていない) |
| `audit.py` | インストール済みのライブラリと脆弱性データベースを照らし合わせる監査ツール |
| `data/files/` | 公開している資料。イメージの `/srv/docshare/files` に置かれる |
| `secret/` | フラグ(ネタバレ注意)。アーカイブ `/srv/docshare/files-archive` と管理者ページ用 |
| `run.sh` | DocShare と脆弱性データベースの 2 つを起動する |
| `check_defense.py` | 攻撃が通らなくなったかを確かめるチェックスクリプト |
| `solution/` | 模範解答(ネタバレ注意) |
