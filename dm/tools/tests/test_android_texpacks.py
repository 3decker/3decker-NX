"""Texture packs of the PSP and the Dreamcast (TexPacks): a core is told to look for them only when there is one (on the JVM; skipped without a JDK), and the phone's own backup
leaves the PSP's out: they lie beside its saves, and one of a few hundred MB would end the whole app's backup."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'
PKG = 'java/dev/nxnative/android'


def read(p):
    return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_only_a_pack_counts(self):
        with tempfile.TemporaryDirectory(prefix='texpacks_') as t:
            srcs = [NX / 'TexPacks.java', NX / 'DcDisc.java', NX / 'DcNumber.java', NX / 'DriverStore.java', NX / 'DriverZip.java', NX / 'Streams.java', SRC / 'jvmtest' / PKG / 'TexPacksJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.TexPacksJvmTest', str(Path(t) / 'files')], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_a_zip_is_added_or_refused_with_a_reason(self):
        with tempfile.TemporaryDirectory(prefix='texpackzip_') as t:
            mods = SRC / 'main/java/dev/peanuts/mods'
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-sourcepath', str(SRC / 'main/java'), '-d', t, str(mods / 'TexPackZip.java'), str(mods / 'ModImporter.java'),
                             str(SRC / 'jvmtest/java/dev/peanuts/mods/TexPackZipJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.mods.TexPackZipJvmTest', str(Path(t) / 'files')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class Wired(unittest.TestCase):
    def test_on_the_games_page_and_only_for_three(self):
        ui, page = read(NX / 'TexPackUi.java'), read(NX / 'AllGamesActivity.java')
        self.assertIn('TexPackUi.part(this, it.other, PICK_TEX,', page)
        self.assertIn('if (request == PICK_TEX) { TexPackUi.picked(this,', page)
        has = ui[ui.index('static boolean has('):ui.index('private static TexPackZip.Kind kind(')]
        self.assertEqual(re.findall(r'OtherGames\.(\w+)\.equals', has), ['PSP', 'DC', 'GC'])
        self.assertIn('the phone can get hotter', ui)
        self.assertNotIn('http', ui, 'the app names no place to get a pack')

    def test_dolphins_switch_is_the_games_own(self):
        ui = read(NX / 'TexPackUi.java')
        self.assertIn('"GameSettings/" + id + ".ini"', ui)
        self.assertNotIn('GFX.ini', ui)
    def test_the_cores_options(self):
        s = read(SRC / 'gba' / PKG / 'GbaActivity.java')
        psp = s[s.index('private Variable[] pspVariables()'):]
        self.assertIn('new Variable("ppsspp_texture_replacement", TexPacks.word(TexPacks.psp(dir())), null)', psp[:psp.index('};')])
        dc = s[s.index('private Variable[] dcVariables()'):]
        self.assertIn('new Variable("reicast_custom_textures", TexPacks.word(TexPacks.dc(dir())), null)', dc[:dc.index('};')])

    def test_out_of_the_phones_backup(self):
        folder = re.search(r'static File psp\(File dir\) \{ return new File\(dir, "([^"]+)"\)', read(NX / 'TexPacks.java')).group(1)
        for x, times in (('backup_rules.xml', 1), ('data_extraction_rules.xml', 2)):   # the second: the account's backup and a move to another phone
            rules = read(SRC / 'main/res/xml' / x)
            self.assertEqual(rules.count('<exclude domain="external" path="psp/' + folder + '" />'), times, x)
            for p in ('psp/' + folder, 'dolphin/Load/Textures'):
                for more in ('', '.off', '.new'): self.assertEqual(rules.count(f'<exclude domain="external" path="{p}{more}" />'), times, x + ' ' + p + more)
            self.assertEqual(rules.count('<exclude domain="external" path="dc/system" />'), times, x)   # the Dreamcast's are in there


if __name__ == '__main__':
    unittest.main()
