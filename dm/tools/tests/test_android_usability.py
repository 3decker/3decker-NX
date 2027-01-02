"""3DECKER-NX: the launcher's usability helpers, run on the JVM (android/app/src/jvmtest): each has no Android classes."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TESTS = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Usability(unittest.TestCase):
    def run_jvm(self, test, *sources, args=()):
        with tempfile.TemporaryDirectory() as d:
            files = [SRC / f'{s}.java' for s in sources] + [TESTS / f'{test}.java']
            if 'Readiness' in sources:   # it reads OnlineEnv and BuildConfig
                stub = Path(d) / 'BuildConfig.java'
                stub.write_text('package dev.nxnative.android;\npublic final class BuildConfig { public static final String NX_FLAVOR = "standard"; }\n', encoding='utf-8', newline='')
                files += [stub, REPO / 'android/app/src/main/java/dev/peanuts/online/OnlineEnv.java']
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *map(str, files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', d, f'dev.nxnative.android.{test}', *args], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if args: return r.stdout.splitlines()
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_driver_for_another_gpu(self):
        self.run_jvm('DriverGpuJvmTest', 'DriverGpu', '../../peanuts/ui/DriverMatch')

    def test_gamecube_controller_buttons(self):
        self.run_jvm('GcPadMapJvmTest', 'GcPadMap')

    def test_which_apk(self):
        self.run_jvm('ApkFitJvmTest', 'ApkFit', 'Readiness', '../../peanuts/ui/DriverAdvice')

    def test_retro_buttons_look(self):
        self.run_jvm('RetroPadLookJvmTest', 'RetroPadLook')

    def test_retro_picture(self):
        self.run_jvm('RetroLookJvmTest', 'RetroLook')

    def test_progress_lines_in_the_language(self):
        """The build card's and the notification's changing lines, with the real tables: no "of 1,890 files" or "step 3 of 5" left in English"""
        ui, i18n = REPO / 'android/app/src/main/java/dev/peanuts/ui', REPO / 'android/app/src/main/assets/3decker-nx/i18n'
        with tempfile.TemporaryDirectory() as d:
            files = [ui / 'ProgressWords.java', REPO / 'android/app/src/jvmtest/java/dev/peanuts/ui/ProgressWordsJvmTest.java']
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *map(str, files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.peanuts.ui.ProgressWordsJvmTest', str(i18n / 'es.tsv'), str(i18n / 'pt.tsv'), str(i18n / 'id.tsv'), str(i18n / 'ko.tsv'), str(i18n / 'th.tsv'), str(i18n / 'fr.tsv'), str(i18n / 'ar.tsv'), str(i18n / 'vi.tsv'), str(i18n / 'ru.tsv')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    HINTS = ('ReportHints', 'Feedback', 'GpuStop', 'ExitNotice', 'NewLines', 'Recommend', 'FrameCap', 'Upscalers', 'Readiness', 'SettingKeys', 'KnownDrivers')

    def test_report_answers_and_hints(self):
        self.run_jvm('ReportHintsJvmTest', *self.HINTS)

    def test_a_report_in_two_steps_reads_as_before(self):
        """A problem has no stars and no line about another emulator: every reader takes it as the earlier reports, the answers say the words they always said, and what the sheet shows is
        in every language"""
        sys.path.insert(0, str(REPO / 'tools/compat'))
        import community
        import works_for
        out = [l.split('\t') for l in self.run_jvm('ReportHintsJvmTest', *self.HINTS, args=['all']) if '\t' in l]
        said = {'CRASH': ('crash', 'when_happened: Opening the game, before any picture'), 'GRAPHICS': ('graphics', 'looks_wrong: Black screen'), 'PERFORMANCE': ('performance', 'slow_when: All the time'),
                'SOUND': ('performance', 'sounds_wrong: No sound at all'), 'BUILD': ('build', 'prepare_stopped: It stopped with a message'), 'WORKS': ('works', 'rating: 4')}
        issues, kinds = [], []
        for _, kind, title, report in (x for x in out if x[0] == 'report'):
            lines = report.split('|')
            self.assertEqual(lines[0], 'format: 1')
            self.assertIn(said[kind][1], lines)
            self.assertEqual([x for x in lines if x.startswith('rating')], ['rating: 4'] if kind == 'WORKS' else [])
            self.assertEqual('★' in title, kind == 'WORKS')
            kinds.append(kind)
            issues.append({'number': len(issues) + 1, 'title': title, 'labels': [], 'state': 'open', 'created_at': '2027-01-01T00:00:00Z', 'updated_at': '2027-01-01T00:00:00Z', 'html_url': 'x', 'user': {'login': 'x'},
                           'body': 'x\n\n```text\n' + '\n'.join(lines) + '\n```\n'})
        self.assertEqual(sorted(kinds), sorted(said))
        got = community.reports(issues)
        self.assertEqual([(r['cat'], r['rating']) for r in got], [(said[k][0], 4 if k == 'WORKS' else 0) for k in kinds])
        row, = community.table(got, {})
        self.assertEqual((row['works'], row['problems'], row['fails'], row['stars']), (1, 3, 2, '4.0'))
        self.assertTrue(works_for.reports(issues))
        words = {x[1] for x in out if x[0] == 'text'}
        self.assertGreater(len(words), 40)
        for lang in ('ar', 'vi', 'ru', 'es', 'fr', 'id', 'ko', 'pt', 'th'):
            have = {l.split('\t')[0] for l in (REPO / f'android/app/src/main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8').splitlines() if '\t' in l}
            self.assertEqual(sorted(words - have), [], lang)


class Wiring(unittest.TestCase):
    def test_a_start_without_mods_has_no_cheats(self):
        """Play without cheats (the notice after a crash) sets no_mods: the player's own cheats must stay out of that start too"""
        src = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        body = src[src.index('private void cheatsEnv('):]
        self.assertIn('ModRuntime.skipStart) return;', body[:body.index('Cheats.builds16')])
        self.assertLess(src.index('ModRuntime.skipStart = getIntent()'), src.index('cheatsEnv(id, pack, packDir, env);'))

    def test_the_mods_value_of_a_start_without_mods(self):
        """DM_COOP_MODS (the same mods on both phones of a local room): "none" for a start that skips the mods that are on, as for a phone that has none; the same mods still match; a typed cheats
        folder still counts. The app's own modLines, modsValue, ModsFingerprint and ModStore, with the mods' folder in place of a phone"""
        main = REPO / 'android/app/src/main/java/dev/peanuts'
        game = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertLess(game.index('ModRuntime.skipStart = getIntent()'), game.index('PlayMode.hold(this, id'))   # hold reads the mods
        local = (main / 'local/LocalStart.java').read_text(encoding='utf-8')
        def cut(head):
            at = local.index(head); return local[at:local.index('\n    }\n', at) + 7]
        java = {
            'android/content/Context': 'public class Context {}',
            'dev/peanuts/build/NspDirect': 'public class NspDirect { public static java.io.File gameHome(java.io.File g) { return g; } }',
            'dev/peanuts/mods/ModRuntime': 'public class ModRuntime { public static volatile boolean skipStart; public static java.util.List<ModStore.Mod> mods(java.io.File home, String id) { return ModStore.list(new java.io.File(home, "mods"), id); } }',
            'dev/peanuts/local/LocalStart': 'import android.content.Context; import dev.peanuts.mods.*; import java.io.File; import java.util.*;\npublic final class LocalStart {\n    static File at;\n    private static File hashes(Context c, String id) { return new File(at, "hashes.tsv"); }\n'
                + cut('    private static List<ModStore.Mod> contributing(') + cut('    public static List<String> modLines(') + cut('    public static String modsValue(') + '''
    static String value(File home, boolean skip, String... env) { at = home; ModRuntime.skipStart = skip; return modsValue(modLines(null, "0100000000000000", home, null), Arrays.asList(env)); }
    public static void main(String[] a) {
        File one = new File(a[0], "one"), two = new File(a[0], "two"), none = new File(a[0], "none"); String cheats = "DM_CHEATS=" + new File(a[0], "cheats");
        System.out.println(ModsFingerprint.NONE.equals(value(one, false)) + " " + value(one, false).equals(value(two, false)) + " " + value(one, true).equals(ModsFingerprint.NONE) + " "
                + value(one, true).equals(value(none, false)) + " " + value(one, true, cheats).equals(value(none, false, cheats)) + " " + value(one, true, cheats).equals(ModsFingerprint.NONE));
    }
}
'''}
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); files = [main / 'mods/ModStore.java', main / 'local/ModsFingerprint.java', main / 'local/ArmedStart.java', main / 'local/RoomCode.java']
            for name, body in java.items():
                f = d / 'src' / f'{name}.java'; f.parent.mkdir(parents=True, exist_ok=True); files.append(f)
                f.write_text(f'package {name.rpartition("/")[0].replace("/", ".")};\n{body}\n', encoding='utf-8', newline='')
            for phone in ('one', 'two'):
                mod = d / phone / 'mods' / 'Any'; (mod / 'romfs').mkdir(parents=True); (mod / 'romfs/a.bin').write_bytes(b'alpha')
                (mod / 'mod.json').write_text('{"name": "Any", "version": "1", "enabled": true, "order": 0, "kind": "files"}', encoding='utf-8')
            (d / 'none').mkdir(); (d / 'cheats').mkdir()
            (d / 'cheats/0123456789ABCDEF.txt').write_text('[Coins]\n04000000 00002000 0000270F\n', encoding='utf-8'); (d / 'cheats/0123456789ABCDEF.enabled').write_text('Coins\n', encoding='utf-8')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'out'), *map(str, files)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(d / 'out'), 'dev.peanuts.local.LocalStart', str(d)], capture_output=True, text=True)
            # the mod counts; two phones with it match; a start without mods says none, as a phone without any; its typed cheats folder still counts
            self.assertEqual((r.stdout.strip(), r.stderr), ('false true true true true false', ''))

    def test_notifications_are_in_the_language(self):
        """No layout pass translates a notification: a text given to its builder or channel goes through Lang"""
        import re
        raw = re.compile(r'(?:setContentTitle|setContentText|setSubText|bigText|setDescription)\((?:\w+ \? )?"|new (?:android\.app\.)?NotificationChannel\(\w+, "')
        found = []
        for f in (REPO / 'android/app/src').rglob('*.java'):
            for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
                if 'jvmtest' not in f.parts and raw.search(line) and not ('PackService.java' == f.name and 'setContentTitle("' in line):   # PackService.note turns noteEn's
                    found.append(f'{f.name}:{n}')
        found = [x for x in found if not x.startswith('PackService.java')]
        self.assertEqual(found, [])

    def test_the_report_is_what_the_sheet_shows(self):
        src = (SRC / 'FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertEqual(src.count('Feedback.url(k, title.get(), report.get())'), 2)
        self.assertIn('return ReportHints.with(', src)


if __name__ == '__main__':
    unittest.main()
