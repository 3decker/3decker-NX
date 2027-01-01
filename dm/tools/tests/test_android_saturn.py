"""Sega Saturn (android/saturnlib), in an APK only when new_consoles.tsv or a switch of its own asks (test_android_new_consoles.py), what a BIOS file is looked at for (SaturnFiles, on the JVM; skipped without a JDK), the pin, what the
core's patch keeps, and that the app neither carries a BIOS nor says where one is."""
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
LIB = REPO / 'android/saturnlib'


def read(p):
    return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_bios_file(self):
        with tempfile.TemporaryDirectory(prefix='saturnfiles_') as t:
            srcs = [NX / 'SaturnFiles.java', SRC / 'jvmtest' / PKG / 'SaturnFilesJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.SaturnFilesJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class OnItsOwn(unittest.TestCase):
    def test_only_when_asked_for(self):
        gradle = read(REPO / 'android/app/build.gradle')
        self.assertIn("def nxSaturn = nxSmall && nxSaturnAar.isFile() && nxNew('nxSaturn')", gradle)
        self.assertIn("buildConfigField 'boolean', 'NX_SATURN'", gradle)
        self.assertIn('if (nxSaturn) implementation files(nxSaturnAar)', gradle)

    def test_hidden(self):
        """Every list gets it from Small's table, which has it only when the build does"""
        self.assertIn('static boolean present() { return BuildConfig.NX_SATURN && Pieces.has("libyabasanshiro_libretro_android.so"); }', read(NX / 'Saturn.java'))
        small = read(NX / 'Small.java')
        self.assertIn('if (Saturn.present()) l.add(Saturn.ROW);', small)
        self.assertIn('Saturn.present() && request ==', small)
        self.assertEqual(small.count('Saturn.ROW'), 3)   # the third is row(): only its symbol and color
        self.assertIn('case SmallFiles.SATURN: return Saturn.present();', read(NX / 'AllGamesActivity.java'))
        self.assertIn('saturn = Saturn.CONSOLE.equals(in.getStringExtra("console")) && Saturn.present();', read(SRC / 'gba' / PKG / 'GbaActivity.java'))

    def test_buttons(self):
        """Each of the console's buttons is the RetroPad's that the core reads it from (its libretro.c), once on the screen and once on a controller"""
        s = read(SRC / 'gba' / PKG / 'SaturnPads.java')
        keys = dict(re.findall(r'\b([ABCXYZLR]) = KeyEvent\.KEYCODE_BUTTON_(\w+)', s))
        self.assertEqual(keys, {'A': 'B', 'B': 'A', 'C': 'L1', 'X': 'Y', 'Y': 'X', 'Z': 'R1', 'L': 'L2', 'R': 'R2'})
        self.assertIn('new int[] {Z, Y, X, A, B, C}, new String[] {"Z", "Y", "X", "A", "B", "C"}', s)
        self.assertEqual(sorted(re.findall(r'return ([ABCXYZ]);', s)), list('ABCXYZ'))

    def test_read_as_a_disc(self):
        """Through startDisc, where its BIOS is asked for: as a cartridge every game failed"""
        self.assertIn('|| sega && DiscFiles.disc(fileName) || saturn) {', read(SRC / 'gba' / PKG / 'GbaActivity.java'))

    def test_no_states(self):
        """The core's own are good only until the game is closed"""
        self.assertIn('!SmallFiles.SATURN.equals(console)', read(SRC / 'gba' / PKG / 'RetroPlay.java').split('private boolean keeps()')[1].split('\n')[0])


class Library(unittest.TestCase):
    def test_pin_matches(self):
        readme, ps = read(LIB / 'README.md'), read(LIB / 'build_saturn.ps1')
        commit = re.search(r"\$commit = '([0-9a-f]{40})'", ps)[1]
        self.assertIn('`' + commit + '`', readme)
        self.assertIn(commit[:10], read(NX / 'Saturn.java'))
        for w in ('*.aar', 'project/*/jniLibs/'):
            self.assertIn(w, read(LIB / '.gitignore'))

    def test_patch(self):
        added = '\n'.join(l[1:] for l in read(LIB / 'patches/saturn-3decker.patch').split('\n') if l.startswith('+'))
        self.assertIn('if (strstr(full_path, "://") && frontend_vfs.iface)', added)

    def test_closing(self):
        """LibretroDroid closes with no GL context: the picture's core is not started again, and the save is written before anything is freed"""
        patch = read(LIB / 'patches/saturn-3decker.patch').replace('\r', '')
        self.assertIn('-      VIDCore->Init();\n+      VIDCore = NULL;\n    YabauseDeInit();\n', patch)
        for start, end in (('static void context_destroy(void)', 'VIDCore->DeInit();'), ('void retro_unload_game(void)', 'YabauseDeInit();')):
            body = patch.split(' ' + start + '\n {\n')[1].split(end)[0]
            self.assertIn('YabauseSaveBackup();', body)
        self.assertIn('+  return msync(p, mmapsize, MS_SYNC);', patch)
        thread = patch.split(' void VIDOGLDeInit(void)\n')[1]
        self.assertLess(thread.index('YabThreadWait('), thread.index('+  YglDeInit();'))

    def test_licences(self):
        notes = read(LIB / 'project/saturn/src/main/assets/licenses/saturn-libraries.txt')
        self.assertNotIn('@', notes)
        for part in ('Musashi', 'libretro-common', 'libchdr', 'FLAC', 'zlib', 'LZMA SDK'):
            self.assertRegex(notes, r'={78}\n' + re.escape(part) + r'[^\n]*\n={78}\n')
        self.assertIn('[YabaSanshiro](https://github.com/libretro/yabause)', read(REPO / 'android/NOTICE.md'))
        self.assertIn('libyabasanshiro_libretro_android.so\t', read(REPO / 'android/licenses/components.tsv'))

    def test_no_bios(self):
        """The player's own: none is carried, and no text or script says where to get one"""
        for p in LIB.rglob('*'):
            if p.is_file() and not {'jniLibs', 'build', '.gradle'} & set(p.parts) and p.suffix != '.aar':
                self.assertLess(p.stat().st_size, 1 << 18, p)
        self.assertNotRegex(read(LIB / 'build_saturn.ps1'), r'(?i)bios')


if __name__ == '__main__':
    unittest.main()
