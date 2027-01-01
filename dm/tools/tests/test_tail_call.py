"""Exercise actual AArch64 thunk shapes without any game files."""
import ast
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from nso_asm import STP, STUR, STRX

tree = ast.parse((TOOLS / 'patch_nso.py').read_text(encoding='utf-8'))
scope = {'re': re}
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef)
    and n.name in ('tail_call', 'tail_call_at_end', 'tail_call_padded')], type_ignores=[]), str(TOOLS / 'patch_nso.py'), 'exec'), scope)

# Standard frame, null guard to error block, pointer load, argument move,
# frame restore, tail jump, error call, trap padding.
THUNK = [0xa9bf7bfd, 0x910003fd, 0xb40000a1, 0xf9400812,
         0xaa0103e0, 0xa8c17bfd, 0xd61f0240, 0x94000400, 0]
# The same frame with two guards, the second on the pointer's table
GUARDS = [0xa9bf7bfd,  # 0x00: stp x29, x30, [sp, #-0x10]!
          0x910003fd,  # 0x04: mov x29, sp
          0xb40000c0,  # 0x08: cbz x0, #0x20
          0xf9400012,  # 0x0c: ldr x18, [x0]
          0xb4000092,  # 0x10: cbz x18, #0x20
          0xf9400652,  # 0x14: ldr x18, [x18, #8]
          0xa8c17bfd,  # 0x18: ldp x29, x30, [sp], #0x10
          0xd61f0240,  # 0x1c: br x18
          0x940003f8,  # 0x20: bl #0x1000
          0]           # 0x24: udf #0
# A frame of N bytes with the pair saved inside it
FRAME = [0xd10083ff,  # 0x00: sub sp, sp, #0x20
         0xa9017bfd,  # 0x04: stp x29, x30, [sp, #0x10]
         0x910043fd,  # 0x08: add x29, sp, #0x10
         0xb40000c0,  # 0x0c: cbz x0, #0x24
         0xf9400012,  # 0x10: ldr x18, [x0]
         0xaa0103e0,  # 0x14: mov x0, x1
         0xa9417bfd,  # 0x18: ldp x29, x30, [sp, #0x10]
         0x910083ff,  # 0x1c: add sp, sp, #0x20
         0xd61f0240,  # 0x20: br x18
         0x940003f7,  # 0x24: bl #0x1000
         0]           # 0x28: udf #0


def decode(words):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    return list(md.disasm(struct.pack('<' + 'I' * len(words), *words), 0))


