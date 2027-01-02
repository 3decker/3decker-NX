"""A buffer without a memory pool, a pointer that is no buffer (both Outlast games, reports #8252 and #8274), and a query with no memory pool at all (New Super Mario Bros. U Deluxe, report #3841), have no address and no mapping (dm/gfx/nvn/hle_nvn.c; Civilization VI, report #1764): dm/host/tests/t_nvn_bufpool.c with the host's own functions cut out, on any PC with
a C compiler"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


def pool_body(s):
    a = s.index('\nstatic int pool_null(') + 1; end = '    return (NVNbufferAddress)o->mem;\n}\n'
    out = s[a:s.index(end, a) + len(end)]
    return out + ''.join(next(x for x in s.split('\n') if x.startswith(f'NVN(nvnMemoryPool{n},')) + '\n' for n in ('GetFlags', 'Map', 'GetSize'))


def body():   # dm/host/tests/Makefile's sed
    s = (REPO / 'dm/gfx/nvn/hle_nvn.c').read_text(encoding='utf-8').replace('\r', '')
    a = s.index('\nstatic int buf_wild_game(') + 1
    return s[a:s.index('\n', s.index('\nNVN(nvnBufferGetMemoryOffset,') + 1) + 1] + pool_body(s)


class BufferPool(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_c(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'bufpool_body.h').write_text(body(), encoding='utf-8', newline='\n'); exe = str(Path(d) / 't.exe')
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Werror', '-I', d, '-o', exe, str(REPO / 'dm/host/tests/t_nvn_bufpool.c')], check=True)
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 't_nvn_bufpool: ok'), r.stdout + r.stderr)


if __name__ == '__main__': unittest.main()
