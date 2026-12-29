"""Which frame a submission's GPU time is booked to (vka_exec.c open_cb): the frame the game submitted it in, not the one the game is at when the replay worker, a frame behind,
opens its command buffer. Two submissions recorded during one game frame both counted there and the frame before read none, so the frame step, the GPU clock floor and the
[longframe] lines saw doubled frames. The line itself is compiled from each Switch 1 engine; the Switch 2 engine's is checked as text.
3DECKER-NX: Peanuts Native #3016 (ZahakJ, GPL-3.0)"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc

ROOT = Path(__file__).resolve().parents[3]
HARNESS = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
static uint64_t g_frame, g_job_frame; static int g_job_frame_set, sw = 1;
#define VKA_ENV(k, d) sw
static uint64_t booked(void) { @LINE@ return gf; }
int main(void) {
    int n[4] = {0}; g_frame = 1; n[booked()]++;            // no worker yet: the frame the game is at
    g_job_frame_set = 1;
    g_frame = 3; g_job_frame = 2; n[booked()]++; g_job_frame = 3; n[booked()]++;   // the worker opens frame 2's submission late, during frame 3
    assert(n[1] == 1 && n[2] == 1 && n[3] == 1);
    sw = 0; g_job_frame = 2; assert(booked() == 3);        // the kill switch: as before
    puts("ok"); return 0;
}
'''


class GpuTimeFrame(unittest.TestCase):
    def test_switch_1(self):
        for vk in ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali'):
            src = (ROOT / vk / 'vka_exec.c').read_text(encoding='utf-8')
            line = re.search(r'uint64_t gf = [^;]+;(?=\s*g_slot_frame\[k\] = gf;)', src)
            with self.subTest(engine=vk), tempfile.TemporaryDirectory() as d:
                self.assertIsNotNone(line, 'the frame a slot is booked to')
                self.assertIn('gpu_tag_begin(gf);', src)
                c, exe = Path(d) / 't.c', Path(d) / 't.exe'
                c.write_text(HARNESS.replace('@LINE@', line.group(0)), encoding='utf-8')
                r = hostcc.run(['cc', '-o', str(exe), str(c)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = subprocess.run([str(exe)], capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)

    def test_switch_2(self):
        src = (ROOT / 's2/dm/gfx/vk_android/vka_exec.c').read_text(encoding='utf-8')
        self.assertIn('uint64_t vka_rp_frame(void) { return g_job_frame_set ? g_job_frame : g_frame; }', src)
        self.assertRegex(src, r'(?s)uint64_t f = vka_rp_frame\(\);(?:(?!\n}\n).)*?g_slot_frame\[k\] = f;[^\n]*gpu_tag_begin\(f\);')



if __name__ == '__main__':
    unittest.main()
