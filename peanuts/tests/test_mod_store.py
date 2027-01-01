"""ModStore's enable/order/remove contract (DESIGN-MODS.md "Mods"): plain-Java, javac/java only, same pattern as test_runtime_shader_map.py."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.append(str(_Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'android/app/src/main/java/dev/peanuts/mods/ModStore.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ModStoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='mod_store_')
        cls.root = Path(cls.tmp.name)
        cls.classes = cls.root / 'classes'
        cls.classes.mkdir()
        runner = cls.root / 'ModStoreTest.java'
        runner.write_text('''package dev.peanuts.mods;
import java.io.File;
import java.util.List;
public final class ModStoreTest {
    public static void main(String[] args) throws Exception {
        File modsRoot = new File(args[0]);
        String titleId = args[1];
        String cmd = args[2];
        switch (cmd) {
            case "make": {
                // make <modsRoot> <titleId> <name> <kind> <enabled>
                File dir = new File(ModStore.gameDir(modsRoot, titleId), args[3]);
                dir.mkdirs();
                File romfs = new File(dir, "romfs");
                romfs.mkdirs();
                new File(romfs, "placeholder.bin").createNewFile();
                if ("code".equals(args[4])) {
                    new File(dir, "exefs").mkdirs();
                    new File(new File(dir, "exefs"), "main").createNewFile();
                }
                ModStore.Mod m = new ModStore.Mod(dir);
                m.name = args[3]; m.version = "1"; m.enabled = Boolean.parseBoolean(args[5]);
                m.order = ModStore.list(modsRoot, titleId).size();
                m.kind = args[4];
                ModStore.save(m);
                break;
            }
            case "list": {
                for (ModStore.Mod m : ModStore.list(modsRoot, titleId))
                    System.out.println(m.dir.getName() + " " + m.order + " " + m.enabled + " " + m.kind);
                break;
            }
            case "setEnabled": ModStore.setEnabled(modsRoot, titleId, args[3], Boolean.parseBoolean(args[4])); break;
            case "remove": ModStore.remove(modsRoot, titleId, args[3]); break;
            case "needsBuild": System.out.println(ModStore.needsBuild(ModStore.list(modsRoot, titleId))); break;
            case "overlay": {
                List<File> dirs = ModStore.enabledRomfsDirs(ModStore.list(modsRoot, titleId));
                StringBuilder b = new StringBuilder();
                for (File f : dirs) { if (b.length() > 0) b.append(':'); b.append(f.getParentFile().getName()); }
                System.out.println(b);
                break;
            }
            case "all": ModStore.setAllEnabled(modsRoot, titleId, Boolean.parseBoolean(args[3])); break;
            case "back": System.out.println(String.join(":", ModStore.comeBack(modsRoot, titleId, ModStore.list(modsRoot, titleId)))); break;
            case "update": System.out.println(ModStore.takePlace(modsRoot, titleId, args[3], args[4], args[5], null)); break;
            case "freeName": System.out.println(ModStore.freeName(modsRoot, titleId, args[3])); break;
            default: throw new IllegalArgumentException(cmd);
        }
    }
}
''', encoding='utf-8', newline='')
        javarun.run(['javac', '-d', str(cls.classes), str(SRC), str(runner)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.mods_root = Path(tempfile.mkdtemp(dir=self.root, prefix='mods_'))
        self.title = '0100000000000000'

    def run_cmd(self, *args):
        r = javarun.run(['java', '-cp', str(self.classes), 'dev.peanuts.mods.ModStoreTest',
                             str(self.mods_root), self.title, *args], check=True, capture_output=True, text=True)
        return r.stdout.strip()

    def test_order_and_priority_after_import(self):
        self.run_cmd('make', 'Alpha', 'files', 'true')
        self.run_cmd('make', 'Beta', 'files', 'true')
        self.run_cmd('make', 'Gamma', 'files', 'false')
        lines = self.run_cmd('list').splitlines()
        self.assertEqual(lines, ['Alpha 0 true files', 'Beta 1 true files', 'Gamma 2 false files'])
        # First-enabled-wins order: Alpha then Beta (Gamma disabled, not in the overlay list)
        self.assertEqual(self.run_cmd('overlay'), 'Alpha:Beta')

    def test_disable_removes_from_overlay_but_keeps_order_slot(self):
        self.run_cmd('make', 'Alpha', 'files', 'true')
        self.run_cmd('make', 'Beta', 'files', 'true')
        self.run_cmd('setEnabled', 'Alpha', 'false')
        self.assertEqual(self.run_cmd('overlay'), 'Beta')
        self.assertEqual(self.run_cmd('list').splitlines(), ['Alpha 0 false files', 'Beta 1 true files'])

    def test_remove_deletes_the_folder_and_renumbers_the_rest(self):
        self.run_cmd('make', 'Alpha', 'files', 'true')
        self.run_cmd('make', 'Beta', 'files', 'true')
        self.run_cmd('make', 'Gamma', 'files', 'true')
        self.run_cmd('remove', 'Beta')
        self.assertFalse((self.mods_root / self.title / 'Beta').exists())
        self.assertEqual(self.run_cmd('list').splitlines(), ['Alpha 0 true files', 'Gamma 1 true files'])

    def test_code_mod_needs_build_and_lists_its_romfs(self):
        self.run_cmd('make', 'CodeMod', 'code', 'true')
        self.assertEqual(self.run_cmd('needsBuild'), 'true')
        self.assertEqual(self.run_cmd('overlay'), 'CodeMod')

    def test_disabled_code_mod_does_not_need_build(self):
        self.run_cmd('make', 'CodeMod', 'code', 'false')
        self.assertEqual(self.run_cmd('needsBuild'), 'false')

    # 3DECKER-NX: "All mods"

    def three(self):   # A and C on, B off
        for n, on in (('A', 'true'), ('B', 'false'), ('C', 'true')): self.run_cmd('make', n, 'files', on)

    def on(self):
        return ''.join(sorted(l.split()[0] for l in self.run_cmd('list').splitlines() if l.split()[2] == 'true'))

    def test_all_off_and_on_brings_back_exactly_those(self):
        self.three()
        self.run_cmd('all', 'false')
        self.assertEqual((self.on(), self.run_cmd('back')), ('', 'A:C'))
        self.run_cmd('all', 'false')   # twice: nothing is forgotten
        self.run_cmd('all', 'true')
        self.assertEqual((self.on(), self.run_cmd('back')), ('AC', ''))
        self.assertEqual([p.name for p in self.mods_root.iterdir() if not p.is_dir()], [])
        self.assertEqual(self.run_cmd('list').splitlines(), ['A 0 true files', 'B 1 false files', 'C 2 true files'])   # the order is as it was

    def test_all_on_with_nothing_remembered_turns_every_mod_on(self):
        for n in 'AB': self.run_cmd('make', n, 'files', 'false')
        self.run_cmd('all', 'true')
        self.assertEqual(self.on(), 'AB')

    def test_mod_added_while_all_are_off(self):
        self.three()
        self.run_cmd('all', 'false')
        self.run_cmd('make', 'N', 'files', 'true')   # on, as every install
        self.assertEqual((self.on(), self.run_cmd('back')), ('N', 'A:C'))
        self.run_cmd('all', 'false')
        self.assertEqual(self.run_cmd('back'), 'A:C:N')
        self.run_cmd('all', 'true')
        self.assertEqual(self.on(), 'ACN')

    def test_added_one_off_again_by_hand_keeps_the_rest(self):
        self.three()
        self.run_cmd('all', 'false')
        self.run_cmd('make', 'N', 'files', 'true')
        self.run_cmd('setEnabled', 'N', 'false')
        self.run_cmd('all', 'true')
        self.assertEqual(self.on(), 'AC')

    def test_mod_deleted_while_all_are_off(self):
        self.three()
        self.run_cmd('all', 'false')
        self.run_cmd('remove', 'A')
        self.run_cmd('make', 'A', 'files', 'false')   # another one under the same name is not the one that was on
        self.assertEqual(self.run_cmd('back'), 'C')
        self.run_cmd('all', 'true')
        self.assertEqual(self.on(), 'C')
        self.run_cmd('all', 'false')
        self.run_cmd('remove', 'C')   # all it remembers is gone
        self.assertEqual(self.run_cmd('back'), '')
        self.run_cmd('all', 'true')
        self.assertEqual(self.on(), 'AB')

    def test_one_turned_on_by_hand_is_a_new_choice(self):
        self.three()
        self.run_cmd('all', 'false')
        self.run_cmd('setEnabled', 'B', 'true')
        self.run_cmd('all', 'false')
        self.run_cmd('all', 'true')
        self.assertEqual(self.on(), 'B')

    def test_update_while_all_are_off_comes_back_under_its_new_name(self):
        self.three()
        self.run_cmd('all', 'false')
        self.run_cmd('make', 'New', 'files', 'true')
        self.assertEqual(self.run_cmd('update', 'New', 'A', 'A2'), 'A2')
        self.assertEqual((self.on(), self.run_cmd('back')), ('', 'A2:C'))
        self.run_cmd('all', 'true')
        self.assertEqual({l.split()[0] for l in self.run_cmd('list').splitlines() if 'true' in l}, {'A2', 'C'})

    def test_end_in_the_middle_of_off_loses_none(self):
        self.three()
        self.run_cmd('all', 'false')
        m = next(p for p in self.mods_root.rglob('C/mod.json'))
        m.write_bytes(m.read_bytes().replace(b'"enabled": false', b'"enabled": true'))   # as when it ended before the last manifest
        self.assertEqual((self.on(), self.run_cmd('back')), ('C', 'A'))
        self.run_cmd('all', 'false')
        self.run_cmd('all', 'true')
        self.assertEqual(self.on(), 'AC')

    def test_code_mods_off_ask_first_in_every_list(self):
        src = REPO / 'android/app/src/main/java/dev/peanuts'
        sec = (src / 'settings/ModsSection.java').read_text(encoding='utf-8')
        self.assertIn('if (!on && ModStore.needsBuild(mods)) askOff(', sec)
        self.assertIn('if (!on && m.hasCode()) askOff(', sec)
        self.assertIn('if (!on && m.hasCode() && !sure[0])', (src / 'mods/ModsTab.java').read_text(encoding='utf-8'))
        s2 = (REPO / 's2/android/app/src/main/java/dev/nxnative/android/ModsUi.java').read_text(encoding='utf-8')
        self.assertIn('if (!x && !ModVariant.enabled(a, g).isEmpty()) ask(', s2)
        self.assertIn('if (!x && code) ask(', s2)

    def test_free_name_avoids_collision(self):
        self.run_cmd('make', 'Retexture', 'files', 'true')
        self.assertEqual(self.run_cmd('freeName', 'Retexture'), 'Retexture (2)')
        self.assertEqual(self.run_cmd('freeName', 'Something else'), 'Something else')


if __name__ == '__main__':
    unittest.main()
