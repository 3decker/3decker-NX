"""Hops for branches beyond a b's reach (patch_nso.py hop_holes, reach_via, BX): a module whose text is longer than both patch areas reach (GAP,
Minecraft 1.26.62's 261.8 MB of text, report #265: the rewrite stopped on B()'s range assertion in site_window) sends such a branch through a b
written into a function's alignment padding. The functions are taken from patch_nso.py itself and run on a small synthetic text."""
# PEANUTS(upstream): seedds/nxnative's reach_via, ported; synthetic only, no game data.
import ast
import bisect
import struct
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from nso_asm import B, NOP  # noqa: E402

RET, BRK = 0xD65F03C0, 0xD4200000
NAMES = {'REACH', '_holes', '_loose', '_hops', 'hop_holes', 'reach_via', 'BX'}


def rewriter(text, starts, data=()):
    """The hop functions of patch_nso.py, bound to the text (as the file has it), its function starts and its data blocks"""
    tree = ast.parse((TOOLS / 'patch_nso.py').read_text(encoding='utf-8'))
    def named(n):
        if isinstance(n, ast.FunctionDef): return n.name in NAMES
        return isinstance(n, ast.Assign) and any(getattr(e, 'id', None) in NAMES for t in n.targets for e in (t.elts if isinstance(t, ast.Tuple) else [t]))
    body = [n for n in tree.body if named(n)]
    self_check = {n.name for n in body if isinstance(n, ast.FunctionDef)}
    assert self_check == {'hop_holes', 'reach_via', 'BX'} and len(body) == 5, self_check
    stats = {}
    ns = {'struct': struct, 'bisect': bisect, 'B': B, 'ORIG_TEXT': bytes(text), 'IMG': bytearray(text), 'starts': sorted(starts),
          'DATA_BLOCKS': list(data), 'NAME': 'main', 'loose_holes': list, 'stat': lambda k: stats.__setitem__(k, stats.get(k, 0) + 1), 'stats': stats}
    exec(compile(ast.Module(body=body, type_ignores=[]), 'patch_nso.py', 'exec'), ns)
    return ns


def text_with_padding(size, pads):
    """size bytes of ret words; at each function start s in pads, the words before it are a ret then nop padding up to s"""
    words = [RET] * (size // 4)
    for s, n in pads.items():
        for k in range(n): words[s // 4 - 1 - k] = NOP
        words[s // 4 - 1 - n] = RET
    return bytearray(struct.pack(f'<{len(words)}I', *words))


class Hops(unittest.TestCase):
    def test_padding_words_only_after_an_end_and_below_the_alignment(self):
        text = text_with_padding(0x400, {0x100: 2, 0x200: 3, 0x300: 2})
        struct.pack_into('<I', text, 0x2F4, 0x91000000)   # 0x300: nops after an add, which runs into them: not padding
        struct.pack_into('<I', text, 0x3E8, BRK); struct.pack_into('<I', text, 0x3EC, 0)   # 0x3f0: a zero word after brk
        ns = rewriter(text, [0x100, 0x200, 0x300, 0x3F0])
        self.assertEqual(ns['hop_holes'](), [0xF8, 0xFC, 0x1F4, 0x1F8, 0x1FC, 0x3EC])

    def test_padding_inside_a_data_block_is_not_used(self):
        ns = rewriter(text_with_padding(0x400, {0x100: 2, 0x200: 2}), [0x100, 0x200], data=[(0x1F0, 0x200)])
        self.assertEqual(ns['hop_holes'](), [0xF8, 0xFC])

    def test_a_branch_in_reach_is_a_plain_b(self):
        ns = rewriter(text_with_padding(0x400, {0x100: 2}), [0x100])
        self.assertEqual(ns['BX'](0x0, 0x200), B(0x0, 0x200))
        self.assertEqual(ns['BX'](-0x1000000, 0x7000000 - 0x1000000 - 4), B(-0x1000000, 0x7000000 - 0x1000000 - 4))
        self.assertEqual(ns['IMG'], ns['ORIG_TEXT']); self.assertEqual(ns['stats'], {})

    def test_a_branch_past_the_reach_goes_through_one_hop_shared_by_its_target(self):
        ns = rewriter(text_with_padding(0x400, {0x100: 2, 0x300: 2}), [0x100, 0x300])
        frm = 0x2F0 + (1 << 27)   # a back patch area stub, beyond a b's reach of the site at 0x10
        self.assertEqual(ns['BX'](frm, 0x10), B(frm, 0x2F8))   # through the lowest padding word the stub reaches
        self.assertEqual(struct.unpack_from('<I', ns['IMG'], 0x2F8)[0], B(0x2F8, 0x10))
        self.assertEqual(ns['BX'](frm - 8, 0x10), B(frm - 8, 0x2F8))   # the same target: the same hop
        self.assertEqual(ns['stats'], {'hop': 1})
        self.assertEqual(ns['IMG'][:0x2F8] + ns['IMG'][0x2FC:], ns['ORIG_TEXT'][:0x2F8] + ns['ORIG_TEXT'][0x2FC:])   # nothing else written

    def test_no_padding_in_reach_stops_the_rewrite(self):
        ns = rewriter(text_with_padding(0x400, {0x100: 2}), [0x100])
        with self.assertRaisesRegex(AssertionError, 'no padding word for a hop'):
            ns['BX'](0x200 + (1 << 27) + 0x40, 0x10)   # only 0xf8 and 0xfc, out of the stub's reach

    def test_a_padding_word_written_by_something_else_is_refused(self):
        ns = rewriter(text_with_padding(0x400, {0x100: 2}), [0x100])
        struct.pack_into('<I', ns['IMG'], 0xF8, 0x14000000)
        with self.assertRaisesRegex(AssertionError, 'written by something else'):
            ns['BX'](0xF8 + (1 << 27) - 0x10, 0x10)


if __name__ == '__main__':
    unittest.main()
