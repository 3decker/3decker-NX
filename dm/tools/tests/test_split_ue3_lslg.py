"""shader_split: an Unreal Engine 3 game whose shaders are LSLG records (ue3_lslg_shaders, Bulletstorm: Duke of Switch Edition, report #3270): in the global cache as they are, in a package
compressed whole and in one with a summary and LZ4 chunks. A broken record is said and left out. Synthetic bytes only."""
import contextlib
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import lz4.block

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
import fuzz_shader_split as fz
ss = fz.ss
BLOCK = 0x20000


def record(shader, tag):
    (_, _, ctl, code), = ss.glslc_shaders(fz.glslc([shader]), 'x', need=False)
    r = b'LSLG' + tag + b'\0\0Shader.usf\0\0' + struct.pack('<I', len(code)) + bytes(code) + struct.pack('<I', len(ctl)) + bytes(ctl) + bytes(24)
    return struct.pack('<I', len(r)) + r, ss.skey(bytes(ctl), bytes(code))


def chunk(raw):
    blocks = [raw[i:i + BLOCK] for i in range(0, len(raw), BLOCK)]
    packed = [lz4.block.compress(b, store_size=False) for b in blocks]
    return (ss.UE3_TAG + struct.pack('<III', BLOCK, sum(map(len, packed)), len(raw))
            + b''.join(struct.pack('<II', len(p), len(b)) for p, b in zip(packed, blocks)) + b''.join(packed))


class Lslg(unittest.TestCase):
    def setUp(self):
        self.r, self.keys = zip(record(fz.VS, b'SV'), record(fz.PS, b'SP'))
        self.body = bytes(0x300) + b'\0\0\0'.join(self.r) + bytes(BLOCK)   # two blocks

    def scan(self, name, data):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as log:
            (Path(t) / name).write_bytes(data)
            return ss.scan_file((str(Path(t) / name), 'StormGame/CookedSwitch/' + name))[1], log.getvalue()

    def both(self, name, data):
        keys, log = self.scan(name, data)
        self.assertEqual(log, ''); self.assertEqual(set(keys), set(self.keys)); self.assertEqual(sorted(v[1] for v in keys.values()), ['ps', 'vs'])

    def test_global_cache(self): self.both('GlobalShaderCache-Switch.bin', b'BMSG' + self.body)
    def test_whole_package(self): self.both('Startup.xxx', chunk(self.body) + bytes(0x100))
    def test_package_with_chunks(self): self.both('BSStart.xxx', ss.UE3_TAG + struct.pack('<HH', 888, 0) + bytes(0x100) + chunk(self.body) + chunk(bytes(0x40)))

    def test_a_broken_record_is_said(self):
        i = self.body.index(b'\x34\x12\x76\x98')
        keys, log = self.scan('GlobalShaderCache-Switch.bin', b'BMSG' + self.body[:i] + b'\0' + self.body[i + 1:])
        self.assertEqual(list(keys), [self.keys[1]]); self.assertIn('1 LSLG shader records do not check out', log)


if __name__ == '__main__': unittest.main()
