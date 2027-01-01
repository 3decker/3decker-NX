"""3DECKER-NX: restoring saves from the copy made before an update (UpdateRestore.java). On a JVM (UpdateRestoreJvmTest; skipped without a JDK): what a copy holds, everything
and one game, the way back, what is refused with nothing changed, and a process that ends at every change on the storage, its recovery stopped at every step too. From the
sources: every folder a copy is made of can be restored, a stopped restore is finished first in every process, and the texts are in the seven languages."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
NX = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/UpdateRestoreJvmTest.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


def read(n): return (NX / (n + '.java')).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'tmp').mkdir()
            javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-d', d, *(str(NX / (n + '.java')) for n in ('UpdateRestore', 'UpdateSaves', 'SaveStore', 'UserSaveDirs', 'CopyTree')), str(TEST)],
                        check=True, capture_output=True, text=True)
            r = javarun.run(['java', f'-Djava.io.tmpdir={Path(d) / "tmp"}', '-cp', d, 'dev.nxnative.android.UpdateRestoreJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


class Static(unittest.TestCase):
    def test_every_folder_of_a_copy(self):
        ui, core = read('UpdateSavesUi'), read('UpdateRestore')
        known = set(re.findall(r'"([^"]+/)"', core[core.index('String[][] SWITCH'):core.index('Pattern CONSOLE')]))
        console = re.compile(re.search(r'Pattern CONSOLE = Pattern\.compile\("([^"]+)"\)', core).group(1))
        made = set(re.findall(r'new UpdateSaves\.Source\("([^"]+)"', ui)) | {'dolphin/Triforce/', 'switch/folders/', 'switch2/folders/', 'switch2/beside/saves/', 'switch2/beside/saves-test/'}
        made |= {'gba/' + m for m in re.findall(r'd\.getName\(\) \+ "/(\w+/)"', ui)}
        made |= {'ps2/' + d + '/' for d in re.findall(r'"([^"]+)"', re.search(r'for \(String d : new String\[\] \{("saves", "states", "resume", "system/[^}]*)\}', ui).group(1))}
        self.assertGreater(len(made), 20)
        for m in made: self.assertTrue(m in known or console.fullmatch(m + 'x'), m)

    def test_first_in_every_process(self):
        app = read('NxApp')
        start = app[app.index('void attachBaseContext('):app.index('public void onCreate()')]
        self.assertIn('UpdateRestoreUi.atStart(this);', start)
        self.assertLess(start.index('UpdateRestoreUi.atStart(this)'), start.index('ConsoleDrivers.atStart(this)'))   # before an emulator's own start
        self.assertIn('if (getPackageName().equals(Application.getProcessName())) UpdateRestoreUi.tidy(this);', app)

    def test_no_game_opens_a_save_half_restored(self):
        """Every start of a game asks first, before its intent; a console's own list of games does not (Dolphin's, Cemu's, Azahar's, the Switch 2 side's)"""
        for f, sign, start in (('MainActivity', 'void startWithDriver(Game g, ProgramSwitchActivity.Handoff switched)', 'new Intent(this, GameActivity.class)'),
                               ('FrontendLaunch', 'private void play(Game g)', 'new Intent(this, GameActivity.class)'), ('FrontendLaunch', 'private boolean switch2(', 'card.start(this)'),
                               ('OtherGames', 'static android.app.Dialog start(Activity a, Game g, int flags)', 'new Intent()')):
            s = read(f)
            s = s[s.index(sign):]
            self.assertLess(s.index('UpdateRestoreUi.holds('), s.index(start), f)
        for f in ('AllGamesActivity', 'ConsolesSheet', 'HomeFront', 'ShortcutLaunch'):
            s = read(f)
            for m in re.finditer(r'startActivity\((?:it\.s2|g|e\.s2)\.start\(|handOn\(game\.start\(', s): self.assertIn('UpdateRestoreUi.holds(', s[max(0, m.start() - 260):m.start()], f)

    def test_nothing_deletes_a_copy(self):
        core, ui = read('UpdateRestore'), read('UpdateRestoreUi')
        self.assertNotRegex(ui, r'\.delete\(|deleteTree|UpdateSaves\.(run|update|extra)')
        self.assertNotRegex(core, r'UpdateSaves\.(run|update|extra)\(')
        self.assertIn('new File(UpdateSavesUi.folder(c), "before-restore")', ui)   # apart from the three that an update keeps
        self.assertIn('if (UpdateRestoreUi.running)', read('UpdateSavesUi'))

    def test_texts(self):
        src = read('UpdateRestoreUi')
        said = {m for m in re.findall(r'"([A-Z{](?:[^"\\]|\\.)*[a-z.?}](?:[^"\\]|\\.)*)"', src) if ' ' in m}
        said |= {'Version {}, {}. Tap to restore it or save it somewhere else', 'Made before a restore. They stay until you uninstall the app or clear its data.'}
        self.assertGreater(len(said), 28)
        for lang in ('ar', 'es', 'fr', 'id', 'ko', 'pt', 'th'):
            rows = {l.split('\t', 1)[0] for l in (I18N / (lang + '.tsv')).read_text(encoding='utf-8').splitlines() if '\t' in l}
            self.assertEqual({s for s in said if s not in rows}, set(), lang)


if __name__ == '__main__':
    unittest.main()
