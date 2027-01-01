"""No call in the launcher is newer than the lowest Android the APK installs on, unless the version is checked first: Android 10 (API 29: Legacy and Mali) for the
app, Android 12 (API 31: android/s2lib, in the standard APK) for the Switch 2 side. Such a call throws NoSuchMethodError and closes the app: from 2.1.1 to 2.1.3 it
closed on Android 10 each time Home opened. The compiler does not say so, and check-min-api.py reads the APK without its version checks.
MinApiScan.java reads the sources with javac (no Gradle, no build). Skipped without a JDK or an Android SDK with a platform's api-versions.xml."""
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SCAN = Path(__file__).resolve().parent / 'MinApiScan.java'
APP = REPO / 'android/app/src'
S2 = REPO / 's2/android/app/src'

# What the build itself brings to older Androids (D8's backports, seen in the Legacy APK's code: none of these calls is left in it)
BACKPORTED = re.compile(r'java/util/(List|Set|Map)\.(of|copyOf|entry|ofEntries)|java/lang/String\.(repeat|isBlank|strip|stripLeading|stripTrailing)')
# Checked by hand: the file and the call, and why it cannot run on an older Android
KNOWN = {
    ('Streams.java', 'java/io/InputStream.readAllBytes'): 'behind Streams.SDK, the version read by reflection so that the JVM tests run it',
    ('Streams.java', 'java/io/InputStream.readNBytes'): 'as above',
    ('PadMotion.java', 'android/view/InputDevice.getSensorManager'): 'of the device sibling() found, which finds none below Android 12',
}


def platform():
    """The newest platform of the SDK with both files, or None"""
    for sdk in (os.environ.get('ANDROID_HOME'), os.environ.get('ANDROID_SDK_ROOT'), os.environ.get('LOCALAPPDATA') and str(Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk'),
                str(Path.home() / 'Library/Android/sdk'), str(Path.home() / 'Android/Sdk')):
        found = [p for p in Path(sdk).glob('platforms/android-*') if (p / 'android.jar').exists() and (p / 'data/api-versions.xml').exists()] if sdk else []
        if found:
            return max(found, key=lambda p: [int(x) for x in re.findall(r'\d+', p.name)])
    return None


@unittest.skipUnless(shutil.which('java') and shutil.which('javac') and platform(), 'no JDK or Android SDK')
class MinApi(unittest.TestCase):
    def scan(self, low, files):
        """(the calls no check keeps from running, the summary line)"""
        p = platform()
        with tempfile.TemporaryDirectory() as d:
            lst = Path(d) / 'files'
            lst.write_text('\n'.join(str(f) for f in files), encoding='utf-8')
            r = javarun.run(['java', str(SCAN), str(low), str(p / 'android.jar'), str(p / 'data/api-versions.xml'), str(lst)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        out = r.stdout.splitlines()
        return out[:-1], out[-1]

    def app(self, low, root, more=()):
        """Every Java file of the app's source sets; the no<console> stand-ins declare the same classes as the consoles' own"""
        files = [f for f in sorted(root.glob('*/java/dev/**/*.java')) if not re.match(r'no|jvmtest', f.relative_to(root).parts[0])] + list(more)
        self.assertGreater(len(files), 100)
        left, end = self.scan(low, files)
        self.assertGreater(int(re.search(r'(\d+) newer than', end).group(1)), 5, 'the platform is not read: ' + end)
        bad = []
        for l in left:
            where, api, call = re.match(r'(.*): (API \d+) (.*)', l).groups()
            if BACKPORTED.fullmatch(call) or (Path(where.rsplit(':', 1)[0]).name, call) in KNOWN:
                continue
            bad.append(f'{Path(where).relative_to(REPO)}: {call} needs {api}, the app installs from API {low}: check Build.VERSION.SDK_INT, or use Compat')
        self.assertEqual(bad, [], '\n'.join(bad))

    def test_app_android_10(self):
        self.app(29, APP, sorted(REPO.glob('android/*lib/project/*/src/main/java/**/*.java')))   # the consoles' own small libraries too

    def test_switch_2_android_12(self):
        self.assertIn('minSdk 31', (REPO / 'android/s2lib/build.gradle').read_text(encoding='utf-8'))
        self.app(31, S2)

    def test_what_counts_as_a_check(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'T.java'
            f.write_text('''import android.os.Build; import android.os.Environment;
class T {
    static final boolean NEW = Build.VERSION.SDK_INT >= 30;
    static boolean fresh() { return Build.VERSION.SDK_INT > 29; }
    static void bad1() { Environment.isExternalStorageManager(); }
    static void bad2() { if (Build.VERSION.SDK_INT >= 29) Environment.isExternalStorageManager(); }
    static void bad3() { if (Build.VERSION.SDK_INT < 30) Environment.isExternalStorageManager(); }
    static void bad4(boolean b) { if (b || Build.VERSION.SDK_INT >= 30) Environment.isExternalStorageManager(); }
    static void bad5() { try { Environment.isExternalStorageManager(); } catch (RuntimeException e) { } }
    static void bad6() { inner6(); if (NEW) inner6(); }
    static void inner6() { Environment.isExternalStorageManager(); }
    static void bad7() { Runnable r = Environment::isExternalStorageManager; }
    static void good1() { if (Build.VERSION.SDK_INT >= 30) Environment.isExternalStorageManager(); }
    static boolean good2() { return Build.VERSION.SDK_INT < Build.VERSION_CODES.R || Environment.isExternalStorageManager(); }
    static void good3() { if (Build.VERSION.SDK_INT < 30) return; Environment.isExternalStorageManager(); }
    static void good4(boolean b) { if (b && NEW) Environment.isExternalStorageManager(); }
    static void good5() { if (!fresh()) { b(); } else Environment.isExternalStorageManager(); }
    static void good6() { try { Environment.isExternalStorageManager(); } catch (RuntimeException | LinkageError e) { } }
    static void b() { if (30 <= Build.VERSION.SDK_INT) inner7(); }
    static void inner7() { new Held(); }
    static class Held { boolean x = Environment.isExternalStorageManager(); }
}
''', encoding='utf-8')
            left, _ = self.scan(29, [f])
        lines = [int(l.split(': API')[0].rsplit(':', 1)[1]) for l in left]
        self.assertEqual(lines, [5, 6, 7, 8, 9, 11, 12], left)


if __name__ == '__main__':
    unittest.main()
