"""3DECKER-NX: .DATNX archives (datnx.py, ssr_datnx.py), their LZHAM streams (lzham.py, dm/third_party/lzham as the APK's liblzham.so) and .pkdswitch packs read through their index
(ssr_pkd.py): LEGO Harry Potter Collection. Synthetic bytes only: no file of the game was read. The LZHAM streams and most cases are from seedds/nxnative and kencalx/NX18,
dm/tools/tests/test_split_datnx.py (MIT)."""
import base64
import contextlib
import ctypes
import io
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from test_split_gzip import REPO, fz, ss

sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import datnx  # noqa: E402
import lzham  # noqa: E402
import ssr_datnx  # noqa: E402
import ssr_pkd  # noqa: E402

# made by lzham_codec's compressor (dictionary 2^15, LZHAM_COMP_FLAG_WRITE_ZLIB_STREAM)
EMPTY = bytes.fromhex('0e88c000000001')
VS = base64.b64decode('DohCZ4Gqw0EnaYABdGgAgA/YT9/Qn9/QTU/RxQwAD9u3V4VjQSAAAnYQQAAEkPXUILDA7kcEjg==')
RAW_40K = bytes((i * 13 + (i >> 8)) & 0xff for i in range(40000))
LZ_40K = base64.b64decode(
    'DohAAAAAgADRonNEFOW2h11IKPnKm2w9Dd6vcEER4rOEXrUl9seYaToK26x9Th7vsIFSIvPElWY3'
    'B9ipeksb7L2OXy/wwZXSYzQE1aZ3SBjpuotcLP3On2AxAdKjdEUV5reIWSn6y5xtPg7foHFCEuO0'
    'hVYm98iZajsL3K1+Tx/gsYJTI/TFlmc4CNmqe0wc7b6PUCDxwpNkNQXWp3hJGeq7jF0t/s+QYTIC'
    '06R1RhbnuIlaKvvMnW4/D9ChckMT5LWGVyf4yZprPAzdrn9AEOGyg1Qk9caXaDkJ2qt8TR3uv4BR'
    'IfLDlGU2BteoeUoa67yNXi7/wJFiMwPUpXZHF+i5ilsr/M2ebz5IU+sBrcd3xm+CDm+CPm+C9m+C'
    'b1uCb4MKb4JupYIAgAAgCAACAIAlgH2+9IdOUEf4PZ/YD9gbP9gP3Ah/2A4f2B/YCZfYP9gP2AAf2'
    'A/Y+AfYD9gf2AALAHxZ6z5OUEf4b/+wAEAEcA4AAEAAAAwAAIAAAGgAAIAABYB7DNhYTlBH+GAhA'
    'AQAAOAAAAQAAMAACAAAAoAACACwedbHLQ5QR/jAAAAgADgAEAAwAAAgAZAAEALAeLcaQA5QR/jAA'
    'ACAAcAAgAGAAQADwAEAACx3rNAADlBH+MAAgAABwACAAYABAASAAIAWAHaw+UAOUEf4wACAAAHAA'
    'IABgAEAA8ABAAB1x0AAAII/zAAgAcAAAgAwAgGGAIAAdQlnAACCP8wAgBwAgBgAAQN8AMCDgtfk'
)
VS_RAW = fz.VS[0] + fz.VS[1]


def build(cc, out):   # as android/ondevice/build.sh makes liblzham.so; stdint.h is named because this library leaves it to others, and libstdc++ does not always bring it
    z = REPO / 'dm/third_party/lzham'
    return subprocess.run([cc, '-shared', '-O2', '-fno-strict-aliasing', '-DNDEBUG', '-w', '-include', 'stdint.h', *(['-static'] if sys.platform == 'win32' else ['-fPIC']), f'-I{z / "include"}', f'-I{z / "lzhamdecomp"}',
                           '-o', out, str(REPO / 'dm/gfx/tools/lzham_api.cpp'), *map(str, sorted((z / 'lzhamdecomp').glob('*.cpp')))], capture_output=True, text=True)


