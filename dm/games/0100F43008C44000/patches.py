"""Pokémon Legends: Z-A 2.0.2: an item of the bag with a count and no pocket (reports 3948, 7755, 7757).

The bag is one entry of 16 bytes per item: its pocket, how many, and flags. main+0xbba2cc makes the bag's nine lists, one per pocket: it goes through every item and puts each one with
a count into its pocket's list, taking the pocket as the list's number without checking it. An item never had is at pocket -1 and count 0, and the game writes the pocket when the first
one is had (main+0x489b20). Each of the three logs holds an item with 999 and pocket -1 (item 19, item 82), as a cheat that writes the counts alone leaves it in the save. The list at -1
lies before the nine, where its end reads as null, and the game closes while the save loads, at every start from then on.

3DECKER-NX: such an item is left out of the lists, and only that: the entry, its count, the bag and the save stay as they are. Having one more of it makes the game write its pocket, and
the next lists have it. Placed by the whole function's fingerprint; a main that does not match keeps its code, with a red line. The gate at the function's end lets the host say it once in
the log (dm/host/android/za_bag.c): the stub counts what it left out in the upper half of x22, whose lower half alone (w22, the number of items) the function reads.
"""
from nso_asm import B, BEQ
from nso_match import MatchError

_LISTS = (0x2F8, ['d013d9a3386d34535ea6cb1f965b6cf0b47762536a8534b3a67cb87356912395'])
_SHIFT, _NEXT, _END = 0x138, 0x158, 0x2B4   # lsl x8, x27, #0x20 (the pocket, past the test of the count); the way on to the next item; the epilogue's first load
_ZA_BAG = 45   # OBS_ZA_BAG in dm/host/dm.h


def _locate(module):
    at = module.locate(*_LISTS)
    for off, orig in ((_SHIFT, '687f60d3'), (_NEXT, 'f80340f9'), (_END, 'f44f46a9')):
        if module.image[at + off:at + off + 4] != bytes.fromhex(orig): raise MatchError(f'other words at {at + off:#x}')
    return at, {}, {}


def no_pocket(ctx):
    site = ctx.base + _SHIFT; ctx.site(site, '687f60d3')
    start = ctx.here(); skip = start + 4 * 4
    ctx.emit(0x3100077F)                         # cmn w27, #1: pocket -1
    ctx.emit(BEQ(ctx.here(), skip))
    ctx.emit(0xD3607F68)                         # the site's own lsl x8, x27, #0x20
    ctx.emit(B(ctx.here(), site + 4))
    ctx.emit(0xD2C00029)                         # skip: mov x9, #0x100000000
    ctx.emit(0x8B0902D6)                         # add x22, x22, x9: one more left out
    ctx.emit(B(ctx.here(), ctx.base + _NEXT))
    ctx.put(site, [B(site, start)], "the bag's lists: an item with a count and no pocket is left out")


MATCH_STUBS = {'main': [
    {'name': "the bag's lists leave out an item without a pocket", 'locate': _locate, 'stub': no_pocket, 'reviewed': [{'lists': 0xbba2cc}]},   # 2.0.2
]}

OBS = {'b1f12fd919eae86ab8a978317677e64b': [   # 2.0.2
    (0xbba580, _ZA_BAG, 'a9464ff4', "the bag's lists are made: how many items were left out, in x22's upper half"),
]}

BINDING = [
    {'what': "the bag's lists leave out an item without a pocket", 'now': 'game', 'goal': 'game', 'purpose': 'runtime',
     'checked': 'the code of 2.0.2 read, three crash logs that fit it, and the placed code replayed; not run on a phone here',
     'why': "the game takes an item's pocket as a list number without checking it, and a save with a count and no pocket closes it at every start (reports 3948, 7755, 7757)"},
    {'what': 'the count of the items left out, for the log', 'now': 'build', 'goal': 'build', 'purpose': 'runtime',
     'checked': 'not run on a phone here',
     'why': 'one line in the log says that the save has such items; without the gate the game runs the same'},
]