class TailCall(unittest.TestCase):
    def check(self, words, j=6):
        ins = decode(words)
        self.assertEqual(len(ins), len(words))
        return scope['tail_call'](ins, j)

    def test_framed_thunk_with_error_block(self):
        self.assertTrue(self.check(THUNK))
        self.assertTrue(self.check(THUNK[:-1]))

    def test_legacy_terminal_patterns_are_unchanged(self):
        for words in ([0xf9400812, 0xd61f0240],
                      [0xf9400812, 0xb4000081, 0xaa0103e0, 0xd61f0240],
                      [0xaa0103f2, 0xd61f0240]):
            ins = decode(words)
            self.assertEqual(self.check(words, len(words) - 1), scope['tail_call_at_end'](ins, len(ins) - 1))
        self.assertTrue(self.check([0xf9400812, 0xb4000081, 0xaa0103e0, 0xd61f0240], 3))

    def test_clobbers_calls_branches_and_traps_rejected(self):
        for word in (0x52800012, 0xaa0003f2, 0x94000400, 0xd63f0000,
                     0x14000001, 0xb4000020, 0xd65f03c0, 0, 0x910043ff):
            with self.subTest(word=hex(word)):
                words = THUNK.copy(); words[4] = word
                self.assertFalse(self.check(words))

    def test_required_frame_and_guard(self):
        for index, word in ((0, 0xd503201f), (1, 0xd503201f), (2, 0xb4000021),
                            (2, 0xd503201f), (3, 0xaa0003f2), (5, 0xd503201f),
                            (7, 0xd503201f), (7, 0x97fffffd), (8, 0xaa0003e0)):
            with self.subTest(index=index, word=hex(word)):
                words = THUNK.copy(); words[index] = word
                self.assertFalse(self.check(words))

    def test_decoding_gap_is_rejected(self):
        ins = decode(THUNK)
        del ins[4]
        self.assertFalse(scope['tail_call'](ins, 5))

    def test_unframed_mid_function_pointer_jump_rejected(self):
        self.assertFalse(self.check([0xf9400812, 0xaa0103e0, 0xd61f0240, 0x94000400], 2))
        # The broader rule proposed in #188 accepts an unframed guarded block.
        # Keep the framed fallback's boundary even when a null guard is present.
        self.assertFalse(self.check([0xb4000061, 0xf9400812, 0xd61f0240, 0x94000400], 2))

    def test_stores_must_not_overwrite_saved_frame(self):
        for base in (31, 29):   # sp and the unchanged frame pointer
            for word in (STRX(0, base), STRX(0, base, 1), STUR(0, base, 15),
                         STP(0, 1, base, -8), STP(0, 1, base, 8)):
                with self.subTest(base=base, word=hex(word)):
                    words = THUNK.copy(); words[4] = word
                    self.assertFalse(self.check(words))

    def test_stack_and_frame_register_aliases_rejected(self):
        for word in (0x1100001f, 0x9100001f,   # mov wsp, w0; mov sp, x0
                     0x2a0003fd, 0xaa0003fd,   # mov w29, w0; mov x29, x0
                     0x2a0003fe, 0xaa0003fe):  # mov w30, w0; mov x30, x0
            with self.subTest(word=hex(word)):
                words = THUNK.copy(); words[4] = word
                self.assertFalse(self.check(words))

    def test_caller_stack_argument_stores_are_accepted(self):
        for base in (31, 29):
            for word in (STRX(0, base, 2), STUR(0, base, 16), STP(0, 1, base, 16)):
                with self.subTest(base=base, word=hex(word)):
                    words = THUNK.copy(); words[4] = word
                    self.assertTrue(self.check(words))

    def test_unproven_store_addresses_are_rejected(self):
        for word in (STRX(0, 9, 2), STUR(0, 9, 16), STP(0, 1, 9, 16),
                     0xf8206be0):   # str x0, [sp, x0]: dynamic offset may hit the frame
            with self.subTest(word=hex(word)):
                words = THUNK.copy(); words[4] = word
                self.assertFalse(self.check(words))

    def test_either_guard_sense_reaches_the_error_block(self):
        words = THUNK.copy(); words[2] = 0xb50000a1   # cbnz x1 to the error call
        self.assertTrue(self.check(words))

    def test_multi_guard_framed_thunk_with_error_blocks(self):
        self.assertTrue(self.check(GUARDS, 7))
        for index, word in ((2, 0x14000002),   # b #0x10: the body jumps inside itself
                            (2, 0xb4000040),   # cbz x0, #0x10: so does a guard
                            (2, 0xb5ffffc0),   # cbnz x0, #0: a loop to the entry
                            (8, 0x17fffffc),   # the error block's b #0x10: back into the body
                            (5, 0xa9400412)):  # ldp x18, x1, [x0] stays good in this form, below
            with self.subTest(index=index, word=hex(word)):
                words = GUARDS.copy(); words[index] = word
                self.assertEqual(self.check(words, 7), index == 5)

    def test_n_byte_framed_thunk_with_error_blocks(self):
        self.assertTrue(self.check(FRAME, 8))
        # Callee-saved spills around the frame pair and their restores in the epilogue, as on Ori
        spills = [0xd10143ff,  # sub sp, sp, #0x50
                  0xa9025ff8,  # stp x24, x23, [sp, #0x20]
                  0xa90357f6,  # stp x22, x21, [sp, #0x30]
                  0xa9047bfd,  # stp x29, x30, [sp, #0x40]
                  0x910103fd,  # add x29, sp, #0x40
                  0xb4000100,  # cbz x0, #0x34
                  0xf90003e0,  # str x0, [sp]: a local below the spills
                  0xf9400012,  # ldr x18, [x0]
                  0xa9447bfd,  # ldp x29, x30, [sp, #0x40]
                  0xa94357f6,  # ldp x22, x21, [sp, #0x30]
                  0xa9425ff8,  # ldp x24, x23, [sp, #0x20]
                  0x910143ff,  # add sp, sp, #0x50
                  0xd61f0240,  # br x18
                  0x90000000,  # adrp x0, #0
                  0x940003f0,  # bl out of the function
                  0]
        self.assertTrue(self.check(spills, 12))

    def test_function_calls_come_before_the_load(self):
        # A frame that saved x30 may call. A callee can change x18, so not after its load
        call = FRAME[:4] + [0x94000400] + FRAME[4:]
        call[3] = 0xb40000e0   # cbz x0 still reaches the code after the br
        self.assertTrue(self.check(call, 9))
        late = FRAME[:5] + [0x94000400] + FRAME[5:]
        late[3] = 0xb40000e0
        self.assertFalse(self.check(late, 9))
        for word in (0x94000400, 0xd63f0000):   # after the restore x30 is live again
            bad = FRAME[:7] + [word] + FRAME[7:]
            bad[3] = 0xb40000e0
            with self.subTest(word=hex(word)):
                self.assertFalse(self.check(bad, 9))

    def test_function_body_branches(self):
        # An ordinary function's lazy init: a forward branch over a call and a store through a global, ahead of the load
        init = [0xd10083ff,  # 0x00: sub sp, sp, #0x20
                0xa9017bfd,  # 0x04: stp x29, x30, [sp, #0x10]
                0x910043fd,  # 0x08: add x29, sp, #0x10
                0x37000068,  # 0x0c: tbnz w8, #0, #0x18
                0x94000400,  # 0x10: bl #0x1010
                0x39000128,  # 0x14: strb w8, [x9]
                0xf9400012,  # 0x18: ldr x18, [x0]
                0xa9417bfd,  # 0x1c: ldp x29, x30, [sp, #0x10]
                0x910083ff,  # 0x20: add sp, sp, #0x20
                0xd61f0240,  # 0x24: br x18
                0xd65f03c0]  # 0x28: another path's end
        self.assertTrue(self.check(init, 9))
        for index, word, why in ((3, 0xb5ffffa0, 'cbnz x0, #0: back into the frame setup'),
                                 (3, 0xb50000a0, 'cbnz x0, #0x20: between the restore and the br'),
                                 (3, 0x14000005, 'b #0x20: the same by a jump'),
                                 (10, 0x17fffffc, 'b #0x18: the code after the br comes back'),
                                 (10, 0x97fffffe, 'bl #0x20: a call into the function'),
                                 (4, 0xd61f0100, 'br x8: a jump whose targets are unknown')):
            with self.subTest(why=why):
                words = init.copy(); words[index] = word
                self.assertFalse(self.check(words, 9))
        # A guard may land on the load, or skip it for the restore: the frame's end still runs straight
        self.assertTrue(self.check(init[:3] + [0xb5000060] + init[4:], 9))
        self.assertTrue(self.check(init[:3] + [0xb5000080] + init[4:], 9))   # cbnz x0, #0x1c
        # A loop in the body, and a guard after the load that leaves for code after the br
        looped = init.copy(); looped[5] = 0xb5ffffe0   # cbnz x0, #0x10
        self.assertTrue(self.check(looped, 9))
        guard = FRAME[:5] + [0xb4000092] + FRAME[6:]   # cbz x18, #0x24
        self.assertTrue(self.check(guard, 8))

    def test_function_may_have_other_paths_after_the_jump(self):
        for tail in ([0xd65f03c0],              # its other path returns
                     [0xd61f0100],              # or jumps through another register
                     [0xd63f0100, 0],           # or calls through one
                     [0xaa0003e0],              # or runs on past the unwind entry
                     [0]):                      # or a trap fills the space: no guard needed
            with self.subTest(tail=tail):
                self.assertTrue(self.check(FRAME[:3] + [0xd503201f] + FRAME[4:9] + tail, 8))

    def test_n_byte_frame_must_come_back_as_found(self):
        for index, word in ((7, 0x9100c3ff),   # add sp, sp, #0x30: another size
                            (6, 0xa9407bfd),   # ldp x29, x30, [sp]: another slot
                            (1, 0xa9007bfd),   # stp x29, x30, [sp]: so is this save
                            (1, 0xa90107e0),   # stp x0, x1, [sp, #0x10]: the pair never saved
                            (2, 0x910003fd),   # mov x29, sp: not the saved pair's address
                            (4, 0x8b000252),   # add x18, x18, x0: not a pointer load
                            (5, 0x9100001f),   # mov sp, x0
                            (5, 0xaa0003fe),   # mov x30, x0
                            (5, 0xaa0003fd)):  # mov x29, x0
            with self.subTest(index=index, word=hex(word)):
                words = FRAME.copy(); words[index] = word
                self.assertFalse(self.check(words, 8))
        for word in (0xd10043ff, 0xaa0003e1):   # sub sp after the restore; a move is fine there
            with self.subTest(word=hex(word)):
                words = FRAME[:7] + [word] + FRAME[7:]
                words[3] = 0xb40000e0
                self.assertEqual(self.check(words, 9), word == 0xaa0003e1)

    def test_n_byte_stores_are_checked_by_their_bytes(self):
        # The pair is at sp + 0x10, which is x29 + 0
        for word, good in ((STRX(0, 31), True),            # [sp]
                           (0xf80083e0, True),             # stur x0, [sp, #8], its last byte right below the pair
                           (STP(0, 1, 31, 8), False),      # sp + 8 .. 0x18 overlaps the pair's first half
                           (STRX(0, 31, 2), False),        # sp + 0x10
                           (STRX(0, 31, 3), False),        # sp + 0x18
                           (0x390063e0, False),            # strb w0, [sp, #0x18]: one byte is enough
                           (0xf90013e0, True),             # [sp, #0x20]: the caller's stack arguments
                           (STRX(0, 29), False),           # x29 + 0
                           (STUR(0, 29, 15), False),       # x29 + 15
                           (STRX(0, 29, 2), True),         # x29 + 0x10: above the pair
                           (STUR(0, 29, -8), True),        # x29 - 8: below it
                           (STP(0, 1, 29, -8), False),     # x29 - 8 .. 8
                           (STRX(0, 9), True),             # another base: a function's callees cannot be proven either
                           (0xf8206be0, False),            # str x0, [sp, x0]: a register offset is unproven
                           (0xf81f0fe0, False)):           # str x0, [sp, #-0x10]!
            with self.subTest(word=hex(word)):
                words = FRAME.copy(); words[5] = word
                self.assertEqual(self.check(words, 8), good)

    def test_exclusive_and_atomic_accesses_are_not_modelled(self):
        for word in (0x88007c20, 0xc89ffc20, 0xb8208020):   # stxr w0, w0, [x1]; stlr x0, [x1]; swp w0, w0, [x1]
            with self.subTest(word=hex(word)):
                words = FRAME.copy(); words[5] = word
                self.assertFalse(self.check(words, 8))

    def test_nothing_is_stored_between_the_restore_and_the_jump(self):
        bad = FRAME[:7] + [STRX(0, 31, 3)] + FRAME[7:]
        bad[3] = 0xb40000e0
        self.assertFalse(self.check(bad, 9))

    def test_thunk_error_blocks_never_return(self):
        for index, word in ((8, 0xd65f03c0),   # ret
                            (9, 0xd65f03c0),
                            (9, 0xd61f0100),   # br x8
                            (9, 0xd63f0100),   # blr x8
                            (9, 0xaa0003e0),   # runs on past the blocks
                            (8, 0xd503201f),   # no call out of the function
                            (8, 0x97fffffa),   # bl into the body
                            (9, 0x17fffffc)):  # b back into the body
            with self.subTest(index=index, word=hex(word)):
                words = GUARDS.copy(); words[index] = word
                self.assertFalse(self.check(words, 7))
        self.assertTrue(self.check(GUARDS[:9], 7))   # an error call needs no trap after it
        longer = GUARDS[:8] + [0x90000000, 0x91000000, 0x94000400, 0x90000000, 0x94000400, 0x17ffffff]   # adrp, add, bl; adrp, bl; b back
        self.assertTrue(self.check(longer, 7))

    def test_thunk_rejects_what_a_function_may_do(self):
        for word in (0x94000400, 0xd63f0000,   # calls
                     STRX(0, 9, 2)):           # a store through another base
            with self.subTest(word=hex(word)):
                words = GUARDS.copy(); words[5] = word; words[3] = 0xf9400012
                self.assertFalse(self.check(words, 7))

    def test_ldp_thunk_with_trap_padding(self):   # the unwind bounds include the padding after the br: Harvest Moon main+0x443b18 is followed by udf #0
        self.assertTrue(self.check([0xa953c632, 0xd61f0240, 0], 1))
        self.assertTrue(self.check([0xa953c632, 0xd61f0240, 0, 0], 1))
        self.assertFalse(self.check([0xa953c632, 0xd61f0240, 0x94000400], 1))     # a call after the br: not padding
        self.assertFalse(self.check([0xf9400812, 0xd61f0240, 0], 1))              # an ldr with padding keeps the old answer (no frame proof)
        self.assertFalse(self.check([0xa9bf7bfd, 0xa953c632, 0xd61f0240, 0], 2))  # a frame first

    def test_terminal_rule_ldp_only_without_a_frame(self):
        # An ldp into x18 is also how a frame is restored: the terminal rule takes it only where nothing writes sp, x29 or x30 and the pair's other register is no frame register
        self.assertTrue(self.check([0xa953c632, 0xd61f0240], 1))                  # ldp x18, x17, [x17, #0x138]; br x18 (Harvest Moon: The Winds of Anthos main+0x443b18)
        self.assertTrue(self.check([0xa9400412, 0xd61f0240], 1))                  # ldp x18, x1, [x0]; br x18
        self.assertFalse(self.check([0xa9bf7bfd, 0xa9400412, 0xd61f0240], 2))     # stp x29, x30, [sp, #-0x10]! first: a frame
        self.assertFalse(self.check([0xa94003f2, 0xd61f0240], 1))                 # ldp x18, x0, [sp]: the stack pointer as the base
        self.assertFalse(self.check([0xa9407c12, 0xd61f0240], 1))                 # ldp x18, xzr, [x0]: no plain pointer pair
        self.assertFalse(self.check([0xa953ca31, 0xd61f0240], 1))                 # ldp x17, x18, [x17, #0x138]: x18 is the second register
        self.assertFalse(self.check([0xa9407812, 0xd61f0240], 1))                 # ldp x18, x30, [x0]: the link register as the second register

    def test_unframed_thunk_with_padding(self):   # Core Keeper 1.3.0.5 stopped at main+0x36a89f8 "not a table", report #3767: the form nxnative reads and this rewriter did not
        def padded(words, j): return scope['tail_call_padded'](decode(words), j)
        LDR, BR, NOP = 0xf9400812, 0xd61f0240, 0xd503201f                         # ldr x18, [x0, #0x10]; br x18
        for tail in ([0], [NOP], [NOP, NOP, 0]):
            with self.subTest(tail=tail):
                self.assertTrue(padded([LDR, 0xaa0103e0, BR, *tail], 2))          # mov x0, x1 between
                self.assertFalse(self.check([LDR, 0xaa0103e0, BR, *tail], 2))     # the older forms still answer as before: this one is asked after them
        self.assertTrue(padded([LDR, 0xf94003f0, BR, 0], 2))                      # ldr x16, [sp]: a stack argument
        self.assertFalse(padded([LDR, BR], 1))                                    # nothing after the br: tail_call_at_end's
        self.assertFalse(padded([LDR, BR, 0x94000400], 1))                        # a call after the br
        self.assertFalse(padded([0xa9bf7bfd, LDR, BR, 0], 2))                     # a frame
        self.assertFalse(padded([LDR, 0xa8c17bfd, BR, 0], 2))                     # x29, x30 written
        self.assertFalse(padded([0xb4000060, LDR, BR, 0], 2))                     # a branch: not a straight line
        self.assertFalse(padded([0x8b010012, BR, 0], 1))                          # add x18, x0, x1: a computed target, maybe a table
        self.assertFalse(padded([LDR, 0x8b010252, BR, 0], 2))                     # the same after a load

    def test_the_padded_form_is_asked_last(self):   # so a module that was rewritten before keeps its bytes, and its pack stays current
        src = (TOOLS / 'patch_nso.py').read_text(encoding='utf-8')
        at = src.index('if not tgt and tail_call_padded(insl, j)')
        self.assertLess(src.index("registered_jump_table(PATCHES['JUMP_TABLES']"), at)
        self.assertRegex(src[at:].split('\n')[1], r'^ +refused = \[\]')


