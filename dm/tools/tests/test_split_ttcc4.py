"""TT Games' DAT archives of index layout -13 (ttcc4.py, LEGO Star Wars: The Skywalker Saga): the shader members found by the hash of their path, their Oodle, DFLT and stored
chunks, and the control / code pairs of TT's serialized programs. Synthetic bytes only. Most cases from seedds/nxnative f1cc3fd, dm/tools/tests/test_split_ttdat.py (seedds, MIT)."""
# 3DECKER-NX
import contextlib
import io
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from test_split_gzip import REPO, fz, ss

sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import ttcc4  # noqa: E402


def archive(payload, raw=None, compact=False, extra_hashes=()):
    names = b'shaders\0sample.nnx_shaders\0unrelated.bin\0'
    rows = struct.pack('>I4H', 0xffffffff, 0, 0, 0, 0)
    rows += struct.pack('>I4H', 0, 0, 0, 0, 0)
    rows += struct.pack('>I4H', 8, 1, 0, 0, 1)
    rows += struct.pack('>I4H', 27, 0, 0, 0, 2)
    count, at = 2 + len(extra_hashes), 0x100
    # Records differ from name order on purpose, and the name record's file index is zero: only the hash of the full path finds the shader
    records = struct.pack('>QIIQII', 8, 4, 4, at | (9 << 56), len(payload), len(payload) if raw is None else raw)
    records += struct.pack('>QII', 8, 4, 4) * len(extra_hashes)
    hashes = struct.pack(f'>{count}Q', ttcc4.name_hash('unrelated.bin'), ttcc4.name_hash('shaders/sample.nnx_shaders'), *extra_hashes)
    body = names + bytes(4) + rows + struct.pack('>iI', -13, count) + records + hashes
    table = struct.pack('>I8si4I', 28 + len(body), ttcc4.MAGIC, -13, 2, count, 4, len(names)) + body
    off = (at + len(payload) + 255) & ~255
    pointer = (0xffffffff ^ ((off >> 8) - 1)) if compact else off
    return struct.pack('<II', pointer, len(table)) + b'data' + bytes(at - 12) + payload + bytes(off - at - len(payload)) + table


class Ttcc4(unittest.TestCase):
    def split(self, data, name='GAME.DAT'):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as log:
            path = Path(tmp) / name; path.write_bytes(data)
            jobs, taken = ss.ttdat_jobs([(str(path), path.name)])
            self.assertEqual(taken, {str(path)} if jobs else set())
            return [ss.scan_file(j) for j in jobs], log.getvalue()

    def test_hash_maps_name_to_record_and_compact_index_pointer(self):
        ctl, code = fz.VS; payload = ctl + code
        for compact in (False, True):
            with self.subTest(compact=compact), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'GAME.DAT'; path.write_bytes(archive(payload, compact=compact))
                self.assertTrue(ttcc4.is_cc4(str(path)))
                entries = ttcc4.entries(str(path)); assert entries is not None
                self.assertEqual(entries, [('shaders/sample.nnx_shaders', 0x100, len(payload), len(payload))])
                self.assertEqual(ttcc4.read(io.BytesIO(path.read_bytes()), entries[0], None), payload)

    def test_only_shader_members_are_read(self):
        ctl, code = fz.VS
        (done,), log = self.split(archive(ctl + code))
        rel, keys, pairs, extra = done
        self.assertEqual(list(keys), [ss.skey(ctl, code)])
        self.assertEqual((rel, pairs, extra), ('GAME.DAT', set(), {}))
        self.assertTrue(list(keys.values())[0][0].startswith('/GAME.DAT/shaders/sample.nnx_shaders#RAW@'))   # the profile's shader_map.tsv has these names
        self.assertNotIn('[RED]', log)

    def test_reflection_between_control_and_code(self):
        ctl, code = fz.VS
        result = ss.ttdat_programs(ctl + bytes(0x5a8) + code, 'older')
        self.assertEqual([v[1:] for v in result], [('vs', ctl, code)])
        with self.assertRaises(SystemExit): ss.ttdat_programs(ctl + bytes(0x5a8) + code + code, 'ambiguous')
        with self.assertRaises(SystemExit): ss.ttdat_programs(ctl + bytes(0x5a8) + ctl + code, 'next record')

    def test_a_loose_shader_can_share_control_bytes_with_glslc(self):
        ctl, code = fz.VS
        other_code = code[:-1] + bytes([code[-1] ^ 1])
        found = ss.ttdat_programs(fz.glslc([fz.VS]) + ctl + other_code, 'mixed')
        self.assertEqual([v[1:] for v in found], [('vs', ctl, code), ('vs', ctl, other_code)])

    def test_chunked_oodle_and_stored_chunk(self):
        payload = struct.pack('<4sII', b'OODL', 3, 10) + b'cmp' + struct.pack('<4sII', b'OODL', 4, 4) + b'last'
        decoder = mock.Mock(return_value=b'decoded123')
        self.assertEqual(ttcc4.read(io.BytesIO(payload), ('test', 0, len(payload), 14), decoder), b'decoded123last')
        decoder.assert_called_once_with(b'cmp', 10)

    def test_oodle_member_reaches_the_splitter(self):
        ctl, code = fz.VS; raw = ctl + code
        payload = struct.pack('<4sII', b'OODL', 3, len(raw)) + b'cmp'
        with mock.patch.object(ss, 'oodle', return_value=raw) as decoder, tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'GAME.DAT'; path.write_bytes(archive(payload, raw=len(raw)))
            jobs, _ = ss.ttdat_jobs([(str(path), path.name)])
            found = []
            ss.ttdat_shaders(jobs[0][0], jobs[0][1], jobs[0][2][1], found)
        decoder.assert_called_once_with(b'cmp', len(raw))
        self.assertEqual([v[1:] for v in found], [('vs', ctl, code)])

    def test_dflt_shader_reaches_the_splitter(self):
        ctl, code = fz.VS; raw = ctl + code
        encoder = zlib.compressobj(wbits=-15, strategy=zlib.Z_FIXED)
        packed = encoder.compress(raw) + encoder.flush()
        (done,), _ = self.split(archive(struct.pack('<4sII', b'DFLT', len(packed), len(raw)) + packed, raw=len(raw)), 'DLC.DAT')
        self.assertEqual(list(done[1]), [ss.skey(ctl, code)])

    def test_damaged_member_is_named_and_left_out(self):
        (done,), _ = self.split(archive(struct.pack('<4sII', b'DFLT', 4, 9) + b'\7bad', raw=9))
        self.assertEqual(done[1], {})

    def test_shared_hash_of_a_shader_is_an_error(self):
        done, log = self.split(archive(b'bytes', extra_hashes=(ttcc4.name_hash('shaders/sample.nnx_shaders'),)))
        self.assertEqual(done, [])
        self.assertIn('the DAT index cannot be read', log)


if __name__ == '__main__':
    unittest.main()
