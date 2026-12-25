"""A Game Boy, DS or Nintendo 64 game's battery save (RetroSave): never started over when it cannot be read, backed up before a session's first change,
written whole. The class runs on the JVM (skipped without a JDK); the two game screens' use of it is read from the source."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
PKG = 'java/dev/nxnative/android'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def test_rules(self):
        with tempfile.TemporaryDirectory(prefix='retrosave_') as t:
            out, data = Path(t, 'c'), Path(t, 'd')
            out.mkdir(), data.mkdir()
            javarun.run(['javac', '-d', str(out), str(SRC / 'main' / PKG / 'RetroSave.java'), str(SRC / 'jvmtest' / PKG / 'RetroSaveJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.RetroSaveJvmTest', str(data)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_while_the_game_is_played(self):
        """RetroAutosave: every 30 s, only a save that changed and holds still, never an empty, shorter or blank one, nor the one a save state brought"""
        with tempfile.TemporaryDirectory(prefix='retroautosave_') as t:
            out, data = Path(t, 'c'), Path(t, 'd')
            out.mkdir(), data.mkdir()
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(out), str(SRC / 'main' / PKG / 'RetroSave.java'), str(SRC / 'main' / PKG / 'RetroAutosave.java'),
                         str(SRC / 'jvmtest' / PKG / 'RetroAutosaveJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.RetroAutosaveJvmTest', str(data)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Screens(unittest.TestCase):
    def test_written_while_the_game_is_played(self):
        p = (SRC / 'gba' / PKG / 'RetroPlay.java').read_text(encoding='utf-8')
        look = p[p.index('private void lookNow('):]
        look = look[:look.index('\n    }\n')]
        self.assertLess(look.index('files.execute('), look.index('battery.write(now, () -> turn == mine)'), 'the disk is off the screen, picture and sound threads')
        self.assertIn('if (host.playing()) lookNow(false); else auto.still();', p, 'never a look while the game stands still')
        self.assertIn('if (give(state)) { auto.loaded(memory()); return true; }', p, "a state's save memory is not a save of the game")
        self.assertIn('autosaveOff();', p[p.index('void stopped()'):][:120])
        self.assertIn('autosaveOff();', p[p.index('    void close()'):][:60])
        for f in ('gba/' + PKG + '/GbaActivity.java', 'n64/' + PKG + '/N64Activity.java'):
            s = (SRC / f).read_text(encoding='utf-8')
            self.assertIn('play.autosave(battery);', s, f)
            body = s[s.index('private void saveBattery()'):]
            self.assertLess(body.index('play.autosaveOff();'), body.index('battery.write(now)'), f)   # what waits is dropped before the last write
            menu = s[s.index('    private void menu() {'):]
            self.assertLess(menu.index('if (loaded) play.menuOpens();'), menu.index('pauseGame(true);'), f)

    def test_both_screens_use_it(self):
        for f in ('gba/' + PKG + '/GbaActivity.java', 'n64/' + PKG + '/N64Activity.java'):
            s = (SRC / f).read_text(encoding='utf-8')
            self.assertIn('data.setSaveRAMState(battery.bytes());', s, f)
            self.assertIn('view.serializeSRAM(false)', s, f)
            self.assertRegex(s, r'battery\.write\((now|view\.serializeSRAM\(false\))\)', f)
            opened = s.index('battery = RetroSave.open(')
            self.assertIn('return;', s[opened:opened + 700], f)   # an unreadable save stops the start

    def test_ds_copy_is_off_the_main_thread(self):
        s = (SRC / 'gba' / PKG / 'GbaActivity.java').read_text(encoding='utf-8')
        self.assertIn('ndsGame(file, false)', s)
        self.assertEqual(s.count('ndsGame(file, true)'), 1)
        self.assertIn('ndsGame(file, true)', s[s.index('private void ndsCopyThenStart'):s.index('"nds-copy"')])

    def test_games_are_read_off_the_main_thread(self):
        for f, read, thread in (('gba', 'readGame()', '"gb-read"'), ('n64', 'readGame()', '"n64-read"')):
            s = (SRC / f / PKG / ('GbaActivity.java' if f == 'gba' else 'N64Activity.java')).read_text(encoding='utf-8')
            self.assertEqual(s.count('rom = ' + read), 1)
            at = s.index('rom = ' + read)
            self.assertIn('new Thread(', s[at - 300:at], f)
            self.assertIn(thread, s[at:at + 600], f)

    def test_another_n64_game_opens_after_the_open_one(self):
        s = (SRC / 'n64' / PKG / 'N64Activity.java').read_text(encoding='utf-8')
        body = s[s.index('void onNewIntent'):]
        self.assertLess(body.index('saveBattery();'), body.index('GbaRelaunch.SCREEN, N64.SCREEN'))
        self.assertLess(body.index('GbaRelaunch.SCREEN, N64.SCREEN'), body.index('finishAndRemoveTask();'))
        r = (SRC / 'gba' / PKG / 'GbaRelaunch.java').read_text(encoding='utf-8')
        self.assertIn('n64 ? N64.SCREEN : Gba.SCREEN', r)
        self.assertIn('if (n64) process = N64.PROCESS;', r)

    def test_restore_asks_and_never_while_the_game_is_open(self):
        s = (SRC / 'main' / PKG / 'RetroRestore.java').read_text(encoding='utf-8')
        self.assertEqual(s.count('if (playing(a, g)) { closeFirst(a, g); return; }'), 2)   # at the list, and again at Restore
        self.assertLess(s.index('private static void confirm('), s.index('RetroSave.restore(save, backup)'))
        page = (SRC / 'main' / PKG / 'AllGamesActivity.java').read_text(encoding='utf-8')
        self.assertIn('if (RetroRestore.has(this, it.other))', page)


if __name__ == '__main__':
    unittest.main()
