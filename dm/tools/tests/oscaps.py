"""What this OS lets a test do, for skipUnless: symlinks (Windows: admin or Developer Mode only) and os.fork (not on Windows)."""
import os
import tempfile
from pathlib import Path


def _can_symlink():
    with tempfile.TemporaryDirectory() as d:
        try:
            (Path(d) / 'link').symlink_to(Path(d) / 'target')
            return True
        except (OSError, NotImplementedError):
            return False


CAN_SYMLINK = _can_symlink()
HAVE_FORK = hasattr(os, 'fork')


def phone_calls():
    """os.pread and the user's ids where the OS lacks them (Windows), for a test of code that only runs on the phone. pread puts the position back: not for two threads on
    one descriptor"""
    def pread(fd, n, at):
        was = os.lseek(fd, 0, os.SEEK_CUR)
        try:
            os.lseek(fd, at, os.SEEK_SET)
            return os.read(fd, n)
        finally: os.lseek(fd, was, os.SEEK_SET)
    for name, call in (('pread', pread), ('getuid', lambda: 0), ('getgid', lambda: 0)):
        if not hasattr(os, name): setattr(os, name, call)