LDR = lambda t, n, o=0: 0xf9400000 | o // 8 << 10 | n << 5 | t               # noqa: E731   ldr xt, [xn, #o]   (31: sp)
STR = lambda t, n, o=0: 0xf9000000 | o // 8 << 10 | n << 5 | t               # noqa: E731
MOVR = lambda d, s: 0xaa0003e0 | s << 16 | d                                 # noqa: E731   mov xd, xs
CBZ = lambda t, k: 0xb4000000 | (k & 0x7ffff) << 5 | t                       # noqa: E731   cbz xt, k instructions on
BLR = lambda n: 0xd63f0000 | n << 5                                          # noqa: E731
BR18, RET, BRK, NOP = 0xd61f0240, 0xd65f03c0, 0xd4200000, 0xd503201f
PUSH, POP, FP = 0xa9be7bfd, 0xa8c27bfd, 0x910003fd                            # stp x29, x30, [sp, #-0x20]!; ldp x29, x30, [sp], #0x20; mov x29, sp

# IL2CPP's virtual call as the last thing of a method: a frame with x19 in it, calls, and the error block after the br
METHOD = [PUSH, STR(19, 31, 0x10), FP, MOVR(19, 0), CBZ(0, 9), LDR(8, 0), BLR(8), LDR(8, 19), LDR(18, 8, 0x138), MOVR(0, 19),
          LDR(19, 31, 0x10), POP, BR18, BRK]
