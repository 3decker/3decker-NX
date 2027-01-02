"""The small consoles (android/smalllib): what their files say (SmallFiles, on the JVM; skipped without a JDK), the pins, and that every console of the table (Small)
is in the build, the release check, the first page, the backup, the licences and the languages."""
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
LIB = REPO / 'android/smalllib'


def read(p):
    return Path(p).read_text(encoding='utf-8')


def consoles():
    """key, name, extensions, icon, library, version of each row of Small.ALL"""
    small, files, own = read(NX / 'Small.java'), read(NX / 'SmallFiles.java'), read(SRC / 'main/java/dev/peanuts/folders/OwnFolder.java')
    out = []
    for key, word, ext, icon, core, version in re.findall(r'new Console\(SmallFiles\.(\w+), OwnFolder\.(\w+), new String\[\] \{([^}]*)\}, R\.drawable\.(\w+), 0x[0-9A-F]{8}, "([^"]+)", "([^"]+)"\)', small):
        out.append((re.search(key + r' = "(\w+)"', files).group(1), re.search(word + r'\s*=\s*"([^"]+)"', own).group(1), re.findall(r'"([^"]+)"', ext), icon, core, version))
    assert out and len(out) == small.count('new Console(')
    return out


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_files(self):
        with tempfile.TemporaryDirectory(prefix='smallfiles_') as t:
            srcs = [NX / 'SmallFiles.java', NX / 'GbaFiles.java', SRC / 'jvmtest' / PKG / 'SmallFilesJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.SmallFilesJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Wired(unittest.TestCase):
    def test_build_and_release(self):
        gradle, rel = read(REPO / 'android/app/build.gradle'), read(REPO / 'tools/release/release.ps1')
        self.assertIn("new File(projectDir, '../smalllib/small-consoles.aar')", gradle)
        self.assertIn("buildConfigField 'boolean', 'NX_SMALL'", gradle)
        self.assertIn("nxSmall ? 'src/small/java' : 'src/nosmall/java'", gradle)
        self.assertIn('android\\smalllib\\small-consoles.aar', rel)
        self.assertIn('test_android_small.py', rel)
        for w in ('*.aar', 'project/*/jniLibs/'):
            self.assertIn(w, read(LIB / '.gitignore'))

    def test_each_core_is_built_and_checked(self):
        ps, mk, lib = read(LIB / 'build_small.ps1'), read(LIB / 'jni/Android.mk'), read(LIB / 'project/small/build.gradle')
        rows = read(REPO / 'tools/release/expected_libs.tsv').split('\n')
        cores = sorted(c[4] for c in consoles())
        self.assertEqual(cores, sorted('lib%s_libretro_android.so' % m for m in re.findall(r"Lib = '(\w+)'", ps)))
        self.assertEqual(cores, sorted('lib%s.so' % m for m in re.findall(r'^LOCAL_MODULE\s*:= (\w+)', mk, re.M)))
        self.assertEqual(cores, sorted(re.findall(r"'(lib\w+\.so)'", lib)))
        self.assertEqual(cores, sorted(r.split('\t')[2] for r in rows if r.startswith('small-consoles\tall\t')))

    def test_pins(self):
        readme, ps = read(LIB / 'README.md'), read(LIB / 'build_small.ps1')
        pins = re.findall(r"Dir = '([\w-]+)'; Url = '(https://github\.com/[^']+)\.git'; Commit = '([0-9a-f]{40})'(?:; Lib = '(\w+)')?", ps)
        self.assertEqual(len(pins), ps.count('@{ Dir'))
        for _, url, commit, _ in pins:
            self.assertRegex(readme, re.escape(url) + r'\)[^\n]*`' + commit + '`')
        for c in consoles():   # a report's words name the same commit
            commit = next(p[2] for p in pins if p[3] and 'lib%s_libretro_android.so' % p[3] == c[4])
            self.assertTrue(c[5].endswith(' ' + commit[:10]), c)
        self.assertNotIn('buildbot', ps.lower())
        names = {p[0] + '.patch' for p in pins if p[3]}
        for p in (LIB / 'patches').glob('*'):
            self.assertIn(p.name, names)
            self.assertIn(p.name, readme)

    def test_no_restricted_core(self):   # RACE has a file for non-commercial use only
        self.assertNotIn('race', read(LIB / 'build_small.ps1').lower().replace('trace', ''))

    def test_pads(self):
        """The same buttons class whether the consoles are in the build or not"""
        sig = [sorted(re.findall(r'^\s*static \w+ \w+\([^)]*\)', read(SRC / d / PKG / 'SmallPads.java'), re.M)) for d in ('small', 'nosmall')]
        self.assertTrue(sig[0])
        self.assertEqual(sig[0], sig[1])

    def test_every_list_asks_the_table(self):
        for f in ('OtherGames', 'AllGamesActivity', 'ConsolesSheet', 'ConsoleIntro', 'MainActivity', 'EmuReportActivity', 'UpdateSavesUi', 'ShortcutLaunch', 'ConsoleShortcuts', 'HomeFront', 'OwnConsoles',
                  'GameArt', 'RetroRestore'):
            self.assertRegex(read(NX / (f + '.java')), r'\bSmall\.(all|of|row|byFolder|words)\(', f)
        self.assertIn('Small.of(', read(SRC / 'gba' / PKG / 'GbaActivity.java'))

    def test_each_console_everywhere(self):
        intro, about, notice = read(NX / 'ConsoleIntro.java'), read(SRC / 'main/java/dev/peanuts/ui/AboutData.java'), read(REPO / 'android/NOTICE.md')
        order = re.search(r'DEFAULT_ORDER\s*=\s*\{([^}]*)\}', read(NX / 'ConsoleSwipe.java')).group(1)
        for key, word, ext, icon, core, version in consoles():
            const = re.search(r'(\w+) = "%s"' % key, read(NX / 'SmallFiles.java')).group(1)
            self.assertIn('case SmallFiles.%s: return "%s";' % (const, word), intro)
            self.assertIn('SmallFiles.%s.equals(key)' % const, intro)
            self.assertEqual(ext[-1], '.zip')
            for e in ext:
                self.assertIn(e, intro)
            self.assertTrue((SRC / 'main/res/drawable' / (icon + '.xml')).is_file(), icon)
            self.assertIn('"%s"' % key, order)
            self.assertIn('"%s"' % key, read(NX / 'ShortcutKeys.java'))
            self.assertIn(word, notice)
            self.assertIn(word, read(REPO / 'README.md'))
            self.assertGreaterEqual(read(REPO / 'PRIVACY.md').count(word), 2)   # its boxes, in both languages
            self.assertIn(version.rsplit(' ', 1)[0], about)
            for x in ('backup_rules.xml', 'data_extraction_rules.xml'):   # an APK of another core cannot read these: left out of the phone's backup as the others'
                self.assertEqual('"psp/system"' in read(SRC / 'main/res/xml' / x), '"%s/system"' % key in read(SRC / 'main/res/xml' / x), (key, x))

    def test_licences(self):
        about, notice = read(SRC / 'main/java/dev/peanuts/ui/AboutData.java'), read(REPO / 'android/NOTICE.md')
        for f in ('beetle-GPL-2.0.txt', 'small-consoles-libraries.txt'):
            self.assertIn(f, about)
            self.assertIn(f, notice)
            self.assertGreater((SRC / 'main/assets/licenses' / f).stat().st_size, 2000, f)
        self.assertIn('Bryan McPhail', about)   # the credit the V30MZ emulator's licence asks for

    def test_texts(self):
        """Every text of these consoles in the seven tables, their first page in the six the app does not carry in Java"""
        words = set()
        for f in ('Small.java', 'ConsolesSheet.java', 'AllGamesActivity.java', 'HomeFront.java', 'MainActivity.java', 'UpdateSavesUi.java'):
            words |= set(re.findall(r'Lang\.format\(\w+(?:\.this)?, "((?:[^"\\]|\\.)*)", [^;]*(?:Small\.|\b[ks]\.word|\bword)', read(NX / f)))
        game = read(SRC / 'gba' / PKG / 'SmallGame.java')
        words |= set(re.findall(r'(?:Lang\.format\(a, |say\()"((?:[^"\\]|\\.)*)"', game)) | {'Turn the picture', "Libraries in the small consoles' emulators"}
        words |= set(re.findall(r'^            \{"[^"]*", "((?:%s)[^"]*)"' % '|'.join(re.escape(c[1]) for c in consoles()), read(SRC / 'main/java/dev/peanuts/ui/AboutData.java'), re.M))
        self.assertGreater(len(words), 8)
        for lang in ('ar', 'vi', 'ru', 'es', 'fr', 'id', 'ko', 'pt', 'th'):
            keys = [l.split('\t')[0] for l in read(SRC / 'main/assets/3decker-nx/i18n' / (lang + '.tsv')).split('\n') if '\t' in l]
            self.assertEqual(sorted(words - set(keys)), [], lang)
            for c in consoles():
                if lang != 'es':
                    self.assertEqual(len([k for k in keys if '\\n' in k and k.startswith(c[1]) and "app's %s/saves folder" % c[0] in k]), 1, (lang, c[0]))


if __name__ == '__main__':
    unittest.main()
