/* The app's host running a 32-bit game (pack.tsv: arch a32) through the a32 runtime: modules loaded below 4 GB, the
   OS layer's svcs and the rest through the host's own svc_dispatch, host-replaced SDK functions (the HLE_FORCE table,
   matched by their 32-bit names) bound to bridge addresses, whose calls a32_bridge.c makes as the host function's. */
#include <fcntl.h>
#include <pthread.h>
#include <sys/mman.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <ucontext.h>
#include <signal.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../dm.h"
#include "../hle.h"
#include "../cheats_low.h"
#include "../plat/plat.h"
#include "a32_bridge.h"
#include "a32_locks.h"
#include "a32_fit.h"
#include "a32_gl.h"
#include "a32_hostsigs.h"   /* generated at build time from dm/host's HLE_FORCE declarations (dm/tools/a32/hostsigs.py) */
#include "a32_load.h"
#include "a32_low.h"
#include "a32_start.h"
#include "a32_where.h"

static a32_rt g_rt; static a32_os g_os; static a32_ctx g_main;

void a32_host_log(const char *fmt, ...) {
    char b[1024]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a);
    LOG("%s", b);
}
/* ---- 3DECKER-NX: DM_A32_WHERE=<seconds>: that often, one line with the shares of the main thread's time (a32_where.h). With ",threads" behind the number also where each
   thread of the game is: the svc or host function it is in, from where in the game. Off: one test of g_where_on for each call ---- */
enum { WHERE_MAX = 64 };
static struct { _Atomic(const char *) what; _Atomic uint32_t num, lr, sp, spc, slr; _Atomic int in; pid_t tid; } g_where[WHERE_MAX];
static _Atomic int g_nwhere; static int g_where_on, g_where_threads;
static _Atomic int g_where_main = -1; static clockid_t g_where_clock;
static __thread int t_where = -1;
static void where_add(void) { int i = atomic_fetch_add(&g_nwhere, 1); if (i >= WHERE_MAX) t_where = WHERE_MAX; else { t_where = i; g_where[i].tid = gettid(); } }
static void where_main(void) {   /* the calling thread is the game's main one */
    if (!g_where_on) return;
    if (t_where < 0) where_add();
    if (t_where < WHERE_MAX && !pthread_getcpuclockid(pthread_self(), &g_where_clock)) atomic_store(&g_where_main, t_where);
}
static void where_enter(const char *what, uint32_t num, uint32_t lr, uint32_t sp) {
    if (!g_where_on) return;
    if (t_where < 0) where_add();
    if (t_where >= WHERE_MAX) return;
    g_where[t_where].what = what; g_where[t_where].num = num; g_where[t_where].lr = lr; g_where[t_where].sp = sp; g_where[t_where].in = 1;
}
static void where_leave(void) { if (g_where_on && t_where >= 0 && t_where < WHERE_MAX) g_where[t_where].in = 0; }
/* a host function calls one of the game's (a32_thunk_call): the thread is in the game's code until where_host puts back what it was in */
typedef struct { const char *what; uint32_t num, lr, sp; int in; } where_was;
static where_was where_guest(void) {
    if (!g_where_on || t_where < 0 || t_where >= WHERE_MAX) return (where_was){0};
    where_was w = {g_where[t_where].what, g_where[t_where].num, g_where[t_where].lr, g_where[t_where].sp, g_where[t_where].in};
    g_where[t_where].in = 0; return w;
}
static void where_host(where_was w) { if (w.in) where_enter(w.what, w.num, w.lr, w.sp); }
/* a thread running the game's code, sampled: the guest pc of the translation it is in, and its lr (r14 is x14) */
static void where_sig(int sig, siginfo_t *si, void *uc) {
    (void)sig; (void)si;
    if (t_where < 0 || t_where >= WHERE_MAX) return;
    ucontext_t *u = uc; a32_module *m = NULL;
    g_where[t_where].spc = a32_guest_pc_of(&g_rt, (const void *)(uintptr_t)PLAT_UC_PC(u), &m);
    g_where[t_where].slr = (uint32_t)PLAT_UC_X(u, 14);
}
/* the game's code addresses on a guest stack: a backtrace to read with the disassembly */
static void guest_stack(uint32_t sp, char *bt, size_t n) {
    size_t o = 0; uint32_t seen = 0;
    for (uint32_t a = sp, w; a - sp < 0x400 && seen < 12 && o < n - 40; a += 4) {
        if (plat_mem_read(a, &w, sizeof w)) break;
        a32_module *m = a32_module_of(&g_rt, w);
        if (m && w - m->base < m->code_lo + 4 * m->table_n) { o += (size_t)snprintf(bt + o, n - o, " %s+%#x", m->name, w - m->base); seen++; }
    }
    bt[o] = 0;
}
static double where_ms(clockid_t c) { struct timespec t; return clock_gettime(c, &t) ? 0 : t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
/* the main thread for s seconds, a look every 7 to 13 ms (uneven, so as not to keep step with the frames), then its line */
static void where_shares(unsigned s) {
    static int stat = -1; static uint32_t step; static where_count w; memset(&w, 0, sizeof w);
    double t0 = where_ms(CLOCK_MONOTONIC), end = t0 + s * 1e3, c0 = 0; int m = -1;
    while (where_ms(CLOCK_MONOTONIC) < end) {
        usleep(7000 + (step++ * 2654435761u >> 16) % 6000);
        if (m < 0) {   /* from the moment the game runs */
            if ((m = atomic_load(&g_where_main)) < 0) continue;
            char path[64]; snprintf(path, sizeof path, "/proc/self/task/%d/stat", (int)g_where[m].tid);
            if (stat < 0) stat = open(path, O_RDONLY | O_CLOEXEC);
            t0 = where_ms(CLOCK_MONOTONIC); c0 = where_ms(g_where_clock); continue;
        }
        char st[256]; ssize_t k = stat < 0 ? -1 : pread(stat, st, sizeof st - 1, 0); st[k > 0 ? k : 0] = 0;
        int in = g_where[m].in; const char *what = g_where[m].what; uint32_t num = g_where[m].num;
        where_look(&w, in, what, num, where_running(st));
    }
    char out[320];
    if (m >= 0 && where_line(out, sizeof out, &w, where_ms(CLOCK_MONOTONIC) - t0, where_ms(g_where_clock) - c0)) LOG("a32: where: %s", out);
}
static void *where_watch(void *p) {
    unsigned s = (unsigned)(uintptr_t)p;
    for (;;) {
        where_shares(s);
        if (!g_where_threads) continue;
        int n = atomic_load(&g_nwhere); if (n > WHERE_MAX) n = WHERE_MAX;
        for (int i = 0; i < n; i++) if (!g_where[i].in) {
            char out[400]; int o = 0;
            for (int k = 0; k < 6 && o < (int)sizeof out - 60; k++) {
                g_where[i].spc = 0; syscall(SYS_tgkill, getpid(), g_where[i].tid, SIGRTMIN + 5); usleep(15000);
                uint32_t pc = g_where[i].spc, lr = g_where[i].slr; a32_module *pm = a32_module_of(&g_rt, pc), *lm = a32_module_of(&g_rt, lr);
                o += snprintf(out + o, sizeof out - (size_t)o, " %s+%#x(lr %s+%#x)", pm ? pm->name : "?", pm ? pc - pm->base : pc, lm ? lm->name : "?", lm ? lr - lm->base : lr);
            }
            LOG("a32: where: thread %d samples%s", g_where[i].tid, out);
        }
        for (int i = 0; i < n; i++) {
            uint32_t lr = g_where[i].lr; a32_module *m = a32_module_of(&g_rt, lr);
            if (g_where[i].in) {
                char bt[512]; guest_stack(g_where[i].sp, bt, sizeof bt);
                LOG("a32: where: thread %d in %s %#x, from %s+%#x; stack%s", g_where[i].tid, g_where[i].what, g_where[i].num, m ? m->name : "?", m ? lr - m->base : lr, bt);
            }
            else LOG("a32: where: thread %d running the game's code (last %s %#x from %s+%#x)", g_where[i].tid, g_where[i].what, g_where[i].num, m ? m->name : "?", m ? lr - m->base : lr);
        }
    }
    return NULL;
}
static void where_start(void) {
    const char *e = getenv("DM_A32_WHERE"); unsigned s = e ? (unsigned)atoi(e) : 0;
    if (!s) return;
    const char *more = strchr(e, ','); g_where_threads = more && !strcmp(more + 1, "threads");
    g_where_on = 1; pthread_t t;
    struct sigaction sa; memset(&sa, 0, sizeof sa); sa.sa_sigaction = where_sig; sa.sa_flags = SA_SIGINFO | SA_RESTART; sigemptyset(&sa.sa_mask);
    sigaction(SIGRTMIN + 5, &sa, NULL);
    if (!pthread_create(&t, NULL, where_watch, (void *)(uintptr_t)s)) pthread_detach(t);
}

/* 3DECKER-NX: a thread's line of the state dump (hle_thread.c svc_thread_dump): where its last svc was made and, while it waits, the return addresses on its stack.
   Its ThreadType (the argument of the SDK's thread entry) names it: the words of it that point into a module, the thread's own function among them, and its name's text */
static void locks_dump(uint32_t word);
static void locks_svc(uint32_t num, const uint32_t *r, char kind);
static int g_locks_on;
static void thread_dump(uint32_t handle, uint64_t entry, uint64_t arg, uint64_t lr, uint64_t sp, uint64_t lock) {
    char bt[512] = "", tt[512]; size_t o = 0; uint32_t w[128]; tt[0] = 0;
    if (sp) guest_stack((uint32_t)sp, bt, sizeof bt);
    if (entry && arg && !plat_mem_read(arg, w, sizeof w)) for (int i = 0; i < 128 && o < sizeof tt - 80; i++) {
        a32_module *m = a32_module_of(&g_rt, w[i]); char s[33];
        if (m && w[i] - m->base < m->code_lo + 4 * m->table_n && !(w[i] & 3)) { o += (size_t)snprintf(tt + o, sizeof tt - o, " [%#x]%s+%#x", i * 4, m->name, w[i] - m->base); continue; }
        if (w[i] < 0x10000 || plat_mem_read(w[i], s, 32)) continue;
        s[32] = 0; int n = 0; while (s[n] >= 0x20 && s[n] < 0x7F) n++;
        if (n >= 4 && !s[n]) o += (size_t)snprintf(tt + o, sizeof tt - o, " [%#x]\"%s\"", i * 4, s);
    }
    a32_module *m = a32_module_of(&g_rt, (uint32_t)lr);
    fprintf(stderr, "[dm]   %#x a32: last svc from %s+%#x; stack%s; thread object%s\n", handle, m ? m->name : "?", m ? (uint32_t)lr - m->base : (uint32_t)lr, bt, tt);
    if (lock) locks_dump((uint32_t)lock);
}
static int code_pc(uint64_t pc) {   /* guest_code_hook: read in a signal handler, the modules are set before any guest thread runs */
    for (int i = 0; i < g_rt.n_mods; i++) if (pc - (uint64_t)(uintptr_t)g_rt.mods[i].code < g_rt.mods[i].code_size) return 1;
    return 0;
}
static __thread a32_ctx *t_svc;   /* 3DECKER-NX: the guest registers of the svc being served, for the dump */
int a32_host_svc(a32_ctx *c, uint32_t num) {
    if (num == 0x26) {   /* Break: where the game gives up */
        char bt[512]; guest_stack(c->r[13], bt, sizeof bt); a32_module *m = a32_module_of(&g_rt, c->r[14]);
        LOG("a32: Break(%#x, %#x, %#x) from %s+%#x; stack%s", c->r[0], c->r[1], c->r[2], m ? m->name : "?", m ? c->r[14] - m->base : c->r[14], bt);
    }
    where_enter("svc", num, c->r[14], c->r[13]);
    int lk = g_locks_on && num >= 0x1A && num <= 0x1C; uint32_t a[4] = {c->r[0], c->r[1], c->r[2], c->r[3]};
    if (lk) locks_svc(num, a, (char)("ABC"[num - 0x1A]));
    /* 3DECKER-NX: the first stack an SDK 0 game places outside the stack region: this call fails as before, and the SDK's next try finds the region (it makes 64) */
    static _Atomic int legacy;
    if (num == 0x04 && c->r[0] - g_os.stack_lo >= g_os.stack_size && !atomic_load(&legacy) && dm_sdk_major() == 0 && !atomic_exchange(&legacy, 1)) {
        int k = a32_os_legacy_stack(&g_os);
        LOG("%sa32: SDK 0 places thread stacks between fixed bounds: %s (%d)", k ? "" : "[RED] ", k ? "moved to the host's stack region" : "not found in its sdk", k);
    }
    a32_ctx *prev = t_svc; t_svc = c; int r = a32_os_svc(&g_os, c, num); t_svc = prev;
    if (lk && num == 0x1A) locks_svc(num, a, 'a');
    where_leave(); return r; }
int a32_host_undef(a32_ctx *c, uint32_t word) { return a32_os_undef(&g_os, c, word); }
int a32_host_svc64(uint32_t num, uint64_t *x) {
    uint64_t svc_dispatch(int, uint64_t *, uint64_t); void thr_svc_enter(uint64_t *, uint64_t), thr_svc_leave(void);
    uint64_t regs[100] = {0};   /* 3DECKER-NX: the gate frame's size: the state dump, GetThreadContext3 and dm_guest_stopped_in (hle_thread.c) read a waiting thread's up to [99], its sp. It was 32, so they read past its end */
    memcpy(regs, x, 8 * sizeof *x);
    if (t_svc) { regs[30] = t_svc->r[14]; regs[99] = t_svc->r[13]; }
    thr_svc_enter(regs, 0); svc_dispatch((int)num, regs, 0); thr_svc_leave();
    memcpy(x, regs, 8 * sizeof *x);
    return 1;
}

/* the force table by name (a hash over plat_table("swforce")) */
static const hle_force_ent *g_force; static unsigned g_nforce, *g_fidx, g_fmask;
static unsigned fnv(const char *s) { unsigned h = 2166136261u; while (*s) h = (h ^ (unsigned char)*s++) * 16777619u; return h; }
static void force_index(void) {
    unsigned long sz; g_force = (const hle_force_ent *)plat_table("swforce", &sz);
    g_nforce = g_force ? (unsigned)(sz / sizeof *g_force) : 0;
    unsigned cap = 16; while (cap < 2 * g_nforce + 16) cap <<= 1;
    g_fidx = calloc(cap, sizeof *g_fidx); g_fmask = cap - 1;
    for (unsigned i = 0; i < g_nforce; i++) {
        unsigned j = fnv(g_force[i].name) & g_fmask;
        while (g_fidx[j]) j = (j + 1) & g_fmask;
        g_fidx[j] = i + 1;
    }
}
static const hle_force_ent *force_ent(const char *n) {
    for (unsigned j = fnv(n) & g_fmask; g_fidx[j]; j = (j + 1) & g_fmask)
        if (!strcmp(g_force[g_fidx[j] - 1].name, n)) return &g_force[g_fidx[j] - 1];
    return NULL;
}
static const char *force_name(const char *n) { const hle_force_ent *e = force_ent(n); return e ? e->name : NULL; }
/* the 64-bit name a 32-bit mangled name is spelled as: size_t / uint64_t (j / y) are m there, ptrdiff_t / int64_t (i / x)
   l; identifiers (<length><name>) untouched (dm/tools/a32/bridge_names.py does the same the other way). The force table's
   entry when exactly one spelling is in it */
const char *a32_force_name64(const char *n32) {
    if (!g_force) force_index();
    const char *hit = force_name(n32);
    if (hit) return hit;
    size_t len = strlen(n32);
    int pos[12], np = 0;
    for (size_t i = 2; i < len && np < 12;) {
        if (n32[i] >= '0' && n32[i] <= '9') { size_t k = 0; while (i < len && n32[i] >= '0' && n32[i] <= '9') k = 10 * k + (size_t)(n32[i++] - '0'); i += k; continue; }
        if (strchr("jyix", n32[i])) pos[np++] = (int)i;
        i++;
        if (n32[i - 1] >= 'a' && n32[i - 1] <= 'z' && n32[i - 2] == 'L') while (n32[i] >= '0' && n32[i] <= '9') i++;   /* L<type><number>E: a template's number, no length */
    }
    if (!np) return NULL;
    char buf[1024];
    if (len >= sizeof buf) return NULL;
    const char *found = NULL;
    for (unsigned mask = 1; mask < 1u << np; mask++) {   /* each subset of the positions widened */
        memcpy(buf, n32, len + 1);
        for (int b = 0; b < np; b++) if (mask >> b & 1) buf[pos[b]] = strchr("jy", n32[pos[b]]) ? 'm' : 'l';
        const char *f = force_name(buf);
        if (f) { if (found && found != f) return NULL; found = f; }
    }
    return found;
}

/* a bridge slot: the guest's name, the host function's, and the call's plan (a32_bridge.h), made when it is bound; why: why it cannot be made */
#define A32_NO_MODULE "(defined by no module)"
typedef struct { char *name32; const char *name64; a32_bridge plan; const char *why; _Atomic int called; const a32_glsig *gl; _Atomic(void *) glfn; } slot_t;   /* gl, glfn: 3DECKER-NX: an EGL / OpenGL function (gl_slot) */
/* 1 at the first call only; a later one reads (a game's thread makes thousands of host calls a frame, several threads the same one) */
static int first_call(_Atomic int *called) { return !atomic_load_explicit(called, memory_order_relaxed) && !atomic_exchange(called, 1); }
static slot_t *g_slot; static int g_slots, g_slot_cap;

static const a32_hostsig *hostsig(const char *name64) {   /* the generated table is sorted by name */
    int lo = 0, hi = (int)(sizeof a32_hostsigs / sizeof *a32_hostsigs) - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2, c = strcmp(a32_hostsigs[mid].name, name64);
        if (!c) return &a32_hostsigs[mid];
        if (c < 0) lo = mid + 1; else hi = mid - 1;
    }
    return NULL;
}

