"""3DECKER-NX: tools/parity/one_copy.py: which copies a commit left out, and the rows of decided.tsv"""
import importlib.util
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('one_copy', HERE / 'one_copy.py')
oc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(oc)

TREE = {'dm/gfx/vk_android/a.c', 'dm/gfx/vk_android_mali/a.c', 's2/dm/gfx/vk_android/a.c', 'dm/host/h.c', 's2/dm/host/h.c', 'dm/host/only.c'}


class OneCopy(unittest.TestCase):
    def test_renderer_has_three_copies(self):
        self.assertEqual(oc.missing(['dm/gfx/vk_android/a.c'], TREE), {'mali': ['dm/gfx/vk_android/a.c'], 's2': ['dm/gfx/vk_android/a.c']})
        self.assertEqual(oc.missing(['dm/gfx/vk_android/a.c', 's2/dm/gfx/vk_android/a.c', 'dm/gfx/vk_android_mali/a.c'], TREE), {})

    def test_host_has_two_and_a_file_of_one_copy_is_no_news(self):
        self.assertEqual(oc.missing(['s2/dm/host/h.c'], TREE), {'host': ['s2/dm/host/h.c']})
        self.assertEqual(oc.missing(['dm/host/only.c', 'dm/games/0100/game.py', 'README.md'], TREE), {})

    def test_decided_rows(self):
        self.assertEqual(oc.decided('# x\n0123456789ab\ts2\tported\tin abc\n'), {('012345678', 's2'): ('ported', 'in abc')})
        for bad in ('012\ts2\tported\tx', '012345678\tps3\tported\tx', '012345678\ts2\tdone\tx', '012345678\ts2\topen'):
            with self.assertRaises(ValueError): oc.decided(bad)

    def test_the_file_in_the_repository(self):
        oc.decided(oc.DECIDED.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
