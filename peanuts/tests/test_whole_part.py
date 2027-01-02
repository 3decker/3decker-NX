"""3DECKER-NX (issue #157): a game file whose first checksums do not match was altered, or its key is wrong: the importer compares the whole part with the SHA-256 its
title's metadata records (nximport_check_whole; dm/peanuts/import/tests/verify_test.c), and the card says which. Only the card: what a report carries stays as it was.
BuildService's own lines of a failed import are cut out of the source and run on the JVM with a made-up importer, their log goes through Feedback.logExcerpt, which
makes the text a report sends, and that text must be the same whatever the importer found (skipped without a JDK)."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  UTF-8 javac/java and a timeout on every OS

MAIN = REPO / 'android/app/src/main/java'
BUILD, NX = MAIN / 'dev/peanuts/build', MAIN / 'dev/nxnative/android'
SERVICE = BUILD / 'BuildService.java'
DLC = 'X2 [DLC].nsp: the DLC 010078d000f8900a is damaged: hash level 1 of its RomFS does not match its checksum'
BASE = 'Kart.xci: the base game is damaged: the hash table of its ExeFS does not match its checksum'

EXCERPT = 'package dev.nxnative.android; public final class Excerpt { public static String of(java.io.File f) { return Feedback.logExcerpt(f); } }'
PREFS = 'package dev.peanuts; public final class PeanutsPrefs { public static String kept; public static void importFailed(Object c, java.io.File f, String m) { kept = f + m; } }'
RUN = r'''package dev.peanuts.build;
import java.io.*; import java.util.*;
class Prepare { static final String RETRY_SHARE = "Tap Retry."; }
class BuildWatch { static boolean full(String s) { return false; } }
class DirectCheck { static File altered(String why, List<File> in) { return in.get(0); } static String mark(File f) { return " kept"; } }   // its own: test_direct_check.py
class SystemClock { static long elapsedRealtime() { return 0; } }
class Importer {
    interface Progress { void on(String step, long done, long total); }
    static int whole, asked; static String why;
    static String lastError() { return why; }
    static int checkWhole(Progress p) { asked++; p.on("check/X2 [DLC].nsp", 50, 100); p.on("check/X2 [DLC].nsp", 100, 100); return whole; }
}
public final class WholePart {
    static class Iw { void heard() {} }
    final List<String> log = new ArrayList<>(), shown = new ArrayList<>();
    final String name = "Kart"; final long runStart = System.currentTimeMillis(); final int lastPercent = 3; boolean cancelled;
    void log(String s) { log.add(s); }
    void show(String step, int percent, String detail) { shown.add(detail); }
    String leftOutHere() { return " (left out)"; }
    final String filesUnread = ""; final List<File> inputs = Arrays.asList(new File("Kart.xci"));
@CUT@
    void failed() throws IOException {
        int rc = -1; boolean deleted = false, again = false; String kept = ""; long importStart = System.currentTimeMillis(); long[] last = {0}; Iw iw = new Iw();
@BLOCK@
    }
    public static void main(String[] a) throws Exception {
        Importer.why = a[1];
        for (String k : a[2].split(",")) {
            WholePart w = new WholePart();
            Importer.whole = Integer.parseInt(k); Importer.asked = 0;
            BuildListener.Failure f = null; dev.peanuts.PeanutsPrefs.kept = "";
            try { w.failed(); } catch (BuildListener.Failure e) { f = e; }
            w.logEnd(false, f.code, f.getMessage());
            File out = new File(a[0], "010078D000F88000.log");
            try (Writer o = new OutputStreamWriter(new FileOutputStream(out), "UTF-8")) { o.write("2027-01-01 10:00:00.000 [start] build of Kart\n"); for (String l : w.log) o.write("2027-01-01 10:00:01.000 " + l + "\n"); }
            System.out.println("== " + k + " " + Importer.asked);
            System.out.println("SCREEN " + f.screen);
            System.out.println("SHOWN " + w.shown);
            System.out.println("KEPT " + dev.peanuts.PeanutsPrefs.kept);
            System.out.println("REPORT " + dev.nxnative.android.Excerpt.of(out).replace("\n", "|"));
        }
        WholePart w = new WholePart(); w.cancelled = true; Importer.asked = 0;
        try { w.failed(); } catch (BuildListener.Failure e) { System.out.println("== stopped " + Importer.asked + "\nSCREEN " + e.screen + " " + e.code); }
    }
}
'''


def method(src, head):
    at = src.index(head)
    return src[at:src.index('\n    }\n', at) + 7]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class WholePart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='whole_')
        d = Path(cls.tmp.name)
        src = SERVICE.read_text(encoding='utf-8')
        cut = method(src, '    private void logEnd(') + next(l for l in src.splitlines(keepends=True) if l.startswith('    private String forLog(')) + method(src, '    private BuildListener.Failure importFailure(')
        at = src.index('                String why = Importer.lastError();\n                log("import: the importer returned')
        block = src[at:src.index(';\n', src.index('throw importFailure(', at)) + 2]
        for n, t in (('WholePart.java', RUN.replace('@CUT@', cut).replace('@BLOCK@', block)), ('Excerpt.java', EXCERPT), ('PeanutsPrefs.java', PREFS)): (d / n).write_text(t, encoding='utf-8')
        (d / 'c').mkdir()
        c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'c')] + [str(p) for p in (
            d / 'WholePart.java', d / 'Excerpt.java', d / 'PeanutsPrefs.java', BUILD / 'Compressed.java', BUILD / 'BuildListener.java', BUILD / 'BuildLog.java', NX / 'Feedback.java', NX / 'GpuStop.java', NX / 'ExitNotice.java', NX / 'NewLines.java',
            NX / 'SendOnce.java')], capture_output=True, text=True)
        assert c.returncode == 0, c.stderr

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def ends(self, why):
        d = self.tmp.name
        r = javarun.run(['java', '-Dfile.encoding=UTF-8', '-Dstdout.encoding=UTF-8', '-cp', d + '/c', 'dev.peanuts.build.WholePart', d, why, '0,1,2'], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        out = {}
        for one in r.stdout.split('== ')[1:]:
            lines = one.splitlines()
            out[lines[0].split()[0]] = {'asked': lines[0].split()[1], **{l.split(' ', 1)[0]: l.split(' ', 1)[1] for l in lines[1:]}}
        return out

    def test_the_card_says_which(self):
        for why, dlc in ((DLC, True), (BASE, False)):
            e = self.ends(why)
            self.assertIn('Its contents do not match the checksums inside it', e['0']['SCREEN'])   # nothing to compare: as before
            self.assertIn('could not be opened, so Kart was not imported. Nothing was changed. The file is as it was made, so copying it again does not help: its key is wrong, or the app reads this file'
                          ' wrongly. Check your keys, or make a new dump from your console.', e['1']['SCREEN'])
            self.assertIn('is damaged or was changed, so Kart was not imported. Nothing was changed.', e['2']['SCREEN'])
            self.assertIn('Get it again from your own copy', e['2']['SCREEN'])
            for k in '012': self.assertEqual('leave only this DLC out' in e[k]['SCREEN'], dlc, (k, why))
            self.assertEqual(len({e[k]['SCREEN'] for k in '012'}), 3)
            self.assertEqual([e[k]['KEPT'] for k in '012'], ['Kart.xci kept', '', 'Kart.xci kept'])   # for a direct build of it next; not when the file is as it was made
            self.assertIn('Checking X2 [DLC].nsp: 100 %', e['1']['SHOWN'])   # its progress is on the screen

    def test_the_report_is_as_it_was(self):
        for why in (DLC, BASE):
            e = self.ends(why)
            sent = {re.sub(r'after \d+', 'after N', e[k]['REPORT']) for k in '012'}
            self.assertEqual(len(sent), 1, sent)
            text = sent.pop()
            self.assertIn('the importer returned -1:', text)
            self.assertIn('does not match its checksum', text)
            self.assertIn('[end] failed (file_damaged):', text)
            self.assertIn('Its contents do not match the checksums inside it', text)   # the end's own words, as before
            for w in ('as it was made', 'was changed, so', 'own copy', 'the key', 'its key', 'Check your keys', 'Checking ', 'leave only this DLC out', "This DLC's ID"): self.assertNotIn(w, text)

    def test_a_kind_of_encryption_not_read(self):
        e = self.ends('X2 [DLC].nsp: the DLC 010078d000f8900a: its RomFS uses encryption type 5 (not supported)')['0']
        self.assertIn('X2 [DLC].nsp uses a kind of encryption this app does not read, so Kart was not imported.', e['SCREEN'])
        self.assertIn("This DLC's ID is 010078D000F8900A.", e['SCREEN'])
        self.assertNotIn('is damaged, so Kart', e['SCREEN'])
        self.assertIn('uses encryption type 5 (not supported)', e['REPORT'])   # the card asks for a report: it has to say which kind
        for w in ("This DLC's ID", 'leave only this DLC out'): self.assertNotIn(w, e['REPORT'])

    def test_a_stop_asks_nothing(self):
        e = self.ends(DLC)['stopped']
        self.assertEqual((e['asked'], e['SCREEN']), ('0', 'Build cancelled. cancelled'))


class Wiring(unittest.TestCase):
    def test_only_the_card_gets_it(self):
        s = SERVICE.read_text(encoding='utf-8')
        self.assertIn('logEnd(ok, code, message);\n        return new String[] {screen == null ? message : screen,', s)
        self.assertEqual(s.count('Importer.checkWhole('), 1)
        for m in re.findall(r'log\([^\n]*', s): self.assertNotRegex(re.sub(r'"(?:[^"\\]|\\.)*"', '""', m), r'\bwhole\b|\.screen\b|[( +]screen\b')
        show = method(s, '    private void show(String step, int percent, String detail) {')
        self.assertNotIn('BuildLogShare', show)

    def test_no_key_is_printed(self):
        c = (REPO / 'dm/peanuts/import/nximport.c').read_text(encoding='utf-8')
        body = c[c.index('int nximport_check_whole('):]
        body = body[:body.index('\n}\n')]
        self.assertNotRegex(body, r'printf\(stderr|key|nx_hex')


if __name__ == '__main__':
    unittest.main()
