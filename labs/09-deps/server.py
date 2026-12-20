"""裏ステージを含めて DocShare を起動するためのエントリーポイント。

本編(app.py)はそのまま使い、裏ステージ(ura.py の Blueprint)を /ura 以下に足します。
app.py には一切手を加えません(防御編でそのまま使うためです)。

  flask --app server run --host 0.0.0.0 --port 8009
"""

from app import app
from ura import ura as ura_bp

app.register_blueprint(ura_bp)
