"""依存ライブラリの監査ツール(pip-audit や npm audit をまねた、演習用の小さな版)

このコンテナに「実際にインストールされている」パッケージのバージョンを調べ、
脆弱性データベース(advisories.json)と照らし合わせて、既知の脆弱性があるものを表示します。

使い方:
    docker compose exec lab-deps python audit.py

本物の Python プロジェクトでは、同じことを pip-audit(https://pypi.org/project/pip-audit/)で行えます。
"""

import json
import os
import sys
from importlib import metadata

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "advisories.json")


def parse_version(text: str) -> tuple[int, ...]:
    """'1.2.10' → (1, 2, 10)。数字どうしで比べるため(文字列のままだと '1.10' < '1.9' になってしまう)。"""
    return tuple(int(part) for part in text.split("."))


def is_affected(version: str, affected: list[dict]) -> bool:
    """version が、影響を受ける範囲(introduced 以上、fixed 未満)のどれかに入っていれば True。"""
    v = parse_version(version)
    for r in affected:
        if parse_version(r["introduced"]) <= v and ("fixed" not in r or v < parse_version(r["fixed"])):
            return True
    return False


def load_advisories() -> list[dict]:
    with open(DB_PATH, encoding="utf-8") as f:
        return json.load(f)["advisories"]


def installed_packages() -> dict[str, str]:
    """インストールされているパッケージ名(小文字)→ バージョン"""
    return {d.metadata["Name"].lower(): d.version for d in metadata.distributions()}


def find_vulnerabilities() -> list[tuple[str, str, dict]]:
    """(パッケージ名, インストールされているバージョン, 該当する脆弱性情報) の一覧を返す。"""
    installed = installed_packages()
    found = []
    for adv in load_advisories():
        version = installed.get(adv["package"].lower())
        if version and is_affected(version, adv["affected"]):
            found.append((adv["package"], version, adv))
    return found


def main() -> int:
    installed = installed_packages()
    print("インストールされている、社内パッケージ置き場のライブラリ:")
    for name in sorted(n for n in installed if n.startswith("a12-")):
        print(f"  {name} {installed[name]}")
    print()

    found = find_vulnerabilities()
    if not found:
        print("✓ 既知の脆弱性は見つかりませんでした。")
        return 0
    print(f"✗ 既知の脆弱性が {len(found)} 件見つかりました:\n")
    for name, version, adv in found:
        fixed = ", ".join(r["fixed"] for r in adv["affected"] if "fixed" in r)
        print(f"  {name} {version}  →  {adv['id']} [{adv['severity']} / CVSS {adv['cvss']}]")
        print(f"      {adv['title']}")
        print(f"      修正版: {fixed}")
        print(f"      詳細: http://127.0.0.1:8019/advisories/{adv['id']}\n")
    print("requirements.txt で修正版に更新し、docker compose up -d --build lab-deps で作り直してください。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
