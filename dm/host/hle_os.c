// Host common miscellany: guest object side table, monotonic clock, C library imports that none of the modules define.
// (The former 136 HLE entries for nn::os/mem/lmem/C++ ABI have been deleted: the SDK brings its own nn::os, and at load time not one of these entries was resolved and used.)
#include <pthread.h>
#include "hle.h"
#include <stdatomic.h>
#include "sa_align.h"

// ---------- Side table ----------
// Guest object -> host state, linear probing with backward-shift deletion: no deleted markers, so every key sits once in the run of
// occupied slots from its home slot, and an empty slot ends every search (t_objmap). Keys are guest pointers, never NULL.
#define OM_SIZE (1u << 18)
#define OM_MASK (OM_SIZE - 1)
static struct { const void *k; void *v; } g_om[OM_SIZE];
static pthread_mutex_t g_om_lock = PTHREAD_MUTEX_INITIALIZER;
static unsigned om_h(const void *k) { uint64_t x = (uint64_t)k; x ^= x >> 29; x *= 0xbf58476d1ce4e5b9ull; return (unsigned)(x >> 40) & OM_MASK; }
// The key's slot, or the empty slot that ends its run. Called with g_om_lock held
static unsigned om_find(const void *k) {
    unsigned i = om_h(k);
    while (g_om[i].k && g_om[i].k != k) i = (i + 1) & OM_MASK;
    return i;
}
void *objmap_get(const void *k) {
    pthread_mutex_lock(&g_om_lock);
    void *r = g_om[om_find(k)].v;   // an empty slot holds NULL
    pthread_mutex_unlock(&g_om_lock);
    return r;
}
void objmap_put(const void *k, void *v) {
    pthread_mutex_lock(&g_om_lock);
    unsigned i = om_find(k);
    g_om[i].k = k; g_om[i].v = v;
    pthread_mutex_unlock(&g_om_lock);
}
// Empties slot i and closes the hole: each later entry of the run whose home slot is not after the hole (cyclically) moves back into it. Called with g_om_lock held
static void om_take(unsigned i) {
    for (unsigned j = (i + 1) & OM_MASK; g_om[j].k; j = (j + 1) & OM_MASK)
        if (((j - om_h(g_om[j].k)) & OM_MASK) >= ((j - i) & OM_MASK)) { g_om[i] = g_om[j]; i = j; }
    g_om[i].k = NULL; g_om[i].v = NULL;
}
void *objmap_del(const void *k) {
    pthread_mutex_lock(&g_om_lock);
    unsigned i = om_find(k);
    void *r = g_om[i].v;
    if (g_om[i].k) om_take(i);
    pthread_mutex_unlock(&g_om_lock);
    return r;
}
uint64_t now_ns(void) {
    static plat_timebase_t tb;
    if (!tb.denom) plat_timebase(&tb);
    return plat_abs_time() * tb.numer / tb.denom;
}
// Guest clock: the system counters the guest can read (mrs cntpct gate, svc GetSystemTick) all go through here. Default = now_ns().
// Freeze (only for the test driver DM_TICK_HOLD): while frozen the guest clock does not advance ⇒ the game's next tick never comes due; after unfreezing the frozen duration is subtracted, the guest clock is continuous with no jump
// DM_DETCLOCK=<step ns> (for replay / test runs; product runs do not set it = wall clock): from the first present on the guest clock becomes "advance a fixed step per present", not following the wall clock --
// the client's per-frame dt and the server tick catch-up snapshots are both determined by the present count, so frame N in a run is byte-for-byte comparable between two passes of the same replay (the foundation of byte-for-byte picture proof).
// Before the first frame the wall clock is still used (the boot period has waits that poll by time, freezing would hang them); at the switch it continues from the guest clock value at that time, no jump. It does not advance while frozen.
static _Atomic uint64_t g_gfrozen, g_glag, g_gdet, g_guest_frame; static _Atomic int g_gfz, g_gdet_on; static uint64_t g_gdet_step = 1;
uint64_t dm_guest_frame(void) { return atomic_load(&g_guest_frame); }
static int detclock_cfg(void) {
    static int c = -1; if (c < 0) { const char *e = getenv("DM_DETCLOCK"); g_gdet_step = e ? strtoull(e, 0, 0) : 0; c = g_gdet_step > 0; }
    return c;
}
static uint64_t wall_guest_ns(void) { return atomic_load(&g_gfz) ? atomic_load(&g_gfrozen) : now_ns() - atomic_load(&g_glag); }
uint64_t guest_ns(void) { return atomic_load(&g_gdet_on) ? atomic_load(&g_gdet) : wall_guest_ns(); }
// The system counter on that clock: 19.2 MHz on the Switch, 31.25 MHz (32 ns a tick) on the Switch 2, whose SDK reads cntpct_el0 and converts with that rate
// (nn::os::GetSystemTickFrequency answers 0x1dcd650, sdk 20.5.19 Ounce). Read at 19.2 MHz, every tick span a Switch 2 game measured came out 1.63 times too short, and the
// same clock's GPU timestamps 1.63 times too late: Donkey Kong Bananza's frame-rate controller took its frame for seconds long and held it at 20 fps (present interval 3)
uint64_t guest_ticks(void) { return dm_sdk_ounce() ? guest_ns() / 32 : guest_ns() * 12 / 625; }
int dm_detclock_enabled(void) { return detclock_cfg() && atomic_load(&g_gdet_on); }
void dm_guest_frame_tick(void) {
    crash_watch_frame();
    atomic_fetch_add(&g_guest_frame, 1);
    if (!detclock_cfg()) return;
    if (!atomic_load(&g_gdet_on)) {
        atomic_store(&g_gdet, wall_guest_ns()); atomic_store(&g_gdet_on, 1);
        LOG("DM_DETCLOCK: from the first present on, the guest clock advances by presents, step %llu ns", (unsigned long long)g_gdet_step); return;
    }
    if (!atomic_load(&g_gfz)) { atomic_fetch_add(&g_gdet, g_gdet_step); dm_guest_clock_advanced(); }
}
static void guest_clock_freeze_apply(int on) {
    if (on && !atomic_load(&g_gfz)) { atomic_store(&g_gfrozen, now_ns() - atomic_load(&g_glag)); atomic_store(&g_gfz, 1); }
    else if (!on && atomic_load(&g_gfz)) { atomic_store(&g_glag, now_ns() - atomic_load(&g_gfrozen)); atomic_store(&g_gfz, 0); }
}
// Freezing has several unrelated reasons (0 freeze tick for testing / loading screen, 1 App in background, 2 system keyboard up): freeze if any holds, release only when all are lifted --
// otherwise "switch to background and back while the keyboard is up" would be released early by the unfreeze on returning to foreground
static pthread_mutex_t g_gfz_mu = PTHREAD_MUTEX_INITIALIZER; static unsigned g_gfz_reasons;
// A suspended application does not run: Horizon suspends the whole process out of focus, iOS suspends a background app. The host freezes the guest clock in the background but its
// guest threads go on until they block, so a guest reading the clock twice there saw no time pass. Super Mario Galaxy 2's frame pacing (main+0x5926a8) took the interval between two
// frames as its period, got 0, and the next frame's loop that steps by it (main+0x9abd0) never ended. Guest reads of the system counter (the cntpct gate, svc GetSystemTick) wait while
// the app is in the background (reason 1); host work (dm_host_work: inside a submit or present, which the graphics suspend waits for) reads the frozen clock, as do the other reasons
static pthread_cond_t g_gfz_cv = PTHREAD_COND_INITIALIZER; static _Atomic int g_gfz_bg;
void guest_clock_read_wait(void) {
    if (!atomic_load(&g_gfz_bg) || atomic_load(&dm_host_work)) return;
    pthread_mutex_lock(&g_gfz_mu);
    while (g_gfz_reasons & 2u) pthread_cond_wait(&g_gfz_cv, &g_gfz_mu);
    pthread_mutex_unlock(&g_gfz_mu);
}
void guest_clock_freeze_for(int reason, int on) {
    pthread_mutex_lock(&g_gfz_mu);
    if (on) g_gfz_reasons |= 1u << reason; else g_gfz_reasons &= ~(1u << reason);
    guest_clock_freeze_apply(g_gfz_reasons != 0);
    atomic_store(&g_gfz_bg, (g_gfz_reasons & 2u) != 0);
    if (!(g_gfz_reasons & 2u)) pthread_cond_broadcast(&g_gfz_cv);   // after the clock is running again: a released read sees it continue
    pthread_mutex_unlock(&g_gfz_mu);
}
void guest_clock_freeze(int on) { guest_clock_freeze_for(0, on); }
// Save states (hle_savestate.c, after SwitchUNative, MIT). A state of another run was loaded: the guest's clock is at least at ns. It only ever moves on; it is behind when the device
// was restarted since the state. g_glag is what the guest's clock is behind the host's, so it wraps below zero here, which the subtraction takes back
void dm_guest_clock_floor(uint64_t ns) {
    pthread_mutex_lock(&g_gfz_mu);
    if (atomic_load(&g_gfz)) { if (atomic_load(&g_gfrozen) < ns) atomic_store(&g_gfrozen, ns); }
    else if (now_ns() - atomic_load(&g_glag) < ns) atomic_store(&g_glag, now_ns() - ns);
    if (atomic_load(&g_gdet_on) && atomic_load(&g_gdet) < ns) atomic_store(&g_gdet, ns);
    pthread_mutex_unlock(&g_gfz_mu);
}
// The side table for a state: what is in memory the state carries (dm_lend). n: how many, at most max
#define OM_LENT(v) ((uint64_t)(uintptr_t)(v) >= 0x3fc0000000ull && (uint64_t)(uintptr_t)(v) < 0x3fd0000000ull)
int dm_objmap_get(void **kv, int max) {
    int n = 0; pthread_mutex_lock(&g_om_lock);
    for (unsigned i = 0; i < OM_SIZE; i++) if (g_om[i].k && OM_LENT(g_om[i].v) && n < max) { kv[n * 2] = (void *)g_om[i].k; kv[n * 2 + 1] = g_om[i].v; n++; }
    pthread_mutex_unlock(&g_om_lock); return n;
}
void dm_objmap_drop_lent(void) {   // the lent entries go (the state's are put in with objmap_put)
    pthread_mutex_lock(&g_om_lock);
    for (unsigned i = 0; i < OM_SIZE; i++) while (g_om[i].k && OM_LENT(g_om[i].v)) om_take(i);   // (another may have moved into the slot)
    pthread_mutex_unlock(&g_om_lock);
}
// The suspended application (Android: the game paused by the user or on its return, and in the background; nxhost_lifecycle). The clock freeze above stops only the threads
// that read the clock: guest sleeps and timed waits run on host time, so a thread looping on a timed wait, a sleep, a yield or a spin gate went on waking hundreds of times a
// second with the game frozen, which burns power for nothing. Horizon suspends the whole process; here each guest thread stops at its next SVC (hle.c gate_dispatch), spin
// gate (dm_spin_wait) or sleep (dm_guest_sleep_ns), and waits on a condition variable without waking until the suspend ends. Host work (a submit or present that is under way)
// is never stopped. Set after the graphics suspend has drained the GPU work, lifted before the graphics resume
static pthread_mutex_t g_gs_mu = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t g_gs_cv = PTHREAD_COND_INITIALIZER; static _Atomic int g_gs;
void dm_guest_suspend(int on) {
    pthread_mutex_lock(&g_gs_mu);
    atomic_store(&g_gs, on != 0);
    if (!on) pthread_cond_broadcast(&g_gs_cv);
    pthread_mutex_unlock(&g_gs_mu);
    if (dm_guest_suspend_threads) dm_guest_suspend_threads(on != 0);   // 3DECKER-NX: those that never come to such a place (hle_thread.c, DM_SUSPEND_HOLD)
}
int dm_guest_suspended(void) { return atomic_load(&g_gs); }
// Only guest threads stop: a host thread that runs guest code (the movie decoder calling the game's operator delete, hle_movie.c) is no guest thread of the suspended app.
// hle_thread.c answers by its thread record; a unit linked without it has no guest threads to stop
__attribute__((weak)) int dm_is_guest_thread(void) { return 0; }
void dm_guest_suspend_wait(void) {
    if (!atomic_load(&g_gs) || atomic_load(&dm_host_work) || !dm_is_guest_thread()) return;
    pthread_mutex_lock(&g_gs_mu);
    while (atomic_load(&g_gs)) pthread_cond_wait(&g_gs_cv, &g_gs_mu);
    pthread_mutex_unlock(&g_gs_mu);
}
// Entropy source: true random by default (arc4random); with DM_DETCLOCK on it becomes a fixed-seed splitmix64 stream (so that replay pictures are byte-for-byte comparable, the camp blue fire particles differed between two passes).
// The two outlets (libc getentropy, svc GetInfo RandomEntropy) share one stream; the call count is reported in the log (first call and every 1000 calls)
static _Atomic uint64_t g_detrng = 0x5357444554524e47ull; static _Atomic uint64_t g_detrng_n;
uint64_t dm_entropy64(void) {
    if (!detclock_cfg()) return ((uint64_t)arc4random() << 32) | arc4random();
    uint64_t z = atomic_fetch_add(&g_detrng, 0x9E3779B97F4A7C15ull) + 0x9E3779B97F4A7C15ull;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; z ^= z >> 31;
    uint64_t n = atomic_fetch_add(&g_detrng_n, 1) + 1; if (n == 1 || n % 1000 == 0) LOG("DM_DETCLOCK: deterministic entropy call %llu", (unsigned long long)n);
    return z;
}
HLE("getentropy", int, g_getentropy, void *p, size_t n) {
    if (!detclock_cfg()) { arc4random_buf(p, n); return 0; }
    for (size_t i = 0; i < n; i += 8) { uint64_t v = dm_entropy64(); memcpy((uint8_t *)p + i, &v, n - i < 8 ? n - i : 8); }
    return 0;
}
// The SDK's own getentropy (Unicorn Overlord, SDK 16.2.4: std::random_device at nnMain) fills through nn::crypto::GenerateCryptographicallyRandomBytes, which opens the csrng service;
// Pokémon Legends: Z-A (SDK 19) calls it first thing in nnMain (main+0x1734b4)
// (InitializeCsrng → sm::Initialize, the game aborted there). The call goes through the sdk's PLT, so the takeover gives it the same stream as getentropy above
HLE_FORCE("_ZN2nn6crypto36GenerateCryptographicallyRandomBytesEPvm", "csrng service; host entropy (the getentropy stream)", void, g_csrng_bytes, void *p, size_t n) {
    g_getentropy(p, n);
}

