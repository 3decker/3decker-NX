"""A staging block that one request fills does not hide the room left in the open one (vka_dev.c scratch_span, both timelines), and index data still gets a block of its own.
After asterwake 97c2fa70 (Link-248), GPL-3.0. Runs the two functions as written over a stand-in for the block pool."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

DEV = Path(__file__).resolve().parents[2] / 'gfx/vk_android/vka_dev.c'
PRELUDE = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
typedef uint64_t VkDeviceSize; typedef int VkBuffer, VkDeviceMemory;
typedef struct { VkBuffer buf; uint8_t *ptr; VkDeviceSize off; } vka_span;
#define MB (1ull << 20)
#define VKA_ENV(k, d) (d)
#define VLOGQ(...) ((void)0)
#define keep_ms() 2000
#define vka_hung() 0
#define vka_done() 7
#define up_done() 7
#define sblk_cap() 0
#define sblk_trim(...) 0
#define ready_take() NULL
#define sblk_new(...) NULL
#define sblk_again(...) NULL
#define now_ns() 0ull
#define vkhw_block_bytes(saver, small, n) ((n) > 16*MB ? (n) : 16*MB)
'''
MAIN = r'''
static void full_blocks(int upload, int indices) {
    uint8_t data[64], byte; vka_span s;
    sblk tail = {.size = 4*MB, .buf = 1, .ptr = data, .up = upload, .indices = indices};
    sblk spare = {.size = 16*MB, .buf = 4, .ptr = &byte, .indices = 1, .fence = 7};
    sblk whole = {.size = 16*MB, .buf = 3, .ptr = &byte, .next = &spare, .fence = 7};
    sblk large = {.size = 32*MB, .buf = 2, .ptr = &byte, .next = &whole, .fence = 7};
    g_open[upload] = &tail; g_busy = &large; vka_scr_up = upload;
    assert(vka_scratch(3, 1, &s) && s.buf == 1 && !s.off);
    assert(vka_scratch(32*MB, 16, &s) && s.buf == 2 && !s.off);
    assert(vka_scratch(16*MB, 16, &s) && s.buf == 3 && !s.off);
    assert(upload ? vka_scratch(12, 16, &s) : vka_scratch_indices(12, 16, &s));
    if (upload || indices) assert(s.buf == 1 && s.off == 16 && s.ptr == data + 16 && tail.used == 28 && g_busy == &spare);
    else assert(s.buf == 4 && !s.off && !g_busy);   // the open block cannot serve indices
    assert(g_ubytes == (upload ? 48*MB + 15 : 0));
    retire(upload, 9);
    assert(!g_open[upload] && !g_ubytes && tail.fence == 9 && whole.fence == 9 && large.fence == 9 && large.up == upload && whole.up == upload);
    g_busy = NULL; vka_scr_up = 0;
}
int main(void) {
    for (int i = 0; i < 4; i++) full_blocks(i & 1, i >> 1);
    sblk one = {.size = 16*MB, .buf = 5, .fence = 7}; vka_span s; g_busy = &one;   // nothing open: a filled block is the open one
    assert(vka_scratch(16*MB, 16, &s) && g_open[0] == &one && !one.next);
    puts("ok"); return 0;
}
'''


class StagingTail(unittest.TestCase):
    def test_a_filled_block_leaves_the_open_one_first(self):
        cc = shutil.which('cc') or shutil.which('gcc')
        if not cc: raise unittest.SkipTest('needs a C compiler')
        s = DEV.read_text(encoding='utf-8')
        def part(a, b): i = s.index(a); return s[i:s.index(b, i)]
        code = PRELUDE + part('typedef struct sblk {', 'static VkSemaphore g_utl;') + 'static VkDeviceSize g_ubytes; static _Atomic uint64_t g_scr_made, g_scr_made_ns, g_scr_quiet; static VkDeviceSize g_ready_bytes; static int g_rstate;\n'
        code += part('static int sblk_idle(', '\n') + '\n' + part('static inline __attribute__((always_inline)) int scratch_span(', 'void vka_scratch_retire(') + MAIN
        with tempfile.TemporaryDirectory() as tmp:
            c, x = Path(tmp) / 't.c', Path(tmp) / 't'
            c.write_text(code, encoding='utf-8', newline='')
            b = subprocess.run([cc, '-std=gnu11', '-O1', '-g', '-w', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', str(c), '-o', str(x), '-lpthread'], capture_output=True, text=True)
            self.assertEqual(b.returncode, 0, b.stderr[:6000])
            r = subprocess.run([str(x)], capture_output=True, text=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[:3000])


if __name__ == '__main__':
    unittest.main()
