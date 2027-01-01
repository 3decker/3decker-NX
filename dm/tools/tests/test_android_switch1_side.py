"""3DECKER-NX: a Switch 1 game on the Switch 2 side's list, whose profile is on the Switch 1 side: its page says so once and hands the same file over
(GameSettings.switch1Card, S2Hooks.switch1Profile). Also: a file picked with the system picker keeps its read permission while either side plays from it
(PickedNup.forget), and a save backup made on the Switch 2 side is restored by the Switch 1 side's SaveStore, as the notice tells the player (on the JVM, each side's own
classes in a process of its own). Skipped without a JDK (the JVM half)."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun

REPO = Path(__file__).resolve().parents[3]
APP = REPO / 'android/app/src/main/java/dev/nxnative/android'
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'
BACKUP = """package dev.nxnative.android;
import java.io.File;
public final class Carry {
    public static void main(String[] a) throws Exception {
        File d = new File(a[0]);
        System.out.println(SaveStore.backup(new File(d, "two/0100"), new File(d, "save-backups/0100"), "20270101-000000").dir);
    }
}
"""
RESTORE = """package dev.nxnative.android;
import java.io.*;
import java.util.*;
public final class Carry {
    public static void main(String[] a) throws Exception {
        File d = new File(a[0]), stage = new File(d, "stage");
        List<SaveStore.Backup> l = SaveStore.list(new File(d, "save-backups/0100"));
        if (l.size() != 1) throw new AssertionError("listed " + l.size());
        File zip = new File(d, "save.zip");
        try (OutputStream o = new FileOutputStream(zip)) { SaveZip.write(l.get(0).dir, o); }
        stage.mkdirs();
        try (InputStream in = new FileInputStream(zip)) { SaveZip.unpack(in, stage); }
        SaveStore.restore(SaveZip.importRoot(stage), new File(d, "one/0100"), new File(d, "own"), "20270101-000001");
        SaveStore.restore(l.get(0).dir, new File(d, "listed/0100"), new File(d, "own2"), "20270101-000002");
    }
}
"""
STUB = """package dev.nxnative.android;
public final class BuildConfig {
    public static final String NX_PROFILES = "", NX_DMSH_VK_CHAIN = "", NX_DMSH_VK_ABI = "", NX_DMSH_VK_ABI_COMPAT = "", VERSION_NAME = "";
}
"""


def read(p): return p.read_text(encoding='utf-8')


def method(t, head):
    t = t[t.index(head):]
    return t[:t.index('\n    }\n')]


class Switch1Side(unittest.TestCase):
    def test_hooks(self):
        s2, hooks = read(APP / 'S2.java'), read(S2 / 'S2Hooks.java')
        for f in ('switch1Profile', 'switch1Picked'):
            self.assertIn(f'getField("{f}").set(null, ', s2)
            self.assertRegex(hooks, rf'public static volatile [^;]* {f};')
        self.assertIn('if (g.titleId.equalsIgnoreCase(id)) return null;', method(s2, 'static String switch1Profile('))   # on that side already: nothing to say
        self.assertIn('!TitleProbe.switch1Only(titleId) || Profile.curated(titleId) != null', method(hooks, 'static String switch1Profile('))   # Editions, and what runs here by a profile

    def test_card(self):
        t = read(S2 / 'GameSettings.java')
        self.assertIn('if (shared && !searching) switch1Card(a, content, g, again);', t)
        card = method(t, 'private static void switch1Card(')
        self.assertIn('if (Prefs.switch1Hidden(a, g.titleId)', card)
        self.assertIn('Prefs.hideSwitch1(a, g.titleId)', card)
        self.assertIn('a.toSwitch1(game, picked == null ? null : android.net.Uri.parse(picked), g.titleId)', card)
        for word in ('delete(', 'Game.remove', 'Game.put', 'SaveStore.restore', 'SaveStore.backup'):   # it only says and hands over
            self.assertNotIn(word, card)

    def test_picked_file_keeps_its_permission(self):
        one, two = method(read(APP / 'PickedNup.java'), 'static void forget('), method(read(S2 / 'PickedNup.java'), 'static void forget(')
        self.assertLess(one.index('if (S2.picked(c, k)) return;'), one.index('releasePersistableUriPermission'))
        self.assertLess(two.index('other.test(c, k)'), two.index('releasePersistableUriPermission'))
        self.assertIn('getSharedPreferences("s2_games"', method(read(APP / 'S2.java'), 'static boolean picked('))
        keys = [method(read(d / 'PickedPath.java'), 'static String key(') for d in (APP, S2)]
        self.assertEqual(keys[0], keys[1])   # one key for one document on both sides

    def test_texts(self):
        src = read(S2 / 'GameSettings.java') + read(S2 / 'S2Hooks.java')
        card = method(src, 'private static void switch1Card(')
        said = re.findall(r'S2Hooks\.t\(a, "([^"]+)"\)', card) + ['Its profile there is for version {}.']
        self.assertIn('"Its profile there is for version " + versions + "."', src)
        self.assertEqual(len(said), 6)
        for lang in ('ar', 'es', 'fr', 'id', 'ko', 'pt', 'th'):
            rows = dict(l.split('\t', 1) for l in read(I18N / (lang + '.tsv')).splitlines() if '\t' in l)
            for en in said:
                self.assertTrue(rows.get(en), (lang, en))
                self.assertEqual(rows[en].count('{}'), en.count('{}'), (lang, en))

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_save_carries_over(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for n, b in (('two/0100/slot0/data.bin', b'\x01\x02' * 5000), ('two/0100/options', b'o'), ('two/0100_device/common', b'dev')):
                (d / n).parent.mkdir(parents=True, exist_ok=True)
                (d / n).write_bytes(b)
            for side, src, main in (('s2', S2, BACKUP), ('s1', APP, RESTORE)):
                (d / side / 'src').mkdir(parents=True)
                (d / side / 'src/Carry.java').write_text(main, encoding='utf-8')
                (d / side / 'src/BuildConfig.java').write_text(STUB, encoding='utf-8')
                r = javarun.run(['javac', '-proc:none', '-nowarn', '-d', str(d / side / 'out'), '-sourcepath', str(src.parents[2]), str(d / side / 'src/Carry.java'), str(d / side / 'src/BuildConfig.java')], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = javarun.run(['java', '-cp', str(d / side / 'out'), 'dev.nxnative.android.Carry', str(d)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            for to in ('one', 'listed'):
                self.assertEqual((d / to / '0100/slot0/data.bin').read_bytes(), b'\x01\x02' * 5000)
                self.assertEqual((d / to / '0100/options').read_bytes(), b'o')
                self.assertEqual((d / to / '0100_device/common').read_bytes(), b'dev')
            self.assertEqual((d / 'two/0100/options').read_bytes(), b'o')   # the save here stays


if __name__ == '__main__':
    unittest.main()
