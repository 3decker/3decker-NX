"""3DECKER-NX: a game of any console left open is known before an update of the app or a change of its consoles ends it. OpenGameMark on a JVM (OpenGameJvmTest: each
console, its mark held by another process; skipped without a JDK), and from the sources: every process that shows a game is one it knows, each process holds the mark, the
installer asks before the saves are copied and again before Android's question, and what it says is in the app's languages."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'
UP = SRC / 'main/java/dev/peanuts/update'


def read(p):
    return p.read_text(encoding='utf-8')


class Static(unittest.TestCase):
    def test_the_processes_are_the_manifests(self):
        keys = read(NX / 'ShortcutKeys.java')
        process = {k: p for ks, p in re.findall(r'((?:case \w+: )+)return "(:\w+)";', keys) for k in re.findall(r'case (\w+):', ks)}
        for console, text in {'GC': 'android/gclib/dolphin-2609b-3decker.patch', 'N3DS': 'android/3dslib/azahar-2127.1.1-3decker.patch', 'WIIU': 'android/wiiulib/cemu-0.5-3decker.patch',
                              'N64': 'android/n64lib/project/n64/src/main/AndroidManifest.xml', 'GBA': 'android/gbalib/project/gba/src/main/AndroidManifest.xml'}.items():
            self.assertIn(f'android:process="{process[console]}"', read(REPO / text), console)
        self.assertIn("f'android:process=\":{p}_s2\"'", read(REPO / 'android/s2lib/import_s2.py'))
        self.assertEqual(process['SWITCH2'], process['SWITCH'] + '_s2')
        mark = re.search(r'CONSOLES = \{([^}]*)\}', read(NX / 'OpenGameMark.java')).group(1)
        self.assertEqual({process[k] for k in re.findall(r'ShortcutKeys\.(\w+)', mark)}, set(process.values()))

    def test_every_process_marks_its_game(self):
        self.assertIn('OpenGame.install(this);', read(NX / 'NxApp.java'))

    def test_asked_before_an_install(self):
        free = read(UP / 'Install.java')
        free = free[free.index('static void free(Context c)'):free.index('private static boolean packing')]
        self.assertIn('OpenGame.console(c)', free)
        self.assertIn('Problem.Why.GAME_RUNS', free)
        up = read(UP / 'Updates.java')
        install = up[up.index('public static void install(Activity a)'):up.index('private static void handOver(Activity a)')]
        self.assertLess(install.index('Install.free('), install.index('UpdateSavesUi.beforeInstall('))
        self.assertIn('Install.free(app)', up[up.index('private static void handOver(Activity a)'):])
        old = read(NX / 'Updater.java')
        old = old[old.index('private static void install(Activity a, File apk)'):]
        self.assertLess(old.index('OpenGame.console(a)'), old.index('UpdateSavesUi.beforeInstall('))

    def test_nothing_closes_a_game(self):
        for f in ('OpenGame', 'OpenGameMark'):
            self.assertNotRegex(read(NX / f'{f}.java'), r'killProcess|finishAndRemoveTask|\.finish\(|ExitRequest')

    def test_said_in_seven_languages(self):
        for t in re.search(r'GAME_RUNS\("([^"]+)", "([^"]+)"', read(UP / 'Problem.java')).groups():
            for lang in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru'):
                self.assertIn('\n' + t + '\t', read(SRC / f'main/assets/3decker-nx/i18n/{lang}.tsv'), (t, lang))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_each_console(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as work:
            srcs = [NX / 'ShortcutKeys.java', NX / 'OpenGameMark.java', SRC / 'jvmtest/java/dev/nxnative/android/OpenGameJvmTest.java']
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d] + [str(s) for s in srcs], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.OpenGameJvmTest', work], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-3000:])
            self.assertRegex(r.stdout, r'^ok \d+')


if __name__ == '__main__':
    unittest.main()
