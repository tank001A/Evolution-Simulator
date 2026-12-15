import hashlib
import hmac
import os
import re
import sqlite3
from pathlib import Path

BASE_FOLDER = Path(__file__).parent.parent
DATABASE_FILE = str(BASE_FOLDER / "accounts.db")
SAVES_FOLDER = BASE_FOLDER / "saves"

# how many times the hash is repeated, this makes password guessing slow
HASH_ROUNDS = 600000

USERNAME_PATTERN = re.compile("[A-Za-z0-9_]{3,20}")
MIN_PASSWORD_LENGTH = 8


def connect(database_file):
    connection = sqlite3.connect(database_file)

    connection.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "username TEXT UNIQUE NOT NULL, "
        "salt BLOB NOT NULL, "
        "password_hash BLOB NOT NULL)"
    )

    return connection


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        HASH_ROUNDS
    )


def create_account(username, password, database_file=DATABASE_FILE):
    if not USERNAME_PATTERN.fullmatch(username):
        return False, "Username must be 3-20 letters, numbers or underscores."

    if len(password) < MIN_PASSWORD_LENGTH:
        return False, f"Password must be at least {MIN_PASSWORD_LENGTH} characters."

    # lower case so Sam and sam cannot both exist
    username = username.lower()

    salt = os.urandom(16)
    password_hash = hash_password(password, salt)

    connection = connect(database_file)

    try:
        with connection:
            connection.execute(
                "INSERT INTO users (username, salt, password_hash) "
                "VALUES (?, ?, ?)",
                (username, salt, password_hash)
            )
    except sqlite3.IntegrityError:
        return False, "That username is already taken."
    finally:
        connection.close()

    return True, username


def check_login(username, password, database_file=DATABASE_FILE):
    # the same message for both mistakes so nobody can find out which names exist
    message = "Wrong username or password."

    connection = connect(database_file)

    try:
        row = connection.execute(
            "SELECT salt, password_hash FROM users WHERE username = ?",
            (username.lower(),)
        ).fetchone()
    finally:
        connection.close()

    if row is None:
        return False, message

    salt, stored_hash = row

    if hmac.compare_digest(hash_password(password, salt), stored_hash):
        return True, username.lower()

    return False, message


def get_save_file(username):
    return str(SAVES_FOLDER / username / "world_save.json")