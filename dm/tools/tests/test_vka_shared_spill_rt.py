"""3DECKER-NX: vka_spv_shared_spill (dm/gfx/vk_android/vka_spvpatch.c): a compute module's shared memory, one array of 32-bit words, moved to a storage buffer with one slice per
workgroup when the module is made, for a device with less shared memory than the program takes (the Adreno 610 has 16 KiB). What it does not know is left alone with a reason, so
that program stays refused. Built with the host's C compiler; the spirv-val check is skipped without SPIRV-Tools."""
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'dm/gfx/vk_android/vka_spvpatch.c'
WORDS = 7808   # 31232 bytes, as FIFA 23's BC encoders
MAIN = r'''
#include "vka_spvpatch.h"
#include <stdio.h>
#include <stdlib.h>
int main(int c, char **v) {
    (void)c; FILE *f = fopen(v[1], "rb"); fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f);
    uint32_t *w = malloc(n); if (fread(w, 1, n, f) != (size_t)n) return 2; fclose(f);
    size_t on = 0; uint32_t slice = 0; char err[200] = "?"; uint32_t *o = vka_spv_shared_spill(w, n / 4, 0, 7, &slice, &on, err, sizeof err);
    free(w); if (!o) { printf("%s", err); return 3; }
    printf("%u", slice); f = fopen(v[2], "wb"); fwrite(o, 4, on, f); fclose(f); free(o); return 0;
}
'''
MAIN_ID, VOID, FN, U, BOOL, ARR, PARR, PU, N, C0, C2, SEM, VAR, ONE, LBL, AC, LD, AT, AC2, VAR2, ARG, F2, L2, PF, CALL, WHOLE, LANE, V3, PV3 = range(1, 30)


def ins(op, *a): return [(len(a) + 1) << 16 | op, *a]


def module(version=0x10300, second=False, call=False, whole=False, spec_sem=False, used=True, init=False, words=WORDS, elem64=False):
    """A compute module with `shared uint s[words]`: a store to word 2, a barrier, an atomic add to word 0 and a load of word 2 added to word 0"""
    w = ins(17, 1) + (ins(17, 11) if elem64 else []) + ins(14, 0, 1)
    w += ins(15, 5, MAIN_ID, *struct.unpack('<2I', b'main\0\0\0\0'), LANE) + ins(16, MAIN_ID, 17, 8, 8, 1)
    w += ins(71, LANE, 11, 27)   # an input of its own (LocalInvocationId)
    if spec_sem: w += ins(71, SEM, 1, 0)
    w += ins(19, VOID) + ins(33, FN, VOID) + ins(21, U, 32, 0)
    w += ins(23, V3, U, 3) + ins(32, PV3, 1, V3) + ins(59, PV3, LANE, 1)
    elem = U
    if elem64: w += ins(21, 40, 64, 0); elem = 40
    w += ins(43, U, N, words) + ins(43, U, C0, 0) + ins(43, U, C2, 2) + ins(43, U, ONE, 1) + ins(50 if spec_sem else 43, U, SEM, 264)   # AcquireRelease | WorkgroupMemory
    w += ins(28, ARR, elem, N) + ins(32, PARR, 4, ARR) + ins(32, PU, 4, elem)
    if init: w += ins(46, ARR, 41)
    if used: w += ins(59, PARR, VAR, 4, *([41] if init else []))
    if second: w += ins(59, PARR, VAR2, 4)
    if call: w += ins(33, PF, VOID, PU)
    w += ins(54, VOID, MAIN_ID, 0, FN) + ins(248, LBL)
    if used and not elem64:
        w += ins(65, PU, AC, VAR, C2) + ins(62, AC, ONE) + ins(224, C2, C2, SEM) + ins(65, PU, AC2, VAR, C0)
        w += ins(61, U, LD, AC) + ins(234, U, AT, AC2, C2, C0, LD)
        if call: w += ins(57, VOID, CALL, F2, AC)
        if whole: w += ins(61, ARR, WHOLE, VAR)
    w += ins(253) + ins(56)
    if call: w += ins(54, VOID, F2, 0, PF) + ins(55, PU, ARG) + ins(248, L2) + ins(253) + ins(56)
    return struct.pack(f'<{5 + len(w)}I', 0x07230203, version, 0, 64, 0, *w)


def walk(data):
    w = struct.unpack(f'<{len(data) // 4}I', data); i = 5
    while i < len(w):
        yield w[i] & 0xffff, w[i + 1:i + (w[i] >> 16)]; i += w[i] >> 16


