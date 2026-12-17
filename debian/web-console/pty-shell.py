#!/usr/bin/python3
"""Acquire the PTY after exec, avoiding preexec_fn in a threaded Python server."""
import fcntl
import os
import termios

fcntl.ioctl(0, termios.TIOCSCTTY, 0)
os.execvpe("/bin/bash", ["/bin/bash", "--login"], os.environ)
