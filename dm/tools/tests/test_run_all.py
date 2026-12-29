"""tools/tests/run_all.py: a file passes only when tests of it ran (or it says it was skipped). Before, a file that never started unittest ended with 0 and counted as passed: 26 of them."""
import argparse
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('run_all', REPO / 'tools/tests/run_all.py')
run_all = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_all)

CASE = 'import unittest\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(1, %s)\n'
MAIN = "\n\nif __name__ == '__main__':\n    unittest.main()\n"
FILES = {   # name: (text, outcome, tests run)
    'good': (CASE % 1 + MAIN, 'passed', 1),
    'bad': (CASE % 2 + MAIN, 'failed', 1),
    'no_main_good': (CASE % 1, 'passed', 1),
    'no_main_bad': (CASE % 2, 'failed', 1),
    'empty': ('', 'failed', 0),
    'no_tests': ('import unittest\n' + MAIN, 'failed', 0),
    'functions': ('def test_a():\n    assert 0\n', 'failed', 0),
    'skip_file': ("import unittest\nraise unittest.SkipTest('needs a phone')\n", 'skipped', 0),
    'skip_file_no_main': ("import unittest\nraise unittest.SkipTest('needs a phone')\n" + CASE % 2, 'skipped', 0),
    'skip_class': ("import unittest\n\n\nclass A(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls):\n        raise unittest.SkipTest('needs a phone')\n\n    def test_a(self):\n        pass\n" + MAIN, 'passed', 0),
    'skip_line': ("print('skipped: needs a phone')\n", 'passed', 0),
}


class RunAll(unittest.TestCase):
    def test_outcomes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            folder = root / 'dm/tools/tests'
            folder.mkdir(parents=True)
            old = run_all.REPO, run_all.SETS
            run_all.REPO, run_all.SETS = root, {'main': (root, ('dm/tools/tests',), 'DM_GAME', '0')}
            try:
                for name, (text, outcome, ran) in FILES.items():
                    with self.subTest(name=name):
                        p = folder / f'test_{name}.py'
                        p.write_text(text, encoding='utf-8')
                        r = run_all.one('main', p, argparse.Namespace(game=None, timeout=60), root, root)
                        self.assertEqual(r[5:7], (outcome, ran), r[4].read_text(encoding='utf-8'))
                        if name.startswith('skip'):
                            self.assertEqual(r[8], ['needs a phone'])
            finally:
                run_all.REPO, run_all.SETS = old

    def test_spirv_cross_of_the_pinned_version(self):
        with tempfile.TemporaryDirectory() as d:
            tree, cache = Path(d).resolve() / 'tree', Path(d).resolve() / 'cache'
            pin = tree / 'dm/gfx/tools/spirv_cross_bin/build.sh'
            pin.parent.mkdir(parents=True)
            env = {k: v for k, v in os.environ.items() if k != 'SPIRV_CROSS'} | {'XDG_CACHE_HOME': str(cache)}
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(run_all.shutil, 'which', return_value='/of/the/system'):
                self.assertEqual(run_all.spirv_cross(tree), '/of/the/system')   # a tree without the pin
                pin.write_text('#!/bin/sh\nTAG=v2\n', encoding='utf-8')
                for version in 'v1', 'v2':
                    built = cache / f'3decker-nx/spirv-cross-{version}/spirv-cross'
                    built.parent.mkdir(parents=True)
                    built.write_bytes(b'')
                    self.assertEqual(run_all.spirv_cross(tree), str(built) if version == 'v2' else '/of/the/system')
                os.environ['SPIRV_CROSS'] = '/of/ones/own'
                self.assertEqual(run_all.spirv_cross(tree), '/of/ones/own')


if __name__ == '__main__':
    unittest.main()
