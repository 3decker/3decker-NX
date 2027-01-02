"""The overlay over the other consoles' games (StatsOverlay, GameRate; GbaActivity): the rate is the game's own finished pictures or none, the settings are the Switch
games' own, and off means nothing is made and nothing is read. StatsOverlay itself runs on a JVM against small stand-ins for Android's classes that count what is made.
NX_LRD_SRC, NX_PS1_SRC, NX_PS2_SRC, NX_DC_SRC, NX_PSP_SRC (checkouts with the earlier patches applied) make it a dry run of git apply too."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
ANDROID = REPO / 'android'
APP = ANDROID / 'app/src'
NX = APP / 'main/java/dev/nxnative/android'
JT = APP / 'jvmtest/java/dev/nxnative/android'
# where each console's count comes from: the patch, and the line that counts
CORES = {
    'ps1lib': ('swanstation', 'build_ps1.ps1', '        System::NewPicture();'),
    'ps2lib': ('armsx2', 'build_ps2.ps1', '\tif (show.new_picture)'),
    'dclib': ('flycast', 'build_dc.ps1', '\tgame_frames++;'),
    'psplib': ('ppsspp', 'build_psp.ps1', 'gpuStats.totals.numFlips'),
}

STUBS = {
    'android/app/Activity.java': 'package android.app; public class Activity extends android.content.Context {}',
    'android/content/Context.java': 'package android.content; public class Context {}',
    'android/os/Build.java': 'package android.os; public class Build { public static class VERSION { public static int SDK_INT = 34; } }',
    'android/os/Looper.java': 'package android.os; public class Looper { public static Looper getMainLooper() { return null; } }',
    'android/os/Handler.java': '''package android.os; public class Handler { public static int made; public static java.util.List<Runnable> due = new java.util.ArrayList<>();
        public Handler(Looper l) { made++; } public boolean post(Runnable r) { return due.add(r); } public boolean postDelayed(Runnable r, long ms) { return due.add(r); }
        public void removeCallbacks(Runnable r) { due.removeIf(x -> x == r); } }''',
    'android/util/Log.java': 'package android.util; public class Log { public static String last; public static int i(String t, String m) { last = m; return 0; } }',
    'android/view/Gravity.java': '''package android.view; public class Gravity { public static final int TOP = 0x30, BOTTOM = 0x50, LEFT = 3, RIGHT = 5, END = 0x800005, CENTER_HORIZONTAL = 1,
        VERTICAL_GRAVITY_MASK = 0x70; }''',
    'android/view/ViewGroup.java': '''package android.view; public class ViewGroup extends View { public static class LayoutParams { public static final int WRAP_CONTENT = -2; }
        public java.util.List<View> kids = new java.util.ArrayList<>(); public void addView(View v, LayoutParams p) { v.lp = p; kids.add(v); } public void removeView(View v) { kids.remove(v); } }''',
    'android/view/View.java': '''package android.view; public class View { public static final int VISIBLE = 0, GONE = 8, IMPORTANT_FOR_ACCESSIBILITY_NO = 2; public int vis; ViewGroup.LayoutParams lp;
        public void setVisibility(int v) { vis = v; } public void setImportantForAccessibility(int v) {} public int getMeasuredHeight() { return 40; }
        public WindowInsets getRootWindowInsets() { return new WindowInsets(); } public ViewGroup.LayoutParams getLayoutParams() { return lp; } public void setLayoutParams(ViewGroup.LayoutParams p) { lp = p; } }''',
    'android/view/WindowInsets.java': '''package android.view; public class WindowInsets { public RoundedCorner getRoundedCorner(int p) { return p == RoundedCorner.POSITION_TOP_RIGHT ? new RoundedCorner() : null; }
        public DisplayCutout getDisplayCutout() { return null; } }''',
    'android/view/RoundedCorner.java': 'package android.view; public class RoundedCorner { public static final int POSITION_TOP_LEFT = 0, POSITION_TOP_RIGHT = 1; public int getRadius() { return 100; } }',
    'android/view/DisplayCutout.java': '''package android.view; public class DisplayCutout { public int getSafeInsetLeft() { return 0; } public int getSafeInsetTop() { return 0; }
        public int getSafeInsetRight() { return 0; } }''',
    'android/widget/FrameLayout.java': '''package android.widget; public class FrameLayout extends android.view.ViewGroup { public static class LayoutParams extends android.view.ViewGroup.LayoutParams {
        public static final int WRAP_CONTENT = -2; public int gravity, leftMargin, topMargin, rightMargin, bottomMargin; public LayoutParams(int w, int h) {} } }''',
    'android/widget/TextView.java': '''package android.widget; public class TextView extends android.view.View { public static int made, sets; public CharSequence text; public TextView() { made++; }
        public void setText(CharSequence t) { text = t; sets++; } }''',
    'dev/peanuts/ui/Lang.java': 'package dev.peanuts.ui; public class Lang { public static String any(android.content.Context c, String s) { return s; } }',
    'dev/peanuts/overlay/Hud.java': '''package dev.peanuts.overlay; public class Hud { public static String driver; public static int place = android.view.Gravity.TOP | android.view.Gravity.RIGHT;
        public static void driver(String s) { driver = s; } public static int gravity(android.content.Context c) { return place; }
        public static int[] margins(android.view.View v, int h, int l, int t, int r) { return new int[] {l, t, r}; } }''',
    'dev/nxnative/android/Prefs.java': '''package dev.nxnative.android; public class Prefs { static boolean on; static int writes; static boolean overlay(android.content.Context c) { return on; }
        static void overlay(android.content.Context c, boolean v) { on = v; writes++; } }''',
    'dev/nxnative/android/Overlay.java': '''package dev.nxnative.android; class Overlay { static int made, ticks, stills; final StatsOverlay.Source s; long n;
        Overlay(android.content.Context c, StatsOverlay.Source s) { made++; this.s = s; } CharSequence tick() { ticks++; n = s.frames(); return n < 0 ? null : "fps " + n; }
        void still() { stills++; } float lastRate() { return 60f; } static String key(CharSequence t) { return t.toString(); }
        static android.widget.TextView text(android.content.Context c, int g, float a) { return new android.widget.TextView(); } }''',
    'dev/nxnative/android/StatsRun.java': '''package dev.nxnative.android;
import android.os.Handler; import android.widget.*; import java.util.*;
public class StatsRun {
    static void check(boolean c, String what) { if (!c) { System.err.println("FAIL: " + what); System.exit(1); } }
    static int asked; static long count = 7; static boolean playing = true;
    static void turn() { List<Runnable> l = new ArrayList<>(Handler.due); Handler.due.clear(); for (Runnable r : l) r.run(); }
    static void none(String when) { check(TextView.made == 0 && Handler.made == 0 && Overlay.made == 0 && asked == 0 && Handler.due.isEmpty(), "off, " + when + ": nothing made, nothing asked"); }
    public static void main(String[] x) {
        FrameLayout root = new FrameLayout();
        StatsOverlay s = new StatsOverlay(new android.app.Activity(), root, new StatsOverlay.Source() {
            public long frames() { asked++; return count; } public boolean playing() { asked++; return playing; } public String driver() { asked++; return ""; } });
        List<String> items = new ArrayList<>(); List<Runnable> acts = new ArrayList<>();
        none("made"); s.resume(); none("in front"); turn(); s.pause(); s.resume(); s.menu(items, acts); none("the menu"); check(root.kids.isEmpty(), "no view");
        check(items.get(0).equals("Show the overlay over the game") && Prefs.writes == 0, items.get(0));
        acts.get(0).run();   // on, from the menu: the game's own settings switch
        check(Prefs.on && Prefs.writes == 1 && root.kids.size() == 1 && Handler.due.size() == 1, "on");
        check(root.kids.get(0).vis == android.view.View.GONE, "empty until there is something to say");
        check("".equals(dev.peanuts.overlay.Hud.driver), "the driver");
        turn();
        TextView v = (TextView) root.kids.get(0);
        check("fps 7".equals(v.text.toString()) && v.vis == android.view.View.VISIBLE && Handler.due.size() == 1, "shown, and one turn waiting");
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) v.getLayoutParams();
        check(lp.gravity == dev.peanuts.overlay.Hud.place && lp.rightMargin == OverlayInset.side(100) && lp.topMargin == 30 && lp.bottomMargin == 0, "clear of the round corner");
        int sets = TextView.sets; turn(); check(TextView.sets == sets, "the same text is not set again");
        dev.peanuts.overlay.Hud.place = android.view.Gravity.BOTTOM | android.view.Gravity.LEFT; turn();
        lp = (FrameLayout.LayoutParams) v.getLayoutParams(); check(lp.topMargin == 0 && lp.bottomMargin == 30, "a bottom place");
        playing = false; int t = Overlay.ticks; turn(); check(Overlay.ticks == t && Overlay.stills == 1, "a menu: nothing read"); playing = true;
        for (int i = 0; i < 12; i++) turn();
        check(android.util.Log.last.equals("game pictures 60.0 a second, 7 since it was opened"), "the log: " + android.util.Log.last);
        count = -1; turn(); check(v.vis == android.view.View.GONE, "nothing to say: no block"); count = 8;
        s.pause(); check(root.kids.isEmpty() && Handler.due.isEmpty(), "out of sight: gone"); s.resume(); s.resume(); check(root.kids.size() == 1 && Handler.due.size() == 1, "back, once");
        items.clear(); acts.clear(); s.menu(items, acts); check(items.get(0).equals("Hide the overlay over the game"), items.get(0)); acts.get(0).run();
        check(!Prefs.on && root.kids.isEmpty() && Handler.due.isEmpty(), "off again: gone");
        int was = asked; s.pause(); s.resume(); turn(); check(asked == was, "and nothing asked");
        System.out.println("ok");
    }
}''',
}


def read(p):
    return p.read_bytes().decode('utf-8').replace('\r\n', '\n')


def added(p):
    return '\n'.join(l[1:] for l in read(p).split('\n') if l.startswith('+') and not l.startswith('+++'))


class Jvm(unittest.TestCase):
    def setUp(self):
        if not shutil.which('javac') or not shutil.which('java'):
            self.skipTest('no JDK')
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def jvm(self, main, files):
        out = self.tmp / 'out'
        r = javarun.run(['javac', '-d', str(out)] + [str(f) for f in files], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.' + main], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_rate(self):
        self.jvm('GameRateJvmTest', [NX / 'GameRate.java', JT / 'GameRateJvmTest.java'])

    def test_off_makes_nothing(self):
        src = self.tmp / 'src'
        for name, text in STUBS.items():
            p = src / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding='utf-8')
        self.jvm('StatsRun', [src / n for n in STUBS] + [NX / 'StatsOverlay.java', NX / 'OverlayInset.java'])


class Wiring(unittest.TestCase):
    def test_no_host_is_asked(self):
        """The consoles' process has not loaded the Switch host: a call to it would end the game"""
        o = read(NX / 'Overlay.java')
        main = o[o.index('final class Overlay {'):o.index('static final class Block')] + o[o.index('private void note()'):]
        calls = [l.strip() for l in main.split('\n') if re.search(r'\bNative\.\w+\(', l) and not l.strip().startswith(('*', '/**'))]
        self.assertEqual(len(calls), 3, calls)
        self.assertIn('if (source == null) Native.note(s); else android.util.Log.i(', calls[0])
        self.assertIn('source != null ? sourceRate() : (fps || gpu) && Native.fps(rate);', calls[1])
        self.assertIn('(rate[3] == 1 || rate[3] == 2) ? frameGenName(Native.frameGenBackend()) : "";', calls[2])   # never with a source: it sets rate[3] to 0
        self.assertIn('rate[3] = 0; rate[5] = -1;', o)
        for f in ('HeatRead.java', 'SurfaceTemp.java', 'StatsOverlay.java', 'GameRate.java'):
            self.assertNotRegex(read(NX / f), r'\b(Native|Bridge)\.\w+\(', f)
        h = read(APP / 'main/java/dev/peanuts/overlay/Hud.java')
        for l in h.split('\n'):
            if re.search(r'\bBridge\.\w+\(', l) and not l.strip().startswith(('*', '/**')):
                self.assertIn('catch (UnsatisfiedLinkError e)', l)
        self.assertEqual(h.count('has.test("fps") && !Float.isNaN(rate[0])'), 2)   # no true number: no row, in the table and the pill

    def test_screen(self):
        g = read(APP / 'gba/java/dev/nxnative/android/GbaActivity.java')
        self.assertIn('return com.swordfish.libretrodroid.LibretroDroid.gameFrames();', g)
        self.assertIn('if (stats != null) stats.resume();', g)
        self.assertIn('if (stats != null) stats.pause();', g)
        self.assertIn('if (stats != null) stats.menu(items, acts);', g)
        self.assertLess(g.index('setContentView(root);'), g.index('stats = new StatsOverlay('))

    def test_words(self):
        for f in sorted((APP / 'main/assets/3decker-nx/i18n').glob('*.tsv')):
            if 'Hide on-screen buttons\t' in read(f):
                for w in ('Hide', 'Show'):
                    self.assertRegex(read(f), r'(?m)^%s the overlay over the game\t\S' % w, f.name)


