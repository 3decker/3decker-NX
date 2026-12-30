"""Two threads that ask for the performance hint session at the same moment (the present and the completion thread do, at every start) both join it."""
import subprocess
import tempfile
import unittest
import hostcc  # the POSIX calls a Windows C library lacks
from pathlib import Path

PERF = Path(__file__).resolve().parents[2] / 'gfx/vk_android/vka_perf.c'

SOURCE = r'''
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define VLOG(...)
#define VLOGQ(...)
#define VRED(...)
#define VKA_ENV(name, value) (value)
#define PRIO_PROCESS 0
#define RTLD_NOW 0
#define dlopen fake_dlopen
#define dlsym fake_dlsym
#define gettid fake_gettid
#define setpriority(a, b, c) ((void)(c))
static _Atomic int looking, answered, ids, made;
static __thread int id;
static int fake_gettid(void) { if (!id) id = atomic_fetch_add(&ids, 1) + 1; return id; }
static void *fake_dlopen(const char *name, int flags) {   // the first thread is still here while the second one asks
    assert(atomic_fetch_add(&looking, 1) == 0);   // looked up once
    for (int i = 0; i < 300 && !answered; i++) usleep(1000);
    return &looking;
}
static int session, manager;
static void *get(void) { return &manager; }
static void *create(void *m, const int32_t *t, size_t n, int64_t target) { made = (int)n; return &session; }
static int number(void *s, int64_t v) { return 0; }
static int threads(void *s, const int32_t *t, size_t n) { made = (int)n; return 0; }
static void *fake_dlsym(void *h, const char *name) {
    return !strcmp(name, "APerformanceHint_getManager") ? (void *)get : !strcmp(name, "APerformanceHint_createSession") ? (void *)create
         : !strcmp(name, "APerformanceHint_setThreads") ? (void *)threads
         : !strcmp(name, "APerformanceHint_updateTargetWorkDuration") || !strcmp(name, "APerformanceHint_reportActualWorkDuration") ? (void *)number : NULL;
}
PERF
static void *first(void *arg) { vka_perf_thread(0); return NULL; }
static void *second(void *arg) { while (!looking) usleep(100); vka_perf_thread(0); answered = 1; return NULL; }
int main(void) {
    pthread_t a, b;
    assert(!pthread_create(&a, NULL, first, NULL) && !pthread_create(&b, NULL, second, NULL));
    pthread_join(a, NULL); pthread_join(b, NULL);
    printf("%d of 2 threads in the session\n", made);
    return made != 2;
}
'''


class PerfSession(unittest.TestCase):
    def test_both_threads_join(self):
        code = PERF.read_text(encoding='utf-8')
        begin = code.index('typedef struct APerformanceHintManager')
        end = code.index('\n}', code.index('void vka_perf_thread(int nice) {')) + 2
        with tempfile.TemporaryDirectory() as temp:
            path, exe = Path(temp, 'perf.c'), Path(temp, 'perf')
            path.write_text(SOURCE.replace('PERF', code[begin:end], 1), encoding='utf-8', newline='')
            hostcc.run(['clang', '-std=gnu11', '-w', '-o', str(exe), str(path), '-pthread'], check=True)
            ran = subprocess.run([exe], capture_output=True, encoding='utf-8', timeout=60)
            self.assertEqual((ran.returncode, ran.stdout), (0, '2 of 2 threads in the session\n'), ran.stderr)


if __name__ == '__main__':
    unittest.main()
