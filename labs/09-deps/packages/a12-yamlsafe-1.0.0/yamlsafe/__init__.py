"""yamlsafe: 設定ローダー(key: value 形式の小さなサブセット)。

1.0.0 の変更:
  - 既定では «!タグ» を一切解決しません(信頼できない設定を安全に読めます)。
  - タグを使いたいときは load(text, allow_tags=[...]) で明示的に許可します。
  - あわせて、依存ライブラリ a12-tagkit も 1.0.0 以上が必要です
    (危険な !include・!env は tagkit 1.0.0 で削除されています)。
"""

import tagkit

__version__ = "1.0.0"
__all__ = ["load", "ConfigError", "__version__"]


class ConfigError(ValueError):
    pass


def _value(raw: str, allow_tags):
    v = raw.strip()
    if v.startswith("!"):
        body = v[1:].strip()
        tag, _, arg = body.partition(" ")
        if tag not in allow_tags:
            raise ConfigError(f"このタグは許可されていません: !{tag}")
        return tagkit.resolve(tag, arg)
    return v


def load(text: str, allow_tags=None) -> dict:
    allow_tags = set(allow_tags or [])
    data: dict = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise ConfigError(f"'key: value' の形で書いてください: {line!r}")
        key, _, raw = line.partition(":")
        data[key.strip()] = _value(raw, allow_tags)
    return data
