"""Shared stdlib-only web password hashing/configuration (also used by installer)."""
import argparse
import getpass
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import tempfile


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return f"{salt}:{digest}"


def password_matches(password, encoded):
    return hmac.compare_digest(password_hash(password, encoded.split(":")[0]), encoded)


def write_config(path, user, password):
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user) or user == "root":
        raise ValueError("Invalid non-root console user")
    if not password:
        raise ValueError("Password cannot be empty")
    path = Path(path)
    config = {"SHIELD_WEB_USER": user, "SHIELD_WEB_PASSWORD_HASH": password_hash(password),
              "SHIELD_WEB_PORT": "8080", "SHIELD_WEB_BIND": "0.0.0.0"}
    fd, temporary = tempfile.mkstemp(prefix=".web-console-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write("".join(f"{key}={value}\n" for key, value in config.items()))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True)
    parser.add_argument("--user", required=True)
    args = parser.parse_args()
    write_config(args.file, args.user, os.environ.get("SHIELD_WEB_PASSWORD") or getpass.getpass("Web console password: "))
