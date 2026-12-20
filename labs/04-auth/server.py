"""ラボの起動用。本編(app.py)に裏ステージ(ura.py)を足して起動します。

防御編で編集するのは app.py だけです。このファイルは変更しなくて大丈夫です。
"""

from app import app
from ura import bp as ura_bp

app.register_blueprint(ura_bp)
