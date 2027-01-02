"""3DECKER-NX: "See everything that is sent" shows the log's text that goes with a report, byte for byte what Send puts in the request (SentLog, SentLogUi), for Switch 1 and Switch 2; and with
the box unticked it says that no log goes."""
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
J = REPO / 'android/app/src/main/java/dev/nxnative/android'
T = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android'


def java(n): return (J / f'{n}.java').read_text(encoding='utf-8')


LOST = '[dm] [RED] vk: GPU hang: a submission returned -4 (the device is lost); fence 9 not reached in 0.0 s\n'
A, B, C = 'ce45db909f0eb71c', '00000000000000a2', '04297aa0af6238f5'
# as vka_crumb_gpu.c and vka_crashgpu.h write them (both engines have the second), and lines that are not theirs
STEPS = (f'[dm] [vk] GPU steps: on (DM_VK_BREADCRUMB=3): the GPU notes each draw\n'
         f'[dm] [RED] vk: GPU steps: the GPU stopped in command buffer 7 (submitted 9, timeline 4711), steps 1 to 90: done up to 3, begun up to 5; 2 command buffers wait after it\n'
         f'[dm] [RED] vk: GPU steps: the last done: step 3, copy_buffer_to_image, 77 regions, the first 640 x 360\n'
         f'[dm] [RED] vk: GPU steps: NOT DONE, the first (the likeliest): step 4, draw indexed, 6001 x 2, in render pass 2 (1920 x 1080), pipeline {A} vs {B} fs {C} (1 colours, the first\'s format 37; depth format 0, stencil 0; 1 samples)\n'
         f'[dm] [RED] vk: GPU steps: begun, not done: step 5, /sdcard/My game/save.nsp of John\n'
         f'[dm] [RED] vk: GPU steps: the last begun: step 5, dispatch of 8 x 8 x 1 groups, pipeline {B} cs {C}\n'
         f'[dm] GPU at crash: timeline done 41, queued 45, reserved 46; 4 handed over and not done; a GPU hang was declared before (its lines are above)\n'
         f'[dm] GPU at crash: its last part of 3: 12 draws, 4 dispatches, 0 clears / copies; last draw vs {A} fs {B}; last dispatch cs {C}; last indirect arguments at 0000004133470000\n')
SENT = ['GPU stop: the last done: copy_buffer_to_image', f'GPU stop: NOT DONE, the first (the likeliest): draw indexed, pipeline {A} vs {B} fs {C}', f'GPU stop: the last begun: dispatch, pipeline {B} cs {C}',
        f'GPU stop: the first work not done, last draw vs {A} fs {B}, last dispatch cs {C}']


