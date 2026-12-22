"""A game's offline web page in the launcher (PEANUTS; WebApplet.java and WebNx.java with android/app/src/jvmtest's WebNxJvmTest; the host's
dm/host/hle_web_session.c): the page's own files served from a made-up origin, http://localhost/ ending it, the window.nx stand-in put before the page's scripts,
and the hooks that carry it from the host to the screen and back. The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src'
PKG = JAVA / 'main/java/dev/nxnative/android'
TEST = JAVA / 'jvmtest/java/dev/nxnative/android/WebNxJvmTest.java'


class Sources(unittest.TestCase):
    def test_game_screen_hooks(self):
        s = (PKG / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('WebApplet.screen(this);', s)
        self.assertIn('WebApplet.gone(this);', s)
        self.assertIn('WebApplet.key(e)', s)
        self.assertIn('WebApplet.motion(e)', s)
        self.assertIn('WebApplet.back()', s)

    def test_touch_controls_and_picture(self):
        t = (PKG / 'TouchControls.java').read_text(encoding='utf-8')
        self.assertIn('WebApplet.touchPad(b, sticks[0], sticks[1]);', t, 'the on-screen controls drive a page that shows')
        self.assertIn('WebApplet.refit();', t, 'the page follows the picture')
        self.assertIn('boolean controlAt(float x, float y)', t)
        self.assertIn('float[] picture()', t)
        self.assertIn('TouchControls touchControls() { return controls; }', (PKG / 'GameActivity.java').read_text(encoding='utf-8'))
        w = (PKG / 'WebApplet.java').read_text(encoding='utf-8')
        self.assertIn('tc.controlAt(', w, 'a touch on a control is not the page\'s')
        self.assertIn('WebNx.fit(', w)
        self.assertIn('float[] picture()', (PKG / 'GameActivity.java').read_text(encoding='utf-8'), 'a guest game\'s own view is the picture')
        self.assertIn('WebNx.underRoot(', w, 'css/\'s ../../img/ is the page folder\'s img/')
        self.assertIn('WebNx.FONT_PATH', w)
        self.assertNotIn('MATCH_PARENT', w, 'the page sits on the picture, not the whole screen')

    def test_presents_paced_while_a_page_shows(self):
        f = (REPO / 'dm/host/hle_fpslock.c').read_text(encoding='utf-8')
        self.assertIn('int hle_web_page_shows(void) __attribute__((weak));', f)
        self.assertIn('if (web && (!lim || lim > WEB_PAGE_FPS)) lim = WEB_PAGE_FPS;', f)
        w = (REPO / 'dm/host/hle_web_session.c').read_text(encoding='utf-8')
        self.assertIn('int hle_web_page_shows(void) {', w)
        self.assertEqual(w.count('atomic_store(&g_web_shows, 0)'), 3, 'cleared when the page ends, fails or closes')
        self.assertEqual(w.count('atomic_store(&g_web_shows, 1)'), 1, 'set when it shows')

    def test_natives_match_the_shim(self):
        n = (PKG / 'Native.java').read_text(encoding='utf-8')
        self.assertIn('static native byte[] webRead(String rel);', n)
        self.assertIn('static native void webEvent(int kind, int reason, byte[] data);', n)
        c = (REPO / 'android/app/src/main/cpp/nxlaunch.c').read_text(encoding='utf-8')
        self.assertIn('Java_dev_nxnative_android_Native_webRead(JNIEnv *env, jclass cls, jstring rel)', c)
        self.assertIn('Java_dev_nxnative_android_Native_webEvent(JNIEnv *env, jclass cls, jint kind, jint reason, jbyteArray data)', c)
        self.assertIn('"dev/nxnative/android/WebApplet"', c)
        self.assertIn('"op", "(I[B[B)I"', c)
        self.assertIn('static int op(int op, byte[] a, byte[] b)', (PKG / 'WebApplet.java').read_text(encoding='utf-8'))
        self.assertIn('web_setup(env);', c)

    def test_ops_match_the_host(self):
        h = (REPO / 'dm/host/front.h').read_text(encoding='utf-8')
        ops = dict(re.findall(r'FRONT_WEB_(\w+) = (\d+)', h))
        self.assertEqual(ops, {'LOAD': '0', 'APPEAR': '1', 'SEND': '2', 'EXIT': '3', 'CLOSE': '4'})
        j = (PKG / 'WebApplet.java').read_text(encoding='utf-8')
        self.assertIn('static final int LOAD = 0, APPEAR = 1, SEND = 2, EXIT = 3, CLOSE = 4;', j)

    def test_host_exports(self):
        m = (REPO / 'android/host/libnxhost.map').read_text(encoding='utf-8')
        self.assertIn('nxhost_*;', m, 'nxhost_web_read and nxhost_web_event are exported by the host library')
        w = (REPO / 'dm/host/hle_web_session.c').read_text(encoding='utf-8')
        self.assertIn('uint8_t *nxhost_web_read(const char *rel, size_t *len)', w)
        self.assertIn('void nxhost_web_event(int kind, int reason, const char *data)', w)
        self.assertIn('__attribute__((weak)) int front_web(', w, 'hosts without a launcher page keep the old answer')

    def test_credit(self):
        self.assertIn('yuzu Emulator Project, GPL-2.0-or-later', (PKG / 'WebNx.java').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_webnx(self):
        tmp = Path(tempfile.mkdtemp(prefix='webnx_'))
        try:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(tmp), str(PKG / 'WebNx.java'), str(TEST)], check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', str(tmp), 'dev.nxnative.android.WebNxJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.strip().splitlines()[-1].startswith('ok '), r.stdout)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
