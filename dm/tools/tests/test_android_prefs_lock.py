"""The processes of the app take turns at a settings file (PrefsLock, Prefs.open): a read in the middle of another's write undid it (Improve graphics on Fast again after Off,
seen on a phone once in four; made on a PC with Android's own class). On the JVM; skipped without a JDK."""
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

    def test_the_launcher_reads_the_switch_2_sides_files_with_it(self):
        for f in (SRC / 'main/java').rglob('*.java'):
            for name in ('"s2_launcher"', '"s2_games"', '"s2_play_time"', 'PrefsFiles.S2_LAUNCHER'):
                self.assertNotIn('getSharedPreferences(' + name, read(f).replace('dev.peanuts.', ''), f.name)


if __name__ == '__main__':
    unittest.main()
