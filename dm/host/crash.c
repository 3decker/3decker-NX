// Crash state: prints the faulting address, pc, lr (converted to module-relative offsets) and the registers; dispatches page fault hooks.
// Only signal handling itself lives here: diagnostic features (probes / UI messages / sampling) are in diag.c, and this file does not depend on them (the graphics unit tests link only this file).
#include "dm.h"
#include <signal.h>
#include <setjmp.h>   // 3DECKER-NX
#include <dlfcn.h>
#include <unistd.h>
#include <sys/mman.h>
#include <stdatomic.h>
#include <time.h>
#include "same_dump.h"   // 3DECKER-NX
#include "crash_insn.h"   // 3DECKER-NX
#include "null_from.h"   // 3DECKER-NX

static _Atomic uint64_t g_watch_last_ns;
static _Atomic uint64_t g_watch_count;
static _Atomic uint32_t g_watch_tick;
static _Atomic int g_watch_pregame = 1;
static _Atomic int g_watch_stage_idx;
static char g_watch_stage[2][256] = {"startup", "startup"};
static unsigned g_watch_stall;
// PEANUTS: DM_STALL_DUMP
static unsigned g_watch_dump_s;   // DM_STALL_DUMP=<s>: dump the threads (no exit) when no frame was presented for this long
static unsigned g_same_dump_s;    // 3DECKER-NX: DM_SAME_DUMP=<s> (same_dump.h)
static void (*g_same_sig)(uint64_t *frames, uint64_t *draws);   // the totals it watches (main.c)
void crash_set_same_sig(void (*fn)(uint64_t *, uint64_t *)) { g_same_sig = fn; }
static void (*g_dump_hook)(void);
static int (*g_thread_line)(char *b, size_t n);   // PEANUTS: the crash thread line (hle_thread.c svc_thread_crashed, set by main.c as the thread dump is)
static void (*g_wait_dump)(void);
static void (*g_file_reads)(const uint64_t *x, int n);   // 3DECKER-NX: the files the game read last, checked (hle_fs.c fs_crash_reads, set by main.c)

