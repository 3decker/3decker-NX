"""A loose zstd file that decodes past 256 MiB keeps its shaders. Another app's split spooled such a file to a temporary file and searched a bare mmap with
`b'BNSH…' in d`, which on an mmap only ever matches one byte, so the file was passed over as one without shaders (Ocarina of Time on Switch 2 lost its model
shaders). Here unzs decodes into bytes (zstd_bounded, up to max(GZIP_FLOOR, NEST times the file)). Synthetic bytes, no game files."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '01007BB017812000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

MARK = b'BNSH\0\0\0\0'
PAST = ss.LARGE_FILE + (1 << 20)   # decoded bytes before the marker: past the 256 MiB at which the other app spooled


class LargeZstd(unittest.TestCase):
    def test_marker_past_256_mib_is_found(self):
        with tempfile.TemporaryDirectory() as t:
            path = os.path.join(t, 'Model.bfsha.zs')
            c = ss.zstd_mod().ZstdCompressor(level=1); zero = bytes(1 << 20)
            with open(path, 'wb') as f:
                for _ in range(PAST // len(zero)): f.write(c.compress(zero))
                f.write(c.compress(b'xx' + MARK + bytes(64))); f.write(c.flush())
            d = ss.unzs(path)
        self.assertGreater(len(d), ss.LARGE_FILE)
        self.assertGreaterEqual(d.find(MARK), PAST)
        self.assertIn(MARK, d)   # the test the other app's bare mmap failed


if __name__ == '__main__': unittest.main()
