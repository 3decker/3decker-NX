// Save states (peanuts-docs/reference/savestates.md): the whole game as it stands, in a file, and back, in this run of the app or a later one of the same build.
// What a game is made of here, and who puts it back:
//   its memory (heap, mappings, module data, what the host lends it, an Unreal game's heap: hle_ueheap.c): this file, in compressed blocks; a load writes only the pages that differ, through dm_guest_write_prepare, so the
//     graphics layer sees a CPU write there and textures over unchanged pages stay as they are. Everything the memory can point to lies at the same address in every run: the
//     modules, the guest's address space, the thread blocks, the lent blocks and the host library itself (loader.c, thread.c, nxplace.c), so pointers need no translation;
//   its threads, waits and events: hle_thread.c dm_ss_*; its memory map: hle_svc.c; its open files: hle_fs.c;
//   the tables the graphics layer keeps beside the game's objects (descriptor pools, texture and sampler registrations, memory pools, program keys): hle_nvn.c, vka_tex.c, with the
//     texels of images the GPU has written, which are nowhere in guest memory;
//   its sound outputs, with the blocks they have yet to play: hle_audio.c; the audio renderer, which runs in guest memory on a thread of the host's: hle_audren.c. Its thread leaves for a load and is started again as it was entered.
// Objects of the host's that the game's memory refers to and that are not in a state (dm_ss_bound: movie decoders, some sound decoders and outputs): such a state loads only while they are still open
#ifdef NX_SAVESTATES
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include "dm.h"
#include "hle.h"
#include "hle_savestate.h"
#include "../third_party/lz4/lz4.h"
#include <sys/statvfs.h>
#include "hle_coop.h"
struct ss_threads; struct ss_map; struct ss_nvn; struct ss_vka; struct ss_fs; struct ss_ar; struct ss_rens;
const char *dm_ss_threads_refuse(void), *dm_ss_map_refuse(void); int dm_ss_fs_saving(char *why, size_t n); int vka_guest_enabled(void); extern _Atomic int vka_gl_used; extern int dm_jit_used, g_hook_pack;
int dm_ss_stop(uint64_t timeout_ns, char *why, size_t n); const char *dm_ss_stop_why(void); void dm_guest_resume_all(void); int dm_ss_busy(void);
struct ss_threads *dm_ss_threads_save(void); void dm_ss_threads_free(struct ss_threads *); int dm_ss_threads_fit(const struct ss_threads *, int, char *, size_t); void dm_ss_threads_load(const struct ss_threads *, int); void dm_ss_threads_io(ss_ar *, struct ss_threads **);
int dm_ss_hosts_bound(const struct ss_threads *); void dm_ss_hosts_begin(void); int dm_ss_hosts_left(void); void dm_ss_hosts_revive(void);
int dm_ss_regions(ss_range *r, int max); struct ss_map *dm_ss_map_save(void); void dm_ss_map_free(struct ss_map *); int dm_ss_map_fit(const struct ss_map *, char *, size_t); void dm_ss_map_load(const struct ss_map *); void dm_ss_map_io(ss_ar *, struct ss_map **); int dm_ss_modules(ss_mod *, int);
struct ss_fs *dm_ss_fs_save(void); void dm_ss_fs_free(struct ss_fs *); void dm_ss_fs_io(ss_ar *, struct ss_fs **); int dm_ss_fs_fit(struct ss_fs *, char *, size_t); void dm_ss_fs_load(struct ss_fs *, int); int dm_ss_fs_dirs(void);
void dm_ss_oe_nudge(int on); void dm_audren_hold(int on); int dm_audren_retire(void); void dm_audren_back(void);
struct ss_ar *dm_ss_audren_save(void); void dm_ss_audren_free(struct ss_ar *); void dm_ss_audren_io(ss_ar *, struct ss_ar **); int dm_ss_audren_open(const struct ss_ar *); void dm_ss_audren_load(const struct ss_ar *);
struct ss_rens *dm_ss_rens_save(void); void dm_ss_rens_free(struct ss_rens *); void dm_ss_rens_io(ss_ar *, struct ss_rens **); void dm_ss_rens_load(struct ss_rens *); int dm_audren_svc_quiet(void);   // hle_audren_svc.c
struct ss_aouts *dm_ss_aouts_save(void); void dm_ss_aouts_free(struct ss_aouts *); void dm_ss_aouts_io(ss_ar *, struct ss_aouts **); void dm_ss_aouts_load(const struct ss_aouts *); void dm_ss_aouts_hold(int on);
int dm_ss_movie_retire(void), dm_ss_movie_thread(void); void dm_ss_movie_back(int thr);
void dm_guest_clock_floor(uint64_t ns); int dm_objmap_get(void **kv, int max); void dm_objmap_drop_lent(void); uint64_t dm_nvn_frame_count(void);
#if PLAT_ANDROID
int dm_ss_ueheap_ranges(ss_range *r, int max); void dm_ss_ueheap_loaded(void); int dm_ue_heap_lost(void);   // hle_ueheap.c, hle_uemalloc.c
struct ss_nvn *nvn_ss_save(void); void nvn_ss_free(struct ss_nvn *); int nvn_ss_before(const struct ss_nvn *, char *, size_t); void nvn_ss_after(const struct ss_nvn *); void nvn_ss_io(ss_ar *, struct ss_nvn **); int nvn_ss_bound(const struct ss_nvn *); void nvn_ss_foreign(struct ss_nvn *, int); int nvn_ss_ranges(ss_range *, int);
struct ss_vka *vka_ss_save(void); void vka_ss_free(struct ss_vka *); void vka_ss_load(const struct ss_vka *); int vka_ss_idle(uint64_t ns); int vka_ss_fit(const struct ss_vka *, char *, size_t); double vka_ss_scale(const struct ss_vka *); void dm_gfx_ctl_env(const char *key, const char *val); void vka_ss_io(ss_ar *, struct ss_vka **);
#endif
#ifdef NX_VK_MALI   // 3DECKER-NX: where the GPU works on a copy of the game's memory (gfx/vk_android_mali vka_ss_copy.h): what it wrote brought back, the game's memory sent again. Both do nothing in the other mode
int vka_ss_bring(char *msg, size_t n, int strict); int vka_ss_send(void);
#endif
// ---------- Lent blocks: BIGS slots of 16 MB, then SMALLS of 64 KB ----------
#define LEND_AT 0x3fc0000000ull
#define LEND_BIG (16ull << 20)
#define LEND_SMALL (64ull << 10)
enum { BIGS = 8, SMALLS = 1792, LENDS = BIGS + SMALLS };
#define LEND_ALL (BIGS * LEND_BIG + SMALLS * LEND_SMALL)
static uint8_t *g_lend; static uint32_t g_lend_n[LENDS]; static pthread_mutex_t g_lend_mu = PTHREAD_MUTEX_INITIALIZER;
static size_t lend_off(int i) { return i < BIGS ? (size_t)i * LEND_BIG : BIGS * LEND_BIG + (size_t)(i - BIGS) * LEND_SMALL; }
static int lend_up(void) { if (!g_lend) g_lend = plat_map_at(LEND_AT, LEND_ALL, PROT_NONE); return g_lend != NULL; }
void *dm_lend(size_t n) {
    if (!n || n > LEND_BIG || !dm_ss_on() || dm_guest_ptr4) return NULL;
    n = (n + 16383) & ~(size_t)16383; void *p = NULL; pthread_mutex_lock(&g_lend_mu);
    for (int i = n <= LEND_SMALL ? BIGS : 0, e = n <= LEND_SMALL ? LENDS : BIGS; lend_up() && i < e && !p; i++) if (!g_lend_n[i]) { p = g_lend + lend_off(i); if (mprotect(p, n, PROT_READ | PROT_WRITE)) { p = NULL; break; } g_lend_n[i] = (uint32_t)n; }
    pthread_mutex_unlock(&g_lend_mu); return p;
}
int dm_lend_free(void *p) {
    uint8_t *b = p; if (!g_lend || b < g_lend || b >= g_lend + LEND_ALL) return 0;
    size_t o = (size_t)(b - g_lend); int i = o < BIGS * LEND_BIG ? (int)(o / LEND_BIG) : BIGS + (int)((o - BIGS * LEND_BIG) / LEND_SMALL); pthread_mutex_lock(&g_lend_mu);
    if (g_lend_n[i]) { madvise(b, g_lend_n[i], MADV_DONTNEED); mprotect(b, g_lend_n[i], PROT_NONE); g_lend_n[i] = 0; }
    pthread_mutex_unlock(&g_lend_mu); return 1;
}
static void lend_load(const uint32_t *want) {   // the blocks of a state; their contents follow with the rest
    if (!lend_up()) die("save state: no room for the lent blocks");
    for (int i = 0; i < LENDS; i++) if (want[i] != g_lend_n[i]) {
        uint8_t *b = g_lend + lend_off(i); size_t all = i < BIGS ? LEND_BIG : LEND_SMALL;
        if (want[i] > all || mprotect(b, all, PROT_NONE) || (want[i] && mprotect(b, want[i], PROT_READ | PROT_WRITE))) die("save state: a lent block could not be put back");
        g_lend_n[i] = want[i];
    }
}
// ---------- Objects of the host's the game's memory refers to ----------
enum { BOUNDS = 512 };
typedef struct { const void *p; uint64_t id; void (*drop)(void *); char what[24]; } bound_t;
static bound_t g_bd[BOUNDS]; static int g_nbd, g_bd_lost; static uint64_t g_bdid; static pthread_mutex_t g_bd_mu = PTHREAD_MUTEX_INITIALIZER;
void dm_ss_bound(const void *p, const char *what) {
    if (!dm_ss_on()) return;
    pthread_mutex_lock(&g_bd_mu);
    if (!what) { for (int i = 0; i < g_nbd; i++) if (g_bd[i].p == p) { g_bd[i] = g_bd[--g_nbd]; break; } }
    else if (g_nbd == BOUNDS) g_bd_lost = 1;
    else { g_bd[g_nbd] = (bound_t){.p = p, .id = ++g_bdid}; snprintf(g_bd[g_nbd++].what, sizeof g_bd[0].what, "%s", what); }
    pthread_mutex_unlock(&g_bd_mu);
}
void dm_ss_droppable(const void *p, void (*drop)(void *)) { if (!dm_ss_on()) return; pthread_mutex_lock(&g_bd_mu); for (int i = 0; i < g_nbd; i++) if (g_bd[i].p == p) g_bd[i].drop = drop; pthread_mutex_unlock(&g_bd_mu); }
static int regions(ss_range *r, int max) {   // the game's memory and the lent blocks
    int n = dm_ss_regions(r, max), u; if (n < 0) return n;
    if ((u = dm_ss_ueheap_ranges(r + n, max - n)) < 0) return u;
    n += u; if ((u = nvn_ss_ranges(r + n, max - n)) < 0) return u;   // the command memory lent to the game
    n += u;
    for (int i = 0; i < LENDS; i++) if (g_lend_n[i]) { if (n >= max) return -1; r[n++] = (ss_range){(uintptr_t)g_lend + lend_off(i), g_lend_n[i]}; }
    return n;
}
// ---------- The memory, in blocks ----------
#define BLK (256u << 10)
#define PG 4096u
enum { WORKERS = 6, MAXR = 32768, MODS = 16 };
typedef struct { uint64_t off; uint32_t n; uint32_t pad; } fblk;   // n 0: all zero; as long as the block: as it is; else LZ4. off: where in the file
// The file: this header (a page), the blocks of memory, the rest (parts()). It is written last, so a file with it is whole
typedef struct {
    char magic[8]; uint32_t ver, size; uint64_t host, run, clock, wall, rest, restn, raw, packed; char title[32], bound[96];
    int nmod, nr; uint64_t nb; ss_mod mod[MODS];
} hdr_t;
#define MAGIC8 "3DKSTATE"
enum { VER = 9, HDR = 16384 };
_Static_assert(sizeof(hdr_t) <= HDR, "header");
typedef struct {
    int fd; hdr_t h; ss_range *r; fblk *b; uint32_t lend[LENDS]; int nom, nbd, mthr; void **om; bound_t *bd;
    struct ss_threads *th; struct ss_map *map; struct ss_nvn *nvn; struct ss_vka *vka; struct ss_fs *fs; struct ss_ar *ar; struct ss_rens *rn; struct ss_aouts *ao; int nkv; uint8_t *kv;
} state_t;
// ---------- Host variables carried as they are (DM_SS_KEEP) ----------
static struct { const char *name; void *p; size_t n; } g_kv[96]; static int g_nkv; static void (*g_after[16])(int); static int g_nafter;   // filled by constructors, before any thread
void dm_ss_keep(const char *name, void *p, size_t n) { if (g_nkv < 96) { g_kv[g_nkv].name = name; g_kv[g_nkv].p = p; g_kv[g_nkv++].n = n; } else LOG("[RED] save state: no room to carry %s", name); }
static void (*g_before[8])(void); static int g_nbefore; void dm_ss_before(void (*f)(void)) { if (g_nbefore < 8) g_before[g_nbefore++] = f; }
void dm_ss_after(void (*f)(int)) { if (g_nafter < 16) g_after[g_nafter++] = f; }
static int kv_size(void) { size_t n = 0; for (int i = 0; i < g_nkv; i++) n += g_kv[i].n; return (int)n; }
static void kv_copy(uint8_t *b, int load) { for (int i = 0; i < g_nkv; b += g_kv[i++].n) load ? memcpy(g_kv[i].p, b, g_kv[i].n) : memcpy(b, g_kv[i].p, g_kv[i].n); }
static pthread_mutex_t g_st_mu = PTHREAD_MUTEX_INITIALIZER; static struct ss_threads *g_taken;   // the threads of the last load: they take their state up from it by themselves
static _Atomic int g_prog = -1;
int dm_state_progress(void) { return atomic_load(&g_prog); }
typedef struct { state_t *s; int load, p0, p1; _Atomic size_t next, pages; _Atomic uint64_t at; _Atomic int bad; } job_t;   // bad: an errno
static int blk_where(const state_t *s, size_t i, uint8_t **p, uint32_t *n) {
    for (int k = 0; k < s->h.nr; k++) { size_t c = (s->r[k].n + BLK - 1) / BLK; if (i < c) { size_t o = i * BLK; *p = (uint8_t *)s->r[k].a + o; *n = s->r[k].n - o < BLK ? (uint32_t)(s->r[k].n - o) : BLK; return 1; } i -= c; }
    return 0;
}
static int all_zero(const uint8_t *p, uint32_t n) { const uint64_t *q = (const uint64_t *)p; for (uint32_t i = 0; i + 8 <= n / 8; i += 8) if (q[i] | q[i + 1] | q[i + 2] | q[i + 3] | q[i + 4] | q[i + 5] | q[i + 6] | q[i + 7]) return 0; return 1; }
static int io_all(int fd, void *p, size_t n, uint64_t at, int wr) {   // 0: done; else an errno
    for (size_t o = 0; o < n; ) { ssize_t k = wr ? pwrite(fd, (uint8_t *)p + o, n - o, (off_t)(at + o)) : pread(fd, (uint8_t *)p + o, n - o, (off_t)(at + o)); if (k < 0 && errno == EINTR) continue; if (k <= 0) return k < 0 ? errno : wr ? ENOSPC : EIO; o += (size_t)k; }
    return 0;
}
void dm_guest_write_prepare(void *a, size_t n);
static void *work(void *arg) {
    job_t *j = arg; state_t *s = j->s; uint8_t *tmp = malloc(LZ4_COMPRESSBOUND(BLK)), *cp = malloc(BLK); void *lz = malloc((size_t)LZ4_sizeofState()); size_t i; int e;
    if (!tmp || !cp || !lz) atomic_store(&j->bad, ENOMEM);
    while (!atomic_load(&j->bad) && (i = atomic_fetch_add(&j->next, 1)) < s->h.nb) {
        uint8_t *p; uint32_t n; fblk *b = &s->b[i]; if (!blk_where(s, i, &p, &n)) { atomic_store(&j->bad, EIO); break; }
        if (!(i & 63)) atomic_store(&g_prog, j->p0 + (int)((uint64_t)(j->p1 - j->p0) * i / s->h.nb));
        if (!j->load) {
            memcpy(cp, p, n);   // one read of guest memory (placed Vulkan memory may be slow to read)
            if (all_zero(cp, n)) { b->n = 0; continue; }
            int c = LZ4_compress_fast_extState(lz, (const char *)cp, (char *)tmp, (int)n, (int)LZ4_COMPRESSBOUND(BLK), 4); uint8_t *src = tmp;
            if (c <= 0 || (uint32_t)c >= n - n / 16) { c = (int)n; src = cp; }
            b->off = atomic_fetch_add(&j->at, (uint64_t)c); b->n = (uint32_t)c; if ((e = io_all(s->fd, src, (size_t)c, b->off, 1))) atomic_store(&j->bad, e);
            continue;
        }
        const uint8_t *want = tmp;
        if (!b->n) memset(tmp, 0, n); else if (b->n > n || (e = io_all(s->fd, cp, b->n, b->off, 0))) { atomic_store(&j->bad, EIO); break; }
        else if (b->n == n) want = cp; else if (LZ4_decompress_safe((const char *)cp, (char *)tmp, (int)b->n, (int)n) != (int)n) { atomic_store(&j->bad, EIO); break; }
        if (j->load == 2) continue;   // only whether it can be read
        for (uint32_t o = 0; o < n; ) {
            if (!memcmp(p + o, want + o, PG)) { o += PG; continue; }
            uint32_t q = o + PG; while (q < n && memcmp(p + q, want + q, PG)) q += PG;
            dm_guest_write_prepare(p + o, q - o); memcpy(p + o, want + o, q - o); atomic_fetch_add(&j->pages, (q - o) / PG); o = q;
        }
    }
    free(tmp); free(cp); free(lz); return NULL;
}
static int crew(void *(*fn)(void *), void *j) { pthread_t t[WORKERS]; int ok[WORKERS], any = 0; for (int i = 0; i < WORKERS; i++) ok[i] = !pthread_create(&t[i], NULL, fn, j); for (int i = 0; i < WORKERS; i++) if (ok[i]) { pthread_join(t[i], NULL); any = 1; } if (!any) fn(j); return 1; }
// ---------- Packs: bytes in compressed blocks, in memory (the images' texels: vka_tex.c) ----------
typedef struct ss_blk blk_t;
typedef struct { const uint8_t *src; uint8_t *dst; ss_blob *o; _Atomic size_t next, bytes; _Atomic int bad; } pjob_t;
static void *pwork(void *arg) {
    pjob_t *j = arg; ss_blob *o = j->o; uint8_t *tmp = malloc(LZ4_COMPRESSBOUND(BLK)), *cp = malloc(BLK); void *lz = malloc((size_t)LZ4_sizeofState()); size_t i;
    if (!tmp || !cp || !lz) atomic_store(&j->bad, 1);
    while (!atomic_load(&j->bad) && (i = atomic_fetch_add(&j->next, 1)) < o->nb) {
        blk_t *b = &o->b[i]; size_t at = i * BLK; uint32_t n = o->n - at < BLK ? (uint32_t)(o->n - at) : BLK;
        if (j->dst) {
            if (!b->n) memset(j->dst + at, 0, n); else if (b->n == n) memcpy(j->dst + at, b->d, n);
            else if (LZ4_decompress_safe((const char *)b->d, (char *)j->dst + at, (int)b->n, (int)n) != (int)n) atomic_store(&j->bad, 1);
            continue;
        }
        memcpy(cp, j->src + at, n); if (!(n & 63) && all_zero(cp, n)) continue;
        int c = LZ4_compress_fast_extState(lz, (const char *)cp, (char *)tmp, (int)n, (int)LZ4_COMPRESSBOUND(BLK), 4); const uint8_t *src = tmp;
        if (c <= 0 || (uint32_t)c >= n - n / 16) { c = (int)n; src = cp; }
        if (!(b->d = malloc((size_t)c))) { atomic_store(&j->bad, 1); break; }
        memcpy(b->d, src, (size_t)c); b->n = (uint32_t)c; atomic_fetch_add(&j->bytes, (size_t)c);
    }
    free(tmp); free(cp); free(lz); return NULL;
}
int dm_ss_pack(const uint8_t *src, size_t n, ss_blob *o) {
    *o = (ss_blob){.n = n, .nb = (n + BLK - 1) / BLK}; if (!(o->b = calloc(o->nb + 1, sizeof *o->b))) return 0;
    pjob_t j = {.src = src, .o = o}; crew(pwork, &j); o->bytes = atomic_load(&j.bytes); return !atomic_load(&j.bad);
}
int dm_ss_unpack(const ss_blob *o, uint8_t *dst) { pjob_t j = {.dst = dst, .o = (ss_blob *)o}; crew(pwork, &j); return !atomic_load(&j.bad); }
void dm_ss_pack_free(ss_blob *o) { for (size_t i = 0; o->b && i < o->nb; i++) free(o->b[i].d); free(o->b); o->b = NULL; o->nb = 0; }
void dm_ss_pack_io(ss_ar *a, ss_blob *o) {
    ss_io(a, &o->n, sizeof o->n); ss_io(a, &o->nb, sizeof o->nb); ss_io(a, &o->bytes, sizeof o->bytes);
    if (a->rd) { o->b = NULL; if (a->bad || o->nb != (o->n + BLK - 1) / BLK || !(o->b = calloc(o->nb + 1, sizeof *o->b))) { a->bad = 1; o->nb = 0; return; } }
    for (size_t i = 0; i < o->nb && !a->bad; i++) { blk_t *b = &o->b[i]; ss_io(a, &b->n, sizeof b->n); if (a->bad || b->n > BLK) { a->bad = 1; b->n = 0; return; } if (b->n) ss_arr(a, &b->d, b->n); }
}
// ---------- A state ----------
static void state_free(state_t *s) {
    if (!s) return;
    if (s->fd > 0) close(s->fd);
    free(s->r); free(s->b); free(s->om); free(s->bd); dm_ss_threads_free(s->th); dm_ss_map_free(s->map); nvn_ss_free(s->nvn); vka_ss_free(s->vka); dm_ss_fs_free(s->fs); dm_ss_audren_free(s->ar); dm_ss_rens_free(s->rn); dm_ss_aouts_free(s->ao); free(s->kv); free(s);
}
static void parts(ss_ar *a, state_t *s) {   // everything behind the memory, read and written in this order
    uint32_t m = 0x53535331;
#define MARK() do { uint32_t v = ++m; ss_io(a, &v, 4); if (v != m) a->bad = 1; } while (0)
    ss_arr(a, &s->r, (size_t)s->h.nr * sizeof *s->r); ss_arr(a, &s->b, (size_t)s->h.nb * sizeof *s->b); ss_io(a, s->lend, sizeof s->lend); MARK();
    ss_io(a, &s->nom, 4); ss_arr(a, &s->om, (size_t)s->nom * 2 * sizeof *s->om); ss_io(a, &s->nbd, 4); ss_arr(a, &s->bd, (size_t)s->nbd * sizeof *s->bd); ss_io(a, &s->mthr, 4); MARK();
    ss_io(a, &s->nkv, 4); if (s->nkv != kv_size()) a->bad = 1; ss_arr(a, &s->kv, (size_t)s->nkv); MARK();
    dm_ss_threads_io(a, &s->th); MARK(); dm_ss_map_io(a, &s->map); MARK(); dm_ss_fs_io(a, &s->fs); MARK(); dm_ss_audren_io(a, &s->ar); MARK(); dm_ss_rens_io(a, &s->rn); MARK(); dm_ss_aouts_io(a, &s->ao); MARK(); nvn_ss_io(a, &s->nvn); MARK(); vka_ss_io(a, &s->vka); MARK();
#undef MARK
}
#define HOST_AT 0x3e00000000ull   // nxplace.c
extern const uint8_t __ehdr_start[] __attribute__((visibility("hidden")));
static uint64_t host_at(void) { return (uint64_t)(uintptr_t)__ehdr_start; }
static uint64_t host_id(void) {   // this build of the host, where it lies: the game's memory holds addresses of it
    static uint64_t h; if (h) return h;
#if defined(__ANDROID__)
    extern const uint8_t __ehdr_start[] __attribute__((visibility("hidden"))); const uint8_t *e = __ehdr_start; uint64_t x = 0x9e3779b97f4a7c15ull ^ (uint64_t)(uintptr_t)e;   // (read by hand: dm.h and <elf.h> do not go together)
    for (int i = 0, n = *(const uint16_t *)(e + 56); i < n; i++) { const uint8_t *p = e + *(const uint64_t *)(e + 32) + (size_t)i * 56; if (*(const uint32_t *)p != 1 || !(*(const uint32_t *)(p + 4) & 1)) continue;   // the code
        const uint64_t *q = (const uint64_t *)(e + *(const uint64_t *)(p + 16)); for (size_t w = 0; w < *(const uint64_t *)(p + 32) / 8; w++) { x = (x ^ q[w]) * 0xff51afd7ed558ccdull; x ^= x >> 32; } }
    h = x | 1;
#else
    h = 1;
#endif
    return h;
}
static uint64_t run_id(void) { static uint64_t r; if (!r) { struct timespec t; clock_gettime(CLOCK_REALTIME, &t); r = ((uint64_t)t.tv_sec << 30 ^ (uint64_t)t.tv_nsec ^ (uint64_t)getpid() << 44) | 1; } return r; }
static void head(hdr_t *h) {
    memset(h, 0, sizeof *h); memcpy(h->magic, MAGIC8, 8); h->ver = VER; h->size = sizeof *h; h->host = host_id(); h->run = run_id(); snprintf(h->title, sizeof h->title, "%s", DM_GAME_ID); h->nmod = dm_ss_modules(h->mod, MODS);
}
// Every game thread at a place it can be put back to, the audio renderers between two blocks, the GPU and the replay done with all that was submitted. 0: not, msg
static int hold(uint64_t timeout_ns, char *msg, size_t n) {
    uint64_t t0 = now_ns();
    do {
        dm_ss_oe_nudge(1); dm_audren_hold(1); dm_ss_aouts_hold(1);
        if (!dm_ss_stop(60000000ull, msg, n)) {
            if (dm_ss_fs_dirs() && now_ns() - t0 < timeout_ns / 4) snprintf(msg, n, "the game is reading a folder");   // (a folder it never closes does not count)
            else if (dm_ss_fs_saving(msg, n)) ;   // the game's own save is never caught half written
            else if (!dm_audren_svc_quiet()) snprintf(msg, n, "the sound did not stop");
            else if (vka_ss_idle(400000000ull)) { dm_ss_oe_nudge(0); return 1; }
            else snprintf(msg, n, "the GPU did not finish");
            dm_guest_resume_all();
        }
        dm_ss_oe_nudge(0); dm_audren_hold(0); dm_ss_aouts_hold(0); struct timespec ts = {0, 12000000 + (long)(now_ns() % 9000000)}; nanosleep(&ts, 0);   // the sound's 5 ms rounds go on in between, each time for another while
        if (strstr(msg, "cannot be saved yet")) return 0;   // 3DECKER-NX: another try finds the same
    } while (now_ns() - t0 < timeout_ns);
    if (*dm_ss_stop_why()) LOG("save state: no moment to stop in %.1f s; at the last try: %s", (double)(now_ns() - t0) / 1e9, dm_ss_stop_why());
    return 0;
}
static void let_go(void) { dm_guest_resume_all(); dm_audren_hold(0); dm_ss_aouts_hold(0); }
static int settled(char *msg, size_t n) {   // every thread has taken up the state loaded last
    for (int i = 0; i < 200 && dm_ss_busy(); i++) { struct timespec ts = {0, 5000000}; nanosleep(&ts, 0); }
    if (dm_ss_busy()) { snprintf(msg, n, "the last load is still settling"); return 0; }
    dm_ss_threads_free(g_taken); g_taken = NULL; return 1;
}
// 3DECKER-NX: a room of ours or one we joined: the other phone would go on in another moment. The node alone says nothing: a game with local play has it from its start (DM_COOP=auto), alone too
static int coop_room_open(void) {
#if NX_COOP_VENDOR
    coop_node *n = dm_coop_node_made(); if (!n) return 0;
    int st = coop_ldn_state(n); return st >= COOP_LS_AP && st <= COOP_LS_STATION_CONNECTED;
#else
    return 0;
#endif
}
// 3DECKER-NX: games and moments a state cannot hold are refused before anything is touched. 0: refused, msg
static int allowed(char *msg, size_t n) {
    const char *w = !dm_ss_on() ? "save states are off: turn them on in the settings and start the game again" : dm_ss_threads_refuse();
    if (!w) w = dm_ss_map_refuse();
    if (!w && dm_jit_used) w = "this game makes code while it runs, and that cannot be saved yet";
    if (!w && g_hook_pack) w = "this game runs with a code mod, and that cannot be saved yet";
    if (!w && vka_guest_enabled()) w = "this game draws with Vulkan by itself, and that cannot be saved yet";
    if (!w && atomic_load(&vka_gl_used)) w = "this game draws with OpenGL, and that cannot be saved yet";
    if (!w && coop_room_open()) w = "not while playing with others";
    uint64_t top = 0, sz = 0;
    if (!w && (!plat_main_stack(&top, &sz) || host_at() != HOST_AT)) w = "the phone did not give the game its fixed place in memory: close the app and start the game again";
    if (w) snprintf(msg, n, "%s", w);
    return !w;
}
int dm_state_save(const char *path, char *msg, size_t n) {
    pthread_mutex_lock(&g_st_mu); atomic_store(&g_prog, 0); int ok = 0, held = 0; state_t *s = calloc(1, sizeof *s); uint64_t t0 = now_ns(), t1 = 0, t2 = 0; char tmp[1200]; snprintf(tmp, sizeof tmp, "%s.tmp", path); msg[0] = 0;
    if (!s) { snprintf(msg, n, "there is not enough memory"); goto out; }
    if (!allowed(msg, n)) goto out;
    if (dm_ue_heap_lost()) { snprintf(msg, n, "part of this game's memory is out of reach"); goto out; }
    if (!settled(msg, n)) goto out;
    head(&s->h); s->fd = open(tmp, O_RDWR | O_CREAT | O_TRUNC | O_CLOEXEC, 0644); if (s->fd < 0) { snprintf(msg, n, "the file cannot be written (%s)", strerror(errno)); goto out; }
    if (!hold(4000000000ull, msg, n)) goto out;
    held = 1; t1 = now_ns(); s->h.clock = guest_ns(); s->h.wall = (uint64_t)time(NULL);
#ifdef NX_VK_MALI
    if (!vka_ss_bring(msg, n, 1)) goto out;   // (before the memory is read: a state without what the GPU wrote would be no state)
#endif
    s->r = malloc(MAXR * sizeof *s->r); s->h.nr = s->r ? regions(s->r, MAXR) : -1; memcpy(s->lend, g_lend_n, sizeof s->lend); for (int i = 0; i < s->h.nr; i++) { s->h.nb += (s->r[i].n + BLK - 1) / BLK; s->h.raw += s->r[i].n; }
    { struct statvfs v; uint64_t need = s->h.raw / 2 + (256ull << 20);   // (what is written is usually well below half; running out later is caught too: the file is a temporary one)
      if (!fstatvfs(s->fd, &v) && (uint64_t)v.f_bavail * v.f_frsize < need) { snprintf(msg, n, "there is not enough storage: about %llu MB must be free", (unsigned long long)(need >> 20)); goto out; } }
    s->b = s->h.nr > 0 ? calloc(s->h.nb + 1, sizeof *s->b) : NULL; s->om = malloc(LENDS * 2 * sizeof *s->om);
    pthread_mutex_lock(&g_bd_mu); s->nbd = g_nbd; if ((s->bd = malloc((size_t)g_nbd * sizeof *s->bd + 1))) memcpy(s->bd, g_bd, (size_t)g_nbd * sizeof *s->bd); pthread_mutex_unlock(&g_bd_mu);
    if (s->om) s->nom = dm_objmap_get(s->om, LENDS);
    for (int i = 0; i < g_nbefore; i++) g_before[i]();
    s->nkv = kv_size(); if ((s->kv = malloc((size_t)s->nkv + 1))) kv_copy(s->kv, 0);
    s->mthr = dm_ss_movie_thread(); s->th = dm_ss_threads_save(); s->map = dm_ss_map_save(); s->fs = dm_ss_fs_save(); s->ar = dm_ss_audren_save(); s->rn = dm_ss_rens_save(); s->ao = dm_ss_aouts_save(); s->nvn = nvn_ss_save(); s->vka = vka_ss_save();
    if (!s->b || !s->kv || !s->om || !s->bd || !s->th || !s->map || !s->fs || !s->ar || !s->rn || !s->ao || !s->nvn || !s->vka) { snprintf(msg, n, "there is not enough memory (%d ranges)", s->h.nr); goto out; }
    job_t j = {.s = s, .p0 = 0, .p1 = 85}; atomic_store(&j.at, HDR); crew(work, &j);
    let_go(); held = 0; t2 = now_ns();
    if (atomic_load(&j.bad)) { snprintf(msg, n, atomic_load(&j.bad) == ENOSPC ? "there is not enough storage" : "the file cannot be written (%s)", strerror(atomic_load(&j.bad))); goto out; }
    if (s->nbd) snprintf(s->h.bound, sizeof s->h.bound, "%s was open", s->bd[0].what); else if (nvn_ss_bound(s->nvn)) snprintf(s->h.bound, sizeof s->h.bound, "the game's graphics were using memory only this run has"); else if (dm_ss_hosts_bound(s->th)) snprintf(s->h.bound, sizeof s->h.bound, "a player of the host's was running");
    s->h.rest = (atomic_load(&j.at) + 4095) & ~4095ull;
    { int fd2 = dup(s->fd); ss_ar a = {.f = fd2 < 0 ? NULL : fdopen(fd2, "r+")}; if (!a.f || fseeko(a.f, (off_t)s->h.rest, SEEK_SET)) a.bad = 1; else { setvbuf(a.f, NULL, _IOFBF, 1 << 20); parts(&a, s); s->h.restn = (uint64_t)ftello(a.f) - s->h.rest; if (fflush(a.f)) a.bad = 1; } if (a.f) fclose(a.f); else if (fd2 >= 0) close(fd2);
      atomic_store(&g_prog, 92); if (a.bad) { snprintf(msg, n, errno == ENOSPC ? "there is not enough storage" : "the file cannot be written"); goto out; } }
    s->h.packed = s->h.rest + s->h.restn;
    if (io_all(s->fd, &s->h, sizeof s->h, 0, 1) || fsync(s->fd) || rename(tmp, path)) { snprintf(msg, n, "the file cannot be written (%s)", strerror(errno)); goto out; }
    ok = 1; snprintf(msg, n, "saved: %llu MB of %llu MB, the game stood for %.2f s", (unsigned long long)s->h.packed >> 20, (unsigned long long)s->h.raw >> 20, (double)(t2 - t1) / 1e9);
    LOG("save state: %s (%d ranges, threads stopped after %.0f ms, written after %.2f s)%s%s", msg, s->h.nr, (double)(t1 - t0) / 1e6, (double)(now_ns() - t0) / 1e9, s->h.bound[0] ? "; only for this run of the app: " : "", s->h.bound);
out:
    if (held) let_go();
    if (!ok) { LOG("[RED] save state: not saved: %s", msg); unlink(tmp); }
    state_free(s); atomic_store(&g_prog, -1); pthread_mutex_unlock(&g_st_mu); return ok;
}
static int bounds_fit(const state_t *s, char *msg, size_t n) {   // held: the same host objects are open
    const char *w = NULL; pthread_mutex_lock(&g_bd_mu);
    for (int i = 0; i < s->nbd && !w; i++) { int f = 0; for (int k = 0; k < g_nbd; k++) f |= g_bd[k].p == s->bd[i].p && g_bd[k].id == s->bd[i].id; if (!f) w = s->bd[i].what; }
    for (int k = 0; k < g_nbd && !w; k++) { int f = 0; for (int i = 0; i < s->nbd; i++) f |= g_bd[k].p == s->bd[i].p && g_bd[k].id == s->bd[i].id; if (!f && !g_bd[k].drop) w = g_bd[k].what; }
    if (w) snprintf(msg, n, "%s was opened or closed since: try again after it", w);
    pthread_mutex_unlock(&g_bd_mu); return !w;
}
static void bounds_drop(const state_t *s) {   // the ones this run has and the state does not: closed
    for (int gone = 0;; gone++) {
        bound_t b = {0}; pthread_mutex_lock(&g_bd_mu);
        for (int k = 0; k < g_nbd && !b.p; k++) { int f = 0; for (int i = 0; i < s->nbd; i++) f |= g_bd[k].p == s->bd[i].p && g_bd[k].id == s->bd[i].id; if (!f) { b = g_bd[k]; g_bd[k] = g_bd[--g_nbd]; } }
        pthread_mutex_unlock(&g_bd_mu);
        if (!b.p) { if (gone) LOG("save state: %d movie decoders and sound outputs of the moment were closed", gone); return; }
        b.drop((void *)b.p);
    }
}
int dm_state_load(const char *path, char *msg, size_t n) {
    pthread_mutex_lock(&g_st_mu); atomic_store(&g_prog, 0); int ok = 0, left = 0, held = 0; state_t *s = calloc(1, sizeof *s); uint64_t t0 = now_ns(); hdr_t me; head(&me); struct stat sb; msg[0] = 0;
    if (!s) { snprintf(msg, n, "there is not enough memory"); goto out; }
    s->fd = open(path, O_RDONLY | O_CLOEXEC); if (s->fd < 0) { snprintf(msg, n, "there is no saved state"); goto out; }
    const hdr_t *h = &s->h;
    if (io_all(s->fd, &s->h, sizeof s->h, 0, 0) || memcmp(h->magic, MAGIC8, 8) || h->size != sizeof *h || fstat(s->fd, &sb) || (uint64_t)sb.st_size < h->rest + h->restn || h->nr <= 0 || h->nr > MAXR) { snprintf(msg, n, "the file is not a whole state"); goto out; }
    if (h->ver != VER || h->host != me.host) { snprintf(msg, n, "it was made with another version of the app"); goto out; }
    if (strcmp(h->title, me.title)) { snprintf(msg, n, "it is of another game"); goto out; }
    if (h->nmod != me.nmod || memcmp(h->mod, me.mod, sizeof me.mod)) { snprintf(msg, n, "it was made with another version of the game, or other mods"); goto out; }
    int foreign = h->run != me.run;
    if (!allowed(msg, n)) goto out;
    if (foreign && h->bound[0]) { snprintf(msg, n, "it only loads in the run it was made in: %s", h->bound); goto out; }
    if (foreign && dm_nvn_frame_count() < 60) { snprintf(msg, n, "the game is still starting"); goto out; }
    if (!settled(msg, n)) goto out;
    { ss_ar a = {.f = fopen(path, "r"), .rd = 1}; if (!a.f || fseeko(a.f, (off_t)h->rest, SEEK_SET)) a.bad = 1; else { setvbuf(a.f, NULL, _IOFBF, 1 << 20); parts(&a, s); } if (a.f) fclose(a.f); if (a.bad) { snprintf(msg, n, "the file cannot be read"); goto out; } }
    // 3DECKER-NX: a state made at another resolution scale: the running game goes to that one first, as a live change does (vka_rs_live). The scale also changes by itself when the phone is
    // hot, and the player was told to set one they could not. What follows it later (the panel, the heat) goes on as ever
    if (!vka_ss_fit(s->vka, msg, n)) {
        char v[16]; snprintf(v, sizeof v, "%g", vka_ss_scale(s->vka)); LOG("save state: the state is of resolution scale %s: changing to it", v); dm_gfx_ctl_env("DM_RES_SCALE", v);
        for (int i = 0; i < 300 && !vka_ss_fit(s->vka, msg, n); i++) { struct timespec ts = {0, 10000000}; nanosleep(&ts, 0); }
        if (!vka_ss_fit(s->vka, msg, n)) goto out;
        msg[0] = 0; for (uint64_t f = dm_nvn_frame_count() + 4, i = 0; i < 100 && dm_nvn_frame_count() < f; i++) { struct timespec ts = {0, 10000000}; nanosleep(&ts, 0); }
    }
    atomic_store(&g_prog, 8);
    if (foreign) { job_t v = {.s = s, .load = 2, .p0 = 8, .p1 = 40}; crew(work, &v); if (atomic_load(&v.bad)) { snprintf(msg, n, "the file is damaged"); goto out; } }   // (it also brings the file into memory, so the game stands for less long)
    dm_ss_hosts_begin(); { int want = dm_audren_retire() + dm_ss_movie_retire(); left = 1; for (int i = 0; i < 400 && dm_ss_hosts_left() < want; i++) { struct timespec ts = {0, 5000000}; nanosleep(&ts, 0); } if (dm_ss_hosts_left() < want) { snprintf(msg, n, "the sound did not stop"); goto out; } }
    if (!hold(4000000000ull, msg, n)) goto out;
    held = 1; uint64_t t1 = now_ns(); nvn_ss_foreign(s->nvn, foreign);
#ifdef NX_VK_MALI
    if (!vka_ss_bring(msg, n, 0)) goto out;   // (nothing of the moment is brought back later, over the state's memory)
#endif
    if (!bounds_fit(s, msg, n) || !dm_ss_threads_fit(s->th, foreign, msg, n) || !dm_ss_map_fit(s->map, msg, n) || !dm_ss_fs_fit(s->fs, msg, n) || !vka_ss_fit(s->vka, msg, n) || !nvn_ss_before(s->nvn, msg, n)) goto out;
    // From here on it is the state's, whole, or nothing sensible could go on
    uint8_t page[0x40]; if (dm_fps_state) memcpy(page, dm_fps_state, sizeof page);   // the player's frame rate and scale settings stay as they are now (loader.c)
    bounds_drop(s); dm_ss_aouts_load(s->ao); dm_objmap_drop_lent(); lend_load(s->lend); dm_ss_map_load(s->map);
    job_t j = {.s = s, .load = 1, .p0 = foreign ? 40 : 8, .p1 = 90}; crew(work, &j); if (atomic_load(&j.bad)) die("save state: the saved memory could not be read back");
    dm_ss_ueheap_loaded();
    for (int i = 0; i < s->nom; i++) objmap_put(s->om[i * 2], s->om[i * 2 + 1]);
    if (foreign) dm_guest_clock_floor(h->clock);
    nvn_ss_after(s->nvn); atomic_store(&g_prog, 92);
#ifdef NX_VK_MALI
    if (!vka_ss_send()) die("save state: the memory could not be given to the graphics chip");   // (the pools are the state's; before the images, some of which are read from it)
#endif
    vka_ss_load(s->vka); atomic_store(&g_prog, 98); dm_ss_fs_load(s->fs, foreign); dm_ss_audren_load(s->ar); dm_ss_rens_load(s->rn); dm_ss_movie_back(s->mthr); dm_ss_threads_load(s->th, foreign); g_taken = s->th; s->th = NULL;
    if (dm_fps_state) memcpy(dm_fps_state, page, sizeof page);
    kv_copy(s->kv, 1); for (int i = 0; i < g_nafter; i++) g_after[i](foreign);
    uint64_t t2 = now_ns(); let_go(); held = 0; left = 0; ok = 1;
    snprintf(msg, n, "loaded: %zu MB changed, the game stood for %.2f s", atomic_load(&j.pages) * PG >> 20, (double)(t2 - t1) / 1e9);
    LOG("save state: %s (%s, %.2f s in all)", msg, foreign ? "of another run" : "of this run", (double)(now_ns() - t0) / 1e9);
out:
    if (held) let_go();
    if (left) { dm_audren_back(); dm_ss_movie_back(-1); dm_ss_hosts_revive(); }
    if (!ok) LOG("[RED] save state: not loaded: %s", msg);
    state_free(s); atomic_store(&g_prog, -1); pthread_mutex_unlock(&g_st_mu); return ok;
}
// DM_CTL `statesave [file]`, `stateload [file]`; without a name: beside the control file
void dm_state_ctl(int load, const char *path) {
    char p[1100], m[200]; const char *c = getenv("DM_CTL"); while (path && *path == ' ') path++;
    if (path && *path) snprintf(p, sizeof p, "%s", path); else snprintf(p, sizeof p, "%s.state", c ? c : "/tmp/dm");
    (load ? dm_state_load : dm_state_save)(p, m, sizeof m);
}
#else   // a build without them (NX_SAVESTATES)
#include <stdio.h>
#include "hle_savestate.h"
int dm_state_save(const char *path, char *msg, size_t n) { (void)path; snprintf(msg, n, "this version of the app has no save states"); return 0; }
int dm_state_load(const char *path, char *msg, size_t n) { return dm_state_save(path, msg, n); }
int dm_state_progress(void) { return -1; }
void dm_state_ctl(int load, const char *path) { (void)load; (void)path; }
void *dm_lend(size_t n) { (void)n; return NULL; }
int dm_lend_free(void *p) { (void)p; return 0; }
void dm_ss_bound(const void *p, const char *what) { (void)p; (void)what; }
void dm_ss_droppable(const void *p, void (*drop)(void *)) { (void)p; (void)drop; }
void dm_ss_keep(const char *name, void *p, size_t n) { (void)name; (void)p; (void)n; }
void dm_ss_before(void (*f)(void)) { (void)f; }
void dm_ss_after(void (*f)(int)) { (void)f; }
#endif
#if defined(__ANDROID__)
// The launcher's side (nxlaunch.c): both run on the calling thread and take seconds
__attribute__((visibility("default"))) int nxhost_state_save(const char *path, char *msg, int n) { return dm_state_save(path, msg, (size_t)n); }
__attribute__((visibility("default"))) int nxhost_state_load(const char *path, char *msg, int n) { return dm_state_load(path, msg, (size_t)n); }
__attribute__((visibility("default"))) int nxhost_state_progress(void) { return dm_state_progress(); }
#endif
