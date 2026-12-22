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
