"""3DECKER-NX: Prepare does not go on with an unfinished job another app left beside the game files (OtherApp.java): its pack is in that app's Android/data folder,
where pack_android.py's out.mkdir stops at every try (reports #1127, #3255, #3403). It starts a job of its own, from the picked game and from Retry or Resume
of such a job. OtherAppJvmTest on the JVM, skipped without a JDK; the wiring is read from the source."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/ondevice/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/OtherAppJvmTest.java'


class Wiring(unittest.TestCase):
    src = (SRC / 'Ondevice.java').read_text(encoding='utf-8')

    def body(self, start, end):
        i = self.src.index(start)
        return self.src[i:self.src.index(end, i)]

    def test_a_picked_game_takes_only_a_job_of_this_app(self):
        picked = self.body('void picked(File dump, boolean start, File packOverride, boolean again, boolean card, boolean anyBuild, int program) {', 'void checked(')
        self.assertIn('f.existing = ownJob(jf);', picked)
        self.assertIn('f.existing = ownJob(Job.fileOf(f.r.work));', picked)
        self.assertEqual(picked.count('f.existing = '), 2, 'no other way to a job beside the dump')
        self.assertLess(picked.index('f.existing = ownJob(jf);'), picked.index('.tryAnyway()'), "another app's Try anyway was that app's player's choice")
        own = self.body('private File ownJob(File jobFile) {', 'void checked(')
        self.assertIn('if (!OtherApp.foreign(old.pack().getPath(), a.getPackageName())) return jobFile;', own)
        self.assertNotIn('delete', own)

    def test_retry_of_such_a_job_checks_the_dump_again(self):
        start = self.body('void startService(Job j, boolean automatic) {', 'a.startForegroundService(start);')
        guard = start[start.index('OtherApp.foreign(j.pack().getPath(), a.getPackageName())'):]
        self.assertIn('if (!automatic) picked(j.dump(), false, null, false, false, false, j.program());\n                return;', guard)
        self.assertLess(guard.index('return;'), guard.index('new Intent('))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-d', d, str(SRC / 'OtherApp.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.nxnative.android.OtherAppJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('ok', r.stdout)


if __name__ == '__main__':
    unittest.main()
