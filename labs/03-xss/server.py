"""ラボの起動用。本編(app.py)に裏ステージ(ura.py)を足して起動します。

防御編で編集するのは app.py だけです。このファイルは変更しなくて大丈夫です。
"""

from app import app
from ura import URA_CSP_HEADER, bp as ura_bp

app.register_blueprint(ura_bp)


class UraHeaders:
    """/ura/ 以下のページは、本編で足した CSP ではなく裏ステージ自身の CSP で動かす。"""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        if not environ.get("PATH_INFO", "").startswith("/ura"):
            return self.wsgi_app(environ, start_response)

        def _start(status, headers, exc_info=None):
            ura_csp = [v for k, v in headers if k.lower() == URA_CSP_HEADER.lower()]
            headers = [(k, v) for k, v in headers if k.lower() not in ("content-security-policy", URA_CSP_HEADER.lower())]
            if ura_csp:
                headers.append(("Content-Security-Policy", ura_csp[0]))
            return start_response(status, headers, exc_info)

        return self.wsgi_app(environ, _start)


app.wsgi_app = UraHeaders(app.wsgi_app)
