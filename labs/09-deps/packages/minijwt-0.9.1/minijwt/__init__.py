"""minijwt: JSON Web Token (JWT) を作成・検証する小さなライブラリ

⚠️ A12 演習ラボ用の架空のライブラリです。このバージョン(0.9.1)には既知の脆弱性があります。
   (実在の JWT ライブラリで 2015 年ごろに相次いで見つかった種類の不具合をまねています)

使い方:
    import minijwt
    token = minijwt.encode({"sub": "alice"}, SECRET, algorithm="HS256")
    claims = minijwt.decode(token, SECRET)                       # algorithms は省略できる
    claims = minijwt.decode(token, SECRET, algorithms=["HS256"])  # 使うアルゴリズムを指定することもできる
"""

import base64
import hashlib
import hmac
import json
import time

__version__ = "0.9.1"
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


def decode(token: str, key: str | bytes, algorithms: list[str] | None = None) -> dict:
    """JWT を検証して、ペイロード(dict)を返す。正しくなければ InvalidTokenError。

    algorithms を省略すると、トークンのヘッダーに書かれたアルゴリズムで検証する。
    """
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        header = json.loads(_b64decode(header_b64))
        payload = json.loads(_b64decode(payload_b64))
    except (ValueError, AttributeError) as e:
        raise InvalidTokenError("JWT の形ではありません") from e
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise InvalidTokenError("JWT の形ではありません")

    alg = str(header.get("alg", ""))
    if alg.lower() == "none":
        # 「署名なし(alg: none)」のトークン。JWT の仕様(RFC 7519)にある形なので、そのまま受け付ける
        _check_exp(payload)
        return payload

    if algorithms is not None and alg not in algorithms:
        raise InvalidTokenError(f"許可されていないアルゴリズムです: {alg}")
    if alg not in _HASHES:
        raise InvalidTokenError(f"対応していないアルゴリズムです: {alg}")
    expected = _sign(alg, key, f"{header_b64}.{payload_b64}".encode())
    if not hmac.compare_digest(expected, _b64decode(sig_b64)):
        raise InvalidTokenError("署名が一致しません")
    _check_exp(payload)
    return payload


def _check_exp(payload: dict) -> None:
    exp = payload.get("exp")
    if exp is not None and (not isinstance(exp, (int, float)) or exp < time.time()):
        raise InvalidTokenError("トークンの有効期限が切れています")
