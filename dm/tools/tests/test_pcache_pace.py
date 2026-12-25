"""3DECKER-NX: DM_VK_PCACHE_PACE (dm/gfx/vk_android*/vka_pcwrite.h): a pipeline cache file written in pieces with rests holds the same bytes, a piece the storage refuses fails
the write, a thread that waits ends the rests, and a write stopped half way leaves the file before it. The system calls are stand-ins, so this runs on any computer; the
last test makes one paced save with the engine's own functions."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
TREES = ('dm/gfx/vk_android', 'dm/gfx/vk_android_mali')

SRC = r'''
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <stdatomic.h>
// Linux as the header sees it, whatever this computer is
#define SYS_sync_file_range 84
#define MADV_DONTNEED 4
struct statfs { long f_type; };
static long magic = 0xf2f52010; static int ranges, syncs, bad_at, bad_errno; static long long covered; static char *lo, *hi; static size_t given;
static int t_statfs(int fd, struct statfs *s) { (void)fd; s->f_type = magic; return 0; }
static long t_call(long nr, int fd, long long at, long long n, unsigned fl) {
    (void)fd; if (nr != 84 || fl != 7 || at != covered) { printf("wrong call\n"); exit(1); }
    if (++ranges == bad_at) { errno = bad_errno; return -1; }
    covered += n; return 0;
}
static int t_data(int fd) { (void)fd; if (++syncs == bad_at) { errno = bad_errno; return -1; } return 0; }
static int t_advise(void *p, size_t n, int a) { char *c = p; if (a != 4 || c < lo || c + n > hi) { printf("gave back a page that is not the copy's\n"); exit(1); } memset(p, 0, n); given += n; return 0; }
static long t_conf(int x) { (void)x; return 4096; }
static uint64_t slept; static int t_sleep(const struct timespec *a, struct timespec *b) { (void)b; slept += (uint64_t)a->tv_sec * 1000000000ull + a->tv_nsec; return nanosleep(a, NULL); }
#define fstatfs t_statfs
#define syscall t_call
#define fdatasync t_data
#define madvise t_advise
#define sysconf t_conf
#define _SC_PAGESIZE 0
#define nanosleep t_sleep
@HEADER@
#undef nanosleep
#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static const char *P = "cache.bin", *T = "cache.bin.tmp";
static int put(const void *d, size_t n, vka_pcw_pace *p) {
    ranges = syncs = 0; covered = 0; slept = 0; given = 0;
    FILE *f = fopen(T, "wb"); CHECK(f); int ok = vka_pcw_write(f, d, n, p); if (fclose(f)) ok = 0;
    if (ok) { remove(P); CHECK(!rename(T, P)); } else remove(T);
    return ok;
}
static void same(const char *w, size_t n) { FILE *f = fopen(P, "rb"); char *b = malloc(n + 1); CHECK(f && fread(b, 1, n + 1, f) == n && !memcmp(b, w, n)); fclose(f); free(b); }
int main(void) {
    CHECK(vka_pcw_rest_ns(70000000, 25) == 210000000 && vka_pcw_rest_ns(1000, 25) == 2000000 && vka_pcw_rest_ns(900000000, 25) == 1000000000);
    CHECK(!vka_pcw_rest_ns(70000000, 0) && !vka_pcw_rest_ns(70000000, 100));
    CHECK(!vka_pcw_gap_s(200000000) && vka_pcw_gap_s(30000000000ull) == 120 && vka_pcw_gap_s(900000000000ull) == 600);
    size_t n = 5 * (size_t)VKA_PCW_PIECE + 123; char *a = malloc(n), *b = malloc(n); CHECK(a && b); lo = b; hi = b + n;
    for (size_t i = 0; i < n; i++) a[i] = (char)(i * 131 + (i >> 11));
    vka_pcw_pace p = {25, NULL, 0, 0};
    CHECK(put(a, n, &p) && ranges == 5 && !syncs && slept && p.paced_ns >= 10000000); same(a, n);
    memcpy(b, a, n); p = (vka_pcw_pace){25, NULL, 1, 0}; CHECK(put(b, n, &p) && given > 4 * (size_t)VKA_PCW_PIECE); same(a, n);   // the copy given back as it goes: the file is whole
    memcpy(b, a, n); p = (vka_pcw_pace){25, NULL, 1, 0}; CHECK(put(b + 77, n - 77, &p)); same(a + 77, n - 77);                      // ... from an address within a page
    p = (vka_pcw_pace){0, NULL, 1, 0}; CHECK(put(a, n, &p) && !ranges && !given && !p.paced_ns); same(a, n);
    CHECK(put(a, n, NULL) && !ranges); same(a, n); CHECK(put(a, 0, NULL)); same(a, 0);
    p = (vka_pcw_pace){25, NULL, 0, 0}; CHECK(put(a, VKA_PCW_PIECE, &p) && !ranges); same(a, VKA_PCW_PIECE);                         // a small file: at once
    _Atomic int hurry = 1; p = (vka_pcw_pace){25, &hurry, 0, 0}; CHECK(put(a, n, &p) && !ranges && !slept); same(a, n);
    static const long front[] = {0x65735546, 0x5dca2df5}; for (int k = 0; k < 2; k++) { magic = front[k]; p = (vka_pcw_pace){25, NULL, 0, 0}; CHECK(put(a, n, &p) && syncs == 5 && !ranges); same(a, n); }
    CHECK(put(a, 5, NULL));
    for (int k = 0; k < 8; k++) {   // refused, the first piece or a later one: 0 at once, the file there stays
        magic = k & 1 ? 0x65735546 : 0xf2f52010; bad_at = k & 2 ? 3 : 1; bad_errno = k & 4 ? ENOSPC : EIO; p = (vka_pcw_pace){25, NULL, 0, 0};
        CHECK(!put(a, n, &p) && ranges + syncs == bad_at); same(a, 5);
    }
    static const int none[] = {ENOSYS, EINVAL, EPERM, EOPNOTSUPP}; magic = 0xf2f52010; bad_at = 2;   // a call the system does not have is no write error
    for (int k = 0; k < 4; k++) { bad_errno = none[k]; ranges = 0; p = (vka_pcw_pace){25, NULL, 0, 0}; FILE *f = fopen(T, "wb"); covered = 0; CHECK(vka_pcw_sync(fileno(f), 0, 1) && vka_pcw_sync(fileno(f), 1, 1)); fclose(f); remove(T); }
    return 0;
}
'''


def run_c(case, src, *inc):
    with tempfile.TemporaryDirectory() as t:
        c, exe = Path(t) / 't.c', Path(t) / 't.exe'
        c.write_text(src, encoding='utf-8')
        r = subprocess.run([CC, '-std=gnu11', '-O1', '-pthread', *[f'-I{i}' for i in inc], '-o', str(exe), str(c)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        case.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60, cwd=t)
        case.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class PcachePace(unittest.TestCase):
    def test_one_header(self):
        a, b = ((REPO / t / 'vka_pcwrite.h').read_bytes() for t in TREES)
        self.assertEqual(a, b)

    @unittest.skipUnless(CC, 'no C compiler')
    def test_writer(self):
        h = (REPO / TREES[0] / 'vka_pcwrite.h').read_text(encoding='utf-8')
        h = re.sub(r'#include <[^>]+>\n', '', h).replace('#ifdef __linux__', '#if 1').replace('defined(__linux__) && ', '')
        run_c(self, SRC.replace('@HEADER@', h))

    def test_wiring(self):
        for t in TREES:
            pso, guest = ((REPO / t / f).read_text(encoding='utf-8') for f in ('vka_pso.c', 'vka_guest.c'))
            with self.subTest(t):
                self.assertIn('t_pace ? vka_pcw_write(f, data, len, t_pace)', pso)
                self.assertIn('vka_pcw_write(f, data, n, &pace) && !fflush(f) && !fsync(fileno(f))', guest)
                # only the saver thread's saves in play rest: t_pace is set in one place, and a suspend's is at once
                self.assertEqual(re.findall(r't_pace = [^;]+;', pso), ['t_pace = &pace;', 't_pace = NULL;'])
                self.assertIn('pace = {now ? 0 : VKA_ENV("DM_VK_PCACHE_PACE", 25)', pso)
                self.assertIn('"DM_VK_PCACHE_PACE"', (REPO / t / 'vka_ctl.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
