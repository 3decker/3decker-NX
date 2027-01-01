"""The other consoles' list does not open every .zip, .pbp, .m3u and doubtful cartridge again at each return to Home: what it read of a file is kept while the file's size
and date stay (Looks.java, on the JVM; skipped without a JDK), and the folders are still listed each time."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'


def read(f): return (NX / f).read_text(encoding='utf-8')


class Looks(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-d', d, str(NX / 'Looks.java'), str(SRC / 'jvmtest/java/dev/nxnative/android/LooksJvmTest.java')], check=True)
            self.assertEqual(javarun.check_output(['java', '-cp', d, 'dev.nxnative.android.LooksJvmTest'], text=True).strip(), 'ok')

    def test_every_read_of_the_scan_goes_through_it(self):
        o = read('OtherGames.java')
        self.assertEqual(o.count('Looks.seen('), 2, 'a document tree and a plain folder')
        for m in re.finditer(r'\n(.*\badd\(c, out, console, .*)', o):
            if 'static' not in m.group(1): self.assertIn('Looks.seen(', o[max(0, m.start() - 160):m.start()])
        self.assertEqual(len(re.findall(r'Psp\.about\(', o)), 1)
        self.assertRegex(o, r'Looks\.of\(path, "pbp", \(\) -> \{ PspDisc x = Psp\.about\(c, path\)')
        self.assertIn('Looks.of(g.path, "discs", () -> discs(c, g.path, cue))', o)
        self.assertIn('return Looks.of(path, "zip", () -> readZipFirst(c, path));', read('Gba.java'))
        self.assertIn('Looks.of(path, "sega", () -> header(c, path))', read('Sega.java'))


if __name__ == '__main__':
    unittest.main()
