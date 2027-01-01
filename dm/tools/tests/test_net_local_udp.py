"""Datagram sockets inside the game's process (dm/host/net_localudp.h, DM_NET_LOCAL_UDP: Crysis Remastered): dm/host/tests/t_net_localudp.c on this computer, with the real
hle_net.c over a stand-in for hle.h (the host itself is for arm64 Android). Also that only the games that ask for it have it on."""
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
#define DM_GAME_NET_IPV4_LITERAL 0
#define DM_GAME_NET_LOCAL_SOCKETS 0
typedef uint32_t Result;
#define RES_OK 0u
#define RES_FAIL 0x2A2u
#define LOG(...) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) ret cname(__VA_ARGS__)
#define HLE_FORCE_BIG HLE_FORCE
void *guest_sym(const char *name);
void dm_thread_native_wait(int entering);
void dm_guest_sleep_ns(int64_t ns);
'''
# CryNetwork's start (CSocketIOManagerSelect::Init) through the plain int overloads, which are in hle_offline.c: the hooks' own lines, linked with the real hle_net.c
PLAIN = '''#include "hle.h"
#include "hle_note.h"
#include "hle_coop.h"
#include "net_local.h"
#undef HLE_FORCE
#define HLE_FORCE(mangled, why, ret, cname, ...) __attribute__((unused)) static ret cname(__VA_ARGS__)
@LINES@
void dm_thread_native_wait(int entering) { (void)entering; }
void dm_guest_sleep_ns(int64_t ns) { (void)ns; }
void *guest_sym(const char *name) { (void)name; return 0; }
#define CHECK(c) do { if (!(c)) { printf("line %d: %s, error %d\\n", __LINE__, #c, h_sk_Errno()); return 1; } } while (0)
int main(int argc, char **argv) {
    (void)argv; int on = argc == 1, one = 1, s[2]; unsigned n = 16; char b[8];
#ifdef _WIN32
    if (on) _putenv("DM_NET_LOCAL_UDP=1");
#else
    if (on) setenv("DM_NET_LOCAL_UDP", "1", 1);
#endif
    CHECK(h_sk_Errno() == SK_ENETDOWN_OFF);
    CHECK(h_sk_Socket3i(2, 1, 6) == -1 && h_sk_Errno() == SK_ENETDOWN_OFF);   // a stream socket: refused either way
    s[0] = h_sk_Socket3i(2, 2, 0);
    if (!on) { CHECK(s[0] == -1 && h_sk_Errno() == SK_ENETDOWN_OFF && h_sk_Shutdown(512, 2) == -1); return 0; }
    s[1] = h_sk_Socket3i(2, 2, 0);
    CHECK(s[0] >= 512 && s[1] > s[0]);
    uint8_t home[16] = {16, 2, 4, 1, 127, 0, 0, 1}, any[16] = {16, 2}, from[16];   // 127.0.0.1:0x401, then any address
    CHECK(!h_sk_Bind(s[0], home, 16) && !h_sk_Bind(s[1], any, 16));
    for (int i = 0; i < 2; i++) CHECK(!h_sk_SetSockOpt2(s[i], 0xffff, 0x4000, &one, 4) && !h_sk_Fcntl2(s[i], 4, 0x800));
    CHECK(h_sk_RecvFrom2(s[0], b, 8, 0, from, &n) == -1 && h_sk_Errno() == 11);   // nothing yet: "try again", not "the network is down"
    CHECK(h_sk_SendTo(s[1], "wake", 4, 0, home, 16) == 4 && h_sk_RecvFrom2(s[0], b, 8, 0, from, &n) == 4 && !memcmp(b, "wake", 4));
    CHECK(!h_sk_Shutdown(s[0], 2) && h_sk_Shutdown(700, 2) == -1 && h_sk_Errno() == SK_ENETDOWN_OFF);
    return 0;
}
'''
GAMES = {'0100E66010ADE000', '0100582010AE0000', '0100CD3010AE2000', '010027400CDC6000'}


class LocalUdp(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_sockets(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 'tests').mkdir(); (d / 'hle.h').write_text(HLE)
            (d / 'hle_note.h').write_text('#pragma once\n#define HLE_NOTE(what) ((void)0)\n')
            for f in ('hle_net.c', 'hle_coop.h', 'net_ipv4.h', 'net_localudp.h', 'net_local.h', 'tests/t_net_localudp.c'): shutil.copyfile(HOST / f, d / f)
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wno-everything' if 'clang' in CC else '-w', '-I', str(REPO / 'dm/peanuts/coop'), str(d / 'tests/t_net_localudp.c'), '-lpthread',
                            '-o', str(d / 't.exe')], check=True)
            for args in ([], ['off']):
                r = subprocess.run([str(d / 't.exe'), *args], capture_output=True, text=True, encoding='utf-8', timeout=60)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(CC, 'no C compiler')
    def test_plain_overloads(self):
        src = (HOST / 'hle_offline.c').read_text(encoding='utf-8')
        want = ('12GetLastErrnoEv', '6SocketEiii', '8ShutdownEii', '4BindEiPK8sockaddrj', '6SendToEiPKvmiPK8sockaddrj', '8RecvFromEiPvmiP8sockaddrPj', '10SetSockOptEiiiPKvj', '5FcntlEiiz')
        lines = [re.search(p, src, re.M)[0] for p in (r'^enum \{ SK_ENETDOWN = .*$', r'^static int sk_plain_fail\(void\).*$', *(rf'^HLE_FORCE\("_ZN2nn6socket{w}".*$' for w in want))]
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 'hle.h').write_text(HLE)
            (d / 'hle_note.h').write_text('#pragma once\n#define HLE_NOTE(what) ((void)0)\n')
            (d / 'plain.c').write_text(PLAIN.replace('@LINES@', '\n'.join(lines)), encoding='utf-8')
            for f in ('hle_net.c', 'hle_coop.h', 'net_ipv4.h', 'net_localudp.h', 'net_local.h'): shutil.copyfile(HOST / f, d / f)
            subprocess.run([CC, '-std=gnu11', '-O1', '-Wno-everything' if 'clang' in CC else '-w', '-I', str(REPO / 'dm/peanuts/coop'), str(d / 'plain.c'), str(d / 'hle_net.c'), '-lpthread',
                            '-o', str(d / 't.exe')], check=True)
            for args in ([], ['off']):
                r = subprocess.run([str(d / 't.exe'), *args], capture_output=True, text=True, encoding='utf-8', timeout=60)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_only_the_games_that_ask(self):
        on = {p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'option\.DM_NET_LOCAL_UDP=on', p.read_text(encoding='utf-8'))}
        self.assertLessEqual(on, GAMES)


    def test_divinity_talks_to_itself_and_dates_its_saves(self):
        rows = [r.split('\t') for r in (REPO / 'dm/games/010027400CDC6000/game.tsv').read_text(encoding='utf-8').splitlines()]
        on = {s for r in rows if r[:2] == ['recommend', 'any'] for s in r[2:]}
        for key in ('DM_NET_LOCAL_UDP', 'DM_NET_CLOCK'):
            self.assertIn(key, [r[1] for r in rows if r[0] == 'option']); self.assertIn(f'option.{key}=on', on)


if __name__ == '__main__': unittest.main()
