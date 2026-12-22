# Unravel Two (0100E5D00CC0C000): changes to the game's own module, by NSO build ID.
# Nintendo SDK changes belong to dm/tools/sdk_patches.py.
from nso_asm import B


def fix_particle_readback(ctx):
    """Guard particle GPU-readback live count and uninitialized particle state in main.

    Root cause:
      The current shader library (built from Data.kit.0) has no compute shaders, so every
      particle-simulation compute dispatch is skipped on Vulkan. On frame 4 of a level (shore),
      +0x419d0..+0x41a90 maps the emitter's 4-frame GPU->CPU readback ring (+0x108 + slot*0x78)
      and reads the unwritten NVN pool memory (+0x41a8c: ldr w8, [x8]) into emitter+0x80
      (observed leftover floats 0x3f424000 / 0x3f6f4475 from title-screen pool data). +0x3f924
      adds emitter+0x80 into psys+0xc60; when total > 0x01000000, next_pow2 reaches >= 0x02000000
      and the BuildSortArgs bitonic-sort loop (+0x45b68..+0x45f54: k <<= 8; while (k <= limit))
      overflows 32-bit k to 0 and loops forever past mSortBuffers[32] (+0x1390..+0x1e8f) in
      0x58-byte strides, hitting psys+0x1eb0 in nvnBufferGetAddress and atomically incrementing
      *(addr + 4) += 1 across the heap (+0x694f30) until FMOD crashes on +0x100000000 pointers.

    Fix / workaround:
      - +0x41a90 (workaround while compute shaders are missing; open: extract/add the runtime
        compute shaders to the shader library): if the readback count is >= 0x10000 (65,536
        particles in one emitter — unwritten pool garbage), treat it as 0; valid counts pass
        through unchanged once compute shaders run.
      - +0xec40: zero the three uninitialized local float stack slots ([sp, #4..#0xc]) read when
        the curve evaluator (+0x2f3f00) returns non-zero.
      - +0x37760: zero the five uninitialized bucket counts mBucketCount[0..4] (+0xc60..+0xc73)
        omitted by the particle system constructor.
    """
    s0 = 0xec40
    ctx.site(s0, 'ff4302d1')  # sub sp, sp, #0x90
    st0 = ctx.here()
    for word in (
        0xd10243ff,  # sub sp, sp, #0x90 (original)
        0xa9007fff,  # stp xzr, xzr, [sp] (zero [sp, #4], [sp, #8], [sp, #0xc])
    ):
        ctx.emit(word)
    ctx.emit(B(ctx.here(), s0 + 4))
    ctx.put(s0, [B(s0, st0)], 'particle spawn evaluator: zero uninitialized stack slots [sp, #4..#0xc]')

    s1 = 0x37760
    ctx.site(s1, '7f5a20b9')  # str wzr, [x19, #0x2058]
    st1 = ctx.here()
    for word in (
        0xb9205a7f,  # str wzr, [x19, #0x2058] (original)
        0xf906327f,  # str xzr, [x19, #0xc60]  (mBucketCount[0..1] = 0)
        0xf906367f,  # str xzr, [x19, #0xc68]  (mBucketCount[2..3] = 0)
        0xb90c727f,  # str wzr, [x19, #0xc70]  (mBucketCount[4] = 0)
    ):
        ctx.emit(word)
    ctx.emit(B(ctx.here(), s1 + 4))
    ctx.put(s1, [B(s1, st1)], 'particle system constructor: zero uninitialized mBucketCount[0..4] (+0xc60..+0xc73)')

    s2 = 0x41a90
    ctx.site(s2, '488300b9')  # str w8, [x26, #0x80]
    st2 = ctx.here()
    for word in (
        0x7140411f,  # cmp w8, #0x10, lsl #12  (>= 65536: unwritten GPU readback buffer)
        0x1a8823e8,  # csel w8, wzr, w8, hs
        0xb9008348,  # str w8, [x26, #0x80] (original)
    ):
        ctx.emit(word)
    ctx.emit(B(ctx.here(), s2 + 4))
    ctx.put(s2, [B(s2, st2)], 'particle GPU readback: zero bogus live count >= 65536 when compute dispatch is skipped')


fix_particle_readback.reads_state = False   # no frame clock: patch_nso.py runs it as a stub without a clock (no state page, no FPS_STATE_OFF)

# Polar's rewriter (Banana Native) reads this as STUBS; this fork's patch_nso.py has no STUBS table, and a FRAME_STEP that never reads the
# state page is the same thing here ("stubs without a clock": the same sites, puts and patch area). Until 2026-12-21 it was named STUBS
# and not applied.
FRAME_STEP = {
    'f04d4fe8bf580369c4a44a810645ece7': fix_particle_readback,  # 1.0.1 (v65536) main
}

# Unravel Two 1.0.1 main: the cameras follow a picture wider than 16:9 (Game settings > Aspect ratio / Screen
# shape; dm/host/android/unravel_wide.c, GPL-3.0-or-later). Five observation gates, the kind in the parameter's
# bits from 5 up (0 the builder's entry and the persistent camera's aspect store, s0 in the register of bits
# 0-4; 1 a stack camera's aspect store, s8). The callback does nothing unless DM_VK_PICTURE_ASPECT is wider
# than 16:9, and then only on a frame aspect (16:9 or the getter's snapped 1.6). PhyreEngine's aspect getter
# (main+0x209c40) and the screen-size fitter on it (main+0x391cd0) are deliberately not gated, so the frame
# stays 16:9 and only the projections widen (Hor+). Every original word is position independent and checked.
_UNR_WIDE = 41   # OBS_UNR_WIDE in dm/host/dm.h
