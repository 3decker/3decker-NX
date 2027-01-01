"""Waits of the two hosts that ended early or never, their own code cut out of the sources and built for this computer:
- AudioOut: buffers that ended in one stall wake a game that takes one per wake as often as there are buffers, and an OutputStream started with room says so at once;
- Poll with a timeout over 100 ms waits it out, and still sees a write that comes late;
- a thread closed before it was started ends and is freed."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HEAD = '''#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#define LOG(...) ((void)0)
#define LOGQ(...) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
#define RES_OK 0u
#define RES_FAIL 0x2A2u
typedef uint32_t Result;
static int fails;
#define CHECK(c, msg) do { if (!(c)) { fails++; fprintf(stderr, "FAIL: %s\\n", msg); } } while (0)
'''


def between(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i + len(a))]


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class HostWaits(unittest.TestCase):
    def built(self, text):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            c, x = Path(t) / 'w.c', Path(t) / 'w.exe'
            c.write_text(HEAD + text, encoding='utf-8', newline='')
            r = subprocess.run(['cc', '-std=gnu11', '-w', '-O1', '-o', str(x), str(c), '-lpthread'], capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r.returncode, 0, r.stderr[-4000:])
            r = subprocess.run([str(x)], capture_output=True, text=True, timeout=60); self.assertEqual(r.returncode, 0, r.stderr)

    def test_audio_events(self):
        for host in ('dm', 's2/dm'):
            with self.subTest(host):
                s = (REPO / host / 'host/hle_audio.c').read_text(encoding='utf-8')
                pop = 'static gbuf *au_pop_released(' if 'au_pop_released(' in s else 'HLE_FORCE("_ZN2nn5audio25GetReleasedAudioOutBufferEPNS0_8AudioOutE"'
                a = s.index(pop); pop = s[a:s.index('\n// ', s.index('h_au_Released, void *g) {', a))]
                start = s.index('// 3DECKER-NX: a stream started with room') if 'os_start_one(' in s else s.index('static Result os_started(') if 'os_started(' in s else s.index('HLE_FORCE_BIG("_ZN2nn5audio17StartOutputStreamEPN')
                always = 'static Result os_started(' in s   # the Switch 2 host (Asterwake 2.0): every start signals, room or not
                self.built('''enum { QMAX = 32, RELMAX = 64 };
typedef struct { void *ptr; uint64_t cap, size; } gbuf;
typedef struct { pthread_mutex_t m; void *event; gbuf *rel[RELMAX]; _Atomic uint32_t rel_head, rel_tail; } aout;
static aout A = {.m = PTHREAD_MUTEX_INITIALIZER, .event = &A}; static int sig;
static aout *ao(const void *g) { return &A; }
static int hle_signal_bound_system_event(void *e) { sig++; return 1; }
static Result au_start_at(void *g, void *lr) { return 0; }
static void *dm_bigstack_caller(void *p) { return p; }
enum { OS_NONE = 0, OS_STOPPED = 1, OS_STARTED = 2 };
typedef struct { uint8_t key[64]; pthread_mutex_t m; int ch, fmt, cap, queued, nblk, state; uint64_t starts; } ostream;
typedef struct { gbuf b; int frames; int16_t pcm[]; } oblock;
static ostream O = {.m = PTHREAD_MUTEX_INITIALIZER, .cap = 480, .state = OS_STOPPED};
static ostream *os_of(const void *g) { return &O; }
static void os_log_stats(ostream *o, const char *why) {}
static void notify_release(aout *a) { hle_signal_bound_system_event(a->event); }   // (the Switch 2 host's: its notify thread does)
#define ALWAYS ''' + str(int(always)) + '''
''' + pop + '\n' + between(s, 'static void os_reclaim(', '\n}\n') + '\n}\n' + s[start:s.index('HLE_FORCE_BIG("_ZN2nn5audio16StopOutputStreamE', start)] + '''
int main(void) {
    gbuf b[3]; for (int i = 0; i < 3; i++) A.rel[i] = &b[i];
    A.rel_tail = 3; int woken = 1, got = 0;   // one wake for the three; the game takes one buffer each time
    while (woken) { woken = 0; sig = 0; got += h_au_Released(&A) != NULL; woken = sig; }
    CHECK(got == 3, "every buffer that ended is taken by a game that takes one per wake");
    sig = 0; CHECK(!h_au_Released(&A) && !sig, "nothing left, no signal");
    CHECK(!h_os_Start(&O) && sig == 1, "a stream started empty signals its event"); if (!ALWAYS) { h_os_Start(&O); CHECK(sig == 1, "once"); }
    O.state = OS_STOPPED; O.queued = O.cap; h_os_Start(&O); CHECK(sig == 1 + ALWAYS, "a full one waits for a block to end"); sig = 1;
    oblock *k = calloc(2, 64); A.rel[3] = malloc(64); A.rel[4] = malloc(64); A.rel_tail = 5; O.nblk = 2; ((oblock *)A.rel[3])->frames = ((oblock *)A.rel[4])->frames = 240;
    pthread_mutex_lock(&O.m); os_reclaim(&O); pthread_mutex_unlock(&O.m); CHECK(!O.queued && !O.nblk && sig == 1, "the host's own reader takes all and signals nothing");
    return fails;
}
''')

    def test_poll_waits_its_whole_timeout(self):
        for host in ('dm', 's2/dm'):
            with self.subTest(host):
                s = (REPO / host / 'host/hle_net.c').read_text(encoding='utf-8')
                poll = between(s, 'int dm_sk_poll(void *fds', '\n}\n') + '\n}\n'
                self.built('''typedef struct { int fd; int16_t events, revents; } sk_pollfd;
typedef struct coop_node coop_node; enum { COOP_FD_BASE = 100000 };
static coop_node *dm_coop_node(void) { return NULL; } static int coop_vnet_is(coop_node *n, int fd) { return 0; } static int coop_mixed_poll(coop_node *n, sk_pollfd *q, uint64_t c, int ms) { return 0; }
static int sk_idle(int ms) { return 0; }
static pthread_mutex_t g_efd_mu = PTHREAD_MUTEX_INITIALIZER; static _Atomic int ready_now;
static int efd_slot(int fd) { return 0; } static int efd_ready(int k, int ev) { return ready_now; }
#define dm_lsk_on() 0   // no sockets of the game to itself here (net_local.h)
#define dm_lsk_poll(p, n, ms) 0
static int efd_wait(int64_t left) {   // as hle_net.c's: at most 100 ms; whether something changed
    int64_t ms = left < 0 || left > 100 ? 100 : left; int was = ready_now;
    pthread_mutex_unlock(&g_efd_mu); for (int64_t i = 0; i < ms && ready_now == was; i += 10) usleep(10000); pthread_mutex_lock(&g_efd_mu); return ready_now != was;
}
static int64_t now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000 + t.tv_nsec / 1000000; }
static void *late(void *p) { usleep(250000); ready_now = 1; return NULL; }
''' + poll + '''
int main(void) {
    sk_pollfd p = {5, 1, 0}; int64_t t = now();
    CHECK(!dm_sk_poll(&p, 1, 350) && now() - t >= 340, "350 ms with nothing ready take 350 ms");
    t = now(); CHECK(!dm_sk_poll(&p, 1, 0) && now() - t < 60, "0 does not wait");
    CHECK(!dm_sk_poll(&p, 1, -1), "-1 is one quiet slice, as before");
    pthread_t th; pthread_create(&th, NULL, late, NULL); CHECK(dm_sk_poll(&p, 1, 3000) == 1, "a write after 250 ms is seen"); pthread_join(th, NULL);
    return fails;
}
''')

    def test_a_bad_handle_names_its_call(self):
        """Resident Evil 5 (#1613, #1670): "invalid handle 0" alone did not say which call of the game asked for it"""
        s = (REPO / 'dm/host/hle_thread.c').read_text(encoding='utf-8')
        get = between(s, 'static void *h_get(uint32_t h, int type) {', '\n}\n') + '\n}\n'
        self.built('''typedef struct { uint32_t handle; int last_svc; uint64_t last_lr; } thr_t; typedef struct { const char *name; void *base; } module_t;
static pthread_key_t g_keythr; static char ln[256]; static module_t sdk = {"sdk", (void *)0x100000};
static module_t *module_of(const void *p) { return (uintptr_t)p >= 0x100000 ? &sdk : NULL; }
static void *h_peek(uint32_t h, int type) { return h == 0x1001 ? &sdk : NULL; }
#undef LOG
#define LOG(...) ((void)snprintf(ln, sizeof ln, __VA_ARGS__))
''' + get + '''
int main(void) {
    pthread_key_create(&g_keythr, NULL); static thr_t t = {0x1005, 0x18, 0x1761e0 + 0x100000};
    CHECK(!h_get(0, 1) && !strcmp(ln, "invalid handle 0 (wanted type 1)"), "a thread of the host's own: as before");
    pthread_setspecific(g_keythr, &t);
    CHECK(!h_get(0, 1) && !strcmp(ln, "invalid handle 0 (wanted type 1): svc 0x18 from sdk+0x1761e0, thread 0x1005"), ln);
    t.last_lr = 0x1234; CHECK(!h_get(0, 1) && !strcmp(ln, "invalid handle 0 (wanted type 1): svc 0x18 from ?+0x1234, thread 0x1005"), ln);
    ln[0] = 0; CHECK(h_get(0x1001, 1) == &sdk && !ln[0], "a good handle prints nothing");
    return fails;
}
''')

    def test_a_thread_closed_before_its_start_ends(self):
        for host in ('dm', 's2/dm'):
            with self.subTest(host):
                s = (REPO / host / 'host/hle_thread.c').read_text(encoding='utf-8')
                if '    while (!t->started && !t->closed)' in s: wait = '    G_lock();\n' + between(s, '    while (!t->started && !t->closed)', '    t->entered = 1; G_unlock();')   # the Switch 2 host, whose lock is svc_park.h's: here its plain one
                else: wait = between(s, '    pthread_mutex_lock(&G); while (!t->started', '    t->entered = 1; pthread_mutex_unlock(&G);' if 'while (!t->started && !t->exited)' in s else '\n')
                close = between(s, '            thr_t *t = g_h[i].obj;\n            h_free(i);\n            t->closed = 1;', '\n        }')
                self.built('''typedef struct { int done; } lstk; typedef struct { pthread_cond_t cv; int cv_park, started, exited, entered, closed, pins; lstk *lstk; void *_Atomic rst; int pause_req; pthread_cond_t pcv; } thr_t;   // rst on: a loaded save state, none here
static void ss_jump(thr_t *t) { (void)t; }
static pthread_mutex_t G = PTHREAD_MUTEX_INITIALIZER; static pthread_key_t g_keythr; static _Atomic int freed, ended;
#define G_lock() pthread_mutex_lock(&G)
#define G_unlock() pthread_mutex_unlock(&G)
#define G_signal(c, park) pthread_cond_signal(c)
#define G_wait(c, park, abs, look) pthread_cond_wait(c, &G)
 enum { O_FREE };
static struct { int type; void *obj; } g_h[2];
static void h_free(unsigned i) { g_h[i].type = O_FREE; g_h[i].obj = NULL; }
static void thr_free(thr_t *t) { freed++; }
static void thr_try_free(thr_t *t) { if (t->closed && t->exited) freed++; }
static void *thread_main(void *p) {
    thr_t *t = p;
''' + wait.replace('return NULL;', '{ ended = 1; return NULL; }') + '''
    pthread_mutex_unlock(&G); return NULL;
}
int main(void) {
    pthread_key_create(&g_keythr, NULL); static thr_t T = {.cv = PTHREAD_COND_INITIALIZER}; pthread_t th; g_h[1].obj = &T; pthread_create(&th, NULL, thread_main, &T); usleep(50000);
    pthread_mutex_lock(&G); { int i = 1;
''' + close + '''
    } pthread_mutex_unlock(&G);
    for (int i = 0; i < 100 && !ended; i++) usleep(10000);
    CHECK(ended && freed == 1, "its pthread ends and frees it, once");
    return fails;
}
''')


if __name__ == '__main__':
    unittest.main()
