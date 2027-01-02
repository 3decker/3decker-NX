"""3DECKER-NX: Share log and the build log's .zip send a cleaned copy (android/app/src/main/java/dev/nxnative/android/CleanLog.java, by Feedback.cleanLine, the
reports' own rules): each kind of private data goes, every GPU, crash and shader line stays byte for byte, a log of many MB goes through a small heap, a failure
leaves no copy (CleanLogJvmTest); and no screen sends a log in any other way (the wiring). The build log's entries: test_android_build_log.py."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src'
NX = APP / 'main/java/dev/nxnative/android'
UI = APP / 'main/java/dev/peanuts/ui'
LINE = 'Private data was removed. Look through it before posting it in public.'


def read(p):
    return p.read_text(encoding='utf-8')


def body(text, head):
    return text.split(head)[1].split('\n    }\n')[0]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Copy(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='cleanlog_') as t:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t + '/c'] + [str(NX / f) for f in ('Feedback.java', 'GpuStop.java', 'ExitNotice.java', 'NewLines.java', 'SendOnce.java', 'CleanLog.java')]
                        + [str(APP / 'jvmtest/java/dev/nxnative/android/CleanLogJvmTest.java')], check=True)
            Path(t, 'd').mkdir()
            r = javarun.run(['java', '-Xmx48m', '-Dfile.encoding=UTF-8', '-cp', t + '/c', 'dev.nxnative.android.CleanLogJvmTest', t + '/d', '40'], capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.strip().endswith('ok'), r.stdout)


class Wiring(unittest.TestCase):
    def test_every_route(self):
        main, ui = read(NX / 'MainActivity.java'), read(UI / 'BuildLogUi.java')
        # Settings, the game's page and the "Game stopped" notice end in shareLog(File, File) (test_share_log_choice.py), the in-game menu and the start card here
        self.assertIn('public void shareLog(File log, File digest) { dev.peanuts.ui.BuildLogUi.shareClean(this, log, digest); }', main)
        self.assertIn('dev.peanuts.ui.BuildLogUi.shareClean(a, log, null);', body(read(NX / 'InGamePanel.java'), 'private static void shareLog(Activity a, String id, String name) {'))
        self.assertIn('BuildLogUi.shareClean(a, log, null);', body(read(UI / 'StartCover.java'), 'private static void share(Activity a) {'))
        clean = body(ui, 'public static void shareClean(Activity a, File log, File digest) {')
        self.assertIn('CleanLog.copy(log, dir, folders, gone::get)', clean.split('new Thread(')[1])
        self.assertIn('CleanLog.copy(digest, dir, folders, gone::get)', clean.split('new Thread(')[1])
        self.assertIn('sendClean(a, c.log, c.digest)', clean)
        self.assertNotIn('sendClean(a, log', clean)

    def test_only_copies_are_served(self):
        p = read(NX / 'LogProvider.java')
        self.assertIn('new File(shareDir(getContext()), n)', body(p, 'private File file(Uri uri) throws FileNotFoundException {'))
        self.assertIn('new File(c.getCacheDir(), "share-log")', p)
        # nobody else builds a link to a log, and nobody else sends one
        for f in sorted((APP / 'main/java').rglob('*.java')) + sorted((APP / 'ondevice/java').rglob('*.java')):
            t = read(f)
            if f.name != 'LogProvider.java':
                self.assertNotIn('".logs', t, f.name)
            if f.name != 'BuildLogUi.java':
                self.assertNotIn('LogProvider.uri(', t, f.name)
                self.assertNotIn('BuildLogProvider.uri(', t.replace('static Uri uri(', ''), f.name)

    def test_one_set_of_rules(self):
        f = read(NX / 'Feedback.java')
        self.assertIn('cleanLine(', body(f, 'private static void clean(String l, StringBuilder out) {'))
        c = read(NX / 'CleanLog.java')
        self.assertIn('Feedback.cleanLine(', c)
        self.assertNotIn('Pattern', c)
        z = read(APP / 'main/java/dev/peanuts/build/BuildLogBundle.java')
        zipped = z.split('public static final class Zip')[1].split('// ---- The summary')[0]
        self.assertEqual(zipped.count('z.write('), 2)   # text() and file(), both cleaned first
        self.assertEqual(len(re.findall(r'= clean\(path, ', zipped)), 2)

    def test_deleted_later(self):
        sweep = body(read(UI / 'BuildLogUi.java'), 'public static void sweep(Context c) {')
        self.assertIn('CleanLog.sweep(LogProvider.shareDir(app), now)', sweep)
        self.assertIn('BuildLogBundle.clean(BuildLogShare.outDir(app), now', sweep)
        self.assertIn('dev.peanuts.ui.BuildLogUi.sweep(this)', read(NX / 'MainActivity.java'))

    def test_said(self):
        ui = read(UI / 'BuildLogUi.java')
        self.assertIn('CLEANED = "' + LINE + '"', ui)
        self.assertEqual(ui.count('(CLEANED)') + ui.count('(a, CLEANED)'), 2)   # a run's sheet, a build's
        for lang in ('es', 'pt', 'fr', 'ar', 'vi', 'ru', 'id', 'ko', 'th'):
            rows = dict(l.split('\t', 1) for l in read(APP / f'main/assets/3decker-nx/i18n/{lang}.tsv').splitlines() if '\t' in l)
            for text in (LINE, 'The log was not shared: {}'):
                self.assertTrue(rows.get(text), f'{lang}: {text}')
        guide = read(REPO / 'peanuts-docs/players/troubleshooting/README.md')
        self.assertIn('look through it before you post it in public', guide)


if __name__ == '__main__':
    unittest.main()
