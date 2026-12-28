"""The code fixes of Cultist Simulator (Unity 2019.3 frees renderers before the frame's culling ends) and THE LAST REMNANT Remastered (Unreal's movie player takes a movie's end marker
as a picture), on made-up modules (no game files). The searches and their tests are from nxnative (https://github.com/seedds/nxnative, MIT; seedds, f1cc3fd)."""
import importlib.util
import struct
import unittest
from types import SimpleNamespace

from test_code_fixes_181 import _synth_module, nso_asm, profile
from nso_match import MatchError, validate_stub

CULTIST, REMNANT = '01006F40119B6000', '0100AC800D022000'


def _adrp_enc(reg, pc, tgt): return nso_asm.ADRP(reg, pc, tgt)
def _add_imm_enc(rd, rn, imm): return 0x91000000 | ((imm & 0xfff) << 10) | (rn << 5) | rd
def _branch_enc(op, pc, tgt): return op | (((tgt - pc) // 4) & 0x3ffffff)


class Stubs(unittest.TestCase):
    def setUp(self):
        if importlib.util.find_spec('capstone') is None: self.skipTest('no capstone (android/environment.yml)')

    def test_unreal_movie_end_marker_locator(self):
        rule, = profile(REMNANT).MATCH_STUBS['main']
        validate_stub(rule)
        locate = rule['locate']

        fn_addr = 0x1000
        alloc_addr = 0x800
        sym_va = 0x6100
        global_va = 0x7380

        def b_imm26(op, pc, tgt):
            return op | (((tgt - pc) // 4) & 0x3ffffff)

        def b_cond(cond, pc, tgt):
            return 0x54000000 | ((((tgt - pc) // 4) & 0x7ffff) << 5) | cond

        def build(
            *,
            include_sym=True,
            flip_branch=False,
            idx_sp=0x1c,
            ts_sp=0x10,
            flags_sp=0x0c,
            rem_sp=0x18,
            scratch=9,
            global_off=0x380,
            check_eos_in_video=False,
            drop_global_load=False,
            drop_sub=False,
            drop_dmb=False,
            drop_eos_cmp=False,
            drop_loop=False,
            live_scratch=False,
        ):
            g_va = (global_va & ~0xfff) + global_off
            w = [
                nso_asm.ADRP(23, fn_addr, g_va),
            ]
            loop_off = len(w)
            w.extend([
                0xf9400288,  # ldr x8, [x20]
                0xf9403108,  # ldr x8, [x8, #0x60]
                0x910003e1 | (idx_sp << 10),
                0x910003e2 | (ts_sp << 10),
                0x910003e3 | (flags_sp << 10),
                0x910003e4 | (rem_sp << 10),
                0xaa1403e0,  # mov x0, x20
                0xd63f0100,  # blr x8
            ])
            cbnz_i = len(w)
            w.append(0)  # placeholder cbnz w0, exit
            w.extend([
                0xf94026a8,  # ldr x8, [x21, #0x48]
                0xeb14011f,  # cmp x8, x20
            ])
            br_i = len(w)
            w.append(0)  # placeholder b.eq / b.ne

            site_word = 0x3954daa0 | scratch  # ldrb w<scratch>, [x21, #0x536]
            raw_ldr = 0xf94003f8 | ((ts_sp // 8) << 10)  # ldr x24, [sp, #ts_sp]

            if not flip_branch:
                raw_k = len(w)
                w.extend([raw_ldr, 0])  # b enqueue placeholder
                video_k = len(w)
                raw_b_i = raw_k + 1
            else:
                video_k = len(w)
                raw_k = raw_b_i = 0

            w.append(site_word)
            if check_eos_in_video:
                w.append(0xb94003e8 | ((flags_sp // 4) << 10))
            w.append(0xf94003e8 | ((ts_sp // 8) << 10))  # ldr x8, [sp, #ts_sp]
            if not drop_sub:
                w.append(0xcb090109)  # sub x9, x8, x9
            w.append(0xf90002e9 | ((global_off // 8) << 10))  # str x9, [x23, #global_off]
            if not drop_global_load:
                w.append(0xf94002e9 | ((global_off // 8) << 10))  # ldr x9, [x23, #global_off]
            w.extend([0xd503201f] * 12)

            if flip_branch:
                v_skip_b = len(w)
                w.append(0)  # b enqueue
                raw_k = len(w)
                w.extend([raw_ldr, 0])
                raw_b_i = raw_k + 1
            else:
                v_skip_b = -1

            enq_k = len(w)
            if live_scratch:
                w.append(0x0b000000 | (scratch << 16) | 8)  # add w8, w0, w<scratch>
            w.append(b_imm26(0x94000000, fn_addr + len(w) * 4, alloc_addr))
            if not drop_dmb:
                w.append(0xd5033bbf)  # dmb ish
            w.append(0xb94003e8 | ((flags_sp // 4) << 10))  # ldr w8, [sp, #flags_sp]
            w.append(0x7100111f if not drop_eos_cmp else 0x7100211f)  # cmp w8, #4
            w.append(0xb94003e8 | ((rem_sp // 4) << 10))  # ldr w8, [sp, #rem_sp]
            w.append(0x7100011f)  # cmp w8, #0
            if not drop_loop:
                w.append(b_cond(0xc, fn_addr + len(w) * 4, fn_addr + loop_off * 4))  # b.gt loop_top
            exit_k = len(w)
            w.extend([0xd503201f] * 4)
            w.append(0xd65f03c0)

            w[cbnz_i] = 0x35000000 | (((exit_k - cbnz_i) & 0x7ffff) << 5)
            if not flip_branch:
                w[br_i] = b_cond(0, fn_addr + br_i * 4, fn_addr + video_k * 4)
            else:
                w[br_i] = b_cond(1, fn_addr + br_i * 4, fn_addr + raw_k * 4)
                w[v_skip_b] = b_imm26(0x14000000, fn_addr + v_skip_b * 4, fn_addr + enq_k * 4)
            w[raw_b_i] = b_imm26(0x14000000, fn_addr + raw_b_i * 4, fn_addr + enq_k * 4)

            ro_writes = [(sym_va, b'_ZN5movie7DecoderC1Ev\x00')] if include_sym else []
            mod = _synth_module(
                funcs={alloc_addr: alloc_addr + 4, fn_addr: fn_addr + len(w) * 4},
                code_writes=[(alloc_addr, [0xd65f03c0]), (fn_addr, w)],
                ro_writes=ro_writes,
                text_end=0x6000,
                img_size=0x10000,
            )
            want = {
                'site_off': video_k * 4,
                'raw_off': raw_k * 4,
                'flags_sp': flags_sp,
                'scratch_reg': scratch,
                'site_word': site_word,
            }
            return mod, want

        for label, kw in (
            ('beq_tsa_layout', {}),
            ('bne_shifted_layout', {'flip_branch': True, 'flags_sp': 0x24, 'ts_sp': 0x28, 'rem_sp': 0x30, 'idx_sp': 0x34, 'scratch': 11, 'global_off': 0xd20}),
        ):
            with self.subTest(label=label):
                mod, want = build(**kw)
                self.assertEqual(locate(mod), (fn_addr, want))

        for label, bad_mod in (
            ('missing_movie_decoder_sym', build(include_sym=False)[0]),
            ('already_eos_guarded', build(check_eos_in_video=True)[0]),
            ('missing_global_load', build(drop_global_load=True)[0]),
            ('missing_sub', build(drop_sub=True)[0]),
            ('missing_dmb', build(drop_dmb=True)[0]),
            ('missing_eos_cmp', build(drop_eos_cmp=True)[0]),
            ('missing_loop_back', build(drop_loop=True)[0]),
            ('live_scratch_at_enqueue', build(live_scratch=True)[0]),
        ):
            with self.subTest(label=label):
                with self.assertRaises(MatchError):
                    locate(bad_mod)

    def test_unity_renderer_cleanup_locator(self):
        m = profile(CULTIST)
        rule, = m.MATCH_STUBS['main']; validate_stub(rule)
        locate, stub = rule['locate'], rule['stub']
        str_va = 0x2800
        base_fn, rc_fn, mgr_fn, rel_fn = 0x300, 0x400, 0x500, 0x540
        caller_fn, cleanup_fn, fcr_fn, destroy_fn = 0x600, 0x700, 0x900, 0xa00
        wait_fn, sync_fn, clear_fn, extra_caller = 0xb00, 0xc00, 0xc20, 0xc80

        def mov_x(rd, rm):
            return 0xaa0003e0 | (rm << 16) | rd

        def ldr_x(rt, rn, off=0):
            return 0xf9400000 | ((off // 8) << 10) | (rn << 5) | rt

        def movz_w(rd, imm16):
            return 0x52800000 | (imm16 << 5) | rd

        def movk_w16(rd, imm16):
            return 0x72a00000 | (imm16 << 5) | rd

        def add_x_reg(rd, rn, rm):
            return 0x8b000000 | (rm << 16) | (rn << 5) | rd

        def add_x_imm12(rd, rn, imm12, lsl12=False):
            return 0x91000000 | ((1 << 22) if lsl12 else 0) | (imm12 << 10) | (rn << 5) | rd

        def build(
            *,
            arr_off=0x10138,
            pad_base=0,
            use_add_imm=False,
            ctx_reg=19,
            arr_reg=20,
            cnt_reg=22,
            saved_x1=20,
            drop_str=False,
            multi_rc_callers=False,
            clobber_x0=False,
            drop_cnt_load=False,
            drop_null_guard=False,
            bad_wait_pairs=False,
            drop_sync_w1_zero=False,
        ):
            cnt_off = arr_off + 0x10
            # render_cameras: references 'Recursive rendering is not supported in SRP'
            rc_words = [
                _adrp_enc(9, rc_fn, str_va),
                _add_imm_enc(9, 9, str_va & 0xfff),
                0xd65f03c0,
            ]
            # base wrapper: save x1, bl render_cameras, bl get_manager, load [xSavedX1, #0x10], mov x2, xzr, bl release_renderers
            b_words = [0xa9be7bfd] + [0xd503201f] * pad_base
            b_words.append(mov_x(0, 2) if clobber_x0 else mov_x(saved_x1, 1))
            render_call_off = len(b_words) * 4
            b_words.append(_branch_enc(0x94000000, base_fn + render_call_off, rc_fn))
            b_words.append(_branch_enc(0x94000000, base_fn + len(b_words) * 4, mgr_fn))
            b_words.extend([
                ldr_x(8, saved_x1, 0x10),
                0xaa1f03e2,  # mov x2, xzr
                _branch_enc(0x94000000, base_fn + (len(b_words) + 2) * 4, rel_fn),
                0xd65f03c0,
            ])
            # Pad base_fn to >= 0x20 bytes.
            b_words += [0xd503201f] * max(0, 8 - len(b_words))

            # Caller of base that subsequently calls cleanup_frame
            c_words = [
                _branch_enc(0x94000000, caller_fn, base_fn),
                _branch_enc(0x94000000, caller_fn + 4, cleanup_fn),
                0xd65f03c0,
            ]

            # cleanup_frame: save x0 -> xCtx, bl get_manager, compute arr_reg = xCtx + arr_off & cnt_reg = xCtx + cnt_off,
            # read [cnt_reg], bl release_renderers, ldr x8, [arr_reg]; ldr x0, [x8, x24]; bl free_cull_results, then clobber cnt_reg with adrp.
            cl_words = [mov_x(ctx_reg, 0)]
            cl_words.append(_branch_enc(0x94000000, cleanup_fn + len(cl_words) * 4, mgr_fn))
            if use_add_imm:
                cl_words.append(add_x_imm12(arr_reg, ctx_reg, arr_off >> 12, lsl12=True))
                cl_words.append(add_x_imm12(arr_reg, arr_reg, arr_off & 0xfff))
                cl_words.append(add_x_imm12(cnt_reg, ctx_reg, cnt_off >> 12, lsl12=True))
                cl_words.append(add_x_imm12(cnt_reg, cnt_reg, cnt_off & 0xfff))
            else:
                cl_words.extend([
                    movz_w(8, arr_off & 0xffff),
                    movk_w16(8, arr_off >> 16),
                    add_x_reg(arr_reg, ctx_reg, 8),
                    movz_w(8, cnt_off & 0xffff),
                    movk_w16(8, cnt_off >> 16),
                    add_x_reg(cnt_reg, ctx_reg, 8),
                ])
            if not drop_cnt_load:
                cl_words.append(ldr_x(8, cnt_reg, 0))
            cl_words.append(_branch_enc(0x94000000, cleanup_fn + len(cl_words) * 4, rel_fn))
            cl_words.append(ldr_x(8, arr_reg, 0))
            cl_words.append(0xf8786900)  # ldr x0, [x8, x24]
            cl_words.append(_branch_enc(0x94000000, cleanup_fn + len(cl_words) * 4, fcr_fn))
            # Later reuse of cnt_reg via adrp+add must not corrupt earlier cnt_off tracking.
            cl_words.extend([_adrp_enc(cnt_reg, cleanup_fn + len(cl_words) * 4, str_va), _add_imm_enc(cnt_reg, cnt_reg, 0x10), 0xd65f03c0])

            # free_cull_results: cbz x0, ret; save x0 -> x19; mov x0, x19; bl destroy_cull_state; ret
            f_words = [
                0xd503201f if drop_null_guard else (0xb4000000 | (7 << 5)),
                mov_x(19, 0),
                mov_x(0, 19),
                _branch_enc(0x94000000, fcr_fn + 12, destroy_fn),
                0xd503201f, 0xd503201f, 0xd503201f, 0xd65f03c0,
            ]

            # destroy_cull_state: mov x19, x0; bl wait_for_culling; ret
            d_words = [mov_x(19, 0), _branch_enc(0x94000000, destroy_fn + 4, wait_fn), 0xd65f03c0]

            # wait_for_culling: 4 alternating pairs of (mov w1, wzr; bl sync_fn; bl clear_fn)
            w_words = []
            for p in range(4):
                if not drop_sync_w1_zero:
                    w_words.append(0x2a1f03e1)  # mov w1, wzr
                w_words.append(_branch_enc(0x94000000, wait_fn + len(w_words) * 4, sync_fn))
                second = sync_fn if (bad_wait_pairs and p == 2) else clear_fn
                w_words.append(_branch_enc(0x94000000, wait_fn + len(w_words) * 4, second))
            w_words.append(0xd65f03c0)

            cw = [
                (base_fn, b_words),
                (rc_fn, rc_words),
                (mgr_fn, [0xd65f03c0]),
                (rel_fn, [0xd65f03c0]),
                (caller_fn, c_words),
                (cleanup_fn, cl_words),
                (fcr_fn, f_words),
                (destroy_fn, d_words),
                (wait_fn, w_words),
                (sync_fn, [0xd65f03c0]),
                (clear_fn, [0xd65f03c0]),
            ]
            funcs = {
                base_fn: base_fn + len(b_words) * 4,
                rc_fn: rc_fn + len(rc_words) * 4,
                mgr_fn: mgr_fn + 4,
                rel_fn: rel_fn + 4,
                caller_fn: caller_fn + len(c_words) * 4,
                cleanup_fn: cleanup_fn + len(cl_words) * 4,
                fcr_fn: fcr_fn + len(f_words) * 4,
                destroy_fn: destroy_fn + len(d_words) * 4,
                wait_fn: wait_fn + len(w_words) * 4,
                sync_fn: sync_fn + 4,
                clear_fn: clear_fn + 4,
            }
            if multi_rc_callers:
                cw.append((extra_caller, [_branch_enc(0x94000000, extra_caller, rc_fn), 0xd65f03c0]))
                funcs[extra_caller] = extra_caller + 8
            ro = [] if drop_str else [(str_va, m._unity_srp_recursive_str + b'\0')]
            return _synth_module(funcs=funcs, code_writes=cw, ro_writes=ro), render_call_off

        # Positive 1: Unity 2019.3 baseline offsets (0x10138 / 0x10148).
        mod1, rco1 = build()
        base1, found1, oth1 = locate(mod1)
        self.assertEqual(base1, base_fn)
        self.assertEqual(found1, {'render_call_off': rco1, 'arr_off': 0x10138, 'cnt_off': 0x10148})
        self.assertEqual(oth1, {
            'render cameras': rc_fn, 'release renderers': rel_fn, 'cleanup frame': cleanup_fn,
            'free cull results': fcr_fn, 'destroy cull state': destroy_fn, 'wait for culling': wait_fn,
        })
        emitted1, puts1 = [], []
        patch_base = 0x10000
        ctx1 = SimpleNamespace(
            base=base1, others=oth1, found=found1,
            here=lambda: patch_base + 4 * len(emitted1),
            emit=lambda w: emitted1.append(w & 0xffffffff),
            site=lambda off, orig: None,
            put=lambda off, words, why: puts1.append((off, list(words), why)),
        )
        stub(ctx1)
        self.assertEqual(emitted1[2], nso_asm.ADDI(21, 0, 0x10, sh=1))
        self.assertEqual(emitted1[4], nso_asm.LDRX(22, 21, 0x138 // 8))
        self.assertEqual(emitted1[5], nso_asm.LDRX(23, 21, 0x148 // 8))
        self.assertEqual(puts1[0][:2], (base_fn + rco1, [nso_asm.BL(base_fn + rco1, patch_base)]))

        # Positive 2: shifted offsets (0x20240 / 0x20250 via add #imm12 lsl #12), shifted render_call_off, reallocated regs.
        mod2, rco2 = build(arr_off=0x20240, pad_base=3, use_add_imm=True, ctx_reg=23, arr_reg=24, cnt_reg=25, saved_x1=21)
        base2, found2, oth2 = locate(mod2)
        self.assertEqual((base2, found2), (base_fn, {'render_call_off': rco2, 'arr_off': 0x20240, 'cnt_off': 0x20250}))
        emitted2 = []
        ctx2 = SimpleNamespace(
            base=base2, others=oth2, found=found2,
            here=lambda: patch_base + 4 * len(emitted2),
            emit=lambda w: emitted2.append(w & 0xffffffff),
            site=lambda off, orig: None,
            put=lambda off, words, why: None,
        )
        stub(ctx2)
        self.assertEqual(emitted2[2], nso_asm.ADDI(21, 0, 0x20, sh=1))
        self.assertEqual(emitted2[4], nso_asm.LDRX(22, 21, 0x240 // 8))
        self.assertEqual(emitted2[5], nso_asm.LDRX(23, 21, 0x250 // 8))

        # Fail-closed rejections on every broken invariant.
        bad_cases = [
            ('drop_str', build(drop_str=True)[0]),
            ('multi_rc_callers', build(multi_rc_callers=True)[0]),
            ('clobber_x0', build(clobber_x0=True)[0]),
            ('drop_cnt_load', build(drop_cnt_load=True)[0]),
            ('drop_null_guard', build(drop_null_guard=True)[0]),
            ('bad_wait_pairs', build(bad_wait_pairs=True)[0]),
            ('drop_sync_w1_zero', build(drop_sync_w1_zero=True)[0]),
        ]
        for label, bad_mod in bad_cases:
            with self.subTest(label=label):
                with self.assertRaises(MatchError):
                    locate(bad_mod)

    def test_end_marker_stub(self):   # the words the stub writes, and that a site it cannot take leaves the game's code as it is
        rule, = profile(REMNANT).MATCH_STUBS['main']
        out, puts = [], []
        def ctx(site): return SimpleNamespace(base=0x1000, others={}, found={'site_off': 0x40, 'raw_off': 0x38, 'flags_sp': 0xc, 'scratch_reg': 9, 'site_word': 0x3954daa9},
                                              here=lambda: 0x8000 + 4 * len(out), emit=out.append, site=site, put=lambda a, ws, why: puts.append((a, ws)))
        rule['stub'](ctx(lambda a, orig: self.assertEqual((a, orig), (0x1040, struct.pack('<I', 0x3954daa9).hex()))))
        self.assertEqual(out, [0xb9400fe9, 0x37100069, 0x3954daa9, nso_asm.B(0x800c, 0x1044), nso_asm.B(0x8010, 0x1038)])   # ldr w9, [sp, #12]; tbnz w9, #2, +12
        self.assertEqual(puts, [(0x1040, [nso_asm.B(0x1040, 0x8000)])])
        def refuse(a, orig): raise AssertionError('the site holds other words')
        out.clear(); puts.clear(); rule['stub'](ctx(refuse))
        self.assertEqual((out, puts), ([], []))


if __name__ == '__main__':
    unittest.main()
