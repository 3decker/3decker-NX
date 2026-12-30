"""3DECKER-NX: Import pack… for a game whose first Prepare stopped. Add game starts Prepare at once and the game has a page only when it ends, so a pack exported on
another phone could not be imported before a whole Prepare. ImportOverJobJvmTest on the JVM (with PackZip's own swap), skipped without a JDK; the wiring is read
from the source."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS
from test_android_packzip import SRC as MAIN, STUB, WORDS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/ondevice/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/ImportOverJobJvmTest.java'


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


class Wiring(unittest.TestCase):
    card = (SRC / 'Ondevice.java').read_text(encoding='utf-8')
    ui = (MAIN / 'PackUi.java').read_text(encoding='utf-8')

    def test_the_card_of_a_stopped_job_offers_it(self):
        self.assertIn('importPack.setVisibility(notIncluded == null && canImport(job) ? View.VISIBLE : View.GONE);', self.card)
        can = between(self.card, 'boolean canImport(Job j) {', '\n        }\n')
        self.assertIn('if (alive() || j.program() > 0 || !stopped(a, j) || playsOld(j)) return false;', can)
        self.assertIn('SaveStore.same(j.pack(), AppStorage.pack(a, j.dump(), j.titleId()))', can, "never for a job that writes elsewhere (another app's folder)")
        stopped = between(self.card, 'static boolean stopped(Context c, Job j) {', '\n    }\n')
        for s in ('PackService.active(c)', 'PackService.queued(c)', 'j.gpuPhase()'):
            self.assertIn(s, stopped)

    def test_the_import_is_the_usual_one(self):
        """The same checks as from the Storage tab; the job is looked at before the copy and again at the swap, and a job that runs refuses it"""
        run = between(self.ui, 'private static void importRun(', '\n    interface Work')
        steps = [run.index(s) for s in ('if (!Ondevice.stopped(a, j))', 'PackZip.stage(', 'PackCheck.blocking(', 'SaveUi.gameRunning(a, g)) throw', 'ImportOverJob.swap(',
                                        'Game.put(a, g)', 'Job.forget(a, jf)', 'Ondevice.forgetCleared(a)')]
        self.assertEqual(steps, sorted(steps))
        self.assertIn('return now.updated() == seen && Ondevice.stopped(a, now);', run)
        self.assertEqual(len(re.findall(r'PackZip\.swapIn\(', run)), 1)

    def test_the_launcher_waits_and_recovers(self):
        load = between(self.card, 'void load() {', '\n        }\n')
        self.assertLess(load.index('if (ImportOverJob.working()) return;'), load.index('recoverImport(f)'))
        self.assertLess(load.index('recoverImport(f)'), load.index('f == null || !f.isFile()'))
        rec = between(self.card, 'private boolean recoverImport(File f) {', '\n        }\n')
        steps = [rec.index(s) for s in ('ImportOverJob.recover(f, ', 'ImportOverJob.in(', 'PackCheck.blocking(', 'Game.put(a, ', 'ImportOverJob.finish(', 'Job.forget(a, f)')]
        self.assertEqual(steps, sorted(steps))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'BuildConfig.java').write_text(STUB, encoding='utf-8', newline='')
            r = javarun.run(['javac', '-d', str(d / 'c'), '-sourcepath', str(MAIN.parents[2]), str(WORDS), str(MAIN / 'PackZip.java'), str(SRC / 'ImportOverJob.java'), str(TEST),
                             str(d / 'BuildConfig.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (d / 'run').mkdir()
            r = javarun.run(['java', '-cp', str(d / 'c'), 'dev.nxnative.android.ImportOverJobJvmTest', str(d / 'run')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


if __name__ == '__main__':
    unittest.main()
