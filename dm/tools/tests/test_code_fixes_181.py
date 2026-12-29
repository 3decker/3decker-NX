"""The code fixes that make a game's code be written again in 1.8.1, on made-up modules (no game files): the exposure histogram's clear before its fill (The Witcher 3, Mario + Rabbids
Sparks of Hope), the culling counts' clear before the culling (Immortals Fenyx Rising) and the start order of HAL's Basil modules (Kirby and the Forgotten Land, Kirby's Return to
Dream Land Deluxe). The searches and most of their tests are from nxnative (https://github.com/seedds/nxnative, MIT; seedds: 7d04760d, 1cfd0499, 0f72835f, 4cf671e2). The replay
of the Kirby stub needs unicorn, and is skipped without it."""
import contextlib
import importlib
import importlib.util
import io
import os
from pathlib import Path
import re
import same_drive   # noqa: F401  (temporary files on this tree's drive)
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

REPO = Path(__file__).resolve().parents[3]
TOOLS = REPO / 'dm/tools'
sys.path.insert(0, str(TOOLS)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import nso_asm   # noqa: E402
from nso_match import MatchError, locate_stub, validate_stub   # noqa: E402
from test_match_stubs import branch_target, nso, text_with_functions   # noqa: E402

try: uc = importlib.import_module('unicorn')
except ImportError: uc = None

WITCHER, RABBIDS, FENYX, FORGOTTEN, DREAMLAND = '01003D100E9C6000', '0100317013770000', '01004A600EC0A000', '01004D300C5AE000', '01006B601380E000'
GAMES = (WITCHER, RABBIDS, FENYX, FORGOTTEN, DREAMLAND)


def profile(gid):
    spec = importlib.util.spec_from_file_location('patches_' + gid, REPO / 'dm/games' / gid / 'patches.py'); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m


def _synth_module(*, funcs, code_writes=(), ro_writes=(), imports=(), relas=(), text_end=0x2000, img_size=0x6000):
    """Build a minimal synthetic Module with MOD0, DT_JMPREL PLT imports, DT_RELA, code, and rodata."""
    img = bytearray(img_size)
    # MOD0 at 0x10 pointing to DT_DYNAMIC at text_end + 0x100
    dyn = text_end + 0x100
    struct.pack_into('<I', img, 4, 0x10)
    img[0x10:0x14] = b'MOD0'
    struct.pack_into('<i', img, 0x14, dyn - 0x10)
    strtab, symtab, jmprel, rela_base, got_base = (
        text_end + 0x200, text_end + 0x600, text_end + 0xa00, text_end + 0xd00, text_end + 0x1000
    )
    for off, words in code_writes:
        struct.pack_into(f'<{len(words)}I', img, off, *words)
    for off, data in ro_writes:
        img[off:off + len(data)] = data
    dyn_entries = []
    if imports:
        dyn_entries.extend([(5, strtab), (6, symtab), (23, jmprel), (2, 24 * len(imports)), (20, 7)])
        s_pos = strtab + 1
        for idx, (plt_pc, sym_name) in enumerate(imports, 1):
            raw = sym_name.encode('ascii') + b'\0'
            img[s_pos:s_pos + len(raw)] = raw
            struct.pack_into('<I', img, symtab + idx * 24, s_pos - strtab)
            s_pos += len(raw)
            got = got_base + idx * 8
            struct.pack_into('<QQq', img, jmprel + (idx - 1) * 24, got, (idx << 32) | 1026, 0)
            imm = ((got & ~0xfff) - (plt_pc & ~0xfff)) >> 12
            lo = (got & 0xfff) // 8
            struct.pack_into('<4I', img, plt_pc,
                             0x90000010 | ((imm & 3) << 29) | (((imm >> 2) & 0x7ffff) << 5),
                             0xf9400211 | (lo << 10),
                             0x91000210 | ((lo * 8) << 10),
                             0xd61f0220)
    if relas:
        dyn_entries.extend([(7, rela_base), (8, 24 * len(relas))])
        for idx, (slot, target) in enumerate(relas):
            struct.pack_into('<QQq', img, rela_base + idx * 24, slot, 1027, target)
    if dyn_entries:
        dyn_entries.append((0, 0))
        for i, (t, v) in enumerate(dyn_entries):
            struct.pack_into('<qQ', img, dyn + i * 16, t, v)
    from nso_match import Image
    mod = Image.__new__(Image)
    mod.image, mod.text_end, mod.functions = bytes(img), text_end, dict(funcs)
    mod.imports, mod.bodies, mod.fingerprints = None, {}, {}
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    mod.traps, mod.md = False, Cs(CS_ARCH_ARM64, CS_MODE_ARM); mod.md.detail = True   # as Image.__init__ sets them: a locator may decode with the matcher's own disassembler
    return mod


class Barriers(unittest.TestCase):
    def setUp(self):
        if importlib.util.find_spec('capstone') is None: self.skipTest('no capstone (android/environment.yml)')

    def test_witcher_3(self):
        m = profile('01003D100E9C6000')
        rule, = m.MATCH_STUBS['main']
        validate_stub(rule)
        locate = rule['locate']

        helper_addr = 0x800
        loader_addr = 0x1000
        bar_addr = 0x1200
        clear_addr = 0x1400
        eye_addr = 0x1800
        str_va = 0x6200
        bar_slot_va = 0x7660

        def b_imm26(op, pc, tgt):
            return op | (((tgt - pc) // 4) & 0x3ffffff)

        def build(
            *,
            got_indirect=True,
            include_string=True,
            barrier_mask=0x21,
            extra_bar_bl=False,
            drop_add40=False,
            drop_wg_calc=False,
            early_ret=False,
            drop_fill_dispatch=False,
        ):
            # Loader: adrp/add x1, "nvnCommandBufferBarrier"; blr x19; store x0 into GOT/global slot.
            lw = [
                nso_asm.ADRP(1, loader_addr, str_va),
                nso_asm.ADDI(1, 1, str_va & 0xfff),
                0xd63f0260,  # blr x19
                nso_asm.ADRP(8, loader_addr + 12, bar_slot_va),
            ]
            if got_indirect:
                lw.extend([
                    nso_asm.LDRX(8, 8, (bar_slot_va & 0xfff) // 8),
                    0xf9000100,  # str x0, [x8]
                ])
            else:
                lw.append(0xf9000100 | (((bar_slot_va & 0xfff) // 8) << 10))  # str x0, [x8, #off]
            lw.append(0xd65f03c0)

            # Barrier0x21: 0-arg 1-bl tail-call wrapper invoking nvnCommandBufferBarrier(cmd, 0x21).
            bw = [0xf81f0ffe]  # str x30, [sp, #-0x10]!
            if extra_bar_bl:
                bw.append(b_imm26(0x94000000, bar_addr + len(bw) * 4, helper_addr))
            bw.append(b_imm26(0x94000000, bar_addr + len(bw) * 4, helper_addr))
            bw.extend([
                0xf9412808,  # ldr x8, [x0, #0x250]
                0x52800001 | ((barrier_mask & 0xffff) << 5),
                0x91010100 if not drop_add40 else 0x91010500,  # add x0, x8, #0x40
                nso_asm.ADRP(8, bar_addr + (len(bw) + 3) * 4, bar_slot_va),
            ])
            if got_indirect:
                bw.extend([
                    nso_asm.LDRX(8, 8, (bar_slot_va & 0xfff) // 8),
                    0xf9400102,  # ldr x2, [x8]
                ])
            else:
                bw.append(nso_asm.LDRX(2, 8, (bar_slot_va & 0xfff) // 8))
            bw.extend([
                0xf84107fe,  # ldr x30, [sp], #0x10
                0xd61f0040,  # br x2
            ])

            # ClearBuffer: computes ((bytes >> 2) + 0x3f) >> 6, dispatches (w1, 1, 1) via vtable +0x68, ends with ret.
            cw = [0xd503201f] * 6
            if early_ret:
                cw.append(0xd65f03c0)
            cw.extend([
                0x52800022,  # mov w2, #1
                0x52800023,  # mov w3, #1
            ])
            if not drop_wg_calc:
                cw.extend([
                    0x53027d08,  # lsr w8, w8, #2
                    0x1100fd08,  # add w8, w8, #0x3f
                    0x53067d01,  # lsr w1, w8, #6
                ])
            cw.extend([
                0xf9400008,  # ldr x8, [x0]
                0xf9403508,  # ldr x8, [x8, #0x68]
                0xd63f0100,  # blr x8
            ])
            cw.extend([0xd503201f] * 6)
            ret_off = len(cw) * 4
            cw.append(0xd65f03c0)

            # Eye adaptation caller: bl ClearBuffer; ... fill dispatch ...; bl Barrier0x21; ret.
            ew = [
                0xd503201f,
                b_imm26(0x94000000, eye_addr + 4, clear_addr),
                0xd503201f,
            ]
            if not drop_fill_dispatch:
                ew.extend([
                    0x52800022,  # mov w2, #1
                    0x52800023,  # mov w3, #1
                    0xf9400008,  # ldr x8, [x0]
                    0xf9403508,  # ldr x8, [x8, #0x68]
                    0xd63f0100,  # blr x8
                ])
            ew.append(b_imm26(0x94000000, eye_addr + len(ew) * 4, bar_addr))
            ew.append(0xd65f03c0)

            ro_writes = [(str_va, b'nvnCommandBufferBarrier\x00')] if include_string else []
            mod = _synth_module(
                funcs={
                    helper_addr: helper_addr + 4,
                    loader_addr: loader_addr + len(lw) * 4,
                    bar_addr: bar_addr + len(bw) * 4,
                    clear_addr: clear_addr + len(cw) * 4,
                    eye_addr: eye_addr + len(ew) * 4,
                },
                code_writes=[
                    (helper_addr, [0xd65f03c0]),
                    (loader_addr, lw),
                    (bar_addr, bw),
                    (clear_addr, cw),
                    (eye_addr, ew),
                ],
                ro_writes=ro_writes,
                text_end=0x6000,
                img_size=0x10000,
            )
            return mod, ret_off

        for label, got_indirect in (('got_indirect', True), ('direct_global', False)):
            with self.subTest(label=label):
                mod, ret_off = build(got_indirect=got_indirect)
                self.assertEqual(locate(mod), (clear_addr, {'ret_off': ret_off}, {'barrier': bar_addr}))

        for label, bad_mod in (
            ('missing_string', build(include_string=False)[0]),
            ('wrong_barrier_mask', build(barrier_mask=0x12)[0]),
            ('extra_bar_bl', build(extra_bar_bl=True)[0]),
            ('missing_add40', build(drop_add40=True)[0]),
            ('missing_wg_calc', build(drop_wg_calc=True)[0]),
            ('early_ret', build(early_ret=True)[0]),
            ('missing_fill_dispatch', build(drop_fill_dispatch=True)[0]),
        ):
            with self.subTest(label=label):
                with self.assertRaises(MatchError):
                    locate(bad_mod)

    def test_sparks_of_hope(self):
        m = profile('0100317013770000')
        rule, = m.MATCH_STUBS['main']
        validate_stub(rule)
        locate = rule['locate']
        stub = rule['stub']

        nvn_init_fn, disp_fn, shared_init_fn, comp_fn = 0x100, 0x200, 0x300, 0x500
        str_clr, str_fil, str_buf, str_stg, str_bar, str_disp = 0x2100, 0x2180, 0x2200, 0x2240, 0x2280, 0x22c0
        g_bar, g_disp = 0x3108, 0x3110

        def build(*, ctx_reg=20, disp_reg=8, cbuf_off=0x2828, clear_sh_off=0x18, fill_sh_off=0x20, buf_off=0x28,
                  disp_vt_off=0x250, drop_clear_str=False, clear_has_barrier=False, add_mid_barrier=False,
                  bad_fill_vt=False):
            nvn_init_w = [
                nso_asm.ADRP(1, nvn_init_fn, str_bar),
                0x91000021 | ((str_bar & 0xfff) << 10),
                0xd63f0260,  # blr x19
                nso_asm.ADRP(8, nvn_init_fn + 12, g_bar),
                nso_asm.LDRX(8, 8, (g_bar & 0xfff) // 8),
                0xf9000100,  # str x0, [x8]
                nso_asm.ADRP(1, nvn_init_fn + 24, str_disp),
                0x91000021 | ((str_disp & 0xfff) << 10),
                0xd63f0260,  # blr x19
                nso_asm.ADRP(8, nvn_init_fn + 36, g_disp),
                nso_asm.LDRX(8, 8, (g_disp & 0xfff) // 8),
                0xf9000100,  # str x0, [x8]
                0xd65f03c0,
            ]
            disp_w = [
                0x52800008 | (cbuf_off << 5),   # movz w8, #cbuf_off
                nso_asm.ADDR(19, 0, 8),         # add x19, x0, x8
                nso_asm.ADRP(8, disp_fn + 8, g_disp),
                nso_asm.LDRX(8, 8, (g_disp & 0xfff) // 8),
                nso_asm.LDRX(8, 8),
                0xd63f0100,                     # blr x8
                0xd65f03c0,
            ]
            shared_init_w = [
                nso_asm.ADRP(0, shared_init_fn, str_clr),
                0x91000000 | ((str_clr & 0xfff) << 10),
                0xf9000260 | ((clear_sh_off // 8) << 10),   # str x0, [x19, #clear_sh_off]
                nso_asm.ADRP(0, shared_init_fn + 12, str_fil),
                0x91000000 | ((str_fil & 0xfff) << 10),
                0xf9000260 | ((fill_sh_off // 8) << 10),    # str x0, [x19, #fill_sh_off]
                nso_asm.ADRP(2, shared_init_fn + 24, str_buf),
                0x91000042 | ((str_buf & 0xfff) << 10),
                0xf9000260 | ((buf_off // 8) << 10),        # str x0, [x19, #buf_off]
                0xd65f03c0,
            ]
            comp_w = [
                0xf9400101 | ((clear_sh_off // 8) << 10),   # ldr x1, [x8, #clear_sh_off]
                0xd63f0100,                                 # blr x8 (SetComputeShader)
                0xaa0003e0 | (ctx_reg << 16),               # mov x0, x<ctx_reg>
                0x52800021,                                 # mov w1, #1
                0x52800022,                                 # mov w2, #1
                0x52800023,                                 # mov w3, #1
                nso_asm.LDRX(disp_reg, 8, disp_vt_off // 8),
                0x52800024 if clear_has_barrier else 0x2a1f03e4,  # mov w4, #1 / wzr
            ]
            clear_off = len(comp_w) * 4
            comp_w.append(nso_asm.BLR(disp_reg))
            comp_w.append(0xf9402e68)                       # ldr x8, [x19, #0x58] (overwrites x8)
            if add_mid_barrier:
                comp_w.append(nso_asm.ADRP(8, comp_fn + len(comp_w) * 4, g_bar))
                comp_w.append(nso_asm.LDRX(8, 8, (g_bar & 0xfff) // 8))
            comp_w.extend([
                0xf9400102 | ((buf_off // 8) << 10),        # ldr x2, [x8, #buf_off]
                0xf9400101 | ((fill_sh_off // 8) << 10),    # ldr x1, [x8, #fill_sh_off]
                0xd63f0100,                                 # blr x8 (SetComputeShader)
                0xaa0003e0 | (ctx_reg << 16),               # mov x0, x<ctx_reg>
                nso_asm.LDRX(disp_reg, 8, ((disp_vt_off + 8) if bad_fill_vt else disp_vt_off) // 8),
            ])
            fill_off = len(comp_w) * 4
            comp_w.extend([
                nso_asm.BLR(disp_reg),
                nso_asm.ADRP(2, comp_fn + (len(comp_w) + 1) * 4, str_stg),
                0x91000042 | ((str_stg & 0xfff) << 10),
                0xd65f03c0,
            ])
            cw = [(nvn_init_fn, nvn_init_w), (disp_fn, disp_w), (shared_init_fn, shared_init_w), (comp_fn, comp_w)]
            funcs = {addr: addr + len(ws) * 4 for addr, ws in cw}
            ro = [
                (str_fil, b'shaders/modules/graphics/postfx/hdr/histogram_compute.mshader\x00'),
                (str_buf, b'Gfx_Histogram/ComputeBuffer\x00'),
                (str_stg, b'Gfx_Histogram/Staging\x00'),
                (str_bar, b'nvnCommandBufferBarrier\x00'),
                (str_disp, b'nvnCommandBufferDispatchCompute\x00'),
            ]
            if not drop_clear_str:
                ro.append((str_clr, b'shaders/modules/graphics/postfx/hdr/histogram_compute_clear.mshader\x00'))
            return _synth_module(funcs=funcs, code_writes=cw, ro_writes=ro), clear_off, fill_off

        # Positive 1: canonical offsets/registers.
        mod1, c1_off, f1_off = build()
        start1, found1 = locate(mod1)
        self.assertEqual(start1, comp_fn)
        self.assertEqual(found1, {
            'clear_call': c1_off, 'fill_call': f1_off, 'ctx_reg': 20, 'disp_reg': 8, 'fill_disp_reg': 8,
            'cbuf_off': 0x2828, 'bar_got': g_bar - comp_fn,
        })

        # Positive 2: shifted offsets/registers + stub emission check.
        mod2, c2_off, f2_off = build(ctx_reg=22, disp_reg=9, cbuf_off=0x2830, clear_sh_off=0x28, fill_sh_off=0x30, buf_off=0x38, disp_vt_off=0x260)
        start2, found2 = locate(mod2)
        self.assertEqual((found2['ctx_reg'], found2['disp_reg'], found2['cbuf_off']), (22, 9, 0x2830))
        emitted, puts = [], []
        area = [0x10000]
        def emit(w):
            emitted.append(w)
            area[0] += 4
        ctx = SimpleNamespace(
            here=lambda: area[0], emit=emit, base=start2, others={}, found=found2,
            site=lambda a, orig: None, put=lambda a, ws, why: puts.append((a, ws)),
        )
        stub(ctx)
        self.assertEqual(len(puts), 1)
        self.assertEqual(puts[0][0], start2 + c2_off)
        self.assertEqual(emitted[1], nso_asm.BLR(9))
        self.assertEqual(emitted[2], 0x52800008 | (0x2830 << 5))
        self.assertEqual(emitted[3], nso_asm.ADDR(0, 22, 8))
        self.assertEqual(emitted[4], 0x52800621)

        # Fail-closed cases.
        for label, bad_mod in (
            ('missing_clear_str', build(drop_clear_str=True)[0]),
            ('clear_already_has_barrier', build(clear_has_barrier=True)[0]),
            ('existing_mid_barrier', build(add_mid_barrier=True)[0]),
            ('mismatched_fill_vt', build(bad_fill_vt=True)[0]),
        ):
            with self.subTest(label=label):
                with self.assertRaises(MatchError):
                    locate(bad_mod)

    def test_fenyx_rising(self):
        m = profile('01004A600EC0A000')
        rule, = m.MATCH_STUBS['main']
        validate_stub(rule)
        locate = rule['locate']
        stub = rule['stub']

        init_fn, ctor_fn, clear_fn, cull_fn, caller_fn, caller2_fn = 0x100, 0x200, 0x300, 0x400, 0x500, 0x600
        str_layout, str_bar, str_disp = 0x2100, 0x2140, 0x2180
        g_bar, g_disp = 0x3108, 0x3110

        def b_imm26(op, pc, tgt):
            return op | (((tgt - pc) // 4) & 0x3ffffff)

        def build(*, ctx_reg=19, binder_ctx=19, wrap_reg=21, cmd_off=0x258, cbuf_off=0x18,
                  drop_layout=False, add_mid_barrier=False, bad_cull_off=False, duplicate=False):
            # NVN proc-pointer initializer loading bar_str -> g_bar and disp_str -> g_disp.
            init_w = [
                nso_asm.ADRP(1, init_fn, str_bar),
                0x91000021 | ((str_bar & 0xfff) << 10),
                0xd63f0100,  # blr x8 (GetProcAddress)
                nso_asm.ADRP(8, init_fn + 12, g_bar),
                0xf9000100 | (((g_bar & 0xfff) // 8) << 10),  # str x0, [x8, #g_bar_lo]
                nso_asm.ADRP(1, init_fn + 20, str_disp),
                0x91000021 | ((str_disp & 0xfff) << 10),
                0xd63f0100,  # blr x8
                nso_asm.ADRP(8, init_fn + 32, g_disp),
                0xf9000100 | (((g_disp & 0xfff) // 8) << 10),  # str x0, [x8, #g_disp_lo]
                0xd65f03c0,
            ]
            # FillBatchInstanceBufferLayout constructor.
            ctor_w = [
                nso_asm.ADRP(1, ctor_fn, str_layout),
                0x91000021 | ((str_layout & 0xfff) << 10),
                0xd65f03c0,
            ]

            def make_binder(fn_addr, *, calls_ctor, b_cmd_off):
                w = [
                    0xaa0103e0 | binder_ctx,  # mov x<binder_ctx>, x1
                    0xd503201f,
                    0xd503201f,
                    0xd503201f,
                    0xd503201f,
                    0xd503201f,
                ]
                if calls_ctor:
                    w.append(b_imm26(0x94000000, fn_addr + len(w) * 4, ctor_fn))
                w.extend([
                    0xf9400008 | ((b_cmd_off // 8) << 10) | (binder_ctx << 5),   # ldr x8, [x<binder_ctx>, #cmd_off]
                    0xf9400100 | wrap_reg,                                       # ldr x<wrap>, [x8]
                    0x3900451f,                                                  # strb wzr, [x8, #0x11]
                    0x29442408 | (wrap_reg << 5),                                # ldp w8, w9, [x<wrap>, #0x20]
                    0x2a090101,                                                  # orr w1, w8, w9
                ])
                cbnz_i = len(w)
                w.append(0)  # patched below to cbnz w1, bar_i
                w.extend([
                    0xf900101f | (wrap_reg << 5),                                # str xzr, [x<wrap>, #0x20]
                    nso_asm.ADRP(8, fn_addr + (cbnz_i + 2) * 4, g_disp),
                    0xf9400000 | ((cbuf_off // 8) << 10) | (wrap_reg << 5),      # ldr x0, [x<wrap>, #cbuf_off]
                    nso_asm.LDRX(8, 8, (g_disp & 0xfff) // 8),
                    0x320003e2,                                                  # mov w2, #1
                    0x320003e3,                                                  # mov w3, #1
                    0xd63f0100,                                                  # blr x8
                    0xd65f03c0,
                ])
                bar_i = len(w)
                w[cbnz_i] = 0x35000001 | (((bar_i - cbnz_i) & 0x7ffff) << 5)
                w.extend([
                    nso_asm.ADRP(8, fn_addr + bar_i * 4, g_bar),
                    0xf9400000 | ((cbuf_off // 8) << 10) | (wrap_reg << 5),
                    nso_asm.LDRX(8, 8, (g_bar & 0xfff) // 8),
                    0xd63f0100,
                    b_imm26(0x14000000, fn_addr + (bar_i + 4) * 4, fn_addr + (cbnz_i + 1) * 4),
                ])
                return w

            def make_caller(fn_addr):
                w = [
                    0xaa0003e1 | (ctx_reg << 16),  # mov x1, x<ctx_reg>
                    0xaa1f03e5,                    # mov x5, xzr
                    0xaa1f03e6,                    # mov x6, xzr
                ]
                clear_off = len(w) * 4
                w.append(b_imm26(0x94000000, fn_addr + clear_off, clear_fn))
                w.append(0xf9400281)               # ldr x1, [x20] (clobbers x1, doesn't read x0/x8)
                if add_mid_barrier:
                    w.append(nso_asm.ADRP(8, fn_addr + len(w) * 4, g_bar))
                    w.append(nso_asm.LDRX(8, 8, (g_bar & 0xfff) // 8))
                w.append(0xaa0003e2 | (ctx_reg << 16))  # mov x2, x<ctx_reg>
                cull_off = len(w) * 4
                w.append(b_imm26(0x94000000, fn_addr + cull_off, cull_fn))
                w.append(0xd65f03c0)
                return w, clear_off, cull_off

            clear_w = make_binder(clear_fn, calls_ctor=True, b_cmd_off=cmd_off)
            cull_w = make_binder(cull_fn, calls_ctor=False, b_cmd_off=(cmd_off + 8) if bad_cull_off else cmd_off)
            c1_w, clear_off, cull_off = make_caller(caller_fn)
            cw = [(init_fn, init_w), (ctor_fn, ctor_w), (clear_fn, clear_w), (cull_fn, cull_w), (caller_fn, c1_w)]
            funcs = {addr: addr + len(ws) * 4 for addr, ws in cw}
            if duplicate:
                c2_w, _, _ = make_caller(caller2_fn)
                cw.append((caller2_fn, c2_w))
                funcs[caller2_fn] = caller2_fn + len(c2_w) * 4
            ro = [(str_bar, b'nvnCommandBufferBarrier\x00'), (str_disp, b'nvnCommandBufferDispatchCompute\x00')]
            if not drop_layout:
                ro.append((str_layout, b'FillBatchInstanceBufferLayout\x00'))
            return _synth_module(funcs=funcs, code_writes=cw, ro_writes=ro), clear_off, cull_off

        # Positive 1: canonical offsets/registers.
        mod1, c1_off, u1_off = build()
        start1, found1, others1 = locate(mod1)
        self.assertEqual((start1, others1), (caller_fn, {'clear': clear_fn, 'cull': cull_fn}))
        self.assertEqual(found1, {'clear_call': c1_off, 'cull_call': u1_off, 'ctx_reg': 19,
                                  'cmd_off': 0x258, 'cbuf_off': 0x18, 'barrier': g_bar - caller_fn})

        # Positive 2: reallocated registers and shifted struct offsets + stub emission check.
        mod2, c2_off, u2_off = build(ctx_reg=22, binder_ctx=23, wrap_reg=24, cmd_off=0x260, cbuf_off=0x20)
        start2, found2, others2 = locate(mod2)
        self.assertEqual(found2['ctx_reg'], 22)
        self.assertEqual((found2['cmd_off'], found2['cbuf_off']), (0x260, 0x20))
        emitted, puts = [], []
        area = [0x10000]
        def emit(w):
            emitted.append(w)
            area[0] += 4
        ctx = SimpleNamespace(
            here=lambda: area[0], emit=emit, base=start2, others=others2, found=found2,
            site=lambda a, orig: None, put=lambda a, ws, why: puts.append((a, ws)),
        )
        stub(ctx)
        self.assertEqual(len(puts), 1)
        self.assertEqual(puts[0][0], start2 + c2_off)
        self.assertEqual(emitted[2], nso_asm.LDRX(8, 22, 0x260 // 8))
        self.assertEqual(emitted[4], nso_asm.LDRX(0, 8, 0x20 // 8))

        # Fail-closed cases.
        for label, bad_mod in (
            ('missing_layout_str', build(drop_layout=True)[0]),
            ('existing_mid_barrier', build(add_mid_barrier=True)[0]),
            ('mismatched_cull_cmd_off', build(bad_cull_off=True)[0]),
            ('duplicate_pass', build(duplicate=True)[0]),
        ):
            with self.subTest(label=label):
                with self.assertRaises(MatchError):
                    locate(bad_mod)


CODE, ADD, EXECUTE, RUNNER, CREATE, ONSETUP, STOP = 0x100000, 0x110000, 0x120000, 0x130000, 0x140000, 0x150000, 0x160000
KIRBY = profile(FORGOTTEN)
DATA, SCRATCH, STACK, WORKER_STACK, OTHER_STACK = 0x200000, 0x208000, 0x300000, 0x320000, 0x340000
ONSETUP_CALL_OFF = 0x20
RUNNER_PROLOGUE = 'ff4307d1'  # sub sp, sp, #0x1d0

VARIANTS = [
    ('forgotten_land_args_0x80', 0x80, 'f657bda9'),
    ('dream_buffet_args_0x88', 0x88, 'fd7bbda9'),
]


@unittest.skipIf(uc is None, 'instruction replay needs unicorn')
class BasilReplay(unittest.TestCase):
    def run_variant(self, args_offset, execute_prologue):
        assert uc is not None
        arm = importlib.import_module('unicorn.arm64_const')
        vm = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        for address, size in ((CODE, 0x70000), (DATA, 0x10000), (STACK, 0x60000)):
            vm.mem_map(address, size)

        def put(address, value):
            vm.mem_write(address, struct.pack('<Q', value))

        def string(address):
            return bytes(vm.mem_read(address, 128)).split(b'\0', 1)[0].decode()

        context, args, owner, instance = DATA + 0x1000, DATA + 0x2000, DATA + 0x3000, DATA + 0x4020
        task_obj = DATA + 0x4800
        put(DATA, context)
        put(context + args_offset, args)
        put(args, owner)
        put(args + 8, instance)
        put(args + 16, DATA + 0x7000)
        put(instance - 8, DATA + 0x5000)
        put(DATA + 0x5008, DATA + 0x6000)
        put(task_obj + 0x10, instance)

        vm.mem_write(ADD, bytes.fromhex('ff0302d1'))  # sub sp, sp, #0x80
        vm.mem_write(EXECUTE, bytes.fromhex(execute_prologue))
        vm.mem_write(RUNNER, bytes.fromhex(RUNNER_PROLOGUE))
        onsetup_call = CREATE + ONSETUP_CALL_OFF
        vm.mem_write(onsetup_call - 4, struct.pack('<I', nso_asm.STP_PRE(29, 30, 31, -0x10)))
        vm.mem_write(onsetup_call, struct.pack('<I', nso_asm.BL(onsetup_call, ONSETUP)))
        vm.mem_write(onsetup_call + 4, struct.pack('<II', nso_asm.LDP_POST(29, 30, 31, 0x10), 0xd65f03c0))

        words = []

        def put_site(address, instructions, reason):
            vm.mem_write(address, struct.pack('<' + 'I' * len(instructions), *instructions))

        found = {
            'args_offset': args_offset,
            'add_prologue': 'ff0302d1',
            'execute_prologue': execute_prologue,
            'runner_prologue': RUNNER_PROLOGUE,
            'onsetup_call_off': ONSETUP_CALL_OFF,
        }
        ctx = SimpleNamespace(
            base=ADD,
            others={
                'execute and wait': EXECUTE,
                'task runner': RUNNER,
                'create master': CREATE,
                'ui onsetup': ONSETUP,
            },
            found=found,
            scratch=SCRATCH,
            here=lambda: CODE + 4 * len(words),
            emit=words.append,
            site=lambda address, original: self.assertEqual(
                bytes(vm.mem_read(address, len(bytes.fromhex(original)))), bytes.fromhex(original)
            ),
            put=put_site,
        )
        KIRBY.hal_basil_initialize_base_system(ctx)
        if words:
            vm.mem_write(CODE, struct.pack('<' + 'I' * len(words), *words))

        pending, executed, onsetup_ran = [], [], []
        state = {'base_ready': False, 'replace_tex_ready': False, 'create_in_base': False, 'other_thread_master': 0}

        def invoke_in_vm(entry, x0_val, stack_top):
            saved_regs = {r: vm.reg_read(r) for r in (
                arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X8, arm.UC_ARM64_REG_X9, arm.UC_ARM64_REG_X10,
                arm.UC_ARM64_REG_X11, arm.UC_ARM64_REG_X16, arm.UC_ARM64_REG_X17,
                arm.UC_ARM64_REG_X19, arm.UC_ARM64_REG_X20, arm.UC_ARM64_REG_X21, arm.UC_ARM64_REG_X29,
                arm.UC_ARM64_REG_X30, arm.UC_ARM64_REG_SP, arm.UC_ARM64_REG_PC,
            )}
            vm.reg_write(arm.UC_ARM64_REG_X0, x0_val)
            vm.reg_write(arm.UC_ARM64_REG_SP, stack_top)
            vm.reg_write(arm.UC_ARM64_REG_LR, STOP)
            vm.emu_start(entry, STOP, count=4000)
            self.assertEqual(vm.reg_read(arm.UC_ARM64_REG_PC), STOP)
            self.assertEqual(vm.reg_read(arm.UC_ARM64_REG_SP), stack_top)
            for r, val in saved_regs.items():
                vm.reg_write(r, val)

        def native_call(emu, pc, size, user):
            if pc == ADD + 4:
                self.assertEqual(emu.reg_read(arm.UC_ARM64_REG_SP) % 16, 0)
                self.assertEqual(emu.reg_read(arm.UC_ARM64_REG_X0), DATA)
                pending.append((string(DATA + 0x7000), bytes(vm.mem_read(DATA + 0x6000, 64)).split(b'\0', 1)[0].decode()))
                emu.reg_write(arm.UC_ARM64_REG_SP, emu.reg_read(arm.UC_ARM64_REG_SP) + 0x80)
                emu.reg_write(arm.UC_ARM64_REG_X0, 0xdead)
                emu.reg_write(arm.UC_ARM64_REG_PC, emu.reg_read(arm.UC_ARM64_REG_LR))
            elif pc == EXECUTE + 4:
                self.assertEqual(emu.reg_read(arm.UC_ARM64_REG_SP) % 16, 0)
                self.assertEqual(emu.reg_read(arm.UC_ARM64_REG_X0), DATA)
                # Adverse schedule: run InitializeInfo before any other queued task.
                batch = sorted(pending, key=lambda item: item[0] != 'InitializeInfo')
                pending.clear()
                for task_name, klass_name in batch:
                    vm.mem_write(DATA + 0x6000, klass_name.encode() + b'\0')
                    vm.mem_write(DATA + 0x7000, task_name.encode() + b'\0')
                    state['cur_task'] = task_name
                    invoke_in_vm(RUNNER, task_obj, WORKER_STACK + 0xfff0)
                emu.reg_write(arm.UC_ARM64_REG_SP, emu.reg_read(arm.UC_ARM64_REG_SP) + 0x30)
                emu.reg_write(arm.UC_ARM64_REG_PC, emu.reg_read(arm.UC_ARM64_REG_LR))
            elif pc == RUNNER + 4:
                self.assertEqual(emu.reg_read(arm.UC_ARM64_REG_SP) % 16, 0)
                task_name = state['cur_task']
                if task_name == 'InitializeBaseSystem':
                    state['base_ready'] = True
                    if state['create_in_base']:
                        # Call CreateMaster's OnSetup site on the SAME worker stack (offset -0x300).
                        cur_sp = emu.reg_read(arm.UC_ARM64_REG_SP)
                        invoke_in_vm(onsetup_call - 4, 0xaaaa0001, cur_sp - 0x300)
                        if state['other_thread_master']:
                            # Unrelated thread on a disjoint stack must NOT be deferred.
                            invoke_in_vm(onsetup_call - 4, state['other_thread_master'], OTHER_STACK + 0xfff0)
                elif task_name == 'InitializeInfo':
                    self.assertTrue(state['base_ready'], 'Info read BaseSystem manager before BaseSystem finished')
                    state['replace_tex_ready'] = True
                    cur_sp = emu.reg_read(arm.UC_ARM64_REG_SP)
                    invoke_in_vm(onsetup_call - 4, 0xbbbb0002, cur_sp - 0x300)
                executed.append(task_name)
                emu.reg_write(arm.UC_ARM64_REG_SP, emu.reg_read(arm.UC_ARM64_REG_SP) + 0x1d0)
                emu.reg_write(arm.UC_ARM64_REG_PC, emu.reg_read(arm.UC_ARM64_REG_LR))
            elif pc == ONSETUP:
                self.assertEqual(emu.reg_read(arm.UC_ARM64_REG_SP) % 16, 0)
                master = emu.reg_read(arm.UC_ARM64_REG_X0)
                if master == 0xaaaa0001:
                    self.assertTrue(
                        state['replace_tex_ready'],
                        'AdviceWindow.MasterImpl OnSetup ran before InitializeInfo created ReplaceTextureMaster',
                    )
                onsetup_ran.append(master)
                emu.reg_write(arm.UC_ARM64_REG_PC, emu.reg_read(arm.UC_ARM64_REG_LR))

        vm.hook_add(uc.UC_HOOK_CODE, native_call)

        def call(address):
            saved = {index: 0x900000 + index for index in range(19, 30)}
            for index, value in saved.items():
                vm.reg_write(getattr(arm, f'UC_ARM64_REG_X{index}'), value)
            vm.reg_write(arm.UC_ARM64_REG_X0, DATA)
            vm.reg_write(arm.UC_ARM64_REG_SP, STACK + 0xfff0)
            vm.reg_write(arm.UC_ARM64_REG_LR, STOP)
            vm.emu_start(address, STOP, count=8000)
            self.assertEqual(vm.reg_read(arm.UC_ARM64_REG_PC), STOP)
            self.assertEqual(vm.reg_read(arm.UC_ARM64_REG_SP), STACK + 0xfff0)
            for index, value in saved.items():
                self.assertEqual(vm.reg_read(getattr(arm, f'UC_ARM64_REG_X{index}')), value)

        def add(method, klass='Scn.Step.Modules'):
            vm.mem_write(DATA + 0x6000, klass.encode() + b'\0')
            vm.mem_write(DATA + 0x7000, method.encode() + b'\0')
            call(ADD)

        return add, call, pending, executed, onsetup_ran, state, put, args, owner

    def test_dependent_setup_waits_and_defers_base_system_ui_onsetup_until_info_finishes(self):
        for name, args_offset, execute_prologue in VARIANTS:
            with self.subTest(variant=name):
                add, call, pending, executed, onsetup_ran, state, put, args, owner = self.run_variant(
                    args_offset, execute_prologue
                )
                state['create_in_base'] = True
                state['other_thread_master'] = 0xcccc0003
                add('InitializeBaseSystem')
                # BaseSystem finished, other thread's master ran immediately, AdviceWindow (0xaaaa0001) is deferred.
                self.assertEqual(executed, ['InitializeBaseSystem'])
                self.assertEqual(onsetup_ran, [0xcccc0003])

                # An unrelated Parallel.Manager queue calling ExecuteAndWait must NOT flush our deferred OnSetup.
                put(args, owner + 0x400)
                call(EXECUTE)
                self.assertEqual(onsetup_ran, [0xcccc0003])
                put(args, owner)

                add('InitializeInfo')
                add('InitializeDecor')
                self.assertEqual([t for t, _ in pending], ['InitializeInfo', 'InitializeDecor'])
                call(EXECUTE)
                self.assertEqual(executed, ['InitializeBaseSystem', 'InitializeInfo', 'InitializeDecor'])
                # Info's own OnSetup ran during InitializeInfo, then deferred AdviceWindow flushed after ExecuteAndWait.
                self.assertEqual(onsetup_ran, [0xcccc0003, 0xbbbb0002, 0xaaaa0001])

    def test_other_methods_and_classes_do_not_drain_the_queue(self):
        for name, args_offset, execute_prologue in VARIANTS:
            with self.subTest(variant=name):
                add, _, pending, executed, _, _, _, _, _ = self.run_variant(args_offset, execute_prologue)
                for method, klass in [('OnUpdate', 'Scn.Step.Modules'),
                                      ('InitializeBaseSystemExtra', 'Scn.Step.Modules'),
                                      ('InitializeBaseSystem', 'Scn.Step.ModulesExtra'),
                                      ('InitializeBaseSystem', 'Other.Modules')]:
                    add(method, klass)
                self.assertEqual(len(pending), 4)
                self.assertFalse(executed)

    def test_null_instance_or_method_name_does_not_drain_or_fault(self):
        for name, args_offset, execute_prologue in VARIANTS:
            with self.subTest(variant=name):
                _, call, pending, executed, _, _, put, args, _ = self.run_variant(args_offset, execute_prologue)
                put(args + 16, 0)
                call(ADD)
                put(args + 16, DATA + 0x7000)
                put(args + 8, 0)
                call(ADD)
                self.assertEqual(len(pending), 2)
                self.assertFalse(executed)


class BasilStub(unittest.TestCase):
    def _check_variant(self, args_offset, execute_prologue):
        words, sites, puts = [], [], []
        onsetup_call = CREATE + ONSETUP_CALL_OFF
        ctx = SimpleNamespace(
            base=ADD,
            others={
                'execute and wait': EXECUTE,
                'task runner': RUNNER,
                'create master': CREATE,
                'ui onsetup': ONSETUP,
            },
            found={
                'args_offset': args_offset,
                'add_prologue': 'ff0302d1',
                'execute_prologue': execute_prologue,
                'runner_prologue': RUNNER_PROLOGUE,
                'onsetup_call_off': ONSETUP_CALL_OFF,
            },
            scratch=SCRATCH,
            here=lambda: CODE + 4 * len(words),
            emit=words.append,
            site=lambda address, original: sites.append((address, original)),
            put=lambda address, insns, reason: puts.append((address, insns, reason)),
        )
        KIRBY.hal_basil_initialize_base_system(ctx)
        expected_bl = struct.pack('<I', nso_asm.BL(onsetup_call, ONSETUP)).hex()
        self.assertEqual(sites, [(ADD, 'ff0302d1'), (EXECUTE, execute_prologue), (RUNNER, RUNNER_PROLOGUE), (onsetup_call, expected_bl)])
        self.assertEqual(len(puts), 4)
        self.assertEqual([p[0] for p in puts], [ADD, RUNNER, onsetup_call, EXECUTE])
        expected_ldr = 0xf9400108 | ((args_offset // 8) << 10)
        self.assertIn(expected_ldr, words)

        self._check_no_page(ctx.found, ctx.others, 0)

    def _check_no_page(self, found, others, scratch):
        skip_words, skip_puts = [], []
        skip_ctx = SimpleNamespace(
            base=ADD, others=others, found=found, scratch=scratch, here=lambda: CODE,
            emit=skip_words.append, site=lambda a, o: None,
            put=lambda a, i, r: skip_puts.append((a, i)),
        )
        log = io.StringIO()
        with contextlib.redirect_stdout(log): KIRBY.MATCH_STUBS['main'][0]['stub'](skip_ctx)
        self.assertIn('[RED]', log.getvalue())
        self.assertFalse(skip_words)
        self.assertFalse(skip_puts)

    def test_emits_stub_for_both_variants_and_skips_without_its_page(self):
        for name, args_offset, execute_prologue in VARIANTS:
            with self.subTest(variant=name):
                self._check_variant(args_offset, execute_prologue)


class BasilSearch(unittest.TestCase):
    def test_structural_locator_and_fail_closed_checks(self):

        reg_fn, reg_fn2, add_fn, exec_fn, runner_fn, create_fn, onsetup_fn = 0x200, 0x300, 0x400, 0x500, 0x600, 0x700, 0x800
        vt_va, dyn_va, rela_va, str_va = 0x2200, 0x1100, 0x1200, 0x1500

        def mov_const32(reg, val):
            return [0x52800000 | ((val & 0xffff) << 5) | reg, 0x72a00000 | (((val >> 16) & 0xffff) << 5) | reg]

        def ldr_x(rt, rn, off=0):
            return 0xf9400000 | ((off // 8) << 10) | (rn << 5) | rt

        def adrp_add(reg, pc, va):
            return [nso_asm.ADRP(reg, pc, va), nso_asm.ADDI(reg, reg, va & 0xfff)]

        def build(
            *,
            args_offset=0x80,
            exec_args_offset=None,
            add_frame=0x80,
            exec_prologue=0xa9bd57f6,
            runner_prologue=0xd10743ff,
            hash_reg=22,
            fn_reg=23,
            ctx_reg=8,
            args_reg=8,
            use_ldr_in_runner=False,
            drop_add_hash=False,
            drop_exec_hash=False,
            drop_cm_hash=False,
            split_reg_fns=False,
            drop_ldr10=False,
            drop_vt_reloc=False,
            bad_runner_layout=False,
            drop_onsetup_str=False,
            extra_onsetup_call=False,
        ):
            if exec_args_offset is None:
                exec_args_offset = args_offset
            r1_words = []
            if not drop_add_hash:
                r1_words.extend(mov_const32(hash_reg, KIRBY._hal_basil_add_hash))
                r1_words.extend(adrp_add(fn_reg, reg_fn + len(r1_words) * 4, add_fn))
            if not drop_exec_hash and not split_reg_fns:
                r1_words.extend(mov_const32(hash_reg, KIRBY._hal_basil_exec_hash))
                r1_words.extend(adrp_add(fn_reg, reg_fn + len(r1_words) * 4, exec_fn))
            if not drop_cm_hash:
                r1_words.extend(mov_const32(hash_reg, KIRBY._hal_basil_create_master_hash))
                r1_words.extend(adrp_add(fn_reg, reg_fn + len(r1_words) * 4, create_fn))
            r1_words.append(0xd65f03c0)

            r2_words = [0xd65f03c0]
            if split_reg_fns and not drop_exec_hash:
                r2_words = mov_const32(hash_reg, KIRBY._hal_basil_exec_hash)
                r2_words.extend(adrp_add(fn_reg, reg_fn2 + len(r2_words) * 4, exec_fn))
                r2_words.append(0xd65f03c0)

            add_pro = 0xd10003ff | (add_frame << 10)
            a_words = [add_pro, ldr_x(ctx_reg, 0, 0)]
            a_words.extend(adrp_add(11, add_fn + len(a_words) * 4, vt_va))
            a_words.extend([
                ldr_x(args_reg, ctx_reg, args_offset),
                0xa9402413 | (args_reg << 5),
                0xd503201f if drop_ldr10 else ldr_x(10, args_reg, 0x10),
            ])
            a_words += [0xd503201f] * (16 - len(a_words))
            a_words[-1] = 0xd65f03c0

            e_words = [exec_prologue, ldr_x(ctx_reg, 0, 0), ldr_x(args_reg, ctx_reg, exec_args_offset), ldr_x(19, args_reg, 0)]
            e_words += [0xd503201f] * (16 - len(e_words))
            e_words[-1] = 0xd65f03c0

            load_inst = ldr_x(8, 19, 0x10) if use_ldr_in_runner else 0xa9410a68
            ru_words = [
                runner_prologue,
                0xaa0003f3,  # mov x19, x0
                load_inst,
                0xd503201f if bad_runner_layout else 0xf85f8108,
                0xf9400501,
                0xd65f03c0,
            ]

            cm_words = [0xd503201f, 0xd503201f, nso_asm.BL(create_fn + 8, onsetup_fn), 0xd65f03c0]
            if extra_onsetup_call:
                cm_words.insert(3, nso_asm.BL(create_fn + 12, onsetup_fn))

            os_words = [0xd10703ff]
            os_words.extend(adrp_add(0, onsetup_fn + 4, str_va))
            os_words.append(0xd65f03c0)

            funcs = {
                reg_fn: reg_fn + len(r1_words) * 4,
                reg_fn2: reg_fn2 + len(r2_words) * 4,
                add_fn: add_fn + len(a_words) * 4,
                exec_fn: exec_fn + len(e_words) * 4,
                runner_fn: runner_fn + len(ru_words) * 4,
                create_fn: create_fn + len(cm_words) * 4,
                onsetup_fn: onsetup_fn + len(os_words) * 4,
            }
            img = bytearray(0x4000)
            struct.pack_into('<I', img, 4, 0x20)
            img[0x20:0x24] = b'MOD0'
            struct.pack_into('<i', img, 0x24, dyn_va - 0x20)
            if not drop_onsetup_str:
                img[str_va:str_va + len(KIRBY._hal_basil_onsetup_fmt)] = KIRBY._hal_basil_onsetup_fmt
            for start, words in (
                (reg_fn, r1_words), (reg_fn2, r2_words), (add_fn, a_words),
                (exec_fn, e_words), (runner_fn, ru_words), (create_fn, cm_words), (onsetup_fn, os_words),
            ):
                struct.pack_into('<' + 'I' * len(words), img, start, *words)
            relas = [] if drop_vt_reloc else [(vt_va + 0x18, runner_fn)]
            if relas:
                struct.pack_into('<qQqQqQ', img, dyn_va, 7, rela_va, 8, len(relas) * 24, 0, 0)
                for idx, (slot, val) in enumerate(relas):
                    struct.pack_into('<QQq', img, rela_va + idx * 24, slot, 1027, val)
            else:
                struct.pack_into('<qQ', img, dyn_va, 0, 0)
            text_words = memoryview(bytes(img[:0x1000])).cast('I')
            return SimpleNamespace(image=bytes(img), text_end=0x1000, functions=funcs, text=text_words)

        add1, f1, oth1 = KIRBY._locate_hal_basil_init(build())
        self.assertEqual(add1, add_fn)
        self.assertEqual(f1, {
            'args_offset': 0x80, 'add_prologue': 'ff0302d1', 'execute_prologue': 'f657bda9',
            'runner_prologue': 'ff4307d1', 'onsetup_call_off': 8,
        })
        self.assertEqual(oth1, {'execute and wait': exec_fn, 'task runner': runner_fn, 'create master': create_fn, 'ui onsetup': onsetup_fn})

        add2, f2, oth2 = KIRBY._locate_hal_basil_init(build(
            args_offset=0x90, add_frame=0x90, exec_prologue=0xa9bd7bfd, runner_prologue=0xd10783ff,
            hash_reg=24, fn_reg=25, ctx_reg=9, args_reg=10, use_ldr_in_runner=True,
        ))
        self.assertEqual(add2, add_fn)
        self.assertEqual(f2, {
            'args_offset': 0x90, 'add_prologue': 'ff4302d1', 'execute_prologue': 'fd7bbda9',
            'runner_prologue': 'ff8307d1', 'onsetup_call_off': 8,
        })
        emitted, sites = [], []
        ctx = SimpleNamespace(
            base=add2, others=oth2, found=f2, scratch=SCRATCH,
            here=lambda: CODE + 4 * len(emitted),
            emit=emitted.append,
            site=lambda a, o: sites.append((a, o)),
            put=lambda a, w, r: None,
        )
        KIRBY.hal_basil_initialize_base_system(ctx)
        self.assertEqual(sites[:3], [(add2, 'ff4302d1'), (exec_fn, 'fd7bbda9'), (runner_fn, 'ff8307d1')])
        self.assertIn(0xf9400108 | ((0x90 // 8) << 10), emitted)
        self.assertIn(0xd10243ff, emitted)
        self.assertIn(0xd10783ff, emitted)

        bad_cases = [
            ('drop_add_hash', build(drop_add_hash=True)),
            ('drop_exec_hash', build(drop_exec_hash=True)),
            ('drop_cm_hash', build(drop_cm_hash=True)),
            ('split_reg_fns', build(split_reg_fns=True)),
            ('args_offset_mismatch', build(exec_args_offset=0x88)),
            ('drop_ldr10', build(drop_ldr10=True)),
            ('drop_vt_reloc', build(drop_vt_reloc=True)),
            ('bad_runner_prologue', build(runner_prologue=0xd503201f)),
            ('bad_runner_layout', build(bad_runner_layout=True)),
            ('drop_onsetup_str', build(drop_onsetup_str=True)),
            ('extra_onsetup_call', build(extra_onsetup_call=True)),
        ]
        for label, bad_mod in bad_cases:
            with self.subTest(label=label):
                with self.assertRaises(MatchError):
                    KIRBY._locate_hal_basil_init(bad_mod)



class Shared(unittest.TestCase):
    def test_the_two_kirbys_have_one_code(self):
        a, b = ((REPO / 'dm/games' / g / 'patches.py').read_text(encoding='utf-8').split('\nimport bisect\n', 1)[1] for g in (FORGOTTEN, DREAMLAND))
        strip = lambda s: re.sub(r"'reviewed': \[.*\]", '', s)
        self.assertEqual(strip(a), strip(b))

    def test_code_without_the_place_is_left_alone(self):
        # a module with none of it: one red line, no stub, for each of the five; and a search that breaks on code it cannot read ends the same way
        for gid in GAMES:
            with self.subTest(gid):
                rules, log = profile(gid).MATCH_STUBS['main'], []
                for r in rules: validate_stub(r)
                t = bytes(text_with_functions(0x8000, {0x1000: [0xd503201f] * 8 + [0xd65f03c0]})) + bytes(0x1000)
                self.assertIsNone(locate_stub(t, 0x8000, rules, report=log.append))
                self.assertEqual(len(log), 1); self.assertTrue(log[0].startswith(f"[RED] stub {rules[0]['name']!r} skipped: "), log[0])

    def test_a_site_the_rewriter_needs_leaves_the_code(self):
        # ctx.site refuses (other words, or a rewrite site): a red line, nothing put, and the rewrite goes on
        found = {WITCHER: ({'ret_off': 8}, {'barrier': 0x2000}),
                 RABBIDS: ({'clear_call': 8, 'fill_call': 16, 'ctx_reg': 20, 'disp_reg': 8, 'fill_disp_reg': 8, 'cbuf_off': 0x2828, 'bar_got': 0x3000}, {}),
                 FENYX: ({'clear_call': 8, 'cull_call': 16, 'ctx_reg': 19, 'cmd_off': 0x258, 'cbuf_off': 0x18, 'barrier': 0x3000}, {'clear': 0x2000, 'cull': 0x2100})}
        kirby = ({'args_offset': 0x80, 'add_prologue': 'ff0302d1', 'execute_prologue': 'f657bda9', 'runner_prologue': 'ff4307d1', 'onsetup_call_off': 8},
                 {'execute and wait': 0x2000, 'task runner': 0x2100, 'create master': 0x2200, 'ui onsetup': 0x2300})
        found[FORGOTTEN] = found[DREAMLAND] = kirby
        def refuse(off, orig): raise AssertionError(f'frame step site is a rewrite site {off:#x}')
        for gid in GAMES:
            with self.subTest(gid):
                puts, log = [], io.StringIO(); f, others = found[gid]
                with contextlib.redirect_stdout(log):
                    profile(gid).MATCH_STUBS['main'][0]['stub'](SimpleNamespace(base=0x1000, found=f, others=others, scratch=0x9000, here=lambda: 0x10000, emit=puts.append, site=refuse,
                                                                                put=lambda *a: puts.append(a)))
                self.assertIn('[RED]', log.getvalue()); self.assertFalse(puts)


class WholeRewriter(unittest.TestCase):
    """The Kirby stub through patch_nso.py: its four words, and the zeroed page it asks for"""
    def setUp(self):
        if importlib.util.find_spec('capstone') is None: self.skipTest('no capstone (android/environment.yml)')
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)

    def rewrite(self, scratch, bss, at=0x1000):
        # the profile's stub on made-up functions named by a search of this test
        t = text_with_functions(0x8000, {0x1000: [0xd10203ff, 0xd503201f, 0x910203ff, 0xd65f03c0], 0x1100: [0xa9bd57f6, 0xd503201f, 0xa8c357f6, 0xd65f03c0],
                                         0x1200: [0xd10743ff, 0xd503201f, 0x910743ff, 0xd65f03c0], 0x1300: [0xd503201f, nso_asm.BL(0x1304, 0x1400), 0xd65f03c0], 0x1400: [0xd503201f, 0xd65f03c0]})
        (self.tmp / 'main').write_bytes(nso(bytes.fromhex('22' * 16), t, bss))
        g = self.tmp / 'games/0100deadbeef4000'; g.mkdir(parents=True, exist_ok=True)
        (g / 'patches.py').write_text((REPO / 'dm/games' / FORGOTTEN / 'patches.py').read_text(encoding='utf-8') + f"""
def _here(module):
    return {at:#x}, {{'args_offset': 0x80, 'add_prologue': 'ff0302d1', 'execute_prologue': 'f657bda9', 'runner_prologue': 'ff4307d1', 'onsetup_call_off': 4}}, {{
        'execute and wait': 0x1100, 'task runner': 0x1200, 'create master': 0x1300, 'ui onsetup': 0x1400}}
MATCH_STUBS['main'][0]['locate'] = _here
initialize_base_system.scratch = {scratch}
""", encoding='utf-8', newline='')
        env = dict(os.environ, DM_REWRITE_NATIVE='0', DM_REWRITE_J='1', DM_GAMES_DIR=str(self.tmp / 'games'), DM_GAME=g.name)
        out = self.tmp / 'out'
        if out.exists(): shutil.rmtree(out)
        r = subprocess.run([sys.executable, str(TOOLS / 'patch_nso.py'), str(self.tmp / 'main'), str(out), 'main', '--target', 'android'], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])
        fx = dict(x[2:].split('\t', 1) for x in (out / 'main.fixups.tsv').read_text(encoding='utf-8').splitlines() if x.startswith('# ') and '\t' in x)
        return fx, (out / 'main.patched.bin').read_bytes(), r.stdout

    def adrp_add(self, img, at, reg):   # the address an adrp + add of reg at img[at] makes
        a, b = struct.unpack_from('<II', img, at); self.assertEqual((a & 0x9f00001f, b & 0xffc003ff), (0x90000000 | reg, 0x91000000 | reg << 5 | reg))
        imm = (a >> 5 & 0x7ffff) << 2 | a >> 29 & 3; imm -= (imm & 1 << 20) << 1
        return (at & ~0xfff) + (imm << 12) + (b >> 10 & 0xfff)

    def test_words_and_page(self):
        seen = set()
        for bss in (0x9000, 0x4000, 0x12000):   # the key page at three distances from the 64 KB step the patch area starts on
            with self.subTest(bss=bss):
                fx, img, log = self.rewrite(0x80, bss)
                self.assertNotIn('[RED] HAL', log); self.assertNotIn('FPS_STATE_OFF', fx)
                patch, page = int(fx['PATCH_OFF'], 16), int(fx['KEY_PAGE_OFF'], 16) + 0x4000
                self.assertLessEqual(page + 0x4000, patch); seen.add(patch - page)
                self.assertFalse(any(img[page:patch]))
                for at in (0x1000, 0x1100, 0x1200): self.assertGreaterEqual(branch_target(img, at), patch)
                self.assertEqual(self.adrp_add(img, branch_target(img, 0x1200), 16), page + 0x1000)   # the task runner's wrapper reads the kept state first
                self.assertIn(b'InitializeBaseSystem\0', img[patch:])
        self.assertIn(0x10000, seen)   # the key page ends where the patch area would begin: it moved on for the page

    def test_page_of_a_main_with_the_patch_area_in_front(self):
        fx, img, log = self.rewrite(0x80, 0x7000000)
        self.assertNotIn('[RED] HAL', log)
        self.assertLess(int(fx['PATCH_OFF'], 16), 0)
        self.assertEqual(int(fx['IMAGE_SIZE'], 16), int(fx['KEY_PAGE_OFF'], 16) + 0x8000)   # the loader gives it zeroed, as the frame step page
        self.assertLess(branch_target(img, 0x1000), 0)

    def test_no_page_no_change(self):
        fx, img, log = self.rewrite(0, 0x9000)
        self.assertIn('[RED] HAL Basil', log)
        self.assertEqual([struct.unpack_from('<I', img, a)[0] for a in (0x1000, 0x1100, 0x1200)], [0xd10203ff, 0xa9bd57f6, 0xd10743ff])


if __name__ == '__main__':
    unittest.main()
