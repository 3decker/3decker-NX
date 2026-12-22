"""3DECKER-NX: Install mod › Zip file with a 7z or RAR picked: ModImporter.archiveProblem says so (from the file's first bytes), extractZip refuses it
instead of installing an empty mod, and a real zip still extracts. The picker lists 7z and RAR files so the player gets that sentence. Plain javac/java."""
import io
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
MODS = REPO / 'android/app/src/main/java/dev/peanuts/mods'
SRCS = [MODS / n for n in ('ModStore.java', 'ModImporter.java', 'ModPort.java', 'PortInstall.java', 'Sarc.java', 'Msbt.java', 'Bntx.java', 'Bflan.java', 'Bflyt.java')] + [MODS.parent.parent / 'nxnative/android/CopyTree.java']

RUNNER = r'''
package dev.peanuts.mods;
import java.io.*;
import java.nio.file.*;
public final class ArchiveKindRun {
    public static void main(String[] a) throws Exception {
        byte[] b = Files.readAllBytes(Paths.get(a[0]));
        File st = new File(a[1]);
        st.mkdirs();
        String p = ModImporter.archiveProblem(java.util.Arrays.copyOf(b, Math.min(8, b.length)));
        try (InputStream in = new FileInputStream(a[0])) { ModImporter.extractZip(in, st, 0, null); System.out.println("OK " + (p == null ? "" : p)); }
        catch (IOException e) { System.out.println("REFUSED " + e.getMessage() + " | " + p); }
    }
}
'''


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ArchiveKind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.classes = cls.tmp / 'classes'
        cls.classes.mkdir()
        runner = cls.tmp / 'ArchiveKindRun.java'
        runner.write_text(RUNNER, encoding='utf-8', newline='')
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.classes)] + [str(s) for s in SRCS] + [str(runner)], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_on(self, name, data):
        f = self.tmp / name
        f.write_bytes(data)
        st = self.tmp / ('st_' + name)
        r = javarun.run(['java', '-cp', str(self.classes), 'dev.peanuts.mods.ArchiveKindRun', str(f), str(st)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip(), st

    def test_7z_is_refused_with_its_name(self):
        out, st = self.run_on('m.7z', b'7z\xbc\xaf\x27\x1c\x00\x04' + bytes(64))
        self.assertTrue(out.startswith('REFUSED That file is a 7z archive'), out)
        self.assertFalse(any(st.rglob('*')))

    def test_rar_is_refused_with_its_name(self):
        out, _ = self.run_on('m.rar', b'Rar!\x1a\x07\x01\x00' + bytes(64))
        self.assertTrue(out.startswith('REFUSED That file is a RAR archive'), out)

    def test_a_zip_with_macosx_and_readme_still_extracts(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z:
            z.writestr('MyMod/romfs/a.txt', 'x')
            z.writestr('__MACOSX/MyMod/._a.txt', 'y')
            z.writestr('README.txt', 'z')
        out, st = self.run_on('m.zip', b.getvalue())
        self.assertEqual(out, 'OK')
        self.assertTrue((st / 'MyMod/romfs/a.txt').is_file())

    def test_the_picker_lists_7z_and_rar(self):
        src = (MODS / 'ModImportUi.java').read_text(encoding='utf-8')
        pick = src[src.index('public static void pickZip('):src.index('public static void importFolder(')]
        self.assertIn('application/x-7z-compressed', pick)
        self.assertIn('application/vnd.rar', pick)
        self.assertIn('String problem = archiveProblem(zipFile);', src)


if __name__ == '__main__':
    unittest.main()
