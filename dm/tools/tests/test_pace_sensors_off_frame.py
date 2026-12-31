"""The pace line's clock, thermal and battery reads are made off the presenting thread (dm/host/off_frame.h, both Vulkan trees of dm): a slow sysfs file or thermal call
must not hold a frame. From BananaNative e8acfecc (MIT). The hand-over is run with a C compiler (skipped without one)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

C = r'''
#include "off_frame.h"
#include <semaphore.h>
#include <stdio.h>
static sem_t started, go, done; static int seen[8], n;
static void work(const void *p) { seen[n++] = *(const int *)p; sem_post(&started); sem_wait(&go); sem_post(&done); }
int main(void) {
    static int waiting, running; static off_frame O = OFF_FRAME_INIT(work, waiting, running);
    sem_init(&started, 0, 0); sem_init(&go, 0, 0); sem_init(&done, 0, 0);
    int v = 1; if (!off_frame_post(&O, &v)) return 1;
    sem_wait(&started);                       /* the worker is held in the slow read */
    v = 2; off_frame_post(&O, &v); v = 3; off_frame_post(&O, &v); v = 9;   /* the poster does not wait, and keeps its own record */
    sem_post(&go); sem_wait(&done); sem_wait(&started); sem_post(&go); sem_wait(&done);
    printf("%d %d %d\n", n, seen[0], seen[1]);
    return 0;
}
'''


class PaceSensors(unittest.TestCase):
    def test_no_sensor_read_on_the_frame_thread(self):
        for tree in ('vk_android', 'vk_android_mali'):
            s = (ROOT / 'dm/gfx' / tree / 'vka_perf.c').read_text(encoding='utf-8')
            tick = s[s.index('static void pace_tick(double period_s) {\n    static vkpace P;'):]
            tick = tick[:tick.index('\n}\n')]
            for call in ('pace_cpu(', 'pace_gpu(', 'pace_thermal(', 'pace_battery('):
                self.assertNotRegex(tick, r'\b' + re.escape(call), f'{tree}: {call} in pace_tick')
            self.assertIn('pace_publish(&j);', tick, tree)

    @unittest.skipUnless(shutil.which('gcc') or shutil.which('cc'), 'a C compiler required')
    def test_the_poster_does_not_wait_and_the_newest_record_wins(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / 't.c').write_text(C, encoding='utf-8')
            exe = Path(td) / 't.exe'
            r = subprocess.run([shutil.which('gcc') or shutil.which('cc'), '-Wall', '-Werror', '-I', str(ROOT / 'dm/host'), str(Path(td) / 't.c'), '-o', str(exe), '-lpthread'],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.stdout.split(), ['2', '1', '3'], r.stderr)


if __name__ == '__main__':
    unittest.main()
