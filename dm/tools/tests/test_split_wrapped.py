# 3DECKER-NX: the shader readers for CryEngine's caches, Bethesda's BSA, Rebellion's Asura archives and the EMZ wrapper, on synthetic data (no game data)
import gzip, io, struct, sys, tempfile, unittest, zipfile, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fuzz'))
import fuzz_shader_split as fixture

ss = fixture.ss
import cry_cpck, ssr_asura, ssr_bsa, ssr_zlib_main   # beside shader_split.py, on the path since fuzz_shader_split's import
VS, PS = fixture.VS, fixture.PS
KEYS = {ss.skey(*VS): ('vs', *VS), ss.skey(*PS): ('ps', *PS)}


def scan(data, name):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / name; p.write_bytes(data)
        return ss.scan_file((str(p), name))


def got(keys): return {k: v[1:4] for k, v in keys.items()}


def lzss_literals(b):
    return b''.join(b'\xff' + b[i:i + 8] for i in range(0, len(b), 8))


def cpck(stages, packed):
    body, entries = bytearray(16), []
    for i, (ctl, code) in enumerate(stages):
        e = b'head' + code + ctl
        if packed: e = struct.pack('<I', len(e)) + lzss_literals(e)
        entries.append((0x1000 + i, len(e) | packed << 31, len(body))); body += e
    struct.pack_into('<4s3I', body, 0, b'CPCK', 10, len(entries), len(body))
    return bytes(body) + b''.join(struct.pack('<3I', *e) for e in entries)


def record(stage_header, ctl, code):
    body = struct.pack('<4I', 16, len(ctl), 16 + len(ctl), len(code)) + ctl + code
    return struct.pack('<II', ssr_bsa.RECORD, len(body)).ljust(stage_header, b'\0') + body


FXP = struct.pack('<II', 1, 1) + record(0x28, *VS) + record(0x50, *PS)


def bsa(name, body, packed):
    if packed:
        import lz4.frame
        body = struct.pack('<I', len(body)) + lz4.frame.compress(body)
    names, folder = name + b'\0', b'\x08shaders\0'
    index, dirs_size = 36, 8
    names_at = index + 24 + len(folder) + 16
    data_at = names_at + len(names)
    head = struct.pack('<4s8I', b'BSA\0', 0x69, index, 3 | (4 if packed else 0), 1, 1, dirs_size, len(names), 0)
    assert 1 + dirs_size == len(folder)
    return head + struct.pack('<QI4xQ', 1, 1, index + 24 + len(names)) + folder + struct.pack('<QII', 2, len(body), data_at) + names + body


