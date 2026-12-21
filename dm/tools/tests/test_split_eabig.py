"""PEANUTS: EA BIG4 archives (eabig.py, shader_split.py ea_big_shaders): the table, then only members named .big or .fxo, through chunkzip, down to the GLSLC output
of an NXSHADER effect. Synthetic archives; no game files. EASF's key search (eabig.key_for) runs with a stand-in for AES: the cipher itself needs the phone's or the
Mac's AES and a game's main, which are not covered here."""
import hashlib
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

from test_unity_text_glslc import glslc_output, ss

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gfx/tools'))
import eabig


def big4(members):
    """A BIG4 archive of [(name, bytes)]: big-endian header, entry count, header length, then per entry offset, size and NUL-terminated name"""
    table = b''.join(struct.pack('>II', 0, 0) + nm.encode() + b'\0' for nm, _ in members)
    hlen = 16 + len(table)
    out, pos, rows = bytearray(), hlen, []
    for nm, d in members:
        rows.append(struct.pack('>II', pos, len(d)) + nm.encode() + b'\0'); out += d; pos += len(d)
    head = b'BIG4' + struct.pack('<I', hlen + len(out)) + struct.pack('>II', len(members), hlen) + b''.join(rows)
    assert len(head) == hlen
    return head + bytes(out)


def chunkzip(d, bs=0x400, al=16):
    """A chunkzip file: 'chunkzip', version 2, size, block size, block count, alignment, 12 zero bytes, then each raw-deflate block with its size and kind, its bytes
    starting on the alignment"""
    blocks = [d[i:i + bs] for i in range(0, len(d), bs)]
    out = bytearray(b'chunkzip' + struct.pack('>IIIII', 2, len(d), bs, len(blocks), al) + bytes(12))
    for b in blocks:
        z = zlib.compressobj(9, zlib.DEFLATED, -15); c = z.compress(b) + z.flush()
        out += bytes((-(len(out) + 8)) % al)
        out += struct.pack('>II', len(c), 1) + c
    return bytes(out)


def nxshader(glslc):
    return b'NXSHADER' + bytes(8) + glslc


class Big4(unittest.TestCase):
    def test_entries_and_chunkzip_round_trip(self):
        data = bytes(range(256)) * 13
        self.assertEqual(eabig.unchunk(chunkzip(data)), data)
        a = big4([('a.fxo', b'x' * 5), ('b/c.dds', b'y' * 3)])
        self.assertEqual(eabig.big4_entries(a[:eabig.big4_header_len(a[:16])], len(a)), [('a.fxo', 46, 5), ('b/c.dds', 51, 3)])   # header: 16 bytes + 8 + 'a.fxo\0' + 8 + 'b/c.dds\0'
        with self.assertRaises(eabig.Error): eabig.big4_entries(a[:eabig.big4_header_len(a[:16])], len(a) - 1)   # an entry past the archive's end
        with self.assertRaises(eabig.Error): eabig.unchunk(chunkzip(data)[:-1])                                 # a truncated block

    def test_scan_reads_the_effect_in_a_compressed_inner_archive(self):
        inner = big4([('effect.fxo', nxshader(glslc_output())), ('notes.txt', b'hello')])
        outer = big4([('data/fifarna/shader.big', chunkzip(inner)), ('data/model.dds', nxshader(glslc_output()))])   # .dds: not a shader member, left unread
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'datax.big'
            p.write_bytes(outer)
            _, keys, _, extra = ss.scan_file((str(p), p.name))
            self.assertEqual(extra, {})
            self.assertEqual([(v[0], v[1]) for v in keys.values()], [('/datax.big/data/fifarna/shader.big/effect.fxo#GLSLC@0x10', 'vs')])

    def scan(self, data):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'x.big'
            p.write_bytes(data)
            return ss.scan_file((str(p), p.name))

    def test_header_length_is_checked_against_the_file_and_a_cap(self):
        a = big4([('a.fxo', b'x')])
        huge = a[:12] + struct.pack('>I', 0xFFFFFFF0) + a[16:]
        with self.assertRaises(eabig.Error): eabig.big4_header_len(huge[:16], len(huge))
        with self.assertRaises(eabig.Error): eabig.big4_header_len(huge[:16])                       # above MAX_HEADER even without the file's size
        with self.assertRaises(eabig.Error): eabig.big4_header_len(a[:12] + struct.pack('>I', len(a) + 1) + a[16:], len(a))
        with self.assertRaises(eabig.Error): eabig.big4_header_len(a[:12] + struct.pack('>I', 8) + a[16:], len(a))
        self.assertEqual(eabig.big4_header_len(a[:16], len(a)), 16 + 8 + 6)

    def test_another_games_big4_file_goes_on_to_the_other_readers(self):
        a = big4([('a.fxo', b'x')])
        for data in (a[:12] + struct.pack('>I', 0xFFFFFFF0) + a[16:],   # header length beyond the file
                     b'BIG4' + bytes(60),                              # no entries, zero header length
                     a[:8] + struct.pack('>I', 9999) + a[12:]):         # entry count the header cannot hold
            _, keys, _, extra = self.scan(data)
            self.assertEqual((keys, extra), ({}, {}))

    def test_an_unreadable_ea_archive_does_not_stop_the_split(self):
        bad = chunkzip(b'z' * 3000)[:-5]   # a truncated chunk inside a well-formed BIG4 table
        _, keys, _, _ = self.scan(big4([('a.big', bad)]))
        self.assertEqual(keys, {})
        zst = bytearray(chunkzip(b'z' * 3000)); zst[:8] = b'chunzstd'; zst[0x28 + 4:0x28 + 8] = struct.pack('>I', 1)
        saved = dict(sys.modules)
        try:   # neither compression.zstd nor backports.zstd: ImportError, not an abort
            sys.modules['compression'] = None; sys.modules['backports'] = None
            _, keys, _, _ = self.scan(big4([('a.big', bytes(zst))]))
            self.assertEqual(keys, {})
        finally:
            sys.modules.clear(); sys.modules.update(saved)


