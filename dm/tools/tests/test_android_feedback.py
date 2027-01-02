"""The app's Send a report (Feedback.java): no paths, file names, e-mail or addresses in a report; the report's lines read back; a link GitHub accepts. The
reports repository's tools/weekly.py reads the same "key: value" lines. Skipped without a JDK."""
import shutil
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android/Feedback.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/FeedbackJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Reports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='feedback_'))
        javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.tmp / 'classes'), str(SRC), str(SRC.with_name('SendOnce.java')), str(SRC.with_name('NewLines.java')), str(SRC.with_name('GpuStop.java')), str(SRC.with_name('ExitNotice.java')), str(TEST)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_java(self, *args):
        r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-Dsun.stdout.encoding=UTF-8', '-Dfile.encoding=UTF-8', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.FeedbackJvmTest', *args],
                           capture_output=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        return [l.split('\t', 1) for l in r.stdout.splitlines()]

    def scrub(self, s): return self.run_java(s)[0][1]

    def test_paths_and_files_go(self):
        self.assertEqual(self.scrub('crashed reading /storage/emulated/0/Download/Games/Some Game [0100ABC][v0].nsp at 0x7f'), 'crashed reading <path><file> at 0x7f')
        self.assertEqual(self.scrub('open C:\\Users\\someone\\games\\x.xci failed'), 'open <path> failed')
        self.assertEqual(self.scrub('Some Game & More [01006D0017F7A000][USA][v0][Base](eShop).nsp'), '<file>')
        self.assertEqual(self.scrub('content://com.android.externalstorage/tree/primary%3AGames'), '<path>')
        self.assertEqual(self.scrub('mail me someone@example.com'), 'mail me <mail>')
        for x in ('nup', 'gba', 'gbc', 'gb', 'nds', 'z64', 'n64', 'v64', 'gcz', 'wia', 'wad', 'wud', 'wuhb', '3dsx', 'z3dsx', 'srm'):   # every console's files, spaces and all
            self.assertEqual(self.scrub(f'open /storage/emulated/0/My Own Game.{x} failed'), 'open <path><file> failed', x)
        for ip in ('fe80::1c2d:3eff:fe4f:5a6b', '2001:db8:85a3::8a2e:370:7334', 'fd12:3456:789a:1::1'):
            self.assertEqual(self.scrub(f'peer {ip} left'), 'peer <address> left')
        for t in ('at 12:34:56', 'on 2026:12:23', 'frame 2048: 16.6 ms', 'main+0x2f00:0x10', 'std::abs', '12 GB free, 1.5 gba',
                  'game_version: 1.0.26.0', 'game versions: update 2228224 (1.0.26.0); runs 2228224 (1.0.26.0)', 'pack: made for version 2228224 (1.0.26.0), builds'):   # not addresses, not files
            self.assertEqual(self.scrub(t), t)

    def test_facts_stay(self):
        self.assertEqual(self.scrub('SIGSEGV in libnxhost.so at pc 1234'), 'SIGSEGV in libnxhost.so at pc 1234')
        self.assertEqual(self.scrub('Adreno 750, Turnip (27.0.0-R2)'), 'Adreno 750, Turnip (27.0.0-R2)')
        t = '[dm] last reads of game files, the newest first: Mobj_Item.bfres +0 0x12000, pakchunk0-Switch.pak +0x41a2b000 0x10000'   # dm/host/fs_reads.h
        self.assertEqual(self.scrub(t), t)   # the game's own names are not the player's files; the line stays on the phone by its kind (logparts below)
        self.assertNotIn('Some', self.scrub(t.replace('Mobj_Item.bfres', 'Some.zip')))   # a name like a player's file goes, as in any line

    def test_report_link_and_ram(self):
        out = dict(self.run_java())
        import json
        sent = json.loads(out['send'])
        self.assertEqual(sent, {'kind': 'works', 'title': '[Works] "Q"', 'report': 'format: 1\nk: v', 'what': 'line one\\ <path>'}, 'Send: valid JSON, notes scrubbed')
        self.assertEqual(out['parsed'], '{format=1, category=performance, rating=4, game=Game (0100000000000001), gpu=Adreno 750, settings=Resolution: 1x; Upscaler: SGSR 1}')
        self.assertEqual(out['title'], '[Performance] Game \u00b7 Adreno 750 \u00b7 System driver \u00b7 \u2605\u2605\u2605\u2605')
        self.assertEqual(out['long'], 'true true')
        self.assertEqual(out['ram'], '8 12')
        self.assertEqual(out['version'], 'format: 1|category: performance|game_version: 1.0.26.0|driver: peer <address>')   # report #1129
        self.assertEqual(out['words'], 'Probé otra copia, el archivo FIFA 23 <file> solamente, no deja <path> <file> y <mail>')   # report #128: not "copia,<file> solamente"


    def test_log_excerpt(self):
        out = dict(self.run_java())
        self.assertEqual(out['logx'], ' '.join(['true'] * 11))
        self.assertEqual(out['sendlog'], 'true')
        self.assertEqual(out['logpre'], ' '.join(['true'] * 8))   # the lines before a crash and its [RED] lines, past a long thread dump
        self.assertEqual(out['logonce'], ' '.join(['true'] * 8))   # the sound stream's line from the start of the game (reports #969 to #1075 lost it)
        self.assertEqual(out['logstart'], '1' * 16 + ' [nxlaunch] this start: mods on, cheats on (3) | [nxlaunch] this start: mods off, cheats off | [nxlaunch] this start: mods on, cheats off | [nxlaunch] this start: mods off, cheats on (1)')
        self.assertEqual(out['logdriver'], ' '.join(['true'] * 6))   # the driver that really ran (vka_dev.c's line): one line, one of the 13 new technical lines
        self.assertEqual(out['logtrace'], ' '.join(['true'] * 7))   # a GPU hang's submission list (reports #1126, #1130) does not fill the excerpt
        self.assertEqual(out['loghang'], '13' + ' true' * 7)   # a GPU hang's lines on what the GPU was doing: 13 at most
        self.assertEqual(out['lognew'], '13' + ' true' * 9)   # every kind of line the engine writes since 2.0.5, together: the same 13
        self.assertEqual(out['logcopies'], 'true true')   # the pace cost line's new numbers stay on the phone unless logKinds has their word
        self.assertEqual(out['logimage'], ' '.join(['true'] * 10))   # which copies a game makes, which OpenGL shader is refused: not sent unless logKinds has "image", then inside the 13
        self.assertEqual(out['logsteps'], 'true true true true')   # the steps the GPU was at at a hang (DM_VK_BREADCRUMB): on the phone only, unless logKinds has their word
        self.assertEqual(out['logcrash'], ' '.join(['true'] * 6))   # what the GPU was doing at a crash, a missing shader's second line: on the phone only, unless logKinds has steps, shaders
        self.assertEqual(out['logdispatches'], 'true true true true')   # the dispatches a game recorded that did not run (vka_dispmiss.h): on the phone only; what went before goes
        self.assertEqual(out['logpasses'], 'true true true true')   # the passes opened again on the same targets (vka_rp_bar_stats): on the phone only; the replay's other counts go
        self.assertEqual(out['logperms'], ' '.join(['true'] * 4))   # a refused save file's mode and owner: on the phone only
        self.assertEqual(out['logparts'], ' '.join(['true'] * 8))   # the draws render conditions left out, a texture over a longer one's start: on the phone only, unless logKinds has parts; the files read last before a crash: the same, reads
        self.assertEqual(out['loghid'], ' '.join(['true'] * 5))   # the names of the controller calls the host does not take over: on the phone only, unless logKinds has hid
        self.assertEqual(out['logsticks'], ' '.join(['true'] * 4))   # how often a controller's sticks report: on the phone only, unless logKinds has sticks
        self.assertEqual(out['logbuild'], ' '.join(['true'] * 5))   # how many shaders Prepare refused, which module it did not compare: on the phone only, unless logKinds has build
        self.assertEqual(out['logwaits'], ' '.join(['true'] * 5))   # what the threads wait for once no picture comes: on the phone only, unless logKinds has waits
        self.assertEqual(out['logkinds'], ' '.join(['true'] * 7))   # Feedback.logKinds: a kind taken out stays on the phone, the others go
        self.assertEqual(out['logspam'], ' '.join(['true'] * 11))   # a repeated block of six (report #65) as one copy and a count; the useful lines kept

    def test_the_start_says_its_mods_and_cheats(self):
        """from what the host got (the mods that this start takes, the last DM_CHEATS line), first after the start: a game that stops at once has it too"""
        game = (REPO / 'android/app/src/main/java/dev/nxnative/android/GameActivity.java').read_text(encoding='utf-8')
        at = [game.index(t) for t in ('String noNames = dev.peanuts.mods.ModRuntime.missingFilesEnv(modHome, id, packDir);', '            env.addAll(user);\n', 'kv.startsWith("DM_CHEATS=")) cheatsGiven',
                                      'Feedback.startLine(noNames != null, ', 'int r = Native.start(args', 'if (r == 0) Native.note(startLine);')]
        self.assertEqual(at, sorted(at)); self.assertNotIn('Native.note(', game[at[4]:at[5]])

    def test_the_games_own_missing_files(self):
        """3DECKER-NX: the names of the game's own files that it did not find (the host's line, fs_missing.h), in a line of their own; nothing else with them, even from a changed log"""
        out = dict(self.run_java())
        self.assertTrue(out['missing'].endswith('|missing_files: romfs:/Paks/pak chunk7.ucas | dlc:/a.bin'), out['missing'])
        self.assertEqual(out['missinglog'], ' '.join(['true'] * 5))
        self.assertEqual(out['missingbad'], f"romfs:/{'a' * 88} | romfs:/1 | romfs:/2 | romfs:/3 | dlc:/4")
        self.assertEqual((out['missingrep'], out['missingnone']), ('false', 'null null'))

    def test_continues_an_earlier_report(self):
        """A report may continue an earlier one: its number typed as 311 or #311 (0: none typed, -1: not a number), sent as "continues" only when there is one"""
        out = dict(self.run_java())
        self.assertEqual(out['sendcont'], 'true true')

    def test_build_log_carries_the_failed_steps_log(self):
        """Report #217: a build report's log carries the end of the failed step's own log (logs/rewrite.log) with its traceback, cleaned; not for a run log,
        another step without its log, or a newest run that did not fail"""
        out = dict(self.run_java())
        self.assertEqual(out['steplog'], ' '.join(['true'] * 14))
        self.assertEqual(out['stepnone'], 'true true true')
        self.assertEqual(out['stepcrash'], ' '.join(['true'] * 5))
        self.assertEqual(out['steppaused'], 'true')
        self.assertEqual(out['stepmem'], 'true true true')   # report #724: the split's memory lines, whole

    def test_no_player_name_in_a_report(self):
        """Public reports showed the user name typed in the app (DM_USERS and the account lines), and what was typed in a game's keyboard"""
        out = dict(self.run_java())
        self.assertEqual(out['names'].split('|'), [
            '[nxlaunch] env DM_USERS=<name>,<name>', '[nxlaunch] env DM_USER=<hex>', '[nxlaunch] env DM_NICK=<name>',
            '[dm] account: 2 user(s), the game starts with <name> (<hex>)', '[dm] account: user selector: <name> (1 of 2 offered)', '[dm] [RED] account: DM_USERS entry <name>',
            "[dm] swkbd: title 'Name?' initial <name> limit 10 min 1 \u2192 OK <name>", '[dm] swkbd: inline keyboard 0x7f \u2192 OK <name>',
            '[dm] swkbd: the game\'s text check refused <name> (result 1): "no"', '[dm] mp: node 2 joins (<name>, LocalCommunicationVersion 3) as x',
            '[ 1.0] Config <Info> WebService.x_username: <name>', 'called, username=<name>, uuid=1', '[dm] account: 2 user(s), the game starts with user 2 (<hex>)', '[dm] the end'])
        self.assertEqual(out['namesame'], 'true')

    def test_figures_of_an_earlier_session(self):
        """Report #518: its own run, a later run, a file of before the log's name was kept (its own run, a later one), no log left"""
        self.assertEqual(dict(self.run_java())['ofrun'], 'true false true false true')

    def test_marks(self):
        self.assertEqual(dict(self.run_java())['logmarks'], ' '.join(['true'] * 5))
        src = (REPO / 'android/app/src/main/java/dev/nxnative/android/FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertIn('Feedback.marks(log)', src)
        self.assertIn('"Marks in this log: {}"', src)

    def test_one_send_at_a_time(self):
        """Reports #512 and #513: the same report twice, 5 seconds apart"""
        out = dict(self.run_java())
        self.assertEqual(out['once'], 'true false true false')
        self.assertEqual(out['again'], 'true')

    def test_the_importers_reason_stays(self):
        """Report #470: the line that says why an import stopped was taken for a key's, as it names an NCA (32 hex digits) and title.keys"""
        self.assertEqual(dict(self.run_java())['ncaline'], ' '.join(['true'] * 5))


class StaticWiring(unittest.TestCase):
    def test_the_phones_own_report_is_offered(self):
        src = (REPO / 'android/app/src/main/java/dev/nxnative/android/FeedbackFlow.java').read_text(encoding='utf-8')
        self.assertIn('ReportList.earlier(FollowUp.kept(a), tid.group(1), k.key)', src)
        self.assertIn('attach.isChecked() ? sent : null, cont[0]); };', src)
        self.assertEqual(src.count('cont), got0, body0)'), 3, 'every retry of the send keeps the number')

    def test_every_form_sends_once(self):
        d = REPO / 'android/app/src/main/java/dev/nxnative/android'
        for f in ('FeedbackFlow', 'OtherEmuReport', 'AskDevForm', 'FollowUp'):
            src = (d / f'{f}.java').read_text(encoding='utf-8')
            self.assertIn('if (!SendOnce.begin(once)) return;', src, f)
            self.assertIn('SendOnce.end(once);', src, f)
            self.assertIn('setFixedLengthStreamingMode(bytes.length)', src, f)

    def test_the_figures_are_of_the_run_whose_log_goes(self):
        """Report #518: 20 minutes and 27 fps of an earlier session beside a log of 40 s"""
        d = REPO / 'android/app/src/main/java/dev/nxnative/android'
        self.assertIn('last = SessionStats.readNewest(', (d / 'FeedbackFlow.java').read_text(encoding='utf-8'))

    """The places that attach a build's log: a build report (FeedbackFlow) and the answer to a question about one (FollowUp, which remembers the category)"""
    def test_followup_offers_the_build_log(self):
        src = (REPO / 'android/app/src/main/java/dev/nxnative/android/FollowUp.java').read_text(encoding='utf-8')
        self.assertIn('ReportList.line(n, key, report)', src)
        self.assertIn('FeedbackFlow.buildLog(a, tid)', src)
        self.assertIn('it.category = f.length > 3 ? f[3] : null;', src)

    def test_pack_android_keeps_the_traceback(self):
        src = (REPO / 'scripts/pack_android.py').read_text(encoding='utf-8')
        self.assertNotIn("splitlines()[-20:]", src)
        self.assertIn("+ '\\n' + '\\n'.join(log_tail(log)))", src)   # rewrite_stopped: the reason, then the log's end


if __name__ == '__main__':
    unittest.main()
