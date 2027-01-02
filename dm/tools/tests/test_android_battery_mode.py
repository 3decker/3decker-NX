"""Battery on a game's Performance card turns on that game's Battery saver, and leaving it gives back what the player had (BatteryMode). The real BatteryMode runs on the
JVM over a stand-in preferences file; the calls around it are read from the source."""
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
NX = REPO / 'android/app/src/main/java/dev/nxnative/android'
STUBS = {
    'android/content/SharedPreferences.java': '''package android.content; import java.util.*; public class SharedPreferences {
        final Map<String, Object> m = new TreeMap<>(); public Map<String, ?> getAll() { return m; } public boolean contains(String k) { return m.containsKey(k); }
        public String getString(String k, String d) { return m.containsKey(k) ? (String) m.get(k) : d; } public boolean getBoolean(String k, boolean d) { return m.containsKey(k) ? (Boolean) m.get(k) : d; }
        public Editor edit() { return new Editor(); } public class Editor { public Editor putString(String k, String v) { m.put(k, v); return this; }
            public Editor putInt(String k, int v) { m.put(k, v); return this; } public Editor putBoolean(String k, boolean v) { m.put(k, v); return this; }
            public Editor remove(String k) { m.remove(k); return this; } public boolean commit() { return true; } } }''',
    'dev/nxnative/android/Run.java': '''package dev.nxnative.android; import android.content.SharedPreferences; class Run {
        static SharedPreferences p = new SharedPreferences();
        static boolean saver(String g) { return BatteryMode.on(p, g) || p.getBoolean("battery_saver@" + g, p.getBoolean("battery_saver", false)); }   // BatterySaver.on
        static void battery() { p.edit().putInt("fps_cap@A", 30).putInt("drs2@A", 2).commit(); BatteryMode.choose(p, "A"); }
        static void balanced() { p.edit().remove("fps_cap@A").remove("drs2@A").commit(); BatteryMode.leave(p, "A"); }
        public static void main(String[] a) { for (String s : a) switch (s) {
            case "battery": battery(); break; case "balanced": balanced(); break; case "?": System.out.print(saver("A") ? "on " : "off "); break;
            case "B?": System.out.print(saver("B") ? "on " : "off "); break; case "tidy": BatteryMode.tidy(p, "A"); break; case "keys": System.out.print(p.getAll().keySet()); break;
            case "old": p.edit().putInt("fps_cap@A", 30).putInt("drs2@A", 2).commit(); break; case "cap60": p.edit().putInt("fps_cap@A", 60).commit(); break;
            case "cap30": p.edit().putInt("fps_cap@A", 30).commit(); break; case "drs": p.edit().putInt("drs2@A", 0).commit(); break;
            case "own": p.edit().putBoolean("battery_saver@A", true).commit(); break; case "never": p.edit().putBoolean("battery_saver@A", false).commit(); break;
            case "all": p.edit().putBoolean("battery_saver", true).commit(); break; default: throw new IllegalArgumentException(s); } } }''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Battery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.dir.cleanup)
        d = Path(cls.dir.name)
        for name, text in STUBS.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True); (d / name).write_text(text, encoding='utf-8', newline='')
        r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'c'), str(NX / 'BatteryMode.java'), *(str(d / n) for n in STUBS)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    def run_(self, steps):
        r = javarun.run(['java', '-cp', str(Path(self.dir.name) / 'c'), 'dev.nxnative.android.Run', *steps.split()], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_on_while_chosen_and_back_after(self):
        self.assertEqual(self.run_('? battery ? B? balanced ? keys'), 'off on off off []')   # this game only; nothing is left behind

    def test_the_players_own_choice_comes_back(self):
        self.assertEqual(self.run_('own battery ? balanced ? keys'), 'on on [battery_saver@A]')
        self.assertEqual(self.run_('all battery ? balanced ? keys'), 'on on [battery_saver]')
        self.assertEqual(self.run_('never battery ? balanced ? keys'), 'on off [battery_saver@A]')

    def test_an_update_turns_nothing_on(self):
        self.assertEqual(self.run_('old ? tidy ? battery ?'), 'off off on')   # the values of a Battery chosen before, then chosen again

    def test_a_change_by_hand_leaves_battery(self):
        self.assertEqual(self.run_('battery cap60 ?'), 'off')
        self.assertEqual(self.run_('battery drs ?'), 'off')
        self.assertEqual(self.run_('own battery cap60 ?'), 'on')
        self.assertEqual(self.run_('battery cap60 tidy cap30 ?'), 'off')   # the same cap set by hand later turns nothing on


class Calls(unittest.TestCase):
    def test_source(self):
        read = lambda n: (NX / n).read_text(encoding='utf-8')
        card, saver = read('PerfCard.java'), read('BatterySaver.java')
        ap = card[card.index('static void apply('):]; ap = ap[:ap.index('\n    }\n')]
        self.assertLess(ap.index('Prefs.drs('), ap.index('BatteryMode.choose('))   # the note is of the values just stored
        self.assertIn('else BatteryMode.leave(', ap)
        self.assertNotIn('BatterySaver.set', card)   # the player's own choice is never written
        self.assertIn('BatteryMode.on(p, id) || p.getBoolean(Prefs.gameKey(KEY, id), global(c))', saver)
        st = saver[saver.index('static void set('):]; self.assertIn('BatteryMode.leave(', st[:st.index('\n    }\n')])
        self.assertIn('Heavy games may run slower.', card)


if __name__ == '__main__': unittest.main()
