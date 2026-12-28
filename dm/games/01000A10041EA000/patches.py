# The Elder Scrolls V: Skyrim (01000A10041EA000): two startup threads stay outside Havok's memory router table, whose 16 places they would fill for good.
# From nxnative (https://github.com/seedds/nxnative, MIT; seedds). 3DECKER-NX: as a located rule (dm/tools/nso_match.py, `locate`); all three functions must match or nothing is written.

import struct
from functools import partial

from nso_asm import ADDI, ADRP, B, BEQ, CMPR, LDRX, SUBI
from nso_match import MatchError, _signed


def _address(img, at):   # the module offset an adrp at `at` and the ldr x / add after it name
    w0, w1 = struct.unpack_from('<2I', img, at)
    if (w0 & 0x9f000000) != 0x90000000 or ((w1 >> 5) & 31) != (w0 & 31): raise MatchError(f'no address is made at {at:#x}')
    page = (at & ~0xfff) + (_signed(((w0 >> 5) & 0x7ffff) << 2 | ((w0 >> 29) & 3), 21) << 12)
    if (w1 & 0xffc00000) == 0xf9400000: return page + ((w1 >> 10) & 0xfff) * 8
    if (w1 & 0xffc00000) == 0x91000000: return page + ((w1 >> 10) & 0xfff)
    raise MatchError(f'no address is made at {at:#x}')


def _locate_listener(module, *, listener, startup, input_init, file_io_ref, input_member):
    """The listener and the two objects whose threads it is to ignore; each function is one complete unwind function of this (size, fingerprint)"""
    at, start, init = (module.locate(size, [fingerprint]) for size, fingerprint in (listener, startup, input_init))
    return at, {'file_io_slot': _address(module.image, start + file_io_ref), 'input_thread': _address(module.image, init + 0x10) + input_member}, {}


def havok_startup_threads(ctx, *, frame_size):
    # Both startup singletons normally enter BSThread before its Havok listener is
    # installed. If both reach it late, they leave no router for the SaveLoad thread.
    # Ignore these objects in Havok's listener for both entry and exit events.
    file_io_slot, input_thread = ctx.found['file_io_slot'], ctx.found['input_thread']
    listener = ctx.base
    prologue = SUBI(31, 31, frame_size)
    ctx.site(listener, prologue.to_bytes(4, 'little').hex())
    start = ctx.here()
    skip = start + 4 * 13
    ctx.emit(LDRX(8, 1))  # event.thread
    ctx.emit(ADRP(9, ctx.here(), file_io_slot))
    ctx.emit(LDRX(9, 9, (file_io_slot & 0xfff) // 8))  # GOT -> file I/O singleton
    ctx.emit(ADDI(9, 9, 1, sh=1))
    ctx.emit(ADDI(9, 9, 0x310))  # AsyncFileIOThread member at +0x1310
    ctx.emit(CMPR(8, 9))
    ctx.emit(BEQ(ctx.here(), skip))
    ctx.emit(ADRP(9, ctx.here(), input_thread))
    ctx.emit(ADDI(9, 9, input_thread & 0xfff))
    ctx.emit(CMPR(8, 9))
    ctx.emit(BEQ(ctx.here(), skip))
    ctx.emit(prologue)
    ctx.emit(B(ctx.here(), listener + 4))
    assert ctx.here() == skip
    ctx.emit(0x2a1f03e0)  # mov w0, wzr (continue to other listeners)
    ctx.emit(0xd65f03c0)  # ret
    ctx.put(listener, [B(listener, start)], description)


description = 'keep startup input and file I/O outside the Havok router table'

# The two listener implementations have different stack frames. Each startup
# fingerprint checks the call to the file I/O constructor, which places the
# thread at +0x1310. The input initializer places its thread in static storage.
MATCH_STUBS = {'main': [
    {'name': description, 'stub': partial(havok_startup_threads, frame_size=0x50), 'reviewed': ['1.0.0 (1.0.12.517175), in nxnative'],
     'locate': partial(_locate_listener, file_io_ref=0x84, input_member=0x498,
                       listener=(864, '3cacce1d53cede34e974d96b9862d7ce30edce8969c17358b392ca1c18583d7d'),
                       startup=(6164, '044ca04724bdb8103c3dd107310f41ec7ec81f0f323771a5d2b3b84dd928a877'),
                       input_init=(252, '62360440d22409d9aea11a473be76ebd7909a90bb1fcad529bbde067378708b7'))},
    {'name': description, 'stub': partial(havok_startup_threads, frame_size=0x60), 'reviewed': ['update 1.1.404.0, in nxnative'],
     'locate': partial(_locate_listener, file_io_ref=0x88, input_member=0x490,
                       listener=(856, 'd38dcdd2abbcfd0c2a84bce18b3a72fa2e6074151c259827f9dcb5295cdf3947'),
                       startup=(6760, '2c14c257b4994a5c5c2656956b50e6219229fc0fc42d88771eebf95c37577114'),
                       input_init=(268, '411c3ef2f0cf0268d40416be0c16b16916b3802d19bd793b5fa6bfdf1efc6b68'))},
]}

BINDING = [
    {'what': 'keep startup input and file I/O outside the Havok router table', 'now': 'game', 'goal': 'game', 'purpose': 'race',
     'why': 'Skyrim starts the two helper threads before installing its Havok listener and their entry notifications can arrive after it is installed. The guard follows Skyrim’s singleton initializers',
     'checked': 'listener and singleton initialization on v0 and 1.1.404.0, a new build-ID copy of the update, and delayed-thread boot tests on the Mac'},
]
