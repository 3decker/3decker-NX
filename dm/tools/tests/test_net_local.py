"""The sockets a game makes to itself while the network is off (dm/host/net_local.c, profile key net_local_sockets: World War Z), run on this computer with stand-ins for the host."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
HLE = '''#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <time.h>
uint64_t guest_ns(void);
int dm_detclock_enabled(void);
void dm_thread_native_wait(int entering);
static inline int dm_host_mutex_lock(pthread_mutex_t *m) { return pthread_mutex_lock(m); }
'''
MAIN = '''#include "hle.h"
#include "net_local.h"
static __thread int t_err, t_wait;
void dm_sk_seterr(int e) { t_err = e; }
uint64_t guest_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000 + (uint64_t)t.tv_nsec; }
int dm_detclock_enabled(void) { return 0; }
void dm_thread_native_wait(int in) { t_wait += in ? 1 : -1; if (t_wait != !!in) { puts("native waits not paired"); exit(1); } }
void dm_guest_sleep_ns(int64_t ns) { struct timespec t = {ns / 1000000000, ns % 1000000000}; nanosleep(&t, NULL); }
#define CHECK(c) do { if (!(c)) { printf("line %d: %s (error %d)\\n", __LINE__, #c, t_err); exit(1); } } while (0)
#define FAILS(c, e) do { t_err = 0; CHECK((c) == -1); CHECK(t_err == (e)); } while (0)
typedef struct { int32_t fd; int16_t events, revents; } pfd;
static void addr(uint8_t a[16], uint32_t ip, int port) { memset(a, 0, 16); a[0] = 16; a[1] = 2; a[2] = (uint8_t)(port >> 8); a[3] = (uint8_t)port; for (int i = 0; i < 4; i++) a[4 + i] = (uint8_t)(ip >> (24 - 8 * i)); }
enum { ANY = 0, LOOP = 0x7f000001, N = 3000000 };
static int g_listen, g_event;
static void *server(void *u) {   // the embedded server: accepts one client, sends back what it gets, ends with it
    (void)u; uint8_t a[16]; unsigned n = 16; int c = dm_lsk_accept(g_listen, a, &n); CHECK(c >= DM_LSK_FD_BASE); CHECK(n == 16 && a[4] == 127);
    static uint8_t b[70000]; long r;
    while ((r = dm_lsk_read(c, b, sizeof b)) > 0) for (long at = 0; at < r;) { long w = dm_lsk_write(c, b + at, (unsigned long)(r - at)); CHECK(w > 0); at += w; }
    CHECK(!r); CHECK(!dm_lsk_close(c)); return NULL;
}
static void *sender(void *u) { int fd = *(int *)u; static uint8_t b[N]; for (int i = 0; i < N; i++) b[i] = (uint8_t)(i * 7 + (i >> 8));
    for (long at = 0; at < N;) { long w = dm_lsk_sendto(fd, b + at, (unsigned long)(N - at), 0, NULL, 0); CHECK(w > 0); at += w; } CHECK(!dm_lsk_shutdown(fd, 1)); return NULL; }
static void *waker(void *u) { (void)u; dm_guest_sleep_ns(30000000); CHECK(!dm_lsk_eventfd_write(g_event, 5)); return NULL; }
static void *closer(void *u) { dm_guest_sleep_ns(30000000); CHECK(!dm_lsk_close(*(int *)u)); return NULL; }
int main(void) {
    uint8_t a[16], b[16]; unsigned n; pthread_t t, t2;
    // only this machine's own addresses: anything else is a network that is down
    int s = dm_lsk_socket(2, 1, 6); CHECK(s >= DM_LSK_FD_BASE && s < DM_LSK_FD_BASE + 64);
    addr(a, 0x08080808, 443); FAILS(dm_lsk_connect(s, a, 16), 100); FAILS(dm_lsk_bind(s, a, 16), 100);
    addr(a, 0xC0A80101, 80); FAILS(dm_lsk_connect(s, a, 16), 100);
    addr(a, 0xE0000001, 80); FAILS(dm_lsk_bind(s, a, 16), 100);
    addr(a, LOOP, 48800); FAILS(dm_lsk_connect(s, a, 16), 111); CHECK(!dm_lsk_close(s));   // nobody listens
    FAILS(dm_lsk_socket(28, 1, 6), 100); FAILS(dm_lsk_socket(2, 3, 0), 100);   // IPv6, raw
    { int u = dm_lsk_socket(2, 2, 17); addr(a, 0x08080808, 53); FAILS(dm_lsk_sendto(u, "x", 1, 0, a, 16), 100); FAILS(dm_lsk_connect(u, a, 16), 100); CHECK(!dm_lsk_close(u)); }
    // a server on 0.0.0.0, the first port of its range taken
    int taken = dm_lsk_socket(2, 1, 0); addr(a, ANY, 48800); CHECK(!dm_lsk_bind(taken, a, 16));
    g_listen = dm_lsk_socket(2, 1, 0); FAILS(dm_lsk_bind(g_listen, a, 16), 98); addr(a, ANY, 48801); CHECK(!dm_lsk_bind(g_listen, a, 16)); CHECK(!dm_lsk_listen(g_listen, 4));
    { pfd p = {g_listen, 1, 0}; CHECK(dm_lsk_poll(&p, 1, 0) == 0); }
    CHECK(!pthread_create(&t, NULL, server, NULL));
    s = dm_lsk_socket(2, 1, 6); addr(a, LOOP, 48801); CHECK(!dm_lsk_connect(s, a, 16)); FAILS(dm_lsk_connect(s, a, 16), 106);
    n = 16; CHECK(!dm_lsk_name(s, b, &n, 1) && !memcmp(b + 2, a + 2, 6));
    CHECK(!pthread_create(&t2, NULL, sender, &s));
    static uint8_t got[N]; long at = 0, r; while ((r = dm_lsk_recvfrom(s, got + at, (unsigned long)(N - at) + 1 > 50000 ? 50000 : (unsigned long)(N - at) + 1, 0, NULL, NULL)) > 0) at += r;
    CHECK(!r && at == N); for (int i = 0; i < N; i++) CHECK(got[i] == (uint8_t)(i * 7 + (i >> 8)));
    pthread_join(t, NULL); pthread_join(t2, NULL); CHECK(!dm_lsk_close(s));
    // nonblocking accept, and a select that sees a client
    CHECK(!dm_lsk_fcntl(g_listen, 4, 0x800)); FAILS(dm_lsk_accept(g_listen, NULL, NULL), 11);
    s = dm_lsk_socket(2, 1, 6); CHECK(!dm_lsk_connect(s, a, 16));
    { uint64_t rd[16] = {0}; int64_t tv[2] = {1, 0}; rd[g_listen >> 6] |= 1ull << (g_listen & 63); CHECK(dm_lsk_select(1024, rd, NULL, NULL, tv) == 1); CHECK(rd[g_listen >> 6] >> (g_listen & 63) & 1); }
    int c = dm_lsk_accept(g_listen, NULL, NULL); CHECK(c >= 0); CHECK(!dm_lsk_close(s));
    { pfd p = {c, 1, 0}; CHECK(dm_lsk_poll(&p, 1, 1000) == 1 && p.revents & 0x10); char x; CHECK(dm_lsk_read(c, &x, 1) == 0); FAILS(dm_lsk_write(c, "x", 1), 32); } CHECK(!dm_lsk_close(c));
    // a blocked accept ends when its socket is closed, with the lock free
    CHECK(!dm_lsk_fcntl(g_listen, 4, 0)); CHECK(!pthread_create(&t, NULL, closer, &g_listen)); FAILS(dm_lsk_accept(g_listen, NULL, NULL), 9); pthread_join(t, NULL);
    // UDP keeps its packets apart
    int u = dm_lsk_socket(2, 2, 0), v = dm_lsk_socket(2, 2 | 0x20000000, 0); addr(a, LOOP, 50000); CHECK(!dm_lsk_bind(u, a, 16));
    CHECK(dm_lsk_sendto(v, "one", 3, 0, a, 16) == 3 && dm_lsk_sendto(v, "four", 4, 0, a, 16) == 4);
    n = 16; char m[16]; CHECK(dm_lsk_recvfrom(u, m, 16, 0, b, &n) == 3 && !memcmp(m, "one", 3)); CHECK(dm_lsk_sendto(u, "back", 4, 0, b, n) == 4);
    CHECK(dm_lsk_recvfrom(u, m, 2, 0, NULL, NULL) == 2 && !memcmp(m, "fo", 2)); FAILS(dm_lsk_recvfrom(u, m, 16, 0x80, NULL, NULL), 11);
    CHECK(dm_lsk_recvfrom(v, m, 16, 0, NULL, NULL) == 4); FAILS(dm_lsk_recvfrom(v, m, 16, 0, NULL, NULL), 11);
    // an event descriptor wakes a poll of both kinds
    g_event = dm_lsk_eventfd(0, 6); uint64_t e; FAILS(dm_lsk_eventfd_read(g_event, &e), 11); CHECK(!pthread_create(&t, NULL, waker, NULL));
    { pfd p[3] = {{u, 1, 0}, {g_event, 1, 0}, {-1, 1, 0}}; CHECK(dm_lsk_poll(p, 3, 5000) == 1 && !p[0].revents && p[1].revents == 1 && !p[2].revents); }
    pthread_join(t, NULL); CHECK(!dm_lsk_eventfd_read(g_event, &e) && e == 5);
    CHECK(dm_lsk_poll(NULL, 0, 10) == 0); FAILS(dm_lsk_close(5), 100); FAILS(dm_lsk_accept(taken, NULL, NULL), 22);
    CHECK(!dm_lsk_close(u) && !dm_lsk_close(v) && !dm_lsk_close(g_event) && !dm_lsk_close(taken));
    for (int i = 0; i < 64; i++) CHECK(dm_lsk_socket(2, 1, 0) >= 0); FAILS(dm_lsk_socket(2, 1, 0), 24);   // none was left open
    puts("ok"); return 0;
}
'''


class NetLocal(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_sockets(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for f in ('net_local.c', 'net_local.h'): shutil.copyfile(REPO / 'dm/host' / f, d / f)
            (d / 'hle.h').write_text(HLE); (d / 'hle_coop.h').write_text('#pragma once\nstatic inline void *dm_coop_node(void) { return 0; }\n'); (d / 't.c').write_text(MAIN)
            r = subprocess.run([CC, '-std=gnu11', '-O1', '-g', '-Wall', str(d / 't.c'), str(d / 'net_local.c'), '-o', str(d / 't.exe'), '-pthread'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = subprocess.run([str(d / 't.exe')], capture_output=True, text=True, timeout=120)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)

    def test_no_way_to_a_network(self):   # no header or call of the system's sockets
        s = (REPO / 'dm/host/net_local.c').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'^#include\s+(\S+)', s, re.M), ['"hle.h"', '"net_local.h"', '<pthread.h>', '<stdatomic.h>', '<time.h>'])
        code = re.sub(r'//[^\n]*', '', s)
        self.assertEqual(re.findall(r'(?<![\w.>])(?:socket|connect|bind|listen|accept4?|sendto|sendmsg|recvfrom|recvmsg|getaddrinfo|syscall|dlsym|open)\s*\(', code), [])

    def test_only_for_the_game_that_asks(self):
        on = [p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'^net_local_sockets\ton', p.read_text(encoding='utf-8'), re.M)]
        self.assertLessEqual(set(on), {'010099F013898000'})
        self.assertIn('#define dm_lsk_on() (DM_GAME_NET_LOCAL_SOCKETS && !dm_coop_node())', (REPO / 'dm/host/net_local.h').read_text(encoding='utf-8'))
        for f in ('hle_net.c', 'hle_offline.c'):   # every use is behind the key
            for line in (REPO / 'dm/host' / f).read_text(encoding='utf-8').split('\n'):
                if re.search(r'\bdm_lsk_(?!on\b)\w+\(', line): self.assertIn('dm_lsk_on()', line)


if __name__ == '__main__':
    unittest.main()
