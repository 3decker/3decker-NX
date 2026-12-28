"""tools/compat/works_for.py (works.json: what worked for others, WorksFor.java): the groups, the driver and settings most share, and that the app names
GPUs and drivers the same way. The Java half is skipped without a JDK."""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'tools/compat'))
import works_for as W  # noqa: E402

JAVA, JTEST = (REPO / 'android/app/src' / p / 'java/dev/nxnative/android' for p in ('main', 'jvmtest'))
G = '0100AAAA00010000'
GPUS = ['Adreno 610', 'Adreno 505', 'Adreno 630', 'Adreno 650', 'Adreno 710', 'Adreno 720', 'Adreno 725', 'Adreno 750', 'Adreno 810', 'Adreno 830', 'Adreno 840', 'Adreno A32',
        'Mali-G57 MC2', 'Mali-G615 MC6', 'Mali-G720 MC7', 'Immortalis-G925', 'Xclipse 940', 'PowerVR DXT', '']
DRIVERS = ['Turnip T31v2 (@someone) (27.0.0)', 'System driver', 'Turnip v27.0.0-R4-patched (27.0 (x))', 'A (b', '', 'x' * 80]


def issue(n, cat='works', labels=(), **kv):
    d = {'category': cat, 'game': f'Some Game ({G})', 'app': '3decker-NX 1.9.0', 'rating': '5', 'gpu': 'Adreno 750', 'device': f'P{n}', 'driver': 'Turnip A (@x)', **kv}
    return {'number': n, 'labels': [{'name': l} for l in labels], 'user': {'login': 'someone'},
            'body': '```text\nformat: 1\n' + ''.join(f'{k}: {v}\n' for k, v in d.items()) + '```\nsecret words'}


def one(*issues):
    return W.build(W.reports(issues)).get(G, {})


class Groups(unittest.TestCase):
    def test_exact_and_alike(self):
        g = one(issue(1, fps_avg='60'), issue(2, gpu='Adreno 740', fps_avg='50'), issue(3, rating='3'), issue(4, 'crash'))
        self.assertEqual({k: v['n'] for k, v in g.items()}, {'Adreno 750': 1, 'Adreno 740': 1, 'Adreno 725-750': 2})
        self.assertEqual((g['Adreno 725-750']['driver'], g['Adreno 725-750']['fps'], g['Adreno 725-750']['bad']), ('Turnip A', 55, 2))
        self.assertNotIn('bad', g['Adreno 740'])

    def test_one_player_counts_once_and_the_last_report_wins(self):
        g = one(*(issue(n, device='P', driver=d) for n, d in ((1, 'Old'), (2, 'Old'), (3, 'New'))))
        self.assertEqual((list(g), g['Adreno 750']['n'], g['Adreno 750']['driver']), (['Adreno 750'], 1, 'New'))

    def test_no_driver_when_all_differ(self):
        self.assertNotIn('driver', one(issue(1), issue(2, driver='Turnip B'))['Adreno 750'])

    def test_settings_are_those_of_the_driver_named(self):
        c = lambda **v: W.encode(G, v)
        g = one(issue(1, settings_code=c(fps_cap=30, res_scale=2)), issue(2, settings_code=c(fps_cap=30)), issue(3), issue(4, driver='B', settings_code=c(ram_saver='true')))
        self.assertEqual(W.values(g['Adreno 750']['code'], G), {'fps_cap': '30'})
        self.assertNotIn('code', one(issue(1, settings_code=W.encode('0100BBBB00010000', {'fps_cap': 30})))['Adreno 750'])   # another game's code

    def test_left_out(self):
        self.assertEqual(one(issue(1, labels=('spam',)) | {'state_reason': 'not_planned'}, issue(2, gpu='')), {})

    def test_nothing_private(self):
        s = json.dumps(one(issue(1), issue(2)))
        for w in ('secret', 'someone', '@', 'P1'):
            self.assertNotIn(w, s)

    def test_the_apk_copy(self):
        d = json.loads((REPO / 'android/app/src/main/assets/3decker-nx/works.json').read_text('utf-8'))
        self.assertEqual(d['format'], 1)
        self.assertGreater(len(d['games']), 100)
        for tid, g in d['games'].items():
            self.assertRegex(tid, r'^[0-9A-F]{16}$')
            for v in g.values():
                self.assertLessEqual(set(v), {'n', 'stars', 'fps', 'app', 'driver', 'driver_n', 'code', 'set_n', 'bad'})
                self.assertNotRegex(v.get('driver', ''), r'[@()]')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class SameInJava(unittest.TestCase):
    def test_names(self):
        with tempfile.TemporaryDirectory() as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'WorksMatch.java'), str(JTEST / 'WorksMatchJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.WorksMatchJvmTest', *('f:' + g for g in GPUS), *('d:' + d for d in DRIVERS)],
                            capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.split('\n')[:-1], [W.family(g) for g in GPUS] + [W.driver(d) for d in DRIVERS])


if __name__ == '__main__':
    unittest.main()
