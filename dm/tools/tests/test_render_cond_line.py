"""What a game's render conditions left out, one line of the log (dm/gfx/nvn/nvn_rcstat.h), and the line of a shorter texture over a longer one's start (vka_tex.c level_child), in both Switch 1 engines"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc

ROOT = Path(__file__).resolve().parents[3]
ENGINES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali')

MAIN = r'''
#include <string.h>
#include "nvn_rcstat.h"
static int g_on, drawn, cleared;
#define VKA_ENV(k, d) (!strcmp(k, "DM_VK_RC_UNWRITTEN") ? g_on : (d))
typedef struct { int mode, pad; uint64_t addr; } p_render_cond;
static struct { int rc_skip, rc_unw; struct { int on; } rcg; } S; static nvn_rcs g_rcs, was; static uint64_t mem[8], reported[2];
static void *rcm_find(uint64_t a) { return a == reported[0] || a == reported[1] ? &S : NULL; }
static int rc_known(uint64_t a, uint64_t *v) { *v = *(uint64_t *)(uintptr_t)a; return 1; }
static int rcg_on(void) { return 0; } static void rcg_cond(const p_render_cond *rc) { (void)rc; } static void vka_draw_run_break(void) {} static void vka_draw_cond(void) {}
#define vka_rtlog_skip(...) ((void)0)
#define rcg_settle() ((void)0)
static int draw_skip(void) { return S.rc_skip && !S.rcg.on; }
@OUT@
enum { OP_RENDER_COND = 1, OP_DRAW, OP_CLEAR_COLOR };
#define g_cb 1
#define clear_color(a) (cleared++)
static void op(int o, const void *a) { switch (o) {
@COND@
@DRAW@
@CLEAR@
} }
static void cond(int mode, uint64_t *at) { p_render_cond c = {mode, 0, (uint64_t)(uintptr_t)at}; op(OP_RENDER_COND, &c); }
int main(void) {
    char b[400];
    cond(1, mem); op(OP_DRAW, 0); op(OP_DRAW, 0);            // 0 / 0, nobody wrote them: "draw if not equal" says no (Portal 2)
    mem[4] = 1; cond(1, mem + 4); op(OP_DRAW, 0);            // not equal: drawn
    reported[0] = (uint64_t)(uintptr_t)mem; cond(1, mem); op(OP_DRAW, 0);   // the same pair once a report wrote one side: a known answer
    cond(3, mem); op(OP_DRAW, 0); cond(2, mem); op(OP_DRAW, 0);             // SetRenderEnable(false), then true: left out on the game's own word
    printf("%d %s\n", nvn_rcs_text(b, sizeof b, &g_rcs, &was, 2), b);
    cond(1, mem + 4); op(OP_DRAW, 0); printf("%d <%s>\n", nvn_rcs_text(b, sizeof b, &g_rcs, &was, 300), b);   // nothing left out since: no line
    cond(0, mem + 4); op(OP_DRAW, 0); printf("%d\n", nvn_rcs_text(b, sizeof b, &g_rcs, &was, 300));
    // The rule: off it changes nothing, on it draws what nobody's report answered, and only that; a clear keeps the condition's answer
    for (g_on = 0; g_on < 2; g_on++) {
        int n[5]; reported[0] = 0;
        drawn = cleared = 0; cond(1, mem); op(OP_DRAW, 0); op(OP_CLEAR_COLOR, 0); n[0] = drawn; n[1] = cleared;
        reported[0] = (uint64_t)(uintptr_t)(mem + 2); drawn = 0; cond(1, mem); op(OP_DRAW, 0); n[2] = drawn;   // a report wrote the second side
        drawn = 0; cond(3, mem); op(OP_DRAW, 0); n[3] = drawn;                                               // after an unwritten pair: the game's own "no"
        drawn = 0; cond(1, mem + 4); op(OP_DRAW, 0); n[4] = drawn;
        printf("%d %d %d %d %d %d %s\n", n[0], n[1], n[2], n[3], n[4], nvn_rcs_text(b, sizeof b, &g_rcs, &was, 1), b);
    }
    return 0;
}
'''


class RenderCondLine(unittest.TestCase):
    def test_line(self):
        for e in ENGINES:
            with self.subTest(engine=e), tempfile.TemporaryDirectory() as d:
                s = (ROOT / e / 'vka_exec.c').read_text(encoding='utf-8')
                cond = s[s.index('        case OP_RENDER_COND: { const p_render_cond *rc = a;\n            if (S.rcg.on)'):]; cond = cond[:cond.index('break; }') + 8]
                line = s[s.rindex('        case OP_DRAW: '):]; line = line[:line.index('g_oq_lost++; break;')]
                head = line[line.index('if ('):line.index('\n')].split('   //')[0]; go = re.search(r'\n +(if \(!rc_out\([^\n]*?\)\) && g_cb\))', line) or re.search(r'\n +(if \(!rc_out\(.*?\) && g_cb\))', line)
                out_fn = re.search(r'static int rc_out\(int skip\)[^\n]*', s).group(0); clear = re.search(r'        case OP_CLEAR_COLOR: if \(!S\.rc_skip && g_cb\) clear_color\(a\); break;', s).group(0)
                c = Path(d) / 't.c'; x = Path(d) / 't.exe'
                c.write_text(MAIN.replace('@COND@', cond).replace('@DRAW@', 'case OP_DRAW: ' + head.replace('rcg_settle();', '') + ' ' + go.group(1) + ' drawn++; break;').replace('@OUT@', out_fn).replace('@CLEAR@', clear), encoding='utf-8')
                hostcc.run(['cc', '-std=gnu11', '-Wno-unused', '-I', str(ROOT / 'dm/gfx/nvn'), str(c), '-o', str(x)], check=True)
                out = subprocess.run([str(x)], check=True, capture_output=True, text=True).stdout.splitlines()
                off = 'read from memory ({} in this run; DM_VK_RC_UNWRITTEN=1 draws those, DM_RENDER_COND=0 everything)'
                self.assertEqual(out[0], '1 render conditions per frame: 1.50 asked, 1.00 said no: 2.00 draws left out, 1.00 of them on counters no report wrote, ' + off.format(2))
                self.assertEqual(out[1:3], ['0 <>', '1'])
                self.assertEqual(out[3], '0 0 0 0 1 1 render conditions per frame: 3.00 asked, 2.00 said no: 3.00 draws left out, 1.00 of them on counters no report wrote, ' + off.format(4))
                self.assertEqual(out[4], '1 0 0 0 1 1 render conditions per frame: 3.00 asked, 2.00 said no: 2.00 draws left out; 1.00 more drawn all the same, on counters no report wrote (DM_VK_RC_UNWRITTEN=1; 1 in this run)')
                self.assertEqual(s.count('nvn_rcs_draw(&g_rcs, S.rc_unw, !rc_out(1));'), 3)   # OP_DRAW, OP_DRAW_IDX, OP_DRAW_TEX
                self.assertEqual(s.count('nvn_rcs_text(pb, sizeof pb, &g_rcs, &g_rcs_was, n)'), 1)

    def test_shorter_texture(self):
        """The note is for a texture that is not shared, over the GPU's own content, and changes nothing"""
        for e in ENGINES:
            s = (ROOT / e / 'vka_tex.c').read_text(encoding='utf-8'); f = s[s.index('static vka_img *level_child('):]; f = f[:f.index('\n}\n')]
            note = f[f.index('if (!prefix) {'):]
            for w in ('p->levels <= cn', '!p->gpu_owned', 'nvn_tex_level_of(&p->d, &t->d, 0, &kk)', 'DM_VK_MIP_PREFIX=1 shares it'): self.assertIn(w, note, (e, w))
            self.assertNotIn('return', note.rsplit('}', 1)[0]); self.assertIn('return NULL;', f[f.index('if (!prefix) {'):])


if __name__ == '__main__': unittest.main()