// ---------- getenv: the game profile's game_env ----------
// Horizon gives a program no environment, and the SDK's C library starts with an empty environ. Runtimes that take their settings from the environment then run on defaults sized for the
// Switch's 64 GB alias region: Absolum's .NET GC (NativeAOT) reserves 5 × its heap limit as its region range, 3.75 GB, unless DOTNET_GCRegionRange says otherwise.
// The profile's game_env (KEY=VALUE, separated by spaces; DM_GAME_ENV overrides it, also from Documents/env.txt) answers getenv for those names; any other name goes to the SDK's own getenv
static const char **g_env_kv;   // "KEY=VALUE" strings, NULL-terminated
static void game_env_init(void) {
    const char *e = getenv("DM_GAME_ENV"); if (!e) e = DM_GAME_ENV;
    int n = 0; for (const char *p = e; *p; p++) n += *p == '=';
    if (!(g_env_kv = calloc((size_t)n + 1, sizeof *g_env_kv))) die("game_env allocation failed");
    char *s = strdup(e); int k = 0;
    for (char *t = strtok(s, " "); t && k < n; t = strtok(NULL, " ")) if (strchr(t, '=')) g_env_kv[k++] = t;
    if (k) LOG("game environment (%s): %s", getenv("DM_GAME_ENV") ? "DM_GAME_ENV" : "game profile game_env", e);
    else free(s);   // no accepted entry points into the copy
}
static const char *const *game_env(void) { static pthread_once_t once = PTHREAD_ONCE_INIT; pthread_once(&once, game_env_init); return g_env_kv; }
HLE_FORCE("getenv", "the game profile's game_env answers its names; the SDK's own getenv (an empty environ on Horizon) the rest", char *, g_getenv, const char *name) {
    static char *(*orig)(const char *);
    size_t n = name ? strlen(name) : 0;
    for (const char *const *p = game_env(); n && *p; p++) if (!strncmp(*p, name, n) && (*p)[n] == '=') return (char *)*p + n + 1;
    if (!orig && !(orig = guest_sym("getenv"))) return NULL;
    return orig(name);
}

