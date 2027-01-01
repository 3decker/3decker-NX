"""tools/release/release_list.py: what the list of releases will weigh, and which small updates are past their use. No network."""
import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_list as rl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def release(tag, *files, pre=False, body='x'):
    return {'tag_name': tag, 'draft': False, 'prerelease': pre, 'body': body, 'assets': [{'name': f, 'pad': 'x' * 1450} for f in files]}


class List(unittest.TestCase):
    def check(self, releases, *args):
        rl.ask = lambda repo, n: json.dumps(releases[:n]).encode()
        out = io.StringIO()
        with contextlib.redirect_stdout(out): r = rl.main(['--repo', 'o/n', *args])
        return r, out.getvalue()

    def test_small_list_passes_and_large_one_does_not(self):
        few = [release(f'v2.1.{k}', 'a.apk', 'b.apk') for k in range(30, 0, -1)]
        self.assertEqual(self.check(few, '--files', 'c.apk')[0], 0)
        many = [release(f'v2.1.{k}', *[f'update-piece-psp-{i}.patch' for i in range(60)]) for k in range(30, 0, -1)]
        r, t = self.check(many, '--files', 'c.apk')
        self.assertEqual(r, 1)
        self.assertIn(f'{27 * 60} small updates', t)

    def test_the_new_release_counts(self):
        one = [release('v2.1.1', 'a.apk')]
        with tempfile.TemporaryDirectory() as d:
            n = Path(d) / 'notes.md'; n.write_text('\u00f1' * (rl.LIMIT // 6), encoding='utf-8')   # six bytes each in the answer
            self.assertEqual(self.check(one, '--notes', str(n))[0], 1)
            self.assertEqual(self.check(one)[0], 0)
        self.assertEqual(self.check(one, '--files', *['x.patch'] * (rl.LIMIT // rl.ENTRY))[0], 1)

    def test_which_are_old(self):
        l = [release('turnip-2027.01.05', 'd.patch')] + [release(f'v2.1.{k}', 'a.apk', 'b.split', 'c.patch', pre=k > 5) for k in (10, 9, 8, 7, 6, 5, 4)]
        r, t = self.check(l, '--old')
        self.assertEqual((r, t.split('\n')[:-1]), (0, ['v2.1.7\tc.patch', 'v2.1.6\tc.patch', 'v2.1.4\tc.patch']), 'not the newest three, nor the newest full release; never an APK, a piece or a driver')

    def test_the_limit_is_half_of_what_the_apps_read(self):
        u = (ROOT / 'android/app/src/main/java/dev/nxnative/android/Updater.java').read_text(encoding='utf-8')
        self.assertEqual(re.search(r'MAX_LIST = (\d+) << 20', u).group(1), str(2 * rl.LIMIT >> 20))
        s = (ROOT / 'tools/release/release.ps1').read_text(encoding='utf-8-sig')
        self.assertLess(s.index('tools/release/release_list.py'), s.index("Run git @('tag', $tag)"), 'before anything is public')
        cut = s.index('gh release delete-asset')
        self.assertEqual(s.count('delete-asset'), 1)
        self.assertLess(s.index('is published (branch'), cut, 'nothing is removed before the new release is out')
        self.assertLess(s.rindex('if ($Pieces) {', 0, cut), s.rindex('if (-not $KeepOldPatches) { foreach', 0, cut), 'only a release in pieces')
        self.assertLess(s.index('$old | ForEach-Object { Write-Host'), cut, 'the list is printed first')
        self.assertIn(r"$f -notmatch '^update-[\w.-]+\.patch$'", s[:cut])


if __name__ == '__main__':
    unittest.main()