/* 3DECKER-NX: EGL and OpenGL (a32_gl.h), which no module of a 32-bit game's pack defines: the functions a 64-bit game gets. DM_A32_GL=0: none of them, each answers 0 as
   before. Looked up at the first call, so a game that only names them never opens the phone's OpenGL libraries */
__attribute__((weak)) void *vka_gl_import(const char *name);   /* vka_gl.c; absent in the unit tests */
static void *gl_proc(const char *name);
static int gl_on(void) { static int on = -1; if (on < 0) { const char *e = getenv("DM_A32_GL"); on = !e || *e != '0'; } return on; }
static void *gl_host(const a32_glsig *sig, const char *name) {
    if (!strcmp(name, "eglGetProcAddress")) return (void *)gl_proc;
    void *fn = vka_gl_import ? vka_gl_import(name) : NULL;   /* an OpenGL game's (gl_game) */
    void *(*proc)(const char *) = NULL;
    unsigned long sz = 0; const hle_ent *sec = fn ? NULL : (const hle_ent *)plat_table("swhle", &sz);
    for (unsigned long i = 0; sec && i < sz / sizeof *sec && !fn; i++) if (!strcmp(sec[i].name, name)) fn = sec[i].fn; else if (!strcmp(sec[i].name, "eglGetProcAddress")) proc = (void *(*)(const char *))sec[i].fn;
    if (!fn && proc && name[0] == 'g') fn = proc(name);   /* an NVN game's: what the 64-bit side wraps is in the table, the phone's other functions come from its eglGetProcAddress */
    return a32_gl_fn(sig->name, fn);
}

/* 3DECKER-NX: dm_game_imports for the 32-bit main, whose symbols are not in the loader's list */
static int game_imports(const char *prefix) {
    size_t n = strlen(prefix);
    for (int i = 0; i < g_rt.n_mods; i++) if (!strcmp(g_rt.mods[i].name, "main")) {
        const a32_module *m = &g_rt.mods[i];
        for (uint32_t k = 1; k < m->nsym; k++) {
            const uint8_t *s = (const uint8_t *)(uintptr_t)(m->symtab + 16 * k);   /* Elf32_Sym: st_name at 0, st_shndx at 14 */
            uint32_t name; uint16_t sec; memcpy(&name, s, 4); memcpy(&sec, s + 14, 2);
            if (!sec && !strncmp((const char *)(uintptr_t)(m->strtab + name), prefix, n)) return 1;
        }
    }
    return 0;
}
/* dm_guest_gl_game (vka_glwin.inc's gl_game): a 32-bit game that imports NVN draws with it, also when it names EGL's window functions (the 64-bit rule takes such a one for an OpenGL
   game). Its profile says otherwise with option DM_A32_GL_PICTURE and recommend any option.DM_A32_GL_PICTURE=on */
static int gl_picture(void) { const char *e = getenv("DM_A32_GL_PICTURE"); return (e && *e == '1') || !game_imports("nvnBootstrapLoader"); }

static uint32_t bind(void *user, const char *name, int flags) {
    (void)user;
    const char *n64 = a32_force_name64(name);
    if (!n64 && (flags & (A32_BIND_DEFINED | A32_BIND_WEAK))) return 0;
    if (g_slots == g_slot_cap) {
        g_slot_cap = g_slot_cap ? 2 * g_slot_cap : 1024;
        g_slot = realloc(g_slot, sizeof *g_slot * (size_t)g_slot_cap);
        if (!g_slot) die("a32: out of memory");
    }
    if ((uint32_t)g_slots >= 0x3FC0u) die("a32: more bridge slots than the bridge page holds");   /* 3DECKER-NX: above them the entry hooks' addresses (HOOK_SLOT0) */
    slot_t *s = &g_slot[g_slots]; memset(s, 0, sizeof *s);
    s->name32 = strdup(name); s->name64 = n64 ? n64 : A32_NO_MODULE;
    if (!n64) {
        s->why = "no module defines it and the host does not replace it";
        if (gl_on() && (s->gl = a32_gl_sig(name)) && a32_bridge_plan(&s->plan, s->gl->name, s->gl->ret, s->gl->params, NULL)) s->gl = NULL;
        s->plan.null_ok = s->gl != NULL;
    }
    else {
        const a32_hostsig *sig = hostsig(n64);
        const hle_force_ent *e = force_ent(n64);
        if (!sig) s->why = "the host's declaration of it was not read (dm/tools/a32/hostsigs.py)";
        else s->why = a32_bridge_plan(&s->plan, name, sig->ret, sig->params, e->fn);
    }
    return g_rt.bridge_lo + 4 * (uint32_t)g_slots++;
}

/* the guest registers of a fault, what lr is, and the return addresses on the guest stack */
static void guest_state(void *addr, const uint32_t *r) {
    fprintf(stderr, "[dm] a32: guest r0-r3 %#x %#x %#x %#x r4-r7 %#x %#x %#x %#x r8-r12 %#x %#x %#x %#x %#x sp %#x lr %#x\n", r[0], r[1], r[2], r[3], r[4], r[5],
            r[6], r[7], r[8], r[9], r[10], r[11], r[12], r[13], r[14]);
    a32_module *lm = a32_module_of(&g_rt, r[14]);
    if (lm) fprintf(stderr, "[dm] a32: guest lr is %s+%#x\n", lm->name, r[14] - lm->base);
    uint32_t fa = (uint32_t)(uintptr_t)addr;   /* a bridge address read as data: the name bound there (a data symbol the host replaces by name, or a function used as an object) */
    if ((uintptr_t)addr == fa && fa - g_rt.bridge_lo < 4u * (uint32_t)g_slots)
        fprintf(stderr, "[dm] a32: %#x is the bridge address of %s\n", fa, g_slot[(fa - g_rt.bridge_lo) / 4].name32);
    /* words on the guest stack (the main thread's or any other's) that point into a module: return addresses among them, a backtrace to read with the disassembly */
    uint32_t sp = r[13], seen = 0;
    fprintf(stderr, "[dm] a32: guest stack from %#x:", sp);
    for (uint32_t o = 0, w; o < 0x800 && seen < 24; o += 4) {
        if (plat_mem_read(sp + o, &w, sizeof w)) break;   /* an uncommitted page (nonzero: not copied): the scan ends there */
        a32_module *wm = a32_module_of(&g_rt, w);
        if (wm && w - wm->base < wm->code_lo + 4 * wm->table_n) { fprintf(stderr, " [sp+%#x] %s+%#x", o, wm->name, w - wm->base); seen++; }
    }
    fprintf(stderr, "\n");
}

/* a fault in translated code: the guest instruction and registers to the log, before the crash report (it never claims the fault) */
static int fault_where(void *addr, int is_write, void *uc) {
    ucontext_t *u = uc;
    a32_module *m = NULL;
    uint32_t pc = a32_guest_pc_of(&g_rt, (const void *)(uintptr_t)PLAT_UC_PC(u), &m);
    if (!pc) return 0;
    const uint64_t *x = (const uint64_t *)&PLAT_UC_X(u, 0);
    fprintf(stderr, "[dm] a32: the fault (%s %p) is in the translation of %s+%#x (guest %#x)\n", is_write ? "write" : "read", addr, m->name,
            pc - m->base, pc);
    uint32_t r[15]; for (int i = 0; i < 15; i++) r[i] = (uint32_t)x[i];
    guest_state(addr, r);
    return 0;
}

/* ---- the host calling the game's functions (guest_sym): thunks (a32_bridge.h) that run them on the calling guest thread ---- */
void dm_core_lock_back(void);   /* hle_thread.c */
static __thread a32_ctx *t_cur;   /* the guest thread whose bridge call this host thread is making */
/* 3DECKER-NX: the code addresses on that thread's stack, for a host log line (guest_callers_hook) */
static void host_callers(char *out, size_t n) { if (t_cur) guest_stack(t_cur->r[13], out, n); else if (n) *out = 0; }

/* a crash inside a host function: the game's call that led there (the registers it passed, its lr and stack). The crash report alone names only the host's side */
static void crash_from_call(void *addr) {
    if (!t_cur) return;
    fprintf(stderr, "[dm] a32: the crash is in a host function the game called\n");
    guest_state(addr, t_cur->r);
}
static pthread_mutex_t g_thunk_mu = PTHREAD_MUTEX_INITIALIZER;
static uint32_t g_thunk_fn[A32_THUNKS]; static char *g_thunk_name[A32_THUNKS]; static int g_nthunks;

/* the 32-bit spelling of a 64-bit name: each long (m, l) as int (j, i) or long long (y, x), outside identifiers; a unique match */
static uint32_t sym_narrowed(const char *n64) {
    uint32_t a = a32_sym(&g_rt, n64);
    if (a || strncmp(n64, "_Z", 2)) return a;
    size_t len = strlen(n64);
    int pos[9], np = a32_narrow_positions(n64, pos, 9);
    if (np > 8) return 0;
    char buf[1024];
    if (!np || len >= sizeof buf) return 0;
    uint32_t found = 0; int n = 1;
    for (int b = 0; b < np; b++) n *= 3;
    for (int code = 1; code < n; code++) {   /* each position kept, narrowed to 32 bits or spelled as 64 */
        memcpy(buf, n64, len + 1);
        for (int b = 0, k = code; b < np; b++, k /= 3)
            if (k % 3) buf[pos[b]] = n64[pos[b]] == 'm' ? (k % 3 == 1 ? 'j' : 'y') : (k % 3 == 1 ? 'i' : 'x');
        uint32_t f = a32_sym(&g_rt, buf);
        if (f) { if (found && found != f) return 0; found = f; }
    }
    return found;
}

/* the thunk of guest function fn (made at its first request) */
static void *thunk_for(uint32_t fn, const char *name) {
    pthread_mutex_lock(&g_thunk_mu);
    int i = 0;
    while (i < g_nthunks && g_thunk_fn[i] != fn) i++;
    if (i == g_nthunks) {
        if (i == A32_THUNKS) die("a32: more of the game's functions called by the host than thunks (%d)", A32_THUNKS);
        g_thunk_fn[i] = fn; g_thunk_name[i] = strdup(name); g_nthunks++;
        LOG("a32: the host calls the game's %s (%#x) through thunk %d", name, fn, i);
    }
    pthread_mutex_unlock(&g_thunk_mu);
    return a32_thunk(i);
}

static uint32_t thunk_guest(int i) { return g_thunk_fn[i]; }   /* 0 for one not given; written before the thunk's address leaves thunk_for */

static void *guest_code(const char *name) { uint32_t a = sym_narrowed(name); return a ? (void *)(uintptr_t)a : NULL; }   /* dm_guest_code */

