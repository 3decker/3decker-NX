"""Sega's consoles (android/segalib) and PlayStation (android/ps1lib): what the files say (DiscFiles, on the JVM; skipped without a JDK), the pins, and that every list
of consoles in the app, the release check and the licences has both."""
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
    def test_disc_files(self):
        with tempfile.TemporaryDirectory(prefix='discfiles_') as t:
            srcs = [NX / 'DiscFiles.java', NX / 'GbaFiles.java', SRC / 'jvmtest' / PKG / 'DiscFilesJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.DiscFilesJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Wired(unittest.TestCase):
    def test_build_and_release(self):
        gradle, rel, libs = read(REPO / 'android/app/build.gradle'), read(REPO / 'tools/release/release.ps1'), read(REPO / 'tools/release/expected_libs.tsv')
        for d, aar, flag, row in (('segalib', 'sega-blastem.aar', 'NX_SEGA', 'sega\tall\tlibblastem_libretro_android.so'),
                                  ('ps1lib', 'ps1-swanstation.aar', 'NX_PS1', 'playstation\tall\tlibswanstation_libretro_android.so')):
            self.assertIn("new File(projectDir, '../" + d + '/' + aar + "')", gradle)
            self.assertIn("buildConfigField 'boolean', '" + flag + "'", gradle)
            self.assertIn('android\\' + d + '\\' + aar, rel)
            self.assertIn(row, libs)
        self.assertIn('test_android_sega_ps1.py', rel)

    def test_pins_match(self):
        words = read(NX / 'OtherGames.java')   # a report's words name the same commit
        for d, script, core in (('segalib', 'build_sega.ps1', 'BlastEm '), ('ps1lib', 'build_ps1.ps1', 'SwanStation ')):
            readme, ps = read(REPO / 'android' / d / 'README.md'), read(REPO / 'android' / d / script)
            commits = re.findall(r"Commit = '([0-9a-f]{40})'", ps)
            self.assertEqual(len(commits), 2)
            for c in commits:
                self.assertIn(c, readme)
            self.assertNotIn('buildbot', ps.lower())
            self.assertIn('*.aar', read(REPO / 'android' / d / '.gitignore'))
            self.assertIn(core + commits[0][:10], words)
            for p in re.findall(r"patches\\([\w.-]+)", ps):
                self.assertTrue((REPO / 'android' / d / 'patches' / p).is_file(), p)

    def test_pads(self):
        """The same buttons class whether the engine is in the build or not"""
        for a, b, f in (('sega', 'nosega', 'SegaPads.java'), ('ps1', 'nops1', 'Ps1Pads.java')):
            sig = [sorted(re.findall(r'^\s*static \w+ \w+\([^)]*\)', read(SRC / d / PKG / f), re.M)) for d in (a, b)]
            self.assertTrue(sig[0])
            self.assertEqual(sig[0], sig[1], f)

    def test_screen(self):
        s = read(SRC / 'gba' / PKG / 'GbaActivity.java')
        for w in ('"libblastem_libretro_android.so"', '"libswanstation_libretro_android.so"', 'Sega.X32_BIOS', 'DiscFiles.segaCdBiosImage', 'DiscFiles.ps1BiosSize'):
            self.assertIn(w, s)
        d = read(SRC / 'gba' / PKG / 'RetroDiscs.java')
        self.assertIn('"disc://', d)   # SwanStation hands only a path with "://" to the frontend at once

    def test_a_picked_bios_reaches_a_screen_made_again(self):
        """Android may close the game screen while the file picker is over it: the new one gets the file, and must know which BIOS it is"""
        s = read(SRC / 'gba' / PKG / 'GbaActivity.java')
        self.assertIn('out.putString(WANT_BIOS, wantBios);', s)
        self.assertIn('wantBios = saved.getString(WANT_BIOS);', s[s.index('void onCreate('):s.index('if (path == null)')])
        got = s[s.index('void onActivityResult('):]
        self.assertLess(got.index('wantBios == null) return;'), got.index('wantBios.startsWith('))

    def test_every_list_has_both(self):
        for f, words in (('OtherGames.java', ('case SEGA:', 'case PS1:', 'Sega.folders(c)', 'Ps1.folders(c)')),
                         ('AllGamesActivity.java', ('PICK_SEGA', 'PICK_PS1', 'case OtherGames.SEGA: return Sega.present()', 'case OtherGames.PS1: return Ps1.present()')),
                         ('ConsolesSheet.java', ('ConsoleIntro.SEGA', 'ConsoleIntro.PS1')), ('ConsoleIntro.java', ('keys.add(SEGA)', 'keys.add(PS1)')),
                         ('MainActivity.java', ('ConsoleIntro.SEGA', 'ConsoleIntro.PS1')), ('EmuReportActivity.java', ('OtherGames.SEGA', 'OtherGames.PS1')),
                         ('RetroRestore.java', ('Sega.dir(c)', 'Ps1.dir(c)')), ('UpdateSavesUi.java', ('Sega.dir(c)', 'Ps1.dir(c)')),
                         ('ShortcutLaunch.java', ('Sega.present()', 'Ps1.present()')), ('ConsoleShortcuts.java', ('R.drawable.ic_sega', 'R.drawable.ic_ps1')),
                         ('OwnConsoles.java', ('Sega.FOLDERS', 'Ps1.FOLDERS')), ('GameArt.java', ('Sega_-_Mega_Drive_-_Genesis', 'Sony_-_PlayStation'))):
            for w in words:
                self.assertIn(w, read(NX / f), f)

    def test_bios_files_stay_on_the_phone(self):
        for x in ('backup_rules.xml', 'data_extraction_rules.xml'):
            for w in ('"sega/system"', '"ps1/system"'):
                self.assertIn(w, read(SRC / 'main/res/xml' / x), x)

    def test_licences(self):
        about, notice = read(SRC / 'main/java/dev/peanuts/ui/AboutData.java'), read(REPO / 'android/NOTICE.md')
        for f in ('blastem-GPL-3.0.txt', 'swanstation-GPL-3.0.txt', 'openbios-MIT.txt', 'sega-ps1-libraries.txt'):
            self.assertIn(f, about)
            self.assertIn(f, notice)
            self.assertGreater((SRC / 'main/assets/licenses' / f).stat().st_size, 400, f)

    def test_texts(self):
        """Every text of the two consoles in Spanish and Portuguese"""
        for lang in ('es', 'pt'):
            keys = {l.split('\t')[0] for l in read(SRC / 'main/assets/3decker-nx/i18n' / (lang + '.tsv')).split('\n') if '\t' in l}
            for k in ('This file could not be read as a Sega game.', 'This file could not be read as a PlayStation game.', 'Change disc', 'Sega games folders',
                      'PlayStation games folders', "Use my console's BIOS"):
                self.assertIn(k, keys, lang)


if __name__ == '__main__':
    unittest.main()