static uint64_t watch_now_ns(void) {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}
uint64_t crash_watch_progress_count(void) { return atomic_load(&g_watch_count); }
void crash_watch_progress(uint32_t tick, const char *stage) {
    int next = 1 - atomic_load(&g_watch_stage_idx);
    if (stage && *stage) snprintf(g_watch_stage[next], sizeof g_watch_stage[next], "%s", stage);
    atomic_store(&g_watch_tick, tick);
    atomic_store(&g_watch_stage_idx, next);
    atomic_fetch_add(&g_watch_count, 1);
    atomic_store(&g_watch_last_ns, watch_now_ns());
}
// While the app is suspended (paused, in the background: nxhost_lifecycle) nothing progresses on purpose: the watchdog counts no stall then, and counts from the resume
static _Atomic int g_watch_hold;
void crash_watch_hold(int on) { atomic_store(&g_watch_hold, on != 0); atomic_store(&g_watch_last_ns, watch_now_ns()); }
// 3DECKER-NX: for how long no frame has been presented (still_report in hle_thread.c); 0 before the first one and while the app is suspended
uint64_t crash_watch_idle_ns(void) {
    uint64_t last = atomic_load(&g_watch_last_ns), now = watch_now_ns();
    return !atomic_load(&g_watch_count) || atomic_load(&g_watch_hold) || last > now ? 0 : now - last;
}
void crash_watch_frame(void) { if (atomic_load(&g_watch_pregame)) crash_watch_progress(0, "present frame"); }
void crash_watch_pregame_done(void) { atomic_store(&g_watch_pregame, 0); }
void crash_watch_pregame_again(void) { atomic_store(&g_watch_pregame, 1); }   // Back from a run to the front end: count progress by presented frames again (diag.c)
void crash_dump_now(const char *why);
static void *watchdog_main(void *arg) {
    (void)arg;
    same_dump same = {0};   // 3DECKER-NX
    for (;;) {
        usleep(250000);
        // Read the last progress time first, then read now: reading in the opposite order, if the game thread happens to record progress between the two reads, last is newer than now and now − last underflows as unsigned into "no progress since second 18446744073",
        // which is misjudged on the spot as a hang and exits (accept inv_drag_out, local load 11, the watchdog thread was switched out between the two reads). Reading this way gives last ≤ now; and if the clock ever wraps around it is not judged either
        uint64_t last = atomic_load(&g_watch_last_ns), now = watch_now_ns();
        if (last > now) continue;
        if (atomic_load(&g_watch_hold)) { atomic_store(&g_watch_last_ns, now); same.open = 0; continue; }   // suspended: no stall (crash_watch_hold)
        // Second-scale stall (progress has stopped for more than 1 second but has not yet reached the kill threshold): do not exit, dump what each thread is waiting on. When hitting a case of "only one frame every 2 seconds", the 15-second threshold cannot catch it and the log has nothing on what it is waiting for.
        // Dump only after entering a run; at most 3 dumps per process, at least 10 seconds between two dumps (the loading screen and the pause menu also stop ticks, do not let them flood the log)
        { static int dumps; static uint64_t last_dump, dumped_for;
          if (g_watch_stall && !atomic_load(&g_watch_pregame) && atomic_load(&g_watch_tick) > 0 && now - last >= 1000000000ull && now - last < (uint64_t)g_watch_stall * 1000000000ull
              && dumps < 3 && dumped_for != last && (!last_dump || now - last_dump >= 10000000000ull)) { dumps++; last_dump = now; dumped_for = last; crash_dump_now("progress stalled for over 1 second"); } }
        // 3DECKER-NX: DM_SAME_DUMP=<s>: the game presents on, but with the same number of draws a frame for s seconds: dump the threads, and once more 5 s later
        if (g_same_dump_s && g_same_sig) {
            uint64_t f = 0, d = 0, dur = 0; double per = 0; g_same_sig(&f, &d);
            if (same_dump_step(&same, now, f, d, (uint64_t)g_same_dump_s * 1000000000ull, &per, &dur)) {
                char why[112]; snprintf(why, sizeof why, "%.1f draws a frame for %.1f s, frame %llu (dump %d of at most %d)", per, dur / 1e9, (unsigned long long)f, same.n, SD_MAX);
                LOG("DM_SAME_DUMP: %s", why);
                crash_dump_now(why);
            }
        }
        // PEANUTS: DM_STALL_DUMP
        // DM_STALL_DUMP=<s>: the game's presents stopped for s seconds while the app is in the foreground (sound and the overlay usually go on). Dump what every guest thread waits on and the host's
        // graphics wait points, without ending the game; again 10 s and 40 s into the same stall, so two dumps can be compared (a thread that spins shows its SVC count and CPU rising, a thread
        // that waits for a signal nobody sends stays the same). A new stall (a frame in between) starts over. Needs a first frame (the loading before it is not a stall).
        if (g_watch_dump_s && atomic_load(&g_watch_count) > 0) {
            static uint64_t armed_for; static int stage;
            if (armed_for != last) { armed_for = last; stage = 0; }   // progress since: a new stall
            uint64_t idle = (now - last) / 1000000000ull;
            static const unsigned after[3] = {0, 10, 40};
            if (stage < 3 && idle >= (uint64_t)g_watch_dump_s + after[stage]) {
                char why[96]; snprintf(why, sizeof why, "no frame presented for %llu s (dump %d of 3)", (unsigned long long)idle, stage + 1);
                LOG("[RED] stall: %s", why);
                crash_dump_now(why); stage++;
            }
        }
        if (g_watch_stall && now - last >= (uint64_t)g_watch_stall * 1000000000ull) {
            uint64_t sec = (now - last) / 1000000000ull;
            int idx = atomic_load(&g_watch_stage_idx);
            LOG("[RED] watchdog: no progress since second %llu, stuck at tick %u / stage %s", (unsigned long long)sec,
                atomic_load(&g_watch_tick), g_watch_stage[idx]);
            if (g_dump_hook) g_dump_hook();
            if (g_wait_dump) g_wait_dump();   // State of all blocking wait points on the graphics side (registered when nvn_mtl.m initializes)
            _exit(128 + SIGALRM);
        }
    }
    return NULL;
}
void crash_off(const char *tag, uint64_t a) {   // Also used by diag.c
#define off crash_off

    module_t *m = module_of((void *)a);
    Dl_info di;
    if (m) fprintf(stderr, " %s%s%s+%#llx", tag, *tag ? "=" : "", m->name, a - (uint64_t)m->base);
    else if (dladdr((void *)a, &di) && di.dli_sname) fprintf(stderr, " %s%s%s+%#lx", tag, *tag ? "=" : "", di.dli_sname, (unsigned long)(a - (uint64_t)di.dli_saddr));
    // PEANUTS(upstream-candidate): general host fix, not Peanuts-specific — prints lib+offset for a stripped (hidden-visibility) build, where dladdr finds no symbol name.
    else if (dladdr((void *)a, &di) && di.dli_fname && di.dli_fbase) {   // a stripped library (the host builds hidden): its file and the offset in it, for a symbolizer on the unstripped build
        const char *s = strrchr(di.dli_fname, '/');
        fprintf(stderr, " %s%s%#llx (%s+%#lx)", tag, *tag ? "=" : "", a, s ? s + 1 : di.dli_fname, (unsigned long)(a - (uint64_t)di.dli_fbase));
    }
    else fprintf(stderr, " %s%s%#llx", tag, *tag ? "=" : "", a);
}
// Frame pointer backtrace: x29 chain [fp]=previous frame's fp, [fp+8]=return address; only 8-byte aligned, monotonically increasing frames are walked.
// Each frame is read with vm_read_overwrite, which fails instead of faulting: code built without frame pointers keeps data in x29 (STEINS;GATE RE:BOOT's main+0x38921c: x29 = 0x430),
// and a probe's backtrace there used to crash the host
// A return address a game built with pointer authentication saved is signed: without its signature it names its module again (a FEAT_PAuth phone printed Elliot's guest frames
// as bare numbers such as 0x21e2f9feeccbb0, #547). XPACLRI is a hint: nothing happens on a CPU without the feature, or to an address that is not signed
static uint64_t strip_pac(uint64_t ra) {
#if defined(__aarch64__)
    register uint64_t lr __asm__("x30") = ra;
    __asm__("hint #7" : "+r"(lr));
    ra = lr;
#endif
    return ra;
}
void dm_backtrace(uint64_t fp) {
    fprintf(stderr, "[dm] bt:");
    for (int i = 0; i < 32 && fp && !(fp & 7); i++) {
        uint64_t w[2];
        if (plat_mem_read((uint64_t)fp, w, sizeof w)) break;
        uint64_t nfp = w[0], ra = strip_pac(w[1]);
        off("", ra);
        if (nfp <= fp) break;
        fp = nfp;
    }
    fputc('\n', stderr);
}
// ---------- Page fault hooks (write-protect dirty page tracking) ----------
// Called in registration order before on_crash prints the crash state; returning 1 = handled (return directly and re-execute the faulting instruction); the crash path is taken only when all return 0.
// Hooks run in signal handler context: only table lookups / atomic operations / mprotect are allowed, no memory allocation and no locking.
#define MAX_FAULT_HOOK 8   // dirty tracking, pool swaps, companion reads, probes and the NVN command memory callback (hle_nvn.c cmd_cb_fault) can all be in one run
static int (*g_fault_hook[MAX_FAULT_HOOK])(void *addr, int is_write, void *uc);
static void (*g_write_prep[MAX_FAULT_HOOK])(void *addr, size_t len);
static int g_nfault_hook, g_nwrite_prep;
// What the owners of guest memory know about a fault address no hook claimed (the dirty tracker's ranges, the Vulkan replay's placed segments and swaps): printed in the crash report
static void (*g_fault_explain[MAX_FAULT_HOOK])(void *addr);
static int g_nfault_explain;
void dm_fault_explain_register(void (*fn)(void *addr)) { if (g_nfault_explain < MAX_FAULT_HOOK) g_fault_explain[g_nfault_explain++] = fn; }
void dm_fault_hook_register(int (*fn)(void *addr, int is_write, void *uc)) {
    if (g_nfault_hook >= MAX_FAULT_HOOK) die("too many page fault hooks");
    g_fault_hook[g_nfault_hook++] = fn;
}
static void (*g_res_report)(uint32_t tick, const char *why);   // Resource count callback (registered by the graphics layer, called by diag.c per tick / event)
void dm_res_report_register(void (*fn)(uint32_t tick, const char *why)) { g_res_report = fn; }
void (*dm_res_report_cb(void))(uint32_t, const char *) { return g_res_report; }
void dm_guest_write_prep_register(void (*fn)(void *addr, size_t len)) {
    if (g_nwrite_prep >= MAX_FAULT_HOOK) die("too many host pre-write hooks");
    g_write_prep[g_nwrite_prep++] = fn;
}
// Called before the host itself writes guest memory (read() straight into a guest buffer, etc.): for a system call a write-protected page does not trigger a page fault but returns EFAULT
void dm_guest_write_prepare(void *addr, size_t len) { for (int i = 0; i < g_nwrite_prep; i++) g_write_prep[i](addr, len); }

