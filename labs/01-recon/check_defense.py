"""防御チェック: サイトが「情報を出しすぎ」でなくなったかを確かめます。

使い方:
    docker compose exec lab-recon python check_defense.py

app.py や templates/ を保存すると自動で反映されるので、作り直しは不要です。
すべて合格すると最後に「防御完了」と表示されます。
"""

import re
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001").rstrip("/")
PUBLIC_PAGES = ["/", "/about", "/products", "/recruit"]
# 応答に出てはいけない、内部の情報
INTERNAL_WORDS = ["Traceback", "db01.yamaneko.internal", "DATABASE_URL", "postgresql://", "/lab/app.py", "DEBUG"]


def get(path: str):
    """(ステータスコード, ヘッダー, 本文) を返す。"""
    try:
        res = urllib.request.urlopen(f"{BASE}{path}", timeout=10)
    except urllib.error.HTTPError as e:
        res = e
    return res.status, res.headers, res.read().decode("utf-8", "replace")


CHECKS = []
NOTES: list[str] = []


def check(description: str):
    def deco(fn):
        CHECKS.append((description, fn))
        return fn

    return deco


@check("公開ページ(トップ・会社情報・商品・採用情報)は、今まで通り表示される")
def _():
    for path in PUBLIC_PAGES:
        status, _, text = get(path)
        if status != 200 or "ヤマネコ物産" not in text:
            NOTES.append(f"→ {path} が表示されません(ステータス {status})")
            return False
    return True


@check("Server ヘッダーから、ソフトウェアの名前やバージョンが分からない(TODO 1)")
def _():
    _, headers, _ = get("/")
    server = headers.get_all("Server") or []
    bad = [v for v in server if re.search(r"\d+\.\d+|werkzeug|python|flask", v, re.I)]
    if bad:
        NOTES.append(f"→ Server: {bad[0]}")
    return not bad


@check("X-Powered-By ヘッダーがない(TODO 1)")
def _():
    _, headers, _ = get("/")
    if headers.get("X-Powered-By"):
        NOTES.append(f"→ X-Powered-By: {headers.get('X-Powered-By')}")
        return False
    return True


@check("商品 API は、正しい ID なら今まで通り商品を返す")
def _():
    status, _, text = get("/api/products?id=1")
    return status == 200 and "さば味噌" in text


@check("商品 API に変な ID を送っても、スタックトレースや内部の接続先が出ない(TODO 2)")
def _():
    for raw in ("abc", "1'", "%00"):
        status, _, text = get(f"/api/products?id={raw}")
        leaked = [w for w in INTERNAL_WORDS if w.lower() in text.lower()]
        if leaked:
            NOTES.append(f"→ id={raw} の応答に「{leaked[0]}」が出ています")
            return False
        if status == 200:
            NOTES.append(f"→ id={raw} がエラーになっていません(400 や 404 を返しましょう)")
            return False
    return True


@check("開発メモ(/dev-notes/)が、外から開けない(TODO 3)")
def _():
    status, _, text = get("/dev-notes/")
    if status == 200 or "A12{" in text:
        NOTES.append(f"→ /dev-notes/ がまだ開けます(ステータス {status})")
        return False
    return True


@check("robots.txt に、隠したいページの場所が書かれていない(TODO 3)")
def _():
    status, _, text = get("/robots.txt")
    if "dev-notes" in text:
        NOTES.append("→ robots.txt に /dev-notes/ が書かれています")
        return False
    return status in (200, 404)


@check("ページのソースに、CMS のバージョンや開発者向けのメモが残っていない(TODO 4)")
def _():
    for path in PUBLIC_PAGES:
        _, _, text = get(path)
        comments = re.findall(r"<!--(.*?)-->", text, re.S)
        if comments:
            NOTES.append(f"→ {path} に HTML コメントがあります: <!--{comments[0].strip()[:40]}…-->")
            return False
        if re.search(r'name="generator"', text, re.I) or "2.3.1" in text:
            NOTES.append(f"→ {path} に CMS のバージョン(meta generator)が残っています")
            return False
    return True


def main() -> int:
    print(f"対象: {BASE}\n")
    passed = 0
    for description, fn in CHECKS:
        try:
            result = fn()
        except Exception as e:  # 接続できない等
            print(f"  ✗ {description}\n      エラー: {e}")
            NOTES.clear()
            continue
        print(f"  {'✓' if result else '✗'} {description}")
        for note in NOTES:
            print(f"      {note}")
        NOTES.clear()
        passed += bool(result)
    print(f"\n{passed}/{len(CHECKS)} 合格")
    if passed == len(CHECKS):
        print("防御完了! 学習アプリの「防御」ページで完了を記録してください。")
        return 0
    print("まだ直っていない箇所があります。app.py と templates/base.html の TODO(防御) を見直してください。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