class Cores(unittest.TestCase):
    def test_every_build_applies_its_count(self):
        for lib, (name, script, line) in CORES.items():
            s, patch = read(ANDROID / lib / script), ANDROID / lib / f'patches/{name}-frames.patch'
            self.assertIn(f"$frames = Join-Path $here 'patches\\{name}-frames.patch'", s, lib)
            self.assertIn('(Get-FileHash $frames -Algorithm SHA256).Hash', s, lib)   # an older checkout is patched again
            self.assertLess(s.index(' $patch\n'), s.index(' $frames\n'), lib)
            self.assertIn('uint64_t retro_game_frames(void)', added(patch), lib)
            self.assertIn(line, added(patch), lib)
        self.assertIn('retro_game_frames;', read(ANDROID / 'dclib/exports.map'))
        self.assertIn('return g_guest_swaps.load(', added(ANDROID / 'x360lib/patches/x360-3decker.patch'))

    def test_libretrodroid(self):
        a = added(ANDROID / 'gbalib/patches/libretrodroid-frames.patch')
        self.assertIn('dlsym(libHandle, "retro_game_frames")', a)   # not get_symbol, which refuses a core without it
        self.assertIn('std::atomic<int64_t> gameFrames { -1 };', a)
        self.assertIn('public static native long gameFrames();', a)
        self.assertIn('Java_com_swordfish_libretrodroid_LibretroDroid_gameFrames(', a)
        for script in ('gbalib/build_gba.ps1', 'n64lib/build_n64.ps1'):
            s = read(ANDROID / script)
            self.assertIn('(Get-FileHash $frames -Algorithm SHA256).Hash', s, script)
            self.assertLess(s.index('apply --whitespace=nowarn $looks'), s.index('apply --whitespace=nowarn $frames'), script)

    def test_sound_log(self):
        """How loud the sound was: only for a test that asks for it, numbers only, and the numbers are right"""
        patch = ANDROID / 'gbalib/patches/libretrodroid-sound.patch'
        a = added(patch)
        self.assertIn('__system_property_get("debug.nx3.sound", value)', a)
        self.assertIn('if (loudness) measureLoudness(outputArray, numFrames, oboeStream->getSampleRate());', a)
        self.assertNotRegex(a, r'fopen|fwrite|ofstream')
        for script in ('gbalib/build_gba.ps1', 'n64lib/build_n64.ps1'):
            s = read(ANDROID / script)
            self.assertIn('(Get-FileHash $sound -Algorithm SHA256).Hash', s, script)
            self.assertLess(s.index('apply --whitespace=nowarn $frames'), s.index('apply --whitespace=nowarn $sound'), script)
        gpp = shutil.which('g++')
        if not gpp:
            self.skipTest('no C++ compiler')
        code, end = a[a.index('// 3DECKER-NX: on the phone'):], 'exchange(0) / 1000);\n}'
        code = code[:code.index(end) + len(end)]
        main = """#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#define ANDROID_LOG_INFO 4
#define __android_log_print(level, tag, ...) (printf(__VA_ARGS__), printf("\\n"))
struct Audio {
    void measureLoudness(const int16_t *samples, int32_t numFrames, int32_t sampleRate);
    void logLoudness();
    bool loudness = true;
    std::atomic<int32_t> loudest { 0 };
    std::atomic<int64_t> silentUs { 0 }, playedUs { 0 };
    int64_t loudnessLoggedMs = 0;
};
""" + code + """
int main() {
    Audio a;
    a.logLoudness();   // the first call only starts the clock
    std::vector<int16_t> s(960, 0);
    a.measureLoudness(s.data(), 480, 48000);   // 10 ms of silence
    s[3] = -32768; for (int i = 480; i < 960; i++) s[i] = 7;
    a.measureLoudness(s.data(), 480, 48000);   // 239 silent frames of 480
    a.loudnessLoggedMs -= 6000;
    a.logLoudness();
    a.logLoudness();   // too soon
    a.loudnessLoggedMs -= 6000;
    a.logLoudness();   // from nothing again
    a.loudness = false; a.loudnessLoggedMs -= 6000;
    a.logLoudness();
}
"""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'a.cpp').write_text(main, encoding='utf-8')
            subprocess.run([gpp, '-std=c++17', '-static', '-o', str(Path(d) / 'a.exe'), str(Path(d) / 'a.cpp')], check=True)
            out = subprocess.run([str(Path(d) / 'a.exe')], capture_output=True, text=True, check=True).stdout.split('\n')
        self.assertEqual(out, ['loudest 32768 of 32767, silent 14 of 20 ms', 'loudest 0 of 32767, silent 0 of 0 ms', ''])

    def test_applies(self):
        todo = {'NX_LRD_SRC': ANDROID / 'gbalib/patches/libretrodroid-frames.patch'}
        for lib, env in (('ps1lib', 'NX_PS1_SRC'), ('ps2lib', 'NX_PS2_SRC'), ('dclib', 'NX_DC_SRC'), ('psplib', 'NX_PSP_SRC')):
            todo[env] = ANDROID / lib / f'patches/{CORES[lib][0]}-frames.patch'
        todo = {k: v for k, v in todo.items() if os.environ.get(k)}
        if not todo:
            self.skipTest('no checkout given')
        for env, patch in todo.items():
            r = subprocess.run(['git', '-C', os.environ[env], 'apply', '--check', str(patch)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, env + ': ' + r.stderr)


if __name__ == '__main__':
    unittest.main()
