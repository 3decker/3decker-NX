"""Home's strip of a game being prepared (PrepareStrip): what the Switch 2 module tells it (PrepareState) on the JVM with small stand-ins; one percent for the strip and the
notifications; that it only listens, at most once a second and while Home is seen; and its words in the app's languages."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun

REPO = Path(__file__).resolve().parents[3]
APP, S2 = REPO / 'android/app/src', REPO / 's2/android/app/src'
J = 'java/dev/nxnative/android'

STUBS = {
    'android/content/Context.java': 'package android.content; public class Context { }',
    'dev/nxnative/android/Profile.java': 'package dev.nxnative.android; final class Profile { static String missing(String t, String n) { return t.equals("gone") ? "no profile" : null; } }',
    'dev/nxnative/android/PackService.java': 'package dev.nxnative.android; final class PackService { static java.util.List<String> queued(android.content.Context c) { return java.util.List.of("/next"); } }',
    'dev/nxnative/android/Job.java': '''package dev.nxnative.android;
import java.io.*; import java.nio.file.*;
final class Job {
    static File last; private final String[] s; Job(String t) { s = t.trim().split(","); }
    static Job of(File f, String j) { return j.isEmpty() ? null : new Job(j); } static Job read(File f) throws IOException { return new Job(Files.readString(f.toPath())); }
    static File remembered(android.content.Context c) { return last; }
    String titleId() { return s[0]; } String name() { return s[1]; } String state() { return s[2]; } String reason() { return ""; }
    double overall() { return Double.parseDouble(s[3]); } long shadersEta() { return 90; } long updated() { return 7; }
}''',
    'dev/nxnative/android/T.java': '''package dev.nxnative.android;
public final class T { public static void main(String[] a) throws Exception {
    System.out.println(String.join("|", PrepareState.of(null, "/j", "id,Name,running,0.556")));
    System.out.println(PrepareState.of(null, "/j", "") + " " + PrepareState.of(null, "/j", "gone,Name,running,0.5") + " " + PrepareState.of(null, null, null));
    Job.last = new java.io.File(a[0]); System.out.println(PrepareState.of(null, null, null));
    java.nio.file.Files.writeString(Job.last.toPath(), "id,Name,failed,0.4"); System.out.println(String.join("|", PrepareState.of(null, null, null)));
} }''',
}


def read(p): return p.read_text(encoding='utf-8')


class Strip(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_switch_2_state(self):
        with tempfile.TemporaryDirectory(prefix='strip_', ignore_cleanup_errors=True) as t:
            tmp = Path(t); files = []
            for f, text in STUBS.items():
                p = tmp / 'stub' / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='utf-8'); files.append(str(p))
            r = javarun.run(['javac', '-d', str(tmp / 'classes'), str(S2 / 'ondevice' / J / 'PrepareState.java'), *files], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(tmp / 'classes'), 'dev.nxnative.android.T', str(tmp / 'job')], capture_output=True, text=True)
            self.assertEqual(r.stdout.split('\n')[:4], ['Name|running||56|90|1|7', 'null null null', 'null', 'Name|failed||40|90|1|7'], r.stderr)

    def test_one_percent(self):
        """The build tells the packer its percent at every look (a game's build and one with mods); both packers' bars are the whole preparation's"""
        prepare = read(APP / 'main/java/dev/peanuts/build/Prepare.java')
        self.assertEqual(prepare.count('int pct = weigh(o, si, state);'), prepare.count('            tellPacker(file, pct);'))
        pack = read(APP / 'ondevice' / J / 'PackService.java')
        number = re.search(r'MSG_PERCENT = (\d+)', pack).group(1)
        self.assertIn(f'MSG_PERCENT = {number};', read(APP / 'main/java/dev/peanuts/build/Upstream.java'))
        self.assertEqual(len(re.findall(rf'MSG_\w+ = {number}\b', pack)), 1)
        self.assertIn('int pct = percent(j);', pack)
        for src in (pack, read(S2 / 'ondevice' / J / 'PackService.java')):
            self.assertIn('b.setProgress(100, pct, false);', src)
            self.assertNotIn('b.setProgress((int)', src)

    def test_it_only_listens(self):
        s = read(APP / 'main' / J / 'PrepareStrip.java')
        self.assertIn('TURN_MS = 1000', s)
        self.assertIn('bindService(S2.packer(a), this, 0)', s)   # starts no packer
        stop = s.split('private void stop() {')[1].split('\n    }\n')[0]
        for x in ('BuildPipeline.unobserve(changed)', 'h.removeCallbacks(look)', 'link.stop()'): self.assertIn(x, stop)
        self.assertNotIn('LongClick', s)
        died = s.split('onBindingDied(ComponentName n) {')[1].split('\n        }\n')[0]   # the packer stopped itself: bound again, or its next start is not heard
        self.assertLess(died.index('unbindService(this)'), died.index('start();'))
        end = s.split('class End {')[1].split('\n    }\n')[0]   # static: no screen in it
        self.assertNotRegex(end, r'Activity|Runnable|View')
        home = read(APP / 'main' / J / 'MainActivity.java')
        self.assertLess(home.index('Ondevice.attach(this, content'), home.index('new PrepareStrip(this)'))   # SetupPage knows the card under the header by its place

    def test_switch_2_opens_its_sheet(self):
        self.assertIn('putExtra("tdx_prepare", true)', read(APP / 'main' / J / 'S2.java'))
        self.assertIn('getBooleanExtra("tdx_prepare", false)', read(S2 / 'main' / J / 'MainActivity.java'))

    def test_words(self):
        for lang in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
            rows = dict(l.split('\t')[:2] for l in read(APP / f'main/assets/3decker-nx/i18n/{lang}.tsv').splitlines() if '\t' in l and not l.startswith('#'))
            for en in ('Preparing {}', 'Preparing {} stopped', 'Tap to see why', 'Waiting to build {}', 'Paused: {}', 'Building {} with mods'):
                self.assertTrue(rows.get(en), f'{lang}: {en}')
                self.assertEqual(rows[en].count('{}'), en.count('{}'), f'{lang}: {en}')


if __name__ == '__main__':
    unittest.main()
