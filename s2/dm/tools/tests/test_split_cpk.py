#!/usr/bin/env python3
"""CRI CPK CRILAYLA native C decoder (dm/gfx/tools/cpk_crilayla.c) 
Verifies bit-for-bit equivalence with the Python decoder across all length/offset forms, ASan/UBSan safety on malformed streams,
and one reader for a range of entries. From Asterwake #150 (Senooy), GPL-3.0; for the Switch 1 and the Switch 2 tools."""
import atexit
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / 'dm/gfx/tools'), str(REPO / 'dm/tools/tests')]
import cpk

_libnxcpk = []


def libnxcpk():
    """Compile dm/gfx/tools/cpk_crilayla.c once with the host C compiler; None when cc is absent."""
    if not _libnxcpk:
        lib = None
        if shutil.which('cc'):
            tmp = tempfile.mkdtemp()
            atexit.register(shutil.rmtree, tmp, True)
            lib = os.path.join(tmp, 'libnxcpk.dylib' if sys.platform == 'darwin' else 'libnxcpk.so')
            src = os.path.join(os.path.dirname(os.path.abspath(cpk.__file__)), 'cpk_crilayla.c')
            r = subprocess.run(
                ['cc', '-dynamiclib' if sys.platform == 'darwin' else '-shared', '-fPIC', '-O3', '-Wall', '-Wextra', '-Werror', '-o', lib, src],
                capture_output=True, text=True,
            )
            if r.returncode:
                raise AssertionError(f'libnxcpk does not build:\n{r.stdout}{r.stderr}')
        _libnxcpk.append(lib)
    return _libnxcpk[0]


def encode_crilayla(raw, *, ops=None, trail=b''):
    """Encode raw (>= 0x100 bytes) into a valid CRILAYLA buffer.
    ops: optional list of ('lit', byte) or ('ref', back, ln) tokens in reverse decode order;
    when omitted, uses a greedy backwards LZ matcher covering all CRILAYLA length tiers."""
    assert len(raw) >= 0x100
    prefix = raw[:0x100]
    usz = len(raw) - 0x100
    bits = []

    def emit(val, n):
        bits.append(format(val, f'0{n}b'))

    if ops is None:
        w = len(raw) - 1
        while w >= 0x100:
            best_len, best_back = 0, 0
            max_back = min(8194, len(raw) - 1 - w)
            max_len = min(w - 0x100 + 1, 600)
            if max_back >= 3 and max_len >= 3:
                # Search a few candidate distances (small RLE + recent + far) to exercise every path.
                for back in range(3, min(max_back + 1, 96)):
                    ln = 0
                    while ln < max_len and raw[w - ln] == raw[w + back - ln]:
                        ln += 1
                    if ln > best_len:
                        best_len, best_back = ln, back
                        if best_len == max_len:
                            break
            if best_len >= 3:
                emit(1, 1)
                emit(best_back - 3, 13)
                rem = best_len - 3
                if rem < 3:
                    emit(rem, 2)
                else:
                    emit(3, 2); rem -= 3
                    if rem < 7:
                        emit(rem, 3)
                    else:
                        emit(7, 3); rem -= 7
                        if rem < 31:
                            emit(rem, 5)
                        else:
                            emit(31, 5); rem -= 31
                            while rem >= 255:
                                emit(255, 8); rem -= 255
                            emit(rem, 8)
                w -= best_len
            else:
                emit(0, 1)
                emit(raw[w], 8)
                w -= 1
    else:
        for op in ops:
            if op[0] == 'lit':
                emit(0, 1)
                emit(op[1], 8)
            else:
                _, back, ln = op
                emit(1, 1)
                emit(back - 3, 13)
                rem = ln - 3
                if rem < 3:
                    emit(rem, 2)
                else:
                    emit(3, 2); rem -= 3
                    if rem < 7:
                        emit(rem, 3)
                    else:
                        emit(7, 3); rem -= 7
                        if rem < 31:
                            emit(rem, 5)
                        else:
                            emit(31, 5); rem -= 31
                            while rem >= 255:
                                emit(255, 8); rem -= 255
                            emit(rem, 8)

    bitstr = ''.join(bits)
    if len(bitstr) % 8:
        bitstr += '0' * (8 - len(bitstr) % 8)
    comp = bytes(int(bitstr[i:i + 8], 2) for i in range(0, len(bitstr), 8))[::-1]
    return b'CRILAYLA' + struct.pack('<II', usz, len(comp)) + comp + prefix + trail


