"""patch_nso.py's build_src.sha256 (its own lines, taken from its source: the script rewrites a module when it runs): each file by its path from dm/tools, and
a profile's patch file on another drive (DM_GAMES_DIR, Windows) by its whole path, where os.path.relpath raises ValueError and stopped the rewrite"""
import ast
import hashlib
import io
import ntpath
import posixpath
import types
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'patch_nso.py'


def lines(path, sep, tools, patches):
    """What the lines write for a rewriter in tools with these patch files, on a system with this os.path"""
    node = [n for n in ast.parse(SOURCE.read_text(encoding='utf-8')).body if isinstance(n, ast.With)
            and any(isinstance(c, ast.Constant) and c.value == 'build_src.sha256' for c in ast.walk(n.items[0].context_expr))]
    assert len(node) == 1, 'one statement writes build_src.sha256'
    out = io.StringIO()
    out.close = lambda: None

    def opened(name, mode='r', **_): return io.BytesIO(name.encode()) if 'b' in mode else out
    env = {'__file__': path.join(tools, 'patch_nso.py'), 'outdir': 'out', 'open': opened, 'hashlib': hashlib, 'os': types.SimpleNamespace(path=path, sep=sep),
           'PATCH_FILES': patches, 'canonical': lambda p, _: p.encode(), 'equiv_dir': None}
    for a in ast.walk(node[0]):
        if isinstance(a, ast.Attribute) and a.attr == '__file__': env[a.value.id] = types.SimpleNamespace(__file__=path.join(tools, a.value.id + '.py'))
    exec(compile(ast.Module(body=node, type_ignores=[]), str(SOURCE), 'exec'), env)
    return [tuple(ln.split('  ', 1)) for ln in out.getvalue().splitlines()]


class BuildSrcDrive(unittest.TestCase):
    def test_same_drive(self):
        got = lines(ntpath, '\\', 'C:\\repo\\dm\\tools', ['c:\\repo\\dm\\games\\0100\\patches.py'])
        self.assertEqual(got[0][1], 'patch_nso.py')
        self.assertEqual(got[-1][1], '../games/0100/patches.py')

    def test_another_drive(self):
        got = lines(ntpath, '\\', 'C:\\repo\\dm\\tools', ['D:\\kit\\0100\\patches.py'])
        self.assertEqual(got[-1], (hashlib.sha256(b'D:\\kit\\0100\\patches.py').hexdigest(), 'D:/kit/0100/patches.py'))

    def test_posix(self):
        got = lines(posixpath, '/', '/repo/dm/tools', ['/repo/dm/games/0100/patches.py', '/kit/0100/patches.py'])
        self.assertEqual([n for _, n in got[-2:]], ['../games/0100/patches.py', '../../../kit/0100/patches.py'])


if __name__ == '__main__':
    unittest.main()
