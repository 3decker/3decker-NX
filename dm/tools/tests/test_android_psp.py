"""PSP (android/psplib): what a game's file says of itself and the core's files put in place (PspDisc, PspSystem, on the JVM; skipped without a JDK), the pins, that every
list of consoles in the app, the release check and the licences has it, and that nothing of the network or of the console comes with it."""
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
LIB = REPO / 'android/psplib'


def read(p):
    return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_disc_and_system_files(self):
        with tempfile.TemporaryDirectory(prefix='pspdisc_') as t:
            srcs = [NX / 'PspDisc.java', NX / 'PspSystem.java', SRC / 'jvmtest' / PKG / 'PspDiscJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.PspDiscJvmTest', t], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Wired(unittest.TestCase):
    def test_build_and_release(self):
        gradle, rel = read(REPO / 'android/app/build.gradle'), read(REPO / 'tools/release/release.ps1')
        self.assertIn("new File(projectDir, '../psplib/psp-ppsspp.aar')", gradle)
        self.assertIn("buildConfigField 'boolean', 'NX_PSP'", gradle)
        self.assertIn("nxPsp ? 'src/psp/java' : 'src/nopsp/java'", gradle)
        self.assertIn('android\\psplib\\psp-ppsspp.aar', rel)
        self.assertIn('test_android_psp.py', rel)
        self.assertIn('psp\tall\tlibppsspp_libretro_android.so', read(REPO / 'tools/release/expected_libs.tsv'))

    def test_pins_match(self):
        readme, ps = read(LIB / 'README.md'), read(LIB / 'build_psp.ps1')
        commits = re.findall(r"Commit = '([0-9a-f]{40})'", ps)
        self.assertEqual(len(commits), 2)
        for c in commits:
            self.assertIn(c, readme)
        self.assertIn('PPSSPP 2.0.2 ' + commits[0][:10], read(NX / 'OtherGames.java'))   # a report's words name the same commit
        for part in re.findall(r"'((?:ext|libretro)/[\w-]+)'", ps):   # and each part of it is in the table
            self.assertRegex(readme, r'`' + re.escape(part) + r'` \| `[0-9a-f]{40}`')
        self.assertNotIn('buildbot', ps.lower())
        self.assertTrue((LIB / 'patches/ppsspp-3decker.patch').is_file())
        for w in ('*.aar', 'project/*/jniLibs/', 'project/psp/assets/'):
            self.assertIn(w, read(LIB / '.gitignore'))

    def test_only_our_fonts(self):
        """PPSSPP's own fonts and drawing of letters have no source we can name: only make_fonts.py's go in, from pinned files"""
        ps, fonts = read(LIB / 'build_psp.ps1'), read(LIB / 'fonts/make_fonts.py')
        self.assertIn('make_fonts.py', ps)
        self.assertNotRegex(ps, r'Copy-Item[^\n]*(flash0|ppge_atlas|\.pgf)')
        self.assertEqual(len(re.findall(r'": \((?:CJK|NOTO)[^,]*, "[0-9a-f]{64}"\)', fonts)), 10)
        for u in re.findall(r'githubusercontent\.com/[^"]*"\s*"?([^"]*)"', fonts):
            self.assertNotRegex(u, r'^(main|master)/')

    def test_nothing_of_the_network(self):
        s, patch = read(SRC / 'gba' / PKG / 'GbaActivity.java'), read(LIB / 'patches/ppsspp-3decker.patch')
        for k in ('ppsspp_enable_wlan', 'ppsspp_enable_builtin_pro_ad_hoc_server', 'ppsspp_enable_upnp', 'ppsspp_cheats'):
            self.assertIn('new Variable("' + k + '", "disabled", null)', s)
        self.assertIn('+	return false;', patch)   # Config::SupportsUpgradeCheck
        self.assertIn('+   g_Config.bDontDownloadInfraJson = true;', patch)

    def test_two_eboots_keep_their_own_states(self):   # by the folder's name, while the disc still opens by its real one
        act, lst = read(SRC / 'gba' / PKG / 'GbaActivity.java'), read(NX / 'OtherGames.java')
        self.assertIn('saveName = Gba.saveName(psp ? PspDisc.fileName(fileName, path) :', act)
        self.assertIn('startDisc(fileName);', act)
        psp = lst[lst.index('} else if (PSP.equals(console)) {'):]
        self.assertIn('g.file = name;', psp[:psp.index('if (N64K.equals(console))')])

    def test_pads(self):
        """The same buttons class whether the engine is in the build or not"""
        sig = [sorted(re.findall(r'^\s*static \w+ \w+\([^)]*\)', read(SRC / d / PKG / 'PspPads.java'), re.M)) for d in ('psp', 'nopsp')]
        self.assertTrue(sig[0])
        self.assertEqual(sig[0], sig[1])

    def test_screen(self):
        s = read(SRC / 'gba' / PKG / 'GbaActivity.java')
        for w in ('"libppsspp_libretro_android.so"', 'if (psp || dc) view.onCreate(this); else getLifecycle().addObserver(view);',   # LibretroDroid never closes the core without OpenGL
                  'if (psp || dc) view.queueEvent(() -> view.reset(false));', 'isFinishing() || (psp || dc) && view != null) android.os.Process.killProcess'):
            self.assertIn(w, s)
        name = re.search(r'"(boot-error\.txt)"', s).group(1)   # the core writes what the screen looks for
        self.assertIn('g_Config.memStickDirectory / "' + name + '"', read(LIB / 'patches/ppsspp-3decker.patch'))
        sizes = re.search(r'PSP_SIZES = \{([^}]*)\}', s).group(1).count('"') // 2
        self.assertEqual(sizes, len(re.findall(r'"\dx"', re.search(r'SCALES = \{([^}]*)\}', read(NX / 'RetroLook.java')).group(1))))

    def test_every_list_has_it(self):
        for f, words in (('OtherGames.java', ('case PSP:', 'Psp.folders(c)', 'PS1, PSP, DC})')), ('AllGamesActivity.java', ('PICK_PSP', 'case OtherGames.PSP: return Psp.present()', 'Psp.foldersSheet')),
                         ('ConsolesSheet.java', ('ConsoleIntro.PSP', 'pspCount')), ('ConsoleIntro.java', ('keys.add(PSP)', 'pspText(es)')), ('MainActivity.java', ('ConsoleIntro.PSP',)),
                         ('EmuReportActivity.java', ('OtherGames.PSP',)), ('UpdateSavesUi.java', ('Psp.dir(c)',)), ('ShortcutLaunch.java', ('Psp.present()',)),
                         ('ConsoleShortcuts.java', ('R.drawable.ic_psp',)), ('HomeFront.java', ('R.drawable.ic_psp',)), ('OwnConsoles.java', ('Psp.FOLDERS',)), ('GameArt.java', ('Psp.about(',))):
            for w in words:
                self.assertIn(w, read(NX / f), f)
        for x in ('backup_rules.xml', 'data_extraction_rules.xml'):
            self.assertIn('"psp/system"', read(SRC / 'main/res/xml' / x), x)

    def test_no_cover_is_asked_for(self):
        """A PSP game's picture is its own: PRIVACY.md does not name the PSP among the consoles whose boxes are downloaded"""
        s = read(NX / 'GameArt.java')
        self.assertLess(s.index('OtherGames.PSP.equals(g.console)'), s.index('f.id = '))
        self.assertNotIn('PlayStation_Portable', s)

    def test_licences(self):
        about, notice = read(SRC / 'main/java/dev/peanuts/ui/AboutData.java'), read(REPO / 'android/NOTICE.md')
        for f in ('ppsspp-GPL-2.0.txt', 'ffmpeg-LGPL-2.1.txt', 'noto-OFL-1.1.txt', 'psp-libraries.txt'):
            self.assertIn(f, about)
            self.assertIn(f, notice)
            self.assertGreater((SRC / 'main/assets/licenses' / f).stat().st_size, 4000, f)

    def test_texts(self):
        """Every text of the console in Spanish and Portuguese"""
        words = set(re.findall(r'Lang\.any\((?:this|a|c), "((?:[^"\\]|\\.)*)"', read(NX / 'Psp.java')))
        words |= {'This file could not be read as a PSP game.', 'The PSP emulator stopped (error {}).', 'Frame skip', 'PSP games', 'PSP games folders',
                  'PSP games (.iso, .cso, .chd, .pbp) in these folders show here.'}
        screen = read(SRC / 'gba' / PKG / 'GbaActivity.java')
        words |= set(re.findall(r'Lang\.any\(this, "((?:[^"\\]|\\.)*)"', screen[screen.index('---- 3DECKER-NX: PSP ----'):screen.index('private static final int PICK_BIOS')]))
        self.assertGreater(len(words), 9)
        for lang in ('es', 'pt'):
            keys = {l.split('\t')[0] for l in read(SRC / 'main/assets/3decker-nx/i18n' / (lang + '.tsv')).split('\n') if '\t' in l}
            self.assertEqual(sorted(words - keys), [], lang)


if __name__ == '__main__':
    unittest.main()
