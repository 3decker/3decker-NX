// Import resolution (implemented ones go to the host, the rest go to named stubs) and host gate dispatch.
#include "hle.h"
#include <dlfcn.h>
#include <stdatomic.h>
#include <time.h>
#include "clock_poll.h"   // 3DECKER-NX
#ifdef __ANDROID__  // PEANUTS: direct guest Vulkan imports
#ifdef NX_VK_MALI   // 3DECKER-NX: the Mali flavor's Switch 1 replay
#include "../gfx/vk_android_mali/vk_android.h"
#else
#include "../gfx/vk_android/vk_android.h"
#endif
#endif

// ---------- Unimplemented imports: named stubs (the statically assembled stub table in entry.S, the k-th = movz x9,#k; b unimpl_entry) ----------
#define MAX_STUB 4096                 // Matches the .rept count in entry.S
static unsigned g_nstub;
static const char *g_stub_name[MAX_STUB];
static uint8_t g_stub_seen[MAX_STUB];
extern uint64_t unimpl_stubs[MAX_STUB];   // 8 bytes per stub

static uint8_t g_stub_eos[MAX_STUB];       // an EOS_* stub, which the offline EOS stand-in answers when it is on (hle_eos.c: for a game whose modules include the EOS SDK)
// The stand-in is hle_eos.c's; units linked without it (host unit tests) take these, with the stand-in off
__attribute__((weak)) int eos_standin_on(void) { return 0; }
__attribute__((weak)) uint64_t eos_standin_call(const char *name, const uint64_t *regs, int first) { (void)name; (void)regs; (void)first; return 0; }

uint64_t unimpl_c(unsigned idx, uint64_t *regs) {
    if (g_stub_eos[idx] && eos_standin_on()) { int first = !g_stub_seen[idx]; g_stub_seen[idx] = 1; return eos_standin_call(g_stub_name[idx], regs, first); }
    if (!g_stub_seen[idx]) {   // once per stub (a counter in the byte wrapped every 256 calls: Ace Attorney Investigations Collection calls nnProfilerRecordHeartbeat every frame)
        g_stub_seen[idx] = 1;
        LOG("UNIMPL %s (x0=%#llx x1=%#llx x2=%#llx)", g_stub_name[idx], regs[0], regs[1], regs[2]);
    }
    return 0;
}

// Name hash over the swhle section, built at the first lookup. Startup resolution is single-threaded;
// runtime NRO relocation holds the loader's module write lock, so later lookups and stub insertions are serialized too.
// resolve_import used to strcmp its way through the whole section for every import no module defines, and
// hle_implements for every weak one: 270 entries (the HLE hooks and the libc / Vulkan / GL passthrough tables of
// hle_table.c / hle_vk.m / hle_gl.m) per lookup. These were the last by-name linear scans of the loading phase
// whose module symbol tables module_sym's hash already fixed (loader.c build_symhash, whose comment measured
// that phase at 77-86 ms of the ① load before it)
static uint32_t name_h(const char *s) { uint32_t h = 2166136261u; while (*s) h = (h ^ (uint8_t)*s++) * 16777619u; return h; }
static unsigned *g_hle_idx, g_hle_mask; static const hle_ent *g_hle_sec;
static const hle_ent *hle_find(const char *name) {
    if (!g_hle_mask) {
        unsigned long secsz;
        g_hle_sec = (const hle_ent *)plat_table("swhle", &secsz);
        unsigned n = g_hle_sec ? (unsigned)(secsz / sizeof *g_hle_sec) : 0;
        unsigned cap = 16; while (cap < n * 2) cap <<= 1;
        g_hle_idx = calloc(cap, sizeof *g_hle_idx); g_hle_mask = cap - 1;
        for (unsigned i = 0; i < n; i++)   // the first entry of a duplicated name wins, as the linear scan did
            for (unsigned j = name_h(g_hle_sec[i].name) & g_hle_mask;; j = (j + 1) & g_hle_mask) {
                if (!g_hle_idx[j]) { g_hle_idx[j] = i + 1; break; }
                if (!strcmp(g_hle_sec[g_hle_idx[j] - 1].name, g_hle_sec[i].name)) break;
            }
    }
    if (!g_hle_sec) return NULL;
    for (unsigned j = name_h(name) & g_hle_mask; g_hle_idx[j]; j = (j + 1) & g_hle_mask)
        if (!strcmp(g_hle_sec[g_hle_idx[j] - 1].name, name)) return &g_hle_sec[g_hle_idx[j] - 1];
    return NULL;
}

