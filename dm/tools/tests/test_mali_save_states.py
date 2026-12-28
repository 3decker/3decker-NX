"""Save states in the Mali app (dm/gfx/vk_android_mali; peanuts-docs/reference/savestates.md "The Mali app"). With its copy mode the GPU works on a copy of the game's memory. The host's
own save and load (dm/host/hle_savestate.c, compiled here as it is) run over a simulated game memory, a simulated copy and the engine's own order of things (vka_ss_copy.h): what the
GPU wrote is in the state, a load gives the copy the state's memory before the images, and a save that fails half way leaves the last state and the notes of what is still to be brought
back. Source checks: the app hides them unless a developer asks, the file's format is unchanged, 32-bit games are refused, and each write the engine does not follow says so."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MALI = REPO / 'dm/gfx/vk_android_mali'


def read(p): return (REPO / p).read_text(encoding='utf-8')


# What hle_savestate.c takes from the host's headers, for a PC
DM_H = r'''
#pragma once
#define _FILE_OFFSET_BITS 64
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <sys/types.h>
#include <sys/stat.h>
#define PLAT_ANDROID 1
#define NX_COOP_VENDOR 0
#define DM_GAME_ID "TEST"
#define LOG(...) ((void)0)
#define die(...) do { fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); exit(9); } while (0)
extern int dm_guest_ptr4; extern void *dm_fps_state;
static inline uint64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static inline uint64_t guest_ns(void) { return now_ns(); }
void *plat_map_at(uint64_t at, size_t n, int prot); int plat_main_stack(uint64_t *top, uint64_t *n); void objmap_put(void *k, void *v);
#ifdef _WIN32
#include <io.h>
#include <windows.h>
#define O_CLOEXEC 0
static inline int t_open(const char *p, int f, ...) {   // (a file that is open can be renamed and deleted, as on Linux)
    HANDLE h = CreateFileA(p, GENERIC_READ | (f & O_RDWR ? GENERIC_WRITE : 0), FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, f & O_CREAT ? CREATE_ALWAYS : OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) { errno = ENOENT; return -1; } return _open_osfhandle((intptr_t)h, _O_BINARY | (f & O_RDWR)); }
#define open t_open
static inline ssize_t t_at(int fd, void *b, size_t n, long long at, int wr) { OVERLAPPED o = {0}; DWORD k = 0; o.Offset = (DWORD)at; o.OffsetHigh = (DWORD)(at >> 32); HANDLE h = (HANDLE)_get_osfhandle(fd);
    if (!(wr ? WriteFile(h, b, (DWORD)n, &k, &o) : ReadFile(h, b, (DWORD)n, &k, &o))) { if (GetLastError() == ERROR_HANDLE_EOF) return 0; errno = EIO; return -1; } return (ssize_t)k; }
#define pread(fd, b, n, at) t_at(fd, b, n, at, 0)
#define pwrite(fd, b, n, at) t_at(fd, (void *)(b), n, at, 1)
#define fsync(fd) _commit(fd)
#define rename(a, b) (MoveFileExA(a, b, MOVEFILE_REPLACE_EXISTING) ? 0 : -1)
#endif
'''
MMAN_H = '#pragma once\n#ifdef _WIN32\n#include <stddef.h>\n#define PROT_NONE 0\n#define PROT_READ 1\n#define PROT_WRITE 2\n#define MADV_DONTNEED 4\nstatic inline int mprotect(void *p, size_t n, int f) { (void)p; (void)n; (void)f; return 0; }\nstatic inline int madvise(void *p, size_t n, int f) { (void)p; (void)n; (void)f; return 0; }\n#else\n#include_next <sys/mman.h>\n#endif\n'
STATVFS_H = '#pragma once\n#ifdef _WIN32\nstruct statvfs { unsigned long long f_bavail, f_frsize; };\nstatic inline int fstatvfs(int fd, struct statvfs *v) { (void)fd; v->f_bavail = 1ull << 30; v->f_frsize = 4096; return 0; }\n#else\n#include_next <sys/statvfs.h>\n#endif\n'
DLFCN_H = '#pragma once\n#ifndef _WIN32\n#include_next <dlfcn.h>\n#endif\n'

# The rest of the host as far as a save and a load go, the game's memory (G) and the GPU's copy of it (C)
SIM_C = r'''
#include "dm.h"
#include "hle_savestate.h"
#include <assert.h>
#include <stdatomic.h>
#include <sys/mman.h>
#include "vka_ss_copy.h"
#define PGS 4096u
enum { N = 512 * 4096, NW = 64 };
static uint8_t *G, C[N], WANT[N];   // G: at the same address in every run, as the game's memory is
static char ev[4096]; static void E(const char *s) { strcat(ev, s); strcat(ev, " "); }
int dm_guest_ptr4, dm_jit_used, g_hook_pack; void *dm_fps_state; _Atomic int vka_gl_used;
// ---- the GPU's side: writes noted, some of them not done, some that nobody follows
static struct { uint64_t lo, hi; int synced, done; } W[NW]; static int nw, moves, fail_at = -1, sends, fail_send; static const char *lost;
static uint64_t A(size_t o) { return (uint64_t)(uintptr_t)G + o; }
static void gpu(size_t o, size_t n, int v) { memset(C + o, v, n); W[nw].lo = A(o); W[nw].hi = A(o + n); W[nw].synced = 0; W[nw++].done = 1; }
static const char *o_lost(void) { return lost; }
static int o_wrote(vkss_list *l) { int all = 1; for (int i = 0; i < nw; i++) if (!W[i].done) all = 0; else if (!W[i].synced) vkss_add(l, W[i].lo, W[i].hi); return all; }
static int o_find(uint64_t a, uint64_t n, uint64_t *run, uint64_t *phys) { uint64_t e = (a | 0xffff) + 1 - a; *run = e < n ? e : n; *phys = a; return a >= A(0) && a < A(N) ? VKSS_COPY : VKSS_NONE; }   // (in pieces, as segments are)
static int o_move(uint64_t p, uint64_t n, int to_gpu) {
    size_t o = (size_t)(p - A(0)); if (to_gpu) { if (fail_send) return 0; sends++; memcpy(C + o, G + o, n); return 1; }
    if (moves++ == fail_at) return 0;
    memcpy(G + o, C + o, n); return 1;
}
static void o_brought(void) { for (int i = 0; i < nw; i++) W[i].synced = 1; }
static void o_segs(vkss_list *l) { vkss_add(l, A(0), A(N / 2)); vkss_add(l, A(N / 2), A(N)); }
static void o_sent(void) { E("sent"); }
static const vkss_ops ops = {o_lost, o_wrote, o_find, o_move, o_brought, o_segs, o_sent};
int vka_ss_bring(char *msg, size_t n, int strict) { uint64_t b; E(strict ? "bring" : "bring-load"); return vkss_bring(&ops, strict, &b, msg, n); }
int vka_ss_send(void) { uint64_t b; E("send"); return vkss_send(&ops, &b); }
int vka_ss_idle(uint64_t ns) { (void)ns; E("idle"); return 1; }
// ---- the parts of a state that are not looked at here
#define PART(T, P) struct T { int x; }; static struct T *P##new(void) { return calloc(1, sizeof(struct T)); }
PART(ss_threads, th) PART(ss_map, mp) PART(ss_nvn, nv) PART(ss_vka, vk) PART(ss_fs, fs) PART(ss_ar, ar) PART(ss_rens, rn) PART(ss_aouts, ao)
#define IO(F, T) void F(ss_ar_ *a, struct T **p) { if (a->rd) *p = calloc(1, sizeof **p); ss_io(a, &(*p)->x, 4); }
#define ss_ar_ ss_ar
IO(dm_ss_threads_io, ss_threads) IO(dm_ss_map_io, ss_map) IO(nvn_ss_io, ss_nvn) IO(vka_ss_io, ss_vka) IO(dm_ss_fs_io, ss_fs) IO(dm_ss_audren_io, ss_ar) IO(dm_ss_rens_io, ss_rens) IO(dm_ss_aouts_io, ss_aouts)
const char *dm_ss_threads_refuse(void) { return NULL; } const char *dm_ss_map_refuse(void) { return NULL; } int dm_ss_fs_saving(char *w, size_t n) { (void)w; (void)n; return 0; } int vka_guest_enabled(void) { return 0; }
int dm_ss_stop(uint64_t t, char *w, size_t n) { (void)t; (void)w; (void)n; E("stop"); return 0; } const char *dm_ss_stop_why(void) { return ""; } void dm_guest_resume_all(void) { E("resume"); } int dm_ss_busy(void) { return 0; }
struct ss_threads *dm_ss_threads_save(void) { return thnew(); } void dm_ss_threads_free(struct ss_threads *p) { free(p); } int dm_ss_threads_fit(const struct ss_threads *p, int f, char *m, size_t n) { (void)p; (void)f; (void)m; (void)n; return 1; } void dm_ss_threads_load(const struct ss_threads *p, int f) { (void)p; (void)f; E("threads-load"); }
int dm_ss_hosts_bound(const struct ss_threads *p) { (void)p; return 0; } void dm_ss_hosts_begin(void) {} int dm_ss_hosts_left(void) { return 0; } void dm_ss_hosts_revive(void) {}
int dm_ss_regions(ss_range *r, int max) { (void)max; E("regions"); r[0] = (ss_range){(uintptr_t)G, N}; return 1; } struct ss_map *dm_ss_map_save(void) { return mpnew(); } void dm_ss_map_free(struct ss_map *p) { free(p); } int dm_ss_map_fit(const struct ss_map *p, char *m, size_t n) { (void)p; (void)m; (void)n; return 1; } void dm_ss_map_load(const struct ss_map *p) { (void)p; E("map-load"); } int dm_ss_modules(ss_mod *m, int n) { (void)m; (void)n; return 0; }
struct ss_fs *dm_ss_fs_save(void) { return fsnew(); } void dm_ss_fs_free(struct ss_fs *p) { free(p); } int dm_ss_fs_fit(struct ss_fs *p, char *m, size_t n) { (void)p; (void)m; (void)n; return 1; } void dm_ss_fs_load(struct ss_fs *p, int f) { (void)p; (void)f; } int dm_ss_fs_dirs(void) { return 0; }
void dm_ss_oe_nudge(int on) { (void)on; } void dm_audren_hold(int on) { (void)on; } int dm_audren_retire(void) { return 0; } void dm_audren_back(void) {}
struct ss_ar *dm_ss_audren_save(void) { return arnew(); } void dm_ss_audren_free(struct ss_ar *p) { free(p); } void dm_ss_audren_load(const struct ss_ar *p) { (void)p; }
struct ss_rens *dm_ss_rens_save(void) { return rnnew(); } void dm_ss_rens_free(struct ss_rens *p) { free(p); } void dm_ss_rens_load(struct ss_rens *p) { (void)p; } int dm_audren_svc_quiet(void) { return 1; }
struct ss_aouts *dm_ss_aouts_save(void) { return aonew(); } void dm_ss_aouts_free(struct ss_aouts *p) { free(p); } void dm_ss_aouts_load(const struct ss_aouts *p) { (void)p; } void dm_ss_aouts_hold(int on) { (void)on; }
int dm_ss_movie_retire(void) { return 0; } int dm_ss_movie_thread(void) { return 0; } void dm_ss_movie_back(int t) { (void)t; }
void dm_guest_clock_floor(uint64_t n) { (void)n; } int dm_objmap_get(void **kv, int max) { (void)kv; (void)max; return 0; } void dm_objmap_drop_lent(void) {} uint64_t dm_nvn_frame_count(void) { return 100; }
int dm_ss_ueheap_ranges(ss_range *r, int max) { (void)r; (void)max; return 0; } void dm_ss_ueheap_loaded(void) {} int dm_ue_heap_lost(void) { return 0; }
struct ss_nvn *nvn_ss_save(void) { return nvnew(); } void nvn_ss_free(struct ss_nvn *p) { free(p); } int nvn_ss_before(const struct ss_nvn *p, char *m, size_t n) { (void)p; (void)m; (void)n; return 1; } void nvn_ss_after(const struct ss_nvn *p) { (void)p; E("pools"); } int nvn_ss_bound(const struct ss_nvn *p) { (void)p; return 0; } void nvn_ss_foreign(struct ss_nvn *p, int f) { (void)p; (void)f; } int nvn_ss_ranges(ss_range *r, int n) { (void)r; (void)n; return 0; }
struct ss_vka *vka_ss_save(void) { E("images-save"); return vknew(); } void vka_ss_free(struct ss_vka *p) { free(p); } int vka_ss_fit(const struct ss_vka *p, char *m, size_t n) { (void)p; (void)m; (void)n; return 1; } double vka_ss_scale(const struct ss_vka *p) { (void)p; return 1; } void dm_gfx_ctl_env(const char *k, const char *v) { (void)k; (void)v; }
void vka_ss_load(const struct ss_vka *p) { (void)p; E(memcmp(G, C, N) ? "images-load-STALE" : "images-load"); }
void dm_guest_write_prepare(void *a, size_t n) { (void)a; (void)n; }
void *plat_map_at(uint64_t at, size_t n, int prot) { (void)at; (void)prot; return calloc(1, n); } int plat_main_stack(uint64_t *t, uint64_t *n) { *t = *n = 1; return 1; } void objmap_put(void *k, void *v) { (void)k; (void)v; }
// ---- the runs
#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n  events: %s\n  message: %s\n", __LINE__, #x, ev, m); return 1; } } while (0)
static int has(const char *a, const char *b) { const char *p = strstr(ev, a), *q = b ? strstr(ev, b) : p; return p && q && p <= q; }
static uint8_t *slurp(const char *p, long *n) { FILE *f = fopen(p, "rb"); if (!f) return NULL; fseek(f, 0, SEEK_END); *n = ftell(f); rewind(f); uint8_t *b = malloc((size_t)*n + 1); if (fread(b, 1, (size_t)*n, f) != (size_t)*n) *n = -1; fclose(f); return b; }
static int there(const char *p) { FILE *f = fopen(p, "rb"); if (f) fclose(f); return f != NULL; }
int main(int argc, char **argv) {
    char m[300] = "", tmp[1100]; const char *what = argv[1], *path = argv[2]; (void)argc; long n0, n1; snprintf(tmp, sizeof tmp, "%s.tmp", path);
#ifdef _WIN32
    _set_fmode(_O_BINARY); _putenv("DM_SAVESTATES=1");
#else
    setenv("DM_SAVESTATES", "1", 1);
#endif
#ifdef _WIN32
    G = VirtualAlloc((void *)0x5000000000, N, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
#else
    G = mmap((void *)0x5000000000, N, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
#endif
    if ((uintptr_t)G != 0x5000000000) { printf("no memory at the address\n"); return 1; }
    for (size_t i = 0; i < N; i++) G[i] = C[i] = (uint8_t)(i * 7 + i / 4096);
    if (!strcmp(what, "make")) { memcpy(WANT, G, N); CHECK(dm_state_save(path, m, sizeof m)); CHECK(!has("bring", NULL) && !has("send", NULL)); return 0; }   // (the standard app's build)
    if (!strcmp(what, "read")) { memcpy(WANT, G, N); memset(G, 1, N); memset(C, 2, N); CHECK(dm_state_load(path, m, sizeof m)); CHECK(!memcmp(G, WANT, N) && !memcmp(C, WANT, N)); return 0; }   // a state of another run
    // A state has what the GPU wrote, in pieces and at odd addresses
    gpu(5000, 90000, 0xa1); gpu(70000, 200000, 0xb2); gpu(N - 100, 100, 0xc3); memcpy(WANT, C, N); CHECK(memcmp(G, WANT, N));
    CHECK(dm_state_save(path, m, sizeof m)); CHECK(has("idle", "bring") && has("bring", "regions") && has("regions", "images-save") && !memcmp(G, WANT, N));
    uint8_t *f0 = slurp(path, &n0); CHECK(f0 && !memcmp(f0, "3DKSTATE", 8) && *(uint32_t *)(f0 + 8) == 8 && !there(tmp));
    // The game goes on; a write of the GPU's is still to be brought back when the state is loaded: it is not brought back over the state later
    memset(G + 300000, 0x11, 50000); memcpy(C + 300000, G + 300000, 50000); gpu(400000, 100000, 0xd4); ev[0] = 0;
    CHECK(dm_state_load(path, m, sizeof m)); CHECK(has("idle", "bring-load") && has("bring-load", "map-load") && has("map-load", "pools") && has("pools", "send ") && has("sent", "images-load ") && !strstr(ev, "STALE") && has("images-load ", "threads-load"));
    CHECK(!memcmp(G, WANT, N) && !memcmp(C, WANT, N) && sends > 0); { vkss_list l = {0}; CHECK(o_wrote(&l) && !l.n); }
    // A piece that cannot be read, half way: nothing is saved, the last state is the same file, what is to be brought back stays noted, and the next try has it all
    gpu(100000, 300000, 0xe5); memcpy(WANT, C, N); moves = 0; fail_at = 2; ev[0] = 0;
    CHECK(!dm_state_save(path, m, sizeof m)); CHECK(strstr(m, "could not be read") && moves == 3 && !has("regions", NULL) && !has("images-save", NULL) && has("resume", NULL) && !there(tmp));
    uint8_t *f1 = slurp(path, &n1); CHECK(f1 && n1 == n0 && !memcmp(f0, f1, (size_t)n0)); { vkss_list l = {0}; CHECK(o_wrote(&l) && l.n == 1 && l.v[0].lo == A(100000)); } CHECK(memcmp(G, WANT, N));
    // The same before a load: refused with the moment as it was
    moves = 0; ev[0] = 0; CHECK(!dm_state_load(path, m, sizeof m)); CHECK(!has("map-load", NULL) && !has("send", NULL) && has("resume", NULL) && !memcmp(C, WANT, N));
    fail_at = -1; char p2[1100]; snprintf(p2, sizeof p2, "%s2", path); CHECK(dm_state_save(p2, m, sizeof m) && !memcmp(G, WANT, N)); memset(G, 0, N); memset(C, 0, N); CHECK(dm_state_load(p2, m, sizeof m) && !memcmp(G, WANT, N) && !memcmp(C, WANT, N));
    // Work of the GPU that is not done, and writes nobody followed: refused, the last state as it was; a state still loads after the second
    gpu(0, 4096, 1); W[nw - 1].done = 0; CHECK(!dm_state_save(path, m, sizeof m) && !strcmp(m, "the GPU did not finish")); W[nw - 1].done = 1;
    lost = "a test"; ev[0] = 0; CHECK(!dm_state_save(path, m, sizeof m) && strstr(m, "cannot be saved yet") && !has("regions", NULL) && !there(tmp)); f1 = slurp(path, &n1); CHECK(f1 && n1 == n0 && !memcmp(f0, f1, (size_t)n0));
    CHECK(dm_state_load(path, m, sizeof m)); CHECK(!memcmp(G, C, N));
    return 0;
}
'''

# vka_ss_copy.h by itself: gaps, ranges given back, memory the GPU shares, a virtual pool's address
WALK_C = r'''
#include <assert.h>
#include <string.h>
#include "vka_ss_copy.h"
static uint64_t mv[64][3]; static int nm, brought; static vkss_run in[8]; static int nin, all = 1;
static const char *lost(void) { return NULL; }
static int wrote(vkss_list *l) { for (int i = 0; i < nin; i++) vkss_add(l, in[i].lo, in[i].hi); return all; }
// [0, 100) a copy; [100, 200) nothing; [200, 300) shared; [300, 400) a copy; [1000, 1100) a virtual pool's: 1000-1049 at 340, 1050-1099 unmapped
static int find(uint64_t a, uint64_t n, uint64_t *run, uint64_t *phys) {
    uint64_t e = a < 1000 ? (a / 100 + 1) * 100 : a < 1050 ? 1050 : 1100; *run = e - a < n ? e - a : n; *phys = a >= 1000 && a < 1050 ? a - 1000 + 340 : a;
    return a < 100 || (a >= 300 && a < 400) || (a >= 1000 && a < 1050) ? VKSS_COPY : a >= 200 && a < 300 ? VKSS_SHARED : VKSS_NONE;
}
static int move(uint64_t p, uint64_t n, int g) { mv[nm][0] = p; mv[nm][1] = n; mv[nm++][2] = (uint64_t)g; return 1; }
static void done(void) { brought++; }
static void segs(vkss_list *l) { vkss_add(l, 300, 400); vkss_add(l, 0, 100); }
int main(void) {
    vkss_ops o = {lost, wrote, find, move, done, segs, done}; uint64_t b; char m[200];
    in[0] = (vkss_run){350, 380}; in[1] = (vkss_run){10, 20}; in[2] = (vkss_run){15, 360}; in[3] = (vkss_run){7, 7}; in[4] = (vkss_run){1010, 1100}; nin = 5;
    assert(vkss_bring(&o, 1, &b, m, sizeof m) && nm == 3 && brought == 1 && b == 90 + 80 + 40);
    assert(mv[0][0] == 10 && mv[0][1] == 90 && mv[1][0] == 300 && mv[1][1] == 80 && mv[2][0] == 350 && mv[2][1] == 40 && !mv[0][2]);
    all = 0; nm = 0; assert(!vkss_bring(&o, 0, &b, m, sizeof m) && !nm && brought == 1);
    assert(vkss_send(&o, &b) && nm == 2 && b == 200 && mv[0][0] == 0 && mv[1][0] == 300 && mv[0][2] == 1 && brought == 2);
    return 0;
}
'''


class MaliSaveStates(unittest.TestCase):
    def build(self, d, name, src, *flags):
        exe = d / (name + '.exe')
        r = subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-w', f'-I{d / "inc"}', f'-I{d / "host"}', f'-I{MALI}', *flags, '-o', str(exe), *map(str, src), '-lpthread'], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return exe

    def go(self, exe, *a):
        r = subprocess.run([str(exe), *map(str, a)], capture_output=True, text=True, encoding='utf-8', timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
    def test_walk(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 'walk.c').write_text(WALK_C, encoding='utf-8'); self.go(self.build(d, 'walk', [d / 'walk.c'], '-UNDEBUG'))

    @unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
    def test_copy_mode_order(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 'host').mkdir(); (d / 'inc/sys').mkdir(parents=True); (d / 'third_party/lz4').mkdir(parents=True)
            for f in ('lz4.c', 'lz4.h'): shutil.copy(REPO / 'dm/third_party/lz4' / f, d / 'third_party/lz4' / f)
            c = read('dm/host/hle_savestate.c'); at = 'static uint64_t host_at(void) { return (uint64_t)(uintptr_t)__ehdr_start; }'
            self.assertIn(at, c)   # the one change: a PC program does not lie at the host's fixed address
            (d / 'host/hle_savestate.c').write_text(c.replace(at, 'static uint64_t host_at(void) { return HOST_AT; }'), encoding='utf-8')
            shutil.copy(REPO / 'dm/host/hle_savestate.h', d / 'host/hle_savestate.h')
            for p, s in (('host/dm.h', DM_H), ('host/hle.h', ''), ('host/hle_coop.h', ''), ('host/sim.c', SIM_C), ('inc/sys/mman.h', MMAN_H), ('inc/sys/statvfs.h', STATVFS_H), ('inc/dlfcn.h', DLFCN_H)):
                (d / p).write_text(s, encoding='utf-8')
            src = [d / 'host/hle_savestate.c', d / 'host/sim.c', d / 'third_party/lz4/lz4.c']
            mali = self.build(d, 'mali', src, '-DNX_SAVESTATES', '-DNX_VK_MALI'); std = self.build(d, 'std', src, '-DNX_SAVESTATES')
            self.go(mali, 'run', d / 'a.state')
            self.go(std, 'make', d / 'b.state'); self.go(mali, 'read', d / 'b.state')   # the format is the standard app's

    def test_hidden_unless_asked(self):
        j = 'android/app/src/main/java/dev/nxnative/android/'
        ss = read(j + 'SaveStates.java')
        self.assertIn('return BuildConfig.NX_GENERIC_HOST && (!"mali".equals(BuildConfig.NX_FLAVOR) || developer(c)); }', ss)
        self.assertIn('static boolean on(Context c, String titleId) { return available(c) && Prefs.saveStates(c, titleId)', ss)
        dev = ss[ss.index('private static boolean developer('):]; dev = dev[:dev.index('\n    }\n')]
        self.assertIn('boolean on = false;', dev); self.assertIn('l.equals("DM_MALI_SAVESTATES=1")', dev)
        for p in (REPO / 'android/app/src/main').rglob('*'):   # nothing else names it: no screen, asset or profile turns it on
            if p.suffix in ('.java', '.tsv', '.json', '.xml', '.txt') and p.name != 'SaveStates.java': self.assertNotIn('DM_MALI_SAVESTATES', p.read_text(encoding='utf-8', errors='replace'), str(p))
        self.assertIn('if (SaveStates.on(a, id)) rows.add(new GameMenu.Item("save-state"', read(j + 'InGamePanel.java'))

    def test_format_unchanged(self):
        c = read('dm/host/hle_savestate.c')
        self.assertIn('enum { VER = 8, HDR = 16384 };', c); self.assertIn('#define MAGIC8 "3DKSTATE"', c)
        self.assertIn('32-bit games', read('dm/host/hle_thread.c'))
        for m in re.finditer(r'^#ifdef NX_VK_MALI\b.*?^#endif', c, re.M | re.S): self.assertNotRegex(m[0], r'\bss_io|\bss_arr|hdr_t|fblk|\bVER\b')   # what the Mali app adds writes nothing into the file
        std, mali = (re.search(r'struct ss_vka \{[^}]*\};', read(f'dm/gfx/{t}/vka_tex.c'))[0] for t in ('vk_android', 'vk_android_mali'))
        self.assertEqual(std, mali)
        self.assertIn('atomic_store_explicit(&vka_gl_used, 1', (MALI / 'vka_gl.c').read_text(encoding='utf-8'))   # a game that draws with OpenGL is refused here too

    def test_engine_order(self):
        t = (MALI / 'vka_tex.c').read_text(encoding='utf-8')
        self.assertRegex(t, r'static int ss_wrote\(vkss_list \*l\) \{[^\n]*\n    gml_poll\(\);')
        for f in ('bring', 'send'): self.assertRegex(t, rf'int vka_ss_{f}\([^\n]*\n    if \(!V\.mali_staging\) return 1;')
        # Each write of the GPU's that the copy mode does not follow
        for f, n in (('vka_draw.c', 2), ('vka_tf.c', 2), ('vka_tex.c', 5), ('vka_mem.c', 1)): self.assertGreaterEqual((MALI / f).read_text(encoding='utf-8').count('vka_ss_untracked('), n, f)


if __name__ == '__main__': unittest.main()