def make_utf_table(table_name, columns, rows):
    """Build a minimal big-endian CRI @UTF table (storage 0x50 per-row, types 4/6/0xa)."""
    strings = bytearray(b'<NULL>\0')
    str_off = {}

    def intern(s):
        if s not in str_off:
            str_off[s] = len(strings)
            strings.extend(s.encode('utf-8') + b'\0')
        return str_off[s]

    tn = intern(table_name)
    col_defs = bytearray()
    row_width = 0
    fmts = {4: ('>I', 4), 6: ('>Q', 8), 0xa: ('>I', 4)}
    for name, typ in columns:
        col_defs.append(0x50 | typ)
        col_defs.extend(struct.pack('>I', intern(name)))
        row_width += fmts[typ][1]
    row_bytes = bytearray()
    for r in rows:
        for name, typ in columns:
            val = r[name]
            if typ == 0xa:
                val = intern(val)
            row_bytes.extend(struct.pack(fmts[typ][0], val))
    rows_off = 0x18 + len(col_defs)
    strings_off = rows_off + len(row_bytes)
    data_off = strings_off + len(strings)
    body = struct.pack('>HHIIIHHI', 0, rows_off, strings_off, data_off, tn, len(columns), row_width, len(rows))
    body += bytes(col_defs) + bytes(row_bytes) + bytes(strings)
    return b'@UTF' + struct.pack('>I', len(body)) + body


def make_cpk(entries):
    """Build a valid CRI CPK archive from [(dir_name, file_name, stored_bytes, extract_size), ...]."""
    content_off = 0x800
    toc_rows = []
    content = bytearray()
    for dname, fname, stored, esize in entries:
        off = len(content)
        content.extend(stored)
        if len(content) % 16:
            content.extend(bytes(16 - len(content) % 16))
        toc_rows.append({
            'DirName': dname,
            'FileName': fname,
            'FileSize': len(stored),
            'ExtractSize': esize,
            'FileOffset': off,
        })
    toc_off = content_off + len(content)
    hdr_utf = make_utf_table('CpkHeader', [('TocOffset', 6), ('ContentOffset', 6)], [{'TocOffset': toc_off, 'ContentOffset': content_off}])
    toc_utf = make_utf_table(
        'CpkTocInfo',
        [('DirName', 0xa), ('FileName', 0xa), ('FileSize', 4), ('ExtractSize', 4), ('FileOffset', 6)],
        toc_rows,
    )
    out = bytearray(toc_off + 0x10 + len(toc_utf))
    out[0:4] = b'CPK '
    struct.pack_into('<II', out, 4, 0xff, len(hdr_utf))
    out[0x10:0x10 + len(hdr_utf)] = hdr_utf
    out[content_off:content_off + len(content)] = content
    out[toc_off:toc_off + 4] = b'TOC '
    struct.pack_into('<II', out, toc_off + 4, 0xff, len(toc_utf))
    out[toc_off + 0x10:toc_off + 0x10 + len(toc_utf)] = toc_utf
    return bytes(out)


