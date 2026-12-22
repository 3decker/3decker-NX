"""3DECKER: the game page's "Report this game" (ReportForm.java, ReportIssue.java) on the JVM: the phone's details to the issue forms' options and the link, by
android/app/src/jvmtest's ReportFormJvmTest; and every option ReportForm can put in a dropdown is one of the forms' own, word for word (GitHub fills a dropdown
only with one of its options), in the forms it opens (.github/ISSUE_TEMPLATE/8_works_report.yml and 1_game_problem.yml)."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = pathlib.Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/ReportFormJvmTest.java'
FORMS = [REPO / '.github/ISSUE_TEMPLATE' / n for n in ('8_works_report.yml', '1_game_problem.yml')]


def form_options(path):
    """Every dropdown option of a form, as issue_forms.py writes them (`        - "<option>"`)"""
    out = set()
    for line in path.read_text(encoding='utf-8').splitlines():
        s = line.strip()
        if s.startswith('- "') and s.endswith('"') and not s.startswith('- label:'):
            out.add(s[3:-1].replace('\\"', '"'))
    return out


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ReportFormJvm(unittest.TestCase):
    def run_java(self, *args):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(t), str(SRC / 'ReportForm.java'), str(TEST)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-cp', str(t), 'dev.nxnative.android.ReportFormJvmTest', *args],
                               capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return r.stdout

    def test_mapping_and_link(self):
        self.assertIn('ReportForm: OK', self.run_java())

    def test_options_are_the_forms(self):
        printed = [l for l in self.run_java('options').splitlines() if l]
        self.assertTrue(printed)
        for form in FORMS:
            have = form_options(form)
            missing = sorted(set(printed) - have)
            self.assertEqual(missing, [], f'{form.name} lacks these options ReportForm sends')


if __name__ == '__main__':
    unittest.main()
