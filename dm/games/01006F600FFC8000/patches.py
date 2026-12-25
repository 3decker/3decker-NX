"""LEGO MARVEL Super Heroes: the crash at main+0x271850 after the first save (reports 411 and 862).

From nxnative (https://github.com/seedds/nxnative, MIT; seedds, commit 2bd902bfa): its search, its fingerprints and its two words.
MarvelFrontend::EventNotify (main+0x19980) can auto-load index 4 after writing the language settings to slot5. Its gameplay load fails, and the late
serialization callback clears the player's new selection to -1. The save folder's next scan then writes the file's time over the save buffer's pointer.
Every index outside 0-3, -1 included, now takes the game's own no-save path. The settings are still read.

3DECKER-NX: a MATCH_STUBS rule, not nxnative's MATCH_CUTS: this rewriter takes no branch as a matched cut's new word (nso_match.py validate). This branch
stays at its place and keeps its distance. A main whose function differs gets a red line in the pack's log and no change.
"""
import struct

first_save = 'first-run auto-load selects gameplay slots only'


def gameplay_slots_only(ctx):
    at = ctx.base + 0xc0
    ctx.site(at, '1f04003140020054')   # cmn w0, #1; b.eq the no-save path
    ctx.put(at, list(struct.unpack('<2I', bytes.fromhex('1f0c007148020054'))), first_save)   # cmp w0, #3; b.hi the same place


MATCH_STUBS = {'main': [
    {'name': first_save, 'size': 0x3f8,
     'fingerprints': ['e8fe0d5465693509c4b3858dec92c8da4f36202350a7712b42f407612d153a93',    # 1.0.1
                      'cf6b5bb9ea10c8f05cf238b9db067f8b4eb9a65924c0b26b195d2dcd1c2649e0'],   # 1.0.0
     'stub': gameplay_slots_only},
]}

BINDING = [
    {'what': 'first-run auto-load selects gameplay slots only', 'now': 'game', 'goal': 'game', 'purpose': 'race',
     'checked': 'nxnative: the whole callback and its slot accessor in 1.0.0 and 1.0.1, the failure traced on 1.0.1; not run on a phone here',
     'why': "the game's first-run callback treats its settings slot as a gameplay save, and that late load failure clears the slot the player chose"},
]
