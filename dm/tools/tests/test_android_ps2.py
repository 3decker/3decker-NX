"""PlayStation 2 (android/ps2lib), a proof that is off: no build has it unless asked, what a BIOS file is looked at for (Ps2Files, on the JVM; skipped without a JDK), the pins, what the core's
patch keeps, and that the app neither carries a BIOS nor says where one is."""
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
LIB = REPO / 'android/ps2lib'


def read(p):
    return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_bios_file(self):
        with tempfile.TemporaryDirectory(prefix='ps2files_') as t:
            srcs = [NX / 'Ps2Files.java', SRC / 'jvmtest' / PKG / 'Ps2FilesJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.Ps2FilesJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Off(unittest.TestCase):
    def test_only_when_asked_for(self):
        gradle = read(REPO / 'android/app/build.gradle')
        self.assertRegex(gradle, r"def nxPs2 = nxPs1 && nxPs2Aar\.isFile\(\) && providers\.gradleProperty\('nxPs2'\)\.getOrElse\(''\) == 'true'")
        self.assertIn("buildConfigField 'boolean', 'NX_PS2'", gradle)
        self.assertIn('if (nxPs2) implementation files(nxPs2Aar)', gradle)
        for p in ('android/app/gradle.properties', 'android/gradle.properties', 'tools/release/release.ps1', 'tools/release/expected_libs.tsv'):
            if (REPO / p).is_file():
                self.assertNotRegex(read(REPO / p), '(?i)ps2', p)   # not in a release

    def test_hidden(self):
        """Every list gets it from Small's table, which has it only when the build does"""
        self.assertIn('static boolean present() { return BuildConfig.NX_PS2; }', read(NX / 'Ps2.java'))
        small = read(NX / 'Small.java')
        self.assertIn('if (Ps2.present()) l.add(Ps2.ROW);', small)
        self.assertIn('Ps2.present() && request ==', small)
        self.assertEqual(small.count('Ps2.ROW'), 2)
        self.assertIn('case SmallFiles.PS2: return Ps2.present();', read(NX / 'AllGamesActivity.java'))
        self.assertIn('ps2 = Ps2.CONSOLE.equals(in.getStringExtra("console")) && Ps2.present();', read(SRC / 'gba' / PKG / 'GbaActivity.java'))

    def test_no_automatic_state(self):
        """Up to 68 MB each time the app goes to the background"""
        self.assertIn('SmallFiles.PS2.equals(console)', read(SRC / 'gba' / PKG / 'RetroPlay.java').split('private void leave()')[1].split('return;')[0])


class Library(unittest.TestCase):
    def test_pins_match(self):
        readme, ps = read(LIB / 'README.md'), read(LIB / 'build_ps2.ps1')
        pins = re.findall(r"Url = '(https://github\.com/[^']+)\.git'; Commit = '([0-9a-f]{40})'", ps)
        self.assertEqual(len(pins), ps.count('@{ Dir'))
        for url, commit in pins:
            self.assertRegex(readme, re.escape(url) + r'\)[^\n]*`' + commit + '`')
        self.assertIn('ARMSX2 3.1 ' + pins[0][1][:10], read(NX / 'Ps2.java'))
        self.assertNotIn('buildbot', ps.lower())
        for w in ('*.aar', 'project/*/jniLibs/'):
            self.assertIn(w, read(LIB / '.gitignore'))

    def test_patch(self):
        patch = read(LIB / 'patches/armsx2-3decker.patch')
        added = '\n'.join(l[1:] for l in patch.split('\n') if l.startswith('+'))
        for w in ('std::min(wanted, info.required_interface_version)', 'boot-error.txt', 'PREFIX "lib"', 'OUTPUT_NAME "armsx2_libretro_android"', 'STAT_IS_VALID', 'MATCHES "^(Linux|Android)$"'):
            self.assertIn(w, added)
        self.assertNotIn('s_frontend_fps = fps;', added)
        self.assertRegex(patch, r'(?m)^-.*patches\.zip=')   # the patches with no licence
        self.assertNotRegex(added, r'patches\.zip=')

    def test_licences(self):
        notes = read(LIB / 'project/ps2/src/main/assets/licenses/ps2-libraries.txt')
        self.assertNotIn('@', notes)
        for part in ('libpng', 'SDL 3', 'FreeType', 'curl', 'glslang', 'SPIRV-Tools', 'cubeb', 'rcheevos', 'SoundTouch', 'VIXL', 'libchdr'):
            self.assertRegex(notes, r'={78}\n' + re.escape(part) + r',[^\n]*\n={78}\n')
        self.assertIn('[ARMSX2](https://github.com/ARMSX2/ARMSX2)', read(REPO / 'android/NOTICE.md'))
        self.assertIn('libarmsx2_libretro_android.so\t', read(REPO / 'android/licenses/components.tsv'))

    def test_no_bios(self):
        """The player's own: none is carried, and no text or script says where to get one"""
        for p in LIB.rglob('*'):
            if p.is_file() and not {'jniLibs', 'build', '.gradle'} & set(p.parts) and p.suffix != '.aar':
                self.assertLess(p.stat().st_size, 1 << 20, p)
        self.assertNotRegex(read(LIB / 'build_ps2.ps1'), r'(?i)bios')
        intro = read(NX / 'ConsoleIntro.java')
        self.assertIn('The app neither comes with it nor downloads it', intro)


if __name__ == '__main__':
    unittest.main()
