"""Host lookups of an IPv4 address in digits with the network off (dm/host/net_ipv4.h, profile key net_ipv4_literal: World War Z)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)
HARNESS = '''#include "net_ipv4.h"
#include <string.h>
int main(int c, char **v) {
    for (int i = 1; i < c; i++) {
        net_hostent *h = net_ipv4_hostent(v[i]);
        if (!h) { puts("-"); continue; }
        const unsigned char *a = (const unsigned char *)h->addresses[0];
        printf("%s %d %d %02x%02x%02x%02x %d\\n", h->name, h->family, h->length, a[0], a[1], a[2], a[3], !h->addresses[1] && !h->aliases[0]);
        if (net_ipv4_hostent(h->name) != h || strcmp(h->name, v[i])) return 1;   // the thread's one entry, and its own name may be asked again
    }
    return net_ipv4_hostent(NULL) != NULL;
}
'''


class NetIpv4(unittest.TestCase):
    @unittest.skipUnless(CC, 'no C compiler')
    def test_lookup(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 't.c').write_text(HARNESS)
            subprocess.run([CC, '-std=gnu11', '-Wall', '-Werror', '-I', str(REPO / 'dm/host'), str(d / 't.c'), '-o', str(d / 't.exe')], check=True)
            good = {'0.0.0.0': '00000000', '127.0.0.1': '7f000001', '255.10.0.200': 'ff0a00c8'}
            bad = ['', 'example.test', '1.2.3', '1.2.3.4.5', '256.0.0.1', '01.2.3.4', '1.2.3.4 ', ' 1.2.3.4', '1..2.3', '0.0.0.0:48800', '4294967296.0.0.1', '::1']
            r = subprocess.run([str(d / 't.exe'), *good, *bad], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.split('\n')[:-1], [f'{k} 2 4 {v} 1' for k, v in good.items()] + ['-'] * len(bad))

    def test_both_hosts_and_only_the_game_that_asks(self):
        self.assertEqual((REPO / 'dm/host/net_ipv4.h').read_bytes(), (REPO / 's2/dm/host/net_ipv4.h').read_bytes())
        for t in ('dm', 's2/dm'):
            s = (REPO / t / 'host/hle_net.c').read_text(encoding='utf-8')
            self.assertEqual(s.count('return sk_gethost(n); }'), 4 if t == 'dm' else 3, t)   # dm's fourth: GetHostByName, only with net_local_sockets
            self.assertIn('DM_GAME_NET_IPV4_LITERAL ? net_ipv4_hostent(n) : NULL', s, t)
        on = [p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'^net_ipv4_literal\ton', p.read_text(encoding='utf-8'), re.M)]
        self.assertLessEqual(set(on), {'010099F013898000'})


if __name__ == '__main__': unittest.main()
