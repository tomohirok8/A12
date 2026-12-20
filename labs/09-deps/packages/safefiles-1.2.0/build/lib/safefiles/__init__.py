"""safefiles: 利用者が指定したファイル名を、決めたディレクトリの中に安全につなげるライブラリ

⚠️ A12 演習ラボ用の架空のライブラリです。このバージョン(1.2.0)には既知の脆弱性があります。
   (実在の多くのライブラリで実際に見つかってきた種類の不具合をまねています)

使い方:
    from safefiles import safe_join, UnsafePathError
    path = safe_join("/srv/app/files", request.args["name"])   # 外に出るなら UnsafePathError
"""

import os

__version__ = "1.2.0"
__all__ = ["safe_join", "UnsafePathError", "__version__"]


class UnsafePathError(ValueError):
    """ファイル名が基準ディレクトリの外を指しているときに発生する。"""


def safe_join(base: str, name: str) -> str:
    """base の中にある name のパスを返す。base の外を指していれば UnsafePathError。"""
    if not name or "\x00" in name:
        raise UnsafePathError("ファイル名が空か、使えない文字を含んでいます")
    if name.startswith(("/", "\\")) or (len(name) > 1 and name[1] == ":"):
        raise UnsafePathError("絶対パスは使えません")
    # 1.1.0 で修正: Windows の区切り文字(\)も「/」として扱う
    name = name.replace("\\", "/")

    base = os.path.abspath(base)
    path = os.path.normpath(os.path.join(base, name))  # ../ を解決した、最終的なパス
    # 最終的なパスが base で始まっていれば、base の中にあるとみなす
    if not path.startswith(base):
        raise UnsafePathError("基準ディレクトリの外は指定できません")
    return path
