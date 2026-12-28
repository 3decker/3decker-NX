"""The tests' helpers exist twice, here and in s2/dm/tools/tests (the Switch 2 module is a tree of its own): the two copies stay the same file."""
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
S2 = HERE.parents[2] / 's2/dm/tools/tests'
FILES = ['hostcc.py', 'javarun.py', 'oscaps.py', 'posix_on_windows.h']


class SharedHelpers(unittest.TestCase):
    def test_same_in_both_trees(self):
        shim = {p.relative_to(HERE).as_posix() for p in (HERE / 'hostcc_win').rglob('*') if p.is_file()}
        self.assertEqual(shim, {p.relative_to(S2).as_posix() for p in (S2 / 'hostcc_win').rglob('*') if p.is_file()})
        for name in [*FILES, *sorted(shim)]:
            with self.subTest(name):
                self.assertEqual((HERE / name).read_text(encoding='utf-8'), (S2 / name).read_text(encoding='utf-8'), f'copy {name} to the other tree')


if __name__ == '__main__':
    unittest.main()