// The diagnostics module (the probes in diag.c) and the thread state dump (hle_thread.c) each register themselves here: a unit test that links only this file does not depend on them
static int (*g_trap_hook)(ucontext_t *uc);
void crash_set_trap_hook(int (*fn)(ucontext_t *uc)) { g_trap_hook = fn; }
void crash_set_dump_hook(void (*fn)(void)) { g_dump_hook = fn; }
void crash_set_thread_line(int (*fn)(char *b, size_t n)) { g_thread_line = fn; }   // PEANUTS
void crash_set_wait_dump(void (*fn)(void)) { g_wait_dump = fn; }
void crash_set_file_reads(void (*fn)(const uint64_t *, int)) { g_file_reads = fn; }   // 3DECKER-NX
#ifdef NX_VK_MALI   // 3DECKER-NX: the Mali engine's Vulkan state in a crash report (vk_android_mali)
static void (*g_vk_dump)(void);
void crash_set_vk_dump(void (*fn)(void)) { g_vk_dump = fn; }
#endif /* NX_VK_MALI */
// Dump the current state on demand (without exiting): the iOS app has no no-progress watchdog, so when the smoke test fails it sends dump through DM_LOG_PORT to trigger this -- what each guest thread is waiting on + the graphics-side wait points, the same thing the watchdog prints
void crash_dump_now(const char *why) { fprintf(stderr, "[dm] state dump (%s): tick %u / stage %s\n", why, atomic_load(&g_watch_tick), g_watch_stage[atomic_load(&g_watch_stage_idx)]); if (g_dump_hook) g_dump_hook(); if (g_wait_dump) g_wait_dump(); }
// Only the first crashing thread prints its state: when several threads crash at once (Unity's job threads often do), the dumps used to interleave and the process hung in the dump without exiting.
// Later threads stop in pause() until the process exits; the first thread re-entering (crashing again while printing, or the SIGALRM of the 15 s safety below) exits at once.
static _Atomic uintptr_t g_crash_owner;
static void crash_gate(int sig) {
    uintptr_t me = (uintptr_t)pthread_self(), none = 0;
    if (atomic_compare_exchange_strong(&g_crash_owner, &none, me)) { alarm(15); return; }
    if (none == me || sig == SIGALRM) _exit(128 + sig);   // SIGALRM goes to the process: the kernel gives it to the main thread, not to the one whose report hangs
    for (;;) pause();
}
// The text a register points at, as one line: a game that stops itself (an assertion, its heap check) ends in a BRK / UDF, and the message it had just written is often still in a
// register, while the words below show only its first 48 bytes in hex (LEGO Star Wars: The Skywalker Saga: "Memory corruption detected in BlockFree[..."). For the signals of such
// a stop only; at most 3 texts of 200 characters, printable ASCII, and only one that reads like such a message: a register may as well point at a player's name or at what they
// typed, and these logs are attached to public reports
static int crash_text_says(const char *t) {
    static const char *const k[] = {"assert", "abort", "corrupt", "detected", "fail", "error", "invalid", "fatal", "panic", "exception", "overflow", "out of memory", ".cpp", ".hpp", ".c:", ".h:"};
    for (size_t i = 0; i < sizeof k / sizeof *k; i++) if (strcasestr(t, k[i])) return 1;
    return 0;
}
static void crash_texts(const ucontext_t *uc) {
    uint64_t seen[3]; int n = 0;
    for (int i = 0; i < 29 && n < 3; i++) {
        uint64_t a = PLAT_UC_X(uc, i); char t[201]; int len = 0, dup = 0;
        if (a < 0x100000000ull) continue;
        for (int k = 0; k < n; k++) dup |= seen[k] == a;
        if (dup) continue;
        while (len < 200) {   // 8 bytes at a time: a text may end just before unmapped memory
            char w[8]; int k = 0;
            if (plat_mem_read(a + (uint64_t)len, w, sizeof w)) break;
            while (k < 8 && w[k] >= 0x20 && w[k] < 0x7f) t[len++] = w[k++];
            if (k < 8) break;
        }
        t[len] = 0;
        if (len < 16 || !crash_text_says(t)) continue;
        seen[n++] = a;
        fprintf(stderr, "[dm] x%d text: \"%s\"\n", i, t);
    }
}
// 3DECKER-NX: DM_CRASH_CODE=1: the game's instructions around the crash and around the calls that led to it, as words, so a patch of a game's own code (patches.tsv, which asserts
// the bytes it replaces) can be written from a report by someone without that game version. Off unless set: a report is public, and this is a piece of the game's code
static int g_crash_code;
static void crash_code(const char *what, uint64_t at, int before, int after) {
    module_t *m = module_of((void *)at); if (!m || (at & 3)) return;
    uint64_t base = (uint64_t)m->base, from = at - base < (uint64_t)before ? base : at - before;
    for (uint64_t a = from; a < at + (uint64_t)after; a += 32) {
        uint32_t w[8]; if (!module_of((void *)(a + 31)) || plat_mem_read(a, w, sizeof w)) break;
        fprintf(stderr, "[dm] code %s %s+%#llx:", what, m->name, (unsigned long long)(a - base));
        for (int i = 0; i < 8; i++) fprintf(stderr, " %08x", w[i]);
        fputc('\n', stderr);
    }
}
static void crash_codes(ucontext_t *uc) {
    uint64_t fp = PLAT_UC_FP(uc), pc = PLAT_UC_PC(uc) & ~31ull;
    crash_code("pc", pc, 0xa0, 0x100);
    for (int i = 0; i < 2 && fp && !(fp & 7); i++) {   // the two callers nearest to it
        uint64_t w[2]; if (plat_mem_read(fp, w, sizeof w)) break;
        crash_code("caller", strip_pac(w[1]) & ~31ull, 0xa0, 0xa0);
        if (w[0] <= fp) break;
        fp = w[0];
    }
}
// 3DECKER-NX: which pointer was null and where the game had read it from (null_from.h): one line, for a fault below 64 KB in the game's own code or a call of a null address
static void null_from_name(uint64_t a, char *b, size_t n) {
    module_t *m = module_of((void *)a);
    if (m) snprintf(b, n, "%s+%#llx", m->name, (unsigned long long)(a - (uint64_t)m->base)); else snprintf(b, n, "%#llx", (unsigned long long)a);
}
__attribute__((weak)) void nvn_cmd_last_say(void (*name)(uint64_t a, char *b, size_t n)) { (void)name; }   // hle_nvn.c; absent in the unit tests
static void crash_null_from(int sig, const siginfo_t *si, ucontext_t *uc) {
    uint64_t pc = PLAT_UC_PC(uc), x[31]; int call = pc < 0x10000;
    if ((sig != SIGSEGV && sig != SIGBUS) || (uint64_t)(uintptr_t)si->si_addr >= 0x10000) return;
    if (call) pc = PLAT_UC_LR(uc) - 4;
    module_t *m = module_of((void *)pc); if (!m || (pc & 3) || pc < (uint64_t)m->base) return;
    static uint32_t w[2 * NF_SIDE + 1]; static null_from f;   // static: the alternate stack is small, and one thread alone gets here (crash_gate)
    uint64_t lo = pc - (uint64_t)m->base < NF_SIDE * 4 ? (uint64_t)m->base : pc - NF_SIDE * 4; int n = (int)((pc - lo) / 4) + 1 + NF_SIDE;
    if (plat_mem_read(lo, w, (size_t)n * 4)) { n -= NF_SIDE; if (plat_mem_read(lo, w, (size_t)n * 4)) return; }   // the end of the code: only what comes before
    for (int i = 0; i < 29; i++) x[i] = PLAT_UC_X(uc, i);
    x[29] = PLAT_UC_FP(uc); x[30] = PLAT_UC_LR(uc);
    f = (null_from){.w = w, .n = n, .at = lo, .x = x, .sp = PLAT_UC_SP(uc), .rd = plat_mem_read, .name = null_from_name};
    char t[640]; if (null_from_text(&f, pc, call, t, sizeof t)) fprintf(stderr, "[dm] null from: %s\n", t);
    nvn_cmd_last_say(null_from_name);
}
static struct sigaction crash_prev[NSIG];   // the handlers before ours (crash_install), for the tombstone
// Whether this CPU has pointer authentication (FEAT_PAuth). The emulation below and loader.c's return rewrite are only for CPUs without it: where it exists,
// PACIBSP really signs the return address, so a plain RET would jump to a signed address, and a SIGILL at RETAB is a real authentication failure (FPAC)
#include <sys/auxv.h>
int dm_host_has_pac(void) { static int v = -1; if (v < 0) v = (getauxval(AT_HWCAP) & (1ul << 30)) != 0; return v; }   // HWCAP_PACA