METHOD[4] = CBZ(0, 9)                                                         # to the brk
# The same without a frame: a null guard, the pointer, the br, the error block
GUARD = [CBZ(0, 5), LDR(8, 0), LDR(18, 8, 0x138), LDR(2, 8, 0x140), BR18, BRK]
# A function whose fast path makes no frame, and whose other path makes one and leaves by a ret
WRAPPED = [LDR(8, 0), CBZ(8, 3), LDR(18, 8, 0x10), BR18, PUSH, FP, BLR(1), POP, RET]
# The pointer a call returned
RETURNED = [PUSH, STR(19, 31, 0x10), MOVR(19, 0), BLR(1), MOVR(18, 0), MOVR(0, 19), LDR(19, 31, 0x10), POP, BR18, NOP, NOP]
# A function pointer picked by number from a constant table, the frame taken down before the jump
PICKED = [PUSH, FP, BLR(2), 0x90000008, 0x91100108, 0xf8605912, POP, BR18, BRK]   # adrp x8; add x8, x8, #0x400; ldr x18, [x8, w0, uxtw #3]


class Proved(unittest.TestCase):
    """3DECKER-NX: tail_call_proved, for a br x18 of any shape (Core Keeper's base version stopped at main+0x1168c98 after 1.3.0.5 had stopped at another; report #3767)"""
    @classmethod
    def setUpClass(cls):
        cls.scope = {'re': re}
        exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith('tail_call')], type_ignores=[]), 'patch_nso.py', 'exec'), cls.scope)

    def proved(self, words, entries=(), found=None, failed=None, landing=None, noreturn=lambda a: False, pointed=lambda lo, hi: False):
        ins = decode(words); self.assertEqual(len(ins), len(words)); j = words.index(BR18)
        self.assertFalse(self.scope['tail_call'](ins, j) or self.scope['tail_call_padded'](ins, j), 'an older form reads it')
        return self.scope['tail_call_proved'](ins, j, lambda a: 0 <= a < 0x100000, entries, found or {}, failed or {}, landing or {}, noreturn, pointed=pointed)

    def test_shapes_that_leave_the_function(self):
        for name, words in dict(method=METHOD, guard=GUARD, wrapped=WRAPPED, returned=RETURNED, picked=PICKED).items():
            with self.subTest(name): self.assertTrue(self.proved(words))
        self.assertTrue(self.proved(METHOD, entries=(0,)), 'calls to the function itself')

    def swap(self, words, k, w): out = list(words); out[k] = w; return out

    def test_a_frame_still_there_is_refused(self):
        for name, words in dict(frame=self.swap(METHOD, 11, NOP), register=self.swap(METHOD, 10, NOP), link=self.swap(METHOD, 11, 0x910083ff),   # link: add sp, sp, #0x20
                                other_slot=self.swap(METHOD, 10, LDR(19, 31, 0x18)), overwritten=self.swap(METHOD, 9, STR(0, 31, 0x10)),
                                one_path=self.swap(WRAPPED, 5, 0x17fffffd)).items():      # one_path: the framed path goes on at the ldr of the fast one
            with self.subTest(name): self.assertFalse(self.proved(words))

    def test_what_may_be_a_jump_table_is_refused(self):
        self.assertFalse(self.proved([PUSH, FP, BLR(2), LDR(18, 0), 0x8b000252, POP, BR18, BRK]), 'add x18, x18, x0')
        self.assertFalse(self.proved([PUSH, FP, BLR(2), 0xb9400012, POP, BR18, BRK]), 'ldr w18')
        labels = [0x90000008, 0x91100108, 0xf8605912, BR18, RET, RET]                # a list of labels at a constant address, no frame: a computed goto
        self.assertFalse(self.proved(labels))
        self.assertFalse(self.proved([0x90000008, 0x91100108, 0x8b204d08, LDR(18, 8), BR18, RET, RET]), 'its index added first')   # add x8, x8, w0, uxtw #3
        self.assertFalse(self.proved([0x90000012, 0x91004252, BR18, NOP, RET]), 'adrp x18; add x18, x18, #0x10: an address in the function')
        self.assertTrue(self.proved([0x90000012, 0x91100252, BR18, NOP, RET]), 'an address in another function')
        self.assertFalse(self.proved([NOP, BR18, RET]), "x18 as the caller left it")

    def test_a_label_of_the_function_reached_through_memory_is_refused(self):
        """A computed goto whose labels were put in memory (threaded code): the br is a jump inside the function, whose code may keep x16 and x17 across it, and a tail call's site writes both"""
        threaded = [0xf8408412, BR18, 0x8b020021, 0x17fffffd]                          # ldr x18, [x0], #8; br x18; the label: add x1, x1, x2; b to the ldr
        self.assertTrue(self.proved(threaded))
        self.assertFalse(self.proved(threaded, pointed=lambda lo, hi: any(lo < a < hi for a in (8,))), 'the module holds the label')
        self.assertTrue(self.proved(threaded, pointed=lambda lo, hi: any(lo < a < hi for a in (0, 0x10))), 'the function and the next one')
        stored = [0x100000a9, STR(9, 1), NOP, LDR(18, 1), BR18, 0x8b020021, 0x17fffffd, RET]   # adr x9, the add; str x9, [x1]; ...; ldr x18, [x1]
        self.assertFalse(self.proved(stored)); self.assertTrue(self.proved(self.swap(stored, 0, NOP)))

    def test_a_number_through_the_stack_is_refused(self):
        sub, add = 0xd10083ff, 0x910083ff                                              # sub / add sp, sp, #0x20
        self.assertFalse(self.proved([sub, 0x8b2053e8, STR(9, 8, 8), LDR(18, 8, 8), add, BR18, RET]), 'add x8, sp, w0, uxtw #4: an element of an array')
        self.assertFalse(self.proved([sub, 0x910023e8, 0x910043e9, 0x9a891108, 0x8b0b014c, STR(12, 31, 8), LDR(18, 8), add, BR18, RET]), 'csel of two of its slots')
        loop = [PUSH, STR(19, 31, 0x10), 0xd10103ff, MOVR(19, 0), 0x910003e8, 0xf800851f, 0xeb13011f, 0x54ffffc1, LDR(18, 19), 0x910103ff, LDR(19, 31, 0x10), POP, BR18, BRK]
        self.assertTrue(self.proved(loop), 'a loop that clears an array on the stack (str xzr, [x8], #8) leaves the saved registers')

    def test_what_an_atomic_leaves_is_no_pointer(self):   # Capstone does not list the register that gets the old value
        for name, w in dict(swp=0xf8208032, ldadd=0xf8200032, cas=0xc8b27c20).items():
            with self.subTest(name): self.assertFalse(self.proved([LDR(18, 0), w, BR18, BRK]))
        self.assertFalse(self.proved(METHOD[:11] + [0xf8200013] + METHOD[11:]), 'ldadd x0, x19, [x0] after x19 was restored')

    def test_unseen_ways_in_are_refused(self):
        self.assertFalse(self.proved(METHOD, entries=(0x14,)), 'a branch from elsewhere into the body')
        self.assertTrue(self.proved(METHOD, landing={0x34: [(0x18, 0x1c)]}), 'a landing pad beside the path')
        other = [LDR(9, 0), 0xd61f0120, *METHOD]                                       # br x9 first: where does it land?
        self.assertFalse(self.proved(other)); self.assertFalse(self.proved(other, failed={4: 'the index is not bounded'}))
        self.assertTrue(self.proved(other, found={4: [8]})); self.assertFalse(self.proved(other, failed={4: 'not a table'}), 'nothing reaches the br')

    def test_words_that_do_not_decode(self):
        ins = decode(METHOD); last = ins[-1].address
        run = lambda ins, j=12: self.scope["tail_call_proved"](ins, j, lambda a: True, (), {}, {}, {}, lambda a: False)
        ins += [x for x in Cs(CS_ARCH_ARM64, CS_MODE_ARM).disasm(b'\0\0\0\0', last + 12)]         # two such words after the function, reached by nothing
        self.assertTrue(run(ins)); self.assertFalse(run(ins[:4] + ins[5:], 11), 'one on the way')

    def test_a_call_that_never_returns_ends_its_path(self):
        words = [PUSH, FP, CBZ(0, 2), 0x94000400, LDR(18, 0), POP, BR18, BRK]         # bl throw, then the next block
        self.assertTrue(self.proved(words)); self.assertTrue(self.proved(words, noreturn=lambda a: a == 0x100c))
        words = [CBZ(0, 5), PUSH, FP, 0x94000400, BRK, LDR(18, 1), BR18, RET]
        words[4] = NOP                                                                 # the framed path would run into the frameless one
        self.assertFalse(self.proved(words)); self.assertTrue(self.proved(words, noreturn=lambda a: a == 0x100c))

    def test_the_rewriter_takes_them(self):
        """Through the real rewriter, which stopped at each ("jump table ... (not a table)"); a computed goto's list still stops it"""
        from test_nso import make_nso
        from test_nso_match import image
        def rewrite(words, label=None):   # label: held by the module's data, as its relocations say
            with tempfile.TemporaryDirectory() as tmp:
                raw = image({0x100: words, 0x1c0: [RET]})
                if label:
                    struct.pack_into('<i', raw, 0x24, 0x2100 - 0x20); struct.pack_into('<qQqQqQ', raw, 0x2100, 7, 0x2200, 8, 24, 0, 0); struct.pack_into('<QQq', raw, 0x2200, 0x2300, 1027, label)
                src = Path(tmp) / 'main'; src.write_bytes(make_nso((raw[:0x1000], raw[0x1000:0x3000], raw[0x3000:])))
                run = subprocess.run([sys.executable, str(TOOLS / 'patch_nso.py'), str(src), tmp, 'main', '--target', 'android'],
                                     env=dict(os.environ, DM_GAME='010015100B514000', DM_REWRITE_J='1'), capture_output=True, text=True)
                return run, (Path(tmp) / 'main.patched.bin').read_bytes() if run.returncode == 0 else b''
        for name, words in dict(method=METHOD, guard=GUARD, wrapped=WRAPPED, returned=RETURNED).items():
            with self.subTest(name):
                run, img = rewrite(words); at = 0x100 + 4 * words.index(BR18)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                self.assertIn(f'br x18 {at:x}: leaves its function', run.stdout)
                self.assertEqual(struct.unpack_from('<I', img, at)[0] >> 26, 5, 'a b to the copy')
        run, img = rewrite([0xf8408412, BR18, 0x8b020021, 0x17fffffd])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        run, _ = rewrite([0xf8408412, BR18, 0x8b020021, 0x17fffffd], label=0x108)
        self.assertNotEqual(run.returncode, 0); self.assertIn('the module holds the address of a place inside the function', run.stdout + run.stderr)
        run, _ = rewrite([0x90000008, 0x91100108, 0xf8605912, BR18, RET, RET])
        self.assertNotEqual(run.returncode, 0); self.assertIn('jump table 10c (not a table; x18 is no pointer as it was loaded (from a table, without a frame); adrp', run.stdout + run.stderr)   # what a report then says

    def test_asked_last(self):   # a module that was rewritten before keeps its bytes, and its pack stays current
        src = (TOOLS / 'patch_nso.py').read_text(encoding='utf-8')
        at = src.index('if tail_call_proved(insl, j, *proved_ctx, why=refused, pointed=pointed)')
        self.assertLess(src.index('if not tgt and tail_call_padded(insl, j)'), at)
        after = src[at:].split('\n')
        self.assertRegex(after[2], r'^ +if not tgt and \(far := jump_bytes_far\(insl, j, straight=512\)\)')   # 3DECKER-NX: the form of EA SPORTS FC 24, later still
        self.assertRegex(after[3], r'^ +assert tgt, ')


if __name__ == '__main__':
    unittest.main()
