"""A buffer without a memory pool has no address and no mapping (dm/gfx/nvn/hle_nvn.c; Civilization VI, report #1764): dm/host/tests/t_nvn_bufpool.c with the host's own functions cut out, on any PC with
a C compiler"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


def body():   # dm/host/tests/Makefile's sed
    s = (REPO / 'dm/gfx/nvn/hle_nvn.c').read_text(encoding='utf-8').replace('\r', '')
    a = s.index('\nstatic int buf_no_pool(') + 1
    return s[a:s.index('\n', s.index('\nNVN(nvnBufferMap,') + 1) + 1]


class BufferPool(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_c(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'bufpool_body.h').write_text(body(), encoding='utf-8', newline='\n'); exe = str(Path(d) / 't.exe')
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Werror', '-I', d, '-o', exe, str(REPO / 'dm/host/tests/t_nvn_bufpool.c')], check=True)
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 't_nvn_bufpool: ok'), r.stdout + r.stderr)


if __name__ == '__main__': unittest.main()
