"""safefiles: 利用者が指定したファイル名を、決めたディレクトリの中に安全につなげるライブラリ

⚠️ A12 演習ラボ用の架空のライブラリです。

使い方:
    from safefiles import safe_join, UnsafePathError
    path = safe_join("/srv/app/files", request.args["name"])   # 外に出るなら UnsafePathError
"""

import os

__version__ = "1.2.1"
__all__ = ["safe_join", "UnsafePathError", "__version__"]


class UnsafePathError(ValueError):
    """ファイル名が基準ディレクトリの外を指しているときに発生する。"""


def safe_join(base: str, name: str) -> str:
    """base の中にある name のパスを返す。base の外を指していれば UnsafePathError。"""
    if not name or "\x00" in name:
        raise UnsafePathError("ファイル名が空か、使えない文字を含んでいます")
    if name.startswith(("/", "\\")) or (len(name) > 1 and name[1] == ":"):
        raise UnsafePathError("絶対パスは使えません")
    name = name.replace("\\", "/")

    # 1.2.1 で修正(A12-ADV-2026-0007): 文字列の前方一致ではなく、パスの「区切り単位」で比べる。
    # シンボリックリンクも解決してから比べる。
    base = os.path.realpath(base)
    path = os.path.realpath(os.path.join(base, name))
    if os.path.commonpath([base, path]) != base:
        raise UnsafePathError("基準ディレクトリの外は指定できません")
    return path
