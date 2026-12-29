"""Automatic save backups (AutoBackup): the newest five of each user's save stay, and an update's save backup takes in every console's folder. Also what a
save's backup or restore does when its screen is rebuilt meanwhile (SaveUi.closed)."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
J = SRC / 'main/java/dev/nxnative/android'


def read(name):
    return (J / name).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Prune(unittest.TestCase):
    def test_each_user_keeps_five(self):
        with tempfile.TemporaryDirectory(prefix='autobackup_') as t:
            out, data = Path(t, 'c'), Path(t, 'd')
            out.mkdir(), data.mkdir()
            javarun.run(['javac', '-d', str(out), str(J / 'SaveStore.java'), str(J / 'CopyTree.java'),
                         str(SRC / 'jvmtest/java/dev/nxnative/android/AutoBackupPruneJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.AutoBackupPruneJvmTest', str(data)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Source(unittest.TestCase):
    def test_prune_uses_it(self):
        self.assertIn('SaveStore.beyond(dir, SUFFIX, KEEP)', read('AutoBackup.java'))

    def test_update_backup_has_the_retro_consoles(self):
        self.assertIn('new File[] {Gba.dir(c), Nds.dir(c), N64.dir(c), Nes.dir(c), Snes.dir(c), Sega.dir(c), Ps1.dir(c), Dc.dir(c)}', read('UpdateSavesUi.java'))

        for folder in ('saves', 'states', 'resume'):   # resume: the automatic states (RetroState.auto)
            self.assertIn(f'new File(d, "{folder}")', read('UpdateSavesUi.java'))
        self.assertIn('new File(dir, "resume")', read('RetroState.java'))

    def test_a_rebuilt_screen_shows_no_sheet(self):
        """MainActivity is rebuilt when a phone is folded: dismissing the old one's dialog throws, and so does a new sheet on it"""
        self.assertNotRegex(read('SaveUi.java').split('static boolean closed(')[0], r'\bw\.dismiss\(\)')
        for f in ('SaveBulk.java', 'StorageUi.java', 'UpdateSavesUi.java'):
            for m in re.finditer(r'runOnUiThread\(\(\) -> \{(.{0,400})', read(f), re.S):
                self.assertTrue('closed(a, ' in m[1] or 'isDestroyed()' in m[1], (f, m[1][:120]))


if __name__ == '__main__':
    unittest.main()
