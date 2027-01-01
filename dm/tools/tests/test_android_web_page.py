"""A game's offline web page in the launcher (PEANUTS; WebApplet.java and WebNx.java with android/app/src/jvmtest's WebNxJvmTest; the host's
dm/host/hle_web_session.c): the page's own files served from a made-up origin, http://localhost/ ending it, the window.nx stand-in put before the page's scripts,
and the hooks that carry it from the host to the screen and back. The JVM part is skipped without a JDK."""
import os
import platform
import re
import shutil
import subprocess
import sys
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
        self.assertEqual(w.count('atomic_store(&g_web_shows, 1)'), 2, 'set when it shows: a session, a page the game waits for')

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
        self.assertEqual(ops, {'LOAD': '0', 'APPEAR': '1', 'SEND': '2', 'EXIT': '3', 'CLOSE': '4', 'PAGE': '5'})
        j = (PKG / 'WebApplet.java').read_text(encoding='utf-8')
        self.assertIn('static final int LOAD = 0, APPEAR = 1, SEND = 2, EXIT = 3, CLOSE = 4, PAGE = 5;', j)

    def test_host_exports(self):
        m = (REPO / 'android/host/libnxhost.map').read_text(encoding='utf-8')
        self.assertIn('nxhost_*;', m, 'nxhost_web_read and nxhost_web_event are exported by the host library')
        w = (REPO / 'dm/host/hle_web_session.c').read_text(encoding='utf-8')
        self.assertIn('uint8_t *nxhost_web_read(const char *rel, size_t *len)', w)
        self.assertIn('void nxhost_web_event(int kind, int reason, const char *data)', w)
        self.assertIn('__attribute__((weak)) int front_web(', w, 'hosts without a launcher page keep the old answer')

    def test_page_the_game_waits_for(self):
        o = (REPO / 'dm/host/hle_offline.c').read_text(encoding='utf-8')
        body = o[o.index('h_web_Offline, void *rv'):]; body = body[:body.index('\n}')]
        self.assertIn('if (DM_GAME_OFFLINE_PAGES && rv && arg && hle_web_show_page && hle_web_show_page(rv, arg)) return RES_OK;', body)
        self.assertLess(body.index('DM_GAME_OFFLINE_PAGES'), body.index('*(uint32_t *)rv = 4;'), 'every other game: accepted at once, as before')
        j = (PKG / 'WebApplet.java').read_text(encoding='utf-8')
        self.assertIn('WebNx.inject(b, p.plain, p.footer)', j)
        self.assertIn('"Content-Security-Policy", WebNx.POLICY', j)
        on = {p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'^offline_pages\ton', p.read_text(encoding='utf-8'), re.M)}
        self.assertEqual(on, {'0100E5600D446000', '01007F600B134000'}, 'only the games that read their answer from the page')

    def test_credit(self):
        self.assertIn('yuzu Emulator Project, GPL-2.0-or-later', (PKG / 'WebNx.java').read_text(encoding='utf-8'))


# A page for the browser: what each kind of page does with the presses. __nxHost is the launcher's bridge; the last line of #out is the result
PAGE_TEST = r'''<script>
var did = []; window.__nxHost = {log: function () {}, back: function () { did.push('back'); }, closed: function () { did.push('closed'); }, endApplet: function () {}, sendMessage: function () {}};
function say() { document.documentElement.setAttribute('data-did', did.join(' ')); }
function tap(k) { window.__nxPad(k, true); window.__nxPad(k, false); }
</script>@BODY@'''
TWO_GAMES = ('<a href="#1" id="a" onclick="did.push(\'a\')">a</a><a href="#2" id="b" onclick="did.push(\'b\')">b</a><script>var was = false;'
             ' (function f() { var a = navigator.getGamepads()[0].buttons[1].pressed; if (a && !was) { did.push("pad"); %s } was = a; setTimeout(f, 16); })();</script>')
