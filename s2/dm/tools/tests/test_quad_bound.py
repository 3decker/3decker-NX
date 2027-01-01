"""3DECKER-NX: the instances of the Switch 2 engine's indirect quad draws are bounded before the conversion (quad_bound.comp, vka_exec.c qdx_bound): the shader's own text as C,
then the module and the conversion after it on the machine's Vulkan driver."""
import hashlib
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
VK = ROOT / 's2/dm/gfx/vk_android'
CC = shutil.which('clang') or shutil.which('cc')
CAP, WORK, STRIDE = 262144, 1 << 24, 16
RECORDS = [(4, 1, 0, 0), (4, WORK, 3, 1), (4, WORK + 1, 3, 1), (454696479, 454827292, 7, 9), (454696479, 64, 7, 9), (454696479, 65, 7, 9), (3, 0xFFFFFFFF, 0, 0), (0, 0xFFFFFFFF, 0, 0),
           (CAP * 4, 64, 0, 0), (CAP * 4, 65, 0, 0), (0xFFFFFFFF, 1, 2, 3), (0x3F800000, 0x3F800000, 0, 0), (8, WORK // 2, 0, 0), (8, WORK // 2 + 1, 0, 0), (400, 3, 12, 5)]


def records():
    r = random.Random(1)
    return RECORDS + [tuple(r.getrandbits(32) >> r.randrange(32) for _ in range(4)) for _ in range(100 - len(RECORDS))]


def bounded(rec):
    q = min(rec[0] // 4, CAP)
    return rec if q * rec[1] <= WORK else (rec[0], 0, rec[2], rec[3])


def slots(recs):   # one record each 64 bytes, as qdx_convert lays them out
    return b''.join(struct.pack('<4I', *r) + bytes(48) for r in recs)


def module(name, out):
    words = re.findall(r'0x([0-9a-f]{8}),', (VK / name).read_text(encoding='utf-8'))
    out.write_bytes(b''.join(bytes.fromhex(w)[::-1] for w in words))


C = r'''
#include <stdint.h>
#include <stdio.h>
typedef uint32_t uint;
static struct { uint w[16 * 100]; } b; static struct { uint over, count, inst; } note; static struct { uint n, stride, cap, work; } g = {100, 16, 262144, 1u << 24}; static struct { uint x; } gl_GlobalInvocationID;
#define atomicAdd(m, v) ((m) += (v))
static uint min(uint a, uint c) { return a < c ? a : c; }
static void shader(void) {
@BODY@
}
int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "rb"); if (fread(b.w, 4, 1600, f) != 1600) return 1; fclose(f);
    for (uint i = 0; i < 128; i++) { gl_GlobalInvocationID.x = i; shader(); }
    f = fopen(argv[1], "wb"); fwrite(b.w, 4, 1600, f); fclose(f); printf("%u", note.over); return argc != 2;
}
'''


class QuadBound(unittest.TestCase):
    def test_module_is_of_this_text(self):
        text = (VK / 'quad_bound.comp').read_bytes().replace(b'\r\n', b'\n')
        self.assertIn('sha256 ' + hashlib.sha256(text).hexdigest()[:16], (VK / 'vka_quad_bound_spv.h').read_text(encoding='utf-8'), 'quad_bound.comp changed: make vka_quad_bound_spv.h again')

    @unittest.skipUnless(CC, 'needs a C compiler')
    def test_rule(self):
        text = (VK / 'quad_bound.comp').read_text(encoding='utf-8'); body = text[text.index('void main() {') + len('void main() {'):text.rindex('}')]
        recs = records(); want = [bounded(r) for r in recs]
        self.assertTrue(20 < sum(a != b for a, b in zip(recs, want)) < 80)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); (t / 'b.c').write_text(C.replace('@BODY@', body), encoding='utf-8'); (t / 'r').write_bytes(slots(recs))
            subprocess.run([CC, '-std=gnu11', '-Wall', str(t / 'b.c'), '-o', str(t / 'b.exe')], check=True)
            over = subprocess.run([str(t / 'b.exe'), str(t / 'r')], check=True, capture_output=True, text=True).stdout
            self.assertEqual((t / 'r').read_bytes(), slots(want))
            self.assertEqual(int(over), sum(a != b for a, b in zip(recs, want)))

    @unittest.skipUnless(CC and os.name == 'posix', 'needs a C compiler and dlopen')
    def test_on_a_driver(self):
        recs = records()
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp); module('vka_quad_bound_spv.h', t / 'b.spv'); module('vka_quad_indirect_spv.h', t / 'i.spv'); (t / 'r').write_bytes(slots(recs)); (t / 'note').write_bytes(bytes(16))
            subprocess.run([CC, '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), str(ROOT / 'dm/tools/tests/vk_compute_run.c'), '-ldl', '-o', str(t / 'run')], check=True)
            r = subprocess.run([str(t / 'run'), str(t / 'b.spv'), '2', f'100,{STRIDE},{CAP},{WORK}', str(t / 'r'), str(t / 'note')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if 'skipped' in r.stdout: self.skipTest(r.stdout.strip())
            print(r.stdout.strip())
            out = (t / 'r').read_bytes(); self.assertEqual(out, slots([bounded(x) for x in recs]))
            for i, rec in enumerate(recs[:len(RECORDS)]):   # the conversion of the bounded record
                (t / 'one').write_bytes(out[64 * i:64 * i + 64])
                subprocess.run([str(t / 'run'), str(t / 'i.spv'), '1', str(CAP), str(t / 'one')], check=True, stdout=subprocess.DEVNULL)
                a = struct.unpack('<5I', (t / 'one').read_bytes()[32:52])
                self.assertEqual(a, (min(rec[0] // 4, CAP) * 6, bounded(rec)[1], 0, rec[2], rec[3]))
                self.assertLessEqual(a[0] // 6 * a[1], WORK)

    def test_between_the_copies_and_the_conversion(self):
        t = (VK / 'vka_exec.c').read_text(encoding='utf-8'); f = t[t.index('static void qdx_convert('):]; f = f[:f.index('\n}')]
        order = [f.index(s) for s in ('!qdx_bound_init()', 'vkCmdCopyBuffer(', 'qdx_phase_barrier(g_cb, 1)', 'qdx_bound(&s, ', 'g_qdx_pipe)', 'qdx_phase_barrier(g_cb, 2)')]
        self.assertEqual(order, sorted(order))


if __name__ == '__main__':
    unittest.main()
