"""The SDK's other names for the socket calls (hle_net.c dm_net_force: GetHostByName, nnsocketSendTo / RecvFrom / Read / Write), which only a profile with net_local_sockets takes over
(World War Z), and the line about its sockets in the log of a picture that stopped (dm_net_state): the real hle_net.c and net_local.c on this computer over a stand-in for hle.h."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HOST = REPO / 'dm/host'
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
HLE = '''#pragma once
#include <pthread.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define NX_COOP_VENDOR 0
#define DM_GAME_NET_IPV4_LITERAL KEY
#define DM_GAME_NET_LOCAL_SOCKETS KEY
typedef uint32_t Result;
#define RES_OK 0u
#define RES_FAIL 0x2A2u
#define LOG(...) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
void *guest_sym(const char *name);
void dm_thread_native_wait(int entering);
void dm_guest_sleep_ns(int64_t ns);
uint64_t guest_ns(void);
int dm_detclock_enabled(void);
static inline int dm_host_mutex_lock(pthread_mutex_t *m) { return pthread_mutex_lock(m); }
'''
MAIN = '''#include "hle_net.c"
void *guest_sym(const char *n) { (void)n; return NULL; }
void dm_thread_native_wait(int in) { (void)in; }
void dm_guest_sleep_ns(int64_t ns) { (void)ns; }
uint64_t guest_ns(void) { return 0; }
int dm_detclock_enabled(void) { return 0; }
#define CHECK(c) do { if (!(c)) { printf("line %d: %s (error %d)\\n", __LINE__, #c, t_skerr); return 1; } } while (0)
static const char *names[] = {"_ZN2nn6socket13GetHostByNameEPKc", "nnsocketSendTo", "nnsocketRecvFrom", "nnsocketRead", "nnsocketWrite"};
int main(void) {
    char line[640] = "";
#if !KEY
    for (int i = 0; i < 5; i++) CHECK(!dm_net_force(names[i]));   // any other game keeps the SDK's
    CHECK(!dm_net_state(line, sizeof line)); puts("off"); return 0;
#else
    void *f[5]; for (int i = 0; i < 5; i++) CHECK((f[i] = dm_net_force(names[i])));
    CHECK(!dm_net_force("nnsocketSocket") && !dm_net_force("malloc"));   // (a call with an entry of its own)
    net_hostent *(*by_name)(const char *) = (net_hostent *(*)(const char *))f[0];
    long (*send_to)(int, const void *, unsigned long, int, const void *, unsigned) = (long (*)(int, const void *, unsigned long, int, const void *, unsigned))f[1];
    long (*recv_from)(int, void *, unsigned long, int, void *, unsigned *) = (long (*)(int, void *, unsigned long, int, void *, unsigned *))f[2];
    long (*rd)(int, void *, unsigned long) = (long (*)(int, void *, unsigned long))f[3];
    long (*wr)(int, const void *, unsigned long) = (long (*)(int, const void *, unsigned long))f[4];
    // the server's listen address, its socket, and a client that joins it
    net_hostent *e = by_name("0.0.0.0"); CHECK(e && e->family == 2 && e->length == 4 && !*(uint32_t *)e->addresses[0]); CHECK(!by_name("example.test"));
    uint8_t a[16] = {16, 2, 48800 >> 8, 48800 & 255}, from[16]; unsigned n = 16; char b[16];
    int srv = h_nsk_Socket(2, 2, 17), cli = h_nsk_Socket(2, 2, 17); CHECK(srv >= DM_LSK_FD_BASE && cli >= DM_LSK_FD_BASE); CHECK(!h_nsk_Bind(srv, a, 16));
    a[4] = 127; a[7] = 1; CHECK(send_to(cli, "join", 4, 0, a, 16) == 4);
    CHECK(recv_from(srv, b, 16, 0x80, from, &n) == 4 && !memcmp(b, "join", 4) && n == 16); CHECK(send_to(srv, "yes", 3, 0, from, n) == 3);
    CHECK(rd(cli, b, 16) == 3 && !memcmp(b, "yes", 3)); CHECK(recv_from(srv, b, 16, 0x80, NULL, NULL) == -1 && t_skerr == 11);
    CHECK(!h_nsk_Connect(cli, a, 16) && wr(cli, "x", 1) == 1);
    int v = 1; CHECK(h_nsk_SetSockOpt(srv, 0xffff, 0x1234, &v, 4) == -1 && t_skerr == 92);
    CHECK(dm_net_state(line, sizeof line)); puts(line);
    char small[24]; memset(small, 'z', sizeof small); CHECK(dm_net_state(small, 16)); CHECK(strlen(small) == 15 && small[16] == 'z');   // a short buffer is cut, not overrun
    return 0;
#endif
}
'''


class LocalNames(unittest.TestCase):
    def run_with(self, key):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 'hle.h').write_text(HLE); (d / 't.c').write_text(MAIN)
            (d / 'hle_note.h').write_text('#pragma once\n#define HLE_NOTE(what) ((void)0)\n')
            for f in ('hle_net.c', 'hle_coop.h', 'net_ipv4.h', 'net_localudp.h', 'net_local.h', 'net_local.c'): shutil.copyfile(HOST / f, d / f)
            r = subprocess.run([CC, '-std=gnu11', '-O1', '-w', f'-DKEY={key}', '-I', str(REPO / 'dm/peanuts/coop'), str(d / 't.c'), str(d / 'net_local.c'), '-o', str(d / 't.exe'), '-pthread'],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            r = subprocess.run([str(d / 't.exe')], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return r.stdout.strip()

    @unittest.skipUnless(CC, 'no C compiler')
    def test_served_with_the_key(self):
        self.assertEqual(self.run_with(1), 'open: UDP port 48800 (1 unread), UDP port 49152 to 48800; 0 event descriptors; datagrams 3 delivered, 2 read, 0 lost; '
                         '1 calls failed, the last dm_lsk_setopt with 92; option 0x1234 of level 0xffff refused; addresses in digits looked up 1, other names refused 1')

    @unittest.skipUnless(CC, 'no C compiler')
    def test_every_other_game_as_before(self):
        self.assertEqual(self.run_with(0), 'off')

    def test_wired(self):
        loader = (HOST / 'loader.c').read_text(encoding='utf-8')
        body = loader[loader.index('static void *force_lookup('):]
        self.assertLess(body.index('dm_net_force(name)'), body.index('if (!g_fmask) return NULL;'))
        table = set()   # a name with an HLE_FORCE entry too would be served twice
        for f in HOST.glob('*.c'): table |= set(re.findall(r'^(?:HLE_FORCE|HLE_FORCE_BIG|SKF)\("([^"]+)"', f.read_text(encoding='utf-8'), re.M))
        net = (HOST / 'hle_net.c').read_text(encoding='utf-8'); own = net[net.index('void *dm_net_force('):]
        for n in ('_ZN2nn6socket13GetHostByNameEPKc', 'nnsocketSendTo', 'nnsocketRecvFrom', 'nnsocketRead', 'nnsocketWrite'):
            self.assertIn(f'{{"{n}", ', own); self.assertNotIn(n, table)

    def test_a_stopped_picture_says_what_it_waits_for(self):
        s = (HOST / 'hle_thread.c').read_text(encoding='utf-8')
        report = s[s.index('static void yield_report('):]
        self.assertLess(report.index('still_report(now);'), report.index('dm_thread_cpu(b, sizeof b, s);'))   # it reads the window dm_thread_cpu ends
        still = s[s.index('static void still_report('):s.index('static void yield_report(')]
        self.assertIn('idle < STILL_NS || said >= STILL_MAX', still); self.assertIn('dm_net_state(net, sizeof net)', still)


if __name__ == '__main__': unittest.main()
