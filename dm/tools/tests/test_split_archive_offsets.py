"""Three readers' sizes and offsets: a CPK whose table of contents is at the end of the file (cpk.files), a one-block file of a version 11 Unreal pak whose block size field
rounds down (uepak.Pak.entry), and Koei Tecmo's chunked .gz in 128 KB chunks (ssr_kt). Synthetic data, no game files needed."""
import os, struct, sys, tempfile, unittest, zlib
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100199023B2E000'   # shader_split loads a profile at import; other tests expect no default game
import cpk, ssr_kt, uepak
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def utf_row(row):
    """A CRI @UTF table of one row, every column stored per row: strings (type 0xa) and u64s (6)"""
    strs = b'\0'; at = {}
    for s in ['T', *row, *(v for v in row.values() if isinstance(v, str))]:
        if s not in at: at[s] = len(strs); strs += s.encode() + b'\0'
    cols = b''.join(bytes([0x50 | (0xa if isinstance(v, str) else 6)]) + struct.pack('>I', at[k]) for k, v in row.items())
    data = b''.join(struct.pack('>I', at[v]) if isinstance(v, str) else struct.pack('>Q', v) for v in row.values())
    ro = 0x18 + len(cols); so = ro + len(data); body = cols + data + strs
    return b'@UTF' + struct.pack('>I', 0x18 + len(body)) + struct.pack('>HHIIIHHI', 1, ro, so, so + len(strs), at['T'], len(row), len(data), 1) + body


class CpkToc(unittest.TestCase):
    def archive(self, tmp, toc_at, content, offset, body, at):
        head = utf_row(dict(TocOffset=toc_at, ContentOffset=content))
        toc = utf_row(dict(DirName='nested', FileName='file.dat', FileOffset=offset, FileSize=len(body), ExtractSize=len(body)))
        d = bytearray(0x3000); d[at:at + len(body)] = body
        for o, magic, t in ((0, b'CPK ', head), (toc_at, b'TOC ', toc)): d[o:o + 0x10 + len(t)] = magic + struct.pack('<III', 0, len(t), 0) + t
        p = Path(tmp) / 'data.cpk'; p.write_bytes(d); return p

    def test_toc_at_the_end_and_after_the_header(self):
        body = b'payload'
        with tempfile.TemporaryDirectory() as tmp:
            for toc_at, content, offset, at in ((0x2000, 0x1000, 0x800, 0x1000), (0x800, 0x1000, 0x800, 0x1000), (0x800, 0, 0x800, 0x1000)):
                with self.subTest(toc=hex(toc_at), content=hex(content)):
                    p = self.archive(tmp, toc_at, content, offset, body, at)
                    es = cpk.files(p); self.assertEqual([(e[0], e[1]) for e in es], [('nested/file.dat', at)])
                    self.assertEqual(cpk.read(p, es[0]), body)


class PakOneBlock(unittest.TestCase):
    def test_the_block_holds_the_whole_file(self):
        for field in (0, 2048 >> 11):   # FINAL FANTASY RESONANCE stores 0, Vice City's rounds 2,244 down to 2,048
            bits = field | 1 << 6 | 1 << 23 | 7 << 29   # one block, compression method 1, every size in 32 bits
            enc = struct.pack('<IIII', bits, 0x100, 2244, 900)
            p = SimpleNamespace(version=11, enc=enc, files={'A.uexp': 0}, path='x.pak', methods=['Oodle'])
            e = uepak.Pak.entry(p, 'A.uexp')
            self.assertEqual((e['raw'], e['block_size'], [s for _, s in e['blocks']]), (2244, 2244, [900]))


class KtChunks(unittest.TestCase):
    @staticmethod
    def pack(data, cs):
        parts = [data[i:i + cs] for i in range(0, len(data), cs)]
        z = [struct.pack('<I', len(c)) + c for c in map(zlib.compress, parts)]
        out = struct.pack('<III', cs, len(z), len(data)) + b''.join(struct.pack('<I', len(c)) for c in z)
        for c in z: out += b'\0' * (-len(out) % 0x80) + c
        return out + b'\0' * (-len(out) % 0x80)

    def test_128_kb_chunks(self):
        data = b'inner ' + bytes(range(256)) * 700
        d = self.pack(data, 0x20000); self.assertEqual(ss.kt_gz(d), data)
        seen = []; real = ss.kt_shaders; ss.kt_shaders = lambda x, label, out: seen.append((label, len(x)))
        try:
            with tempfile.TemporaryDirectory() as t:
                p = os.path.join(t, 'a.lnkbin.gz')
                for body, want in ((d, True), (b'\0\0\2\0' + bytes(60), False)):   # the second only starts like one: left to the readers after this one
                    with open(p, 'wb') as f: f.write(body)
                    self.assertTrue(ssr_kt.takes(ss, p, 'shader/a.lnkbin.gz', body[:16], (p, 'shader/a.lnkbin.gz')))
                    r = ssr_kt.scan(ss._SS, p, 'shader/a.lnkbin.gz', body[:16], (p, 'shader/a.lnkbin.gz'), ss.Shaders(), {})
                    self.assertEqual(r is not None, want)
        finally: ss.kt_shaders = real
        self.assertEqual(seen, [('/shader/a.lnkbin.gz', len(d))])


if __name__ == '__main__':
    unittest.main()
