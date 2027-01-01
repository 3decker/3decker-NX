"""Xbox 360 (android/x360lib), a proof that is off: no build has it unless asked, which phones would be shown it (X360Phone, on the JVM; skipped without a JDK), the pins, what the core's
patch keeps, and that no game reaches the internet on its own."""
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
LIB = REPO / 'android/x360lib'


def read(p):
    return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_phones(self):
        with tempfile.TemporaryDirectory(prefix='x360phone_') as t:
            srcs = [NX / 'X360Phone.java', SRC / 'jvmtest' / PKG / 'X360PhoneJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.X360PhoneJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Off(unittest.TestCase):
    def test_only_when_asked_for(self):
        gradle = read(REPO / 'android/app/build.gradle')
        self.assertRegex(gradle, r"def nxX360 = nxPs1 && nxN64 && nxX360Aar\.isFile\(\) && providers\.gradleProperty\('nxX360'\)\.getOrElse\(''\) == 'true'")
        self.assertLess(gradle.index('def nxN64 ='), gradle.index('def nxX360 ='))
        self.assertIn("buildConfigField 'boolean', 'NX_X360'", gradle)
        self.assertIn('if (nxX360) implementation files(nxX360Aar)', gradle)
        for p in ('android/app/gradle.properties', 'android/gradle.properties', 'tools/release/release.ps1', 'tools/release/expected_libs.tsv'):
            if (REPO / p).is_file():
                self.assertNotRegex(read(REPO / p), '(?i)x360', p)   # not in a release

    def test_hidden(self):
        """Every list gets it from Small's table, which has it only when the build does and the phone can"""
        x = read(NX / 'X360.java')
        self.assertRegex(x, r'static boolean present\(\) \{\s*if \(!BuildConfig\.NX_X360\) return false;')
        self.assertIn('X360Phone.fits(', x)
        small = read(NX / 'Small.java')
        self.assertIn('if (X360.present()) l.add(X360.ROW);', small)
        self.assertIn('X360.present() && request ==', small)
        self.assertEqual(small.count('X360.ROW'), 2)
        self.assertIn('case SmallFiles.X360: return X360.present();', read(NX / 'AllGamesActivity.java'))
        self.assertIn('x360 = X360.CONSOLE.equals(in.getStringExtra("console")) && X360.present();', read(SRC / 'gba' / PKG / 'GbaActivity.java'))

    def test_what_to_expect(self):
        """Said before the first game; a phone that cannot run it is told so where the consoles are chosen"""
        g = read(SRC / 'gba' / PKG / 'GbaActivity.java')
        self.assertIn('if (x360 && !X360.told(this)) { tellX360(', g)
        self.assertIn('if (X360.built() && !X360.present()) box.addView(', read(NX / 'HiddenConsoles.java'))
        es = read(SRC / 'main/assets/3decker-nx/i18n/es.tsv')
        for w in ('Xbox 360 is an experiment. ', 'Xbox 360 is not for this phone. ', 'Not for this phone\t'):
            self.assertIn('\n' + w, es)


class Library(unittest.TestCase):
    def test_pins_match(self):
        readme, ps = read(LIB / 'README.md'), read(LIB / 'build_x360.ps1')
        commit = re.search(r"\$commit = '([0-9a-f]{40})'", ps)[1]
        self.assertIn('`' + commit + '`', readme)
        self.assertIn(commit[:10], read(NX / 'X360.java'))
        sha = re.search(r"Sha256 = '([0-9a-f]{64})'", ps)[1]
        self.assertIn('`' + sha + '`', readme)
        self.assertIn('Get-FileHash $zip -Algorithm SHA256', ps)
        for w in ('*.aar', 'project/*/jniLibs/'):
            self.assertIn(w, read(LIB / '.gitignore'))

    def test_patch(self):
        patch = read(LIB / 'patches/x360-3decker.patch')
        added = '\n'.join(l[1:] for l in patch.split('\n') if l.startswith('+'))
        for w in ('xe::memory::AndroidInitialize();', 'boot-error.txt', 'PROPERTIES PREFIX "lib"', '--version-script=', 'vfs_version < 3'):
            self.assertIn(w, added)
        self.assertIn('DEFINE_bool(network_live_local_only, true,', added)   # no server on the internet
        self.assertIn('DEFINE_bool(network_upnp, false,', added)

    def test_licences(self):
        notes = read(LIB / 'project/x360/src/main/assets/licenses/x360-libraries.txt')
        self.assertNotIn('@', notes)
        for part in ('Xenia, Xenia Canary and Xenia Edge', 'FFmpeg', 'asio', 'Capstone', 'Mbed TLS', 'libjuice', 'ZArchive', 'zlib-ng', 'xbyak_aarch64', 'The letters: Pretendard'):
            self.assertRegex(notes, r'={78}\n' + re.escape(part) + r'[^\n]*\n={78}\n')
        self.assertIn('[Xenia Edge](https://github.com/WizzardSK/xenia-libretro)', read(REPO / 'android/NOTICE.md'))
        self.assertIn('libxenia_edge_libretro_android.so\t', read(REPO / 'android/licenses/components.tsv'))

    def test_nothing_without_a_licence(self):
        """The patch list and the games' data its build can fetch say no licence: neither is asked for"""
        ps = read(LIB / 'build_x360.ps1')
        self.assertNotRegex(ps, r'(?i)game-patches|x360db')
        for p in LIB.rglob('*'):
            if p.is_file() and not {'jniLibs', 'build', '.gradle'} & set(p.parts) and p.suffix != '.aar':
                self.assertLess(p.stat().st_size, 1 << 20, p)


if __name__ == '__main__':
    unittest.main()
