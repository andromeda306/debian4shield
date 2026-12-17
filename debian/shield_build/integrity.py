"""Shared streaming integrity checks for build artifacts."""
import hashlib
from pathlib import Path, PurePosixPath


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_hashes(root, hashes, *, required=(), rebuilt=(), label="Build input"):
    """Check a receipt's relative file inventory within its declared root."""
    if not isinstance(hashes, dict) or not hashes:
        raise ValueError(f"{label} inventory is empty or invalid")
    if missing := set(required) - hashes.keys():
        raise ValueError(f"{label} receipt is missing: {', '.join(sorted(missing))}")
    for name, expected in hashes.items():
        if (not isinstance(name, str) or not name or PurePosixPath(name).is_absolute()
                or ".." in PurePosixPath(name).parts or str(PurePosixPath(name)) != name):
            raise ValueError(f"Invalid {label} path: {name}")
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"Invalid {label} path: {name}")
        if not path.is_file():
            raise ValueError(f"{label} missing: {name}")
        if name not in rebuilt and digest(path) != expected:
            raise ValueError(f"{label} changed: {name}")


def checked(data, expected_digest, expected_size):
    if len(data) != int(expected_size) or hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError('Signed-index size/hash mismatch')


def require(condition, message='Artifact verification failed'):
    if not condition:
        raise ValueError(message)