PAGES = {
    # links only (Ni no Kuni): the focus moves over them and A presses; B, with no job of the page's, is not taken (WebApplet ends the page)
    'links': ('<a href="#1" onclick="did.push(1)">a</a><a href="#2" onclick="did.push(2)">b</a>',
              "tap('A'); tap('DOWN'); tap('A'); tap('UP'); tap('A'); did.push('B' + window.__nxBack()); setTimeout(say, 900);", '1 2 1 Bfalse'),
    # the page reads the pad every frame and has no links: A reaches it, and B, which it ignores, ends the page after a moment
    'pad': ('<div>x</div><script>var was = false; function f() { var b = navigator.getGamepads()[0].buttons, a = b[1].pressed; if (a && !was) did.push("pad"); was = a; setTimeout(f, 16); } f();</script>',
            "tap('A'); setTimeout(function () { did.push('B' + window.__nxBack()); }, 300); setTimeout(say, 1200);", 'pad Btrue back'),
    # the page reads the pad, draws its own cursor and has links too, as a choice between two games: A is the page's choice alone, whether it clicks the link, changes
    # its address or only draws; the launcher's hidden focus (the first link) is never pressed with it
    'pad and links': (TWO_GAMES % "document.getElementById('b').click();", "tap('A'); setTimeout(function () { tap('A'); }, 700); setTimeout(say, 1600);", 'pad b pad b'),
    'pad, links, address': (TWO_GAMES % "location.hash = 'two';", "tap('A'); setTimeout(say, 900);", 'pad'),
    'pad, links, drawing': (TWO_GAMES % "document.title = 'two';", "tap('A'); setTimeout(say, 900);", 'pad'),
    'pad, links, held': (TWO_GAMES % "", "window.__nxPad('A', true); setTimeout(function () { did.push('held'); window.__nxPad('A', false); document.getElementById('b').click(); }, 900); setTimeout(say, 1800);", 'pad held b'),
    # the page reads the pad but not A: the first A shows the launcher's cursor and presses nothing, the next one presses what it shows
    'pad for other buttons': ('<a href="#1" onclick="did.push(1)">a</a><a href="#2" onclick="did.push(2)">b</a><script>(function f() { navigator.getGamepads(); setTimeout(f, 16); })();</script>',
                              "tap('A'); setTimeout(function () { did.push(document.querySelector('a').style.outline ? 'shown' : 'hidden'); tap('DOWN'); tap('A'); }, 700); setTimeout(say, 1600);", 'shown 2'),
    # and with the focus where the page itself put it, A presses that
    'pad, its own focus': ('<a href="#1" onclick="did.push(1)">a</a><a href="#2" id="b" onclick="did.push(2)">b</a><script>(function f() { navigator.getGamepads(); setTimeout(f, 16); })();</script>',
                           "document.getElementById('b').focus(); tap('A'); setTimeout(say, 900);", '2'),
    # the page listens for keys, moves the focus itself and takes A: nothing happens twice
    'keys': ('<button id="p" onclick="did.push(\'p\')">p</button><button id="q" onclick="did.push(\'q\')">q</button><button id="r" onclick="did.push(\'r\')">r</button>'
             '<script>document.addEventListener("keydown", function (e) { did.push(e.keyCode); if (e.keyCode === 39) document.getElementById("r").focus();'
             ' if (e.keyCode === 32 && document.activeElement.id === "r") { e.preventDefault(); did.push("own"); } });</script>',
             "tap('RIGHT'); tap('A'); tap('LEFT'); tap('A'); window.close(); say();", '39 32 own 37 32 q closed'),
    # the page gave B a job: it runs, and the page stays
    'footer': ('<div tabindex="0" onfocus="did.push(\'focus\')">z</div>',
               "window.nx.footer.setAssign('B', 'x', function () { did.push('job'); }); did.push('B' + window.__nxBack()); setTimeout(say, 900);", 'focus job Btrue'),
}


def browser():
    for n in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'msedge', 'microsoft-edge'):
        if shutil.which(n): return shutil.which(n)
    e = Path(os.environ.get('ProgramFiles(x86)', 'C:/none')) / 'Microsoft/Edge/Application/msedge.exe'
    return str(e) if e.is_file() else None


