"""NES and Super Nintendo (android/neslib): the cartridges the core lacks a chip for (SnesCart, on the JVM; skipped without a JDK), the pins, and that every list of
consoles in the app, the release check and the licences has both."""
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
    def test_cartridges(self):
        with tempfile.TemporaryDirectory(prefix='snescart_') as t:
            srcs = [NX / 'SnesCart.java', NX / 'GbaFiles.java', SRC / 'jvmtest' / PKG / 'SnesCartJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.SnesCartJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Wired(unittest.TestCase):
    def test_build_and_release(self):
        gradle, rel, libs = read(REPO / 'android/app/build.gradle'), read(REPO / 'tools/release/release.ps1'), read(REPO / 'tools/release/expected_libs.tsv')
        for aar, flag, row in (('nes-nestopia.aar', 'NX_NES', 'nes\tall\tlibnestopia_libretro_android.so'),
                               ('snes-supafaust.aar', 'NX_SNES', 'super-nintendo\tall\tlibsupafaust_libretro_android.so')):
            self.assertIn("new File(projectDir, '../neslib/" + aar + "')", gradle)
            self.assertIn("buildConfigField 'boolean', '" + flag + "'", gradle)
            self.assertIn('android\\neslib\\' + aar, rel)
            self.assertIn(row, libs)
        for d in ('snes', 'nosnes'):   # the same SnesPads either way
            self.assertIn('static RadialGamePad left(Context c, String select, String menu)', read(SRC / d / PKG / 'SnesPads.java'))

    def test_pins_match(self):
        readme, script = read(REPO / 'android/neslib/README.md'), read(REPO / 'android/neslib/build_nes.ps1')
        commits = re.findall(r"Commit = '([0-9a-f]{40})'", script)
        self.assertEqual(len(commits), 3)
        for c in commits:
            self.assertIn(c, readme)
        self.assertNotIn('buildbot', script.lower())
        self.assertIn('*.aar', read(REPO / 'android/neslib/.gitignore'))
        words = read(NX / 'OtherGames.java')   # a report's words name the same commits
        self.assertIn('Nestopia 2.0.0 ' + commits[0][:10], words)
        self.assertIn('Supafaust 1.29.0 ' + commits[1][:10], words)

    def test_screen(self):
        s = read(SRC / 'gba' / PKG / 'GbaActivity.java')
        for w in ('NES_CORE = "libnestopia_libretro_android.so"', 'SNES_CORE = "libsupafaust_libretro_android.so"', '"nestopia_blargg_ntsc_filter", "disabled"',
                  '"supafaust_thread_affinity_emu", "0x0"', 'SnesCart.missingChip(rom)', 'GbaFiles.nesImage(rom)'):
            self.assertIn(w, s)

    def test_every_list_has_both(self):
        for f, words in (('OtherGames.java', ('case NES:', 'case SNES:', 'Nes.folders(c)', 'Snes.folders(c)')),
                         ('AllGamesActivity.java', ('PICK_NES', 'PICK_SNES', 'case OtherGames.NES: return Nes.present()', 'case OtherGames.SNES: return Snes.present()')),
                         ('ConsolesSheet.java', ('ConsoleIntro.NES', 'ConsoleIntro.SNES', 'nesCount', 'snesCount')), ('ConsoleIntro.java', ('keys.add(NES)', 'keys.add(SNES)')),
                         ('MainActivity.java', ('ConsoleIntro.NES', 'ConsoleIntro.SNES')), ('EmuReportActivity.java', ('OtherGames.NES', 'OtherGames.SNES')),
                         ('RetroRestore.java', ('Nes.dir(c)', 'Snes.dir(c)')), ('UpdateSavesUi.java', ('Nes.dir(c)', 'Snes.dir(c)')),
                         ('ShortcutLaunch.java', ('Nes.present()', 'Snes.present()')), ('ConsoleShortcuts.java', ('R.drawable.ic_nes', 'R.drawable.ic_snes')),
                         ('OwnConsoles.java', ('Nes.FOLDERS', 'Snes.FOLDERS')),
                         ('GameArt.java', ('Nintendo_-_Nintendo_Entertainment_System', 'Nintendo_-_Super_Nintendo_Entertainment_System'))):
            for w in words:
                self.assertIn(w, read(NX / f), f)
        for x in ('backup_rules.xml', 'data_extraction_rules.xml'):
            for w in ('"nes/system"', '"snes/system"'):
                self.assertIn(w, read(SRC / 'main/res/xml' / x), x)

    def test_licences(self):
        about = read(SRC / 'main/java/dev/peanuts/ui/AboutData.java')
        for f in ('nestopia-GPL-2.0.txt', 'nestopia-nes_ntsc-LGPL-2.1.txt', 'supafaust-GPL-2.0.txt'):
            self.assertIn(f, about)
            self.assertGreater((SRC / 'main/assets/licenses' / f).stat().st_size, 400, f)


if __name__ == '__main__':
    unittest.main()
