"""tools/release/added_games.py: which games are new or got a newer version, the words, the notes file, and that release.ps1 asks for it. Runs with python -I."""
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import added_games as A  # noqa: E402
import lint_notes as L  # noqa: E402

ONE, TWO, THREE, FOUR, MOVED = ('010000000000' + x for x in ('1000', '2000', '3000', '4000', '5000'))
UNLISTED = '0100000000009000'   # a profile the app does not offer
S2 = '0400000000001000'
S2_NOT_OFFERED = '0400000000002000'


def profile(name, *builds):
    return ''.join([f'title_id\tx\nname\t{name}\n'] + [f'build\tv{n}\t{w}\tmain=00\n' for n, w in builds])


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = A.main(list(args))
    return code, out.getvalue(), err.getvalue()


class Repo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name) / 'repo'
        cls.dir.mkdir()
        cls.git('init', '-q')
        cls.offer('', ONE, TWO, MOVED)
        cls.write('dm', ONE, profile('Old Game', (0, '1.0.0'), (65536, '1.0.1')))
        cls.write('dm', TWO, profile('Same Game', (0, '1.0.0')))
        cls.write('dm', MOVED, profile('Moved Game', (0, '1.0.0')))
        cls.commit('v1.0.0')
        cls.commit('v1.0.1')   # nothing changes
        cls.offer('', ONE, TWO, THREE, FOUR)
        cls.write('dm', ONE, profile('Old Game', (0, '1.0.0'), (65536, '1.0.1'), (131072, 'v1.0.2')))
        cls.write('dm', TWO, profile('Same Game', (0, '1.0.0')) + 'fps_target\t60\n')
        cls.write('dm', THREE, profile('Banana™ [Citra] Kart®', (0, '1.0.0')))
        cls.write('dm', FOUR, profile('Banana Citra Kart', (65536, 'v1.1')))
        cls.write('dm', UNLISTED, profile('Not Released', (0, '1.0.0')))
        cls.write('s2/dm', MOVED, profile('Moved Game', (0, '1.0.0')))
        cls.write('s2/dm', S2, profile('Second Console Game', (0, '1.0.0')))
        cls.write('s2/dm', S2_NOT_OFFERED, profile('Only A Profile', (0, '1.0.0')))
        cls.offer('s2', S2, MOVED)
        cls.commit('v1.1.0')
        cls.offer('s2', S2, MOVED, S2_NOT_OFFERED)
        cls.commit('v1.2.0')
        cls.offer('s2')
        cls.commit('v1.3.0')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def git(cls, *a):
        subprocess.run(['git', '-C', str(cls.dir), '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'core.autocrlf=false', '-c', 'commit.gpgsign=false',
                        *a], check=True, capture_output=True)

    @classmethod
    def write(cls, engine, title, text):
        f = cls.dir / engine / 'games' / title / 'game.tsv'
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text.encode('utf-8'))

    @classmethod
    def offer(cls, root, *ids):
        f = cls.dir / root / A.OFFERED
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes((f'# {S2_NOT_OFFERED} is a comment\nnxGames=' + ','.join(ids) + f'\nnxOwnHost={S2_NOT_OFFERED}\n').encode())

    @classmethod
    def commit(cls, tag):
        cls.git('add', '-A')
        cls.git('commit', '-q', '--allow-empty', '-m', tag)
        cls.git('tag', tag)

    def args(self, since='v1.0.1', ref='v1.1.0'):
        return ['--version', '1.1.0', '--since', since, '--ref', ref, '--repo', str(self.dir)]

    def test_what_changed(self):
        added, updated = A.changes(self.dir, 'v1.0.1', 'v1.1.0')
        self.assertEqual([x[1] for x in added], [THREE, FOUR, S2], 'not the one outside the release, nor the one that moved')
        self.assertEqual(updated, [('1', ONE, 'Old Game', '1.0.1', 'v1.0.2')], 'a changed profile with the same versions is no update')

    def test_a_switch_2_folder_is_not_an_offer(self):
        self.assertNotIn(S2_NOT_OFFERED, A.games(self.dir, 'v1.1.0'), 'its profile is there, and nxGames does not name it')
        self.assertEqual([x[:3] for x in A.changes(self.dir, 'v1.1.0', 'v1.2.0')[0]], [('2', S2_NOT_OFFERED, 'Only A Profile')], 'new when the app offers it')
        with self.assertRaises(A.Problem):
            A.games(self.dir, 'v1.3.0')   # folders and no list: never a guess

    def test_words(self):
        text = A.block('1.1.0', *A.changes(self.dir, 'v1.0.1', 'v1.1.0'))
        self.assertIn('Games added in 1.1.0: the full list (3) / Juegos añadidos en la 1.1.0: la lista completa (3)', text)
        self.assertIn('- Banana \\[Citra\\] Kart (1.0.0, 1.1) · 2 editions / ediciones\n', text)
        self.assertIn('**Nintendo Switch 2**\n\n- Second Console Game (1.0.0)\n', text)
        self.assertIn('Newer game versions in 1.1.0 (1) / Versiones más nuevas de juegos en la 1.1.0 (1)', text)
        self.assertIn('- Old Game (1.0.1 → 1.0.2)\n', text)
        self.assertEqual(text.count('<details>'), 2)
        self.assertEqual(text.count('</details>'), 2)
        self.assertTrue(text.startswith(A.BEGIN + '\n') and text.endswith(A.END + '\n'))

    def test_notes(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'notes.md'
            f.write_text('## 1.1.0\n\nHello.\n', encoding='utf-8')
            code, out, _ = run('check', str(f), *self.args())
            self.assertEqual(code, 1, 'games were added and the notes do not say which')
            self.assertIn('lack the list', out)
            self.assertEqual(run('write', str(f), *self.args())[0], 0)
            once = f.read_bytes()
            self.assertTrue(once.startswith(b'## 1.1.0\n\nHello.\n\n' + A.BEGIN.encode()))
            self.assertEqual(run('check', str(f), *self.args())[0], 0)
            run('write', str(f), *self.args())
            self.assertEqual(f.read_bytes(), once, 'written twice: still one list')
            f.write_bytes(once.replace(b'\n', b'\r\n'))
            self.assertEqual(run('check', str(f), *self.args())[0], 0, 'Windows line ends')
            f.write_bytes(once.replace(b'- Second Console Game (1.0.0)\n', b''))
            self.assertEqual(run('check', str(f), *self.args())[0], 1, 'a list with a game less')
            f.write_bytes(once.replace(A.END.encode(), b''))
            self.assertEqual(run('check', str(f), *self.args())[0], 1, 'no closing mark')
            f.write_bytes(once + once)
            self.assertEqual(run('check', str(f), *self.args())[0], 1, 'twice')
            f.write_bytes(once)   # a version without games: an old list is wrong, and write takes it away
            none = self.args('v1.0.0', 'v1.0.1')
            self.assertEqual(run('check', str(f), *none)[0], 1)
            run('write', str(f), *none)
            self.assertEqual(f.read_bytes(), b'## 1.1.0\n\nHello.\n')
            self.assertEqual(run('check', str(f), *none)[0], 0)

    def test_stops(self):
        self.assertEqual(run('show', *self.args('v9.9.9'))[0], 2, 'an unknown version')
        with mock.patch.object(A.subprocess, 'run', side_effect=OSError('no gh')):
            code, _, err = run('show', '--version', '1.1.0', '--repo', str(self.dir))
        self.assertEqual(code, 2, 'GitHub did not answer: never a guess')
        self.assertIn('--since', err)

    def test_previous(self):
        tags = '[{"tagName":"v1.9.10"},{"tagName":"v1.9.9"},{"tagName":"v2.0.0"},{"tagName":"kits-1"}]'
        with mock.patch.object(A.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, tags, '')) as r:
            self.assertEqual(A.previous('2.0.0'), 'v1.9.10')
            self.assertIn('--exclude-pre-releases', r.call_args[0][0])


class Release(unittest.TestCase):
    def test_lint_leaves_it_out(self):
        rows = [('1', f'{i:016X}', f'Citra Banana {i}', ['1.0.0']) for i in range(300)]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'notes.md'
            for extra, code in (('', 0), ('With DM_X.\n', 1)):
                f.write_text(A.put('Hello.\n' + extra, A.block('1.1.0', rows, [])), encoding='utf-8')
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(L.main([str(f)]), code, out.getvalue())
                self.assertNotIn('largo', out.getvalue())
                self.assertNotIn('otra app', out.getvalue())

    def test_release_asks_for_it(self):
        ps = (Path(__file__).resolve().parent / 'release.ps1').read_text(encoding='utf-8-sig')
        self.assertIn('tools/release/added_games.py check', ps)
        self.assertLess(ps.index('tools/release/added_games.py check'), ps.index("'release', 'create'"), 'before anything is published')


if __name__ == '__main__':
    unittest.main()
