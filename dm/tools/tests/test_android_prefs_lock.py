"""The processes of the app take turns at a settings file (PrefsLock, Prefs.open): a read in the middle of another's write undid it (Improve graphics on Fast again after Off,
seen on a phone once in four; made on a PC with Android's own class). On the JVM; skipped without a JDK."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
NX = 'java/dev/nxnative/android'
STUB = '''package android.content;
import java.util.Map; import java.util.Set;
public interface SharedPreferences {
    interface OnSharedPreferenceChangeListener { void onSharedPreferenceChanged(SharedPreferences p, String k); }
    interface Editor { Editor putString(String k, String v); Editor putStringSet(String k, Set<String> v); Editor putInt(String k, int v); Editor putLong(String k, long v);
        Editor putFloat(String k, float v); Editor putBoolean(String k, boolean v); Editor remove(String k); Editor clear(); boolean commit(); void apply(); }
    Map<String, ?> getAll(); String getString(String k, String d); Set<String> getStringSet(String k, Set<String> d); int getInt(String k, int d); long getLong(String k, long d);
    float getFloat(String k, float d); boolean getBoolean(String k, boolean d); boolean contains(String k); Editor edit();
    void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l); void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l);
}
'''


def read(p):
    return Path(p).read_text(encoding='utf-8')


class Turns(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_two_processes(self):
        with tempfile.TemporaryDirectory(prefix='prefslock_') as t:
            stub = Path(t) / 'stub/android/content/SharedPreferences.java'
            stub.parent.mkdir(parents=True)
            stub.write_text(STUB, encoding='utf-8')
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-d', t, str(stub), str(SRC / 'main' / NX / 'PrefsLock.java'), str(SRC / 'jvmtest' / NX / 'PrefsLockJvmTest.java')],
                            capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.PrefsLockJvmTest', t], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_both_engines_have_it_and_one_lock_file(self):
        s1, s2 = SRC / 'main' / NX, REPO / 's2/android/app/src/main' / NX
        self.assertEqual(read(s1 / 'PrefsLock.java'), read(s2 / 'PrefsLock.java'))
        for d in (s1, s2):
            p = read(d / 'Prefs.java')
            self.assertIn('{ return lock(c).open(() -> c.getSharedPreferences(name, Context.MODE_MULTI_PROCESS)); }', p)
            self.assertIn('new java.io.File(app.getDataDir(), "no_backup/prefs.lock")', p)   # not getNoBackupFilesDir(): import_s2.py gives the Switch 2 side its own

    def test_every_file_of_more_than_one_process_is_opened_with_it(self):
        """One read without the lock in the middle of a write is enough to put the old file back, so a file Prefs.open opens anywhere is opened no other way, also
        when its name is a constant (Hud.PREFS, PrefsFiles.PANEL); and no file is opened for more than one process past it"""
        own = {'Prefs.java': 'the lock itself', 'Gba.java': "Azahar's own file", 'OtherGames.java': "Azahar's own file", 'Upstream.java': 'only after Prefs.open failed',
               'Lang.java': 'the language alone, in a file of its own: the class builds without Prefs for its tests'}
        for top in (SRC, REPO / 's2/android/app/src'):
            text = {f: read(f) for d in ('main/java', 'ondevice/java') for f in sorted((top / d).rglob('*.java'))}
            const = {}
            for f, t in text.items():
                for m in re.finditer(r'\b([A-Z][A-Z0-9_]*) = ("[^"]*"|(?:[\w.]+\.)?[A-Z][A-Z0-9_]*)\s*[,;]', t): const[f.stem + '.' + m[1]] = m[2]

            def name(f, arg):
                for _ in range(5):
                    arg = arg.strip()
                    if arg.startswith('"'): return arg
                    parts = arg.split('.')
                    key = '.'.join(parts[-2:]) if len(parts) > 1 else f.stem + '.' + arg
                    if key not in const: return None
                    f, arg = Path(key.split('.')[0] + '.java'), const[key]

            guarded, bare = {}, {}
            for f, t in text.items():
                for m in re.finditer(r'\bPrefs\.open\([^;,]*?, ([\w."]+)\)', t): guarded[name(f, m[1])] = f.name
                for m in re.finditer(r'getSharedPreferences\(([\w."]+),', t): bare.setdefault(name(f, m[1]), set()).add(f.name)
                if f.name not in own: self.assertNotRegex(t, r'(?m)^(?!\s*(?:\*|/\*|//)).*(?<![:(] )\bContext\.MODE_MULTI_PROCESS\)', f.name)
            guarded.pop(None, None)
            if top == SRC:
                for n in ('"launcher"', '"peanuts"', '"games"', '"s2_launcher"', '"s2_games"', '"controllers"'): self.assertIn(n, guarded)
            for n in guarded: self.assertFalse(bare.get(n, set()) - {'Upstream.java'}, f'{n}: opened without the lock')


if __name__ == '__main__':
    unittest.main()