class SentLog(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_the_step_where_the_gpu_stopped(self):
        """Only in a game's report and only when its log shows a GPU failure; the kind of step, the hash and the keys, and at most 12 lines. The window shows the same (the next test)"""
        quiet = STEPS.replace('a GPU hang was declared before (its lines are above)', 'no GPU hang declared') + '[dm] [vk] dispatch x: drawing off or the device lost\n'
        many = ''.join(f'[dm] [RED] vk: GPU steps: begun, not done: step {i}, draw, 3 x 1, pipeline {i:016x}\n' for i in range(40)) + f'[dm] [RED] vk: GPU steps: the last begun: step 41, draw, 3 x 1, pipeline {A}\n'
        cases = {'lost': LOST + STEPS, 'late': STEPS + LOST, 'twice': LOST + STEPS + STEPS, 'fine': quiet, 'many': LOST + many, 'none': LOST, 'bad': LOST + f'[dm] GPU steps: the last done: step 1, draw, pipeline {A}ff\n'}
        tmp = Path(tempfile.mkdtemp(prefix='stop_'))
        try:
            javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-implicit:class', '-sourcepath', str(J.parents[2]), '-encoding', 'UTF-8', '-d', str(tmp / 'c'), str(J / 'Feedback.java'), str(T / 'GpuStopJvmTest.java')], check=True)
            got = {}
            for name, text in cases.items():
                f = tmp / f'{name}.log'; f.write_bytes(('[nxlaunch] build 1\n' + text).encode('utf-8'))
                javarun.run(['java', '-Dfile.encoding=UTF-8', '-cp', str(tmp / 'c'), 'dev.nxnative.android.GpuStopJvmTest', str(f), str(tmp / 'report'), str(tmp / 'question')], check=True)
                got[name] = (tmp / 'report').read_text(encoding='utf-8')
                for t in (got[name], (tmp / 'question').read_text(encoding='utf-8')):
                    for never in ('GPU steps', 'GPU at crash', '6001', '4711', '77 regions', '0000004133470000', 'My game', 'John', 'save.nsp'): self.assertNotIn(never, t, name)
                self.assertNotIn('GPU stop', (tmp / 'question').read_text(encoding='utf-8'), name)   # a question to the developer
        finally: shutil.rmtree(tmp, ignore_errors=True)
        stops = {n: [l for l in t.split('\n') if 'GPU stop' in l] for n, t in got.items()}
        for n in ('lost', 'late', 'twice'): self.assertEqual(stops[n], SENT, n)
        self.assertEqual(stops['fine'], []); self.assertEqual(stops['none'], [])
        self.assertEqual(stops['bad'], ['GPU stop: the last done: draw'])
        self.assertEqual(len(stops['many']), 12); self.assertEqual(stops['many'][-1], f'GPU stop: the last begun: draw, pipeline {A}')
        for l in sum(stops.values(), []): self.assertRegex(l, r'^GPU stop: [A-Za-z _,();\']+(?:: [a-z _]+)?(?:,? (?:pipeline|last draw|last dispatch|vs|fs|cs)(?: (?:vs|fs|cs))? [0-9a-f]{16}|,)*$')

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_the_games_own_30_fps(self):
        """Mortal Kombat 11's own reasons: in a game's report only, the last 12 changes, two numbers made again from hle_fpslock.c's line; a line of another shape says nothing. Mortal Kombat 1
        writes the same line, and its number waits for the owner's yes (SEND_MK1_30FPS): a log that is not Mortal Kombat 11's sends none"""
        say = lambda w, s: f'[dm] main: 30 fps reason of the game {w} at {s} s\n'
        step = ''.join(f'[dm] step {i} {i * 7919}\n' for i in range(3000))
        cases = {'mk11': say('0x2', 0) + say('0x1', 21) + say('0x102', 95) + say('0', 130) + step, 'far': say('0x8', 3) + say('0', 9) + say('0x2040', 812) + step, 'many': ''.join(say(f'{i + 1:#x}', i * 2) for i in range(40)),
                 'none': step, 'bad': '[dm] main: 30 fps reason of the game /sdcard/John at 3 s\n' + say('0x8', '3 s of John')}
        mk11, mk1, run = '0100F2200C984000', '01006560184E6000', '-20270101-120000.log'
        cases = {n: (mk11 + run, t, 'c') for n, t in cases.items()}
        for n, file in (('mk1', mk1 + run), ('another', '0100000000010000' + run), ('no name', 'run.log'), ('like it', 'x' + mk11 + run)): cases[n] = (file, cases['mk11'][1], 'c')
        cases['mk1 on'], cases['another on'] = (mk1 + run, cases['mk11'][1], 'on'), ('0100000000010000' + run, cases['mk11'][1], 'on')
        tmp = Path(tempfile.mkdtemp(prefix='own30_'))
        src, was = (J / 'Feedback.java').read_text(encoding='utf-8'), 'SEND_MK1_30FPS = false'
        self.assertEqual(src.count(was), 1, 'sending it needs the yes of the owner')
        try:
            (tmp / 'src').mkdir(); (tmp / 'src/Feedback.java').write_text(src.replace(was, 'SEND_MK1_30FPS = true'), encoding='utf-8', newline='')
            for d, feedback in (('c', J / 'Feedback.java'), ('on', tmp / 'src/Feedback.java')):   # on: the app the day the owner says yes to Mortal Kombat 1's
                javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-implicit:class', '-sourcepath', str(J.parents[2]), '-encoding', 'UTF-8', '-d', str(tmp / d), str(feedback), str(T / 'GpuStopJvmTest.java')], check=True)
            got = {}
            for name, (file, text, d) in cases.items():
                f = tmp / file; f.write_bytes(('[nxlaunch] build 1\n' + text).encode('utf-8'))
                javarun.run(['java', '-Dfile.encoding=UTF-8', '-cp', str(tmp / d), 'dev.nxnative.android.GpuStopJvmTest', str(f), str(tmp / 'report'), str(tmp / 'question')], check=True)
                report, question = (tmp / 'report').read_text(encoding='utf-8'), (tmp / 'question').read_text(encoding='utf-8')
                if name != 'bad':   # (that one is no line of the engine's: only what is made of it is looked at, below)
                    for t in (report, question): self.assertNotIn('reason of the game', t, name)
                self.assertNotIn('30 fps reason:', question, name)   # a question to the developer
                got[name] = [l for l in report.split('\n') if l.startswith('30 fps reason')]
        finally: shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(got['mk11'], ['30 fps reason: 0x2 at 0 s', '30 fps reason: 0x1 at 21 s', '30 fps reason: 0x102 at 95 s', '30 fps reason: 0 at 130 s'])
        self.assertEqual(got['far'], ['30 fps reason: 0x8 at 3 s', '30 fps reason: 0 at 9 s', '30 fps reason: 0x2040 at 812 s'])
        self.assertEqual(got['many'], [f'30 fps reason: {i + 1:#x} at {i * 2} s' for i in range(28, 40)])
        self.assertEqual((got['none'], got['bad']), ([], []))
        for n in ('mk1', 'another', 'no name', 'like it', 'another on'): self.assertEqual(got[n], [], n)
        self.assertEqual(got['mk1 on'], got['mk11'])
        rows = [p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if '\tnrs_skip_u32\t' in p.read_text(encoding='utf-8')]
        self.assertEqual(rows, ['0100F2200C984000'])   # the privacy text names this game
        rows = [p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if '\tnrs_mode_u8\t' in p.read_text(encoding='utf-8')]
        self.assertEqual(rows, ['01006560184E6000'])   # and this one's number stays on the phone
        privacy = (REPO / 'PRIVACY.md').read_text(encoding='utf-8')
        for text in ('solo en Mortal Kombat 11 y si', 'only for Mortal Kombat 11 and if'): self.assertIn(text, privacy)
        self.assertIn('main: 30 fps reason of the game %#x at %llu s', java('NewLines'))   # the engine's own line stays on the phone

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_shown_is_sent_byte_for_byte(self):
        long = ''.join(f'[dm] step {i} "quoted" \\ back \t tab ñ 日本 \U0001f3ae {i * 7919}\n' for i in range(3000))
        logs = {
            'run.log': '[nxlaunch] build 1\n' + long + '[dm] CRASH sig=11\n[dm] pc 0x1\n',   # Switch 1, cut in the middle
            'short.log': '[nxlaunch] build 1\n[dm] CRASH sig=11\n',
            's2/logs/game.log': '[s2] start\n' + long[:9000],   # Switch 2's run
            'job/logs/shaders.log': 'line\nTraceback (most recent call last):\n  File "/data/x/tool.py", line 3\nAssertionError: a\n',   # Switch 2's preparation step
            'cache/wiiu-report-log.txt': 'Init Cemu\n' + 'Mounting title 0005000010101010\n' * 900,   # Wii U: already cleaned by WiiULog's list, goes as it is
            'empty.log': '',
            'lost.log': '[nxlaunch] build 1\n' + LOST + STEPS,
            'longlost.log': '[nxlaunch] build 1\n' + LOST + STEPS + long + '[dm] CRASH sig=11\n',   # the steps are far from the end: they go all the same
        }
        tmp = Path(tempfile.mkdtemp(prefix='sent_'))
        try:
            javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-implicit:class', '-sourcepath', str(J.parents[2]), '-encoding', 'UTF-8', '-d', str(tmp / 'c')] + [str(J / f'{n}.java') for n in ('Feedback', 'NewLines', 'Unsent', 'WiiULog', 'SentLog')] + [str(T / 'SentLogJvmTest.java')], check=True)
            for name, text in logs.items():
                with self.subTest(name):
                    f = tmp / name; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(text.encode('utf-8'))
                    out = tmp / 'out' / f.name; out.mkdir(parents=True)
                    javarun.run(['java', '-Dfile.encoding=UTF-8', '-cp', str(tmp / 'c'), 'dev.nxnative.android.SentLogJvmTest', str(f), str(out)], check=True)
                    shown = (out / 'shown').read_bytes()
                    sent = lambda n: json.loads((out / n).read_bytes().decode('utf-8')).get('log', '').encode('utf-8')
                    self.assertEqual(shown, sent('body'))
                    self.assertEqual(shown, sent('keptbody'))
                    self.assertEqual(bool(shown), name != 'empty.log')
                    if 'lost' in name: self.assertEqual([l for l in shown.decode('utf-8').split('\n') if 'GPU stop' in l], SENT)   # in the window, and so in the request
                    self.assertNotIn(b'a line of later', sent('body'))   # written after the window opened
                    for l in sent('small').split(b'\n'): self.assertTrue(l in shown or b'lines not sent' in l)   # too big for the service: a part of what was shown
                    self.assertNotIn('log', json.loads((out / 'none').read_text(encoding='utf-8')))
                    for who in ('switch1', 'switch2', 'worksnow', 'longer', 'console'): self.every_field(who, (out / f'{who}.shown').read_text(encoding='utf-8'), json.loads((out / f'{who}.body').read_text(encoding='utf-8')), shown.decode('utf-8'))
        finally: shutil.rmtree(tmp, ignore_errors=True)

    def every_field(self, who, lines, body, log):
        """What the window says, made again from the request alone: a field added to the request and not to Feedback.shown fails here"""
        self.assertIn(f'category: {body.pop("kind")}', body['report'].split('\n'), who)
        self.assertEqual(body.pop('log', ''), log, who)   # SentLogUi's part
        want = body.pop('title') + '\n\n' + body['report']
        cont, what = body.pop('continues', 0), body.pop('what')
        if cont and f'continues: #{cont}' not in body['report'].split('\n'): want += f'\ncontinues: #{cont}'
        if what: want += '\n\nwhat: ' + what
        body.pop('report')
        self.assertEqual(body, {}, f'{who}: sent and not shown')
        self.assertEqual(lines, want, who)
        self.assertEqual(lines.count('continues: #1234'), 2 if who == 'longer' else 1 if cont else 0, who)   # once each (12345 begins so too)
        for secret in ('My game', '/sdcard', 'me@example.com'): self.assertNotIn(secret, lines)   # the cleaned words, as they go
        if who in ('switch1', 'switch2'): self.assertIn('It closes "here"', lines)

    def test_the_windows_show_and_send_the_same_object(self):
        f = java('FeedbackFlow')
        self.assertIn('SentLog sent = auto ? SentLog.of(log) : null;', f)
        self.assertIn('logPart.show(on ? sent : null);', f)
        self.assertIn('attach.isChecked() ? sent : null', f)
        self.assertIn('send(a, k, title.get(), report.get(), what', f)   # the lines too: what is shown, with nothing added after
        self.assertIn('lines.setText(dev.peanuts.ui.Lang.exact(Feedback.shown(title.get(), report.get(), auto ? what.getText().toString() : "", cont[0])))', f)
        self.assertIn('title.get(), report.get(), what.getText().toString(), attach.isChecked() ? sent : null, cont[0])', f)
        self.assertRegex(f, r'what\.addTextChangedListener\((?s:.{1,400}?)afterTextChanged\(android\.text\.Editable e\) \{ paint\.run\(\); \}')   # as the player writes
        self.assertRegex(f, r'cont\[0\] = w == 0 (?s:.{1,300}?)paint\.run\(\);')   # "Is this the same problem?"
        self.assertNotIn('logExcerpt(', f)   # no second reading of the log for Send
        w = java('WorksNow')
        self.assertIn('logPart.show(f.answer == 2 && f.log ? log : null);', w)
        self.assertIn('f.text, f.answer == 2 && f.log ? log : null', w)
        self.assertIn('Lang.exact(Feedback.shown(title(f, facts), report(f, facts), f.text, Integer.parseInt(f.e.n)))', w)
        self.assertIn('f.text = e.toString(); paint.run();', w)
        u = java('UnsentOffer')
        self.assertIn('logPart.show(on ? log : null)', u)
        self.assertIn('Feedback.shown(o.title, withLog ? o.report : Feedback.withoutLog(o.report), o.what, o.cont)', u)
        self.assertIn('o.title, log == null ? Feedback.withoutLog(o.report) : o.report, o.what, log, o.cont)', f)   # sendKept: the same
        self.assertIn('all.addAll(java.util.Arrays.asList(logPart, ', f); self.assertIn('fold(a, box, "See everything that is sent", all.toArray(', f)
        for n in ('WorksNow', 'UnsentOffer'): self.assertRegex(java(n), r'fold\(a, box, "See everything that is sent".*logPart')

    def test_an_answer_shows_its_log_too(self):
        """The answer to the developer's question, and "still happens": the same text on the screen and in the request"""
        f = java('FollowUp')
        self.assertIn('SentLog sent = SentLog.of(log);', f)
        self.assertIn('logPart.show(on ? sent : null)', f)
        self.assertIn('attach.isChecked() ? sent : null, false)', f)
        self.assertIn('String excerpt = log == null ? null : log.text();', f)
        self.assertNotIn('logExcerpt(log', f)

    def test_one_way_to_see_a_log_and_none_is_cut(self):
        self.assertEqual([p.name for p in sorted(J.glob('*.java')) if '"See the logs")' in p.read_text(encoding='utf-8')], ['SentLogUi.java'])
        self.assertIn('SentLogUi.button(a, d.log)', java('AskDevForm'))
        self.assertIn('SentLogUi.button(a, d.log)', java('OtherEmuReport'))
        self.assertIn('words(a, text)', java('SentLogUi'))
        self.assertIn('Ui.small(a, dev.peanuts.ui.Lang.exact(text))', java('SentLogUi'))   # the app's own translation changed "cheats off" in a short log
        for n in ('FeedbackFlow', 'WorksNow', 'UnsentOffer'): self.assertEqual(re.findall(r'lines\.setText\((?!dev\.peanuts\.ui\.Lang\.exact\()', java(n)), [])
        self.assertNotIn('substring', java('SentLogUi'))
        self.assertIn('"No log is sent with it."', java('SentLogUi'))


if __name__ == '__main__': unittest.main()
