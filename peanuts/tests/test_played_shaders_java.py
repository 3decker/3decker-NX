"""dev.peanuts.build.PlayedShaders (the shaders a Switch 1 game lacks, saved while it runs): its rules on the JVM, and that the app's parts use them: nothing of them goes into a report, a backup or a
pack, they go with the game, and the texts are in every language. Skipped without a JDK"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402

APP = REPO / 'android/app/src'
MAIN = APP / 'main/java/dev'


def read(p): return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_rules(self):
        with tempfile.TemporaryDirectory() as d:
            src = [MAIN / 'peanuts/build/PlayedShaders.java', MAIN / 'peanuts/build/RuntimeShaderMap.java', MAIN / 'nxnative/android/PackedTable.java', APP / 'jvmtest/java/dev/peanuts/build/PlayedShadersJvmTest.java']
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', d] + [str(s) for s in src], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', d, 'dev.peanuts.build.PlayedShadersJvmTest'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(r.stdout.strip(), 'ok')


class Wiring(unittest.TestCase):
    def test_start_and_packer(self):
        self.assertIn('PlayedShaders.env(getNoBackupFilesDir(), getExternalFilesDir(null), id, BuildConfig.NX_DMSH_VK_CHAIN, Prefs.playedShaders(this, id))', read(MAIN / 'nxnative/android/GameActivity.java'))
        self.assertRegex(read(APP / 'ondevice/java/dev/nxnative/android/PackService.java'), r'if \(played != null\) code = engine\.run\(dev\.peanuts\.build\.PlayedShaders\.TOOL, new String\[\] \{played, lib == null')
        rules = read(MAIN / 'peanuts/build/PlayedShaders.java')
        self.assertTrue((REPO / re.search(r'TOOL = "([^"]+)"', rules)[1]).is_file())
        self.assertIn('32ull << 20', read(REPO / 'dm/gfx/nvn/nvn_shsave.h')); self.assertIn('GAME_BYTES = 32L << 20', rules)

    def test_they_stay_on_the_phone_and_go_with_the_game(self):
        self.assertIn('new File(r.noBackup, "played")', read(MAIN / 'nxnative/android/StorageScan.java'))
        for p in list(MAIN.rglob('*.java')):   # no report, backup or pack names their folder
            if p.name in ('PlayedShaders.java', 'PlayedShadersUi.java', 'StorageScan.java', 'GameFiles.java'): continue
            self.assertNotRegex(read(p), r'PlayedShaders\.(home|saved|lib|DIR)|"played/"', p.name)
        new = read(MAIN / 'nxnative/android/NewLines.java')
        for t in ('graphics added after playing', 'was saved on this phone', 'no more shaders of this game are saved', 'shaders of this game are not saved'): self.assertIn(t, new)   # Feedback keeps these lines back

    def test_texts(self):
        ui = read(MAIN / 'peanuts/build/PlayedShadersUi.java')
        texts = set(re.findall(r'Lang\.(?:any|format)\(a, "([^"]+)"', ui)) | {'Adding graphics', 'The game stays as it is if this is stopped.', 'Stop', 'Add', 'Not now', "Don't ask again", 'Missing graphics'}
        for l in ('es', 'pt', 'fr', 'ar', 'vi', 'ru', 'id', 'ko', 'th'):
            rows = {x.split('\t')[0]: x.split('\t')[1] for x in read(APP / f'main/assets/3decker-nx/i18n/{l}.tsv').splitlines() if '\t' in x}
            for t in texts: self.assertEqual(rows.get(t, '').count('{}'), t.count('{}') if t in rows else -1, (l, t))


if __name__ == '__main__': unittest.main()
