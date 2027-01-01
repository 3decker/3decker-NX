"""exit() from inside the driver's compiler (Turnip does that over some compute shaders) is noted like a crash, so the preparation leaves the shader out; any other exit stays a clean one."""
import subprocess
import tempfile
import unittest
from pathlib import Path
import hostcc  # the POSIX calls a Windows C library lacks

from test_vk_compute_layout import VK, function

SOURCE = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/types.h>
#define VRED(...) ((void)0)
#define NBUILD 4
static _Thread_local char self;
#define gettid() ((pid_t)(uintptr_t)&self)
static struct { _Atomic pid_t tid; _Atomic uint64_t vs, fs; } g_build[NBUILD];
static pthread_mutex_t g_unf_mu = PTHREAD_MUTEX_INITIALIZER;
static int g_spec_exiting; static struct { int n; } g_busy = {1}; static const char *g_busy_path;
static const char *crashed;
static void build_crashed(void) { FILE *f = fopen(crashed, "w"); if (f) fclose(f); }
EXITED
static void *compile(void *arg) { if (arg) atomic_store(&g_build[2].tid, gettid()); exit(1); }
int main(int argc, char **argv) {
    g_busy_path = argv[1]; crashed = argv[2];
    atexit(vka_pso_clean_exit);
    if (argv[3][0] == 'm') { atomic_store(&g_build[1].tid, (pid_t)1); exit(1); }   // the app's own exit while another thread compiles
    pthread_t t; pthread_create(&t, NULL, compile, argv); pthread_join(t, NULL);
    return 0;
}
'''


class ExitInCompile(unittest.TestCase):
    def test_exit(self):
        code = (VK / 'vka_pso.c').read_text(encoding='utf-8')
        start = code.index('static int build_exited(void) {') if 'static int build_exited(void) {' in code else code.index('\nvoid vka_pso_clean_exit(void) {')
        parts = code[start:code.index('\n}', code.index('\nvoid vka_pso_clean_exit(void) {', start - 1)) + 2]
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 't.c').write_text(SOURCE.replace('EXITED', parts), encoding='utf-8')
            subprocess.run(['cc', '-std=gnu11', str(d / 't.c'), '-o', str(d / 't.exe'), '-lpthread'], check=True)
            for how, noted in (('compile', True), ('main', False)):
                busy, crashed = d / (how + '.busy'), d / (how + '.crashed')
                busy.write_text('x')
                self.assertEqual(subprocess.run([str(d / 't.exe'), str(busy), str(crashed), how]).returncode, 1)
                self.assertEqual((busy.exists(), crashed.exists()), (noted, noted), how)


if __name__ == '__main__':
    unittest.main()
