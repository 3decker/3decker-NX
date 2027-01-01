"""The "game closed" notice after the launcher's screen was made again (folding, the dark theme) while one was up: the dialog of the old screen still answers
isShowing(), so ExitWatch asks whether it is on this screen. ExitWatch.noticeUp of both launchers, run on a JDK with stand-ins for Android's two classes."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import javarun  # UTF-8 javac/java and a timeout on every OS

ROOT = Path(__file__).resolve().parents[3]
SOURCES = [ROOT / d / 'android/app/src/main/java/dev/nxnative/android/ExitWatch.java' for d in ('.', 's2')]


def method(s, head):
    i = s.index(head)
    j, depth = s.index('{', i), 0
    while True:
        depth += {'{': 1, '}': -1}.get(s[j], 0)
        j += 1
        if not depth:
            return s[i:j]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'a JDK required')
class NoticeAfterRemade(unittest.TestCase):
    def test_no_bare_is_showing_gate(self):
        for p in SOURCES:
            s = p.read_text(encoding='utf-8')
            self.assertNotIn('showing != null && showing.isShowing() || digesting', s, p)
            self.assertIn('noticeUp(a) || digesting', s, p)
            self.assertEqual(s.count('.show(); showingOn = a;'), 2, p)

    def test_notices_stay_under_a_tap_outside(self):
        """A notice that opens by itself over Home or a game's page: a tap meant for Play does not close it unread (the game then did not start, without a word)"""
        for p in SOURCES:
            s = p.read_text(encoding='utf-8')
            self.assertRegex(s, r'showing = self\[0\] = b\.show\(\); showingOn = a;\s*showing\.setCanceledOnTouchOutside\(false\);', p)
            b = p.with_name('AutoBackup.java')
            self.assertEqual(method(b.read_text(encoding='utf-8'), 'static boolean say(').count('.show().setCanceledOnTouchOutside(false);'), 2, b)

    def test_notice_up(self):
        for p in SOURCES:
            with self.subTest(p=p), tempfile.TemporaryDirectory() as td:
                java = '''
class Activity {}
class AlertDialog { boolean up = true; boolean isShowing() { return up; } }
public class T {
    static AlertDialog showing; static Activity showingOn;
    %s
    public static void main(String[] args) {
        Activity first = new Activity(), second = new Activity();
        StringBuilder r = new StringBuilder().append(noticeUp(first));
        showing = new AlertDialog(); showingOn = first;
        r.append(' ').append(noticeUp(first)).append(' ').append(noticeUp(second)).append(' ').append(showing == null);
        showing = new AlertDialog(); showingOn = second;
        showing.up = false;
        r.append(' ').append(noticeUp(second));
        System.out.println(r);
    }
}
''' % method(p.read_text(encoding='utf-8'), 'private static boolean noticeUp').replace('android.app.Activity', 'Activity')
                (Path(td) / 'T.java').write_text(java, encoding='utf-8')
                r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', td, str(Path(td) / 'T.java')], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = javarun.run(['java', '-cp', td, 'T'], capture_output=True, text=True)
                self.assertEqual(r.stdout.split(), ['false', 'true', 'false', 'true', 'false'], r.stderr)


if __name__ == '__main__':
    unittest.main()