static void *sym_fallback(const char *name) {
    if (!strncmp(name, "_ZTV", 4) || !strncmp(name, "_ZTI", 4) || !strncmp(name, "_ZTS", 4)) return NULL;   /* data, not a function */
    uint32_t fn = sym_narrowed(name);
    return fn ? thunk_for(fn, name) : NULL;
}

static void *callback_thunk(uint32_t fn) {   /* a guest function handed to the host as a callback (a parameter of kind F) */
    a32_module *m = a32_module_of(&g_rt, fn);
    char name[64]; snprintf(name, sizeof name, "callback %s+%#x", m ? m->name : "?", m ? fn - m->base : fn);
    return thunk_for(fn, name);
}

/* ---- the game calling a host function it got as a pointer (a stand-in): NVN's, from nvnBootstrapLoader / nvnDeviceGetProcAddress ---- */
typedef struct { uint64_t host; const char *name; a32_bridge plan; const char *why; _Atomic int called; } far_t;
static far_t *g_far; static uint32_t g_far_mask;
static pthread_once_t g_far_once = PTHREAD_ONCE_INIT;

static void far_index(void) {   /* every NVN function the host gives by name, by its host address */
    const hle_force_ent *boot = force_ent("nvnBootstrapLoader");
    size_t n = sizeof a32_nvnsigs / sizeof *a32_nvnsigs, cap = 1;
    while (cap < 2 * n) cap <<= 1;
    g_far = calloc(cap, sizeof *g_far); g_far_mask = (uint32_t)cap - 1;
    if (!g_far) die("a32: out of memory");
    int planned = 0, refused = 0;
    for (size_t i = 0; boot && i < n; i++) {
        const a32_hostsig *s = &a32_nvnsigs[i];
        if (!s->name[0]) continue;
        void *fn = ((void *(*)(const char *))boot->fn)(s->name);
        if (!fn) continue;
        uint64_t h = (uint64_t)(uintptr_t)fn;
        uint32_t j = (uint32_t)(h >> 2) & g_far_mask;
        while (g_far[j].host && g_far[j].host != h) j = (j + 1) & g_far_mask;
        if (g_far[j].host) continue;   /* two names, one function (a shared stub): the first name's plan */
        g_far[j].host = h; g_far[j].name = s->name;
        g_far[j].why = a32_bridge_plan(&g_far[j].plan, s->name, s->ret, s->params, fn);
        if (g_far[j].why) refused++; else planned++;
    }
    LOG("a32: %d NVN functions callable by a 32-bit game, %d not (%s)", planned, refused, boot ? "nvnBootstrapLoader's" : "no nvnBootstrapLoader");
}

/* ---- host functions the game's code calls as void fn(void *): a host-started guest thread's entry (hle_guestthread.c) ---- */
enum { ENTRIES = 16 };
static struct { uint64_t host; a32_bridge plan; } g_entry[ENTRIES];
static _Atomic int g_nentry;   /* entries are added under g_entry_mu, the count after the entry; a32_host_miss reads without it */
static pthread_mutex_t g_entry_mu = PTHREAD_MUTEX_INITIALIZER;
static void *guest_entry(void (*fn)(void *)) {
    uint64_t h = (uint64_t)(uintptr_t)fn; uint32_t tok;
    if (!a32_proxy_guest(h, &tok)) die("a32: no stand-in for a host thread entry");
    pthread_mutex_lock(&g_entry_mu);
    int i = 0, n = g_nentry; while (i < n && g_entry[i].host != h) i++;
    if (i == n) {
        if (n == ENTRIES) die("a32: more host thread entries than %d", ENTRIES);
        if (a32_bridge_plan(&g_entry[i].plan, "host entry", "v", "p", fn)) die("a32: no plan for a host thread entry");
        g_entry[i].host = h; atomic_store_explicit(&g_nentry, n + 1, memory_order_release);
    }
    pthread_mutex_unlock(&g_entry_mu);
    return (void *)(uintptr_t)tok;
}
static void *guest_malloc(size_t n) { static void *(*m)(size_t); if (!m) m = guest_sym("malloc"); void *p = m ? m(n) : NULL; if (!p) die("a32: the game's malloc gave no %#zx bytes", n); return p; }
static void guest_free(void *p) { static void (*f)(void *); if (!f) f = guest_sym("free"); if (f) f(p); }

/* 3DECKER-NX: the OpenGL functions a 32-bit game took from eglGetProcAddress, by host address: what the game holds is the stand-in of that address, as NVN's (far_index).
   An entry is written under g_gl_mu, its address last; a call looks it up without the lock */
#define GLFAR 1024   /* twice the names there can be (a32_gl_sigs.h), a power of two */
static far_t g_glfar[GLFAR]; static int g_nglfar; static pthread_mutex_t g_gl_mu = PTHREAD_MUTEX_INITIALIZER;
static far_t *gl_far(uint64_t h) {
    uint32_t j = (uint32_t)(h >> 2) & (GLFAR - 1); uint64_t e;
    while ((e = __atomic_load_n(&g_glfar[j].host, __ATOMIC_ACQUIRE)) && e != h) j = (j + 1) & (GLFAR - 1);
    return &g_glfar[j];   /* h's, or the free one it goes in */
}
static void *gl_proc(const char *name) {
    const a32_glsig *sig = a32_gl_sig(name);
    void *fn = sig ? gl_host(sig, name) : NULL;
    if (!fn) {
        static _Atomic int told;
        if (name && atomic_fetch_add(&told, 1) < 40) LOG("a32: eglGetProcAddress(%.60s): %s, a null pointer", name, sig ? "the phone's OpenGL ES does not have it" : "not a function a 32-bit game can be given");
        return NULL;
    }
    pthread_mutex_lock(&g_gl_mu);
    far_t *f = gl_far((uint64_t)(uintptr_t)fn);
    if (!f->host && g_nglfar < GLFAR / 2) {
        f->name = sig->name; f->why = a32_bridge_plan(&f->plan, sig->name, sig->ret, sig->params, fn); f->plan.null_ok = 1;
        __atomic_store_n(&f->host, (uint64_t)(uintptr_t)fn, __ATOMIC_RELEASE); g_nglfar++;
    }
    int ok = f->host != 0;
    pthread_mutex_unlock(&g_gl_mu);
    return ok ? fn : NULL;
}

int a32_host_miss(a32_ctx *c, uint32_t pc) {
    uint64_t h = a32_proxy_host(pc);
    if (h == pc) return 0;
    const a32_bridge *ep = NULL;
    for (int i = 0, n = atomic_load_explicit(&g_nentry, memory_order_acquire); i < n; i++) if (g_entry[i].host == h) ep = &g_entry[i].plan;
    if (ep) {
        a32_ctx *prev = t_cur; t_cur = c;
        const char *why = a32_bridge_call(ep, c);
        t_cur = prev;
        if (why) { LOG("a32: host thread entry stopped: %s", why); return 0; }
        return 1;
    }
    pthread_once(&g_far_once, far_index);
    uint32_t j = (uint32_t)(h >> 2) & g_far_mask;
    while (g_far[j].host && g_far[j].host != h) j = (j + 1) & g_far_mask;
    far_t *f = &g_far[j];
    if (!f->host) f = gl_far(h);   /* 3DECKER-NX */
    if (!f->host) { LOG("a32: the game called host address %#llx (its stand-in %#x), a function the bridge does not know", (unsigned long long)h, pc); return 0; }
    if (f->why) { LOG("a32: host call %s refused: %s", f->name, f->why); return 0; }
    if (first_call(&f->called)) LOG("a32: host call %s (%s → %c)", f->name, f->plan.guest, f->plan.ret);
    static _Atomic int traced;   /* the first calls with their arguments: a 32-bit game's graphics bring-up, readable from the log */
    if (atomic_load_explicit(&traced, memory_order_relaxed) < 400 && strcmp(f->name, "nvnDeviceGetProcAddress") && atomic_fetch_add(&traced, 1) < 400) LOG("a32:   %s(%#x, %#x, %#x, %#x)", f->name, c->r[0], c->r[1], c->r[2], c->r[3]);
    a32_ctx *prev = t_cur; t_cur = c;
    const char *why = a32_bridge_call(&f->plan, c);
    t_cur = prev; if (!prev) dm_core_lock_back();
    if (why) { LOG("a32: host call %s stopped: %s", f->name, why); return 0; }
    return 1;
}

/* thunk i: the guest function on the calling guest thread's stack (below its frame) and TLS; 8 word arguments (the extra are ignored), r0 back */
uint64_t a32_thunk_call(uint64_t i, const uint64_t *x) {
    a32_ctx *cur = t_cur;
    if (!cur) die("a32: the host called the game's %s from a thread that runs no guest code", g_thunk_name[i]);
    a32_ctx *c = malloc(sizeof *c);
    if (!c) die("a32: out of memory");
    *c = *cur;
    c->r[13] = (cur->r[13] - 0x100) & ~7u;
    uint32_t a[8];
    const char *why = a32_thunk_args(g_thunk_name[i], x, a);   /* a host pointer above 4 GB: its stand-in, never its low half */
    if (why) die("a32: the host called the game's %s with %s", g_thunk_name[i], why);
    a32_ctx *prev = t_cur; t_cur = c;
    int stop;
    where_was was = where_guest();
    uint32_t r = a32_call(&g_rt, c, g_thunk_fn[i], 8, a, &stop);
    where_host(was);
    t_cur = prev;
    if (stop != A32_STOP_RETURN) {
        a32_module *m = a32_module_of(&g_rt, c->next_pc);
        die("a32: the game's %s, called by the host, stopped %s at %s+%#x", g_thunk_name[i], a32_stop_name(stop), m ? m->name : "?",
            m ? c->next_pc - m->base : c->next_pc);
    }
    free(c);
    return r;
}

/* ---- the game's other threads (svc CreateThread / StartThread): their entries run through the a32 runtime ---- */
static void *low_stack(size_t size);
static void *low_try(size_t size);
static void low_stack_free(void *stack, size_t size);
static a32_low g_low;   /* the host's memory below 4 GB (a32_low.h) */
static uint32_t low_reserve(uint32_t size);
static uint32_t low_heap_top(uint32_t size, uint32_t *got);
static pthread_mutex_t g_tlr_mu = PTHREAD_MUTEX_INITIALIZER;
static void thread_enter(uint64_t entry, uint64_t arg, uint64_t sp) {
    a32_ctx *c = calloc(1, sizeof *c);
    if (!c) die("a32: out of memory");
    pthread_mutex_lock(&g_tlr_mu); c->tpidruro = a32_os_tlr_new(&g_os); pthread_mutex_unlock(&g_tlr_mu);
    if (!c->tpidruro) die("a32: no thread local region left for a new thread");
    c->r[0] = (uint32_t)arg; c->r[13] = (uint32_t)sp & ~7u;
    c->fpscr = g_main.fpscr;
    int stop = a32_run(&g_rt, c, (uint32_t)entry);   /* ExitThread ends the thread inside its svc: a return is a stop */
    a32_module *m = a32_module_of(&g_rt, c->next_pc);
    a32_module *lm = a32_module_of(&g_rt, c->r[14]);
    die("a32: a game thread (entry %#x) stopped %s at %s+%#x, lr %s+%#x, r0-r3 %#x %#x %#x %#x", (uint32_t)entry, a32_stop_name(stop), m ? m->name : "?",
        m ? c->next_pc - m->base : c->next_pc, lm ? lm->name : "?", lm ? c->r[14] - lm->base : c->r[14], c->r[0], c->r[1], c->r[2], c->r[3]);
}

/* ---- 3DECKER-NX: a game's sead heaps (DM_A32_HEAP_LOG, DM_A32_HEAP_CAP). A phone whose Android 13 leaves 1,568 MB below 4 GB (AYN Thor, MANGMI Pocket Max: reports
   260, 286) cannot give more: the runtime's JIT code caches lie right below the largest free range, and the game's heap is one range (nninitStartup sets the whole heap,
   sead's root heap is all of it but malloc's 32 MB). New Super Mario Bros. U Deluxe needs more than 1,632 MB of it because of its fixed-size heaps (SoundHeap 360 MB,
   CourseSelectCacheMgr 180 MB, CourseCacheMgr 70 MB): the heaps made with size 0 get the rest, and the rest runs out at the start. DM_A32_HEAP_LOG=1 logs every heap the game
   makes and, 20 s, 1, 3 and 10 min in, how much of each it has touched; DM_A32_HEAP_CAP=<name>:<MB>[,...] makes the named heaps smaller, only when the heap region is
   below 1,696 MB (the [RED] line's phones), so the rest heaps get what they need. Through an entry hook of sead::ExpHeap::create's forwarder (a32_module_hook), for the
   builds below only ---- */
