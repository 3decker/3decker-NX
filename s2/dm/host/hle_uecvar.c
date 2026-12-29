// Unreal console variables found by their registered names, and the texture streaming pool the profile's ue_texture_pool raises.
// The rewriter finds each TAutoConsoleVariable the host may write in main (dm/tools/ue_cvar.py: its static constructor's registration, in any Unreal 4 / 5 build) and names it in main's
// fixups (UE_CVAR:<name>); the object holds at +0x10 the pointer to the variable's value, the game thread's copy, then the render thread's. Called on every present (hle_nvn.c)
#include "hle.h"

static int rd(uint64_t a, void *out, size_t n) { return a >= 0x1000 && !plat_mem_read(a, out, n); }

// main's offset of the TAutoConsoleVariable registered under `name`, 0 if the rewriter found none (not an Unreal main, not one of ue_cvar.py's NAMES, or registered at two objects)
uint64_t dm_ue_cvar(const char *name) {
    for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main"))
        for (int k = 0; k < g_mod[i].n_ue_cvar; k++) if (!strcmp(g_mod[i].ue_cvar[k].name, name)) return g_mod[i].ue_cvar[k].off;
    return 0;
}

// ue_texture_pool: r.Streaming.PoolSize, the megabytes Unreal's texture streamer keeps resident; past it the streamer drops the top mips of the textures in view. The game's
// device profile sets it (DRAGON QUEST VII Reimagined: 200 on the Switch, 1000 on Windows) and the streaming manager reads it again whenever it changes. The host raises a smaller
// value the game sets to the target, whenever the game sets it back; a larger one, or -1 (no pool size: the engine sizes its pool otherwise), stays. The profile key applies on the
// Mac; on iOS only DM_UE_TEXTURE_POOL turns it on (Documents/env.txt), until an iPhone run shows the memory fits. DM_UE_TEXTURE_POOL=0 leaves the game's value
// Unreal 5 hands a draw's parameters to a shader that is not there: FRHICommandSetShaderParameters calls the context's RHISetShaderParameters with a null shader, whose first
// instructions read the shader's frequency (+0x9c) and branch on it. Orbitals does it now and then while its dynamic resolution goes down (Alpine's two runs), and the read ends
// the run. There is nothing to set for a stage without a shader, so the call returns to its caller, exact at a function's first instruction. Found by those instructions, not
// by an address (after Alpine 2.0.840, GPL-3.0). Any main where the rewriter found an Unreal console variable; nothing but a fault that would have ended the run gets here
static int ue_null_shader(const uint32_t in[4], uint64_t addr, uint64_t shader) {   // ldrb w8,[x1,#0x9c]; cmp w8,#1; b.le ...; cmp w8,#2
    return !shader && addr == 0x9c && in[0] == 0x39427028 && in[1] == 0x7100051f && (in[2] & 0xff00001f) == 0x5400000d && in[3] == 0x7100091f;
}
// Unreal 5's IncrementalPurgeGarbage ends the run on purpose when an object is not ready to be destroyed after 10 s: it loads a null global pointer into x8 and stores the object (x19)
// through it. A render thread busy with pipelines made on the way can take longer than that on a phone. Passing over the store lets the function return to its caller, which waits on.
// The five instructions were read in Yoshi and the Mysterious Book's main only (Alpine 2.0.920, GPL-3.0; no other game of ours was looked at), so only that game has the hook; found by the
// instructions, not by an address. A wait that goes on for UE_GC_WAIT_S more seconds is a real hang: the store then ends the run as in the game, and the log says where
enum { UE_GC_WAIT_S = 120, UE_GC_GAP_S = 15 };
static int ue_gc_game(uint64_t program) { return program == 0x0400245021D2C000ull; }
static int ue_gc_stuck(const uint32_t in[5], uint64_t addr, uint64_t x8) {   // adrp x8,...; ldr x8,[x8,#...]; str x19,[x8]; ldr x19,[sp,#0x10]; ldp x29,x30,[sp],#0x20
    return !addr && !x8 && (in[0] & 0x9f00001f) == 0x90000008 && (in[1] & 0xffc003ff) == 0xf9400108 && in[2] == 0xf9000113 && in[3] == 0xf9400bf3 && in[4] == 0xa8c27bfd;
}
typedef struct { uint64_t since, last; } ue_gc_wait;
static int ue_gc_go_on(ue_gc_wait *w, uint64_t now_s) {   // a store more than UE_GC_GAP_S after the last one is another wait
    if (!w->since || now_s - w->last > UE_GC_GAP_S) w->since = now_s;
    w->last = now_s;
    return now_s - w->since < UE_GC_WAIT_S;
}
#if defined(__aarch64__) || defined(__arm64__)
static int ue_gc_stuck_fault(void *addr, int is_write, void *ucv) {
    ucontext_t *uc = ucv; uint32_t in[5]; uint64_t pc = PLAT_UC_PC(uc);
    if (!is_write || addr || PLAT_UC_X(uc, 8) || pc < 0x1008 || plat_mem_read(pc - 8, in, sizeof in) || !ue_gc_stuck(in, (uint64_t)(uintptr_t)addr, PLAT_UC_X(uc, 8))) return 0;
    static ue_gc_wait w; static unsigned n;   // the garbage collector's thread only
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    if (!ue_gc_go_on(&w, (uint64_t)t.tv_sec + 1)) { fprintf(stderr, "[dm] main: Unreal's garbage collection still waits after %d s more: the game ends itself\n", UE_GC_WAIT_S); return 0; }
    PLAT_UC_PC(uc) = pc + 4;
    if (++n <= 5 || n == 100 || n == 10000) fprintf(stderr, "[dm] main: Unreal's garbage collection waited 10 s for the render thread: it waits on, %u so far (object %#llx)\n", n, (unsigned long long)PLAT_UC_X(uc, 19));
    return 1;
}
static int ue_null_shader_fault(void *addr, int is_write, void *ucv) {
    ucontext_t *uc = ucv; uint32_t in[4]; uint64_t pc = PLAT_UC_PC(uc);
    if (is_write || (uint64_t)(uintptr_t)addr != 0x9c || PLAT_UC_X(uc, 1) || plat_mem_read(pc, in, sizeof in) || !ue_null_shader(in, (uint64_t)(uintptr_t)addr, PLAT_UC_X(uc, 1))) return 0;
    static _Atomic unsigned n_; unsigned n = ++n_; PLAT_UC_PC(uc) = PLAT_UC_LR(uc);
    if (n <= 3 || n == 100 || n == 10000) fprintf(stderr, "[dm] main: Unreal set parameters for a shader that is not there: passed over, %u so far\n", n);
    return 1;
}
#endif
static void ue_null_shader_hook(void) {
#if defined(__aarch64__) || defined(__arm64__)
    static int hooked; if (hooked) return;
    hooked = 1; if (dm_ue_cvar("r.Streaming.PoolSize")) dm_fault_hook_register(ue_null_shader_fault);
    if (ue_gc_game(DM_GAME_PROGRAM_ID)) dm_fault_hook_register(ue_gc_stuck_fault);
#endif
}
void dm_ue_cvar_tick(void) {
    static int state = -1, target, nlog; static uint64_t obj_off; static const char *src;
    ue_null_shader_hook();
    if (!state) return;
    if (state < 0) {
        state = 0;
        const char *e = getenv("DM_UE_TEXTURE_POOL");
        target = e ? atoi(e) : PLAT_IOS ? 0 : DM_GAME_UE_TEXTURE_POOL; src = e ? "DM_UE_TEXTURE_POOL" : "game profile ue_texture_pool";
        if (target <= 0) { if (DM_GAME_UE_TEXTURE_POOL) LOGQ(mem, "main: Unreal r.Streaming.PoolSize left as the game sets it (%s)", e ? src : "iOS without DM_UE_TEXTURE_POOL"); return; }
        obj_off = dm_ue_cvar("r.Streaming.PoolSize");
        if (!obj_off) { LOG("[RED] main: Unreal r.Streaming.PoolSize not found in main by the rewriter (ue_cvar.py; %s %d MB not applied)", src, target); return; }
        LOGQ(mem, "main: Unreal r.Streaming.PoolSize at main+%#llx, raised to %d MB (%s)", (unsigned long long)obj_off, target, src);
        state = 1;
    }
    uint8_t *base = NULL;
    for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main")) base = g_mod[i].base;
    uint64_t val;
    if (!base || !rd((uint64_t)(uintptr_t)(base + obj_off + 0x10), &val, sizeof val) || !val) return;   // not created yet
    for (int c = 0; c < 2; c++) {
        int32_t cur, *p = (int32_t *)(uintptr_t)(val + 4 * (uint64_t)c);
        if (!rd((uint64_t)(uintptr_t)p, &cur, sizeof cur) || cur <= 0 || cur >= target) continue;
        dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, target, __ATOMIC_RELAXED);
        if (nlog < 8) { nlog++; LOGQ(mem, "main: Unreal r.Streaming.PoolSize (%s thread) %d → %d MB (%s)", c ? "render" : "game", cur, target, src); }
    }
}
