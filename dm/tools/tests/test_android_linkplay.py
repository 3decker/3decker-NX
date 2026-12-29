"""Link Play's saved choice to environment mapping, using the same plain JVM seam as other launcher settings tests."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/LinkPlayJvmTest.java'

S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'


def flag(src, name):
    return re.search(rf'static final boolean {name} = (true|false);', (src / 'LinkPlayConfig.java').read_text(encoding='utf-8')).group(1) == 'true'


class Offered(unittest.TestCase):
    """The launcher offers only what the host it is built with can do."""
    def test_internet_choice(self):
        built = 'COOP_INTERNET_PLAY' in ''.join((REPO / f).read_text(encoding='utf-8') for f in ('android/host/CMakeLists.txt', 'android/app/build.gradle'))
        self.assertIn('#ifndef COOP_INTERNET_PLAY', (REPO / 'dm/peanuts/coop/coop_ldn.c').read_text(encoding='utf-8'))
        self.assertEqual(flag(SRC, 'INTERNET'), built)
        java = (SRC / 'LinkPlay.java').read_text(encoding='utf-8')
        for hidden in ('box.group(inet);', 'box.note("Use the same Internet setting', 'box.group(code);', 'e.putString(k("room", id)'):
            self.assertEqual(java.count(hidden), 1)
            self.assertIn('if (LinkPlayConfig.INTERNET) ' + hidden, java)
        self.assertIn('return LinkPlayConfig.INTERNET && p(c).getBoolean(k("internet", id)', java)   # a saved choice of an older version counts as off

    def test_switch2_row(self):
        module = (REPO / 's2/dm/third_party/pokopia-coop/coop.h').is_file()
        self.assertEqual(flag(S2, 'MODULE'), module)
        java = (S2 / 'LinkPlay.java').read_text(encoding='utf-8')
        self.assertIn('static boolean has(String titleId) { if (!LinkPlayConfig.MODULE) return false;', java)
        self.assertIn('if (LinkPlay.has(id))', (S2 / 'GameSettings.java').read_text(encoding='utf-8'))
        self.assertIn('if (!has(id)) return Collections.emptyList();', java)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class LinkPlay(unittest.TestCase):
    def test_join_configuration(self):
        with tempfile.TemporaryDirectory(prefix='linkplay_') as tmp:
            stub = Path(tmp) / 'BuildConfig.java'
            stub.write_text('package dev.nxnative.android; public final class BuildConfig { public static final String NX_PROFILES = ""; }', encoding='utf-8', newline='')
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', tmp, str(SRC / 'LinkPlayConfig.java'),
                            str(SRC / 'Profile.java'), str(TEST), str(stub)], check=True)
            result = javarun.run(['java', '-cp', tmp, 'dev.nxnative.android.LinkPlayJvmTest'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('configuration checks passed', result.stdout)


if __name__ == '__main__':
    unittest.main()
