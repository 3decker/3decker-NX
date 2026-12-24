"""The code fixes that make a game's code be written again in 1.8.0, on made-up modules (no game files): the memory region lock of Xenoblade Chronicles 2 and the screen picker fix
of Tears of the Kingdom (both searches and their tests from nxnative, MIT, seedds), and the words kept to one build (Pokemon Legends: Arceus, Xenoblade Chronicles: Definitive Edition,
Super Mario Odyssey), run by a small interpreter of the few instructions they use."""
import contextlib
import importlib.util
import io
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest

REPO = Path(__file__).resolve().parents[3]
TOOLS = REPO / 'dm/tools'
sys.path.insert(0, str(TOOLS))
from nso_asm import ADDI, ADRP, B, BL, BLR, LDRX, NOP, STRX   # noqa: E402
from nso_match import Image, locate_stub, read_patch_table   # noqa: E402

RET, U64 = 0xD65F03C0, (1 << 64) - 1
ARCEUS, XCDE, SMO = 'aee8f150dda1b5a838806e1a5ea6827a', '92c78bb3dcbbc3f7a3caf601d7b85f7a', 'b424be150a8e7d78701cbe7a439d9ebf'


def MOVX(d, m): return 0xAA0003E0 | m << 16 | d


def profile(gid):
    spec = importlib.util.spec_from_file_location('patches_' + gid, REPO / 'dm/games' / gid / 'patches.py'); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m


def image(functions):
    """A MOD0 and .eh_frame_hdr describing the supplied functions."""
    out = bytearray(0x4000)
    struct.pack_into('<I', out, 4, 0x20)
    out[0x20:0x24] = b'MOD0'
    struct.pack_into('<ii', out, 0x30, 0x3000 - 0x20, 0x300c + len(functions) * 8 - 0x20)
    out[0x3000:0x3004] = bytes((1, 0x1b, 3, 0x3b))
    struct.pack_into('<iI', out, 0x3004, 0x3200 - 0x3004, len(functions))
    # A zR CIE with pcrel/sdata4 PCs and four-byte lengths.
    struct.pack_into('<II', out, 0x3200, 16, 0)
    out[0x3208:0x3211] = b'\x01zR\0\x04\x78\x1e\x01\x1b'
    for i, (start, words) in enumerate(sorted(functions.items())):
        struct.pack_into('<' + 'I' * len(words), out, start, *words)
        fde = 0x3240 + i * 24
        struct.pack_into('<ii', out, 0x300c + i * 8, start - 0x3000, fde - 0x3000)
        struct.pack_into('<IIiI', out, fde, 16, fde + 4 - 0x3200, start - (fde + 8), len(words) * 4)
    return out


