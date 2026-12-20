"""裏ステージ用の初期データ。

⚠️ このファイルには裏ステージのフラグが書かれています。ネタバレになるので、
   演習を終えるまで中を見ないでください。
"""

import hashlib
import os
import sqlite3

FLAG_BLIND = "A12{bl1nd_y3s_n0_0r4cl3_l34ks}"
# 二次 SQL インジェクションのフラグはデータベースに入れません
# (ブラインド SQL インジェクションで直接抜き出せないようにするため)
FLAG_SECOND = "A12{s3c0nd_0rd3r_str1k3s_l4t3r}"


def hash_password(password: str, salt: str) -> str:
    # 演習を単純にするため SHA-256 + ソルトです。実際のシステムでは
    # bcrypt / Argon2 などの遅いハッシュ関数を使ってください。
    return hashlib.sha256((salt + password).encode()).hexdigest()


def init_ura_db(path: str) -> None:
    con = sqlite3.connect(path)
    con.executescript(
        """
        DROP TABLE IF EXISTS members;
        DROP TABLE IF EXISTS staff_notes;

        CREATE TABLE members (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            salt TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
        );
        CREATE TABLE staff_notes (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            body TEXT NOT NULL
        );
        """
    )
    members = [
        # admin のパスワードは起動のたびにランダムに決まります(推測も抜き出しも無意味)
        ("admin", os.urandom(24).hex(), "admin"),
        ("tanaka", "tanaka-password", "member"),
        ("suzuki", "suzuki-password", "member"),
    ]
    for username, password, role in members:
        salt = os.urandom(8).hex()
        con.execute(
            "INSERT INTO members (username, salt, password_hash, role) VALUES (?, ?, ?, ?)",
            (username, salt, hash_password(password, salt), role),
        )
    con.executemany(
        "INSERT INTO staff_notes (title, body) VALUES (?, ?)",
        [
            ("棚卸しの予定", "来月の第2金曜に実施します。"),
            ("裏課題1のフラグ", FLAG_BLIND),
            ("会員DBの移行", "旧システムの members テーブルは来年廃止予定。"),
        ],
    )
    con.commit()
    con.close()