/* fit, fit_floor: the heaps DM_A32_HEAP_FIT=1 (the profile's option) makes smaller, in this order, by what the region lacks of 1,760 MB, and the least each may have */
/* try_alloc, w_try: ExpHeap::tryAlloc(this, size, alignment) (the vtable's +0x18), whose first word is push {r4-r11, lr}: hooked to log the allocations that fail */
typedef struct { const char *module, *build, *game; uint32_t fwd, body, w_fwd, w_fwd2, w_body; const char *fit[2]; uint32_t fit_floor[2], try_alloc, w_try, closes; uint32_t out_size, at_create, w_at, alone; } heap_create_site;
static const heap_create_site k_heap_create[] = {
    /* New Super Mario Bros. U Deluxe 1.0.2: sead::ExpHeap::create(size, name, parent, alignment, direction, enable_lock) at main+0x8f5d68 and its forwarder at
       main+0x8f5d44 (push {fp, lr}; sub sp, sp, #8; the two stack arguments copied; bl; ...), which 63 of its 69 calls use (SoundHeap at main+0x23698).
       SoundHeap (360 MB) holds SoundHeapSub, made with SoundHeap's free size less 10 MB (main+0x8072a0), into which the sound system loads Sound.bfsar's data (the file is
       338 MiB). Galaxy Z Fold6, 2026-12-22, DM_A32_HEAP_MB=1568 and SoundHeap at 224 MB: SoundHeapSub 214 MB, 211 MB of it touched in 3 min, title and demo levels at 60 fps,
       no crash. 224 MB is the floor: the least run. CourseCacheMgr (70 MB, made again for each course, main+0x81af40) gets the course and its actors' resources from a
       "loadThread" (main+0x81b070: the "%d-%d" course file, then each layer's actors through main+0x817728). At 1,546 MB the rest still ran out (TaskHeap, 60 s); with
       CourseCacheMgr at 24 MB the demo ran 10 min over several courses with no failed allocation. What the loader does when its heap is full was not read: 24 MB is the
       floor measured, not proven for every course. CourseSelectCacheMgr (180 MB) stays: not read */
    {"main", "aee6dccc06d9c05b42061e2019123a61", "New Super Mario Bros. U Deluxe 1.0.2", 0x8f5d44, 0x8f5d68, 0xE92D4800u, 0xE24DD008u, 0xE92D4BF0u, {"SoundHeap", "CourseCacheMgr"}, {224u << 20, 24u << 20},
     0x8f682c, 0xE92D4FF0u,
     1230u << 20 /* report 3841: closed at the title with both cuts, after 300 frames; 906 MB (3376, 3377) at its start. Nothing is known from there to 1,546 MB, which ran */,
     /* DM_A32_POOL_OUT=1: SoundHeap whole in another free range. ExpHeap::create(address, size, name, enable_lock) at main+0x8f6050 (no parent, as the root heap's own, its two
        callers: main+0x8fa744, main+0x8fa84c), and the list of heaps without a parent other than the root (count, room for 4, their addresses; main+0xcceec0) that finding the heap
        of a pointer reads after the root's (main+0x8faa10) and nothing else in the game fills */
     0x16808000u, 0x8f6050, 0xE92D48F0u, 0xcceec0},   /* ExpHeap's vtable at main+0xc5c8b8 (the GOT slot main+0xc798fc, ExpHeap::create stores it) */
};
enum { HOOK_SLOT0 = 0x3FC0, HEAPS_MAX = 512, CAPS_MAX = 16 };   /* the hooks' bridge addresses: bridge_lo + 0xFF00 on, below stop_pc (bind keeps the slots under them) */
static uint32_t g_heap_body, g_heap_region; static const heap_create_site *g_heap_site; static int g_heap_fit;
static uint32_t g_out_at, g_out_size;   /* DM_A32_POOL_OUT: the block of the first fit heap outside the heap region and its size; g_out_at goes to 0 once the heap is made in it */
static uint32_t heap_room(void) { return g_heap_region + g_out_size; }   /* what the game has as it were: nothing is cut for what lies outside */
static uint32_t g_fit_size[2];   /* each fit heap's size as first asked (0 until then): a later heap's cut is what the earlier ones' floors leave */
static struct { char name[48]; uint32_t at, size, asked; } g_heaps[HEAPS_MAX];
static _Atomic int g_nheaps; static int g_heap_log;
static struct { char name[48]; uint32_t bytes; } g_caps[CAPS_MAX]; static int g_ncaps;
static void guest_cstr(uint32_t a, char *out, size_t n) {
    snprintf(out, n, "?");
    if (a < 0x10000u) return;
    size_t i = 0; const volatile char *p = (const volatile char *)(uintptr_t)a;
    for (; i + 1 < n && p[i] >= 0x20 && p[i] < 0x7F; i++) out[i] = p[i];
    out[i] = 0; if (!i) snprintf(out, n, "?");
}
enum { HEAP_ENOUGH = 0x6A000000u, HEAP_WANT = 0x6E000000u };   /* 1,696 MB: New Super Mario Bros. U Deluxe ran with it; 1,632 MB crashed (Galaxy Z Fold6, DM_A32_HEAP_MB) */
static uint32_t heap_cap(const char *name, uint32_t size, const char **why) {
    *why = "";
    if (!size) return size;
    if (heap_room() >= HEAP_ENOUGH) {
        if (g_heap_fit && g_heap_site && !strcmp(name, g_heap_site->fit[0]))
            LOG("a32: heap %s left at %u MB (DM_A32_HEAP_FIT): the heap region is %u MB%s, enough", name, size >> 20, g_heap_region >> 20, g_out_size ? " and the sound memory lies outside" : "");
        return size;
    }
    for (int i = 0; i < g_ncaps; i++) if (!strcmp(g_caps[i].name, name)) { *why = "DM_A32_HEAP_CAP"; return g_caps[i].bytes < size ? g_caps[i].bytes : size; }   /* the manual cap wins */
    for (int f = 0; g_heap_fit && g_heap_site && f < 2; f++) {
        if (!g_heap_site->fit[f] || strcmp(name, g_heap_site->fit[f])) continue;
        /* cut towards 1,760 MB, not the 1,696 MB gate: a 1,568 MB region with SoundHeap at 232 MB (1,696 MB as it were) crashed 80 s into the demo, at 224 MB it ran 3 min */
        uint32_t cut = (HEAP_WANT - heap_room() + 0x1FFFFFu) & ~0x1FFFFFu, earlier = 0;
        if (!g_fit_size[f]) g_fit_size[f] = size;
        for (int e = 0; e < f; e++) {   /* what the heaps before it gave (their whole cut down to the floor, as asked the first time) */
            uint32_t sz = g_fit_size[e], fl = g_heap_site->fit_floor[e];
            earlier += sz > fl ? sz - fl : 0;
        }
        uint32_t left = cut > earlier ? cut - earlier : 0, want = size > left ? size - left : 0;
        if (want < g_heap_site->fit_floor[f]) want = g_heap_site->fit_floor[f];
        if (want > size) want = size;
        *why = "DM_A32_HEAP_FIT";
        int last = f == 1 || !g_heap_site->fit[f + 1];
        LOG("%sa32: DM_A32_HEAP_FIT: the heap region is %u MB, %u MB short of 1,760 MB (%u MB of it from the heaps before): %s %u MB instead of %u MB (at least %u MB)%s",
            last && size - want < left ? "[RED] " : "", g_heap_region >> 20, cut >> 20, earlier >> 20, name, want >> 20, size >> 20, g_heap_site->fit_floor[f] >> 20,
            last && size - want < left ? "; the rest of the shortfall stays, the game may still run out" : "");
        return want;
    }
    return size;
}
/* DM_A32_POOL_OUT: the first fit heap in the block outside the heap region. 0: not made, and the block is given back */
static uint32_t heap_outside(a32_ctx *c, const char *name, uint32_t size) {
    const heap_create_site *h = g_heap_site;
    if (!g_out_at || !h || size != h->out_size || strcmp(name, h->fit[0])) return 0;
    uint32_t base = g_heap_body - h->body, sp = c->r[13], at = g_out_at, heap = 0, was[5] = {c->r[0], c->r[1], c->r[2], c->r[3], c->r[14]}; g_out_at = 0;
    volatile uint32_t *l = (volatile uint32_t *)(uintptr_t)(base + h->alone);   /* count, room, addresses */
    if (l[2] && l[0] < l[1] && l[1] <= 16) {
        uint32_t a[4] = {at, size, c->r[1], *(volatile uint32_t *)(uintptr_t)(sp + 4) & 0xFF}; int stop;
        heap = a32_call(&g_rt, c, base + h->at_create, 4, a, &stop); c->r[13] = sp;
        if (stop != A32_STOP_RETURN) { LOG("[RED] a32: sead::ExpHeap::create at an address stopped %s at %#x", a32_stop_name(stop), c->next_pc); heap = 0; }
    }
    if (!heap) {   /* as if nothing had been tried: the caller makes it as before */
        memcpy(c->r, was, 4 * sizeof *was); c->r[14] = was[4];
        LOG("[RED] a32: heap %s not made outside the heap region (list %u of %u): made in it, smaller", name, l[0], l[1]);
        munmap((void *)(uintptr_t)at, g_out_size); g_out_size = 0; return 0;
    }
    g_os.far_lo = at; g_os.far_size = size;
    uint32_t n = l[0]; *(volatile uint32_t *)(uintptr_t)(l[2] + 4 * n) = heap; __atomic_store_n(&l[0], n + 1, __ATOMIC_RELEASE);
    LOG("a32: heap %s made whole, %u MB at %#x, outside the heap region (DM_A32_POOL_OUT; the heap region is %u MB)", name, size >> 20, heap, g_heap_region >> 20);
    return heap;
}
static int heap_create_hook(a32_ctx *c) {
    uint32_t size = c->r[0], lr = c->r[14], sp = c->r[13], ns = c->r[1] ? *(volatile uint32_t *)(uintptr_t)(c->r[1] + 4) : 0;
    char name[48]; guest_cstr(ns, name, sizeof name);
    uint32_t out = heap_outside(c, name, size);
    const char *why = ""; uint32_t want = out ? size : heap_cap(name, size, &why);
    uint32_t a[6] = {want, c->r[1], c->r[2], c->r[3], *(volatile uint32_t *)(uintptr_t)sp, *(volatile uint32_t *)(uintptr_t)(sp + 4)};
    int stop = A32_STOP_RETURN; uint32_t heap = out ? out : a32_call(&g_rt, c, g_heap_body, 6, a, &stop);
    c->r[13] = sp;
    if (stop != A32_STOP_RETURN) { LOG("a32: sead::ExpHeap::create of %s stopped %s at %#x", name, a32_stop_name(stop), c->next_pc); return 0; }
    c->r[0] = heap; c->next_pc = lr;
    a32_module *lm = a32_module_of(&g_rt, lr);
    if (want != size) LOG("a32: heap %s made %u MB instead of %u MB (%s; the heap region is %u MB)%s", name, want >> 20, size >> 20, why, g_heap_region >> 20, heap ? "" : ": none made");
    if (g_heap_log && (size >= 0x100000u || !size))
        LOG("a32: heap %s: %u KB asked%s, at %#x, from %s+%#x", name, size >> 10, size ? "" : " (the rest of its parent)", heap, lm ? lm->name : "?", lm ? lr - lm->base : lr);
    int k = atomic_load(&g_nheaps);
    if (heap && k < HEAPS_MAX && atomic_compare_exchange_strong(&g_nheaps, &k, k + 1)) {
        snprintf(g_heaps[k].name, sizeof g_heaps[k].name, "%s", name); g_heaps[k].at = heap; g_heaps[k].asked = size;
        g_heaps[k].size = want;   /* sead puts the heap object at the start of its block of want bytes; 0 (the rest of the parent): its size is not known here */
    }
    return 1;
}
/* the failed allocations of the game's ExpHeaps, which a null pointer in the crash that follows does not name: the hook runs ExpHeap::tryAlloc itself (its push done
   here, then on from its second word) and logs a null result with the heap's name. On with DM_A32_HEAP_LOG, or DM_A32_HEAP_FIT on a short region */
static uint32_t g_try_alloc; static _Atomic unsigned g_alloc_fails;
static int try_alloc_hook(a32_ctx *c) {
    uint32_t self = c->r[0], size = c->r[1], align = c->r[2], lr = c->r[14], sp = c->r[13] - 36;
    volatile uint32_t *st = (volatile uint32_t *)(uintptr_t)sp;
    for (int i = 0; i < 8; i++) st[i] = c->r[4 + i];
    st[8] = g_rt.stop_pc; c->r[13] = sp;   /* push {r4-r11, lr} with lr = the stop address: its pop {r4-r11, pc} ends the run */
    int stop = a32_run(&g_rt, c, g_try_alloc + 4);
    if (stop != A32_STOP_RETURN) { LOG("a32: ExpHeap::tryAlloc stopped %s at %#x", a32_stop_name(stop), c->next_pc); return 0; }
    c->next_pc = lr;
    if (!c->r[0]) {
        unsigned n = atomic_fetch_add(&g_alloc_fails, 1);
        if (n < 64 || !(n & (n - 1))) {
            const char *name = "?"; int k = atomic_load(&g_nheaps);
            for (int i = 0; i < k; i++) if (g_heaps[i].at == self) name = g_heaps[i].name;
            a32_module *lm = a32_module_of(&g_rt, lr);
            LOG("[RED] a32: heap %s (%#x) could not give %u KB (alignment %d), failure %u, the heap region %u MB; called from %s+%#x", name, self, size >> 10, (int)align, n + 1,
                g_heap_region >> 20, lm ? lm->name : "?", lm ? lr - lm->base : lr);
        }
    }
    return 1;
}
static void *heap_log_thread(void *p) {
    (void)p;
    static const unsigned at[] = {20, 60, 180, 600}; unsigned slept = 0;
    for (size_t t = 0; t < sizeof at / sizeof *at; t++) {
        sleep(at[t] - slept); slept = at[t];
        int how = 0, n = atomic_load(&g_nheaps);
        uint64_t all = g_os.heap_size ? a32_mem_touched(g_os.heap_lo, g_os.heap_size, &how) : 0;
        LOG("a32: heaps at %u s: %llu MB of the game's %u MB heap touched (%s), %d heaps made", at[t], (unsigned long long)(all >> 20), g_os.heap_size >> 20,
            how ? "pagemap: in memory or swapped" : "mincore: in memory only", n);
        for (int i = 0; i < n; i++) {
            if (g_heaps[i].size < (8u << 20)) continue;
            uint64_t u = a32_mem_touched(g_heaps[i].at, g_heaps[i].size, NULL);
            LOG("a32:   heap %s %u MB at %#x: %llu MB touched", g_heaps[i].name, g_heaps[i].size >> 20, g_heaps[i].at, (unsigned long long)(u >> 20));
        }
    }
    return NULL;
}
/* ---- 3DECKER-NX: games without that sead site whose start asks for fixed sizes a short region cannot give (DM_A32_HEAP_FIT=1, their profile's option; reports 244, 266,
   422, 446, 462 and 358). Entry hooks as above, the function's first word (a push) done here, then on from its second word ----
   Luigi's Mansion 2 HD 1.0.0 (main a71ec0b9...): its GPU memory pools have fixed sizes (main+0x6c5558: pool, size, alignment, flags, name), made in this order:
   TransientMemoryPool 342 MB (three frames of the 114 MB main+0x6d3678 sets; a counter per frame, main+0x6d2c18), TextureMemoryPool 450 MB (a free list over it made with
   the same size, main+0x6c3a94: capacity at +0, used at +4), ModelMemoryPool 128 MB. On 1,566-1,568 MB the last gets no memory and the game writes through its null address.
   Pikmin 3 Deluxe 1.2.0 (main d467f5ad...): a block of 52 MB, then sead's GameFramework::initialize (main+0x10bb4fc) with a root heap of 1,545 MB (main+0x584): 1,597 MB */
