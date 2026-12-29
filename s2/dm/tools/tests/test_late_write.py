"""DM_VK_LATE_WRITE's bookkeeping (vka_late_write.h), run alone."""
from pathlib import Path
import subprocess
import tempfile
import unittest

import hostcc  # noqa: E402


class LateWrite(unittest.TestCase):
    def test_bookkeeping(self):
        source = Path(__file__).with_name("late_write.c")
        with tempfile.TemporaryDirectory() as tmp:
            hostcc.run(["cc", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined", source, "-o", Path(tmp) / "lw"], check=True)
            subprocess.run([Path(tmp) / "lw"], check=True)


if __name__ == "__main__":
    unittest.main()
