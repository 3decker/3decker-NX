"""The app's SharedPreferences files in one list (dev.peanuts.PrefsFiles): every file the code opens is on it, and it names no file the code no longer opens.
The names are on the players' phones, so none is renamed. The in-game menus' file ("peanuts_panel") is opened through PeanutsPrefs.panel, never by its
literal name."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'android/app/src'
LIST = SRC / 'main/java/dev/peanuts/PrefsFiles.java'
# getSharedPreferences(name, ...), Prefs.open(c, name), and the classes' own prefs(c, name) helpers; name a literal or a constant
CALL = re.compile(r'(?:getSharedPreferences\(|\b(?:Prefs\.open|Upstream\.prefs|Up\.prefs|prefs)\(\s*\w+(?:\.getApplicationContext\(\))?\s*,\s*)("([^"]+)"|([A-Za-z_][\w.]*))\s*[,)]')


def java_files():
    return sorted(list((SRC / 'main/java').rglob('*.java')) + list((SRC / 'ondevice/java').rglob('*.java')))


def opened():
    """Each file name the code opens, with the files that open it"""
    text = {f: f.read_text(encoding='utf-8') for f in java_files()}
    by_stem = {}
    for f, s in text.items():
        by_stem.setdefault(f.stem, []).append(s)
    out = {}
    for f, s in text.items():
        for m in CALL.finditer(s):
            name = m.group(2)
            if name is None:
                parts = m.group(3).split('.')
                src = '\n'.join(by_stem.get(parts[-2], [])) if len(parts) > 1 else s
                d = re.search(r'\b' + re.escape(parts[-1]) + r'\s*=\s*(?:"([^"]+)"|dev\.peanuts\.PrefsFiles\.(\w+))', src)
                if not d:
                    continue   # a parameter: Prefs.open's own name, passed on
                name = d.group(1) or listed()[d.group(2)]
            out.setdefault(name, set()).add(f.name)
    return out


def listed():
    return dict(re.findall(r'public static final String (\w+) = "([^"]+)";', LIST.read_text(encoding='utf-8')))


class PrefsFiles(unittest.TestCase):
    def test_every_file_listed(self):
        names = set(listed().values())
        found = opened()
        self.assertEqual(sorted(set(found) - names), [], 'opened but not in PrefsFiles: add a line there')
        self.assertEqual(sorted(names - set(found)), [], 'in PrefsFiles but opened nowhere')

    def test_names_unique(self):
        values = list(listed().values())
        self.assertEqual(len(values), len(set(values)))
        self.assertGreaterEqual(len(values), 30)

    def test_panel_by_its_accessor(self):
        for f in java_files():
            if f.name in ('PrefsFiles.java',):
                continue
            code = '\n'.join(l for l in f.read_text(encoding='utf-8').splitlines() if not l.lstrip().startswith(('*', '//', '/**')))
            self.assertNotIn('"peanuts_panel"', code, f.name)
        prefs = (SRC / 'main/java/dev/peanuts/PeanutsPrefs.java').read_text(encoding='utf-8')
        self.assertIn('public static SharedPreferences panel(Context c) { return dev.nxnative.android.Prefs.open(c, PrefsFiles.PANEL); }', prefs)   # 3DECKER-NX: MULTI_PROCESS (test_android_cross_process_prefs)


if __name__ == '__main__':
    unittest.main()