enum { LM2_POOL = 0x6c5558, LM2_POOL_GOT = 0x6c558c, LM2_LIST = 0x6c3a94, LM2_TRANSIENT = 0x3818ac8, LM2_TRANSIENT_LR = 0x6d29f4, LM2_TEXTURE_LR = 0x6c8980, LM2_LIST_LR = 0x6c8aa8,
       LM2_TRANSIENT_FRAME = 0x7200000, LM2_TEXTURE = 0x1C200000, LM2_CLIP_RET = 0x69cfb0, LM2_CLIP_INIT = 0x69cfc8, LM2_CLIP_FAIL = 0x69d060, LM2_MALLOC = 0x6be4bc,
       LM2_FREE = 0x6be4d0, LM2_CLIP = 96 << 20, LM2_CLIP_FLOOR = 16 << 20, LM2_CLIP_STEP = 8 << 20, LM2_CLIP_SPARE = 8 << 20, P3_INIT = 0x10bb4fc, P3_ROOT = 0x60900000, P3_BLOCK = 0x3400000 };
static const uint32_t LM2_LEAST = 1546u << 20;   /* the smallest region the game was seen to run on with the smaller textures; every report above it stays as it was */
static const uint32_t LM2_CAPTURE_WANT = 1668u << 20;   /* a preparation's start asks for the pool outside by itself under this: on 1,576 MB, with the smaller textures, 4.9 MB of heap
   were free when the clip player asked for its 96 (report 3588), so from about 92 MB more on it gets them */
static const uint32_t k_lm2_frame_floor = 114u << 20, k_lm2_texture_floor = 386u << 20;   /* the least each may have. Galaxy Z Fold6, 2026-12-23: 14 min of a mission used at most
   112.6 MB of a frame (so nothing is cut there) and 384 MB of textures from the title on, never more; with 386 the game ran on a region of 1,546 and of 1,566 MB (reports 422, 446, 462) */
static a32_module *g_fix_main; static int g_fix_lm2, g_fix_p3;
static uint32_t g_lm2_at;   /* the transient pool's block outside the heap, until the pool takes it */
static uint32_t g_lm2_frame = LM2_TRANSIENT_FRAME, g_lm2_texture = LM2_TEXTURE, g_lm2_list, g_lm2_list_peak, g_lm2_frame_peak;
static void push_and_go_on(a32_ctx *c, uint32_t off, uint32_t regs) {   /* push {regs} (fp and lr among them), then the function from its second word */
    uint32_t sp = c->r[13], n = (uint32_t)__builtin_popcount(regs);
    volatile uint32_t *st = (volatile uint32_t *)(uintptr_t)(sp - 4 * n);
    for (int i = 0; i < 16; i++) if (regs >> i & 1) *st++ = c->r[i];
    c->r[13] = sp - 4 * n; c->next_pc = g_fix_main->base + off + 4;
}
/* A block of `size` in a free range other than the heap region; tail: the end of ART's region space is given back first when no range has room. 64 MB must stay free below
   4 GB for the host's own blocks and thread stacks. 0: none */
static uint32_t second_range(uint32_t size, int tail) {
    uint32_t lo, hi, at = a32_mem_reserve(size, 0x200000u);
    if (!at && tail && a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, NULL) && a32_mem_give_back(lo, hi)) {
        LOG("a32: the unused end of Android's region space given back for the game's transient memory (%#x-%#x, %u MB)", lo, hi, (hi - lo) >> 20);
        at = a32_mem_reserve(size, 0x200000u);
    }
    if (!at) return 0;
    a32_gap g[256]; int n = a32_mem_gaps(g, 256); uint64_t left = 0; for (int i = 0; i < n; i++) left += g[i].hi - g[i].lo;
    if (left < (64u << 20) || a32_mem_commit(at, size, PROT_READ | PROT_WRITE)) { munmap((void *)(uintptr_t)at, size); return 0; }
    return at;
}
/* The 342 MB of Luigi's Mansion 2 HD's transient pool: on the phones whose region is so short that the game cannot start even with the smaller textures (1,306-1,309 MB,
   reports 267 and 327) */
static uint32_t lm2_second_range(void) { return second_range(3u * LM2_TRANSIENT_FRAME, 1); }
static int lm2_pool_hook(a32_ctx *c) {
    uint32_t from = c->r[14] - g_fix_main->base;
    if (from == LM2_TRANSIENT_LR && c->r[1] == 3u * LM2_TRANSIENT_FRAME && g_lm2_at) {   /* main+0x6c5558 up to its aligned malloc's return, with the block of the second range */
        uint32_t pool = c->r[0], size = c->r[1]; push_and_go_on(c, LM2_POOL, 0x48F0u);
        c->r[11] = c->r[13] + 0x10; c->r[13] -= 0x40; c->r[4] = pool; c->r[6] = c->r[3]; c->r[1] = size;
        *(volatile uint32_t *)(uintptr_t)(pool + 0x104) = size;
        LOG("a32: GPU memory pool of %u MB (transient) at %#x, outside the game's heap", size >> 20, g_lm2_at);
        c->r[0] = g_lm2_at; g_lm2_at = 0; c->next_pc = g_fix_main->base + LM2_POOL_GOT;
        return 1;
    }
    if (from == LM2_TRANSIENT_LR && c->r[1] == 3u * LM2_TRANSIENT_FRAME && g_lm2_frame != LM2_TRANSIENT_FRAME) {
        volatile uint32_t *per = (volatile uint32_t *)(uintptr_t)(g_fix_main->base + LM2_TRANSIENT + 0x10);
        if (*per == LM2_TRANSIENT_FRAME) { *per = g_lm2_frame; c->r[1] = 3u * g_lm2_frame; }
        else LOG("[RED] a32: Luigi's Mansion 2 HD: the transient memory of a frame is %#x, not %#x: left alone", *per, LM2_TRANSIENT_FRAME);
    } else if (from == LM2_TEXTURE_LR && c->r[1] == LM2_TEXTURE) c->r[1] = g_lm2_texture;
    char name[48]; guest_cstr(*(volatile uint32_t *)(uintptr_t)c->r[13], name, sizeof name);
    LOG("a32: GPU memory pool %s: %u MB", name, c->r[1] >> 20);
    push_and_go_on(c, LM2_POOL, 0x48F0u);
    return 1;
}
static int lm2_list_hook(a32_ctx *c) {
    if (c->r[14] - g_fix_main->base == LM2_LIST_LR && c->r[1] == LM2_TEXTURE) { c->r[1] = g_lm2_texture; __atomic_store_n(&g_lm2_list, c->r[0], __ATOMIC_RELEASE); }
    push_and_go_on(c, LM2_LIST, 0x48F0u);
    return 1;
}
/* The Pause menu's Guide clips (and Prepare's capture start, which opens one to compile the clip player's shaders): the player (main+0x69cf90) asks malloc for one block of
   96 MB, a StandardAllocator of its own for the GLSLC compiler, its command memory and the clip's textures. On a short region it gets null, returns an error nobody looks at, and
   the next frame locks a mutex at null+0x20 (sdk+0x14b4fc; reports 267 and 327: 0.9 MB free, five minutes into the capture start). Hooked where malloc returns: a block it
   gave goes on as before; for null a smaller one is asked for, the largest that leaves LM2_CLIP_SPARE to the game (a32_fit_block) */
