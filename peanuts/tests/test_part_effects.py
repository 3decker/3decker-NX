"""DM_VK_PART_EFFECTS (vka_exec.c "Part effects", vka_parteff.h): what the replay has to keep around the parts' early effects. The selection and the threads are t_android_parteff's."""
import re
import unittest
from pathlib import Path

VKA = Path(__file__).resolve().parents[2] / 'dm' / 'gfx' / 'vk_android'
EXEC = (VKA / 'vka_exec.c').read_text(encoding='utf-8')
TEX = (VKA / 'vka_tex.c').read_text(encoding='utf-8')


def body(src, head):
    i = src.index(head)
    return src[i:src.index('\n}\n', i)]


class PartEffects(unittest.TestCase):
    def test_off_by_default(self):
        self.assertEqual(re.findall(r'VKA_ENV\("DM_VK_PART_EFFECTS", (\w+)\)', EXEC), ['0'])
        self.assertIn('if (pe_mode()) eo = pe_part(', body(EXEC, 'static void chunk(void)'))

    def test_the_part_makes_its_writes_visible_before_it_is_submitted(self):
        b = body(EXEC, 'static void chunk(void)')
        order = [b.index(s) for s in ('eo = pe_part(', 'vka_gbar_settle(g_cb)', 'vka_ub_flush()', 'VK_ACCESS_HOST_READ_BIT', 'vka_tex_gw_part_seq(es)', 'vka_enc_call(part_submit')]
        self.assertEqual(order, sorted(order))

    def test_every_part_with_effects_reaches_its_thread(self):
        """A part the queue refused has no fence to wait for, but its effects still run, and the submission's end waits for them."""
        b = body(EXEC, 'static void part_submit(')
        self.assertIn('if (pa.ops) { if (r) pe_fence_put(pa.fence); vka_parteff_push(', b)

    def test_no_event_passes_a_copy_that_waits_for_the_end(self):
        self.assertRegex(body(EXEC, 'static int pe_find('), r'vka_tex_wb_pending\(\)\) return k;\n.*VKA_PE_EV_NONE')

    def test_the_parts_thread_is_no_cpu_wait(self):
        """vka_wait_done tells the worker that a CPU thread is blocked: gates open and parked queues go on, in another order than the game's."""
        b = body(EXEC, 'static void *pe_main(')
        self.assertNotIn('vka_wait_done(', b)
        self.assertLess(b.index('vka_parteff_behind('), b.index('post_run('))

    def test_the_last_signal_is_kept_after_the_carried_effects(self):
        b = body(EXEC, 'static uint64_t sub_commit(uint64_t reserved, int has_sig, uint64_t signal) {')
        self.assertLess(b.index('carry_take('), b.index('g_sig_last = signal'))
        self.assertIn('|| g_ncarry ||', body(EXEC, 'static int pe_find('))

    def test_readers_of_the_pending_writes_ask_for_landed_parts(self):
        for f in ('static int gw_src_overwritten(', 'static uint8_t *gw_content(', 'int vka_tex_gw_overlay('):
            b = body(TEX, f)
            self.assertIn('gw_landed(', b, f)
            self.assertNotRegex(b, r'->fence\s*(<=|>)\s*done', f)
        self.assertEqual(TEX.count('w.seq = g_gwseq++;'), TEX.count('w.seq = g_gwseq++; w.part = 0;'), 'a write made again is in no finished part')
        self.assertIn('vka_tex_gw_sub_begin(vka_parts_done())', body(EXEC, 'void vka_rp_sub_begin(uint64_t reserved)'))


if __name__ == '__main__':
    unittest.main()
