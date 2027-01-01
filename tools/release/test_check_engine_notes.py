"""3decker-NX: tools/release/check_engine_notes.py: no release whose notes tell of a patch that the engine library in the APK lacks. Runs on a small tree and libraries made here."""
import importlib.util
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('check_engine_notes', REPO / 'tools/release/check_engine_notes.py')
cen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cen)
OLD, NEW = b'\x01' * 20, b'\x02' * 20


def elf(ident):
    """A 64-bit ELF with one note section before which another note stands"""
    note = struct.pack('<III', 8, 4, 1) + b'Android\0' + b'\x1f\0\0\0' + struct.pack('<III', 4, 20, 3) + b'GNU\0' + ident
    head = b'\x7fELF\x02\x01' + b'\0' * 34 + struct.pack('<Q', 64 + len(note)) + b'\0' * 10 + struct.pack('<HHH', 64, 2, 0)
    return head + note + b'\0' * 64 + struct.pack('<IIQQQQIIQQ', 0, 7, 0, 0, 64, len(note), 0, 0, 4, 0)


class EngineNotes(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.r = Path(t.name)
        for d in ('changes/next', 'changes/2.1.6', 'tools/release', 'eng/fixes'): (self.r / d).mkdir(parents=True)
        (self.r / 'changes/versions.tsv').write_text('# v\td\n2.1.7\t-\n2.1.6\t2027-01-01\n', encoding='utf-8')
        (self.r / 'changes/next/a.tsv').write_text('x', encoding='utf-8')
        (self.r / 'eng/fixes/1.patch').write_bytes(b'one\n')
        (self.r / cen.TSV).write_text('\t'.join(cen.COLS) + '\n' + '\t'.join(['e', 'eng/e.aar', 'libe.so', 'eng/fixes/*.patch', 'a b', OLD.hex(), '-', '-']) + '\n', encoding='utf-8')
        self.pack('eng/e.aar', OLD, 'jni/')

    def pack(self, name, ident, root='lib/'):
        with zipfile.ZipFile(self.r / name, 'w') as z: z.writestr(root + 'arm64-v8a/libe.so', elf(ident))
        return self.r / name

    def bad(self, *apks, version='2.1.7'): return cen.problems(version, apks, self.r)

    def test_not_built_yet(self):
        self.assertIn('no library built with them is recorded', self.bad()[0])
        self.assertIn('no library', self.bad(self.pack('new.apk', NEW))[0])
        with self.assertRaisesRegex(ValueError, 'from before the patches'): cen.record('e', self.r)

    def test_recorded(self):
        self.pack('eng/e.aar', NEW, 'jni/'); self.assertEqual(cen.record('e', self.r), NEW.hex())
        self.assertEqual(self.bad(), []); self.assertEqual(self.bad(self.pack('n.apk', NEW)), [])
        self.assertIn('the library from before them', self.bad(self.pack('n.apk', NEW), self.pack('o.apk', OLD))[0])
        self.assertIn('another library', self.bad(self.pack('x.apk', b'\x03' * 20))[0])
        with zipfile.ZipFile(self.r / 'none.apk', 'w') as z: z.writestr('a', 'b')
        self.assertIn('0 files', self.bad(self.r / 'none.apk')[0])
        (self.r / 'eng/fixes/1.patch').write_bytes(b'one\r\n'); self.assertEqual(self.bad(), [])   # the same patch, as git writes it on Windows
        (self.r / 'eng/fixes/2.patch').write_bytes(b'two\n'); self.assertIn('the patches changed', self.bad()[0])

    def test_which_versions(self):
        self.assertEqual(self.bad(version='2.1.6'), [])           # the version before does not tell of it
        self.assertEqual(len(self.bad(version='2.1.10')), 1)      # a later one still must have it
        (self.r / 'changes/next/a.tsv').unlink(); self.assertEqual(self.bad(), [])   # the note was taken out
        (self.r / 'changes/2.1.6/b.tsv').write_text('x', encoding='utf-8'); self.assertEqual(len(self.bad(version='2.1.6')), 1)

    def test_the_repository(self):
        text = (REPO / cen.TSV).read_text(encoding='utf-8')
        for r in cen.rows():
            self.assertTrue(cen.patches_sha(r['patches'])); self.assertIn(Path(r['aar']).name, text)
            for f in r['fragments'].split(): self.assertTrue(cen.versions_of(f), f'{f}: no fragment in changes/ (take it out of {cen.TSV} if its note was taken out)')
        listed = {f for r in cen.rows() for f in r['fragments'].split()}
        for p in (REPO / 'changes').glob('*/*.tsv'):
            if p.parent.name != 'next' and cen.vkey(p.parent.name) < (2, 1, 7): continue   # before this list
            if 'needs a rebuilt' in p.read_text(encoding='utf-8'): self.assertIn(p.stem, listed, f'{p.name} says that it needs a rebuilt library')
        ps1 = (REPO / 'tools/release/release.ps1').read_text(encoding='utf-8-sig')
        self.assertEqual(ps1.count('tools/release/check_engine_notes.py check --version $Version'), 2)
        self.assertLess(ps1.index('check_engine_notes.py check --version $Version 2>&1'), ps1.index("Step 'Building the APKs'"))
        loop = ps1[ps1.index("Step 'Checking the APKs'"):]; self.assertIn('check_engine_notes.py check --version $Version `"$f`"', loop[:loop.index('$apks += $f')])


if __name__ == '__main__': unittest.main()
