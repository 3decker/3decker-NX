"""Local wireless: a host takes a station whose game gave another SecurityMode with the same passphrase, and refuses another passphrase (dm/peanuts/coop). The module's own C
checks, t_coop_sec_hash and t_peanuts_local (a host and a station on 127.0.0.1). Linux with make and a C compiler, else skipped."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parents[2] / 'dm/host/tests'
CC = shutil.which('clang') or shutil.which('cc')


@unittest.skipUnless(sys.platform == 'linux' and CC and shutil.which('make'), 'needs Linux, make and a C compiler')
class LocalWirelessSecurity(unittest.TestCase):
    def test_c_checks(self):
        for target in ('coop-sec-hash', 'peanuts-local'):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as b:
                r = subprocess.run(['make', '-C', str(TESTS), target, f'CLANG={CC}', f'B={b}'], capture_output=True, text=True, timeout=300)
                self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
                self.assertIn(' 0 failed', r.stdout)


if __name__ == '__main__':
    unittest.main()