static uint32_t lm2_clip_try(void *u, uint32_t size) {
    a32_ctx *c = u; int stop; uint32_t p = a32_call(&g_rt, c, g_fix_main->base + LM2_MALLOC, 1, &size, &stop);
    return stop == A32_STOP_RETURN ? p : 0;
}
static void lm2_clip_free(void *u, uint32_t p) { int stop; a32_call(&g_rt, u, g_fix_main->base + LM2_FREE, 1, &p, &stop); }
static int lm2_clip_hook(a32_ctx *c) {
    uint32_t got = c->r[0], size = LM2_CLIP, self = c->r[4], sp = c->r[13], fp = c->r[11];
    if (!got) {
        got = a32_fit_block(LM2_CLIP, LM2_CLIP_FLOOR, LM2_CLIP_STEP, LM2_CLIP_SPARE, &size, lm2_clip_try, lm2_clip_free, c);
        if (got) LOG("a32: Luigi's Mansion 2 HD's clip player: %u MB instead of 96 MB, which the game's memory no longer had (DM_A32_HEAP_FIT)", size >> 20);
        else LOG("[RED] a32: Luigi's Mansion 2 HD's clip player: not even %u MB left for it", LM2_CLIP_FLOOR >> 20);
    }
    *(volatile uint32_t *)(uintptr_t)(self + 0x24) = got;   /* cmp r0, #0; str r0, [r4, #0x24]; beq the error's return */
    c->r[13] = sp; c->r[11] = fp; c->r[4] = self; c->r[0] = got;
    if (!got) { c->next_pc = g_fix_main->base + LM2_CLIP_FAIL; return 1; }
    c->r[1] = got; c->r[0] = self; c->r[2] = size;          /* mov r1, r0; mov r0, r4; mov r2, #0x6000000; then bl StandardAllocator::Initialize */
    c->next_pc = g_fix_main->base + LM2_CLIP_INIT;
    return 1;
}
static int p3_init_hook(a32_ctx *c) {
    volatile uint32_t *root = (volatile uint32_t *)(uintptr_t)c->r[0];
    uint32_t room = g_heap_region - P3_BLOCK - 0x200000u;
    if (*root == P3_ROOT && room < P3_ROOT) {
        LOG("a32: DM_A32_HEAP_FIT: Pikmin 3 Deluxe's root heap %u MB instead of %u MB (the heap region is %u MB)", room >> 20, P3_ROOT >> 20, g_heap_region >> 20);
        *root = room;
    }
    push_and_go_on(c, P3_INIT, 0x4800u);
    return 1;
}
/* how much of the two pools the game uses: read every 4 ms (a frame's counter goes back to 0 at its end, so a short peak can be missed: the pages touched tell the rest) */
static void *lm2_use_thread(void *p) {
    (void)p; unsigned next = 20;
    for (unsigned ms = 0;; ms += 4) {
        usleep(4000);
        uint32_t list = __atomic_load_n(&g_lm2_list, __ATOMIC_ACQUIRE);
        if (list) {
            uint32_t used = *(volatile uint32_t *)(uintptr_t)(list + 4), at = *(volatile uint32_t *)(uintptr_t)(g_fix_main->base + LM2_TRANSIENT + 0x30);
            if (used > g_lm2_list_peak) g_lm2_list_peak = used;
            if (at > g_lm2_frame_peak) g_lm2_frame_peak = at;
        }
        if (ms / 1000 < next) continue;
        uint32_t base = *(volatile uint32_t *)(uintptr_t)(g_fix_main->base + LM2_TRANSIENT + 0x28);
        uint64_t touched = base ? a32_mem_touched(base, 3u * g_lm2_frame, NULL) : 0;
        LOG("a32: pools at %u s: textures at most %u of %u MB, transient at most %u KB of a frame's %u MB (%llu MB of the three frames touched)", next, g_lm2_list_peak >> 20,
            g_lm2_texture >> 20, g_lm2_frame_peak >> 10, g_lm2_frame >> 20, (unsigned long long)(touched >> 20));
        next += next < 60 ? 20 : 60;
    }
    return NULL;
}
static int fix_hook(a32_module *m, uint32_t off, uint32_t word, int slot) {
    uint32_t k = (off - m->code_lo) / 4;
    if (*(const volatile uint32_t *)(uintptr_t)(m->base + off) != word || k + 1 >= m->table_n || !m->table[k + 1]) return -1;
    return a32_module_hook(m, off, slot, g_rt.bridge_lo + 4u * (HOOK_SLOT0 + (uint32_t)slot));
}
/* the clip player's hook: only where the code is the one read (the words at both ends of what the hook does itself) and each address it goes on at has a translation */
static int lm2_clip_install(a32_module *m) {
    static const uint32_t at[] = {LM2_CLIP_RET - 8, LM2_CLIP_RET, LM2_CLIP_RET + 4, LM2_CLIP_RET + 8, LM2_CLIP_RET + 12, LM2_CLIP_RET + 16, LM2_CLIP_RET + 20};
    static const uint32_t w[] = {0xE3A00406u /* mov r0, #0x6000000 */, 0xE3500000u /* cmp r0, #0 */, 0xE5840024u /* str r0, [r4, #0x24] */, 0x0A000028u /* beq the error */,
                                 0xE1A01000u /* mov r1, r0 */, 0xE1A00004u /* mov r0, r4 */, 0xE3A02406u /* mov r2, #0x6000000 */};
    for (size_t i = 0; i < sizeof at / sizeof *at; i++) if (*(const volatile uint32_t *)(uintptr_t)(m->base + at[i]) != w[i]) return -1;
    static const uint32_t to[] = {LM2_CLIP_INIT, LM2_CLIP_FAIL, LM2_MALLOC, LM2_FREE};
    for (size_t i = 0; i < sizeof to / sizeof *to; i++) { uint32_t k = (to[i] - m->code_lo) / 4; if (k >= m->table_n || !m->table[k]) return -1; }
    return a32_module_hook(m, LM2_CLIP_RET, 0, g_rt.bridge_lo + 4u * HOOK_SLOT0);
}
/* 1 when the game is one of the two */
static int fixed_pools_install(void) {
    a32_module *m = NULL;
    for (int i = 0; i < g_rt.n_mods; i++) if (!strcmp(g_rt.mods[i].name, "main")) m = &g_rt.mods[i];
    int lm2 = m && !strcmp(m->build_id, "a71ec0b9ff4f54cb41a5de4cf7472d89"), p3 = m && !strcmp(m->build_id, "d467f5ad367bbee88c51f8c468143cf2");
    if (!lm2 && !p3) return 0;
    int short_region = g_heap_region < (lm2 ? HEAP_WANT : P3_ROOT + P3_BLOCK + 0x200000u);
    g_fix_main = m;
    if (p3) {
        if (!g_heap_fit || !short_region) return 1;
        if (fix_hook(m, P3_INIT, 0xE92D4800u, 2)) { LOG("[RED] a32: DM_A32_HEAP_FIT: main+%#x is not Pikmin 3 Deluxe's init; not hooked", P3_INIT); return 1; }
        g_fix_p3 = 1; return 1;
    }
    if (!g_heap_log && !(g_heap_fit && short_region)) return 1;
    if (g_heap_fit && short_region) {   /* transient first (its floor: nothing), then the textures by what is left */
        uint32_t kg = (LM2_POOL_GOT - m->code_lo) / 4;   /* below LM2_LEAST the smaller textures alone are not enough */
        /* DM_A32_POOL_OUT, a test: the same on every short region (#2132: 1,550 MB, 0.4 MB of heap free, six requests refused, no sound). The preparation's start does it without
           the option: it has to open a clip, and with the pool in the heap the clip player gets no memory (reports 267, 327, 3588) */
        int asked = a32_pool_asked(getenv("DM_A32_POOL_OUT"), getenv("DM_GLSLC_CAPTURE"));
        if (a32_pool_outside(g_heap_region, LM2_LEAST, asked == 2 ? LM2_CAPTURE_WANT : HEAP_WANT, asked) && kg < m->table_n && m->table[kg] && *(const volatile uint32_t *)(uintptr_t)(m->base + LM2_POOL_GOT) == 0xE3500000u) g_lm2_at = lm2_second_range();
        if (asked == 2) LOG("a32: a preparation's start: the transient memory %s", g_lm2_at ? "goes outside the game's heap" : "stays in the game's heap (room enough, or no other free range for it)");
        uint32_t region = g_heap_region + (g_lm2_at ? 3u * LM2_TRANSIENT_FRAME : 0);
        uint32_t lack = region < HEAP_WANT ? (HEAP_WANT - region + 0xFFFFFu) & ~0xFFFFFu : 0, cut = (lack + 2) / 3;
        cut = (cut + 0xFFFFFu) & ~0xFFFFFu;
        if (cut > LM2_TRANSIENT_FRAME - k_lm2_frame_floor) cut = LM2_TRANSIENT_FRAME - k_lm2_frame_floor;
        g_lm2_frame = LM2_TRANSIENT_FRAME - cut; lack = lack > 3 * cut ? lack - 3 * cut : 0;
        if (lack > LM2_TEXTURE - k_lm2_texture_floor) lack = LM2_TEXTURE - k_lm2_texture_floor;
        g_lm2_texture = LM2_TEXTURE - lack;
    }
    const char *cp = getenv("DM_A32_POOL_CAP"); unsigned f = 0, x = 0;   /* a test: <MB of transient memory a frame>,<MB of textures> */
    if (cp && sscanf(cp, "%u,%u", &f, &x) == 2 && f >= 8 && f <= 114 && x >= 64 && x <= 450) { g_lm2_frame = f << 20; g_lm2_texture = x << 20; }
    if (fix_hook(m, LM2_POOL, 0xE92D48F0u, 2) || fix_hook(m, LM2_LIST, 0xE92D48F0u, 3)) {
        LOG("[RED] a32: DM_A32_HEAP_FIT: Luigi's Mansion 2 HD's pool code is not where it was; nothing changed"); return 1; }
    g_fix_lm2 = 1;
    if (g_heap_fit && short_region && lm2_clip_install(m)) LOG("[RED] a32: DM_A32_HEAP_FIT: Luigi's Mansion 2 HD's clip player is not where it was; its 96 MB stay as they are");
    LOG("a32: Luigi's Mansion 2 HD's pools: transient 3 x %u MB instead of 3 x 114 MB, textures %u MB instead of 450 MB (the heap region is %u MB)", g_lm2_frame >> 20,
        g_lm2_texture >> 20, g_heap_region >> 20);
    pthread_t th;
    if (g_heap_log && !pthread_create(&th, NULL, lm2_use_thread, NULL)) pthread_detach(th);
    return 1;
}
/* the end the player reads the reason of (dm/tools/log_rules.tsv a32-too-short): before the game's first instruction, so nothing of a save is open */
static void too_short_stop(void) {
    for (size_t s = 0; s < sizeof k_heap_create / sizeof *k_heap_create; s++) for (int i = 0; i < g_rt.n_mods; i++) {
        const heap_create_site *h = &k_heap_create[s];
        if (strcmp(g_rt.mods[i].name, h->module) || strcmp(g_rt.mods[i].build_id, h->build)) continue;
        if (a32_too_short(g_heap_region, h->closes, getenv("DM_A32_SHORT_START"), getenv("DM_GLSLC_CAPTURE")))
            die("a32: too little 32-bit memory: this phone's Android leaves %u MB in one piece and %s closes with %u MB; not started (DM_A32_SHORT_START=1 starts it all the same)",
                g_heap_region >> 20, h->game, h->closes >> 20);
    }
}
static void heap_hooks_install(void) {
    const char *lg = getenv("DM_A32_HEAP_LOG"), *cp = getenv("DM_A32_HEAP_CAP"), *ft = getenv("DM_A32_HEAP_FIT");
    g_heap_log = lg && *lg && *lg != '0'; g_heap_fit = ft && *ft && *ft != '0';
    for (const char *q = cp; q && *q && g_ncaps < CAPS_MAX;) {   /* name:MB[,name:MB...] */
        const char *colon = strchr(q, ':'), *comma = strchr(q, ',');
        if (!colon || (comma && comma < colon)) { LOG("[RED] a32: DM_A32_HEAP_CAP=%s: expected <heap name>:<MB>[,...]", cp); g_ncaps = 0; break; }
        size_t nl = (size_t)(colon - q); int mb = atoi(colon + 1);
        if (nl && nl < sizeof g_caps[0].name && mb > 0 && mb < 2048) {
            memcpy(g_caps[g_ncaps].name, q, nl); g_caps[g_ncaps].name[nl] = 0; g_caps[g_ncaps].bytes = ((uint32_t)mb << 20); g_ncaps++;
        }
        q = comma ? comma + 1 : NULL;
    }
    if (!g_heap_log && !g_ncaps && !g_heap_fit) return;
    if (fixed_pools_install()) return;
    for (size_t s = 0; s < sizeof k_heap_create / sizeof *k_heap_create; s++) {
        const heap_create_site *h = &k_heap_create[s];
        for (int i = 0; i < g_rt.n_mods; i++) {
            a32_module *m = &g_rt.mods[i];
            if (strcmp(m->name, h->module) || strcmp(m->build_id, h->build)) continue;
            const volatile uint32_t *w = (const volatile uint32_t *)(uintptr_t)m->base;
            if (w[h->fwd / 4] != h->w_fwd || w[h->fwd / 4 + 1] != h->w_fwd2 || w[h->body / 4] != h->w_body) {
                LOG("[RED] a32: DM_A32_HEAP_*: %s's code at %s+%#x is not sead::ExpHeap::create's; not hooked", h->game, h->module, h->fwd); return;
            }
            if (a32_module_hook(m, h->fwd, 0, g_rt.bridge_lo + 4u * HOOK_SLOT0)) { LOG("[RED] a32: DM_A32_HEAP_*: the hook at %s+%#x failed", h->module, h->fwd); return; }
            g_heap_body = m->base + h->body; g_heap_site = h;
            if (g_heap_fit && a32_pool_asked(getenv("DM_A32_POOL_OUT"), NULL) == 1 && g_heap_region < HEAP_ENOUGH) {   /* DM_A32_POOL_OUT: off by default, not run on a phone yet */
                int by_hand = 0; for (int k = 0; k < g_ncaps; k++) by_hand |= !strcmp(g_caps[k].name, h->fit[0]);
                if (w[h->at_create / 4] != h->w_at) LOG("[RED] a32: DM_A32_POOL_OUT: %s's code at %s+%#x is not sead::ExpHeap::create's at an address; %s stays in the heap region", h->game, h->module, h->at_create, h->fit[0]);
                else if (!by_hand && (g_out_at = second_range(h->out_size, 0))) g_out_size = h->out_size;
                if (!by_hand) LOG("a32: %s (%u MB) %s (DM_A32_POOL_OUT)", h->fit[0], h->out_size >> 20, g_out_size ? "goes to another free range" : "has no other free range with room for it: made in the heap region, smaller");
            }
            if (g_heap_log || (g_heap_fit && g_heap_region < HEAP_ENOUGH)) {
                uint32_t k2 = (h->try_alloc - m->code_lo) / 4 + 1;
                if (w[h->try_alloc / 4] == h->w_try && k2 < m->table_n && m->table[k2] && !a32_module_hook(m, h->try_alloc, 1, g_rt.bridge_lo + 4u * (HOOK_SLOT0 + 1)))
                    g_try_alloc = m->base + h->try_alloc;
                else LOG("[RED] a32: DM_A32_HEAP_*: ExpHeap::tryAlloc at %s+%#x not hooked: failed allocations are not logged", h->module, h->try_alloc);
            }
            LOG("a32: sead::ExpHeap::create hooked at %s+%#x (%s): heap log %s, %d heap caps (DM_A32_HEAP_CAP=%s), fit %s (DM_A32_HEAP_FIT: %s at least %u MB, then CourseCacheMgr), "
                "applied only while the heap region (%u MB) is below 1,696 MB; failed allocations %s", h->module, h->fwd, h->game, g_heap_log ? "on" : "off", g_ncaps, cp ? cp : "",
                g_heap_fit ? "on" : "off", h->fit[0], h->fit_floor[0] >> 20, g_heap_region >> 20, g_try_alloc ? "logged" : "not logged");
            pthread_t th;
            if (g_heap_log && !pthread_create(&th, NULL, heap_log_thread, NULL)) pthread_detach(th);
            return;
        }
    }
    LOG("a32: DM_A32_HEAP_LOG / DM_A32_HEAP_CAP / DM_A32_HEAP_FIT set, but this game's build has no known sead::ExpHeap::create (only New Super Mario Bros. U Deluxe 1.0.2): nothing hooked");
}

/* ---- 3DECKER-NX: DM_A32_LOCKS=1 (a32_locks.h): the SDK's mutex functions hooked at their entry, their callers noted. Off by default: every lock leaves the translated code ---- */
static const char *const k_lock_fn[3] = {"_ZN2nn2os9LockMutexEPNS0_9MutexTypeE", "_ZN2nn2os12TryLockMutexEPNS0_9MutexTypeE", "_ZN2nn2os11UnlockMutexEPNS0_9MutexTypeE"};
enum { LOCK_HOOK0 = 4, MUTEX_WORD = 0x10 };   /* the lock word in a 32-bit MutexType: state, recursive, level +4, nest count +8, owner +0xc */
static lk_mutex *g_locks; static uint32_t g_lock_at[3]; static _Atomic uint32_t g_locks_full;
static uint32_t g_rd(uint32_t a) { return *(const volatile uint32_t *)(uintptr_t)a; }
static void g_wr(uint32_t a, uint32_t v) { *(volatile uint32_t *)(uintptr_t)a = v; }
static void lock_event(uint32_t mutex, char kind, uint64_t waited, uint32_t lr, uint32_t sp, int make) {
    uint32_t dm_guest_self_handle(void);
    lk_mutex *m = lk_find(g_locks, mutex, make);
    if (!m) { if (make) atomic_fetch_add(&g_locks_full, 1); return; }
    lk_ev e = {.t = now_ns(), .waited = waited, .thr = dm_guest_self_handle(), .nest = g_rd(mutex + 8), .owner = g_rd(mutex + 12), .word = g_rd(mutex + MUTEX_WORD), .kind = kind};
    int n = 0; if (lr) e.stk[n++] = lr;
    for (uint32_t a = sp & ~3u, end = (sp & ~0xFFFu) + 0x1000; sp && a < end && a - sp < 0x180 && n < LK_STK; a += 4) {   /* inside the page sp is in: readable; the svc events come without one (0) */
        uint32_t w = g_rd(a); a32_module *mod = (w & 3) ? NULL : a32_module_of(&g_rt, w);
        if (!mod || w - mod->base < mod->code_lo + 4 || w - mod->base >= mod->code_lo + 4 * mod->table_n || w == lr) continue;
        uint32_t call = g_rd(w - 4);   /* a return address follows a call: bl, or blx rm */
        if ((call & 0x0F000000u) == 0x0B000000u || (call & 0x0FFFFFF0u) == 0x012FFF30u) e.stk[n++] = w;
    }
    lk_note(m, &e);
}
static void locks_svc(uint32_t num, const uint32_t *r, char kind) { lock_event((num == 0x1A ? r[1] : r[0]) - MUTEX_WORD, kind, 0, 0, 0, 0); }   /* only a mutex already seen: other lock words are no MutexType */
static int lock_hook(a32_ctx *c, int i) {
    uint32_t mutex = c->r[0], lr = c->r[14], sp = c->r[13], fn = g_lock_at[i]; uint64_t t0 = now_ns();
    if (i == 2) lock_event(mutex, 'U', 0, lr, sp, 1); else c->r[14] = g_rt.stop_pc;
    if (!lk_first(g_rd(fn), c->r, g_rd, g_wr)) return 0;
    if (i == 2) { c->next_pc = fn + 4; return 1; }
    int stop = a32_run(&g_rt, c, fn + 4);
    if (stop != A32_STOP_RETURN) { LOG("a32: %s stopped %s at %#x", k_lock_fn[i], a32_stop_name(stop), c->next_pc); return 0; }
    lock_event(mutex, i == 0 ? 'L' : (c->r[0] & 0xFF) ? 'T' : 't', now_ns() - t0, lr, sp, 1);
    c->next_pc = lr; return 1;
}
static void locks_install(void) {
    const char *e = getenv("DM_A32_LOCKS"); if (!e || !*e || *e == '0') return;
    for (int i = 0; i < 3; i++) {   /* all three can be hooked, or none is */
        uint32_t f = a32_sym(&g_rt, k_lock_fn[i]); a32_module *m = f ? a32_module_of(&g_rt, f) : NULL; uint32_t k = m ? (f - m->base - m->code_lo) / 4 : 0;
        if (!m || k + 1 >= m->table_n || !m->table[k] || !m->table[k + 1] || !lk_first_known(g_rd(f))) {
            LOG("[RED] a32: DM_A32_LOCKS: %s (%#x, first word %#x) cannot be hooked; no lock is traced", k_lock_fn[i], f, f ? g_rd(f) : 0); return; }
        g_lock_at[i] = f;
    }
    g_locks = calloc(LK_SLOTS, sizeof *g_locks); if (!g_locks) return;
    for (int i = 0; i < 3; i++) { a32_module *m = a32_module_of(&g_rt, g_lock_at[i]);
        if (a32_module_hook(m, g_lock_at[i] - m->base, LOCK_HOOK0 + i, g_rt.bridge_lo + 4u * (HOOK_SLOT0 + LOCK_HOOK0 + (uint32_t)i))) die("a32: DM_A32_LOCKS: hook %d failed", i); }
    g_locks_on = 1;
    LOG("a32: DM_A32_LOCKS=1: the game's LockMutex, TryLockMutex and UnlockMutex are traced");
}
static void lock_line(const char *what, const lk_ev *e, uint64_t now) {
    char b[400]; int o = 0; b[0] = 0;
    for (int k = 0; k < LK_STK && e->stk[k] && o < (int)sizeof b - 60; k++) { a32_module *m = a32_module_of(&g_rt, e->stk[k]); o += snprintf(b + o, sizeof b - (size_t)o, " %s+%#x", m ? m->name : "?", m ? e->stk[k] - m->base : e->stk[k]); }
    fprintf(stderr, "[dm]     %s %c by %#x -%.6fs nest %u owner %#x word %#x waited %.3f ms from%s\n", what, e->kind, e->thr, (double)(now - e->t) / 1e9, e->nest, e->owner, e->word, (double)e->waited / 1e6, b);
}
static void locks_dump(uint32_t word) {
    uint32_t mu = word - MUTEX_WORD, w[8];
    if (!plat_mem_read(mu, w, sizeof w)) fprintf(stderr, "[dm]   lock word %#x as nn::os::MutexType %#x: state %#x level %#x nest %u owner %#x word %#x\n", word, mu, w[0], w[1], w[2], w[3], w[4]);
    if (!g_locks_on) return;
    lk_mutex *m = lk_find(g_locks, mu, 0);
    if (!m) { fprintf(stderr, "[dm]   mutex %#x: not in the trace (%u events lost to a full table)\n", mu, atomic_load(&g_locks_full)); return; }
    static lk_mutex s; lk_enter(m); memcpy(s.ev, m->ev, sizeof s.ev); memcpy(s.th, m->th, sizeof s.th); s.n = m->n; s.lost_thr = m->lost_thr; lk_leave(m);   /* the dump runs under G, one at a time */
    uint64_t now = now_ns();
    fprintf(stderr, "[dm]   mutex %#x: %u events, %u threads dropped\n", mu, s.n, s.lost_thr);
    for (int i = 0; i < LK_THR; i++) if (s.th[i].thr) {
        fprintf(stderr, "[dm]     thread %#x: locks %u unlocks %u, holds it %d deep\n", s.th[i].thr, s.th[i].locks, s.th[i].unlocks, s.th[i].held);
        if (s.th[i].held) lock_line("not given back:", &s.th[i].outer, now);
    }
    for (uint32_t k = s.n > LK_EV ? s.n - LK_EV : 0; k < s.n; k++) lock_line("event", &s.ev[k % LK_EV], now);
}

