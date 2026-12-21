"""A loose zstd file that decodes past 256 MiB keeps its shaders. Another app's split (Ocarina of Time, Model.Product.110…bfsha.zs: 41 MiB that decodes to
320 MiB, its model shaders) spooled such a file to a temporary file and searched a bare mmap with `b'BNSH…' in d`, which on an mmap only ever matches one byte: the
file was passed over as one without shaders. Here unzs decodes into bytes and a mapped file goes through romfs.mapped_bytes, whose `in` searches. Synthetic bytes;
NX_TEST_OOT_NUP (a .nup of the game, read only) also checks the real file."""
import contextlib
import io
import mmap
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/tools'), str(REPO / 'dm/gfx/tools')]
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0400486024DEC000'   # shader_split loads a profile at import
import shader_split as ss
import romfs
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

MARK = b'BNSH\0\0\0\0'
PAST = ss.LARGE_FILE + (1 << 20)   # decoded bytes before the marker: past the 256 MiB at which another app spooled


class LargeZstd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.addCleanup(lambda: __import__('shutil').rmtree(self.tmp))

    def test_marker_past_256_mib_is_found(self):
        path = os.path.join(self.tmp, 'Model.bfsha.zs')
        z = ss.zstd_mod(); c = z.ZstdCompressor(level=1); zero = bytes(1 << 20)
        with open(path, 'wb') as f:
            for _ in range(PAST // len(zero)): f.write(c.compress(zero))
            f.write(c.compress(b'xx' + MARK + bytes(64))); f.write(c.flush())
        d = ss.unzs(path)
        self.assertGreater(len(d), ss.LARGE_FILE)
        self.assertGreaterEqual(d.find(MARK), PAST)
        self.assertIn(MARK, d)   # the test another app's bare mmap failed
        self.assertTrue(ss.may_hold_shaders(d))

    def test_mapped_bytes_searches_like_bytes(self):
        path = os.path.join(self.tmp, 'a.pak')
        Path(path).write_bytes(bytes(1 << 20) + b'xx' + MARK + bytes(1 << 20))
        with open(path, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as bare:
            self.assertFalse(MARK in bare, 'Python changed: a bare mmap now searches for a run of bytes')   # why mapped_bytes exists
        with open(path, 'rb') as f, romfs.mapped_bytes(f) as d:
            self.assertTrue(MARK in d and ss.may_hold_shaders(d))
            self.assertFalse(b'BAHS' in d)

    @unittest.skipUnless(os.environ.get('NX_TEST_OOT_NUP') and Path(os.environ.get('NX_TEST_OOT_NUP', '')).is_file(), 'NX_TEST_OOT_NUP: no Ocarina of Time .nup')
    def test_ocarina_model_shaders(self):
        nup = os.environ['NX_TEST_OOT_NUP']
        top = next(f'{nup}:{p}/romfs' for p in ('update/131072', 'base') if romfs.exists(f'{nup}:{p}/romfs/Shader'))
        rel = 'Shader/Model.Product.110.product.Nin_Ounce_NVN2.bfsha.zs'
        saved = dict(ss.ZDICTS); self.addCleanup(lambda: (ss.ZDICTS.clear(), ss.ZDICTS.update(saved)))
        ss.ZDICTS.update(ss.zs_dicts(top))
        with contextlib.redirect_stdout(io.StringIO()): r = ss.scan_file((f'{top}/{rel}', rel))
        self.assertGreaterEqual(len(r[1]), 13183, 'the profile maps 13,183 keys of this file (shader_map.tsv)')


if __name__ == '__main__': unittest.main()
