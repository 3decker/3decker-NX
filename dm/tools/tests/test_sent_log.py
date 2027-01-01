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


class SentLog(unittest.TestCase):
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
