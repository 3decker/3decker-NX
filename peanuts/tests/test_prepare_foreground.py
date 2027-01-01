"""A preparation longer than 6 hours is not cut (PrepareForeground.java): Android 15 and later stop a dataSync service after 6 hours a day, so the services that prepare a game run
as specialUse from Android 14 on and as dataSync before it, and where Android refuses the new type they start as before. The chosen type per Android version on the JVM, and what
the two manifests (and the Switch 2 module's generated one) declare. Skipped without a JDK."""
import os
import re
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun   # noqa: E402

A = '{http://schemas.android.com/apk/res/android}'
S1, S2 = REPO / 'android/app/src', REPO / 's2/android/app/src'
SOURCES = {S1 / 'main/java/dev/peanuts/build/PrepareForeground.java': 'dev.peanuts.build', S2 / 'ondevice/java/dev/nxnative/android/PrepareForeground.java': 'dev.nxnative.android'}
SPECIAL, PROPERTY = 'android.permission.FOREGROUND_SERVICE_SPECIAL_USE', 'android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE'
MAIN = '''package %s;
import java.util.*;
public class T {
    static void is(Object a, Object b) { if (!Objects.equals(a, b)) throw new AssertionError(a + " is not " + b); }
    public static void main(String[] x) {
        int sync = 1, special = 1073741824;
        for (int sdk = 29; sdk <= 37; sdk++) is(PrepareForeground.type(sdk), sdk < 34 ? sync : special);
        for (int sdk : new int[] {29, 33, 34, 35, 36}) {
            List<Integer> asked = new ArrayList<>();
            is(PrepareForeground.start(sdk, asked::add), null);   // granted: asked once
            is(asked, List.of(sdk < 34 ? sync : special));
        }
        List<Integer> asked = new ArrayList<>();   // the new type refused: as before, and the reason for the log
        RuntimeException why = PrepareForeground.start(35, t -> { asked.add(t); if (t == special) throw new SecurityException("no specialUse"); });
        is(asked, List.of(special, sync)); is(why.getMessage(), "no specialUse");
        for (int sdk : new int[] {33, 35}) {   // both refused (a start from the background): the caller is told, and pauses the job
            asked.clear(); boolean threw = false;
            try { PrepareForeground.start(sdk, t -> { asked.add(t); throw new IllegalStateException("background"); }); } catch (IllegalStateException e) { threw = true; is(e.getSuppressed().length, sdk < 34 ? 0 : 1); }
            is(threw, true); is(asked.size(), sdk < 34 ? 1 : 2);
        }
        System.out.println("ok");
    }
}
'''


def services(root): return {s.get(A + 'name'): s for s in root.iter('service')}


class PrepareForeground(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_type_per_android_version(self):
        for src, pkg in SOURCES.items():
            with self.subTest(pkg), tempfile.TemporaryDirectory() as t:
                (Path(t) / 'T.java').write_text(MAIN % pkg, encoding='utf-8')
                javarun.run(['javac', '-Xlint:all', '-Werror', '-d', t, str(src), str(Path(t) / 'T.java')], check=True)
                self.assertEqual(javarun.check_output(['java', '-cp', t, pkg + '.T'], text=True).strip(), 'ok')

    def declared(self, root, names, others):
        self.assertEqual([p.get(A + 'name') for p in root.iter('uses-permission')].count(SPECIAL), 1)
        have = services(root)
        for n in names:
            self.assertEqual(have[n].get(A + 'foregroundServiceType'), 'dataSync|specialUse', n)   # both: Android 13 and older, and the second try
            self.assertEqual(have[n].get(A + 'exported'), 'false', n)
            why = [p.get(A + 'value') for p in have[n].iter('property') if p.get(A + 'name') == PROPERTY]
            self.assertEqual(len(why), 1, n); self.assertGreater(len(why[0]), 40, n)
        for n in others: self.assertEqual(have[n].get(A + 'foregroundServiceType'), 'dataSync', n)   # short work keeps its type
        self.assertEqual({n for n, s in have.items() if 'specialUse' in (s.get(A + 'foregroundServiceType') or '')}, set(names))

    def test_manifests(self):
        self.declared(ET.parse(S1 / 'ondevice/AndroidManifest.xml').getroot(), ['.PackService', 'dev.peanuts.build.BuildService', 'dev.peanuts.build.ModBuildService'], ['dev.peanuts.mods.ModImportHold'])
        self.declared(ET.parse(S2 / 'ondevice/AndroidManifest.xml').getroot(), ['.PackService'], ['.LayerService', '.Job$ModBuildService'])

    def test_switch_2_module_keeps_it(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('import_s2', REPO / 'android/s2lib/import_s2.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        root = ET.fromstring(m.manifest(S2 / 'main/AndroidManifest.xml', S2 / 'ondevice/AndroidManifest.xml', {}).encode())
        self.declared(root, ['dev.nxnative.android.s2.PackService'], ['dev.nxnative.android.s2.LayerService'])

    def test_services_use_it(self):
        for p in (S1 / 'ondevice/java/dev/nxnative/android/PackService.java', S1 / 'main/java/dev/peanuts/build/BuildService.java', S1 / 'main/java/dev/peanuts/build/ModBuildService.java',
                  S2 / 'ondevice/java/dev/nxnative/android/PackService.java'):
            t = p.read_text(encoding='utf-8'); code = re.sub(r'//[^\n]*|/\*.*?\*/', '', t, flags=re.S)
            self.assertNotIn('FOREGROUND_SERVICE_TYPE_DATA_SYNC', code, p.name)
            self.assertEqual(len(re.findall(r'PrepareForeground\.start\(', code)), 1, p.name)
            self.assertIn('public void onTimeout(int startId, int fgsType)', code, p.name)   # still there for the second try's dataSync
            self.assertIn('ACTION_CANCEL' if p.name == 'ModBuildService.java' else 'ACTION_PAUSE', code, p.name)   # the notification's button


if __name__ == '__main__': unittest.main()