// What the faulting address was, for SIGSEGV / SIGBUS: the kernel's code (unmapped or no permission), whether the access was a write, and the mappings of
// /proc/self/maps around it. A write into a page that a fault hook should have released (the dirty tracker's write protection, a pool swap's read-only window) and
// one into a range something unmapped look the same in pc and the registers; this tells them apart (a crash in Kirby's LZ4 decoder into a memory pool, 2026-11-13)
static void crash_fault_where(int sig, const siginfo_t *si, ucontext_t *uc, int is_write) {
    if (sig != SIGSEGV && sig != SIGBUS) return;
    const char *code = "?";
    if (sig == SIGSEGV) code = si->si_code == SEGV_MAPERR ? "SEGV_MAPERR: nothing mapped there" : si->si_code == SEGV_ACCERR ? "SEGV_ACCERR: mapped, no permission" : "other";
    else code = si->si_code == BUS_ADRALN ? "BUS_ADRALN" : si->si_code == BUS_ADRERR ? "BUS_ADRERR" : si->si_code == BUS_OBJERR ? "BUS_OBJERR" : "other";
    fprintf(stderr, "[dm] fault: code %d (%s), %s, %d fault hooks did not claim it\n", si->si_code, code, is_write ? "write" : "read", g_nfault_hook);
    uint64_t a = (uint64_t)(uintptr_t)si->si_addr;
    uint32_t in; if (sig == SIGBUS && !a && !plat_mem_read(PLAT_UC_PC(uc), &in, sizeof in)) {   // 3DECKER-NX: the kernel gives no address with a synchronous external abort: the instruction's own (crash_insn.h)
        int b = crash_ldst_base(in); if (b >= 0) a = b == 31 ? PLAT_UC_SP(uc) : PLAT_UC_X(uc, b);
        fprintf(stderr, "[dm] fault: no address from the system: esr %#llx, instruction %08x%s, its address register holds %#llx\n", (unsigned long long)PLAT_UC_ESR(uc), in,
                b < 0 ? " (no load or store)" : crash_ldst_excl(in) ? " (exclusive or atomic)" : "", (unsigned long long)a);
    }
#if defined(__linux__)
    FILE *f = fopen("/proc/self/maps", "re"); if (!f) return;
    char prev[384] = "", ln[384]; int after = -1;   // the line before the address, the one holding it (or the gap), the one after
    while (fgets(ln, sizeof ln, f)) {
        if (!strchr(ln, '\n')) { int c; while ((c = getc(f)) != EOF && c != '\n') {} }
        else *strchr(ln, '\n') = 0;
        unsigned long lo, hi; if (sscanf(ln, "%lx-%lx", &lo, &hi) != 2) continue;
        if (after >= 0) { fprintf(stderr, "[dm] fault maps:   %s\n", ln); break; }
        if (hi <= a) { snprintf(prev, sizeof prev, "%s", ln); continue; }
        if (prev[0]) fprintf(stderr, "[dm] fault maps:   %s\n", prev);
        if (lo > a) { fprintf(stderr, "[dm] fault maps: > %#llx is in no mapping\n[dm] fault maps:   %s\n", (unsigned long long)a, ln); break; }
        fprintf(stderr, "[dm] fault maps: > %s\n", ln); after = 1;
    }
    fclose(f);
#endif
    for (int i = 0; i < g_nfault_explain; i++) g_fault_explain[i]((void *)(uintptr_t)a);
}
// PEANUTS: #976, the default when hle_sdk16.c is not linked (host tests); hle_sdk16.c's definition prints the game log's pending repeat count
__attribute__((weak)) void diag_flush_repeats(int try_only) { (void)try_only; }
// One line with write(): head, sig, and pc / lr as module offsets (module_of is a table lookup): the crash header a report keeps when nothing after it gets out
static void crash_line(const char *head, int sig, ucontext_t *uc, const char *note) {
    char b[256]; int n = snprintf(b, sizeof b, "%s sig=%d (%s)", head, sig, note);
    uint64_t at[2] = {PLAT_UC_PC(uc), PLAT_UC_LR(uc)};
    for (int k = 0; k < 2 && n < (int)sizeof b - 1; k++) { module_t *m = module_of((void *)at[k]);
        n += m ? snprintf(b + n, sizeof b - n, " %s=%s+%#llx", k ? "lr" : "pc", m->name, at[k] - (uint64_t)m->base) : snprintf(b + n, sizeof b - n, " %s=%#llx", k ? "lr" : "pc", at[k]); }
    if (n > (int)sizeof b - 2) n = (int)sizeof b - 2;
    b[n++] = '\n';
    if (write(2, b, (size_t)n) < 0) {}
}
// 3DECKER-NX: a write through null is often an allocation that failed (Breath of the Wild #539: operator new answered null in a model's setup). The objects the registers and the stack
// point at, whose first word is a vtable in a module, print the words where sead's heaps keep their start, size, free and used bytes (+0x28 to +0x48) and a frame heap its head and tail
// (+0xe0, +0xe8), so the log says which heap was full and by how much. Every read goes through plat_mem_read; at most 12 objects
static void crash_null_heaps(ucontext_t *uc) {
    uint64_t seen[12], sp = PLAT_UC_SP(uc); int n = 0;
    for (int i = 0; i < 29 + 192 && n < 12; i++) {
        uint64_t a = 0, w[32];
        if (i < 29) a = PLAT_UC_X(uc, i);
        else if (!sp || (sp & 7) || plat_mem_read(sp + (uint64_t)(i - 29) * 8, &a, 8)) continue;
        if (a < 0x100000000ull || (a & 7) || module_of((void *)a) || plat_mem_read(a, w, sizeof w) || !module_of((void *)w[0])) continue;
        int dup = 0; for (int k = 0; k < n; k++) dup |= seen[k] == a;
        if (dup) continue;
        seen[n++] = a;
        fprintf(stderr, "[dm] null write, object %#llx (%s%d):", (unsigned long long)a, i < 29 ? "x" : "stack+8*", i < 29 ? i : i - 29);
        off("vtable", w[0]);
        for (int k = 5; k <= 9; k++) fprintf(stderr, " +%#x=%#llx", k * 8, (unsigned long long)w[k]);
        fprintf(stderr, " +0xe0=%#llx +0xe8=%#llx\n", (unsigned long long)w[28], (unsigned long long)w[29]);
    }
}
// 3DECKER-NX: what the GPU was doing (vka_exec.c gpu_state, vka_crashgpu.h), for every fatal signal. Last of the report but the thread dump, and guarded: it reads what other threads may be
// changing, so a fault in it comes back here (on_crash) and the report goes on without the rest of it. No lock is taken on the way: another thread may hold any
static void (*_Atomic g_gpu_state)(void);
void crash_set_gpu_state(void (*fn)(void)) { atomic_store(&g_gpu_state, fn); }
static sigjmp_buf g_gpu_state_jb; static _Atomic uintptr_t g_gpu_state_in;   // the thread inside it
static void crash_gpu_state(void) {
    void (*say)(void) = atomic_load(&g_gpu_state); if (!say) return;
    if (sigsetjmp(g_gpu_state_jb, 1)) { atomic_store(&g_gpu_state_in, 0); static const char no[] = "[dm] GPU at crash: reading it failed, the report goes on\n"; if (write(2, no, sizeof no - 1) < 0) {} return; }
    atomic_store(&g_gpu_state_in, (uintptr_t)pthread_self());
    sigset_t un, was; sigemptyset(&un); sigaddset(&un, SIGSEGV); sigaddset(&un, SIGBUS); pthread_sigmask(SIG_UNBLOCK, &un, &was);   // the signal being handled is blocked: a second one would end the process unheard
    say();
    atomic_store(&g_gpu_state_in, 0); pthread_sigmask(SIG_SETMASK, &was, 0);
}
__attribute__((weak)) void fs_missing_crash(void) {}   // 3DECKER-NX: hle_fs.c: the game's own files it asked for last and did not get; absent in the unit tests
static void on_crash(int sig, siginfo_t *si, void *uc_) {
    if ((sig == SIGSEGV || sig == SIGBUS) && atomic_load(&g_gpu_state_in) == (uintptr_t)pthread_self()) siglongjmp(g_gpu_state_jb, 1);   // 3DECKER-NX: before the fault hooks, which take locks
    ucontext_t *uc = uc_;
    if (sig == SIGTRAP && g_trap_hook && g_trap_hook(uc)) return;
    // Armv9 pointer authentication on a host that has none. Switch 2 modules
    // ("Ounce") are built with the B key: PACIBSP in every prologue, RETAB in
    // every epilogue (main: 117,937 PACIBSP / 92,182 RETAB). On a core without
    // FEAT_PAuth (Armv8.2 — Cortex-A78/X1 and older, so Snapdragon 888) the
    // HINT forms decode as NOP, so the return address is never signed; but
    // RETAA/RETAB are not hints — they are UNDEFINED there and raise SIGILL —
    // and the register D/I forms fault the same way. Emulate what a core
    // without PAC does: a return branches to the (unsigned) x30, and a
    // sign/strip is a NOP. Hosts that implement PAC never reach this.
    if (sig == SIGILL && !dm_host_has_pac()) {
        uint32_t insn = 0;
        if (!plat_mem_read(PLAT_UC_PC(uc), &insn, sizeof insn)) {
            if (insn == 0xD65F0FFFu || insn == 0xD65F0BFFu) {          // RETAB / RETAA (fallback: loader.c rewrites these to RET)
                PLAT_UC_PC(uc) = PLAT_UC_LR(uc);
                return;
            }
            if ((insn & 0xFFC0FC00u) == 0x9AC03000u) {                 // PACGA Xd, Xn, Xm
                // Generic-key PAC. NintendoSDK hashes the register file with it
                // (sdk: 58 sites; the digest is stored and later recomputed).
                // The G key is random per boot and the guest never sees it, so no
                // code can compare a result against a constant -- a deterministic
                // stand-in keeps every in-run use identical. The real layout has
                // the code in the upper 32 bits and zero below, which is what the
                // callers' "lsr #32" expects.
                const uint32_t rd = insn & 0x1Fu, rn = (insn >> 5) & 0x1Fu, rm = (insn >> 16) & 0x1Fu;
                const uint64_t a = rn == 31 ? 0 : PLAT_UC_X(uc, rn);
                const uint64_t b = rm == 31 ? 0 : PLAT_UC_X(uc, rm);
                uint64_t h = a ^ (b * 0x9E3779B97F4A7C15ull);
                h ^= h >> 33; h *= 0xC2B2AE3D27D4EB4Full; h ^= h >> 29;
                if (rd != 31) PLAT_UC_X(uc, rd) = (h & 0xFFFFFFFFull) << 32;
                PLAT_UC_PC(uc) += 4;
                return;
            }
            switch (insn & 0xFFFFFC00u) {                              // PACIA/IB/DA/DB, AUTIA/IB/DA/DB
            case 0xDAC10000u: case 0xDAC10400u: case 0xDAC10800u: case 0xDAC10C00u:
            case 0xDAC11000u: case 0xDAC11400u: case 0xDAC11800u: case 0xDAC11C00u:
                PLAT_UC_PC(uc) += 4;
                return;
            }
        }
    }
    if (sig == SIGSEGV || sig == SIGBUS) {
        int is_write = (int)((PLAT_UC_ESR(uc) >> 6) & 1);   // The WnR bit of ESR
        for (int i = 0; i < g_nfault_hook; i++) if (g_fault_hook[i](si->si_addr, is_write, uc)) return;
    }
    crash_gate(sig);
    // The stderr lock may be held by another thread (stuck or suspended): the fprintf below would hang with it, the time limit's SIGALRM could not end the run, and the log would get nothing.
    // If it still cannot be taken after 1 s, write a single line with write() (pc / lr as module offsets) and exit. When this thread itself holds the lock, ftrylockfile still succeeds (file locks are recursive), unaffected
    for (int i = 0; ftrylockfile(stderr); i++) {
        if (i < 100) { usleep(10000); continue; }
        crash_line("[dm] CRASH", sig, uc, "stderr held for 1 s, no dump");
        fs_missing_crash();   // 3DECKER-NX: write() only
        crash_gpu_state();   // 3DECKER-NX: write() only, as the line above
        _exit(128 + sig);
    }
    crash_line("[dm] crash first", sig, uc, "the full report follows");   // 3DECKER-NX: before anything that can fault again (dladdr, the stdio report), so a log always has it;
    // its own prefix, not "[dm] CRASH": the log digests (LogDigest.java, log_digest.py) read and count the first CRASH line, which is the full one
    funlockfile(stderr);
    fs_missing_crash();   // 3DECKER-NX: write() only
    diag_flush_repeats(1);   // PEANUTS: #976, the game log's pending repeat count; trylock, never blocks here
    fprintf(stderr, "[dm] CRASH sig=%d", sig);
    off("addr", (uint64_t)si->si_addr); off("pc", PLAT_UC_PC(uc)); off("lr", PLAT_UC_LR(uc));
    fprintf(stderr, " sp=%#llx\n", (unsigned long long)PLAT_UC_SP(uc));
    for (int i = 0; i < 29; i++) fprintf(stderr, "x%d=%#llx%s", i, (unsigned long long)PLAT_UC_X(uc, i), i % 6 == 5 ? "\n" : " ");
    fprintf(stderr, "\n");
#ifdef NX_VK_MALI   // 3DECKER-NX
    if (g_vk_dump) g_vk_dump();
#endif /* NX_VK_MALI */
    crash_fault_where(sig, si, uc, (sig == SIGSEGV || sig == SIGBUS) ? (int)((PLAT_UC_ESR(uc) >> 6) & 1) : 0);
    crash_null_from(sig, si, uc);   // 3DECKER-NX
    // PEANUTS: which guest thread crashed and the game code it came from (a pc in the host or a driver names none), and the main module's build ID, which the game's
    // offsets belong to. One line, read by the log digest (dm/tools/log_digest.py, LogDigest) for the error's technical line
    {   char tb[200]; const char *mb = dm_main_build();
        fprintf(stderr, "[dm] crash thread: %s; main build %s\n", g_thread_line && g_thread_line(tb, sizeof tb) ? tb : "not a guest thread", *mb ? mb : "-"); }
    if (sig == SIGILL || sig == SIGTRAP || sig == SIGABRT) crash_texts(uc);
    // What the registers point at: the first six words of each readable target (read with vm_read_overwrite, which fails instead of faulting); a word inside a module prints as a module offset, so an object's vtable names its class
    for (int i = 0; i < 29; i++) {
        uint64_t a = PLAT_UC_X(uc, i), w[6];
        if (a < 0x100000000ull || (a & 7) || plat_mem_read(a, w, sizeof w)) continue;
        fprintf(stderr, "[dm] *x%d:", i);
        for (int k = 0; k < 6; k++) off("", w[k]);
        fputc('\n', stderr);
    }
    if ((sig == SIGSEGV || sig == SIGBUS) && (uint64_t)(uintptr_t)si->si_addr < 0x1000 && ((PLAT_UC_ESR(uc) >> 6) & 1)) crash_null_heaps(uc);   // 3DECKER-NX
    dm_backtrace(PLAT_UC_FP(uc));
    if (g_crash_code) crash_codes(uc);   // 3DECKER-NX
    // Both read the stack through the kernel, a word at a time: a stack overflow's sp lies at the end of its mapping, and a fault here would end the report before the thread dump
    // Stack scan: when the frame chain is broken (a return address was overwritten, pc = lr lands on garbage) the backtrace prints nothing; scan 512 words up from sp and list everything that resolves to a module / host symbol (nearest callers first)
    {   uint64_t sp = PLAT_UC_SP(uc);   // The frame just popped (when a return address was overwritten, the bad value and the leftovers of whatever overwrote it sit below sp)
        fprintf(stderr, "[dm] fp=%#llx  0x100 bytes below sp:", (unsigned long long)PLAT_UC_FP(uc));
        for (int i = -32; i < 0 && sp && !(sp & 7); i++) { uint64_t v;
            if (plat_mem_read(sp + (uint64_t)(int64_t)i * 8, &v, 8)) fprintf(stderr, "%s?", (i + 32) % 4 ? " " : "\n[dm]   ");
            else fprintf(stderr, "%s%llx", (i + 32) % 4 ? " " : "\n[dm]   ", (unsigned long long)v); }
        fputc('\n', stderr); }
    {   uint64_t sp = PLAT_UC_SP(uc); int n = 0;
        fprintf(stderr, "[dm] stack scan sp=%#llx:", (unsigned long long)sp);
        for (int i = -32; i < 512 && n < 24 && sp && !(sp & 7); i++) {
            uint64_t v; Dl_info di;
            if (plat_mem_read(sp + (uint64_t)(int64_t)i * 8, &v, 8) || v < 0x100000000ull || (v & 3)) continue;
            int mod = -1; for (int k = 0; k < g_nmod; k++) { uint64_t b = (uint64_t)(uintptr_t)g_mod[k].base; if (v >= b && v < b + g_mod[k].size) mod = k; }
            if (mod >= 0) { fprintf(stderr, " [%+d]%s+%#llx", i * 8, g_mod[mod].name, (unsigned long long)(v - (uint64_t)(uintptr_t)g_mod[mod].base)); n++; }
            else if (dladdr((void *)v, &di) && di.dli_sname && di.dli_fname && strstr(di.dli_fname, "dmhost")) { fprintf(stderr, " [%+d]%s+%#llx", i * 8, di.dli_sname, (unsigned long long)(v - (uint64_t)di.dli_saddr)); n++; }
        }
        fputc('\n', stderr); }
    if (g_file_reads && (sig == SIGSEGV || sig == SIGBUS)) { uint64_t x[29]; for (int i = 0; i < 29; i++) x[i] = PLAT_UC_X(uc, i); g_file_reads(x, 29); }   // 3DECKER-NX: after the backtrace, before the thread dump that ends a report's crash part
    crash_gpu_state();   // 3DECKER-NX
    if (g_dump_hook) g_dump_hook();
    // Hand the signal on to the handler that was there before ours (debuggerd's, behind ART's libsigchain), so the phone also writes a tombstone and logs a native backtrace with
    // libnxhost's symbols. A fault returns and runs the instruction again into that handler; abort and the others are raised again. SIGALRM (the watchdogs) ends here
    if (sig != SIGALRM && crash_prev[sig].sa_handler != SIG_IGN) {
        fflush(stderr); sigaction(sig, &crash_prev[sig], 0);
        if (sig == SIGSEGV || sig == SIGBUS || sig == SIGILL || sig == SIGTRAP) return;
        sigset_t un; sigemptyset(&un); sigaddset(&un, sig); pthread_sigmask(SIG_UNBLOCK, &un, 0);   // the handler runs with sig blocked
        raise(sig);
    }
    _exit(128 + sig);
}
// The signal alternate stack is per thread: every guest thread must call this when it starts running (only then can the crash state be printed on the alternate stack on a stack overflow)
// The alternate stack is released when the thread exits: the pthread key destructor is called at thread exit (disable the alternate stack first, then free). The game frequently starts short-lived threads, and without releasing each one leaks 64 KiB.
static pthread_key_t g_altstack_key;
static pthread_once_t g_altstack_once = PTHREAD_ONCE_INIT;
static void altstack_free(void *p) { stack_t off = {.ss_flags = SS_DISABLE}; sigaltstack(&off, 0); free(p); }
static void altstack_key_init(void) { if (pthread_key_create(&g_altstack_key, altstack_free)) die("altstack key"); }
void crash_thread_init(void) {
    pthread_once(&g_altstack_once, altstack_key_init);
    if (pthread_getspecific(g_altstack_key)) return;                 // Repeated calls on the same thread do not allocate again
    stack_t ss = {.ss_sp = malloc(65536), .ss_size = 65536}; sigaltstack(&ss, 0);
    pthread_setspecific(g_altstack_key, ss.ss_sp);
}
void crash_install(void) {
    crash_thread_init();
    struct sigaction sa = {.sa_sigaction = on_crash, .sa_flags = SA_SIGINFO | SA_ONSTACK};
    sigaction(SIGALRM, &sa, 0);
    // Both watchdogs are turned on only when a test explicitly sets DM_WATCH / DM_WATCH_STALL: the product (the player launches from the desktop, no environment variables) turns on neither.
    // Found by reading the code: iOS main.m did setenv DM_WATCH=30 by default → the player's launch was killed by SIGALRM at 30 s; the no-progress watchdog defaulted to 15 s → the pause menu (ticks stopped) was killed at 15 s
    const char *watch = getenv("DM_WATCH"), *stall = getenv("DM_WATCH_STALL");
    if (watch) alarm(atoi(watch));
    // PEANUTS: DM_STALL_DUMP
    const char *sdump = getenv("DM_STALL_DUMP");
    if (sdump && atoi(sdump) > 0) g_watch_dump_s = (unsigned)atoi(sdump);
    const char *code = getenv("DM_CRASH_CODE"); g_crash_code = code && atoi(code) > 0;   // 3DECKER-NX
    const char *same = getenv("DM_SAME_DUMP");   // 3DECKER-NX
    if (same && atoi(same) > 0) g_same_dump_s = (unsigned)atoi(same);
    if (watch || stall || g_watch_dump_s || g_same_dump_s) {
        g_watch_stall = watch || stall ? (stall && atoi(stall) > 0 ? (unsigned)atoi(stall) : 15) : 0;
        atomic_store(&g_watch_last_ns, watch_now_ns());
        pthread_t th; if (pthread_create(&th, NULL, watchdog_main, NULL)) die("watchdog thread");
        pthread_detach(th);
    }
    // In an app these calls reach ART's libsigchain, which keeps its own handler in front: a SIGSEGV or SIGBUS goes to ART's fault manager first (implicit null checks, stack
    // overflow and the userfaultfd GC, all for ART's own threads and code) and comes here when ART declines it, with SA_ONSTACK kept. Guest threads are plain pthreads that ART
    // never attaches, so it declines every guest fault. What was installed before (debuggerd's handler) is kept for on_crash to hand on to
    sigaction(SIGSEGV, &sa, &crash_prev[SIGSEGV]); sigaction(SIGBUS, &sa, &crash_prev[SIGBUS]); sigaction(SIGILL, &sa, &crash_prev[SIGILL]); sigaction(SIGTRAP, &sa, &crash_prev[SIGTRAP]);
    sigaction(SIGABRT, &sa, &crash_prev[SIGABRT]);
}
