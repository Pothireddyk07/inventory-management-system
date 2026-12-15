import hashlib
import hmac
import os
import sqlite3
from datetime import datetime
from typing import Optional

from database import get_connection

ITERATIONS = 100_000


def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    if salt is None:
        salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        ITERATIONS,
    )
    return dk.hex(), salt


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    """Verify a plaintext password against a stored hash and salt."""
    computed_hash, _ = hash_password(password, salt)
    return hmac.compare_digest(computed_hash, stored_hash)


def seed_default_admin() -> None:
    """Create a default admin account on first launch if no users exist."""
    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            pw_hash, salt = hash_password("admin123")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                """
                INSERT INTO users (username, password_hash, salt, role, created_at)
                VALUES (?, ?, ?, 'admin', ?)
                """,
                ("admin", pw_hash, salt, now),
            )


def authenticate(username: str, password: str) -> Optional[dict]:
    """Authenticate a user and return their profile dict, or None on failure."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, salt, role FROM users WHERE username = ?",
            (username.strip().lower(),),
        ).fetchone()

    if row and verify_password(password, row["password_hash"], row["salt"]):
        return {"id": row["id"], "username": row["username"], "role": row["role"]}
    return None


def create_user(username: str, password: str, role: str) -> tuple[bool, str]:
    """Create a new admin or staff account."""
    clean_user = username.strip().lower()
    if len(clean_user) < 3:
        return False, "Username must be at least 3 characters."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    if role not in ("admin", "staff"):
        return False, "Role must be either 'admin' or 'staff'."

    pw_hash, salt = hash_password(password)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (username, password_hash, salt, role, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_user, pw_hash, salt, role, now),
            )
        return True, f"User '{clean_user}' ({role}) created successfully."
    except sqlite3.IntegrityError:
        return False, f"Username '{clean_user}' already exists."