class Wrapped(unittest.TestCase):
    def test_cryengine_cache_loose_and_in_a_zip_with_backslash_names(self):
        for packed in (0, 1):
            data = cpck([VS, PS], packed)
            _, keys, pairs, _ = scan(data, 'a.fxcb')
            self.assertEqual((got(keys), pairs), (KEYS, set()))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z: z.writestr('Shaders/Cache/a.fxcb', data)
        raw = bytearray(buf.getvalue()); raw[30:50] = b'Shaders\\Cache\\a.fxcb'
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'a.pak'; p.write_bytes(raw)
            jobs, taken = ss.zip_jobs([(str(p), 'a.pak')])
            self.assertEqual(taken, {str(p)})
            self.assertEqual(got(ss.scan_file(jobs[0])[1]), KEYS)

    def test_lzss_ring_starts_with_spaces(self):
        self.assertEqual(cry_cpck.cry_lzss(ss, b'\x01A\x00\x00', 4, 't'), b'A   ')

    def test_cache_without_a_directory_and_an_entry_out_of_bounds(self):
        self.assertEqual(cry_cpck.cpck_shaders(ss, b'CPCK' + bytes(40), 't'), [])
        bad = bytearray(cpck([VS], 0)); struct.pack_into('<I', bad, len(bad) - 4, len(bad))
        with self.assertRaises(SystemExit): cry_cpck.cpck_shaders(ss, bytes(bad), 't')

    def test_empty_zip_placeholder(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z: z.writestr('empty', b'')
        with zipfile.ZipFile(buf) as z:
            z.getinfo('empty').compress_type = 8
            self.assertEqual(ss.zip_member(z, 'empty'), b'')

    def test_bsa(self):
        for packed in (False, True):
            _, keys, pairs, _ = scan(bsa(b'Lighting.fxp', FXP, packed), 'Shaders.bsa')
            self.assertEqual((got(keys), pairs), (KEYS, set()))
        self.assertEqual(scan(bsa(b'Lighting.txt', FXP, False), 'Misc.bsa')[1], {})
        self.assertEqual(scan(bsa(b'Lighting.fxp', FXP[:-9], False), 'Bad.bsa')[3][0], 'unreadable')

    def test_asura(self):
        # odd offsets, code right after, right before and at the next multiple of 16; and one control section with nothing beside it
        zstd = ss.zstd_mod()
        d = b'Asura   ' + b'x' * 5 + VS[0] + VS[1] + b'y' * 7 + PS[1] + PS[0] + b'z' * 3
        packed = zstd.compress(d)
        _, keys, pairs, extra = scan(b'AsuraZsb' + struct.pack('<II', len(packed), len(d)) + packed, 'a.asr')
        self.assertEqual((got(keys), pairs, extra), (KEYS, set(), {}))
        d = b'q' * 3 + VS[0]; d += b'\0' * (-len(d) % 16) + VS[1]
        self.assertEqual([x[1:] for x in ssr_asura.asura_shaders(ss, d, 't')], [('vs', *VS)])
        self.assertEqual(ssr_asura.asura_shaders(ss, VS[0] + b'n' * 0x1000, 't'), [])
        self.assertEqual(scan(b'AsuraZsb' + struct.pack('<II', 1, 1) + packed[:-20], 'cut.asr')[3][0], 'unreadable')

    def test_emz(self):
        z = zlib.compressobj(9, zlib.DEFLATED, -15); raw = fixture.bnsh(); body = z.compress(raw) + z.flush()
        wrapped = struct.pack('<4sIII', b'#EMZ', 0, len(raw), 16) + body
        want = []; ss.scan_blob(raw, '/a', want); have = []; ss.scan_blob(wrapped, '/a', have)
        self.assertTrue(want); self.assertEqual(have, want)
        self.assertEqual(got(scan(wrapped, 'a.emz')[1]), {ss.skey(*x[2:]): x[1:] for x in want})
        for bad in (wrapped[:-5], struct.pack('<4sIII', b'#EMZ', 0, len(raw) - 1, 16) + body):
            with self.assertRaises(SystemExit): ss.scan_blob(bad, '/a', [])

    def test_fenrir_gzip_records(self):
        raw = fixture.bnsh(); struct.pack_into('<I', raw := bytearray(raw), 0x1c, len(raw)); g = gzip.compress(raw)
        want = []; ss.scan_blob(bytes(raw), '/a', want)
        for head in (b'HSPK' + bytes(12), b'other'):
            have = []; ss.scan_blob(head + ss.NSGZ + struct.pack('<Q', len(g)) + g + b'tail', '/a', have)
            self.assertTrue(want); self.assertEqual([x[1:] for x in have], [x[1:] for x in want])
        self.assertEqual(ss.nsgz_shaders(b'text NSGZ     and more text', 'main', 1 << 20), [])
        for bad in (b'HSPK' + ss.NSGZ + struct.pack('<Q', 9) + b'x' * 9, b'HSPK' + ss.NSGZ + struct.pack('<Q', len(g) - 1) + g):
            with self.assertRaises(SystemExit): ss.scan_blob(bad, '/a', [])

    def test_zlib_outputs_in_main_only_for_its_game(self):
        main = b'x\x9c junk' + zlib.compress(fixture.glslc([VS, PS])) + b'z' * 9 + zlib.compress(b'#version 450')
        self.assertEqual([x[1:] for x in ssr_zlib_main.streams(ss, main, 'main')], [('vs', *VS), ('ps', *PS)])
        self.assertEqual(ssr_zlib_main.scan_main(ss, main, 'main'), [])


if __name__ == '__main__': unittest.main()
