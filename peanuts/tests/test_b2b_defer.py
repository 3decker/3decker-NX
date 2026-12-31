"""DM_VK_B2B_DEFER and DM_VK_UB_VB_SHADOW (vka_draw.c vka_rp_b2b_defer, draw_shadow): what the replay has to keep around them. The tables and the order are t_android_b2bdefer's."""
import re
import unittest
from pathlib import Path

VKA = Path(__file__).resolve().parents[2] / 'dm' / 'gfx' / 'vk_android'
DRAW, EXEC, TEX, TF = ((VKA / f).read_text(encoding='utf-8') for f in ('vka_draw.c', 'vka_exec.c', 'vka_tex.c', 'vka_tf.c'))


def body(src, head):
    i = src.index(head)
    return src[i:src.index('\n}\n', i)]


class B2BDefer(unittest.TestCase):
    def test_off_by_default(self):
        self.assertEqual(re.findall(r'VKA_ENV\("DM_VK_(?:B2B_DEFER|UB_VB_SHADOW)", (\w+)\)', DRAW + EXEC), ['0', '0'])

    def test_a_copy_not_kept_goes_the_old_way(self):
        i = EXEC.index('case OP_COPY_B2B: vka_state_op(&S.d, h.op, a);')
        self.assertIn('if (!b2b_kept) vka_rp_end();', EXEC[i:i + 600])
        self.assertIn('case OP_COPY_B2B: mdx_write(); if (g_cb && !b2b_kept) {', EXEC)

    def test_the_source_is_read_only_when_no_write_to_it_is_pending(self):
        b = body(DRAW, 'int vka_rp_b2b_defer(')
        order = [b.index(s) for s in ('gw_quiet(src, n)', 'vka_tex_gw_unknown_over(dst, n)', 'cpu_read(src', 'vka_rp_ub_defer(dst')]
        self.assertEqual(order, sorted(order))
        self.assertIn('!vka_tex_gw_since(addr, n, 0) && !vka_tex_gw_unknown_over(addr, n)', DRAW)

    def test_every_write_the_pending_list_does_not_hold_is_noted(self):
        b = body(TEX, 'int vka_tex_gml_take(')
        self.assertLess(b.index('vka_tex_gw_unknown(0, UINT64_MAX)'), b.index('return'))   # a draw with no log free stores too
        self.assertEqual(body(TEX, 'void vka_tex_writeback(').count('vka_tex_gw_unknown('), 2)   # the block-linear and the linear kind
        for f in ('void vka_tf_end(', 'void vka_tf_state('):
            self.assertIn('vka_tex_gw_unknown(', body(TF, f), f)
        self.assertIn('vka_tex_gw_unknown(ad, 16)', EXEC)

    def test_a_shadow_is_for_one_draw(self):
        self.assertLess(DRAW.index('DSH.vb = 0; DSH.ib = 0;   // 3DECKER-NX'), DRAW.index('if (R.on && UB.q.n && ub_hazard('))
        b = body(DRAW, 'static void vin_bind_kept(')
        self.assertIn('if (!DSH.vb && ', b)
        self.assertIn('VBC.valid = !g_vb_copied && !DSH.vb;', b)
        self.assertIn('int icand = g_inst_on && !DSH.vb && !DSH.ib && ', DRAW)
        self.assertNotIn('draw_shadow(', body(DRAW, 'static void vin_bind(const'))


if __name__ == '__main__':
    unittest.main()
