"""演習用データベースの初期データ。

⚠️ このファイルにはフラグが書かれています。ネタバレになるので、
   演習を終えるまで中を見ないでください。
"""

import sqlite3

FLAG_LOGIN = "A12{l0g1n_byp4ss_w1th_0r_1_3q_1}"
FLAG_UNION = "A12{un10n_s3l3ct_l34ks_3v3ryth1ng}"


def init_db(path: str) -> None:
    con = sqlite3.connect(path)
    con.executescript(
        """
        DROP TABLE IF EXISTS users;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS secrets;

        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        );
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            hidden INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE secrets (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            value TEXT NOT NULL
        );
        """
    )
    # 演習を単純にするためパスワードは平文です。実際のシステムでは
    # 必ず bcrypt / Argon2 などでハッシュ化して保存してください。
    con.executemany(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        [
            ("admin", "S3cure!Adm1n#2026-not-guessable", "admin"),
            ("alice", "alice-password", "user"),
            ("bob", "bob-password", "user"),
        ],
    )
    con.executemany(
        "INSERT INTO products (name, price, hidden) VALUES (?, ?, ?)",
        [
            ("セキュリティ入門書", 2800, 0),
            ("USBセキュリティキー", 6500, 0),
            ("パスワード管理ツール 1年版", 3600, 0),
            ("ネットワーク監視カメラ", 12800, 0),
            ("社内限定: 未発表製品", 99999, 1),
        ],
    )
    con.executemany(
        "INSERT INTO secrets (name, value) VALUES (?, ?)",
        [
            ("login_flag", FLAG_LOGIN),
            ("union_flag", FLAG_UNION),
        ],
    )
    con.commit()
    con.close()
