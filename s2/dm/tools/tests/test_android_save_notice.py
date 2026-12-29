"""3DECKER-NX: a save a Switch 2 game could not write is told to the player once a run, as in Switch 1: the host's front_save_failed (front_android.c, compiled here
as it is), the launcher's shim (nxlaunch.c), GameActivity.saveFailed and SaveNotice's text (on the JVM)."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java/dev/nxnative/android'
RUN = '''package dev.nxnative.android;
public final class NoticeRun {
    public static void main(String[] a) { for (String e : a) System.out.println(SaveNotice.text(Integer.parseInt(e))); }
}
'''


class SaveNotice(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_the_host_tells_the_launcher_once(self):
        s = (REPO / 'dm/host/plat/front_android.c').read_text(encoding='utf-8')
        code = s[s.index('static nxhost_save_failed_fn'):s.index("// The game's error messages (front.h)")]
        with tempfile.TemporaryDirectory() as t:
            src, exe = Path(t) / 'n.c', Path(t) / 'n.exe'
            src.write_text('''#include <stdatomic.h>
#include <stdlib.h>
#define LOG(...) ((void)0)
typedef void (*nxhost_save_failed_fn)(void *ctx, int err);
''' + code + '''
static int n, last;
static void told(void *ctx, int err) { *(int *)ctx += 1; last = err; }
int main(void) {
    nxhost_save_failed_callback(told, &n);
    front_save_failed(28); front_save_failed(30);
    return n == 1 && last == 28 ? 0 : 1;
}
''', encoding='utf-8', newline='')
            c = subprocess.run(['cc', '-Wall', '-Werror', str(src), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            self.assertEqual(subprocess.run([str(exe)], timeout=30).returncode, 0)

    def test_wiring(self):
        shim = (REPO / 'android/app/src/main/cpp/nxlaunch.c').read_text(encoding='utf-8')
        self.assertIn('#pragma weak nxhost_save_failed_callback', shim)
        self.assertIn('    save_failed_setup(env);\n', shim)
        self.assertIn('FindClass(env, "dev/nxnative/android/s2/GameActivity")', shim)   # the module's package (android/s2lib/import_s2.py)
        self.assertIn('"saveFailed", "(I)V"', shim)
        self.assertIn('static void saveFailed(int err)', (JAVA / 'GameActivity.java').read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_text(self):
        with tempfile.TemporaryDirectory(prefix='s2_savenotice_') as t:
            t = Path(t); (t / 'NoticeRun.java').write_text(RUN, encoding='utf-8', newline='')
            c = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(t / 'c'), str(t / 'NoticeRun.java'), str(JAVA / 'SaveNotice.java'), str(JAVA / 'Words.java')],
                               capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', str(t / 'c'), 'dev.nxnative.android.NoticeRun', '28', '13', '30', '5'], capture_output=True, text=True, timeout=60)
            full, denied, ro, other = r.stdout.splitlines()
            self.assertIn('storage is full', full); self.assertIn('not allowed', denied); self.assertIn('read-only', ro); self.assertIn('errno 5', other)
            for x in (full, denied, ro, other): self.assertTrue(x.startswith('Could not save') and x.endswith('last save is kept.'), x)


if __name__ == '__main__':
    unittest.main()