// ---------- nn::mem::StandardAllocator::Allocate(size): blocks of 64 KB and more start on a 64 KB boundary, as a memory pool's GPU address does on hardware (sa_align.h) ----------
// Found on 13 Sentinels 1.10's own malloc (main 4b632573…, main+0x310550), which is StandardAllocator::Allocate(size). It gets the storage of a GPU memory pool from malloc rounded only to 4 KB (main+0x3073b8),
//   then cuts three ring heaps out of the pool at 64 KB alignment relative to the GPU address (main+0x30c118), and the pool size is exactly their sum (main+0x307adc). On the Switch a pool's GPU address is aligned to a big page;
//   the host's GPU address is the CPU address, which is only 4 KB aligned, so up to 60 KB is lost at the start, the third ring heap (16 MB, used by the main thread's allocations while a command buffer is recorded) does not fit and keeps base 0,
//   and the first allocation while recording writes through a null pointer (main+0x2fa9a0, when the prologue enters its first battle).
// Unicorn Overlord 1.05 (main c841ffe2…), the same engine: operator new (main+0x5a55d4) takes the calling thread's ring heap (bump allocator main+0x5b8504: cursor +0x20 starts at the base) and one kept base 0.
//   Past the title screen the first allocation from it returned 0, which operator new's null check skipped, and the next returned 0x200; its constructor (main+0x5a3224 via main+0x4c754) wrote to 0x268.
// This was the profile key alloc_big_align (those two games' five profiles); it is now the default for every game, so a pool's storage from the SDK's allocator gets the alignment
//   its GPU address has on hardware whatever engine cuts it. except in a heap too small for it (sa_heap_big). DM_ALLOC_BIG_ALIGN=0 turns it off for one run, the profile's alloc_big_align off for a game. An aligned request the heap refuses is asked again without the
//   alignment (the request hardware would have seen). Counters and the cost model: sa_align.h; the log line at the 1st, 2nd, 4th … aligned block gives them with the heap's free space
static void *(*g_sa_alloc)(void *, size_t), *(*g_sa_alloc_al)(void *, size_t, size_t);
static size_t (*g_sa_free_size)(const void *), (*g_sa_free_big)(const void *);   // GetTotalFreeSize / GetAllocatableSize, for the log line only (NULL in an SDK without them)
static int g_sa_big_align, g_sa_forced;
static sa_heaps g_sa_heaps;
static sa_stats g_sa_st;
static pthread_once_t g_sa_once = PTHREAD_ONCE_INIT;
static void *sa_sym(module_t *ms, const char *name) { return ms ? module_sym(ms, name) : g_nmod ? NULL : guest_sym(name); }   // no 64-bit modules: a 32-bit game's (guest_sym_fallback)
static void sa_init(void) {
    module_t *ms = NULL; for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "sdk")) ms = &g_mod[i];
    g_sa_alloc = sa_sym(ms, "_ZN2nn3mem17StandardAllocator8AllocateEm");
    g_sa_alloc_al = sa_sym(ms, "_ZN2nn3mem17StandardAllocator8AllocateEmm");
    if (!g_sa_alloc || !g_sa_alloc_al) die("StandardAllocator::Allocate not found in the SDK");
    g_sa_free_size = sa_sym(ms, "_ZNK2nn3mem17StandardAllocator16GetTotalFreeSizeEv");
    g_sa_free_big = sa_sym(ms, "_ZNK2nn3mem17StandardAllocator18GetAllocatableSizeEv");
    const char *why; g_sa_big_align = sa_align_mode(getenv("DM_ALLOC_BIG_ALIGN"), DM_GAME_ALLOC_BIG_ALIGN, &why); g_sa_forced = sa_align_forced(getenv("DM_ALLOC_BIG_ALIGN"), DM_GAME_ALLOC_BIG_ALIGN);
    LOG("StandardAllocator::Allocate: allocations ≥ 64 KB %s (%s; a memory pool's GPU address on hardware, see sa_align.h)", !g_sa_big_align ? "keep the SDK's alignment" : g_sa_forced ? "are 64 KB aligned" : "are 64 KB aligned in heaps seen with 8 MB free", why);
}
// A request the SDK's allocator refuses, whatever its size or alignment: the game gets the null and often crashes on it much later. Streets of Rage 4's movie player was refused 128 MB
// through Allocate(size, alignment), which no line said (issue 545)
void (*guest_callers_hook)(char *out, size_t n);
static void sa_refused(void *self, size_t size, size_t al) {
    static _Atomic uint64_t n; uint64_t k = atomic_fetch_add_explicit(&n, 1, memory_order_relaxed) + 1;
    if (!size || !sa_log_refusal(k)) return;
    double M = 1048576.0;
    char from[512] = ""; if (guest_callers_hook) guest_callers_hook(from, sizeof from);   // 3DECKER-NX: what the memory was for (Luigi's Mansion 2 HD, #2132: six refusals and no word of whose they were)
    LOG("[RED] StandardAllocator %p refused %#zx (alignment %#zx): the game gets null; refusals so far %llu; heap free %.1f MiB, largest block %.1f MiB%s%s", self, size, al, (unsigned long long)k,
        g_sa_free_size ? g_sa_free_size(self) / M : -1.0, g_sa_free_big ? g_sa_free_big(self) / M : -1.0, *from ? "; asked from" : "", from);
}
HLE_FORCE("_ZN2nn3mem17StandardAllocator8AllocateEmm", "passed straight to the SDK; a refused request is logged with the heap's free space", void *, h_mem_SAAllocateAl, void *self, size_t size, size_t al) {
    pthread_once(&g_sa_once, sa_init);
    void *p = g_sa_alloc_al(self, size, al);
    if (!p) sa_refused(self, size, al);
    return p;
}
HLE_FORCE("_ZN2nn3mem17StandardAllocator8AllocateEm", "blocks of 64 KB and more 64 KB aligned for every game, except in a small heap (a memory pool's GPU address on hardware, sa_align.h; DM_ALLOC_BIG_ALIGN=0 off), smaller ones passed straight to the SDK", void *, h_mem_SAAllocate, void *self, size_t size) {
    pthread_once(&g_sa_once, sa_init);
    size_t al = sa_align_for(size, g_sa_big_align);
    if (!al || (!g_sa_forced && !sa_heap_big(&g_sa_heaps, self, g_sa_free_size))) {
        void *q = g_sa_alloc(self, size);
        if (!q) sa_refused(self, size, 0);
        return q;
    }
    void *p = g_sa_alloc_al(self, size, al); int res = 1;
    if (!p) { p = g_sa_alloc(self, size); res = p ? 2 : 0; }
    if (sa_note(&g_sa_st, size, res)) {
        double M = 1048576.0;
        LOG("%sStandardAllocator::Allocate: %s %#zx at %p; aligned so far %llu (%.1f MiB, %llu a whole number of 4 KB pages), refused aligned %llu, refused %llu; at most %.1f MiB left unused before them; heap free %.1f MiB, largest block %.1f MiB",
            res == 1 ? "" : "[RED] ", res == 1 ? "64 KB aligned" : res == 2 ? "refused 64 KB aligned, given unaligned:" : "refused:", size, p,
            (unsigned long long)atomic_load(&g_sa_st.n), atomic_load(&g_sa_st.bytes) / M, (unsigned long long)atomic_load(&g_sa_st.pool_shape),
            (unsigned long long)atomic_load(&g_sa_st.fallback), (unsigned long long)atomic_load(&g_sa_st.failed), sa_pad_bound(&g_sa_st) / M,
            g_sa_free_size ? g_sa_free_size(self) / M : -1.0, g_sa_free_big ? g_sa_free_big(self) / M : -1.0);
    }
    return p;
}
