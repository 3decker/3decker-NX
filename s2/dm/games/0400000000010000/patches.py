# Super Mario Odyssey - Nintendo Switch 2 Edition (0400000000010000) 1.4.1, main dfc5bb2d13bddab19e37f703dc40dff8: the start of a new game.
# From nxnative (https://github.com/seedds/nxnative, MIT; seedds, commits a18278a6 and 2c7ace23), which reviewed these addresses on this main and saw 8 of 62 cold starts crash without
# the fix on a Mac. 3DECKER-NX: kept to this build, no search; not run on a phone here yet. The Switch 1 game has the same fix (dm/games/0100000000010000/patches.tsv).
from nso_asm import B, BL, CBNZW, LDRX, NOP


def init_system_first(ctx):
    """HakoniwaStateDemoOpening::exeStart (main+0x4a3a6c) starts the first scene's thread and then the InitSystem thread. Both have one priority and core, so the console runs them in
    turns; here they run side by side and write the same unlocked resource tables. InitSystem starts alone, each frame asks whether it is done, and only then the first scene is made"""
    first, body, start_call, check, out, start = 0x4a3a88, 0x4a3a8c, 0x4a3afc, 0x4a3b1c, 0x4a3b44, 0x9ab2d0
    ctx.site(first, 'a0040036')        # tbz w0, #0, check (w0: the state's first step)
    ctx.site(start_call, 'f51d1494')   # bl al::AsyncFunctorThread::start
    stub = ctx.here()
    for w in (
        0x34000100,                          # +00 cbz w0, +20
        LDRX(8, 19, 0x18 // 8),              # +04 ldr x8, [x19, #0x18]: the HakoniwaSequence
        0x39400000 | 0x1f8 << 10 | 8 << 5 | 8,   # +08 ldrb w8, [x8, #0x1f8]: its initSystem has already run
        0x34000048,                          # +0c cbz w8, +14
        B(stub + 0x10, body),                # +10 already run: make the first scene now
        LDRX(0, 19, 0x68 // 8),              # +14 ldr x0, [x19, #0x68]: the InitSystem thread
        BL(stub + 0x18, start),              # +18
        B(stub + 0x1c, out),                 # +1c the next frame asks again
        LDRX(8, 19, 0x20 // 8),              # +20 ldr x8, [x19, #0x20]: the first scene
        0xB4000048,                          # +24 cbz x8, +2c
        B(stub + 0x28, check),               # +28 made: the 60 frame check, as shipped
        LDRX(0, 19, 0x68 // 8),              # +2c
        0x39400000 | 0x18 << 10,             # +30 ldrb w0, [x0, #0x18]: al::AsyncFunctorThread::isDone's one load
        CBNZW(0, stub + 0x34, stub + 0x3c),  # +34
        B(stub + 0x38, out),                 # +38 not done
        0xD5033BBF,                          # +3c dmb ish: see everything that thread wrote
        B(stub + 0x40, body),                # +40
    ): ctx.emit(w)
    ctx.put(first, [B(first, stub)], 'opening state: InitSystem runs to its end before the first scene is made')
    ctx.put(start_call, [NOP], 'opening state: InitSystem is already done here (was the call that started it)')


STUBS = {'dfc5bb2d13bddab19e37f703dc40dff8': init_system_first}

BINDING = [
    {'what': 'new game: InitSystem finishes before the first scene is made', 'now': 'build', 'goal': 'game', 'purpose': 'race',
     'why': 'two threads of one core and priority take turns on the console and run side by side here, where they write the same unlocked resource tables',
     'checked': '1.4.1 main in nxnative (8 of 62 cold starts crashed without it on a Mac; fresh-save starts with it)'},
]
