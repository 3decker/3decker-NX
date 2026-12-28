# Atelier Lydie & Suelle DX (01001A5014220000): the boot scene does not wait for a message that never opened.
# From nxnative's dm/tools/engine_patches.py (https://github.com/seedds/nxnative, MIT; seedds). 3DECKER-NX: a stub rule of this profile alone (dm/tools/nso_match.py, `locate`), which writes one word.
# Everything the search expects must hold, or nothing is written.
import struct

from nso_match import MatchError, locator_searches

_NAME = 'boot scene does not wait for the system-data message'


def _locate_boot_sysload_hold(module):
    """Find the boot scene's `cbnz wG, ...` that stalls waiting for a 1.0 s banner timer.

    When SaveLoadNX_ExecuteSystemLoad finishes in under one 60 Hz frame on fast storage,
    the main thread never sees the in-flight status (3) that opens the "Loading System Data"
    banner; the banner stays closed, its 1.0 s timer never ticks, and state 2 loops forever
    once system-data-loaded is set. NOPping the `cbnz` lets state 2 close the dialog (only marks it
    closed when unopened) and advance to state 3 immediately after load completion.
    """
    img = module.image
    fn_of, scan_words = locator_searches(module)
    matches = []

    for pc in scan_words([0x710f9c1f]):  # cmp w0, #0x3e7
        bounds = fn_of(pc)
        if bounds is None or pc + 52 > bounds[1]:
            continue
        w1, w2, w3, w4, w5, w6, w7, w8, w9, w10, w11, w12 = struct.unpack_from('<12I', img, pc + 4)
        if (w1 & 0xff00001f) != 0x54000001:  # b.ne <still loading>
            continue
        if (w2 & 0xffc00000) != 0xbd400000:  # ldr sA, [xB, #timer_off]
            continue
        s_a, x_b = w2 & 31, (w2 >> 5) & 31
        if (w3 & 0xffffffe0) != 0x1e2e1000:  # fmov sC, #1.0
            continue
        s_c = w3 & 31
        if w4 != (0x1e202000 | (s_c << 16) | (s_a << 5)):  # fcmp sA, sC
            continue
        if w5 != 0x540000a5:  # b.pl +20 -> state = 3
            continue
        if (w6 & 0x9f000000) != 0x90000000:  # adrp xG, ...
            continue
        x_g = w6 & 31
        if (w7 & 0xffc003ff) != (0xf9400000 | (x_g << 5) | x_g):  # ldr xG, [xG, #got_off]
            continue
        if w8 != (0x39400000 | (x_g << 5) | x_g):  # ldrb wG, [xG]
            continue
        if (w9 & 0xff00001f) != (0x35000000 | x_g):  # cbnz wG, <return>
            continue
        if (w10 & 0xffc003ff) != (0xf9400000 | (x_b << 5)):  # ldr x0, [xB, #dialog_off]
            continue
        if (w11 & 0xffffffe0) not in (0x320007e0, 0x52800060):  # mov wS, #3
            continue
        w_s = w11 & 31
        if (w12 & 0xffc003ff) != (0xb9000000 | (x_b << 5) | w_s):  # str wS, [xB, #state_off]
            continue
        matches.append((bounds[0], {'site': pc + 36 - bounds[0], 'orig': struct.pack('<I', w9).hex()}, {}))

    if len(matches) != 1:
        raise MatchError(f'expected 1 boot system-load banner wait, found {len(matches)}')
    return matches[0]


def skip_wait(ctx):
    site = ctx.base + ctx.found['site']
    ctx.site(site, ctx.found['orig'])
    ctx.put(site, [0xd503201f], 'close the unopened "Loading System Data" message and go on')


MATCH_STUBS = {'main': [
    {'name': _NAME, 'locate': _locate_boot_sysload_hold, 'stub': skip_wait, 'reviewed': [{'site': 'main+0x1329b0 of 1.0.3, a cbnz of w8, in nxnative\'s run'}]},
]}

BINDING = [
    {'what': 'boot scene does not wait for the system-data message', 'now': 'game', 'goal': 'game', 'purpose': 'race',
     'why': "the system data loads in less than one frame here, so the message never opens and its one-second timer, which the scene waits for, never runs",
     'checked': 'nxnative: 5 of 5 starts on a Mac with 1.0.3; not run in this app'},
]