def xor_cipher(key, data):   # stands in for AES-CBC (eabig._cbc_decrypt) in the key search tests: what matters is which key is tried, not the cipher
    return bytes(b ^ key[i % 16] for i, b in enumerate(data))


def easf(key, plain, name=b'datax   '):
    body = plain + bytes((-len(plain)) % 16)
    return b'EASF' + struct.pack('>I', len(plain)) + name + hashlib.sha256(plain[:32]).digest() + xor_cipher(key, body)


class EasfKeys(unittest.TestCase):
    def setUp(self):
        self.saved = eabig._cbc_decrypt
        eabig._cbc_decrypt = xor_cipher
        eabig._CANDS.clear()

    def tearDown(self):
        eabig._cbc_decrypt = self.saved
        eabig._CANDS.clear()

    def test_a_key_in_mains_registry_is_found(self):   # FIFA 23 Legacy Edition: {char name[8]; u8 key[16]} records in main's data, no compare in code
        key, other = bytes(range(1, 17)), bytes(range(101, 117))
        img = b'\0' * 64 + b'datax   ' + other + b'\0' * 8 + b'datax   ' + key + b'\0' * 32   # the first record's key does not decrypt the file: the second is kept
        d = easf(key, b'BIG4' + bytes(60))
        self.assertEqual(eabig.key_for(lambda: img, d), key)
        self.assertEqual(eabig.easf_decrypt(key, d), b'BIG4' + bytes(60))
        self.assertIsNone(eabig.key_for(lambda: img, easf(bytes(range(50, 66)), b'x' * 40)))   # no record of main decrypts it: left out

    def test_each_main_of_the_split_is_asked_newest_first_and_only_when_needed(self):
        old_key, new_key = bytes(range(1, 17)), bytes(range(21, 37))
        asked = []
        def main(n, k):
            def load(): asked.append(n); return b'datax   ' + k
            return load
        mains = lambda: [main('new', new_key), main('old', old_key)]
        self.assertEqual(eabig.key_for(mains, easf(new_key, b'n' * 48)), new_key)
        self.assertEqual(asked, ['new'])
        self.assertEqual(eabig.key_for(mains, easf(old_key, b'o' * 48)), old_key)   # a base game's file keyed by the base's own main
        self.assertEqual(asked, ['new', 'old'])
        self.assertEqual(eabig.key_for(mains, easf(old_key, b'p' * 48)), old_key)   # found again among the keys already searched: no main is read again
        self.assertEqual(asked, ['new', 'old'])


if __name__ == '__main__':
    unittest.main()