class SharedSpill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc') or shutil.which('clang')
        if not cc: raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory(); cls.d = Path(cls.tmp.name); cls.exe = cls.d / 'spill'
        (cls.d / 'm.c').write_text(MAIN, encoding='utf-8', newline='')
        r = subprocess.run([cc, '-std=c11', '-O1', '-I', str(SRC.parent), str(SRC), str(cls.d / 'm.c'), '-o', str(cls.exe)], capture_output=True, text=True)
        if r.returncode: raise AssertionError(r.stderr)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def run_spill(self, data):
        (self.d / 'in.spv').write_bytes(data); out = self.d / 'out.spv'; out.unlink(missing_ok=True)
        r = subprocess.run([str(self.exe), str(self.d / 'in.spv'), str(out)], capture_output=True, text=True)
        self.assertIn(r.returncode, (0, 3), r.stderr)
        return (out.read_bytes() if r.returncode == 0 else None), r.stdout

    def val(self, data):
        if not shutil.which('spirv-val'): return
        (self.d / 'v.spv').write_bytes(data)
        r = subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', str(self.d / 'v.spv')], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_array_becomes_a_slice_of_a_storage_buffer(self):
        src = module(); self.val(src); out, slice_ = self.run_spill(src)
        self.assertIsNotNone(out, slice_); self.assertEqual(slice_, str(WORDS * 4)); self.val(out)
        ops = list(walk(out)); deco = [a for o, a in ops if o == 71]
        self.assertFalse([a for o, a in ops if o == 59 and a[2] == 4], 'a workgroup variable is left')
        buf = [a[1] for o, a in ops if o == 59 and a[2] == 12]; self.assertEqual(len(buf), 1)
        self.assertIn((buf[0], 34, 0), deco); self.assertIn((buf[0], 33, 7), deco); self.assertIn((buf[0], 23), deco)   # set 0, binding 7, Coherent
        self.assertTrue({26, 24} <= {a[2] for a in deco if a[1] == 11})   # WorkgroupId and NumWorkgroups
        const = {a[1]: a[2] for o, a in ops if o == 43}
        self.assertEqual([const[a[2]] for o, a in ops if o == 224], [264 | 0x40])   # the barrier orders the buffer too
        chains = [a for o, a in ops if o == 65]; self.assertEqual(len(chains), 2)
        adds = {a[1]: a[2:] for o, a in ops if o == 128}
        for c, index in zip(chains, (2, 0)):   # data[base + the program's own index]
            self.assertEqual((c[2], const[c[3]], len(c)), (buf[0], 0, 5)); self.assertIn(index, [const.get(x) for x in adds[c[4]]])

    def test_a_module_without_shared_memory_is_left_without_a_reason(self):
        self.assertEqual(self.run_spill(module(used=False)), (None, ''))

    def test_what_it_does_not_know_is_left_with_a_reason(self):
        for name, kw, why in (('two variables', dict(second=True), 'more than one'), ('a pointer given to a function', dict(call=True), 'pointer'), ('a whole load', dict(whole=True), 'whole'),
                              ('specialized barrier semantics', dict(spec_sem=True), 'semantics'), ('SPIR-V 1.0', dict(version=0x10000), '1.3'), ('an initializer', dict(init=True), ''),
                              ('64-bit words', dict(elem64=True), '32-bit words')):
            with self.subTest(name):
                out, err = self.run_spill(module(**kw)); self.assertIsNone(out); self.assertTrue(err); self.assertIn(why, err)

    def test_a_cut_module_is_left(self):
        src = module()
        for n in range(20, len(src), 4): self.run_spill(src[:n])   # (no crash; the last instructions cut may still leave a module it takes)

    def test_only_a_program_over_the_devices_limit_takes_it(self):
        t = (SRC.parent / 'vka_shader.c').read_text(encoding='utf-8')
        f = t[t.index('static const cs_spill *cs_spill_of('):]; f = f[:f.index('\n}\n')]
        self.assertIn('e->shared <= smax) return NULL', f); self.assertIn('DM_VK_SHARED_SPILL_RT', f)
        self.assertLess(f.index('e->shared <= smax'), f.index('vka_spv_shared_spill('))
        self.assertTrue(re.search(r'DM_VK_SHARED_SPILL_RT"', (SRC.parent / 'vka_ctl.c').read_text(encoding='utf-8')))


if __name__ == '__main__': unittest.main()