/* 3DECKER-NX: a call of an EGL / OpenGL function main imports: 1 made, 0 there is none, -1 it stopped */
static int gl_call(slot_t *s, uint32_t i, a32_ctx *c) {
    void *fn = atomic_load_explicit(&s->glfn, memory_order_acquire);
    if (!fn && (fn = gl_host(s->gl, s->name32))) atomic_store_explicit(&s->glfn, fn, memory_order_release);
    if (!fn) return 0;
    if (first_call(&s->called)) LOG("a32: host call %s (%s → %c)", s->name32, s->plan.guest, s->plan.ret);
    a32_bridge plan = s->plan; plan.fn = fn;
    a32_ctx *prev = t_cur; t_cur = c;
    where_enter(s->name32, i, c->r[14], c->r[13]);
    const char *why = a32_bridge_call(&plan, c);
    where_leave();
    t_cur = prev; if (!prev) dm_core_lock_back();
    if (why) LOG("a32: host call %s stopped: %s", s->name32, why);
    return why ? -1 : 1;
}

int a32_host_bridge(a32_ctx *c, uint32_t i) {
    if (g_locks_on && i - (HOOK_SLOT0 + LOCK_HOOK0) < 3) return lock_hook(c, (int)(i - (HOOK_SLOT0 + LOCK_HOOK0)));   /* DM_A32_LOCKS */
    if (i == HOOK_SLOT0 && g_heap_body) return heap_create_hook(c);   /* 3DECKER-NX: the entry hooks above */
    if (i == HOOK_SLOT0 + 1 && g_try_alloc) return try_alloc_hook(c);
    if (i == HOOK_SLOT0 && g_fix_lm2) return lm2_clip_hook(c);
    if (i == HOOK_SLOT0 + 2 && g_fix_lm2) return lm2_pool_hook(c);
    if (i == HOOK_SLOT0 + 3 && g_fix_lm2) return lm2_list_hook(c);
    if (i == HOOK_SLOT0 + 2 && g_fix_p3) return p3_init_hook(c);
    if (i >= (uint32_t)g_slots) return 0;
    slot_t *s = &g_slot[i];
    int gl = s->gl ? gl_call(s, i, c) : 0;   /* 3DECKER-NX: 0: the phone does not have it, as the other names below */
    if (gl) return gl > 0;
    /* 3DECKER-NX: a C function no module defines and the host does not replace answers 0 and the game goes on, as a 64-bit game's stub does (hle.c unimpl_c):
       Rune Factory 4 Special closed at start on glslcSetAllocator, whose module its profile does not load.
       A C++ name is still refused: in 32-bit code a constructor returns its object, not 0 */
    if (!strcmp(s->name64, A32_NO_MODULE) && strncmp(s->name32, "_Z", 2)) {
        if (first_call(&s->called)) LOG("UNIMPL %s (r0=%#x r1=%#x r2=%#x)", s->name32, c->r[0], c->r[1], c->r[2]);
        c->r[0] = c->r[1] = 0;
        c->next_pc = c->r[14];
        return 1;
    }
    if (s->why) { LOG("a32: host call %s [%s] refused: %s", s->name32, s->name64, s->why); return 0; }
    if (first_call(&s->called)) LOG("a32: host call %s [%s] (%s → %c)", s->name32, s->name64, s->plan.guest, s->plan.ret);
    a32_ctx *prev = t_cur; t_cur = c;
    where_enter(s->name32, i, c->r[14], c->r[13]);
    const char *why = a32_bridge_call(&s->plan, c);
    where_leave();
    t_cur = prev; if (!prev) dm_core_lock_back();
    if (why) { LOG("a32: host call %s [%s] stopped: %s", s->name32, s->name64, why); return 0; }
    return 1;
}

int a32_pack_is(const char *dir) {
    char path[1024], line[256]; int yes = 0;
    if (snprintf(path, sizeof path, "%s/pack.tsv", dir) >= (int)sizeof path) return 0;
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    while (fgets(line, sizeof line, f)) if (!strncmp(line, "arch\ta32", 8)) yes = 1;
    fclose(f);
    return yes;
}

static int fit_on(void) { const char *ft = getenv("DM_A32_HEAP_FIT"); return ft && *ft && *ft != '0'; }
static uint32_t g_heap_cap = 0x80000000u;   /* the most the heap region may have: a console's 2 GB, or DM_A32_HEAP_MB */
/* 3DECKER-NX: for the games with DM_A32_HEAP_FIT: some AYN Thors (dalvik.vm.heapsize 768m) have ART's region space at 1,536 MB, which does not fit at its usual 300 MB and lies where
   that boot put it. In report 618 it is 0x75980000-0xd5980000 and leaves 887 MB as the largest free range. Its unused end (a32_mem_region_tail) is given back when that
   makes the largest range larger: 1,702 MB there. With the space at its usual place (1,024 MB at 300 MB, every other report) nothing larger comes of it and nothing is done.
   1: the sentinel page was given back here */
static int region_tail_early(void) {
    if (!fit_on()) return 0;
    a32_gap g[256 + 2]; uint32_t lo, hi, was, now; int n = a32_mem_gaps(g, 256);
    if (n && a32_mem_has_sentinel()) g[n++] = (a32_gap){A32_ART_SENTINEL, A32_ART_SENTINEL + (uint32_t)sysconf(_SC_PAGESIZE)};   /* given back in any case, below */
    if (!n || (was = a32_mem_largest_joined(g, n)) >= 0x74000000u) return 0;
    const char *why;
    if (!a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, &why)) { LOG("a32: nothing taken from Android's region space: %s", why); return 0; }
    g[n++] = (a32_gap){lo, hi};
    if ((now = a32_mem_largest_joined(g, n)) <= was || !a32_mem_give_back(lo, hi)) return 0;
    int joined = a32_mem_drop_sentinel();
    LOG("a32: the unused end of Android's region space given back (%#x-%#x, %u MB): the largest free range %u MB instead of %u MB", lo, hi, (hi - lo) >> 20, now >> 20, was >> 20);
    return joined;
}
/* 3DECKER-NX: for every other 32-bit game the same end is given back only when the game would stop without it: no range has room for the smallest heap region at the start (report
   6221, Ni no Kuni on a vivo with a region space of 2,304 MB: 194 MB left), or its first SetHeapSize is refused (heap_short; report 7819). A game that starts without it never gets
   here. The runtime is not told, so a Java heap past A32_ART_KEEP in the game's process would be a crash: the line below is there to be looked for then */
static int tail_back(uint32_t want) {
    a32_gap g[256 + 1]; uint32_t lo, hi, was, now; int n = a32_mem_gaps(g, 256); const char *why;
    if (!n) return 0;
    was = a32_mem_largest_joined(g, n);
    if (!a32_mem_region_tail(A32_ART_KEEP, &lo, &hi, &why)) { LOG("a32: nothing taken from Android's region space: %s", why); return 0; }
    g[n++] = (a32_gap){lo, hi};
    if ((now = a32_mem_largest_joined(g, n)) <= was || now < want + 0x200000u) {   /* 2 MB: the region's alignment */
        LOG("a32: nothing taken from Android's region space: the largest free range would be %u MB and the game needs %u MB", now >> 20, want >> 20); return 0; }
    if (!a32_mem_give_back(lo, hi)) { LOG("[RED] a32: the end of Android's region space could not be given back (errno %d)", errno); return 0; }
    LOG("a32: the game would stop without it: the unused end of Android's region space given back (%#x-%#x, %u MB): the largest free range %u MB instead of %u MB", lo, hi,
        (hi - lo) >> 20, now >> 20, was >> 20);
    return 1;
}
/* a32_os_heap_short. Rune Factory 4 Special asks for 906 MB by a constant of its code and an AYN Thor had 902 in one piece: the region goes to the range the end of the region space
   makes larger. The new one is reserved before the old one is given back, so a failure leaves all as it was */
static int heap_short(a32_os *os, uint32_t want) {
    if (fit_on() || want > g_heap_cap || !tail_back(want)) return 0;
    a32_gap g[256]; int n = a32_mem_gaps(g, 256); if (!n) return 0;
    uint32_t lo = (g[0].lo + 0x1FFFFFu) & ~0x1FFFFFu, size = g[0].hi > lo ? (g[0].hi - lo) & ~0x1FFFFFu : 0, at = 0;
    if (size > g_heap_cap) size = g_heap_cap;
    for (; size >= want && !(at = a32_mem_reserve(size, 0x200000)); size -= 0x200000u) {}
    if (!at) { LOG("[RED] a32: the heap region could not be moved to the larger range"); return 0; }
    LOG("a32: the heap region moved for the game's first heap of %u MB: %#x+%u MB instead of %#x+%u MB", want >> 20, at, size >> 20, os->heap_lo, os->heap_max >> 20);
    a32_mem_give_back(os->heap_lo, os->heap_lo + os->heap_max);
    os->heap_lo = at; os->heap_max = g_heap_region = size;
    return 1;
}
/* The heap, stack and alias regions: the heap's size, 0 when there is no room. 3DECKER-NX: from the largest free range's size down in 2 MB steps (32 MB steps before: an AYN Thor's
   1,549 MB range gave a 1,536 MB region, 1,546 MB now), and once more with the end of the region space when not even the smallest region fits */
static uint32_t heap_place(void) {
    for (int again = 0; again < 2; again++) {
        if (again && (fit_on() || !tail_back(0x18000000u))) break;
        a32_gap g[256]; int n = a32_mem_gaps(g, 256); uint32_t top = g_heap_cap;
        if (n) { uint32_t lo = (g[0].lo + 0x1FFFFFu) & ~0x1FFFFFu, fit = g[0].hi > lo ? (g[0].hi - lo) & ~0x1FFFFFu : 0; if (fit && fit < top) top = fit; }
        for (uint32_t heap = top; heap >= 0x18000000u; heap -= 0x200000u)
            if (!a32_os_init(&g_os, &g_rt, heap, A32_STACK_REGION, A32_ALIAS_REGION)) return heap;
    }
    return 0;
}
/* 3DECKER-NX: the runtime's sentinel page is given back after the two blocks below are reserved. Where the piece behind it (325 MB) is the smallest range with room for the 16 MB,
   they went right behind the page and cut the largest range in two for good (reports 3376, 3377: 906 MB instead of 1,230 MB). The page is given back before them only when the
   heap region would be short (below HEAP_ENOUGH) and gets larger by it, with the modules, stacks and alias counted in (a32_mem_sentinel_first); every other phone keeps its
   layout. 342 MB stay in one range beside the heap for Luigi's Mansion 2 HD (lm2_second_range). 1: given back here. When the page cannot be given back all stays as it was */
