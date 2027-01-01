"""3DECKER-NX 1.7.0: All consoles' swipe between consoles and Console order (ConsoleSwipe, AllGamesActivity), Game Boy games (Gba, GbaFiles,
OtherGames.GBA, android/gbalib) and Nintendo DS games (Nds, OtherGames.NDS, android/ndslib, on the Game Boy's screen). The plain-Java parts on a JVM (skipped without a JDK); static checks that the swipe stays out of the chips' row and the
search box, says the console to TalkBack and follows Motion, that ConsoleSwipe's keys are the app's, and that the Game Boy engine is wired into the build,
the release checks and the licenses."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'
JT = SRC / 'jvmtest/java'


def read(p):
    return p.read_text(encoding='utf-8')


class Static(unittest.TestCase):
    def test_keys_are_the_apps(self):
        swipe = read(NX / 'ConsoleSwipe.java')
        keys = re.search(r'DEFAULT_ORDER = \{([^}]*)\}', swipe).group(1)
        all_games = read(NX / 'AllGamesActivity.java')
        other = read(NX / 'OtherGames.java')
        self.assertIn('SWITCH = "switch", SWITCH2 = "switch2", FAVORITES = "favorites"', all_games)
        self.assertIn('GC = "gc", WIIU = "wiiu", N3DS = "3ds", GBA = "gba", NDS = "nds", N64K = "n64"', other)
        self.assertEqual(re.findall(r'"([^"]+)"', keys), ['switch', 'switch2', 'gc', 'wiiu', '3ds', 'gba', 'nds', 'n64', 'nes', 'snes', 'sega', 'ps1', 'psp', 'dc', 'ws', 'ngp', 'lynx', 'pce', 'ps2', 'saturn', 'x360'])
        self.assertIn('CONSOLE = "nds"', read(NX / 'Nds.java'))
        self.assertIn('NDS = "nds"', read(NX / 'ConsoleIntro.java'))
        self.assertIn('FAVORITES = "favorites"', swipe)

    def test_swipe_leaves_scrolls_and_taps_alone(self):
        a = read(NX / 'AllGamesActivity.java')
        self.assertIn('inside(chipsScroll, e)', a)   # the chips' row scrolls sideways itself
        self.assertIn('getCurrentFocus() instanceof EditText', a)   # the search box selects sideways
        self.assertIn('Math.abs(dx) > 2 * Math.abs(dy)', a)   # mostly vertical: the page's scroll
        self.assertIn('cancel.setAction(MotionEvent.ACTION_CANCEL)', a)   # the tap under a swipe is cancelled
        self.assertIn('grid.announceForAccessibility(stopLabel(filter))', a)
        self.assertIn('AccessibilityAction(ACTION_NEXT', a)
        self.assertIn('PeanutsPrefs.motionReduced(this)', a)

    def test_game_boy_wired(self):
        gradle = read(REPO / 'android/app/build.gradle')
        self.assertIn("'libretrodroid.aar', 'radialgamepad.aar', 'gba-mgba.aar'", gradle)
        self.assertIn("android.sourceSets.main.java.srcDirs += 'src/gba/java'", gradle)
        self.assertIn("buildConfigField 'boolean', 'NX_GBA'", gradle)
        man = read(REPO / 'android/gbalib/project/gba/src/main/AndroidManifest.xml')
        self.assertIn('android:name="dev.nxnative.android.GbaActivity"', man)
        self.assertIn('android:process=":retro"', man)
        self.assertIn('PROCESS = ":retro"', read(NX / 'Gba.java'))
        self.assertIn('gameboy\tall\tlibmgba_libretro_android.so', read(REPO / 'tools/release/expected_libs.tsv'))
        self.assertIn('gameboy\tall\tliblibretrodroid.so', read(REPO / 'tools/release/expected_libs.tsv'))
        # the LibretroDroid GB and DS games run on is guarded like n64lib's: no SRAM or state read once the core is gone
        self.assertIn("'patches\\libretrodroid-sram-guard.patch'", read(REPO / 'android/gbalib/build_gba.ps1'))
        guard = read(REPO / 'android/gbalib/patches/libretrodroid-sram-guard.patch')
        self.assertEqual(guard.count('if (!core)'), 4)
        n64 = read(REPO / 'android/n64lib/patches/libretrodroid-vulkan.patch')
        for line in [l for l in guard.split('\n') if l.startswith('+') and not l.startswith('+++')]:
            self.assertIn(line, n64)
        self.assertIn("android\\gbalib\\gba-mgba.aar", read(REPO / 'tools/release/release.ps1'))
        self.assertIn('Gba.SCREEN', read(NX / 'AllGamesPlay.java'))
        about = read(SRC / 'main/java/dev/peanuts/ui/AboutData.java')
        for n in ('"mGBA"', '"LibretroDroid"', '"RadialGamePad"'):
            self.assertIn(n, about)
        for f in ('mgba-MPL-2.0.txt', 'mgba-blip_buf-LGPL-2.1.txt', 'mgba-inih-BSD-3.txt', 'oboe-Apache-2.0.txt', 'libretro-common-MIT.txt'):
            self.assertTrue((SRC / 'main/assets/licenses' / f).is_file(), f)

    def test_nintendo_ds_wired(self):
        gradle = read(REPO / 'android/app/build.gradle')
        self.assertIn("new File(projectDir, '../ndslib/nds-melonds.aar')", gradle)
        self.assertIn('def nxNds = nxGba && nxNdsAar.isFile()', gradle)   # the DS runs on the Game Boy's screen and libraries
        self.assertIn("nxNds ? 'src/nds/java' : 'src/nonds/java'", gradle)
        self.assertIn("buildConfigField 'boolean', 'NX_NDS'", gradle)
        for d in ('nds', 'nonds'):   # the same NdsPads either way, so GbaActivity builds without the DS too
            self.assertIn('static RadialGamePad left(Context c, String select, String menu)', read(SRC / d / 'java/dev/nxnative/android/NdsPads.java'))
        screen = read(SRC / 'gba/java/dev/nxnative/android/GbaActivity.java')
        self.assertIn('NDS_CORE = "libmelondsds_libretro_android.so"', screen)
        self.assertIn('new Variable("melonds_touch_mode", "touch", null)', screen)   # a finger on the bottom screen is the stylus
        self.assertIn('new Variable("melonds_network_mode", "disabled", null)', screen)
        self.assertIn('data.setGameFilePath(game);', screen)   # read by path in native code, not through the Java heap
        self.assertIn('getLifecycle().getCurrentState().isAtLeast(Lifecycle.State.CREATED)', screen)   # no SRAM read after LibretroDroid's session ended
        self.assertNotIn('protected void onDestroy() {\n        saveBattery();', screen)
        self.assertIn('NDS_MIN_TOUCH_MS', screen)   # a quick tap lasts a frame or more
        self.assertIn('picture.place(view, vp, align);', screen)   # the screens clear of the buttons
        # LibretroDroid 0.14.0's readFileAsBytes(descriptor) double-closes it and fdsan aborts :retro: only a core that opens its files itself (need_fullpath: the
        # Sega CD's and the PlayStation's discs) is given descriptors, which never come to that function
        self.assertEqual(screen.count('data.setGameVirtualFiles('), 1)
        self.assertIn('if (d.path != null) data.setGameFilePath(d.path); else data.setGameVirtualFiles(d.files);', screen)
        self.assertIn('.putExtra("console", padKey())', screen)
        self.assertIn('nintendo-ds\tall\tlibmelondsds_libretro_android.so', read(REPO / 'tools/release/expected_libs.tsv'))
        self.assertIn("android\\ndslib\\nds-melonds.aar", read(REPO / 'tools/release/release.ps1'))
        self.assertIn('"melonDS DS"', read(SRC / 'main/java/dev/peanuts/ui/AboutData.java'))
        self.assertTrue((SRC / 'main/assets/licenses/melondsds-LICENSE.txt').is_file())
        self.assertIn('Nintendo_-_Nintendo_DS', read(NX / 'GameArt.java'))
        self.assertIn('OtherGames.NDS.equals(k)', read(NX / 'EmuReportActivity.java'))
        sheet = read(NX / 'ConsolesSheet.java')
        self.assertIn('else if (OtherGames.NDS.equals(g.console)) d0++; else if (OtherGames.N64K.equals(g.console)) s0++; else if (OtherGames.N3DS.equals(g.console)) t0++;', sheet)   # a DS (or N64) game is not counted as a 3DS one

    def test_shared_folders_time_and_reports(self):
        gba, n64, other = read(NX / 'Gba.java'), read(NX / 'N64.java'), read(NX / 'OtherGames.java')
        self.assertEqual((gba + n64).count('releasePersistableUriPermission('), 1)   # one place, which looks at who else uses the folder first
        release = gba[gba.index('static void release('):gba.index('releasePersistableUriPermission(')]
        for w in ('Prefs.of(c).getAll()', 'azahar_preferences', 'dolphin/Config/Dolphin.ini', 'cemu/settings.xml'):
            self.assertIn(w, release)
        self.assertIn('release(c, tree);', gba[gba.index('static void removeFolder('):])   # every console's folders go through it
        self.assertIn('Gba.SCREEN, N64.SCREEN}', read(NX / 'AllGamesPlay.java'))   # the time played counts
        self.assertIn('OtherGames.N64K.equals(k)', read(NX / 'EmuReportActivity.java'))
        self.assertIn('List<Game> out = new ArrayList<>();   // each folder has its own MAX', other)

    def test_a_sent_report_is_remembered_when_the_screen_is_gone(self):
        """Folding the phone while a report is sent rebuilds the screen: the key that brings the developer's answer back is kept before that is looked at"""
        for f in ('FeedbackFlow.java', 'AskDevForm.java', 'OtherEmuReport.java'):
            s = read(NX / f)
            done = s[s.index('private static void done('):]
            self.assertLess(done.index('FollowUp.remember(a.getApplicationContext()'), done.index('a.isDestroyed()'), f)

    def test_nintendo_ds_pins_match(self):
        readme = read(REPO / 'android/ndslib/README.md')
        script = read(REPO / 'android/ndslib/build_nds.ps1')
        commits = re.findall(r"Commit = '([0-9a-f]{40})'", script)
        self.assertEqual(len(commits), 13)
        for commit in commits:
            self.assertIn(commit, readme)
        self.assertNotIn('buildbot', script.lower())
        self.assertIn('-DFETCHCONTENT_FULLY_DISCONNECTED=ON', script)   # the build fetches nothing of its own
        ignore = read(REPO / 'android/ndslib/.gitignore')
        self.assertIn('*.aar', ignore)
        self.assertIn('project/nds/jniLibs/', ignore)

    def test_pins_match(self):
        readme = read(REPO / 'android/gbalib/README.md')
        script = read(REPO / 'android/gbalib/build_gba.ps1')
        for commit in re.findall(r"Commit = '([0-9a-f]{40})'", script) + re.findall(r"= '([0-9a-f]{40})'", script):
            self.assertIn(commit, readme)
        self.assertNotIn('buildbot', script.lower())

    def test_never_prebuilt(self):
        ignore = read(REPO / 'android/gbalib/.gitignore')
        self.assertIn('*.aar', ignore)
        self.assertIn('project/gba/jniLibs/', ignore)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_console_swipe_and_files(self):
        with tempfile.TemporaryDirectory() as d:
            srcs = [NX / 'ConsoleSwipe.java', NX / 'ConsoleHide.java', NX / 'GbaFiles.java', JT / 'dev/nxnative/android/ConsoleSwipeJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.ConsoleSwipeJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
