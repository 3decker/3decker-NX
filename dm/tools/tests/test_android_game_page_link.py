"""All consoles' ways to a Switch 1 game and back (GamePageLink): its page, which is MainActivity's, opens from another screen, Back returns to All consoles where it
was, and a game it started ends on it; a frontend's or a shortcut's game still ends on what started it. The class itself with stand-ins for Android's; skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

J = Path(__file__).resolve().parents[3] / 'android/app/src/main/java/dev/nxnative/android'


def read(name):
    return (J / name).read_text(encoding='utf-8')


STUBS = {
    'android/app/Activity.java': 'package android.app; public class Activity { public android.content.Intent started; public void startActivity(android.content.Intent i) { started = i; } }',
    'android/content/Intent.java': """package android.content; public class Intent {
    public static final int FLAG_ACTIVITY_CLEAR_TOP = 1, FLAG_ACTIVITY_SINGLE_TOP = 2;
    public final java.util.Map<String, Object> m = new java.util.HashMap<>(); public Class<?> to;
    public Intent() {} public Intent(android.app.Activity a, Class<?> c) { to = c; }
    public Intent addFlags(int f) { return this; }
    public Intent putExtra(String k, String v) { m.put(k, v); return this; }
    public Intent putExtra(String k, String[] v) { m.put(k, v); return this; }
    public Intent putExtra(String k, boolean v) { m.put(k, v); return this; }
    public String getStringExtra(String k) { return (String) m.get(k); }
    public String[] getStringArrayExtra(String k) { return (String[]) m.get(k); }
    public boolean getBooleanExtra(String k, boolean d) { return m.containsKey(k) ? (Boolean) m.get(k) : d; }
}""",
    'android/util/Log.java': 'package android.util; public class Log { public static int w(String t, String m) { return 0; } }',
    'dev/peanuts/LogTags.java': 'package dev.peanuts; public class LogTags { public static final String APP = "app"; }',
    'dev/nxnative/android/T.java': """package dev.nxnative.android;
import android.app.Activity;
import android.content.Intent;
class Game { String titleId; Game(String t) { titleId = t; } }
class MainActivity extends Activity { Game settingsGame; String[] pageBack; }
class AllGamesActivity extends Activity { String[] place() { return new String[] {"gb", "zelda"}; } }
class GamePagePort {
    static String area;
    static void open(Activity act, String id, String at) { if (GamePageLink.open(act, id, at)) return; area = at; ((MainActivity) act).settingsGame = id.equals("0100") ? new Game(id) : null; }
}
class T {
    static void yes(boolean b, String s) { if (!b) throw new AssertionError(s); }
    public static void main(String[] x) {
        AllGamesActivity all = new AllGamesActivity(); GamePagePort.open(all, "0100", "build");
        yes(all.started != null && all.started.to == MainActivity.class, "MainActivity is asked");
        MainActivity home = new MainActivity(); yes(GamePageLink.take(home, all.started) && home.settingsGame != null && "build".equals(GamePagePort.area) && home.started == null, "the page shows, at its area");
        yes(home.pageBack != null && home.pageBack[0].equals("gb") && home.pageBack[1].equals("zelda"), "Back knows where All consoles was");
        GamePagePort.open(all, "0100", null); yes(GamePageLink.take(home, all.started) && GamePagePort.area == null, "on its tiles");
        Activity other = new Activity(); GamePagePort.open(other, "0100", null); yes(GamePageLink.take(home, other.started) && home.pageBack == null, "another screen: Back goes Home");
        GamePagePort.open(all, "0200", null); MainActivity h = new MainActivity(); yes(GamePageLink.take(h, all.started) && h.pageBack == null, "a game the library does not know: no page, no way back kept");
        yes(!GamePageLink.take(h, new Intent()), "any other intent is not one");
        // a game's end
        yes(GamePageLink.toFrontend(new Intent().putExtra("frontend", true)), "a frontend's or a shortcut's game: the app goes behind it");
        yes(GamePageLink.toFrontend(new Intent().putExtra("frontend", true).putExtra(GamePageLink.OWN, false)), "as FrontendLaunch says it");
        yes(!GamePageLink.toFrontend(new Intent().putExtra("frontend", true).putExtra(GamePageLink.OWN, true)), "All consoles' game: All consoles shows again");
        yes(!GamePageLink.toFrontend(new Intent()), "Home's Play");
        System.out.println("ok");
    }
}""",
}


class GamePageLink(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_run(self):
        with tempfile.TemporaryDirectory(prefix='pagelink_') as t:
            for name, code in STUBS.items():
                Path(t, 's', name).parent.mkdir(parents=True, exist_ok=True)
                Path(t, 's', name).write_text(code, encoding='utf-8', newline='')
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(Path(t, 'c')), *(str(Path(t, 's', n)) for n in STUBS), str(J / 'GamePageLink.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = javarun.run(['java', '-cp', str(Path(t, 'c')), 'dev.nxnative.android.T'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-3000:])

    def test_the_page_opens_from_any_screen(self):
        s = read('GamePagePort.java')
        body = s[s.index('public static void open(android.app.Activity act, String titleId, String area)'):][:400]
        self.assertIn('if (titleId == null || GamePageLink.open(act, titleId, area)) return;', body)
        self.assertNotIn('instanceof MainActivity', body)   # it returned there without a word
        a = read('AllGamesActivity.java')
        self.assertEqual(a.count('switchPage(it)'), 3)   # the tap, the hold's Game page, and Play of a game not ready
        self.assertIn('it.sw.ready ? null : dev.peanuts.ui.GameAreas.BUILD', a)
        self.assertIn('if (GamePageLink.take(this, i)) return;', read('MainActivity.java'))

    def test_back_returns_to_all_consoles(self):
        m = read('MainActivity.java')
        leave = m[m.index('private void leavePage() {'):][:300]
        self.assertLess(leave.index('String[] back = pageBack;'), leave.index('page(false);'))   # page() forgets it
        self.assertIn('AllGamesActivity.again(this, back)', leave)
        self.assertIn('else if (settingsPage || settingsGame != null) leavePage();', m)
        self.assertIn('this::gameSettingsAgain, this::leavePage)', m)
        self.assertIn('out.putStringArray("page_back", pageBack)', m)
        self.assertIn('pageBack = saved.getStringArray("page_back")', m)

    def test_a_game_all_consoles_started_ends_there(self):
        self.assertRegex(read('AllGamesActivity.java'), r'"dev\.nxnative\.android\.FrontendLaunch"\)\.putExtra\("title_id", it\.sw\.titleId\)\.putExtra\(GamePageLink\.OWN, true\)')
        f = read('FrontendLaunch.java')
        self.assertIn('.putExtra("frontend", true)', f)   # Who's playing? asks as before
        self.assertIn('.putExtra(GamePageLink.OWN, getIntent().getBooleanExtra(GamePageLink.OWN, false))', f)
        self.assertIn('public void backToFrontend() { if (GamePageLink.toFrontend(getIntent())) moveTaskToBack(true); }', read('GameActivity.java'))
        said = [p.name for p in J.rglob('*.java') if re.search(r'GamePageLink\.OWN, true', p.read_text(encoding='utf-8'))]
        self.assertEqual(said, ['AllGamesActivity.java'])   # a home screen shortcut's game goes back to the phone's home screen


if __name__ == '__main__':
    unittest.main()
