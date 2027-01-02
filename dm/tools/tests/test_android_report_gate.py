"""3DECKER-NX: a report of a problem needs the log or a few words before Send (ReportGate, FeedbackFlow.show). Each case on the JVM; what the sheet does with the answer, the
ways that must stay as they are (a kept report, It works, ideas), and the texts in every language, by the source. The JVM half is skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
RUN = r'''package dev.nxnative.android;
public final class Run {
    static int n;
    static void is(Feedback.Kind k, String what, boolean there, boolean in, boolean said, ReportGate.Next want) {
        ReportGate.Next got = ReportGate.next(k, what, there, in, said); n++;
        if (got != want) throw new AssertionError(k + " [" + what + "] there " + there + " in " + in + " said " + said + ": " + got + ", wanted " + want);
    }
    public static void main(String[] a) {
        String[] none = {null, "", "  \n", "...", "?!", "a", "\ud83d\ude21\ud83d\ude21", "-"}, words = {"stuck at 0 %", "se cierra", "crash", "\uba48\ucda4", "\u95ea\u9000", "\u062a\u0648\u0642\u0641", "\u0e04\u0e49\u0e32\u0e07", "0%0"};
        for (Feedback.Kind k : Feedback.Kind.values()) for (boolean said : new boolean[] {false, true}) {
            if (k == Feedback.Kind.WORKS) { for (String w : none) for (int i = 0; i < 4; i++) is(k, w, i > 1, i % 2 == 1, said, ReportGate.Next.SEND); continue; }   // as it was
            for (String w : none) {
                is(k, w, true, true, said, ReportGate.Next.SEND);             // the log goes
                is(k, w, true, false, said, ReportGate.Next.WORDS_OR_LOG);    // taken out, nothing said
                is(k, w, false, false, said, ReportGate.Next.WORDS);          // there is none
                is(k, w, false, true, said, ReportGate.Next.WORDS);           // its box is ticked, and nobody sees it: there is none
            }
            for (String w : words) {
                is(k, w, true, true, said, ReportGate.Next.SEND);
                is(k, w, false, false, said, ReportGate.Next.SEND);           // no log exists: never required
                is(k, w, false, true, said, ReportGate.Next.SEND);
                is(k, w, true, false, said, said ? ReportGate.Next.SEND : ReportGate.Next.SAY_ONCE);
            }
        }
        System.out.println("ok " + n);
    }
}
'''


def java(name): return (SRC / f'{name}.java').read_text(encoding='utf-8')


class Gate(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_each_case(self):
        with tempfile.TemporaryDirectory(prefix='gate_') as t:
            Path(t, 'Run.java').write_text(RUN, encoding='utf-8')
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', t + '/c', *(str(SRC / f'{n}.java') for n in ('Feedback', 'GpuStop', 'ExitNotice', 'NewLines', 'ReportGate')), t + '/Run.java'],
                            capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t + '/c', 'dev.nxnative.android.Run'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertRegex(r.stdout, r'^ok \d{3}')

    def test_the_sheet_stays_open_and_keeps_the_words(self):
        s = java('FeedbackFlow')
        s = s[s.index('private static void show(Activity a, String id'):s.index('/** A button as wide as its words */')]
        self.assertIn('sh.setPositiveButton("Send", null);', s)   # Android's own closes the sheet, and the words went with it
        gate = s[s.index('ReportGate.Next next'):]
        self.assertEqual(s.count('send(a, k, title'), 1)
        self.assertEqual(s.count('self[0].dismiss(); send(a, k, title'), 1)
        self.assertEqual(gate.count('go.run()'), 3)   # it may go; with the log; without it, after that was said
        self.assertLess(gate.index('back.noLogSaid = true'), gate.index('"Send it without the log?"'))
        self.assertNotIn('what.setText(', gate)
        self.assertRegex(s, r'addLog\.setOnClickListener\(.*attach\.setChecked\(true\)')

    def test_the_other_ways_are_as_they_were(self):
        users = {p.name for p in SRC.glob('*.java') if 'ReportGate.' in p.read_text(encoding='utf-8')}
        self.assertEqual(users, {'FeedbackFlow.java'})
        kept = java('FeedbackFlow')
        kept = kept[kept.index('static void sendKept('):kept.index('/** One POST of the report')]
        self.assertNotIn('ReportGate', kept)   # a report kept by an older version still goes, whatever it has (UnsentOffer)

    def test_texts(self):
        flow = java('FeedbackFlow')
        texts = ['Include the log', 'Write in a few words what happened.', 'Write in a few words what happened, or include the log.', 'Send it without the log?',
                 'The log helps us find what went wrong. Without it we may not be able to help.', 'Send without it']
        for t in texts: self.assertIn(f'"{t}"', flow)
        self.assertNotRegex(flow.lower(), r'"[^"]*\b(false|fake) report')
        for f in sorted(I18N.glob('*.tsv')):
            rows = dict(l.split('\t', 1) for l in f.read_text(encoding='utf-8').splitlines() if '\t' in l)
            for t in texts: self.assertTrue(rows.get(t), f'{f.name}: {t}')


if __name__ == '__main__':
    unittest.main()