#ifdef __ANDROID__
__attribute__((weak)) void *vka_gl_import(const char *name);   // 3DECKER-NX: vka_gl.c; absent in the unit tests
#endif
uint64_t resolve_import(module_t *m, const char *name) {
#ifdef __ANDROID__  // PEANUTS: the verified profile selects a separate guest Vulkan dispatch table.
    void *vk = vka_guest_import(name);
    if (vk) return (uint64_t)vk;
    void *gl = vka_gl_import ? vka_gl_import(name) : NULL;   // 3DECKER-NX: only for a game that draws its whole frame with OpenGL (vka_glwin.inc)
    if (gl) return (uint64_t)gl;
#endif
    const hle_ent *e = hle_find(name);
    if (e) {
        if (g_flag.imports) { Dl_info di; dladdr(e->fn, &di); LOG("import %s -> %s", name, di.dli_sname); }
        void *hlecount_wrap(const char *, const char *, void *); return (uint64_t)hlecount_wrap("HLE", name, e->fn);   // With DM_HLECOUNT it is a counting stub (including the libc passthrough table)
    }
    // Reuse the stub if one was already allocated for the same name (its own hash: the reuse scan over every stub was quadratic in the stub count)
    void *hlecount_wrap(const char *, const char *, void *);
    static unsigned *stub_idx, stub_mask;
    if (stub_idx)
        for (unsigned j = name_h(name) & stub_mask; stub_idx[j]; j = (j + 1) & stub_mask)
            if (!strcmp(g_stub_name[stub_idx[j] - 1], name)) return (uint64_t)hlecount_wrap("STUB", name, (void *)&unimpl_stubs[stub_idx[j] - 1]);
    if (g_nstub >= MAX_STUB) die("stub overflow");
    unsigned k = g_nstub++;
    // An import's name is in its module's string table, mapped for the whole run. An nn::ro lookup's (nro_import_stub, no module) is the game's own buffer, which it may reuse for the
    // next name: the stub keeps a copy, so its hash and the EOS stand-in never read another name through it
    g_stub_name[k] = m ? name : strdup(name);
    if (!g_stub_name[k]) die("stub name: out of memory");
    g_stub_eos[k] = !strncmp(name, "EOS_", 4);   // whether the stand-in answers is asked at the call: the modules that decide it are mapped after main's imports bind
    if (!stub_idx || (unsigned)g_nstub * 2 > stub_mask + 1) {   // the first stub, or past half full: (re)build at twice the size
        unsigned cap = stub_idx ? (stub_mask + 1) * 2 : 512;
        free(stub_idx); stub_idx = calloc(cap, sizeof *stub_idx); stub_mask = cap - 1;
        for (unsigned i = 0; i < (unsigned)g_nstub; i++)
            for (unsigned j = name_h(g_stub_name[i]) & stub_mask;; j = (j + 1) & stub_mask) {
                if (!stub_idx[j]) { stub_idx[j] = i + 1; break; }
                if (!strcmp(g_stub_name[stub_idx[j] - 1], g_stub_name[i])) break;   // a duplicated name: keep the lower index
            }
    } else
        for (unsigned j = name_h(name) & stub_mask;; j = (j + 1) & stub_mask)
            if (!stub_idx[j]) { stub_idx[j] = k + 1; break; }
    (void)m;
    return (uint64_t)hlecount_wrap("STUB", name, (void *)&unimpl_stubs[k]);
}