static int sentinel_early(void) {
    if (!a32_mem_has_sentinel()) return 0;
    a32_gap g[256], page = {A32_ART_SENTINEL, A32_ART_SENTINEL + (uint32_t)sysconf(_SC_PAGESIZE)}; int n = a32_mem_gaps(g, 256);
    a32_after was, now;
    if (!a32_mem_sentinel_first(g, n, page, HEAP_ENOUGH, 3u * LM2_TRANSIENT_FRAME + 0x200000u, &was, &now)) return 0;
    if (!a32_mem_drop_sentinel()) { LOG("[RED] a32: Android's sentinel page could not be given back (errno %d): the largest free range stays cut there", errno); return 0; }
    LOG("a32: Android's sentinel page given back before the host's own blocks: about %u MB for the heap region instead of %u MB", now.size >> 20, was.size >> 20);
    return 1;
}
/* 3DECKER-NX: where the cheat engine finds this game (hle_cheats.c): main.c starts it once this returns */
static void cheats_regions(void) {
    dm_cheats_low l = {.heap_lo = &g_os.heap_lo, .heap_size = &g_os.heap_size, .alias_lo = g_os.alias_lo, .alias_size = g_os.alias_size, .stack_lo = g_os.stack_lo, .stack_size = g_os.stack_size};
    for (int i = 0; i < g_rt.n_mods && l.nmod < DM_CHEATS_LOW_MODS; i++) {
        const a32_module *m = &g_rt.mods[i];
        l.mod[l.nmod++] = (dm_cheats_low_mod){m->name, m->build_id, m->base, m->size, m->code_lo + 4 * m->table_n};
    }
    dm_cheats_set_low(&l);
}
void a32_app_preload(const char *dir, const char **names, int n) {
    dm_set_module_dir(dir);   /* the pack: its shader library (vka_shader.c) and the rewriter's tables are read there */
    where_start();
    a32_low_init(&g_low, (uint32_t)sysconf(_SC_PAGESIZE), 4u << 20, low_reserve, low_heap_top);
    int early = region_tail_early();   /* before anything of ours is put below 4 GB: the smallest range that fits could be the one that is about to grow */
    if (!early) early = sentinel_early();
    g_rt.bridge_lo = a32_mem_reserve(A32_BRIDGE_SIZE, 0x10000);
    if (!g_rt.bridge_lo) die("a32: no room below 4 GB for the bridge page");
    g_rt.bridge_hi = g_rt.bridge_lo + 0xFFF0; g_rt.stop_pc = g_rt.bridge_lo + 0xFFF0;
    uint32_t proxies = a32_mem_reserve(A32_PROXIES_SIZE, 0x10000);   /* stand-ins for host objects above 4 GB (a32_bridge.h), never accessible */
    if (!proxies || a32_proxy_init(proxies, A32_PROXIES_SIZE)) die("a32: no room below 4 GB for the host objects' stand-ins");
    a32_gl_init(low_try);   /* 3DECKER-NX */
    int joined = a32_mem_drop_sentinel() || early;   // first: the heap takes the range on both sides of it (1,249 MB of it lay before the page on an AYN Thor, 325 MB behind it)
    static a32_gap gap[256]; int ng = a32_mem_gaps(gap, 256); uint32_t los = 0; char los_why[1024] = "";
    /* Less than the heap New Super Mario Bros. U Deluxe needs (more than 1,604 MB; Luigi's Mansion 2 HD more than 1,664 MB): the unused end of ART's large object space below it.
       3DECKER-NX: as much of 256 MB as it can give (32 MB at the least), and the reason in the log when it gives less or none (an AYN Thor on Android 13 had 1,576 MB and none) */
    int small = ng && gap[0].hi - gap[0].lo < 0x74000000u;
    if (small && (los = a32_mem_take_los(A32_LOS_WANT, 0x2000000u, los_why, sizeof los_why))) ng = a32_mem_gaps(gap, 256);
    char los_note[96] = "";
    if (los) snprintf(los_note, sizeof los_note, " (%u MB taken from the unused end of Android's large object space)", los >> 20);
    LOG("a32: a 32-bit game; free ranges below 4 GB of 16 MB or more%s%s:", joined ? " (Android's sentinel page at 0xebad6000 given back)" : "", los_note);
    for (int i = 0; i < ng; i++) if (gap[i].hi - gap[i].lo >= 0x1000000) LOG("a32:   %#x-%#x (%u MB)", gap[i].lo, gap[i].hi, (gap[i].hi - gap[i].lo) >> 20);
    if (small && *los_why) LOG("%sa32: Android's large object space %s: %s", los ? "" : "[RED] ", los ? "gave less than 256 MB" : "gave nothing", los_why);
    /* 3DECKER-NX: what takes the rest below 4 GB (an AYN Thor on 1.6.1, reports 260, 263, 266: the runtime's JIT code cache lies right below the free range, 96 MB of
       something between it and the large object space): every mapping there of 16 MB or more, or next to the largest free range, once */
    FILE *mf = small ? fopen("/proc/self/maps", "r") : NULL;
    for (char ml[512]; mf && fgets(ml, sizeof ml, mf);) {
        unsigned long long mlo, mhi;
        if (sscanf(ml, "%llx-%llx", &mlo, &mhi) != 2 || mhi > 0x100000000ull) continue;
        if (mhi - mlo < 0x1000000ull && mhi != gap[0].lo && mlo != gap[0].hi) continue;
        ml[strcspn(ml, "\n")] = 0;
        LOG("a32:   below 4 GB: %s (%llu MB)", ml, (mhi - mlo) >> 20);
    }
    if (mf) fclose(mf);
    int unresolved = a32_load(&g_rt, dir, names, n, bind, NULL);
    if (unresolved < 0) die("a32: the modules could not be loaded (above)");
    LOG("a32: %d modules loaded, %d host-replaced or missing names on the bridge page, %d unresolved", g_rt.n_mods, g_slots, unresolved);
    const char *rows = getenv("DM_OPTION_PATCHES");   /* the options switched on in Game settings (game.tsv option_patch) */
    for (int i = 0; rows && *rows && i < g_rt.n_mods; i++) if (!strcmp(g_rt.mods[i].name, "main")) {
        int k = a32_option_patch(&g_rt.mods[i], rows);
        if (k < 0) die("a32: option code patches failed their check (%d); none applied", k);
        LOG("a32: option code patches: %d for main build %s", k, g_rt.mods[i].build_id);
    }
    dm_fault_hook_register(fault_where);
    dm_fault_explain_register(crash_from_call);
    for (int i = 0; i < g_rt.n_mods; i++)   /* the SDK version (NVN's API version follows it) from the 32-bit sdk module */
        if (!strcmp(g_rt.mods[i].name, "sdk")) dm_sdk_image((const void *)(uintptr_t)g_rt.mods[i].base, g_rt.mods[i].size);
    dm_guest_gl_game = gl_picture;   /* 3DECKER-NX */
    if (g_rt.n_mods) { const char *e = memchr((const void *)(uintptr_t)g_rt.mods[0].base, 0, g_rt.mods[0].size); if (e) a32_gl_empty(e); }
    guest_sym_fallback = sym_fallback;
    a32_bridge_set_fn_hook(callback_thunk);
    a32_bridge_set_thunk_guest(thunk_guest);
    guest_thread_enter_hook = thread_enter; guest_thread_dump_hook = thread_dump; guest_code_hook = code_pc; guest_callers_hook = host_callers;
    guest_thread_stack_hook = low_stack; guest_thread_stack_free_hook = low_stack_free;
    dm_guest_ptr4 = 1; dm_guest_code = guest_code;
    extern void *(*dm_guest_low_alloc)(size_t), *(*dm_guest_low_map)(size_t), *(*dm_guest_low_try)(size_t); extern void (*dm_guest_low_free)(void *), (*dm_guest_low_put)(void *, size_t); extern void *(*dm_guest_entry_hook)(void (*)(void *));
    dm_guest_low_alloc = guest_malloc; dm_guest_low_map = low_stack; dm_guest_low_try = low_try; dm_guest_low_put = low_stack_free; dm_guest_low_free = guest_free; dm_guest_entry_hook = guest_entry;
    /* The largest that fits, up to the 2 GB a 32-bit game's heap region has on a console: a game sizes its heaps by what GetInfo says it has (Pikmin 3 Deluxe asks 0x60900000
       + 0x3400000; Luigi's Mansion 2 HD all of it, and needs more than 1,664 MB for the clips of its guide) */
    /* 3DECKER-NX: DM_A32_HEAP_MB=<MB> caps it for a test, so a phone with room for 2 GB starts as one with less does (an AYN Thor's 1,548 MB: reports 260, 263, 266) */
    const char *cap = getenv("DM_A32_HEAP_MB");
    if (cap && atoi(cap) >= 0x180 && atoi(cap) < 0x800) { g_heap_cap = ((uint32_t)atoi(cap) << 20) & ~0x1FFFFFu; LOG("a32: heap region at most %u MB (DM_A32_HEAP_MB)", g_heap_cap >> 20); }
    a32_os_heap_short = heap_short;
    { uint32_t heap = heap_place();
        if (heap) {
            g_heap_region = heap;
            locks_install();
            cheats_regions();
            heap_hooks_install();   /* 3DECKER-NX: after the region is known (its failed-allocation log is on only for a short one); the game has not run yet */
            /* 3DECKER-NX: a heap this small makes the games above stop at their start on a null pointer (the game's own allocation fails), which a crash report alone does not name */
            if (heap < 0x6A000000u)
                LOG("[RED] a32: the heap region is %u MB, less than a console's 2,048 MB: this phone's Android leaves no larger free range below 4 GB. A game that sizes its heaps by it "
                    "can run out at its start (New Super Mario Bros. U Deluxe needs more than 1,604 MB, Luigi's Mansion 2 HD more than 1,664 MB)", heap >> 20);
            too_short_stop();
            return;
        }
    }
    die("a32: no room below 4 GB for the heap");
}

/* A host stack below 4 GB for each thread that runs the game's code: host functions hand pointers to their locals to the game's functions (the audio renderer's
   parameter copy, hle_audren.c), which a 32-bit address reaches only there. 3DECKER-NX: from a32_low.c, which gives back and reuses blocks of any size (stacks
   of threads that ended, hle_thread.c joins them first) and takes the top of the heap region the game left unused when no free range below 4 GB has room */
static uint32_t low_reserve(uint32_t size) { return a32_mem_reserve(size, 0x10000u); }
static uint32_t low_heap_top(uint32_t size, uint32_t *got) {
    uint32_t at = a32_os_heap_take(&g_os, size, 8u << 20, got);
    if (at) LOG("a32: host memory below 4 GB: %u MB taken from the top of the heap region (the game set %u MB; %u MB of the region left, %u MB taken in all)",
                *got >> 20, g_os.heap_size >> 20, g_os.heap_max >> 20, g_os.heap_taken >> 20);
    return at;
}
/* what holds the low 4 GB, for a report when it is full */
static void low_report(size_t asked) {
    a32_low_stats s = a32_low_stats_get(&g_low);
    static a32_gap gap[256]; int ng = a32_mem_gaps(gap, 256); uint64_t gfree = 0;
    for (int i = 0; i < ng; i++) gfree += gap[i].hi - gap[i].lo;
    LOG("a32: below 4 GB, asked %zu KB: heap region %#x+%u MB (game set %u MB, %u MB taken for the host), stack region %u MB, alias %u MB, modules %d",
        asked >> 10, g_os.heap_lo, g_os.heap_max >> 20, g_os.heap_size >> 20, g_os.heap_taken >> 20, g_os.stack_size >> 20, g_os.alias_size >> 20, g_rt.n_mods);
    LOG("a32: host blocks: %u KB in use in %u blocks (most %u KB), %u KB reserved in %u pieces + %u KB from the heap top in %u, pool %u KB free in %u ranges (largest %u KB), %u refused",
        s.used >> 10, s.used_n, s.peak >> 10, s.reserved >> 10, s.reserved_n, s.from_heap >> 10, s.from_heap_n, s.free_total >> 10, s.free_n, s.free_largest >> 10, s.fails);
    LOG("a32: free below 4 GB: %llu KB in %d ranges, largest %u KB%s", (unsigned long long)(gfree >> 10), ng, ng ? (gap[0].hi - gap[0].lo) >> 10 : 0, ng ? ":" : "");
    for (int i = 0; i < ng && i < 8; i++) LOG("a32:   %#x-%#x (%u KB)", gap[i].lo, gap[i].hi, (gap[i].hi - gap[i].lo) >> 10);
}
static void low_stack_free(void *stack, size_t size) { a32_low_put(&g_low, stack, size); }
static void *low_try(size_t size) { return a32_low_get(&g_low, size); }   /* 3DECKER-NX: hle_movie.c */
static void *low_stack(size_t size) {
    void *p = a32_low_get(&g_low, size);
    if (!p) { low_report(size); die("a32: no room below 4 GB for a thread's stack"); }
    return p;
}

static void guest_main_body(int argc, char **argv);
typedef struct { int argc; char **argv; } main_args;
static void *guest_main_thread(void *p) { main_args *a = p; guest_main_body(a->argc, a->argv); return NULL; }

void a32_app_guest_main(int argc, char **argv) {   /* on a thread of its own, its stack below 4 GB (low_stack) */
    enum { MAIN_STACK = 8 << 20 };
    main_args a = {argc, argv};
    pthread_attr_t at; pthread_attr_init(&at);
    pthread_attr_setstack(&at, low_stack(MAIN_STACK), MAIN_STACK);
    pthread_t th;
    if (pthread_create(&th, &at, guest_main_thread, &a)) die("a32: cannot start the game's main thread");
    pthread_attr_destroy(&at);
    pthread_join(th, NULL);
}

static void guest_main_body(int argc, char **argv) {
    void guest_thread_init(void); uint32_t svc_thread_main_init(void);
    guest_thread_init();
    uint32_t hmain = svc_thread_main_init();
    if (a32_main_thread(&g_os, &g_main, 0x100000, argc, (const char *const *)argv)) die("a32: no main thread");
    const char *step = "";
    where_main();
    int stop = a32_start(&g_os, &g_main, hmain, &step);
    a32_module *m = a32_module_of(&g_rt, g_main.r[14]);
    if (stop == A32_STOP_BRIDGE) {
        int i = (int)((g_main.next_pc - g_rt.bridge_lo) / 4);
        LOG("a32: the host call %s [%s] could not be made (above), during %s, from %s+%#x", g_slot[i].name32, g_slot[i].name64, step, m ? m->name : "?",
            m ? g_main.r[14] - m->base : g_main.r[14]);
        die("a32: a 32-bit game called a host function the bridge cannot call yet");
    }
    if (stop == A32_STOP_RETURN) { LOG("a32: nnMain returned"); return; }
    a32_module *pm = a32_module_of(&g_rt, g_main.next_pc);
    LOG("a32: stopped %s during %s at %#x (%s+%#x), lr %#x, exit arg %#x", a32_stop_name(stop), step, g_main.next_pc, pm ? pm->name : "?",
        pm ? g_main.next_pc - pm->base : 0, g_main.r[14], g_main.exit_arg);
    die("a32: the game stopped");
}
