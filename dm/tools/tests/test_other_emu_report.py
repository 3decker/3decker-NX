"""Report from another emulator (OtherEmu, OtherEmuReport, the Worker's /other in tools/reports/worker): a game run in another app with its own logs and
pictures. The pure-Java part runs on the JVM (skipped without a JDK); the wiring, the picker, the pictures' size, the texts' rows and the Worker's route are
read from the source."""
import shutil
import subprocess
import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
J = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/OtherEmuJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
WORKER = REPO / 'tools/reports/worker'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='otheremu_'))
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp), str(J / 'Feedback.java'), str(J / 'OtherEmu.java'), str(TEST)], check=True)
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(cls.tmp), 'dev.nxnative.android.OtherEmuJvmTest'],
                        capture_output=True, encoding='utf-8')
        assert r.returncode == 0, r.stderr
        cls.out = dict(l.split('\t', 1) for l in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_report_lines(self):
        self.assertEqual(self.out['report'], 'format: 1|category: other_emu|result: no_start|game: Mario Kart World|emulator: Cherry Native|driver: <path>')

    def test_title(self):
        self.assertEqual(self.out['title'], '[Other emulator] Mario Kart World · Cherry Native 1.2.0 · Adreno 750')

    def test_body(self):
        self.assertEqual(self.out['body'], '{"kind":"other_emu","title":"[Other emulator] x","report":"format: 1","what":"mira <path>","log":"l\\"1","images":["/9j/AA==","/9j/BB=="]}')

    def test_docx_words(self):
        self.assertEqual(self.out['docx'], '[GPU] Mali-G720 & driver|open /storage/emulated/0/Games/MKW.xci~fail <3>|café|end')

    def test_big_log_start_and_end(self):
        self.assertEqual(self.out['headtail'], 'true true true true')
        self.assertEqual(self.out['small'], 'hi')   # a UTF-8 BOM dropped

    def test_logs_cleaned_within_budget(self):
        self.assertEqual(self.out['logs'], ' '.join(['true'] * 9))

    def test_kinds(self):
        self.assertEqual(self.out['kind'], 'image docx text image log txt text')
        self.assertEqual(self.out['looks'], 'true false')


class Source(unittest.TestCase):
    ui = (J / 'OtherEmuReport.java').read_text(encoding='utf-8')
    main = (J / 'MainActivity.java').read_text(encoding='utf-8')

    def test_the_form_comes_back_after_a_fold(self):
        self.assertIn('OtherEmuReport.resume(this);', self.main[self.main.index('protected void onResume()'):][:1500])
        self.assertIn('if (f.a.isChangingConfigurations()) show(a, null, f);', self.ui)
        self.assertIn('if (f.a != a) { form = null; show(a, null, f); f = form; }', self.ui)   # the picker's result, before the resume
        self.assertIn('if (f == null || f.id != id) return;', self.ui)

    def test_help_row_and_picker_result(self):
        self.assertIn('"Report from another emulator", v -> OtherEmuReport.open(this, null)', self.main)
        a = self.main.index('if (OtherEmuReport.activityResult(this, request, result, data)) return;')
        self.assertLess(a, self.main.index('if (result != RESULT_OK || data == null || data.getData() == null) return;'))   # several files come as ClipData

    def test_game_finder_button(self):
        g = (J / 'GameFinder.java').read_text(encoding='utf-8')
        self.assertIn('OtherEmuReport.open((MainActivity) a, find.getText().toString())', g)

    def test_picker_and_pictures(self):
        self.assertIn('Intent.EXTRA_ALLOW_MULTIPLE, true', self.ui)
        self.assertIn('"text/*", "image/*", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"', self.ui)
        self.assertIn('bmp.compress(Bitmap.CompressFormat.JPEG, q, o);', self.ui)   # a new JPEG: no EXIF
        self.assertIn('for (int q : new int[] {80, 65, 50})', self.ui)
        o = (J / 'OtherEmu.java').read_text(encoding='utf-8')
        self.assertIn('static final int IMAGE_SIDE = 1280, IMAGE_MAX_BYTES = 700 * 1024;', o)
        self.assertIn('static final int MAX_IMAGES = 3, MAX_LOGS = 5;', o)
        self.assertIn('static final int LOG_TOTAL = 512 * 1024;', o)

    def test_route(self):
        self.assertIn('Feedback.SEND_URL.replaceAll("/report$", "/other")', self.ui)
        w = (WORKER / 'otheremu.js').read_text(encoding='utf-8')
        self.assertIn('export async function otherReport(req, env, repo, h)', w)
        self.assertIn('labels: ["otro-emulador"]', w)
        self.assertIn('export const BRANCH = "adjuntos";', w)
        self.assertIn('export const IMAGE_MAX = 700 * 1024;', w)
        p = (WORKER / 'worker.js.patch').read_text(encoding='utf-8')
        self.assertIn('+    if (url.pathname === "/other" && req.method === "POST") return otherReport(req, env, REPO, { json, overLimit, plain, quiet, reportKey });', p)

    def test_rows(self):
        for l in ('es', 'pt'):
            rows = {r.split('\t')[0] for r in (I18N / f'{l}.tsv').read_text(encoding='utf-8').split('\n')}
            for w in ('Report from another emulator', 'Which emulator?', 'Attach files', 'How did it go?', "Won't start", 'Graphics problem',
                      'Logs: {} KB of text, without folders, file names or keys', 'Report #{} was sent to the developer.', 'Review', 'Edit'):
                self.assertIn(w, rows, (l, w))


if __name__ == '__main__':
    unittest.main()
