"""minijwt: JSON Web Token (JWT) を作成・検証する小さなライブラリ

⚠️ A12 演習ラボ用の架空のライブラリです。

使い方:
    import minijwt
    token = minijwt.encode({"sub": "alice"}, SECRET, algorithm="HS256")
    claims = minijwt.decode(token, SECRET, algorithms=["HS256"])   # 1.0.0 から algorithms は必須
"""

import base64
import hashlib
import hmac
import json
import time

__version__ = "1.0.0"
__all__ = ["encode", "decode", "InvalidTokenError", "__version__"]

_HASHES = {"HS256": hashlib.sha256, "HS384": hashlib.sha384, "HS512": hashlib.sha512}


class InvalidTokenError(Exception):
    """トークンの形が正しくない、署名が合わない、期限切れなどのときに発生する。"""


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except Exception as e:
        raise InvalidTokenError("Base64URL として読めません") from e


def _sign(alg: str, key: str | bytes, signing_input: bytes) -> bytes:
    if isinstance(key, str):
        key = key.encode()
    return hmac.new(key, signing_input, _HASHES[alg]).digest()


def encode(payload: dict, key: str | bytes, algorithm: str = "HS256") -> str:
    """payload に署名して、JWT(ヘッダー.ペイロード.署名)の文字列を返す。"""
    if algorithm not in _HASHES:
        raise ValueError(f"対応していないアルゴリズムです: {algorithm}")
    header = {"alg": algorithm, "typ": "JWT"}
    signing_input = (
        _b64encode(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    ).encode()
    return signing_input.decode() + "." + _b64encode(_sign(algorithm, key, signing_input))


def decode(token: str, key: str | bytes, *, algorithms: list[str]) -> dict:
    """JWT を検証して、ペイロード(dict)を返す。正しくなければ InvalidTokenError。

    1.0.0 から algorithms(このアプリで使うアルゴリズムの一覧)は必須です。
    署名なし(alg: none)のトークンは、どんな場合も受け付けません。
    """
    if not algorithms or any(a not in _HASHES for a in algorithms):
        raise ValueError(f"algorithms には {sorted(_HASHES)} から使うものを指定してください")
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        header = json.loads(_b64decode(header_b64))
        payload = json.loads(_b64decode(payload_b64))
    except (ValueError, AttributeError) as e:
        raise InvalidTokenError("JWT の形ではありません") from e
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise InvalidTokenError("JWT の形ではありません")

    alg = header.get("alg")
    if alg not in algorithms:  # "none" は algorithms に入れられないので、ここで必ず拒否される
        raise InvalidTokenError(f"許可されていないアルゴリズムです: {alg}")
    expected = _sign(alg, key, f"{header_b64}.{payload_b64}".encode())
    if not hmac.compare_digest(expected, _b64decode(sig_b64)):
        raise InvalidTokenError("署名が一致しません")
    exp = payload.get("exp")
    if exp is not None and (not isinstance(exp, (int, float)) or exp < time.time()):
        raise InvalidTokenError("トークンの有効期限が切れています")
    return payload