class Located(unittest.TestCase):
    def setUp(self):
        try: import capstone   # noqa: F401
        except ImportError: self.skipTest('no capstone (android/environment.yml)')

    def test_totk_screen_pick_finalization(self):
        # Tears of the Kingdom's structural screen-pick finalization stub matches both default and reallocated registers and fails closed on broken assumptions.
        rule, = profile('0100F2C0115B6000').MATCH_STUBS['main']

        def build(*, mc_m=9, mc_f=8, mu_m=8, mu_f=9, im_m=8, im_f=9, im_r=21, im_use_got=True,
                  spr_s=21, reg_r=8, reg_c=1, gmc_s=0, gmc_d=8, gmc_mgr=20, gmc_use_got=True,
                  ren_off=0x128, spm_off=0xb00, fw_h=19, fw_w=20,
                  view_stride=0x158, spu_view_stride=None, mutex_off=0x28, vcnt_off=8, views_off=0x10,
                  list_off=0x120, head_off=0x128, noff_off=0x134, slot_cap_off=0x24,
                  rbbuf_off=0x98, ub_off=0x80, stride_off=0xc0, align_vt_off=0x28, tbl_off=0x10, field0_off=4,
                  spr_add_ub=False, spr_cse_align=False,
                  mu_global=0x3820, mc_branch_bhs=False, drop_mu=False, drop_im=False,
                  drop_spr=False, bad_spr_layout=False, drop_spr_tbl=False, bad_spr_tbl_base=False,
                  drop_spr_deref=False, drop_spr_f0=False, bad_spr_add=False, bad_spr_tbnz=False,
                  bad_spr_align_vcall=False, bad_spr_stride_math=False, bad_spr_stride_src=False, bad_spr_ub=False,
                  drop_reg=False, bad_reg_cap=False, reg_late_mov=False, reg_branch_mov=False,
                  reg_merge_mov=False, reg_xzr_sp=False, reg_post_clobber=False, reg_saved_callee=False,
                  reg_ind_br_merge=False, spr_late_mov=False, bad_spu_layout=False, bad_spu_clobber=False,
                  bad_spm_off=False, bad_gmc_skip=False, bad_gmc_prefix=False, bad_gmc_mgr=False,
                  drop_fw=False, dup_mc=False, mc_split=None):
            mc_at, mu_at, gmc_at, im_at, spr_at = 0x100, 0x300, 0x500, 0x700, 0x900
            reg_at, spu_at, spm_upd_at, ren_upd_at, fw_at = 0xa80, 0xb80, 0xd00, 0xe00, 0xe80
            lock_at, unlock_at = 0xf00, 0xf20
            mc_global, im_got, mgr_global, mgr_got = 0x3820, 0x2800, 0x3880, 0x2880
            if spu_view_stride is None: spu_view_stride = view_stride

            def make_mc(at):
                a, b_reg, c_reg = 11, 10, 12
                loop = [
                    0xf8408400 | (b_reg << 5) | a,                       # ldr xA, [xB], #8
                    0xf9400000 | (a << 5) | a,                           # ldr xA, [xA]
                    0xb9401800 | (a << 5) | a,                           # ldr wA, [xA, #0x18]
                    0x6b00001f | (a << 16) | (mc_m << 5),                # cmp wM, wA
                    0x1a808000 | (a << 16) | (mc_m << 5) | mc_m,         # csel wM, wM, wA, hi
                    0xf1002000 | (c_reg << 5) | c_reg,                   # subs xC, xC, #8
                    0x54ffff41,                                          # b.ne -24
                ]
                if mc_split: loop[-1:] = [mc_split, 0x17fffff9, 0x2a1f03e0 | mc_m]   # 1.5.0: b.eq out; b -28; mov wM, wzr
                adrp_pc = at + len(loop) * 4
                return loop + [
                    ADRP(mc_f, adrp_pc, mc_global),
                    ADDI(mc_f, mc_f, mc_global & 0xfff),
                    LDRX(mc_f, mc_f, 0),
                    0xb9400c00 | (mc_f << 5) | mc_f,                     # ldr wF, [xF, #0xc]
                    0x6b00001f | (mc_f << 16) | (mc_m << 5),             # cmp wM, wF  (+44)
                    0x54000062,                                          # b.hs +12 -> wait_bb (+48 -> +60)
                    0x52800020,                                          # mov w0, #1 (+52)
                    RET,                                                 # ret (+56)
                    0x2a1f03e0,                                          # wait_bb: mov w0, wzr (+60)
                    B(at + 64, at + 48) if mc_branch_bhs else RET,
                ]

            def make_mu(at):
                if drop_mu: return [NOP, RET]
                a, b_reg, c_reg = 11, 10, 12
                loop = [
                    0xf8408400 | (b_reg << 5) | a,
                    0xf9400000 | (a << 5) | a,
                    0xb9401800 | (a << 5) | a,
                    0x6b00001f | (a << 16) | (mu_m << 5),
                    0x1a808000 | (a << 16) | (mu_m << 5) | mu_m,
                    0xf1002000 | (c_reg << 5) | c_reg,
                    0x54ffff41,
                    B(at + 28, at + 36),
                    0x2a1f03e0 | mu_m,
                ]
                adrp_pc = at + len(loop) * 4
                return loop + [
                    ADRP(mu_f, adrp_pc, mu_global),
                    ADDI(mu_f, mu_f, mu_global & 0xfff),
                    LDRX(mu_f, mu_f, 0),
                    0xb9400c00 | (mu_f << 5) | mu_f,
                    0x6b00001f | (mu_f << 16) | (mu_m << 5),
                    0x1a9f27e0,                                          # cset w0, lo
                    RET,
                ]

            def make_im(at):
                if drop_im: return [NOP, RET]
                return [
                    ADRP(im_f, at, im_got if im_use_got else mc_global),
                    NOP,
                    LDRX(im_f, im_f, (im_got & 0xfff) // 8) if im_use_got else ADDI(im_f, im_f, mc_global & 0xfff),
                    LDRX(im_f, im_f, 0),
                    0xb9400c00 | (im_f << 5) | im_f,
                    0x6b00001f | (im_f << 16) | (im_m << 5),
                    0x1a9f27e0 | im_r,                                   # cset wR, lo
                    RET,
                ]

            def make_spr(at):
                if drop_spr: return [NOP, RET]
                a_reg, c_reg = 8, 22
                ub_reg = spr_s
                rb_reg, view_reg, st_reg = 19, 20, 25
                ins = [
                    0xb9400000 | ((vcnt_off // 4) << 10) | (0 << 5) | 8,               # ldr w8, [x0, #vcnt_off]
                    LDRX(10, 12 if spr_late_mov else 0, (0x48 if spr_late_mov else views_off) // 8),  # ldr x10, [xSp, #views_off]
                    *( [MOVX(12, 0)] if spr_late_mov else [] ),                        # late mov x12, x0 after views load
                    0x52800000 | (view_stride << 5) | 9,                               # mov w9, #view_stride
                    0x9b200000 | (9 << 16) | (10 << 10) | (8 << 5) | view_reg,         # smaddl xView, w8, w9, x10
                ]
                if bad_spr_ub:
                    ins += [MOVX(ub_reg, 10), NOP]
                elif spr_add_ub:
                    ins += [ADDI(ub_reg, view_reg, ub_off), NOP]
                else:
                    ins += [
                        MOVX(ub_reg, view_reg),
                        0xf8400c00 | ((ub_off & 0x1ff) << 12) | (ub_reg << 5) | 8,     # ldr x8, [xUb, #ub_off]!
                    ]
                if spr_add_ub:
                    # Direct stride load from xView, no pre-indexed xSt.
                    ins.append(NOP)
                else:
                    ins += [
                        MOVX(st_reg, view_reg),
                        0xb8400c00 | ((stride_off & 0x1ff) << 12) | (st_reg << 5) | 11,  # ldr w11, [xSt, #stride_off]!
                    ]
                # Readback slot calculation block:
                if spr_add_ub:
                    ins.append(NOP if bad_spr_stride_src else (0xb9400000 | ((stride_off // 4) << 10) | (view_reg << 5) | 24))
                    ins.append(NOP if bad_spr_layout else LDRX(rb_reg, view_reg, rbbuf_off // 8))
                else:
                    ins += [
                        0x52800000 | (view_stride << 5) | 8,                           # mov w8, #view_stride
                        NOP if bad_spr_stride_src else (0xb9400000 | (st_reg << 5) | 24),  # ldr w24, [xSt]
                        0x9b200000 | (8 << 16) | (10 << 10) | (2 << 5) | 8,            # smaddl x8, w2, w8, x10
                        NOP if bad_spr_layout else LDRX(rb_reg, 8, rbbuf_off // 8),    # ldr xRb, [x8, #rbbuf_off]
                    ]
                # First getAlign() vtable call on xUb:
                ins += [
                    MOVX(0, ub_reg),
                    LDRX(8, ub_reg, 0),
                    LDRX(8, 8, align_vt_off // 8),
                    BLR(8),
                ]
                if spr_cse_align:
                    ins += [
                        0x2a0003e0 | (0 << 16) | 26,                                   # mov w26, w0
                        0x0b000000 | (26 << 16) | (24 << 5) | 8,                       # add w8, w24, w26
                        0x51000400 | (8 << 5) | 24,                                    # sub w24, w8, #1
                        NOP if bad_spr_stride_math else (0x4b0003e0 | (26 << 16) | 8), # neg w8, w26
                    ]
                else:
                    vt2 = align_vt_off + 8 if bad_spr_align_vcall else align_vt_off
                    ins += [
                        0x0b000000 | (0 << 16) | (24 << 5) | 8,                        # add w8, w24, w0
                        MOVX(0, ub_reg),
                        0x51000400 | (8 << 5) | 24,                                    # sub w24, w8, #1
                        LDRX(8, ub_reg, 0),
                        LDRX(8, 8, vt2 // 8),
                        BLR(8),
                        NOP if bad_spr_stride_math else (0x4b0003e0 | (0 << 16) | 8),  # neg w8, w0
                    ]
                ins += [
                    0x0a000000 | (8 << 16) | (24 << 5) | 8,                            # and w8, w24, w8
                    0x9ba00000 | (8 << 16) | (rb_reg << 10) | (9 << 5) | rb_reg,       # umaddl xRb, w9, w8, xRb
                    # Member-table dereference chain feeding xS:
                    NOP if drop_spr_tbl else LDRX(8, view_reg if bad_spr_tbl_base else ub_reg, tbl_off // 8),
                    NOP if drop_spr_deref else LDRX(8, 8, 0),
                    NOP if drop_spr_f0 else (0xb9400000 | ((field0_off // 4) << 10) | (8 << 5) | 8),
                    0x8b000000 | (rb_reg << 16) | (8 << 5) | (12 if bad_spr_add else spr_s),
                    0x39402000 | (c_reg << 5) | 8,                                     # ldrb w8, [xC, #8]
                ]
                tbnz_idx = len(ins)
                cb_idx = tbnz_idx + 2
                tbnz_delta = 1 if bad_spr_tbnz else (cb_idx - tbnz_idx)
                ins += [
                    0x37080000 | ((tbnz_delta & 0x3fff) << 5) | 8,                     # tbnz w8, #1, cb_idx
                    RET,
                    # Pointer-callback dispatch:
                    LDRX(a_reg, c_reg, 0),
                    MOVX(0, c_reg),
                    LDRX(1, spr_s, 2),                                                 # ldr x1, [xS, #0x10]
                    LDRX(a_reg, a_reg, 3),                                             # ldr xA, [xA, #0x18]
                    BLR(a_reg),
                    0x39402000 | (c_reg << 5) | 8,                                     # ldrb w8, [xC, #8]
                    B(at + (cb_idx + 6) * 4, at + (cb_idx + 7) * 4),
                    RET,
                ]
                return ins

            def make_reg(at):
                if drop_reg: return [NOP, RET]
                cap_base = 12 if (bad_reg_cap or reg_late_mov or reg_branch_mov or reg_merge_mov or reg_ind_br_merge) else (
                    31 if reg_xzr_sp else (19 if reg_saved_callee else 0))
                cap_off = 0x48 if (reg_late_mov or reg_branch_mov or reg_merge_mov or reg_xzr_sp or reg_ind_br_merge) else slot_cap_off
                prefix = []
                if reg_branch_mov:
                    # Sibling returning branch assigns mov x12, x0 without flowing to the load.
                    prefix = [
                        0xb4000041,                                                    # cbz x1, +8 (sibling)
                        B(at + 4, at + 16),                                            # b body
                        MOVX(12, 0),                                                   # mov x12, x0 (returning branch)
                        RET,
                    ]
                elif reg_merge_mov:
                    # Only one of two incoming paths assigns mov x12, x0 before merging at the load.
                    prefix = [
                        0xb4000041,                                                    # cbz x1, +8 (assign)
                        B(at + 4, at + 12),                                            # b body
                        MOVX(12, 0),                                                   # mov x12, x0 (one path only)
                    ]
                elif reg_ind_br_merge:
                    # Unvisited switch case after br x8 merges into body without mov x12, x0.
                    prefix = [
                        0xb4000061,                                                    # cbz x1, +12 (default)
                        0xd61f0100,                                                    # br x8 (jump table)
                        B(at + 8, at + 16),                                            # case0 (unreachable directly) -> body
                        MOVX(12, 0),                                                   # default: mov x12, x0 -> body
                    ]
                elif reg_xzr_sp:
                    prefix = [0xaa0003ff]                                              # mov xzr, x0
                elif reg_saved_callee:
                    # Realistic prologue: save x0 in x19, call lock_fn (clobbering x0..x18), skip an early-return block.
                    prefix = [
                        MOVX(19, 0),                                                   # mov x19, x0
                        BL(at + 4, lock_at),                                           # bl lock_fn
                        0xb5000041,                                                    # cbnz x1, +8 (body)
                        RET,
                    ]
                body = [
                    0x3900d400 | (reg_c << 5) | 9,                                     # strb w9, [xC, #0x35] (slot[0])
                    0xb9400000 | ((cap_off // 4) << 10) | (cap_base << 5) | 10,        # ldr w10, [xBase, #cap_off]
                    0x1ac00800 | (10 << 16) | (9 << 5) | 11,                           # udiv w11, w9, w10
                    0x1b008000 | (10 << 16) | (9 << 10) | (11 << 5) | reg_r,           # msub wR, w11, w10, w9
                    0x3900d800 | (reg_c << 5) | reg_r,                                 # strb wR, [xC, #0x36] (slot[1])
                ]
                if reg_late_mov:
                    body.append(MOVX(12, 0))                                           # late mov x12, x0 after capacity load
                elif reg_post_clobber:
                    body.append(MOVX(0, 1))                                            # clobber x0 after capacity load (still valid)
                return prefix + body + [
                    0x52800040 | reg_r,                                                # mov wR, #2
                    0x3900dc00 | (reg_c << 5) | reg_r,                                 # strb wR, [xC, #0x37] (skip_frames)
                    RET,
                ]

            def make_fw(at):
                if drop_fw: return [NOP, RET]
                return [
                    LDRX(fw_w, fw_h, 1),                                 # ldr xW, [xH, #8]
                    0x9100c000 | (fw_w << 5),                            # add x0, xW, #0x30
                    0xaa1f03e1,                                          # mov x1, xzr
                    BL(at + 12, lock_at),                                # bl dtor_30
                    0x91002000 | (fw_w << 5),                            # add x0, xW, #8
                    BL(at + 20, lock_at),                                # bl dtor_8
                    MOVX(0, fw_w),                                       # mov x0, xW  (+24)
                    BL(at + 28, unlock_at),                              # bl free
                    STRX(31, fw_h, 1),                                   # str xzr, [xH, #8]
                    RET,
                ]

            def make_spu(at):
                sp_saved = 7 if bad_spu_clobber else 21
                return [
                    ADDI(19, 0, mutex_off),                                            # add x19, x0, #mutex_off
                    MOVX(sp_saved, 0),                                                 # mov xSp, x0 (sp)
                    MOVX(0, 19),                                                       # mov x0, x19
                    BL(at + 12, lock_at),                                              # bl lock_fn (clobbers x0..x18)
                    0xb9400000 | ((vcnt_off // 4) << 10) | (sp_saved << 5) | 9,        # ldr w9, [xSp, #vcnt_off]
                    0x52800000 | (spu_view_stride << 5) | 10,                          # mov w10, #view_stride
                    LDRX(8, sp_saved, views_off // 8),                                 # ldr x8, [xSp, #views_off]
                    0x9b200000 | (10 << 16) | (8 << 10) | (9 << 5) | 10,               # smaddl x10, w9, w10, x8
                    LDRX(12, 10, head_off // 8),                                       # ldr x12, [x10, #head_off]
                    ADDI(11, 10, list_off),                                            # add x11, x10, #list_off
                    0xeb00001f | (11 << 16) | (12 << 5),                               # cmp x12, x11
                    NOP if bad_spu_layout else (0xb9800000 | ((noff_off // 4) << 10) | (10 << 5) | 13),  # ldrsw x13, [x10, #noff_off]
                    0xcb000000 | (13 << 16) | (12 << 5) | 22,                          # sub x22, x12, x13
                    0x8b000000 | (13 << 16) | (22 << 5) | 28,                          # add x28, x22, x13
                    LDRX(28, 28, 1),                                                   # ldr x28, [x28, #8] (node->next)
                    BL(at + 60, spr_at),                                               # bl ScreenPicker::read
                    MOVX(0, 19),                                                       # mov x0, x19
                    B(at + 68, unlock_at),                                             # b unlock_fn
                ]

            def make_gmc(at):
                g_reg, a_reg, b_reg = 7, 9, 10
                cbz_imm = -3                                             # +44 -> +32
                bne_imm = (-8 if bad_gmc_skip else -9)                   # +68 -> +32 (or +36 when bad)
                mgr_tgt = mgr_got if gmc_use_got else mgr_global
                mgr_lo = LDRX(gmc_mgr, gmc_mgr, (mgr_got & 0xfff) // 8) if gmc_use_got else ADDI(gmc_mgr, gmc_mgr, mgr_global & 0xfff)
                return [
                    NOP if bad_gmc_mgr else ADRP(gmc_mgr, at, mgr_tgt),  # +0  adrp xMgr, page
                    NOP if bad_gmc_mgr else mgr_lo,                      # +4  ldr/add xMgr
                    NOP if drop_im else BL(at + 8, im_at),               # +8  call InstancedModel::isRenderFinished
                    LDRX(g_reg, gmc_mgr, 0),                             # +12 ldr xG, [xMgr]
                    LDRX(g_reg, g_reg, 0 if bad_gmc_prefix else ren_off // 8),  # +16 ldr xG, [xG, #ren_off]
                    0xb4000000 | ((3 & 0x7ffff) << 5) | g_reg,           # +20 cbz xG, skip (+32)
                    LDRX(g_reg, g_reg, 0xb70 // 8),                      # +24 ldr xG, [xG, #0xb70]
                    0xb5000000 | ((3 & 0x7ffff) << 5) | g_reg,           # +28 cbnz xG, guard (+40)
                    LDRX(gmc_d, gmc_s, 3),                               # +32 skip: ldr xD, [xS, #0x18]
                    RET,                                                 # +36
                    0xf9400400 | (g_reg << 5) | a_reg,                   # +40 guard: ldr xA, [xG, #8]
                    0xb4000000 | ((cbz_imm & 0x7ffff) << 5) | a_reg,     # +44 cbz xA, skip (+32)
                    0xf9400000 | (a_reg << 5) | a_reg,                   # +48 ldr xA, [xA]
                    0xf240001f | (a_reg << 5),                           # +52 tst xA, #1
                    0xf9400c00 | (gmc_s << 5) | b_reg,                   # +56 ldr xB, [xS, #0x18]
                    0x9a9f0000 | (a_reg << 5) | a_reg,                   # +60 csel xA, xA, xzr, eq
                    0xeb00001f | (a_reg << 16) | (b_reg << 5),           # +64 cmp xB, xA
                    0x54000001 | ((bne_imm & 0x7ffff) << 5),             # +68 b.ne skip (+32)
                    0x2a1f03e0,                                          # +72 mov w0, wzr
                    0x3900001f | (g_reg << 5),                           # +76 strb wzr, [xG]
                    RET,                                                 # +80
                ]

            fns = {
                mc_at: make_mc(mc_at), mu_at: make_mu(mu_at), gmc_at: make_gmc(gmc_at),
                im_at: make_im(im_at), spr_at: make_spr(spr_at), reg_at: make_reg(reg_at),
                spu_at: make_spu(spu_at), fw_at: make_fw(fw_at),
                spm_upd_at: [LDRX(0, 0, 1), BL(spm_upd_at + 4, spu_at), RET],
                ren_upd_at: [LDRX(0, 19, 0 if bad_spm_off else spm_off // 8), BL(ren_upd_at + 4, spm_upd_at), RET],
                lock_at: [RET], unlock_at: [RET],
            }
            if dup_mc: fns[0x1100] = make_mc(0x1100)
            out = image(fns)
            struct.pack_into('<Q', out, im_got, mc_global)
            struct.pack_into('<Q', out, mgr_got, mgr_global)
            return out

        for img, want_words, want_reg_word, want_reg_off in (
            (build(),
             (0x34000069, 0x31000d29, 0x340000a8, 0x31000d08, 0x1a9f27f5, STRX(31, 21, 2),
              LDRX(12, 12, (0x2880 & 0xfff) // 8), LDRX(12, 12, 0x128 // 8), LDRX(12, 12, 0xb00 // 8),
              LDRX(23, 26, 0x98 // 8), ADDI(25, 26, 0x80), LDRX(8, 8, 0x28 // 8), LDRX(11, 25, 0x10 // 8),
              STRX(31, 23, 2), LDRX(11, 0, 4), ADDI(0, 20, 0x40), BLR(8)),
             0x52800068, 20),
            (build(mc_m=13, mc_f=14, mu_m=15, mu_f=16, im_m=10, im_f=11, im_r=22, im_use_got=False,
                   spr_s=23, reg_r=12, reg_c=2, gmc_s=19, gmc_d=20, gmc_mgr=24, gmc_use_got=False,
                   ren_off=0x130, spm_off=0xb10, fw_h=21, fw_w=22,
                   view_stride=0x160, mutex_off=0x30, slot_cap_off=0x28, rbbuf_off=0xa8, ub_off=0x88,
                   stride_off=0xc8, align_vt_off=0x30, tbl_off=0x18, field0_off=8,
                   list_off=0x128, head_off=0x130, noff_off=0x13c, spr_add_ub=True, spr_cse_align=True),
             (0x3400006d, 0x31000dad, 0x340000af, 0x31000def, 0x31000d4a, 0x1a9f27f6, STRX(31, 23, 2),
              ADDI(12, 12, 0x3880 & 0xfff), LDRX(12, 12, 0x130 // 8), LDRX(12, 12, 0xb10 // 8),
              ADDI(0, 21, 0x30), LDRX(23, 26, 0xa8 // 8), ADDI(25, 26, 0x88), LDRX(8, 8, 0x30 // 8),
              LDRX(11, 25, 0x18 // 8), 0xb9400800 | (11 << 5) | 11, ADDI(26, 26, 0x160),
              STRX(31, 23, 2), LDRX(11, 19, 4), ADDI(0, 22, 0x40), BLR(8)),
             0x5280006c, 20),
            (build(mc_split=0x54000060), (0x34000069, 0x31000d29, 0x340000a8, 0x31000d08), 0x52800068, 20),   # b.eq +12, to the frame-counter load
            (build(reg_post_clobber=True), (0xb94026b6,), 0x52800068, 24),   # x0 clobbered after valid [x0, #0x24] load
            (build(reg_saved_callee=True), (0xb94026b6,), 0x52800068, 36),   # callee-saved x19 survives bl + branch to [x19, #0x24]
        ):
            matched, start, others = locate_stub(img, 0x2000, [rule], lambda _: None)
            self.assertEqual(
                (start, others['model unit render finished'], others['instanced model render finished'],
                 others['screen picker read'], others['screen picker register callback'],
                 others['game model controller try finalize'], others['pre actor model free wrapper']),
                (0x100, 0x300, 0x700, 0x900, 0xa80, 0x500, 0xe80),
            )
            emitted, puts, pos = [], [], [0x10000]
            def _emit(w, emitted=emitted, pos=pos): emitted.append(w); pos[0] += 4
            def _site(off, orig, img=img): self.assertEqual(img[off:off + len(bytes.fromhex(orig))].hex(), orig)
            def _put(off, words, why, puts=puts): puts.append((off, words))
            def _here(pos=pos): return pos[0]
            ctx = SimpleNamespace(here=_here, emit=_emit, site=_site, put=_put, base=start, others=others)
            matched['stub'](ctx)
            self.assertEqual(len(puts), 7)
            for w in want_words: self.assertIn(w, emitted)
            self.assertIn((0xa80 + want_reg_off, [want_reg_word]), puts)
            # 3DECKER-NX: a site the rewriter keeps for itself (the last one here) leaves the whole fix out, with nothing written
            before = len(emitted), len(puts)
            def _kept(off, orig, last=others['pre actor model free wrapper']):
                if off >= last: raise AssertionError('site is a rewrite site')
            out = io.StringIO()
            with contextlib.redirect_stdout(out): matched['stub'](SimpleNamespace(here=_here, emit=_emit, site=_kept, put=_put, base=start, others=others))
            self.assertEqual((len(emitted), len(puts)), before); self.assertIn('[RED]', out.getvalue())

        for bad_img, why in (
            (build(mu_global=0x3840), 'gsys frame counter global mismatch'),
            (build(mc_branch_bhs=True), 'ModelComponent::tryFinalize'),
            (build(mc_split=0x54000080), 'ModelComponent::tryFinalize'),   # b.eq past the start of the load
            (build(drop_mu=True), 'ModelUnit::isRenderFinished'),
            (build(drop_im=True), 'InstancedModel::isRenderFinished'),
            (build(drop_spr=True), 'ScreenPicker::read'),
            (build(bad_spr_layout=True), 'ScreenPicker::read'),
            (build(drop_spr_tbl=True), 'ScreenPicker::read'),
            (build(tbl_off=0x18), 'ScreenPicker::read'),                 # ub_off(0x80)+0x18 collides with rbbuf_off(0x98)
            (build(bad_spr_tbl_base=True), 'ScreenPicker::read'),
            (build(drop_spr_deref=True), 'ScreenPicker::read'),
            (build(drop_spr_f0=True), 'ScreenPicker::read'),
            (build(bad_spr_add=True), 'ScreenPicker::read'),
            (build(bad_spr_tbnz=True), 'ScreenPicker::read'),
            (build(bad_spr_align_vcall=True), 'ScreenPicker::read'),
            (build(bad_spr_stride_math=True), 'ScreenPicker::read'),
            (build(bad_spr_stride_src=True), 'ScreenPicker::read'),
            (build(bad_spr_ub=True), 'ScreenPicker::read'),
            (build(drop_reg=True), 'ScreenPicker::registerCallback'),
            (build(bad_reg_cap=True), 'ScreenPicker::registerCallback'),
            (build(reg_late_mov=True), 'ScreenPicker::registerCallback'),
            (build(reg_branch_mov=True), 'ScreenPicker::registerCallback'),
            (build(reg_merge_mov=True), 'ScreenPicker::registerCallback'),
            (build(reg_ind_br_merge=True), 'ScreenPicker::registerCallback'),
            (build(reg_xzr_sp=True), 'ScreenPicker::registerCallback'),
            (build(spr_late_mov=True), 'ScreenPicker::read'),
            (build(bad_spu_layout=True), 'ScreenPicker::update'),
            (build(bad_spu_clobber=True), 'ScreenPicker::update'),
            (build(spu_view_stride=0x160), 'view layout mismatch'),
            (build(bad_spm_off=True), 'ScreenPickerMgr'),
            (build(bad_gmc_skip=True), 'GameModelController::tryFinalize'),
            (build(bad_gmc_prefix=True), 'GameModelController::tryFinalize'),
            (build(bad_gmc_mgr=True), 'GameModelController::tryFinalize'),
            (build(drop_fw=True), 'PreActorModelHandle::freeWrapper'),
            (build(dup_mc=True), 'ModelComponent::tryFinalize'),
        ):
            messages = []
            self.assertIsNone(locate_stub(bad_img, 0x2000, [rule], messages.append))
            self.assertIn(why, messages[0])

    def test_monolith_region_lock_locator(self):
        rules = profile('0100E95004038000').MATCH_STUBS['main']

        def build(
            *,
            strings=(b'CloudTop', b'CloudData', b'CloudWork'),
            different_callee=False,
            wrap_and_w3=0x12000063,      # and w3, w3, #1
            wrap_w4=0x320003e4,          # mov w4, #1
            wrap_w5=0x321c03e5,          # mov w5, #0x10
            clobber_w3_after_and=False,
            branch_in_wrap=False,
            dup_clouddata=False,
        ):
            img = bytearray(0x4000)
            text_end = 0x2000
            struct.pack_into('<I', img, 4, 0x20)
            img[0x20:0x24] = b'MOD0'
            ro = 0x2200
            vas = {}
            for s in strings:
                img[ro:ro + len(s) + 1] = s + b'\0'
                vas[s] = ro
                ro += len(s) + 1
            if dup_clouddata:
                img[ro:ro + 10] = b'CloudData\0'

            impl = 0x1000
            wrap = 0x1100
            wrap2 = 0x1200
            init = 0x0400

            wrap_words = [
                0xd10083ff,             # sub sp, sp, #0x20
                wrap_and_w3,
                wrap_w4,
                wrap_w5,
            ]
            if clobber_w3_after_and:
                wrap_words.append(0x2a1f03e3)  # mov w3, wzr
            if branch_in_wrap:
                wrap_words.append(B(wrap + 4 * len(wrap_words), wrap + 4 * len(wrap_words) + 4))
            wrap_words.extend([
                BL(wrap + 4 * len(wrap_words), impl),
                0x910083ff,             # add sp, sp, #0x20
                0xd65f03c0,             # ret
                NOP,
            ])
            and_pc = wrap + 4
            impl_words = [NOP, 0xd65f03c0]

            top_va = vas.get(b'CloudTop', 0x2300)
            data_va = vas.get(b'CloudData', 0x2320)
            work_va = vas.get(b'CloudWork', 0x2340)

            code = []
            def emit(w): code.append(w)
            def pc(): return init + 4 * len(code)

            for va, callee in ((top_va, wrap), (data_va, wrap2 if different_callee else wrap), (work_va, wrap)):
                emit(ADRP(2, pc(), va))
                emit(ADDI(2, 2, va & 0xfff))
                emit(0x2a1f03e3)
                emit(BL(pc(), callee))
            emit(0xd65f03c0)

            funcs = {init: code, impl: impl_words, wrap: wrap_words}
            if different_callee:
                funcs[wrap2] = [0xd10083ff, wrap_and_w3, wrap_w4, wrap_w5, BL(wrap2 + 0x10, impl), 0x910083ff, 0xd65f03c0, NOP]

            # Build minimal eh_frame_hdr + eh_frame FDEs
            struct.pack_into('<ii', img, 0x30, 0x3000 - 0x20, 0x300c + len(funcs) * 8 - 0x20)
            img[0x3000:0x3004] = bytes((1, 0x1b, 3, 0x3b))
            struct.pack_into('<iI', img, 0x3004, 0x3200 - 0x3004, len(funcs))
            struct.pack_into('<II', img, 0x3200, 16, 0)
            img[0x3208:0x3211] = b'\x01zR\0\x04\x78\x1e\x01\x1b'
            for idx, (s, ws) in enumerate(sorted(funcs.items())):
                struct.pack_into('<' + 'I' * len(ws), img, s, *ws)
                fde = 0x3240 + idx * 24
                struct.pack_into('<ii', img, 0x300c + idx * 8, s - 0x3000, fde - 0x3000)
                struct.pack_into('<IIiI', img, fde, 16, fde + 4 - 0x3200, s - (fde + 8), 4 * len(ws))
            return img, text_end, and_pc

        # Matches Region::create wrapper with both orr and movz encodings for w4/w5.
        for w4, w5 in ((0x320003e4, 0x321c03e5), (0x52800024, 0x52800205)):
            img, te, and_pc = build(wrap_w4=w4, wrap_w5=w5)
            rule, start, others = locate_stub(img, te, rules, lambda _: None)
            sites, puts = [], []
            ctx = SimpleNamespace(site=lambda off, orig: sites.append((off, orig)), put=lambda off, words, why: puts.append((off, words)), base=start, others=others)
            rule['stub'](ctx)
            self.assertEqual((sites, puts), ([(and_pc, '63000012')], [(and_pc, [0x52800023])]))
            def refuse(off, orig): raise AssertionError('site is a rewrite site')
            with contextlib.redirect_stdout(io.StringIO()): rule['stub'](SimpleNamespace(site=refuse, put=lambda *a: puts.append(a), base=start, others=others))
            self.assertEqual(len(puts), 1)

        # Fails closed on every invalid variant.
        for label, (img, te, _) in (
            ('missing CloudData', build(strings=(b'CloudTop', b'CloudWork'))),
            ('duplicate CloudData string', build(dup_clouddata=True)),
            ('different callee', build(different_callee=True)),
            ('missing and w3', build(wrap_and_w3=NOP)),
            ('missing w4=#1', build(wrap_w4=NOP)),
            ('missing w5=#0x10', build(wrap_w5=NOP)),
            ('clobbered w3', build(clobber_w3_after_and=True)),
            ('branch in wrapper', build(branch_in_wrap=True)),
        ):
            self.assertIsNone(locate_stub(img, te, rules, lambda _: None), f'should fail closed for {label}')

    def test_gsys_model_cmd_pool_round_stub(self):
        rule, = profile('01007EF00011E000').MATCH_STUBS['main']; stub = rule['stub']

        def run_stub(others, got=0x1d6ea90):
            base, patch_base = 0xfafc1c, 0x1ea0000
            emitted, sites, puts = [], [], []
            ctx = SimpleNamespace(
                base=base, others=others,
                here=lambda: patch_base + 4 * len(emitted),
                emit=lambda w: emitted.append(w & 0xffffffff),
                site=lambda off, orig: sites.append((off, orig)),
                put=lambda off, words, why: puts.append((off, list(words), why)),
                found=dict(rule['reviewed'][0], got=got),
            )
            stub(ctx)
            return base, patch_base, emitted, sites, puts

        base, patch_base, words, sites, puts = run_stub({'GPUMemBlockBase::allocImpl': 0xebf740, 'GPUMemMgr::alloc': 0xec0640})
        site = base + 0xc1c
        self.assertEqual(sites, [(site, '01f57e92')])
        self.assertEqual(len(puts), 1)
        self.assertEqual(puts[0][0], site)
        self.assertEqual(puts[0][1], [B(site, patch_base)])
        self.assertEqual(len(words), 15)
        self.assertEqual(words[-1], B(patch_base + 56, site + 4))

        # Execute the emitted ARM64 sequence across all control-flow paths
        got, s_inst_ptr, mgr_ptr = 0x1d6ea90, 0x2000000, 0x3000000

        def eval_stub(x8_in, mgr_valid=True, flags=2, min_pool=0x4000):
            regs = {i: 0 for i in range(32)}
            regs[8] = x8_in
            mem64 = {got: s_inst_ptr, s_inst_ptr: mgr_ptr if mgr_valid else 0, mgr_ptr + 0x78: min_pool}
            mem8 = {mgr_ptr + 0x80: flags}
            hi_flag = False
            pc = patch_base
            for _ in range(32):
                if pc == site + 4:
                    return regs[1]
                idx = (pc - patch_base) // 4
                w = words[idx]
                if w == 0x927ef501: regs[1] = regs[8] & ~3
                elif w == 0x913ffc28: regs[8] = (regs[1] + 0xfff) & ((1 << 64) - 1)
                elif w == 0x9274cd08: regs[8] &= ~0xfff
                elif (w & 0x9f000000) == 0x90000000:
                    rd = w & 31
                    imm = (((w >> 5) & 0x7ffff) << 2 | (w >> 29) & 3) << 12
                    if imm & (1 << 32): imm -= 1 << 33
                    regs[rd] = (pc & ~0xfff) + imm
                elif (w & 0xffc00000) == 0xf9400000:
                    rd, rn, imm = w & 31, (w >> 5) & 31, ((w >> 10) & 0xfff) * 8
                    regs[rd] = mem64[regs[rn] + imm]
                elif (w & 0xff000000) == 0xb4000000:
                    rt = w & 31
                    imm = ((w >> 5) & 0x7ffff) << 2
                    if regs[rt] == 0: pc += imm; continue
                elif (w & 0xffc00000) == 0x39400000:
                    rd, rn, imm = w & 31, (w >> 5) & 31, (w >> 10) & 0xfff
                    regs[rd] = mem8[regs[rn] + imm]
                elif (w & 0x7f000000) == 0x37000000:
                    rt, bit, imm = w & 31, ((w >> 19) & 0x1f), ((w >> 5) & 0x3fff) << 2
                    if (regs[rt] >> bit) & 1: pc += imm; continue
                elif w == 0x913ffd29: regs[9] = (regs[9] + 0xfff) & ((1 << 64) - 1)
                elif w == 0x9274cd29: regs[9] &= ~0xfff
                elif w == 0xeb09011f: hi_flag = regs[8] > regs[9]
                elif w == 0x9a898101: regs[1] = regs[8] if hi_flag else regs[9]
                elif (w & 0xfc000000) == 0x14000000:
                    imm = w & 0x3ffffff
                    if imm & (1 << 25): imm -= 1 << 26
                    pc += imm * 4; continue
                else:
                    self.fail(f'unexpected stub word {w:#010x} at {pc:#x}')
                pc += 4
            self.fail('stub did not return to site + 4')

        self.assertEqual(eval_stub(0x2478 + 0x203), 0x4000)           # BotW FldObj_RuinStatueKnight_A-03: rounded to min_pool_size
        self.assertEqual(eval_stub(0x5200 + 0x203), 0x6000)           # larger than min_pool_size: rounded to 4 KB multiple
        self.assertEqual(eval_stub(0x3e00 + 0x203), 0x4000)           # exact min_pool_size boundary
        self.assertEqual(eval_stub(0x2478 + 0x203, min_pool=0x1500), 0x3000)  # non-4K min_pool_size rounds to 0x2000 < align4K(0x2678)
        self.assertEqual(eval_stub(0x2478 + 0x203, mgr_valid=False), 0x2678)  # null sInstance keeps original req_size
        self.assertEqual(eval_stub(0x2478 + 0x203, flags=3), 0x2678)          # single-block pool mode keeps original req_size

    def test_gsys_model_cmd_pool_locator(self):
        rule, = profile('01007EF00011E000').MATCH_STUBS['main']

        def make_img(*, r_tmp=8, r_size=19, flags_off=0x80, min_pool_off=0x78, via_wrapper=True,
                     clobber_scratch=False, omit_add200=False, omit_108=False, omit_ubfx=False):
            img = bytearray(0x4000)
            te = 0x2000
            struct.pack_into('<I', img, 4, 0x20); img[0x20:0x24] = b'MOD0'
            model_fn, alloc_wrap, alloc_impl, mgr_alloc = 0x200, 0x400, 0x500, 0x600
            target_alloc = alloc_wrap if via_wrapper else alloc_impl

            mws = [
                0x91080c00 | (r_size << 5) | r_tmp,                              # add xTmp, xSize, #0x203
                0x927ef401 | (r_tmp << 5),                                       # and x1, xTmp, #~3
                0x52800083,                                                      # mov w3, #4
                0x52800024,                                                      # mov w4, #1
                *([0xaa0903e2] if clobber_scratch else []),                      # optional mov x2, x9 (reads scratch x9!)
                BL(model_fn + 4 * (4 + int(clobber_scratch)), target_alloc),
                0x91080000 | (r_size << 5) | r_size if not omit_add200 else NOP, # add xSize, xSize, #0x200
                0xd65f03c0,
            ]
            wrap_ws = [BL(alloc_wrap, alloc_impl), 0x79005693, 0xd65f03c0]       # bl allocImpl; strh w19, [x20, #0x2a]; ret
            impl_ws = [
                0x3940a008,                                                      # ldrb w8, [x0, #0x28]
                0xf900181f,                                                      # str xzr, [x0, #0x30]
                0x7900541f,                                                      # strh wzr, [x0, #0x2a]
                ADRP(8, alloc_impl + 12, 0x2080),
                LDRX(8, 8, 0x80 // 8),
                0xf9400100,                                                      # ldr x0, [x8]
                BL(alloc_impl + 24, mgr_alloc),
                0xd65f03c0,
            ]
            mgr_ws = [
                0x913ffc68,                                                      # add x8, x3, #0xfff
                0x39400308 | (flags_off << 10),                                  # ldrb w8, [x24, #flags_off]
                0x36000088,                                                      # tbz w8, #0, +16
                0x52802108 if not omit_108 else NOP,                             # mov w8, #0x108
                0xd65f03c0,
                0xf9400308 | ((min_pool_off // 8) << 10),                        # ldr x8, [x24, #min_pool_off]
                0x913ffd08,                                                      # add x8, x8, #0xfff
                0x9274cd06,                                                      # and x6, x8, #~0xfff
                0x39400308 | (flags_off << 10),                                  # ldrb w8, [x24, #flags_off]
                0x53010508 if not omit_ubfx else NOP,                            # ubfx w8, w8, #1, #1
                0xd65f03c0,
            ]
            fns = {model_fn: mws, alloc_impl: impl_ws, mgr_alloc: mgr_ws}
            if via_wrapper:
                fns[alloc_wrap] = wrap_ws
            struct.pack_into('<ii', img, 0x30, 0x3000 - 0x20, 0x300c + len(fns) * 8 - 0x20)
            img[0x3000:0x3004] = bytes((1, 0x1b, 3, 0x3b))
            struct.pack_into('<iI', img, 0x3004, 0x3200 - 0x3004, len(fns))
            struct.pack_into('<II', img, 0x3200, 16, 0); img[0x3208:0x3211] = b'\x01zR\0\x04\x78\x1e\x01\x1b'
            for idx, (s, code) in enumerate(sorted(fns.items())):
                struct.pack_into('<' + 'I' * len(code), img, s, *code)
                fde = 0x3240 + idx * 24
                struct.pack_into('<ii', img, 0x300c + idx * 8, s - 0x3000, fde - 0x3000)
                struct.pack_into('<IIiI', img, fde, 16, fde + 4 - 0x3200, s - (fde + 8), 4 * len(code))
            return img, te, model_fn, alloc_impl, mgr_alloc

        # Matches BotW layout (via alloc wrapper) and shifted registers/offsets (direct allocImpl).
        for r_tmp, r_size, f_off, p_off, wrap in ((8, 19, 0x80, 0x78, True), (11, 21, 0x88, 0x80, False)):
            img, te, model_fn, alloc_impl, mgr_alloc = make_img(
                r_tmp=r_tmp, r_size=r_size, flags_off=f_off, min_pool_off=p_off, via_wrapper=wrap)
            _, base, others = locate_stub(img, te, [rule], lambda _: None); found = rule['locate'](Image(img, te))[1]
            self.assertEqual(base, model_fn)
            self.assertEqual(others, {'GPUMemBlockBase::allocImpl': alloc_impl, 'GPUMemMgr::alloc': mgr_alloc})
            self.assertEqual(found, {'site_off': 4, 'src_reg': r_tmp, 'adrp_off': 12, 'ldr_off': 16, 'got': 0x2080, 'flags_off': f_off, 'min_pool_off': p_off})

        for label, img, te in (
            ('live scratch x9 before bl', *make_img(clobber_scratch=True)[:2]),
            ('missing add +0x200', *make_img(omit_add200=True)[:2]),
            ('missing single-block 0x108', *make_img(omit_108=True)[:2]),
            ('missing flags ubfx', *make_img(omit_ubfx=True)[:2]),
        ):
            self.assertIsNone(locate_stub(img, te, [rule], lambda _: None), label)


def signed(n, bits): return n - (1 << bits) if n >> bits - 1 & 1 else n


class Cpu:
    """The few instructions the fixed code uses. drops: a store between the exclusive load and store loses the reservation (Snapdragon 8 Elite)"""
    def __init__(self, code, mem, drops=False, calls=None):
        self.code, self.mem, self.drops, self.calls = code, mem, drops, calls or {}
        self.x, self.held, self.trace = [0] * 32, None, []

    def step(self, pc):
        w, x, m = self.code[pc], self.x, self.mem
        rt, rn = w & 31, w >> 5 & 31
        if w & 0xFFFFFC00 == 0xC85FFC00: x[rt] = m.get(x[rn], 0); self.held = x[rn]
        elif w & 0xFFE0FC00 == 0xC800FC00:
            ok = self.held == x[rn]; self.held = None
            if ok: m[x[rn]] = 0 if rt == 31 else x[rt]
            x[w >> 16 & 31] = 0 if ok else 1
        elif w & 0xFFC00000 == 0xF9000000:
            m[x[rn] + (w >> 10 & 0xFFF) * 8] = 0 if rt == 31 else x[rt]
            if self.drops: self.held = None
        elif w & 0xFFC00000 == 0xF9400000: x[rt] = m.get(x[rn] + (w >> 10 & 0xFFF) * 8, 0)
        elif w & 0xFFC00000 == 0x39400000: x[rt] = m.get(x[rn] + (w >> 10 & 0xFFF), 0)
        elif w & 0x7E000000 == 0x34000000:
            v = x[rt] if w >> 31 else x[rt] & 0xFFFFFFFF
            if (v != 0) == bool(w >> 24 & 1): return pc + 4 * signed(w >> 5 & 0x7FFFF, 19)
        elif w >> 26 == 0b100101: t = pc + 4 * signed(w & 0x3FFFFFF, 26); self.trace.append(t); self.calls[t](self)
        elif w >> 26 == 0b000101: return pc + 4 * signed(w & 0x3FFFFFF, 26)
        elif w == 0xD5033BBF: self.trace.append('dmb')
        else: raise AssertionError(f'{w:08x} at {pc:#x}')
        return pc + 4

    def run(self, pc, limit=200):
        """The address outside the code it ends at, or None when it still runs after limit steps"""
        for _ in range(limit):
            if pc not in self.code: return pc
            pc = self.step(pc)
        return None


def words(hexes): b = bytes.fromhex(hexes); return struct.unpack(f'<{len(b) // 4}I', b)


class OneBuild(unittest.TestCase):
    def test_arceus_loops(self):
        cuts = read_patch_table(REPO / 'dm/games/01001F5010DFA000/patches.tsv')['CUTS']
        self.assertEqual(set(cuts), {ARCEUS})
        loads = {0x1e916bc: (0xC85FFD09, 9, 8, 0xA0), 0x1a5aea8: (0xC85FFF48, 8, 26, 0x88)}   # ldaxr x9,[x8]; ldaxr x8,[x26]
        self.assertEqual({c[0] for c in cuts[ARCEUS]}, set(loads))
        for off, old, new, _ in cuts[ARCEUS]:
            load, value, lock, slot = loads[off]
            def run(body, drops):
                c = Cpu({off - 4: load, **{off + 4 * i: w for i, w in enumerate(words(body))}}, {0x5000: 0x1234}, drops)
                c.x[lock], c.x[31] = 0x5000, 0x9000
                return c.run(off - 4), c.mem.get(0x5000), c.mem.get(0x9000 + slot), c.x[value]
            done = off + 12, 0, 0x1234, 0x1234   # past the loop, the lock word cleared, its old value on the stack and in the register
            self.assertEqual(run(old, False)[:3], done[:3])
            self.assertIsNone(run(old, True)[0])   # the freeze
            for drops in (False, True): self.assertEqual(run(new, drops), done)

    def test_xenoblade_de_word(self):
        t = read_patch_table(REPO / 'dm/games/0100FF500E34A000/patches.tsv')
        self.assertEqual([c[:3] for c in t['CUTS'][XCDE]], [(0x6f6758, '63000012', '23008052')]); self.assertEqual(set(t['CUTS']), {XCDE})

    def test_odyssey_opening_order(self):
        t = read_patch_table(REPO / 'dm/games/0100000000010000/patches.tsv'); step = t['FRAME_STEP'][SMO]
        self.assertEqual(set(t['FRAME_STEP']), {SMO}); self.assertFalse(step.reads_state)   # no frame clock
        code, sites, puts, at = {}, {}, {}, [0x14C0000]
        def emit(w): code[at[0]] = w; at[0] += 4
        step(SimpleNamespace(here=lambda: at[0], emit=emit, site=lambda o, b: sites.update({o: b}), put=lambda o, w, why: puts.update({o: w})))
        self.assertEqual(sites, {0x4b8d48: 'a0040036', 0x4b8dbc: '29cf0b94'}); self.assertEqual(puts[0x4b8dbc], [NOP])
        code[0x4b8d48], = puts[0x4b8d48]
        self.opening(code, 0x4b8d48, 0x4b8d4c, 0x4b8ddc, 0x4b8e04, 0x7aca60, 0x7acaa0)

    def opening(self, code, first_at, SCENE, CHECK, OUT, START, DONE):
        thread = {'done': 0}
        def is_done(c): c.x[0] = thread['done']
        def frame(first, seq_done, scene):
            c = Cpu(code, {0x1018: 0x2000, 0x1020: scene, 0x1068: 0x3000, 0x2000 + 0x1f8: seq_done, 0x3018: thread['done']},
                    calls={START: lambda c: self.assertEqual(c.x[0], 0x3000), DONE: is_done})
            c.x[19], c.x[0] = 0x1000, first
            return c.run(first_at), c.trace
        ask = [DONE] if DONE else []   # None: the load itself, no call
        self.assertEqual(frame(1, 0, 0), (OUT, [START]))              # first step: InitSystem alone
        self.assertEqual(frame(0, 0, 0), (OUT, ask))                  # still running: no scene, no second start
        thread['done'] = 1
        self.assertEqual(frame(0, 1, 0), (SCENE, [*ask, 'dmb']))      # done: the scene, after a barrier
        self.assertEqual(frame(0, 1, 0x7000), (CHECK, []))            # from then on as shipped
        self.assertEqual(frame(1, 1, 0), (SCENE, []))                 # InitSystem ran before this state: the scene at once

    def test_odyssey_switch_2_opening_order(self):
        f = REPO / 's2/dm/games/0400000000010000/patches.py'
        spec = importlib.util.spec_from_file_location('smo_s2', f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        (_, stub), = m.STUBS.items()
        code, sites, puts, at = {}, {}, {}, [0x1800000]
        def emit(w): code[at[0]] = w; at[0] += 4
        stub(SimpleNamespace(here=lambda: at[0], emit=emit, site=lambda o, b: sites.update({o: b}), put=lambda o, w, why: puts.update({o: w})))
        self.assertEqual(sites, {0x4a3a88: 'a0040036', 0x4a3afc: 'f51d1494'}); self.assertEqual(puts[0x4a3afc], [NOP])
        tbz, call = words(sites[0x4a3a88])[0], words(sites[0x4a3afc])[0]   # the original words name the check and the start function themselves
        self.assertEqual(0x4a3a88 + 4 * signed(tbz >> 5 & 0x3FFF, 14), 0x4a3b1c); self.assertEqual(0x4a3afc + 4 * signed(call & 0x3FFFFFF, 26), 0x9ab2d0)
        code[0x4a3a88], = puts[0x4a3a88]
        self.opening(code, 0x4a3a88, 0x4a3a8c, 0x4a3b1c, 0x4a3b44, 0x9ab2d0, None)


if __name__ == '__main__': unittest.main()
