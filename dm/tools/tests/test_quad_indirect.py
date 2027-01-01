"""Indirect quads on the GPU (dm/gfx/vk_android/quad_indirect.comp, vka_quadind.inc): the shader's own text, compiled as C, gives the arguments of the rule in C
(vka_draw_range.h vkdi_quad_args) and, for every record that can be drawn, the vertices the CPU expansion gives; the SPIR-V is the one of that text; both engines look for the
records before the pass and take the arguments."""
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
STD, MALI = ROOT / 'dm/gfx/vk_android', ROOT / 'dm/gfx/vk_android_mali'
RUN = ROOT / 'dm/tools/tests/vk_compute_run.c'
CC = shutil.which('clang') or shutil.which('cc')

MAIN = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "vka_draw_range.h"
typedef uint32_t uint;
static struct { uint w[11 * 128]; } b;
static struct { uint over, count, inst; } note;
static struct { uint n, cap, dst, work, lim; } g;
static struct { uint x; } gl_GlobalInvocationID;
#define atomicAdd(m, v) ((m) += (v))
static void shader(void) {
@BODY@
}
enum { CAP = VKDI_IND_QUADS * 6 };
static uint ix(uint i) { static const uint t[6] = {0, 1, 2, 0, 2, 3}; return 4 * (i / 6) + t[i % 6]; }   // the shared index buffer
static uint seed = 1; static uint rnd(void) { seed = seed * 1664525u + 1013904223u; return seed ^ seed >> 15; }
static void dump(const char *p, const void *d, size_t n) { FILE *f = fopen(p, "wb"); assert(f && fwrite(d, 1, n, f) == n); fclose(f); }
int main(int argc, char **argv) {
    static const uint edge[] = {0, 1, 3, 4, 5, 7, 8, 12, 4096, 1u << 18, (1u << 20) - 4, 1u << 20, (1u << 20) + 4, 1u << 24, 1u << 26, 454696479, 454827292, 0x3F800000, 0x7FFFFFFF, 0x80000000u, 0xFFFFFFFCu, 0xFFFFFFFFu};
    enum { E = sizeof edge / sizeof *edge };
    uint drawn = 0, refused = 0, based = 0, past = 0;
    for (uint round = 0; round < 4000; round++) {
        uint n = 1 + rnd() % 128, want_over = 0; memset(&b, 0xAA, sizeof b); memset(&note, 0, sizeof note);
        g.n = n; g.cap = CAP; g.dst = 4 * n; g.work = VKDI_IND_WORK / 4; g.lim = 9 * n;
        if (argc > 1) { n = 128; g.n = n; g.dst = 4 * n; g.lim = 9 * n; }
        for (uint i = 0; i < 4 * n; i++) b.w[i] = rnd() & 1 ? edge[rnd() % E] : rnd() >> (rnd() % 32);
        for (uint i = 0; i < n; i++) { int alone = rnd() & 1; b.w[g.lim + 2 * i] = alone ? 0 : rnd() % 40; b.w[g.lim + 2 * i + 1] = alone ? 1 : rnd() % 8 ? rnd() % 40 : rnd(); }
        uint in[11 * 128]; memcpy(in, b.w, sizeof in);
        if (argc > 1) dump(argv[1], in, sizeof in);
        for (uint i = 0; i < 128; i++) { gl_GlobalInvocationID.x = i; shader(); }   // the whole workgroup, past n as well
        if (argc > 1) { dump(argv[2], b.w, sizeof in); dump(argv[3], &note, 4); return 0; }
        assert(!memcmp(in, b.w, 16 * n) && !memcmp(in + 9 * n, b.w + 9 * n, sizeof in - 36 * n));   // the records, the counts and what follows are not touched
        for (uint i = 0; i < n; i++) {
            const uint *r = in + 4 * i, *o = b.w + 4 * n + 5 * i; uint w[5]; int ok = vkdi_quad_args(r, CAP, w);
            if (in[9 * n + 2 * i] >= in[9 * n + 2 * i + 1]) { assert(!o[0] && !o[1]); past++; continue; }   // past its multi-draw's count, whatever the record holds
            assert(!memcmp(o, w, 20));
            if (!ok) { want_over++; refused++; assert(!o[0] && !o[1]); continue; }
            assert((uint64_t)o[0] / 6 * 4 * o[1] <= VKDI_IND_WORK);
            assert((uint64_t)o[2] + o[0] <= CAP);   // never past the shared indices
            assert(o[0] == r[0] / 4 * 6 && o[1] == r[1] && o[4] == r[3]);
            for (uint k = 0; k < o[0]; k += 1 + o[0] / 40) assert(ix(o[2] + k) + o[3] == r[2] + ix(k));   // the vertices of the CPU expansion (first + 4 q + t)
            if (o[0]) { drawn++; if (o[3]) based++; }
        }
        assert(note.over == want_over);
    }
    assert(drawn > 1000 && refused > 1000 && based > 100 && past > 1000);
    puts("ok"); return 0;
}
'''


def exec_c(tree):
    return (tree / 'vka_exec.c').read_text(encoding='utf-8')


def func(text, head):
    i = text.index(head)
    return text[i:text.index('\n}', i)]


class Shader(unittest.TestCase):
    def test_spirv_is_of_this_text(self):
        text = (STD / 'quad_indirect.comp').read_bytes().replace(b'\r\n', b'\n')
        head = (STD / 'vka_quad_indirect_spv.h').read_text(encoding='utf-8')
        self.assertIn('sha256 ' + hashlib.sha256(text).hexdigest()[:16], head, 'quad_indirect.comp changed: make vka_quad_indirect_spv.h again')

    @unittest.skipUnless(CC, 'needs a C compiler')
    def test_same_rule_and_same_vertices(self):
        text = (STD / 'quad_indirect.comp').read_text(encoding='utf-8')
        body = text[text.index('void main() {') + len('void main() {'):text.rindex('}')]
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = pathlib.Path(tmp, 'q.c'), pathlib.Path(tmp, 'q.exe')
            src.write_text(MAIN.replace('@BODY@', body), encoding='utf-8')
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-I', str(STD), str(src), '-o', str(exe)], check=True)
            r = subprocess.run([str(exe)], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    @unittest.skipUnless(CC and os.name == 'posix', 'needs a C compiler and dlopen')
    def test_on_a_driver(self):
        """the module itself, on the machine's Vulkan driver: the same words as its text as C"""
        text = (STD / 'quad_indirect.comp').read_text(encoding='utf-8')
        body = text[text.index('void main() {') + len('void main() {'):text.rindex('}')]
        words = re.findall(r'0x([0-9a-f]{8}),', (STD / 'vka_quad_indirect_spv.h').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp); (t / 'q.c').write_text(MAIN.replace('@BODY@', body), encoding='utf-8'); (t / 'q.spv').write_bytes(b''.join(bytes.fromhex(w)[::-1] for w in words))
            subprocess.run([CC, '-std=gnu11', '-O1', '-I', str(STD), str(t / 'q.c'), '-o', str(t / 'q')], check=True)
            subprocess.run([CC, '-I', str(ROOT / 'dm/third_party/vulkan-headers/include'), str(RUN), '-ldl', '-o', str(t / 'run')], check=True)
            subprocess.run([str(t / 'q'), str(t / 'b'), str(t / 'want'), str(t / 'over')], check=True); (t / 'note').write_bytes(bytes(16))
            r = subprocess.run([str(t / 'run'), str(t / 'q.spv'), '2', f'128,{6 << 18},512,{1 << 24},{9 * 128}', str(t / 'b'), str(t / 'note')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if 'skipped' in r.stdout: self.skipTest(r.stdout.strip())
            print(r.stdout.strip())
            self.assertEqual((t / 'b').read_bytes(), (t / 'want').read_bytes())
            self.assertEqual((t / 'note').read_bytes()[:4], (t / 'over').read_bytes())


class Engines(unittest.TestCase):
    def test_same_rule_file(self):
        self.assertEqual((STD / 'vka_draw_range.h').read_bytes(), (MALI / 'vka_draw_range.h').read_bytes())

    def test_looked_for_before_the_pass(self):
        for tree, default in ((STD, 0), (MALI, 0)):
            with self.subTest(tree.name):
                t = exec_c(tree)
                self.assertIn(f'#define QIX_DEFAULT {default}\n', t)
                before = func(t, 'static void mdx_before_draw(')
                self.assertLess(before.index('g_qix_seen = 1'), before.index('qix_on()'))   # the first such draw is converted too
                self.assertIn('if (need) { vka_rp_end_why(VKPE_MESH);' if tree == STD else 'if (need) { vka_rp_end();', before)
                scan = func(t, 'static void mdx_scan(')
                self.assertIn('qix_convert(qq, nqq)', scan)
                self.assertRegex(scan, r'OP_DISPATCH \|\| h\.op == OP_CLEAR_BUF \|\| h\.op == OP_COPY_T2B\) break;')
                self.assertIn('OP_WAIT_EVENT || h.op == OP_WAIT_SYNC || h.op == OP_TF_STATE', scan)

    def test_on_only_where_it_was_made_for(self):   # 3DECKER-NX: off for the rest until a phone has run it
        on = {p.parent.name for p in (ROOT / 'dm/games').glob('*/game.tsv') if 'option.DM_VK_QUAD_IND=on' in p.read_text(encoding='utf-8')}
        self.assertEqual(on, {'0100EAE003A5A000', '0100F15003E64000', '0100A4C023B34000'})

    def test_a_render_condition_still_leaves_them_out(self):
        # each record of a multi-draw is a draw of its own: one a condition leaves out is neither converted nor drawn, and the GPU's own answer is asked for after the conversion
        for tree, skip in ((STD, 'draw_skip()'), (MALI, 'S.rc_skip')):
            with self.subTest(tree.name):
                t = exec_c(tree); at = t.index('case OP_DRAW: ' + ('rcg_settle();' if tree == STD else 'if (S.rc_skip)')); op = t[at:t.index('break;', at)]
                i = op.index(f'if (!rc_out({skip}) && g_cb) {{')
                self.assertNotIn('vka_draw(&S.d', op[:i]); self.assertNotIn('mdx_before_draw', op[:i])
                self.assertLess(op.index('mdx_before_draw(p, d)'), op.index('vka_draw(&S.d'))
                if tree == STD: self.assertLess(op.index('mdx_before_draw(p, d)'), op.index('rcg_draw_begin()'))

    def test_writes_drop_conversions(self):
        for tree in (STD, MALI):
            with self.subTest(tree.name):
                t = exec_c(tree)
                for op, off in (('OP_COPY_B2B', 'uint64_t w[3]; memcpy(w, a, 24); mdx_write_at(w[1], w[2]);'), ('OP_UPDATE_UB', 'uint64_t w[2]; memcpy(w, a, 16); mdx_write_at(w[0], w[1]);')):
                    self.assertIn(f'case {op}: {{ {off} }}', t)
                for op in ('OP_DISPATCH', 'OP_CLEAR_BUF', 'OP_COPY_T2B'):
                    self.assertRegex(t, rf'case {op}: mdx_write\(\);')
                self.assertRegex(t, r'case OP_WAIT_EVENT: case OP_WAIT_SYNC:\r?\n\s+g_qix_n = 0;')
                self.assertIn('case OP_TF_STATE: g_qix_n = 0;', t)
                self.assertIn('g_qix_n = 0;', re.search(r'static void mdx_sub\(void\).*', t)[0])

    def test_drawn_from_the_arguments(self):
        for tree in (STD, MALI):
            with self.subTest(tree.name):
                t = (tree / 'vka_draw.c').read_text(encoding='utf-8')
                self.assertIn('int qx = expand == 1 && ind && dw && vka_qix_args(ind, dw->mdi_cnt, &qx_b, &qx_o);', t)
                self.assertLess(t.index('} else if (qx) {'), t.index('} else if (expand) {   // quads or a line loop'))
                self.assertIn('vkCmdDrawIndexedIndirect(g_cb, qx_b, qx_o, 1, 20);', t)
                self.assertIn('} else if (mdi && !(dw && dw->prim == NVN_DRAW_PRIMITIVE_QUADS && vka_qix_args(dw->ind, mdi, ', t)   # its count is not read on the CPU either
                self.assertIn('if (!vkdi_ind_sane(r[0], r[1])) SKIP(', t)


if __name__ == '__main__':
    unittest.main()
