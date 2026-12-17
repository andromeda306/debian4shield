"""Mount and state checks shared by the disposable appliance rehearsal."""
import ctypes
import hashlib
import os

MS_RDONLY, MS_BIND, MS_MOVE = 1, 4096, 8192
LIBC = ctypes.CDLL(None, use_errno=True)


def mount(source, target, filesystem=None, flags=0, data=None):
    if LIBC.mount(os.fsencode(source), os.fsencode(target), filesystem, ctypes.c_ulong(flags), data):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))


def database_hashes(directory):
    return {str(file.relative_to(directory)): hashlib.sha256(file.read_bytes()).hexdigest()
            for file in sorted(directory.rglob("*"))
            if file.is_file() and (file.suffix == ".db" or file.name.endswith(("-wal", "-journal")))}
