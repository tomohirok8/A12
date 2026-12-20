"""tagkit: 設定値に書かれた «!タグ 引数» を実際の値に置き換えるヘルパー。

1.0.0 で、外部の値を取り込む危険なタグ(!include・!env)を削除しました。
残っているのは、その場で完結する安全なタグ(!int・!bool)だけです。
"""

__version__ = "1.0.0"
__all__ = ["resolve", "TAGS", "__version__"]

# 1.0.0 は安全なスカラのタグだけ
TAGS = ["int", "bool"]


def resolve(tag: str, arg: str):
    arg = arg.strip()
    if tag == "int":
        return int(arg)
    if tag == "bool":
        return arg.lower() in ("true", "yes", "1")
    # include / env は 1.0.0 で廃止
    raise ValueError(f"安全でない、または未知のタグです: !{tag}")
