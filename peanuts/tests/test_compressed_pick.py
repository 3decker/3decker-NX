"""A .rar, .zip or .7z picked as a game, an update or a DLC (3DECKER-NX, a player's screenshot: "check that your console keys are in the app"): the app says that it
is compressed and has to be extracted first. The rule on the JVM (CompressedPick, the same file in both launchers), its words in every language, and where it is asked."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

S1 = REPO / 'android/app/src'
S2 = REPO / 's2/android/app/src'
PKG = 'main/java/dev/nxnative/android'


def read(p):
    return Path(p).read_text(encoding='utf-8')


def method(source, head):
    """The method of the class from its first line to the next line that ends one"""
    at = source.index(head)
    return source[at:source.index('\n    }\n', at)]


class CompressedPick(unittest.TestCase):
    def test_one_rule_in_both_launchers(self):
        self.assertEqual(read(S1 / PKG / 'CompressedPick.java'), read(S2 / PKG / 'CompressedPick.java'))

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='compressedpick_') as t:
            out, files = Path(t, 'out'), Path(t, 'files')
            out.mkdir()
            files.mkdir()
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', str(out), str(S1 / PKG / 'CompressedPick.java'),
                         str(S1 / 'jvmtest/java/dev/nxnative/android/CompressedPickJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.CompressedPickJvmTest', str(files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_switch1_asks_before_it_reads_the_file(self):
        sheet = read(S1 / 'main/java/dev/peanuts/ui/GameSheet.java')
        picked = method(sheet, 'void picked(int request, File f) {')
        self.assertLess(picked.index('CompressedPick.kind(f)'), picked.index('.probe(f)'), 'an update')
        self.assertLess(picked.rindex('CompressedPick.kind(f)'), picked.index('isDlcFile(f)'), 'a DLC')
        self.assertIn('MissingUpdate.Picked.COMPRESSED', method(sheet, 'private void notTheUpdate('))
        home = read(S1 / PKG / 'MainActivity.java')
        add = method(home, 'private void gamePicked(File game) {')
        self.assertLess(add.index('CompressedPick.kind(game)'), add.index('Nup.isNup(game)'), 'Add game')
        self.assertIn('PickedNup.Compressed', method(home, 'private void nupHere(Uri u) {'))

    def test_switch2_keeps_the_zip_of_a_dump(self):
        home = read(S2 / PKG / 'MainActivity.java')
        add = method(home, 'private void documentPicked(Uri u) {')
        self.assertLess(add.index('CompressedPick.kind(f)'), add.index('gamePicked('))
        self.assertIn('!(packed.equals(".zip") && Pack.npdmOf(PackFind.dumpOf(f)) != null)', add, 'a .zip inside a dump folder still stands for that dump')
        self.assertIn('PickedNup.Compressed', method(home, 'private void nupHere(Uri u) {'))

    def test_a_document_is_read_before_its_name_is_refused(self):
        for src in (S1, S2):
            picked = method(read(src / PKG / 'PickedNup.java'), 'static File picked(Context c, Uri u)')
            self.assertLess(picked.index('compressed(cr, u, name)'), picked.index('PickedPath.nameProblem(name)'))

    def test_words_in_every_language(self):
        body = re.search(r'setMessage\("(Nothing changed\. The app does not open [^"]+)"\)', read(S1 / 'main/java/dev/peanuts/ui/GameSheet.java')).group(1)
        for table in sorted((S1 / 'main/assets/3decker-nx/i18n').glob('*.tsv')):
            rows = dict(line.split('\t', 1) for line in read(table).splitlines() if '\t' in line and not line.startswith('#'))
            for word in ('.rar', '.zip', '.7z', '.nsp', '.xci'):
                self.assertIn(word, rows.get(body, ''), table.name)
            self.assertTrue(rows.get('That file is compressed'), table.name)
        tables = sorted((S2 / 'main/res').glob('values*/strings.xml'))
        self.assertGreater(len(tables), 10)
        for table in tables:
            text = re.search(r'name="tdx_compressed_body">([^<]+)<', read(table))
            self.assertIsNotNone(text, table.parent.name)
            for word in ('.rar', '.zip', '.7z', '.nsp', '.xci'):
                self.assertIn(word, text.group(1), table.parent.name)
            self.assertIn('name="tdx_compressed_title"', read(table), table.parent.name)


if __name__ == '__main__':
    unittest.main()
