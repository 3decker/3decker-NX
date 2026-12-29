"""reports_snapshot.py: the alarm's numbers, and a failed refresh leaves the snapshot as it was. No network.  python -I tools/release/test_reports_snapshot.py"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reports_snapshot as rs

SNAP, REPORTS = 'export const SNAPSHOT = { to: 594, made: "2026-12-25", compat: [\n', 'export const PAGES = 8;   // pages\n'


class Snapshot(unittest.TestCase):
    def test_left(self):
        self.assertEqual(rs.left(SNAP, REPORTS, 794), (600, 594))
        self.assertEqual(rs.left(SNAP, REPORTS, 1400)[0], -6)
        with self.assertRaises(rs.Stop):
            rs.left('', REPORTS, 1)

    def test_alarm(self):
        for n, bad in ((600, False), (300, False), (299, True), (0, True), (-6, True), (None, False)):
            text, a = rs.alarm('x', n)
            self.assertEqual((a, text.startswith('ALARM')), (bad, bad), n)

    def run_it(self, d, *argv, newest=794, live=600, **more):
        w = Path(d, 'worker')
        w.mkdir(exist_ok=True)
        for f, s in (('snapshot.js', SNAP), ('reports.js', REPORTS), ('snapshot-make.mjs', '')):
            (w / f).write_text(s, encoding='utf-8')
        out = io.StringIO()
        out.reconfigure = lambda **k: None
        with mock.patch.multiple(rs, live_left=lambda: live, gh=lambda *a: json.dumps([[{'number': newest}]] if '--slurp' in a else [{'number': newest}]), **more), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = rs.main([*argv, '--repo', d])
        return code, out.getvalue(), (w / 'snapshot.js').read_text(encoding='utf-8')

    def test_check(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_it(d, 'check')[0], 0)
            self.assertEqual(self.run_it(d, 'check', newest=9999)[0], 0)       # an old snapshot in the clone: the Worker's timer keeps the newer ones
            self.assertEqual(self.run_it(d, 'check', live=120)[0], 3)          # the timer is not keeping up
            self.assertEqual(self.run_it(d, 'check', live=None)[0], 4)         # the live Worker does not answer: not a good end
            self.assertEqual(self.run_it(d, 'check', newest=9999, live=None)[0], 4)

    def test_a_failed_refresh_changes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            py = 'import sys; open(sys.argv[2], "w").write("broken"); sys.exit(1)'
            real = rs.subprocess.run
            with mock.patch.object(rs.subprocess, 'run', lambda a, **k: real([sys.executable, '-c', py, *a[1:]], **{x: y for x, y in k.items() if x != 'env'})):
                code, out, left = self.run_it(d, 'refresh', node=lambda: ('node', None))
            self.assertEqual((code, left), (1, SNAP), out)

    def test_a_snapshot_of_another_kind_changes_nothing(self):
        """The maker and its tests end well, but the new file is not one this reads: put back, code 1"""
        def done(cmd, **k):
            if 'make' in cmd[1]:
                Path(cmd[2]).write_text('export const OTHER = 1;', encoding='utf-8')
            return rs.subprocess.CompletedProcess(cmd, 0, '', '')
        with tempfile.TemporaryDirectory() as d, mock.patch.object(rs.subprocess, 'run', done):
            code, out, left = self.run_it(d, 'refresh', node=lambda: ('node', None))
        self.assertEqual((code, left), (1, SNAP), out)

    def test_a_stuck_command_ends(self):
        with mock.patch.object(rs, 'WAIT', 0.2), self.assertRaisesRegex(rs.Stop, 'did not end'):
            rs.run([sys.executable, '-c', 'import time; time.sleep(20)'])


if __name__ == '__main__':
    unittest.main()
