"""tagkit: 設定値に書かれた «!タグ 引数» を実際の値に置き換えるヘルパー。

⚠️ A12 演習ラボ用の架空ライブラリです。このバージョン(0.3.0)には既知の脆弱性があります。
   !include・!env といった「外部の値を取り込む」タグを、呼び出し側の許可なしに解決します。
   そのため、信頼できない設定を読み込むと、任意のファイルや環境変数が漏れます。
"""

import os

__version__ = "0.3.0"
__all__ = ["resolve", "TAGS", "__version__"]

# 0.3.0 は、危険なタグも含めて最初から全部有効(呼び出し側で無効化できない)
TAGS = ["include", "env", "int", "bool"]


def resolve(tag: str, arg: str):
    arg = arg.strip()
    if tag == "include":
        # ファイルの中身をそのまま値にする
        with open(arg, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    if tag == "env":
        # 環境変数の値をそのまま値にする
        return os.environ.get(arg, "")
    if tag == "int":
        return int(arg)
    if tag == "bool":
        return arg.lower() in ("true", "yes", "1")
    raise ValueError(f"未知のタグです: !{tag}")
