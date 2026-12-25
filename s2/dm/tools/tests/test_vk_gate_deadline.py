"""3DECKER-NX: Switch 2's present waits for the gates to its deadline and no longer. The production loop (vka_present.c) and vka_gate_drain_until (vka_dev.c) run
with a clock that jumps while the queue lock is let go: past the deadline the time left, subtracted, was an endless wait (Switch 1's test_vk_present_deadline.py)."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'


@unittest.skipUnless(shutil.which('cc'), 'C compiler required')
class GateDeadline(unittest.TestCase):
    def test_gate_budget_includes_queue_unlock(self):
        present = (VK / 'vka_present.c').read_text(encoding='utf-8')
        dev = (VK / 'vka_dev.c').read_text(encoding='utf-8')
        loop = present.index('\n', present.index('uint64_t gw_ns ='))
        drain = dev.index('int vka_gate_drain')
        code = r'''
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <stdint.h>
#include <time.h>
static int g_gate_up = 1, g_gate_in = 1, g_gate_out, g_gmu, waits;
static struct { int qmu; } V;
static uint64_t now, delay;
static uint64_t now_ns(void) { return now; }
static int vka_hung(void) { return 0; }
static int vka_gate_pending(void) { return g_gate_in - g_gate_out; }
static void pthread_mutex_lock(int *mu) { (void)mu; }
static void pthread_mutex_unlock(int *mu) { if (mu == &V.qmu) now += delay; }
#define pthread_cond_timedwait(cv, mu, dl) do { waits++; g_gate_out++; } while (0)
''' + dev[drain:dev.index('\n}', drain) + 2] + r'''
static int exercise(uint64_t unlock_delay) {
    uint64_t gw_ns = 30000000, gw_t0 = now_ns();
    int gw_had = 0, gw_left = 0;
    delay = unlock_delay; waits = g_gate_out = 0;
''' + present[loop:present.index('\n    }', loop) + 6] + r'''
    assert(gw_had);
    return waits;
}
int main(void) {
    assert(exercise(1) == 1);
    assert(exercise(30000000) == 0);
    assert(exercise(30000001) == 0);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            src, exe = Path(td) / 'gate.c', Path(td) / 'gate'
            src.write_text(code, encoding='utf-8', newline='')
            c = subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-pthread', str(src), '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