// The host implements this import (the swhle table), without allocating a stub for it
int hle_implements(const char *name) {
#ifdef __ANDROID__  // PEANUTS: weak imports use the same dispatch as strong ones.
    if (vka_guest_import(name)) return 1;
    if (vka_gl_import && vka_gl_import(name)) return 1;   // 3DECKER-NX
#endif
    return hle_find(name) != NULL;
}

void stubs_report(void) { LOG("stubs=%u", g_nstub); }

// ---------- Host gate dispatch ----------
// The rewriter replaces every svc #n / mrs cntpct with a call to dm_gate; here we remember, by gate block return point (absolute address), what it originally was.
// Lookup: open-addressing hash, one hit (it used to do module_of + a linear compare over 110 entries on every gate call, keyed by in-module offset, which would collide across modules).
enum { G_SVC, G_CNTPCT, G_CNTVCT, G_OBS, G_SPIN, G_CNT_SAVED };
// Observation gates (inserted offline from the rewriter's OBS table): number → read-only callback; with no callback attached the gate returns after one pass in and out
static void (*g_obs_fn[OBS_MAX])(uint64_t *regs, int param); static int g_obs_have[OBS_MAX];
void gate_obs_set(int id, void (*fn)(uint64_t *regs, int param)) { if (id <= 0 || id >= OBS_MAX) die("observation gate number out of range %d", id); g_obs_fn[id] = fn; }
int gate_obs_present(int id) { return id > 0 && id < OBS_MAX && g_obs_have[id]; }
int gate_obs_attached(int id) { return id > 0 && id < OBS_MAX && g_obs_fn[id]; }   // a callback serves it (hle_mod.c opens a mod library for a gate none serves)
uint64_t dm_guest_x18(void) { return (uint64_t)(uintptr_t)dm_slot_get(18); }   // the guest's x18 at a gate, for a mod library (dm_mod.h)
int gate_obs_max(void) { return OBS_MAX; }   // for hle_mod.c, which has no dm.h
const char *dm_main_build_id(void) { return dm_main_build(); }   // dm.h's inline, for a mod library (dm_mod.h main_build)
uint8_t *dm_module_base(const char *name, uint64_t *size) {   // a loaded module's base and size, for a mod library (dm_mod.h)
    for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, name)) { if (size) *size = g_mod[i].size; return g_mod[i].base; }
    if (size) *size = 0;
    return NULL;
}
typedef struct { uint64_t ret; int kind, arg; uint64_t orig; } gate_t;
#define GATE_BITS 16                     // 65536 slots, gate count ≤ 16384, load factor ≤ 1/4 (spin wait gates: Tears of the Kingdom's main has 843; 3DECKER-NX: Assassin's Creed III Remastered's modules and NROs have 12,565)
static gate_t g_gate[1u << GATE_BITS];
static int g_ngate;
static inline unsigned gate_h(uint64_t a) { return (unsigned)(((a >> 2) * 0x9E3779B97F4A7C15ull) >> (64 - GATE_BITS)); }

void gate_register(uint64_t ret_abs, const char *kind, int arg, uint64_t orig) {
    int k = !strcmp(kind, "svc") ? G_SVC : !strcmp(kind, "cntpct") ? G_CNTPCT : !strcmp(kind, "cntvct") ? G_CNTVCT : !strcmp(kind, "obs") ? G_OBS : !strcmp(kind, "spin") ? G_SPIN : -1;
    if (k < 0) die("unknown gate kind %s", kind);
    if ((k == G_CNTPCT || k == G_CNTVCT) && (arg == 18 || arg == 29 || arg == 30)) k = G_CNT_SAVED;
    if (k == G_OBS) { if ((arg & 0xff) <= 0 || (arg & 0xff) >= OBS_MAX) die("observation gate number out of range %d", arg & 0xff); g_obs_have[arg & 0xff] = 1; }
    if (++g_ngate > (1 << GATE_BITS) / 4) die("gate overflow");
    unsigned i = gate_h(ret_abs);
    while (g_gate[i].ret) { if (g_gate[i].ret == ret_abs) die("gate registered twice %#llx", ret_abs); i = (i + 1) & ((1u << GATE_BITS) - 1); }
    g_gate[i] = (gate_t){ret_abs, k, arg, orig};
}

