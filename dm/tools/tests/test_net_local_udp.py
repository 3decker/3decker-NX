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
GAMES = {'0100E66010ADE000', '0100582010AE0000', '0100CD3010AE2000'}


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

    def test_only_the_games_that_ask(self):
        on = {p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'option\.DM_NET_LOCAL_UDP=on', p.read_text(encoding='utf-8'))}
        self.assertLessEqual(on, GAMES)


if __name__ == '__main__': unittest.main()