BACK_HARNESS = r"""
import java.util.*; import java.util.function.Consumer;
class T {
    static class View { Consumer<String> cb; boolean back; int went; void evaluateJavascript(String s, Consumer<String> c) { cb = c; } boolean canGoBack() { return back; } void goBack() { went++; } }
    static class Page { View view = new View(); boolean ended, plain; Page(boolean p) { plain = p; } }
    static class UI { static Runnable late; static long ms; static void postDelayed(Runnable r, long t) { late = r; ms = t; } }
    static class Native { static void note(String s) {} }
    static class WebNx { static final String BACK = ""; static final int EXIT_NO_CHOICE = 0, EXIT_BACK = 2; }
    static Page page; static List<Integer> ends = new ArrayList<>();
    static boolean shown() { return page != null && !page.ended; }
    static void end(Page p, int why, String url) { if (p.ended) return; p.ended = true; ends.add(why); }
@WAIT@
@BACK@
    static void is(boolean ok, String what) { if (!ok) { System.out.println(what); System.exit(1); } }
    static View press(boolean plain) { page = new Page(plain); ends.clear(); UI.late = null; is(back(), "taken"); return page.view; }
    public static void main(String[] a) {
        press(true); is(UI.ms == 3000 && ends.isEmpty(), "waits 3 s"); UI.late.run(); is(ends.equals(List.of(2)), "a hung page ends as Back");
        page.view.cb.accept("false"); is(ends.size() == 1, "a late answer does nothing");
        press(true).cb.accept("true"); UI.late.run(); is(ends.isEmpty(), "the page took Back: it stays");
        press(true).cb.accept("false"); UI.late.run(); is(ends.equals(List.of(2)), "ends once");
        press(true); page = new Page(true); UI.late.run(); is(ends.isEmpty(), "another page is not ended");
        press(false); is(UI.late == null, "a page with a session of its own is left alone");
        System.out.println("ok");
    }
}
"""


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


    @unittest.skipUnless(browser(), 'no Chrome, Chromium or Edge')
    def test_presses_in_a_browser(self):
        """The stand-in and PLAIN in a real page: links, a page that reads the pad, one that listens for keys, one that uses the footer"""
        tmp = Path(tempfile.mkdtemp(prefix='webpages_'))
        try:
            (tmp / 'W.java').write_text('package dev.nxnative.android; public class W { public static void main(String[] a) throws Exception { '
                                        'java.nio.file.Path p = java.nio.file.Paths.get(a[0]); java.nio.file.Files.write(p, WebNx.inject(java.nio.file.Files.readAllBytes(p), true)); } }', encoding='utf-8')
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(tmp), str(PKG / 'WebNx.java'), str(tmp / 'W.java')], check=True, capture_output=True, text=True)
            for name, (body, run, want) in PAGES.items():
                f = tmp / (name + '.html')
                f.write_text('<!doctype html><html><head></head><body>' + PAGE_TEST.replace('@BODY@', body)
                             + "<script>window.addEventListener('load', function () { setTimeout(function () { " + run + ' }, 50); });</script></body></html>', encoding='utf-8')
                javarun.run(['java', '-cp', str(tmp), 'dev.nxnative.android.W', str(f)], check=True, capture_output=True, text=True)
                # the bridge first: the app adds it before the page's own scripts
                s = f.read_text(encoding='utf-8'); k = s.index('<script>\nvar did'); e = s.index('</script>', k) + 9
                f.write_text(s[:k].replace('<head>', '<head>' + s[k:e], 1) + s[e:], encoding='utf-8')
                r = subprocess.run([browser(), '--headless=new', '--disable-gpu', '--no-sandbox', '--no-first-run', f'--user-data-dir={tmp / "profile"}', '--virtual-time-budget=4000', '--dump-dom', f.as_uri()],
                                   capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90)
                m = re.search(r'data-did="([^"]*)"', r.stdout)
                self.assertEqual(m and m.group(1), want, name + ': ' + r.stdout[-500:] + r.stderr[-500:])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_back_without_an_answer(self):
        """WebApplet.back() itself, over stand-ins: a page that never answers ends after BACK_WAIT_MS when the game waits for it, and only then"""
        j = (PKG / 'WebApplet.java').read_text(encoding='utf-8')
        wait = re.search(r'    private static final int BACK_WAIT_MS = \d+;', j).group()
        i = j.index('    static boolean back() {'); back = j[i:j.index('\n    }\n', i) + 7]
        tmp = Path(tempfile.mkdtemp(prefix='webback_'))
        try:
            (tmp / 'T.java').write_text(BACK_HARNESS.replace('@WAIT@', wait).replace('@BACK@', back), encoding='utf-8')
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(tmp), str(tmp / 'T.java')], check=True, capture_output=True, text=True)
            r = javarun.run(['java', '-cp', str(tmp), 'T'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless(platform.system() == 'Linux' and platform.machine() == 'x86_64' and shutil.which('clang'), 'needs clang on x86-64 Linux')
class Host(unittest.TestCase):
    def test_sessions_and_pages(self):
        """dm/host/tests/t_web_session.c, the host's side, for a game with offline_pages on; plat.h takes this computer in place of a phone"""
        with tempfile.TemporaryDirectory(prefix='websession_') as d:
            d = Path(d)
            shutil.copytree(REPO / 'dm/host', d / 'dm/host', ignore=shutil.ignore_patterns('build', 'gen'))
            shutil.copytree(REPO / 'dm/peanuts', d / 'dm/peanuts')
            plat = d / 'dm/host/plat/plat.h'
            plat.write_text(plat.read_text(encoding='utf-8').replace('#error "the host runs on Android arm64"', ''), encoding='utf-8')
            subprocess.run([sys.executable, str(REPO / 'dm/games/game.py'), 'header', '0100E5600D446000', str(d / 'game_profile.h')], check=True, capture_output=True)
            src = d / 'dm/host/tests'
            r = subprocess.run(['clang', '-fsanitize=address,undefined', '-O1', '-g', '-Wno-unused-function', '-D_ASM_X86_SIGCONTEXT_H', f'-I{d}', '-o', str(d / 't'),
                                't_web_session.c', 't_web_session_front.c', '-lpthread'], cwd=src, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = subprocess.run([str(d / 't')], capture_output=True, text=True, timeout=60, env={k: v for k, v in os.environ.items() if not k.startswith('DM_')})
            self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-3000:])
            self.assertIn('checks passed', r.stdout)


if __name__ == '__main__':
    unittest.main()