uint64_t svc_dispatch(int num, uint64_t *regs, uint64_t orig_addr);   // hle_svc.c

// The suspend gate is hle_os.c's (dm_guest_suspend); units linked without it (host unit tests) take this one, which never suspends
__attribute__((weak)) void dm_guest_suspend_wait(void) {}

// 3DECKER-NX begin: the threads that only read the clock (clock_poll.h). DM_CLOCK_POLLS = the share of 30 s, in %, from which a thread is named (default 50; 0 = no count at all)
__attribute__((weak)) void thr_cur_label(char *b, size_t n) { snprintf(b, n, "?"); }   // hle_thread.c: the calling guest thread's handle and name; none in the unit tests without it
static int clock_polls_min(void) {
    static _Atomic int v = -1; int k = atomic_load_explicit(&v, memory_order_relaxed);
    if (k < 0) { const char *e = getenv("DM_CLOCK_POLLS"); k = e && *e ? atoi(e) : 50; if (k < 0) k = 0; if (k > 100) k = 100; atomic_store_explicit(&v, k, memory_order_relaxed); }
    return k;
}
static __thread ckpoll t_ckp;
static void clock_poll_where(char *b, size_t n, uint64_t a, uint64_t off) {   // a: in the module; off: its offset there when known (the gate's original instruction), else from a
    const module_t *m = module_of((void *)(uintptr_t)a);
    if (m) snprintf(b, n, "%s+%#llx", m->name, (unsigned long long)(off ? off : a - (uint64_t)(uintptr_t)m->base)); else snprintf(b, n, "%#llx", (unsigned long long)a);
}
static __attribute__((noinline)) void clock_poll_line(ckpoll *c, int pct, double secs) {
    unsigned reads = c->reads; c->reads = 0;
    if (pct < clock_polls_min() || !ckp_print(c)) return;
    char who[80], at[80], by[80]; thr_cur_label(who, sizeof who); clock_poll_where(at, sizeof at, c->pgate, c->porig); clock_poll_where(by, sizeof by, c->plr, 0);
    LOG("clock polls: thread %s read the clock in a loop for %d%% of the last %.0f s, at %s (called from %s), %u reads", who, pct, secs, at, by, reads);
}
static inline void clock_poll(const gate_t *g, const uint64_t *regs, uint64_t t) {
    if (!clock_polls_min()) return;
    ckpoll *c = &t_ckp; uint64_t was = c->polled; int pct; double secs;
    int end = ckp_read(c, g->ret, t, dm_sdk_ounce() ? 31250000 : 19200000, &pct, &secs);
    if (c->polled != was && !end) { c->porig = g->orig; c->plr = regs[99] ? ((const uint64_t *)(uintptr_t)regs[99])[1] : 0; }   // (the gate block pushed the guest's x29 and x30)
    if (end) clock_poll_line(c, pct, secs);
}
// DM_CLOCK_POLL=0/1, or the profile's clock_poll: such a loop sleeps between its reads (clock_poll.h ckb_read). Off in every game but those that ask
__attribute__((weak)) void dm_clock_poll_sleep(uint64_t run_ns);   // hle_thread.c; none in the unit tests without it
static int clock_poll_on(void) {
    static _Atomic int v = -1; int k = atomic_load_explicit(&v, memory_order_relaxed);
    if (k < 0) { const char *e = getenv("DM_CLOCK_POLL"); k = e && *e ? atoi(e) != 0 : DM_GAME_CLOCK_POLL != 0; atomic_store_explicit(&v, k, memory_order_relaxed); if (k) LOG("clock polls: a loop that only reads the clock sleeps between its reads (%s)", e && *e ? "DM_CLOCK_POLL" : "the game's profile"); }
    return k;
}
static __thread ckback t_ckb;
static inline void clock_poll_wait(const gate_t *g, const uint64_t *regs) {   // before the read, so that the count it gives is a fresh one
    if (!clock_poll_on()) return;
    ckback *c = &t_ckb; uint64_t now = now_ns();
    if (ckb_read(c, g->ret, now, regs, (const uint64_t *)(uintptr_t)regs[99])) { if (dm_clock_poll_sleep) dm_clock_poll_sleep(now - c->t0); c->ret = now_ns(); }
}
static inline void clock_poll_given(uint64_t t) { if (clock_poll_on()) ckb_tick(&t_ckb, t); }
static inline void clock_poll_svc(void) { if (clock_polls_min()) ckp_break(&t_ckp); if (clock_poll_on()) ckb_break(&t_ckb); }
// 3DECKER-NX end
uint64_t gate_dispatch(uint64_t ret_addr, uint64_t *regs) {
    for (unsigned i = gate_h(ret_addr);; i = (i + 1) & ((1u << GATE_BITS) - 1)) {
        const gate_t *g = &g_gate[i];
        if (g->ret == ret_addr) switch (g->kind) {
            case G_CNTPCT: case G_CNTVCT: {
                guest_clock_read_wait(); clock_poll_wait(g, regs);   // 3DECKER-NX: clock_poll_wait
                uint64_t t = guest_ticks();    // the system counter (19.2 / 31.25 MHz); original instruction mrs xN, cntpct_el0, arg = N
                clock_poll(g, regs, t); clock_poll_given(t);   // 3DECKER-NX
                regs[g->arg] = t;
                return t;
            }
            case G_CNT_SAVED: {   // entry.S skips x18 and returns through regs[30]. The gate block pops the guest's x29/x30 from its own stack.
                guest_clock_read_wait(); clock_poll_wait(g, regs);   // 3DECKER-NX: clock_poll_wait
                uint64_t t = guest_ticks();
                clock_poll(g, regs, t); clock_poll_given(t);   // 3DECKER-NX
                if (g->arg == 18) dm_slot_set(18, (void *)(uintptr_t)t);
                else ((uint64_t *)(uintptr_t)regs[99])[g->arg - 29] = t;
                return t;
            }
            case G_OBS: if (g_obs_fn[g->arg & 0xff]) g_obs_fn[g->arg & 0xff](regs, g->arg >> 8); return 0;   // dm_gate writes x0–x29 back: the original values, unless the callback changed one (OBS_STDALLOC_INIT)
            case G_SPIN: {   // a pass of a spin wait loop (patch_nso.py "Spin waits"), where the thread may sleep (hle_thread.c dm_spin_wait): inside an SVC frame, so that a thread paused there has its context
                void thr_svc_enter(uint64_t *, uint64_t), thr_svc_leave(void), dm_spin_wait(uint64_t, uint64_t);
                clock_poll_svc();   // 3DECKER-NX: this wait sleeps
                thr_svc_enter(regs, g->orig); dm_guest_suspend_wait(); dm_spin_wait(ret_addr, g->orig); thr_svc_leave(); return 0; }
            default: {   // register the gate frame on SVC entry / exit: it is the context of a paused thread (hle_thread.c)
                void thr_svc_enter(uint64_t *, uint64_t), thr_svc_leave(void);
                clock_poll_svc();   // 3DECKER-NX
                thr_svc_enter(regs, g->orig); dm_guest_suspend_wait(); uint64_t r = svc_dispatch(g->arg, regs, g->orig); thr_svc_leave(); return r; }   // a suspended app stops here (hle_os.c dm_guest_suspend)
        }
        if (!g->ret) die("unknown gate at %#llx", ret_addr);
    }
}
