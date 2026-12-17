#!/usr/bin/python3
"""Durably flush bounded diagnostic files and their directory, not all of root."""
import os
import stat
import sys


def flush(directory, names):
    if not 1 <= len(names) <= 4 or any(not n or n in ('.', '..') or '/' in n for n in names):
        raise ValueError('Expected up to four plain evidence filenames')
    parent = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    synced = 0
    try:
        for name in names:
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
            except FileNotFoundError:
                continue  # Previous-boot snapshots do not exist on the first boot.
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 2097152:
                    raise ValueError('Refusing anomalous evidence file: '+name)
                os.fsync(fd)
                synced += 1
            finally:
                os.close(fd)
        if not synced:
            raise ValueError('No evidence files found')
        os.fsync(parent)  # Persist snapshot rename and boot-ID directory entries.
    finally:
        os.close(parent)


if __name__ == '__main__':
    flush(sys.argv[1], sys.argv[2:])