class Library(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = os.environ.get('CXX') or shutil.which('clang++') or shutil.which('g++') or shutil.which('c++')
        if not cc: raise unittest.SkipTest('no C++ compiler')
        cls.dir = tempfile.mkdtemp(prefix='lzham-'); cls.lib = os.path.join(cls.dir, 'lzham_test.dll' if sys.platform == 'win32' else 'liblzham.so')
        r = build(cc, cls.lib)
        if r.returncode: raise AssertionError(r.stderr)
        cls.env = mock.patch.dict(os.environ, {lzham.LIB_ENV: cls.lib}); cls.env.start()

    @classmethod
    def tearDownClass(cls):
        cls.env.stop(); lzham._libs.pop(cls.lib, None); shutil.rmtree(cls.dir, ignore_errors=True)   # (a loaded DLL stays on Windows)


class Lzham(Library):
    def test_streams(self):
        self.assertEqual(lzham.decompress(EMPTY, 0), b'')
        self.assertEqual(lzham.decompress(VS, len(VS_RAW)), VS_RAW)
        self.assertEqual(lzham.decompress(LZ_40K, len(RAW_40K)), RAW_40K)

    def test_refused(self):
        for why, data, size in (('ZLIB_HEADER', b'uncompressed bytes', 18), ('ADLER32', VS[:-1] + bytes([VS[-1] ^ 1]), len(VS_RAW)), ('LZHAM', VS[:-6], len(VS_RAW)),
                                ('LZHAM', VS, 16), ('LZHAM', LZ_40K, 16), ('decodes to', VS, len(VS_RAW) + 1), ('LZHAM', EMPTY, -1)):
            with self.subTest(why, size=size), self.assertRaisesRegex(ValueError, why): lzham.decompress(data, size)

    def test_hostile_streams_stay_inside_their_output(self):
        f, r = lzham.native(), random.Random(7)
        for i in range(3000):
            s = bytearray(r.choice((VS, LZ_40K)))
            for _ in range(r.randrange(1, 6)): s[r.randrange(2 if i % 4 else 0, len(s))] = r.randrange(256)
            s = bytes(s[:r.randrange(len(s) + 1)] if i % 5 == 0 else s); cap = r.choice((0, 1, 50, len(VS_RAW), 40000))
            out, n = ctypes.create_string_buffer(b'\xa5' * (cap + 64), cap + 64), ctypes.c_size_t(cap)
            f(s, len(s), ctypes.addressof(out) + 32, ctypes.byref(n), 15, lzham.COMPUTE_ADLER32 | lzham.READ_ZLIB_STREAM)
            self.assertEqual((out.raw[:32], out.raw[32 + cap:]), (b'\xa5' * 32, b'\xa5' * 32)); self.assertLessEqual(n.value, cap)


def compute(exit_at=8):
    ctl = bytearray(fz.VS[0]); code = bytearray(0x100)
    struct.pack_into('<I', ctl, 0x704, len(code)); struct.pack_into('<3I', ctl, 0x748, 64, 1, 1); struct.pack_into('<Q', code, 0, 1)
    if exit_at is not None: struct.pack_into('<Q', code, exit_at, 0xe30000000007000f)
    return bytes(ctl), bytes(code)


def archive(items, version=datnx.VERSION, marker=datnx.MARKER, extra=b''):   # items [(stored bytes, decoded size, flags)]
    body, records = b'', b''
    for stored, decoded, flags in items: records += struct.pack('<QIIII', datnx.HEADER + len(body) if stored else 0, marker, len(stored), decoded, flags); body += stored
    index = struct.pack('<iI', version, len(items)) + records + bytes(4 * len(items)) + extra
    return struct.pack('<QQ', datnx.HEADER + len(body), len(index)) + body + index


class Datnx(Library):
    def split(self, data, name='HARRY2.DATNX', parts=2):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as log:
            p = Path(tmp) / name; p.write_bytes(data)
            jobs, taken = ssr_datnx.jobs(ss._SS, [(str(p), 'harry2_dll/' + name)], parts)
            return taken == {str(p)}, [ss.scan_file(j) for j in jobs], log.getvalue()

    def test_shaders_of_every_kind_of_resource(self):
        cs, ps = compute(), fz.PS
        fake = b'ordinary asset' + ss.CTL_MAGIC + b'\xff' * 12 + bytes(0x10) + b''.join(compute(None)) + b'tail' + ss.CTL_MAGIC   # the magic in data that is no shader
        taken, got, _ = self.split(archive([(VS, len(VS_RAW), datnx.LZHAM), (ps[0] + bytes(0x100) + ps[1], len(ps[0] + ps[1]) + 0x100, datnx.RAW), (EMPTY, 0, datnx.LZHAM), (b'', 0, datnx.RAW),
                                            (fake, len(fake), datnx.RAW), (cs[0] + cs[1], len(cs[0] + cs[1]), datnx.RAW)]))
        self.assertTrue(taken); keys = {}
        for rel, found, pairs, extra in got: self.assertEqual((rel, pairs, extra), ('harry2_dll/HARRY2.DATNX', set(), {})); keys.update(found)
        self.assertEqual(set(keys), {ss.skey(*fz.VS), ss.skey(*ps), ss.skey(*cs)})
        self.assertEqual(keys[ss.skey(*fz.VS)][0], '/harry2_dll/HARRY2.DATNX#0#RAW@0x0')

    def test_a_damaged_resource_costs_itself_alone(self):
        bad = VS[:-1] + bytes([VS[-1] ^ 0xff])
        _, got, log = self.split(archive([(bad, len(VS_RAW), datnx.LZHAM), (fz.PS[0] + fz.PS[1], len(fz.PS[0] + fz.PS[1]), datnx.RAW)]), parts=1)
        (_, keys, _, extra), = got
        self.assertEqual(set(keys), {ss.skey(*fz.PS)}); self.assertEqual((extra[0], extra[2]), ('unreadable', 1)); self.assertIn('ADLER32', extra[1]); self.assertIn('HARRY2.DATNX#0', log)

    def test_damaged_archives_say_why(self):
        base = archive([(VS_RAW, len(VS_RAW), datnx.RAW)]); at = struct.unpack_from('<Q', base)[0]
        header, index = bytearray(base), bytearray(base); struct.pack_into('<Q', header, at + 8, 8); struct.pack_into('<Q', index, at + 8, at)
        for why, data in (('does not fit', base[:at + 12]), ('not those of', archive([(VS_RAW, len(VS_RAW), datnx.RAW)], extra=bytes(4))), ('marker', archive([(b'abcd', 4, datnx.RAW)], marker=7)),
                          ('unknown flags', archive([(b'abcd', 4, 0x01010101)])), ('stored as it is', archive([(b'abcd', 5, datnx.RAW)])), ('outside', bytes(header)), ('outside', bytes(index))):
            with self.subTest(why):
                taken, got, _ = self.split(data); (_, keys, _, extra), = got
                self.assertTrue(taken); self.assertEqual((keys, extra[0]), ({}, 'unreadable')); self.assertIn(why, extra[1])

    def test_other_files(self):
        self.assertEqual(self.split(b'not an archive of this kind' * 4)[:2], (False, []))
        self.assertEqual(self.split(archive([]))[:2], (True, []))

    def test_no_decoder(self):
        with mock.patch.dict(os.environ):
            os.environ.pop(lzham.LIB_ENV)
            _, got, _ = self.split(archive([(VS, len(VS_RAW), datnx.LZHAM)])); self.assertIn('no decoder', got[0][3][1])
            self.assertEqual(len(self.split(archive([(VS_RAW, len(VS_RAW), datnx.RAW)]))[1][0][1]), 1)   # an archive without LZHAM needs none


class Pack(unittest.TestCase):
    """launcher_dll/launcher.pkdswitch: one member of the pack is stored as it is, where the walk from stream to stream ended"""
    def scan(self, members, index=True, head=ssr_pkd.PKD, change=None):   # members [(bytes, packed)]
        d, idx = head + struct.pack('<I', len(members)), b''
        for m, packed in members:
            z = zlib.compress(m) if packed else m
            idx += struct.pack('<4I', len(m), len(z) if packed else 0, len(d), 0); d += z
        idx = ssr_pkd.PKD + struct.pack('<I', len(members)) + idx
        if change: idx = change(idx)
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            p = Path(tmp) / 'launcher.pkdswitch'; p.write_bytes(d)
            if index: p.with_suffix('.pkiswitch').write_bytes(idx)
            return ss.scan_file((str(p), 'launcher_dll/launcher.pkdswitch'))

    def test_a_member_that_is_not_compressed(self):
        vs, ps = fz.glslc([fz.VS]), fz.glslc([fz.PS])
        members = [(b'BMF font', True), (vs, True), (b'8 bytes.', False), (ps, True)]
        for head in (ssr_pkd.PKD, bytes(8)):
            _, keys, _, extra = self.scan(members, head=head)
            self.assertEqual((set(keys), extra), ({ss.skey(*fz.VS), ss.skey(*fz.PS)}, {}))
        self.assertEqual(self.scan(members, index=False)[3][0], 'unreadable')   # as before

    def test_the_index_gives_the_walks_labels(self):
        members = [(b'BMF font', True), (fz.glslc([fz.VS]), True), (fz.glslc([fz.PS]), True)]
        self.assertEqual(self.scan(members), self.scan(members, index=False))   # Red Dead Redemption's map names them
        self.assertEqual(self.scan(members), self.scan(members, change=lambda i: i[:20]))   # an index that is not this pack's: the walk

    def test_an_index_whose_members_do_not_fit(self):
        """Red Dead Redemption's pack was read from stream to stream before the index was: a member that is not what the index says sends it back there"""
        members = [(b'BMF font', True), (fz.glslc([fz.VS]), True), (fz.glslc([fz.PS]), True)]
        longer = lambda i: i[:12] + struct.pack('<I', 9) + i[16:]     # the first member's length
        shorter = lambda i: i[:12] + struct.pack('<I', 7) + i[16:]
        inside = lambda i: i[:20] + struct.pack('<I', 14) + i[24:]    # its offset: no zlib stream there
        for change in (longer, shorter, inside): self.assertEqual(self.scan(members, change=change), self.scan(members, index=False))

    def test_another_head(self):
        """A .pkdswitch that is no PKD pack: this reader takes it only with an index that describes it, and a member that does not fit leaves it to the plain scan"""
        members = [(fz.glslc([fz.VS]), False), (fz.glslc([fz.PS]), False), (b'BMF font', True)]
        want = {ss.skey(*fz.VS), ss.skey(*fz.PS)}; bad = lambda i: i[:12 + 32] + struct.pack('<I', 9) + i[12 + 36:]
        for kw in ({'index': False}, {'change': lambda i: i[:20]}, {'change': bad}, {}):
            _, keys, _, extra = self.scan(members, head=bytes(8), **kw); self.assertEqual((set(keys), extra), (want, {}), kw)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'a.pkdswitch'; p.write_bytes(bytes(64)); p.with_suffix('.pkiswitch').write_bytes(bytes(64))
            self.assertFalse(ssr_pkd.takes(ss, str(p), 'a.pkdswitch', bytes(16), ()))


if __name__ == '__main__': unittest.main()
