"""DM_NVN_NATIVE_WAIT (nvn_natwait.h): a game's thread that waits for the GPU gives its core up for the wait, and takes it back. Off by default, where nothing is called. nvnSyncWait and
nvnQueueFinish run as written over stand-ins. Skipped without a C compiler."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

NVN = Path(__file__).resolve().parents[2] / 'gfx/nvn'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
MAIN = r"""
#include <stdatomic.h>
#include <stdio.h>
#include "nvn_natwait.h"
typedef int NVNsyncWaitResult; typedef struct NVNsync NVNsync; typedef struct NVNqueue NVNqueue; typedef struct { int fenced; uint64_t fence; } sync_t;
enum { NVN_SYNC_WAIT_RESULT_ALREADY_SIGNALED, NVN_SYNC_WAIT_RESULT_CONDITION_SATISFIED, NVN_SYNC_WAIT_RESULT_TIMEOUT_EXPIRED, NVN_SYNC_WAIT_RESULT_FAILED };
#define NVN(name, ret, ...) static ret h_##name(__VA_ARGS__)
static _Atomic uint64_t nvn_sync_wait_n[8], g_sync_ns, g_syncw_ns, g_syncw_rec_ns;
static int waiting, calls, inside, done;
void dm_thread_native_wait(int entering) { waiting += entering ? 1 : -1; calls++; }
static int sync_low(const char *n, const void *s, int k, uint64_t r) { return 0; }
static int nvn_sync_unsubmitted(const sync_t *o) { return 0; }
static int sync_poll_unfenced(const void *s) { return 2; }
static uint64_t now_ns(void) { return 1; }
static uint64_t vka_fence_queued_at(uint64_t f) { return 0; }
static int mtl_wait(uint64_t f, uint64_t t) { if (t) inside = waiting; return t && done; }
static int mtl_wait_acq(uint64_t f, uint64_t t) { return mtl_wait(f, t); }
static int nvn_gl_sync_wait(uint64_t f, uint64_t t) { return mtl_wait(f, t); }
static void mtl_finish(void) { inside = waiting; }
static int sync_wait_limit(int (*w)(uint64_t, uint64_t), uint64_t f, uint64_t t) { return w(f, t); }
@CUT@
static void say(int r) { printf("%d:%d:%d:%d ", r, inside, waiting, calls); inside = calls = 0; }
int main(void) {
    sync_t s = {1, 5}, gl = {3, 5};
    say(h_nvnSyncWait((NVNsync *)&s, 0));                                  // a question
    say(h_nvnSyncWait((NVNsync *)&s, 1000)); done = 1; say(h_nvnSyncWait((NVNsync *)&s, 1000)); say(h_nvnSyncWait((NVNsync *)&gl, 1000));
    h_nvnQueueFinish(0); say(9); return 0;
}
"""


@unittest.skipUnless(CC, 'no C compiler')
class NativeWait(unittest.TestCase):
    def test_sync_wait_and_finish(self):
        s = (NVN / 'hle_nvn.c').read_text(encoding='utf-8')
        a = s.index('NVN(nvnSyncWait, '); b = s.index('NVN(nvnQueueFinish, ')
        cut = s[a:s.index('\n}\n', a) + 3] + s[b:s.index('}\n', b) + 2]
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 't.c', Path(t) / 't.exe'; c.write_text(MAIN.replace('@CUT@', cut), encoding='utf-8')
            subprocess.run([CC, '-std=gnu11', '-w', '-I', str(NVN), '-o', str(exe), str(c)], check=True)
            for value, want in (('1', '2:0:0:0 2:1:0:2 1:1:0:2 1:1:0:2 9:1:0:2 '), ('0', '2:0:0:0 2:0:0:0 1:0:0:0 1:0:0:0 9:0:0:0 '), (None, '2:0:0:0 2:0:0:0 1:0:0:0 1:0:0:0 9:0:0:0 ')):
                env = {k: v for k, v in os.environ.items() if k != 'DM_NVN_NATIVE_WAIT'}
                if value: env['DM_NVN_NATIVE_WAIT'] = value
                with self.subTest(value): self.assertEqual(subprocess.run([str(exe)], env=env, capture_output=True, text=True, check=True).stdout, want)


if __name__ == '__main__':
    unittest.main()
