"""3DECKER-NX: the preference files more than one process of the app reads and writes (the launcher, the game's :game, and every process's start for the app
language) are opened through SafePrefs (read again when another process wrote them, written under a lock), never with getSharedPreferences: MODE_PRIVATE kept each process's
first copy and let its next write put it back over the other's change, and MODE_MULTI_PROCESS lost the whole file when one loaded it while the other wrote. The game's own file is written with commit(), so Stop (which ends :game) cannot drop a
write still queued by apply(). File names on disk do not change."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
JAVA = REPO / 'android/app/src/main/java'

# file → who writes it: launcher = the launcher's process; game = :game; every = each process at its start
SHARED = {
    'launcher': 'launcher, game (Prefs.open itself)',
    'peanuts': 'launcher; game reads it (quick menu button, layout pick, Mods tab) and writes Cracked',
    'peanuts_panel': 'game (in-game panel, Power, ShaderWatch, MenuFeel, SaveGuard, Sounds), launcher (game page, panel tab)',
    'peanuts_game_return': 'launcher, game (Companion.toTv: GameReturn.startedOn)',
    'app_language': 'every process at its start (Lang.syncLocale), launcher (the picker)',
}
OPEN = re.compile(r'getSharedPreferences\(\s*([^,]+?)\s*,\s*([^)]*?)\)')   # left only for Dolphin's own file (test_android_safe_prefs)


def constants(text):
    """String constants of a file: NAME → value"""
    return dict(re.findall(r'\b([A-Z_][A-Z0-9_]*)\s*=\s*"([^"]*)"', text))


class Opens(unittest.TestCase):
    def test_shared_files_are_safe(self):
        bad = []
        for f in JAVA.rglob('*.java'):
            text = f.read_text(encoding='utf-8')
            names = constants(text)
            for arg, mode in OPEN.findall(text):
                name = arg[1:-1] if arg.startswith('"') else names.get(arg.split('.')[-1])
                if name in SHARED:
                    bad.append(f'{f.relative_to(JAVA)}: {name} opened {mode}')
        self.assertEqual(bad, [], 'a file more than one process writes, opened so this process keeps a stale copy')

    def test_peanuts_files_go_through_prefs_open(self):
        pp = (JAVA / 'dev/peanuts/PeanutsPrefs.java').read_text(encoding='utf-8')
        self.assertIn('static SharedPreferences of(Context c) { return dev.nxnative.android.Prefs.open(c, PrefsFiles.PEANUTS); }', pp)
        self.assertIn('public static SharedPreferences panel(Context c) { return dev.nxnative.android.Prefs.open(c, PrefsFiles.PANEL); }', pp)
        self.assertIn('public static SharedPreferences open(Context c, String name) { return dev.peanuts.SafePrefs.open(c, name); }',
                      (JAVA / 'dev/nxnative/android/Prefs.java').read_text(encoding='utf-8'))


class Writes(unittest.TestCase):
    def test_game_file_writes_commit(self):
        """Every write of the game's prefs file commits (the game's process can end at any time)"""
        pp = (JAVA / 'dev/peanuts/PeanutsPrefs.java').read_text(encoding='utf-8')
        for line in pp.splitlines():
            if re.search(r'\b(panel\(c\)|p)\.edit\(\)', line) and ('panel(' in line or 'p.edit().putString("tab"' in line):
                self.assertNotIn('.apply()', line, line.strip())
        for rel in ('dev/peanuts/ingame/Power.java', 'dev/peanuts/shaders/ShaderWatch.java', 'dev/peanuts/ui/MenuFeel.java', 'dev/peanuts/ui/Sounds.java',
                    'dev/nxnative/android/SaveGuard.java'):
            text = (JAVA / rel).read_text(encoding='utf-8')
            writes = re.findall(r'(?:prefs\(\w+\)|PeanutsPrefs\.panel\(\w+\))\.edit\(\)[^;]*;', text)
            self.assertTrue(writes, rel)
            for w in writes: self.assertIn('.commit()', w, f'{rel}: {w}')
        gr = (JAVA / 'dev/peanuts/GameReturn.java').read_text(encoding='utf-8')
        self.assertIn('putInt("display", display).commit()', gr)


if __name__ == '__main__':
    unittest.main()
