"""The code fixes 2.0.0 brings to two more games, each for one build only: the exposure histogram's barrier of The Witcher 3 Complete Edition (its search is the other edition's, held on
made-up modules by test_code_fixes_181.py) and the memory regions' lock of Xenoblade Chronicles 2: Torna."""
import contextlib
import io
import re
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_code_fixes_181 import REPO, WITCHER, profile   # noqa: E402
from nso_asm import B   # noqa: E402
from nso_match import validate_stub   # noqa: E402

COMPLETE, TORNA = '0100A0800E9C4000', '0100C9F009F7A000'


def main_build(gid): return re.search(r'^build\t.*\bmain=([0-9a-f]{32})', (REPO / 'dm/games' / gid / 'game.tsv').read_text(encoding='utf-8'), re.M)[1]


class Witcher(unittest.TestCase):
    def test_the_search_is_the_other_editions(self):
        a, b = ((REPO / 'dm/games' / g / 'patches.py').read_text(encoding='utf-8') for g in (WITCHER, COMPLETE))
        part = lambda s: s[s.index('def adrp('):s.index('def whole_or_nothing(')]
        self.assertEqual(part(a), part(b))

    def run_stub(self, build, word='c0035fd6'):
        rule, = profile(COMPLETE).MATCH_STUBS['main']; validate_stub(rule)
        put = []
        def site(off, want): assert word == want, 'other word'
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rule['stub'](SimpleNamespace(build_id=build + '0' * 32, base=0x1400, found={'ret_off': 0xb8}, others={'barrier': 0x1200}, site=site, put=lambda *a: put.append(a[:2])))
        return put, out.getvalue()

    def test_only_its_build(self):
        self.assertEqual(profile(COMPLETE)._BUILD, main_build(COMPLETE))
        self.assertEqual(self.run_stub(main_build(COMPLETE)), ([(0x14b8, [B(0x14b8, 0x1200)])], ''))
        for build, word in ((main_build(WITCHER), 'c0035fd6'), ('0' * 32, 'c0035fd6'), (main_build(COMPLETE), '1f2003d5')):   # another main, an unknown one, another instruction there
            put, said = self.run_stub(build, word)
            self.assertEqual(put, []); self.assertIn('[RED]', said)


class Torna(unittest.TestCase):
    def test_row(self):
        rows = [r.split('\t') for r in (REPO / 'dm/games' / TORNA / 'patches.tsv').read_text(encoding='utf-8').splitlines() if r.startswith('cut\t')]
        (_, build, at, old, new, _), = rows
        self.assertEqual((build, at), (main_build(TORNA), '0x6e8eec'))
        old, new = (struct.unpack('<I', bytes.fromhex(x))[0] for x in (old, new))
        self.assertEqual((old, new), (0x12000063, 0x52800023))   # and w3, w3, #1 -> mov w3, #1


if __name__ == '__main__': unittest.main()