class NativeCrilayla(unittest.TestCase):
    def setUp(self):
        self.lib = libnxcpk()
        if not self.lib:
            self.skipTest('no C compiler for libnxcpk')

    def both(self, stream):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(cpk.CPK_LIB_ENV, None)
            py = cpk.crilayla(stream)
        with mock.patch.dict(os.environ, {cpk.CPK_LIB_ENV: self.lib}):
            c = cpk.crilayla(stream)
        return py, c

    def test_edge_lengths_offsets_and_overlaps(self):
        cases = []
        # 1. Empty tail (usz == 0)
        cases.append(('empty_tail', bytes(range(256)), encode_crilayla(bytes(range(256)), ops=[])))
        # 2. Trailing alignment bytes after raw 0x100 prefix
        raw_pad = bytes((i * 37) & 0xff for i in range(0x100 + 64))
        cases.append(('trailing_pad', raw_pad, encode_crilayla(raw_pad, trail=b'\xaa\xbb\xcc\xdd')))
        # 3. Pure literals (random bytes)
        rng = random.Random(12345)
        lit_raw = bytes(rng.randrange(256) for _ in range(0x100 + 513))
        cases.append(('all_literals', lit_raw, encode_crilayla(lit_raw, ops=[('lit', b) for b in reversed(lit_raw[0x100:])])))
        # 4. Exact length tiers: 3, 4, 5, 6, 12, 13, 16, 17, 43, 44, 298, 299, 600 (multi-255)
        for ln in (3, 4, 5, 6, 12, 13, 16, 17, 43, 44, 298, 299, 600):
            tail = b'ABCD' * ((ln + 32) // 4 + 2)
            raw = bytes(range(256)) + tail
            cases.append((f'tier_ln_{ln}', raw, encode_crilayla(raw)))
        # 5. Overlapping RLE matches (back < ln) including period 3, 4, 5, 7, 15
        for back in (3, 4, 5, 7, 15):
            seed = bytes(range(10, 10 + back))
            raw = bytes(range(256)) + seed * 80
            ops = [('lit', b) for b in reversed(seed)] + [('ref', back, len(raw) - 0x100 - back)]
            cases.append((f'rle_back_{back}', raw, encode_crilayla(raw, ops=ops)))
        # 6. Maximum offset (back == 8194 = 0x1fff + 3)
        block = bytes((i * 19 + 3) & 0xff for i in range(40))
        mid = bytes((i * 73 + 11) & 0xff for i in range(8194 - len(block)))
        raw_max = bytes(range(256)) + block + mid + block
        ops_max = [('lit', b) for b in reversed(mid + block)] + [('ref', 8194, len(block))]
        cases.append(('max_offset_8194', raw_max, encode_crilayla(raw_max, ops=ops_max)))
        # 7. Exact back == ln boundary (ln=16 and ln=17)
        for ln in (16, 17):
            pat = bytes((i * 29 + 5) & 0xff for i in range(ln))
            raw = bytes(range(256)) + pat + pat
            ops = [('lit', b) for b in reversed(pat)] + [('ref', ln, ln)]
            cases.append((f'back_eq_ln_{ln}', raw, encode_crilayla(raw, ops=ops)))

        for name, expected, stream in cases:
            with self.subTest(case=name):
                py, c = self.both(stream)
                self.assertEqual(py, expected)
                self.assertEqual(c, expected)
                self.assertIsInstance(c, bytes)

    def test_random_fuzz_parity(self):
        rng = random.Random(20261230)
        for i in range(150):
            prefix = rng.randbytes(0x100)
            parts = []
            for _ in range(rng.randint(1, 25)):
                kind = rng.randrange(4)
                if kind == 0:
                    parts.append(rng.randbytes(rng.randint(1, 32)))
                elif kind == 1:
                    pat = rng.randbytes(rng.randint(1, 8))
                    parts.append(pat * rng.randint(2, 40))
                elif kind == 2:
                    parts.append(bytes([rng.randrange(256)]) * rng.randint(4, 350))
                else:
                    if parts:
                        parts.append(rng.choice(parts)[:64])
            raw = prefix + b''.join(parts)
            stream = encode_crilayla(raw)
            py, c = self.both(stream)
            self.assertEqual(py, raw, f'python mismatch on case {i}')
            self.assertEqual(c, raw, f'C mismatch on case {i}')

    def test_a_named_library_that_does_not_load(self):
        with mock.patch.dict(os.environ, {cpk.CPK_LIB_ENV: os.path.join(tempfile.gettempdir(), 'no-such-libnxcpk.so')}):
            with self.assertRaises(ValueError):
                cpk.crilayla(encode_crilayla(bytes(0x110)))

    def test_the_library_refuses_malformed_streams(self):
        good = encode_crilayla(bytes(range(256)) + b'hello world!' * 20)
        bad_cases = [
            b'',
            b'NOTCRILAYLA' + bytes(300),
            b'CRILAYLA' + bytes(4),
            b'CRILAYLA' + struct.pack('<II', 10, 0xffffffff) + bytes(300),
            b'CRILAYLA' + struct.pack('<II', 10, 0) + bytes(0xff),   # short raw prefix
            b'CRILAYLA' + struct.pack('<II', 10, 0) + bytes(0x100),  # 0 comp bytes for usz=10
            good[:0x10] + b'\xff' * 4 + bytes(0x100),                # OOB backreference
        ]
        # Match running past 0x100 into raw prefix (ln=10 with usz=4)
        overrun = encode_crilayla(bytes(0x104), ops=[('lit', 1), ('ref', 3, 10)])
        bad_cases.append(overrun)
        with mock.patch.dict(os.environ, {cpk.CPK_LIB_ENV: self.lib}):
            for idx, bad in enumerate(bad_cases):
                with self.subTest(idx=idx):
                    with self.assertRaises(ValueError):
                        cpk.native()(bad, struct.unpack_from('<I', bad, 8)[0] if len(bad) >= 12 else 10)

    def outcome(self, stream, lib):
        """The bytes, or that the reader refused the stream"""
        with mock.patch.dict(os.environ, {cpk.CPK_LIB_ENV: lib} if lib else {}):
            if not lib: os.environ.pop(cpk.CPK_LIB_ENV, None)
            try: return cpk.crilayla(stream)
            except (ValueError, IndexError): return 'refused'

    def test_cut_and_damaged_streams_end_alike(self):
        rng, seen = random.Random(150), set()
        raw = rng.randbytes(0x100) + b''.join(rng.randbytes(rng.randint(1, 9)) * rng.randint(1, 30) for _ in range(40))
        good = encode_crilayla(raw)
        for i in range(600):
            bad = bytearray(good)
            if i % 3 == 0: bad = bad[:rng.randrange(len(bad))]
            else:
                for _ in range(rng.randint(1, 4)): bad[rng.randrange(8 if i % 3 == 1 else 16, len(bad))] = rng.randrange(256)
                if struct.unpack_from('<I', bad, 8)[0] > 1 << 20: continue   # a size no archive here has
            py, c = self.outcome(bytes(bad), None), self.outcome(bytes(bad), self.lib)
            self.assertEqual(py, c, f'case {i}')
            seen.add(type(py))
        self.assertEqual(seen, {bytes, str}, 'both kinds of end were met')

    def test_whole_archive_alike(self):
        rng = random.Random(7)
        raws = [rng.randbytes(0x100) + rng.randbytes(20) * 90 for _ in range(6)]
        archive = make_cpk([('dir', f'{i}.dat', encode_crilayla(r) if i % 2 else r, len(r)) for i, r in enumerate(raws)])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'test.cpk'
            p.write_bytes(archive)
            ents = cpk.files(str(p))
            for lib in (None, self.lib):
                with mock.patch.dict(os.environ, {cpk.CPK_LIB_ENV: lib} if lib else {}):
                    self.assertEqual([cpk.read(str(p), e) for e in cpk.each(str(p), ents)], raws)
            p.write_bytes(archive[:0x900])   # cut inside the first files
            with mock.patch.dict(os.environ, {cpk.CPK_LIB_ENV: self.lib}):
                with self.assertRaises(ValueError): [cpk.read(str(p), e) for e in cpk.each(str(p), ents)]

    def test_asan_ubsan_c_harness(self):
        src = os.path.join(os.path.dirname(os.path.abspath(cpk.__file__)), 'cpk_crilayla.c')
        harness = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
int cpk_crilayla(const uint8_t *src, size_t src_len, uint8_t *dst, size_t dst_len);
static void wr32(uint8_t *p, uint32_t v) {
    p[0] = v & 0xff; p[1] = (v >> 8) & 0xff; p[2] = (v >> 16) & 0xff; p[3] = (v >> 24) & 0xff;
}
int main(void) {
    uint8_t dst[512];
    uint8_t buf[512];
    memset(buf, 0, sizeof(buf));
    /* NULL and bad headers */
    assert(cpk_crilayla(NULL, 300, dst, 256) < 0);
    assert(cpk_crilayla(buf, 300, NULL, 256) < 0);
    assert(cpk_crilayla(buf, 8, dst, 256) < 0);
    memcpy(buf, "CRILAYLA", 8);
    /* csz overflow & short prefix */
    wr32(buf + 8, 16); wr32(buf + 12, 0xffffffffu);
    assert(cpk_crilayla(buf, 300, dst, 0x110) < 0);
    wr32(buf + 8, 0); wr32(buf + 12, 0);
    assert(cpk_crilayla(buf, 0x10f, dst, 0x100) < 0);
    /* Valid empty tail */
    for (int i = 0; i < 0x100; i++) buf[0x10 + i] = (uint8_t)i;
    assert(cpk_crilayla(buf, 0x110, dst, 0x100) == 0);
    assert(memcmp(dst, buf + 0x10, 0x100) == 0);
    /* Wrong dst_len */
    assert(cpk_crilayla(buf, 0x110, dst, 0x101) < 0);
    /* Truncated bitstream */
    wr32(buf + 8, 4); wr32(buf + 12, 0);
    assert(cpk_crilayla(buf, 0x110, dst, 0x104) < 0);
    /* OOB backreference (top bit 1, offset 0 -> back=3 at first output byte w=dst_len-1) */
    wr32(buf + 8, 10); wr32(buf + 12, 2);
    buf[0x10] = 0x00; buf[0x11] = 0x80;
    assert(cpk_crilayla(buf, 0x112, dst, 0x10a) < 0);
    /* Multi-255 extended length overrun into raw prefix */
    wr32(buf + 8, 6); wr32(buf + 12, 16);
    memset(buf + 0x10, 0xff, 16);
    assert(cpk_crilayla(buf, 0x120, dst, 0x106) < 0);
    puts("ASAN_OK");
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            driver = Path(tmp) / 'driver.c'
            exe = Path(tmp) / 'driver'
            driver.write_text(harness)
            r = subprocess.run(
                ['cc', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                 str(driver), src, '-o', str(exe)],
                capture_output=True, text=True,
            )
            if r.returncode != 0:
                self.skipTest(f'ASan/UBSan unavailable: {r.stderr[:200]}')
            run = subprocess.run([str(exe)], capture_output=True, text=True, check=True)
            self.assertIn('ASAN_OK', run.stdout)

    def test_held_reuses_single_open_and_ignores_mocked_read(self):
        raw = bytes(range(256)) + b'shader-data' * 30
        comp = encode_crilayla(raw)
        archive = make_cpk([('dir', 'a.dat', comp, len(raw)), ('dir', 'b.dat', comp, len(raw))])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'test.cpk'
            p.write_bytes(archive)
            ents = cpk.files(str(p))
            opens = 0
            real_open = cpk.open

            def counting_open(*a, **kw):
                nonlocal opens
                opens += 1
                return real_open(*a, **kw)

            with mock.patch.dict(os.environ, {cpk.CPK_LIB_ENV: self.lib}), mock.patch.object(cpk, 'open', counting_open):
                with cpk.held(str(p)):
                    self.assertEqual(cpk.read(str(p), ents[0]), raw)
                    self.assertEqual(cpk.read(str(p), ents[1]), raw)
            self.assertEqual(opens, 1)
            # Mocked read never opens the non-existent path inside held()
            with mock.patch.object(cpk, 'read', lambda path, e: b'ok'):
                with cpk.held('/nonexistent/mocked.cpk'):
                    self.assertEqual(cpk.read('/nonexistent/mocked.cpk', ('x',)), b'ok')


if __name__ == '__main__':
    unittest.main()
