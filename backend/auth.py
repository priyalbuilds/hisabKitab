"""Password hashing and signed JWT sessions for local Hisab Kitab accounts.

The code here handles passwords and account access. Read it before changing it.
"""

import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
import time

from backend.database import get_connection

PASSWORD_HASH_ROUNDS = 310_000
SESSION_LENGTH_SECONDS = 7 * 24 * 60 * 60
SESSION_COOKIE_NAME = "hisabkitab_session"


def encode_base64_url(value):
    """Encode bytes for a JWT without the extra equals signs at the end."""
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("utf-8")


def decode_base64_url(value):
    """Decode one part of a JWT, adding back any padding it needs."""
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def initialize_auth():
    """Create the account table and the private key used to sign JWTs."""
    connection = get_connection()

    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS app_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                session_version INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                signing_key TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO auth_settings (id, signing_key)
            VALUES (1, ?)
            """,
            (secrets.token_urlsafe(48),),
        )
        connection.commit()
    finally:
        connection.close()


def get_signing_key():
    """Read the private key from SQLite."""
    connection = get_connection()

    try:
        row = connection.execute(
            "SELECT signing_key FROM auth_settings WHERE id = 1"
        ).fetchone()
    finally:
        connection.close()

    if row is None:
        initialize_auth()
        return get_signing_key()

    return row["signing_key"].encode("utf-8")


def user_count():
    """Count the accounts currently registered in this database."""
    connection = get_connection()

    try:
        result = connection.execute("SELECT COUNT(*) FROM app_users").fetchone()
        return result[0]
    finally:
        connection.close()


def create_user(username, password):
    """Create an account. Return its ID, or None if its name is already used."""
    clean_username = username.strip()
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_HASH_ROUNDS,
    )
    saved_password = (
        f"{PASSWORD_HASH_ROUNDS}$"
        f"{encode_base64_url(salt)}$"
        f"{encode_base64_url(password_hash)}"
    )

    connection = get_connection()

    try:
        cursor = connection.execute(
            "INSERT INTO app_users (username, password_hash) VALUES (?, ?)",
            (clean_username, saved_password),
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        connection.close()


def verify_user(username, password):
    """Return the account if its password matches, otherwise return None."""
    connection = get_connection()

    try:
        user = connection.execute(
            """
            SELECT id, username, password_hash, session_version
            FROM app_users
            WHERE username = ?
            """,
            (username.strip(),),
        ).fetchone()
    finally:
        connection.close()

    if user is None:
        # Do similar hashing work when the username does not exist.
        hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            b"hisabkitab-login-check",
            PASSWORD_HASH_ROUNDS,
        )
        return None

    try:
        rounds_text, salt_text, password_hash_text = user[
            "password_hash"
        ].split("$", 2)
        salt = decode_base64_url(salt_text)
        expected_hash = decode_base64_url(password_hash_text)
        entered_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            int(rounds_text),
        )
    except (ValueError, TypeError):
        return None

    if hmac.compare_digest(entered_hash, expected_hash):
        return dict(user)

    return None


def make_session(user_id):
    """Create an HS256 JWT (a signed token) for the browser's session cookie."""
    connection = get_connection()

    try:
        user = connection.execute(
            "SELECT session_version FROM app_users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        connection.close()

    if user is None:
        return None

    issued_at = int(time.time())
    claims = {
        "sub": user_id,
        "ver": user["session_version"],
        "iat": issued_at,
        "exp": issued_at + SESSION_LENGTH_SECONDS,
    }
    header = {"alg": "HS256", "typ": "JWT"}
    encoded_header = encode_base64_url(
        json.dumps(header, separators=(",", ":")).encode("utf-8")
    )
    encoded_claims = encode_base64_url(
        json.dumps(claims, separators=(",", ":")).encode("utf-8")
    )
    unsigned_token = f"{encoded_header}.{encoded_claims}"
    signature = hmac.new(
        get_signing_key(),
        unsigned_token.encode("utf-8"),
        hashlib.sha256,
    ).digest()

    return f"{unsigned_token}.{encode_base64_url(signature)}"


def get_session_user(token):
    """Verify a JWT and return its account, or None when the token is invalid."""
    if not token:
        return None

    try:
        encoded_header, encoded_claims, encoded_signature = token.split(".")
        unsigned_token = f"{encoded_header}.{encoded_claims}"
        expected_signature = hmac.new(
            get_signing_key(),
            unsigned_token.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        received_signature = decode_base64_url(encoded_signature)

        if not hmac.compare_digest(received_signature, expected_signature):
            return None

        header = json.loads(decode_base64_url(encoded_header))
        claims = json.loads(decode_base64_url(encoded_claims))
        if header.get("alg") != "HS256":
            return None
        if int(claims.get("exp", 0)) < int(time.time()):
            return None

        connection = get_connection()
        try:
            user = connection.execute(
                """
                SELECT id, username, session_version
                FROM app_users
                WHERE id = ?
                """,
                (int(claims["sub"]),),
            ).fetchone()
        finally:
            connection.close()

        if user is None:
            return None
        if int(claims.get("ver", -1)) != user["session_version"]:
            return None

        return dict(user)
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        return None


def invalidate_sessions(user_id):
    """Change the account version so its existing JWTs stop working."""
    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE app_users
            SET session_version = session_version + 1
            WHERE id = ?
            """,
            (user_id,),
        )
        connection.commit()
    finally:
        connection.close()


def assign_old_records_to_first_user():
    """Keep older records under the first account after the ownership migration."""
    connection = get_connection()

    try:
        first_user = connection.execute(
            "SELECT id FROM app_users ORDER BY id LIMIT 1"
        ).fetchone()
        if first_user is None:
            return

        owner_id = first_user["id"]
        for table_name in ("expenses", "incomes"):
            connection.execute(
                f"UPDATE {table_name} SET user_id = ? WHERE user_id IS NULL",
                (owner_id,),
            )

        connection.commit()
    finally:
        connection.close()
