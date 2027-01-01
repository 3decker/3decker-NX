"""3DECKER-NX: the consoles as APKs of their own: the table (android/app/pieces.tsv), the cut of the full APK (tools/release/cut_pieces.py) and what the app asks (Pieces)."""
import io
import re
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'tools/release'))
import cut_pieces as cut  # noqa: E402

JAVA = REPO / 'android/app/src/main/java/dev'
ROWS = cut.table(cut.TABLE.read_text(encoding='utf-8'))


def elf(*needs):
    """The smallest ELF64 cut_pieces.needed reads: one PT_LOAD over it all and one PT_DYNAMIC"""
    names, at = b'\0', []
    for n in needs: at.append(len(names)); names += n.encode() + b'\0'
    dyn, st = 64 + 112, 64 + 112 + 16 * (len(needs) + 2)
    b = bytearray(64); struct.pack_into('<Q', b, 32, 64); struct.pack_into('<H', b, 56, 2)
    size = st + len(names)
    b += struct.pack('<IIQQQQQQ', 1, 5, 0, 0, 0, size, size, 1) + struct.pack('<IIQQQQQQ', 2, 6, dyn, dyn, dyn, st - dyn, st - dyn, 8)
    b += b''.join(struct.pack('<QQ', 1, a) for a in at) + struct.pack('<QQ', 5, st) + struct.pack('<QQ', 0, 0) + names
    return bytes(b)


class Cut(unittest.TestCase):
    TABLE = cut.table('#\npsp\tlibpsp.so\tlib/arm64-v8a/libpsp.so, assets/psp/*\nsw\tlibsw.so\tlib/arm64-v8a/libsw.so, +lib/arm64-v8a/libhook.so\n')
    NAMES = ['AndroidManifest.xml', 'lib/arm64-v8a/libpsp.so', 'assets/psp/a', 'lib/arm64-v8a/libsw.so', 'lib/arm64-v8a/libhook.so', 'META-INF/A.RSA', 'META-INF/services/x']

    def test_assign(self):
        p = cut.assign(self.NAMES, self.TABLE)
        self.assertEqual(p['psp'], ['lib/arm64-v8a/libpsp.so', 'assets/psp/a'])
        self.assertEqual(p['sw'], ['lib/arm64-v8a/libsw.so', 'lib/arm64-v8a/libhook.so'])
        self.assertEqual(p['base'], ['AndroidManifest.xml', 'lib/arm64-v8a/libhook.so', 'META-INF/services/x'], 'the rest, what + marks, and no old signature')
        self.assertIn('lib/arm64-v8a/libpsp.so', cut.assign(self.NAMES, self.TABLE, {'sw'})['base'])
        with self.assertRaises(SystemExit): cut.assign([n for n in self.NAMES if n != 'assets/psp/a'], self.TABLE)   # a renamed file never stays in the base unseen
        self.assertNotIn('psp', cut.assign([n for n in self.NAMES if 'psp' not in n], self.TABLE), 'an APK without the console')

    def test_dependencies(self):
        def z(**libs):
            b = io.BytesIO()
            with zipfile.ZipFile(b, 'w') as w:
                for k, v in libs.items(): w.writestr(f'lib/arm64-v8a/lib{k}.so', v)
            return zipfile.ZipFile(b)
        names = ['lib/arm64-v8a/libpsp.so', 'lib/arm64-v8a/libsw.so', 'lib/arm64-v8a/libhook.so', 'assets/psp/a']
        p = cut.assign(names, self.TABLE)
        cut.dependencies(z(psp=elf('libhook.so', 'libc.so'), sw=elf('libhook.so'), hook=elf()), p)
        with self.assertRaises(SystemExit) as e: cut.dependencies(z(psp=elf('libsw.so'), sw=elf(), hook=elf()), p)
        self.assertIn('libpsp.so (psp) needs libsw.so (sw)', str(e.exception))

    def test_copy_keeps_the_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            with zipfile.ZipFile(d / 'a.zip', 'w') as w:
                w.writestr('stored', b'x' * 5000); w.writestr('packed', b'y' * 5000, zipfile.ZIP_DEFLATED); w.writestr('other', b'z')
            with zipfile.ZipFile(d / 'a.zip') as z: infos = [i for i in z.infolist() if i.filename != 'other']
            for o in 'bc': cut.copy(d / 'a.zip', d / o, infos, {'m': b'manifest'})
            self.assertEqual((d / 'b').read_bytes(), (d / 'c').read_bytes(), 'the same content, the same file')
            with zipfile.ZipFile(d / 'b') as z:
                self.assertIsNone(z.testzip())
                self.assertEqual([(i.filename, i.compress_type) for i in z.infolist()], [('m', 0), ('stored', 0), ('packed', 8)])
                self.assertEqual(z.read('packed'), b'y' * 5000)


class App(unittest.TestCase):
    def test_every_piece_is_asked_for(self):
        """A console whose presence nothing asks would be offered, and would close the app, when its piece is not installed"""
        asked = {m for f in (JAVA / 'nxnative/android').glob('*.java') for m in re.findall(r'(?:Pieces\.)?has\("(lib[^"]+\.so)"\)', f.read_text(encoding='utf-8'))}
        self.assertEqual({lib for lib, _ in ROWS.values()} - asked, set())
        pats = [p for _, l in ROWS.values() for p in l if p[0] != '+']
        for lib in asked: self.assertTrue(any(cut.fnmatch.fnmatchcase(cut.LIB + lib, p) for p in pats), f'{lib} is asked for and is in no piece')

    def test_names(self):
        """Never .apk: an app from before the pieces takes a release's first .apk as the whole app"""
        src = (REPO / 'tools/release/cut_pieces.py').read_text(encoding='utf-8')
        self.assertIn('''f'{a.name}-{"" if k == "base" else "piece-"}{k}.split\'''', src)
        patch = (REPO / 'tools/release/make_piece_patches.py').read_text(encoding='utf-8')
        self.assertIn("f'update-piece-{key}-{v}-to-{a.version}-{h[:16]}.patch'", patch)
        java = re.search(r'PIECE = Pattern\.compile\("(.+?)"\);', (JAVA / 'nxnative/android/UpdateCheck.java').read_text(encoding='utf-8')).group(1).replace('\\\\', '\\')
        for k in [*ROWS, 'base']:
            for n in (f'3decker-nx-2.1.9-{"" if k == "base" else "piece-"}{k}.split', f'update-piece-{k}-2.1.8-to-2.1.9-{"0f" * 8}.patch'): self.assertTrue(re.fullmatch(java, n), n)
        self.assertFalse(re.fullmatch(java, '3decker-nx-2.1.9.apk') or re.fullmatch(java, 'update-2.1.8-to-2.1.9-0123456789abcdef.patch'))
        store = (JAVA / 'peanuts/update/PieceStore.java').read_text(encoding='utf-8')
        self.assertIn(f'MARK = "{cut.MARK}"', store)
        self.assertIn(f'SPLIT = "{cut.SPLIT}"', store)
        for k in ROWS: self.assertRegex(cut.SPLIT + k, r'^[A-Za-z][A-Za-z0-9_]*$')   # what Android and aapt2 take for a split's name


if __name__ == '__main__':
    unittest.main()
