"""yamlsafe: 「安全」をうたう設定ローダー(key: value 形式の小さなサブセット)。

⚠️ A12 演習ラボ用の架空ライブラリです。このバージョン(0.6.0)には既知の脆弱性があります。
   名前に「safe」と付いていますが、値に書かれた «!タグ»(!include・!env など)を
   呼び出し側の許可なしに解決します。危険なタグの実体は、依存ライブラリ a12-tagkit にあります。
"""

import tagkit

__version__ = "0.6.0"
__all__ = ["load", "ConfigError", "__version__"]


class ConfigError(ValueError):
    pass


def _value(raw: str):
    v = raw.strip()
    if v.startswith("!"):
        body = v[1:].strip()
        tag, _, arg = body.partition(" ")
        # 0.6.0: tagkit に登録された全タグをそのまま解決(include/env も有効)
        return tagkit.resolve(tag, arg)
    return v


def load(text: str) -> dict:
    """"key: value" を1行ずつ読み、dict にして返す。"""
    data: dict = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise ConfigError(f"'key: value' の形で書いてください: {line!r}")
        key, _, raw = line.partition(":")
        data[key.strip()] = _value(raw)
    return data
