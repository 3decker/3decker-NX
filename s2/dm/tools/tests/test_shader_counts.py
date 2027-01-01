"""How many shaders Prepare refused, for a player's report (ShaderCounts.java): read on the JVM from the lines the shader build prints, which are checked here to be still
the ones vk_android_build.py and prepare_partial.py print, and put where a report takes them from: the end of the step's log and the start of the game's. No game data."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src'
JAVA = 'java/dev/nxnative/android'


class Counts(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='shadercounts_') as t:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(APP / 'main' / JAVA / 'ShaderCounts.java'), str(APP / 'jvmtest' / JAVA / 'ShaderCountsJvmTest.java')], check=True)
            r = subprocess.run(['java', '-cp', t, 'dev.nxnative.android.ShaderCountsJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_the_build_prints_these_lines(self):
        build = (REPO / 'dm/gfx/tools/vk_android_build.py').read_text(encoding='utf-8')
        for part in ("""print(f'shaders {len(results)}: ok {st["ok"]}, ' +""", "print('  by stage: ' + ', '.join(f'{s} {n}/{m}'", "print(f'  [{lvl}] {n:5d}  {e}')",
                     "print(f'  {len(ks):5d}  {g} (", "print(f'kept from older libraries: {len(REUSED)} shaders (", "[RED] {len(_bad)} of {len(results)} shaders did not build: "):
            self.assertIn(part, build)
        self.assertIn('[RED] {len(bad)} of {len(results)} shaders did not build: ', (REPO / 'dm/gfx/tools/prepare_partial.py').read_text(encoding='utf-8'))
        source = (REPO / 'dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Translation/Optimizations/BindlessElimination.cs').read_text(encoding='utf-8')
        self.assertIn('statically resolved image handle', source)
        self.assertIn('Failed to find handle source for bindless access of type \\"', source)

    def test_both_logs_get_it(self):
        service = (APP / 'ondevice' / JAVA / 'PackService.java').read_text(encoding='utf-8')
        after = service[service.index('Log.i(TAG, s + ": exit " + code);'):]
        self.assertLess(after.index('shaderCounts(j, pack, tail.counts'), after.index('if (code != 0) {'))   # a stopped step's too
        game = (APP / 'main' / JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertTrue(re.search(r'ShaderCounts\.read\(packDir\);.*\n.*Native\.note\("\[nxlaunch\] " \+ counts\)', game))


if __name__ == '__main__':
    unittest.main()
