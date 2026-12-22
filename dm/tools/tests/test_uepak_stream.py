"""PEANUTS (#343): uepak.job writes each archive to disk as the pak yields it and the Oodle job record by record, and uepak.finish reads the job output and
the archives as maps (Mortal Kombat 1 1.29.0's build ran a 12 GB phone out of memory, MemoryError in finish). The results are the same bytes as before."""
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
import uepak


def fstr(s):
    b = s.encode() + b'\0'
    return struct.pack('<i', len(b)) + b


def archive(records):
    """A version 2 shader code archive of (stored bytes, raw size) records"""
    header = struct.pack('<5I', 2, 0, 0, 0, len(records))
    entries, offset = bytearray(), 0
    for stored, raw in records:
        entries.extend(struct.pack('<QIIB', offset, len(stored), raw, 3)); offset += len(stored)
    return header + entries + struct.pack('<II', 0, 0) + b''.join(s for s, _ in records)


def pak(path, files):
    """A version 7 pak of stored files {name: bytes}"""
    body, index = bytearray(), bytearray()
    for name, data in files.items():
        entry = struct.pack('<qqqi', len(body), len(data), len(data), 0) + hashlib.sha1(data).digest() + struct.pack('<BI', 0, 0)
        index += fstr(name) + entry; body += entry + data
    index = fstr('../../../') + struct.pack('<i', len(files)) + index
    footer = struct.pack('<BIIQQ', 0, uepak.PAK_MAGIC, 7, len(body), len(index)) + hashlib.sha1(index).digest()
    Path(path).write_bytes(bytes(body) + index + footer)


class Stream(unittest.TestCase):
    def test_stored_file_in_pieces(self):
        data = bytes(range(256)) * 9 + b'tail'
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, 'a.pak'); pak(p, {'x.bin': data, 'empty.bin': b''})
            k = uepak.Pak(p)
            try:
                with mock.patch.object(uepak.Pak, 'STORED_PIECE', 64):
                    pieces = list(k.chunks('x.bin'))
                    self.assertGreater(len(pieces), 30)
                    self.assertEqual(b''.join(pieces), data)
                    out = os.path.join(tmp, 'x.out')
                    with open(out, 'wb') as f: self.assertEqual(k.read_to('x.bin', f), len(data))
                    self.assertEqual(Path(out).read_bytes(), data)
                self.assertEqual(k.read('x.bin'), data)
                self.assertEqual(k.read('empty.bin'), b'')
            finally:
                k.f.close()

    def test_job_and_finish(self):
        try:
            import lz4.block  # noqa: F401  (job tries LZ4 before it asks for Oodle)
        except ImportError:
            self.skipTest('no LZ4 module')
        plain = b'LSLG-stored-shader'
        oodle = [(b'\x8c\x06not-lz4-at-all-' + bytes([i]) * 7, b'LSLG-decoded-%d' % i * 3) for i in range(3)]
        recs = [(plain, len(plain))] + [(c, len(r)) for c, r in oodle]
        stored_only = archive([(plain, len(plain))])
        with tempfile.TemporaryDirectory() as tmp:
            romfs, work, out = (os.path.join(tmp, d) for d in ('romfs', 'work', 'out'))
            os.makedirs(romfs)
            p = os.path.join(romfs, 'pakchunk0-Switch.pak')
            pak(p, {'Game/Content/ShaderArchive-Game.ushaderbytecode': archive(recs), 'Game/Content/ShaderArchive-Global.ushaderbytecode': stored_only})
            with mock.patch.object(uepak, 'unreal_paks', return_value=[p]), mock.patch.object(uepak, 'io_tocs', return_value=[]), \
                    mock.patch.object(uepak, 'archive_names', return_value={}), mock.patch.object(uepak, 'Keys', return_value=lambda pak: None):
                listing, n = uepak.job(romfs, 'main', work)
            self.assertEqual(n, 3)
            self.assertEqual({x['name']: x['compressed'] for x in listing}, {'ShaderArchive-Game.ushaderbytecode': 3, 'ShaderArchive-Global.ushaderbytecode': 0})
            self.assertEqual(sorted(os.listdir(os.path.join(work, 'archives'))), ['ShaderArchive-Game.ushaderbytecode', 'ShaderArchive-Global.ushaderbytecode'])   # no .src left
            job = Path(work, 'oodle.job').read_bytes()
            want = struct.pack('<II', uepak.JOB_MAGIC, 3) + b''.join(struct.pack('<II', len(c), len(r)) + c for c, r in oodle)
            self.assertEqual(job, want)
            self.assertEqual(json.loads(Path(work, 'job.json').read_text())['records'], [['ShaderArchive-Game.ushaderbytecode', i] for i in (1, 2, 3)])
            # the host's answers, as ue_ondevice writes them; then finish
            Path(work, 'oodle.job.out').write_bytes(struct.pack('<II', uepak.OUT_MAGIC, 3) + b''.join(struct.pack('<I', len(r)) + r for _, r in oodle))
            self.assertEqual(sorted(uepak.finish(work, out)), ['ShaderArchive-Game.ushaderbytecode', 'ShaderArchive-Global.ushaderbytecode'])
            raws = [plain] + [r for _, r in oodle]
            self.assertEqual(Path(out, 'ShaderArchive-Game.ushaderbytecode').read_bytes(), archive([(r, len(r)) for r in raws]))
            self.assertEqual(Path(out, 'ShaderArchive-Global.ushaderbytecode').read_bytes(), stored_only)
            # a cut job output is a ValueError (the split's [RED] line), not an index error
            Path(work, 'oodle.job.out').write_bytes(struct.pack('<II', uepak.OUT_MAGIC, 3) + struct.pack('<I', 1000) + b'short')
            with self.assertRaisesRegex(ValueError, 'cut short'): uepak.finish(work, os.path.join(tmp, 'out2'))


if __name__ == '__main__':
    unittest.main()
