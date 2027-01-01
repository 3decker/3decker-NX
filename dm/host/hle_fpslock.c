// Engine frame limits kept in game memory (FPSLocker's evaluate_write entries): some engines cap their own frame rate with a value the host can raise. The target is the profile's
// fps_target (DM_FPS_TARGET overrides; 0 = leave the game's own limit), the same key that drives Tears of the Kingdom's frame step (loader.c install_fps_state). Called on every present
// (hle_nvn.c); the game sets the values after boot and may set them again, so each is written whenever it differs. Fixed addresses: each row runs only on the main build it was found in (AGENTS.md).
// Unreal Engine needs no row: the rewriter finds its console variables by their registered names in any build (dm/tools/ue_cvar.py, main's fixups UE_CVAR:<name>), and the host writes
// the frame limit, the profile's ue_fps_cvar (t.MaxFPS, or a game's own variable its settings apply to t.MaxFPS: SHIN MEGAMI TENSEI V: Vengeance's Project.FrameRateLimit), and the
// present interval, rhi.SyncInterval (nvn.SyncInterval in UE 4.18's Switch RHI: DRAGON QUEST XI S). Each is a TAutoConsoleVariable whose +0x10 points to its value, the game thread's
// copy then the render thread's. The games' configs set the limit to 30 and the interval to 2 (their notes name the .ini files)
#include "hle.h"
#include <stdatomic.h>
#include <stdlib.h>
#include <time.h>
#include <sys/mman.h>
#include <errno.h>

// What a field holds: the frame rate as a float, double or int32, vsyncs per frame (60 / frame rate) as an int32, or the frame time in milliseconds as a float. Copies: consecutive copies of the
// value (Unreal keeps one for the game thread, one for the render thread). A row with no pointer (ptr_off 0) has its field at main + field: a constant in main's read-only data, which the loader
// leaves writable (the image's data block on iOS too, loader.c map_image).
// At 60 a frame time gets MS_MARGIN less than the vsync: such a limiter counts from the frame's start, and the work after it (the GPU fence wait, the next frame's start) adds to the
// period, so frames at exactly 16.667 ms came 0.11 ms late each on the Mac (59.6 fps, every 150th frame shown two vsyncs). Slightly shorter, the host's present pacing sets the pace
// (the acquire waits): Luigi's Mansion 3's display interval p99 18.69 → 16.67 ms, 60.0 fps. Not at 30: with present_interval display the presents follow every vsync and hold no
// frame for two, so a shorter time showed some frames for one (30.4 fps); 30 writes the game's own 33.333 ms
// Also: a frame time in ticks as a uint32 (scale / frame rate: 19,200,000 for the Switch's 19.2 MHz system tick), a frame step in seconds as a float (1 / frame rate), and a mode
// switch an engine reads before it takes those fields at all (written 1 at any target)
// And a floor: the least vsyncs per frame (60 / frame rate) a dynamic present interval controller may pick (sead's, Donkey Kong Bananza). Unlike the others it does not fix the
// rate: the game still raises its interval when frames run long and steps its logic by the interval it picked, so presentation keeps following the game's interval
// (dm_fps_lock_engine leaves floors out). Target 60 writes 1, the controller's own floor. The int32 after the floor is the controller's own maximum, which the game sets (3 in
// Donkey Kong Bananza): a floor above it breaks the controller's min <= max, and DKB's then stayed at the floor (interval 4 at a 15 cap) and never came back down when the host
// put its floor back, until the game restarted. So a floor row never writes above that maximum, and a rate needing more vsyncs than that is not offered (row_holds)
// The vsync kinds hold only rates that divide 60 (60, 30, 20, 15); the rate kinds any target (rate_ok)
// And a step count: a framework that runs a whole number of fixed steps each frame and presents at that many vsyncs, picked by a mode field before it (a profile's fps_steps rows; steps_tick)
// PEANUTS: new EXTRA_VSYNCS_U8 lock kind (Link's Awakening's and Echoes of Wisdom's fps_lock rows use it).
// And a frame controller's range of extra vsyncs as two bytes, the least then the most it may wait (Link's Awakening's Grezzo controller: its 30 fps mode is one extra vsync with two
// world steps a frame; a late frame takes it there, a quick one back, no hysteresis). Target 60 writes 0, 0 (never 30: a late frame shows one vsync late instead), 30 writes 1, 1.
// The game rewrites both itself (boost on and off, a level's own least), so the row is re-asserted at every present; the game keeps setting its present interval (follows_game)
// And a game's own present interval (1 = 60 fps, 2 = 30 fps) and its interval mode (vsyncs - 1), which the game sets itself (NieR:Automata's display object, its fps_lock
// rows): written 60 / rate (and that - 1) only while the game holds one of its own two values, never put back at the game's own (the game sets them again), and
// the interval's change logged as "<name> <was> → <now> (<rate> fps; <source>)" (the mode's not at all)
// 3DECKER-NX: NRS_MODE_U8: NetherRealm's frame rate controller (Mortal Kombat 1, dm/games/01006560184E6000/README.md, Frame rate). The game runs its fights at a fixed 1/60 s a
// frame and its cinematics at 1/30 s, by a mode it picks itself; in its own 30 fps mode a fight runs two 1/60 s steps a frame and the game asks for present interval 2. One byte
// forces the mode over the game's pick. A cap of 30 writes the 30 fps mode there, any other cap 0 (the game's own pick): nrs_tick. At a cap of 60 the host holds present interval 1
// except while the game is in a 30 fps mode of its own pick (its cinematics: 1/30 s a frame), where it is 2: at 1 they ran almost twice as fast (dm_fps_lock_scene). The byte is never in online play (an NRS_ONLINE_U8 row
// must name the byte that says so), and only when the words of the step count that reads the byte are the ones expected (nrs_find)
// 3DECKER-NX: NRS_SKIP_U32: the same studio's Unreal Engine 3 (Mortal Kombat 11, dm/games/0100F2200C984000/README.md, Frame rate). Every step is 1/60 s; while a word of reasons is
// not 0 the game draws every second step only and keeps each drawn frame 1/30 s on screen by itself (its menus, Fatalities, Fatal Blows). A cap of 30 adds a reason of the host's:
// skip_tick. Never in online play (NRS_STATE_U32, the game's online state), and only when the words of the functions that use both are the ones expected (skip_find)
enum { FPS_F32, VSYNCS_I32, MS_F32, FPS_I32, TICKS_U32, SECS_F32, MODE_U32, FPS_F64, MIN_VSYNCS_I32, STEPS_I32, EXTRA_VSYNCS_U8, INTERVAL_I32, INTERVAL_MODE_U32, NRS_MODE_U8, NRS_ONLINE_U8, NRS_SKIP_U32, NRS_STATE_U32 };
#define MS_MARGIN 0.5f
#define WEB_PAGE_FPS 30   // PEANUTS: the most presents a second while a game's offline web page shows over it (fps_limit_wait)
static float ms_want(int fps) { return 1000.0f / (float)fps - (fps == 60 ? MS_MARGIN : 0); }
// deref: after [main + ptr_off], nderef more pointers, each at the object reached so far + deref[i] (an object behind a global, then members)
typedef struct { const char *build, *what; uint64_t ptr_off; uint32_t field; uint8_t kind, copies; uint32_t scale; uint8_t nderef; uint16_t deref[3]; } lock_t;
static int nrs_kind(int kind) { return kind == NRS_MODE_U8 || kind == NRS_ONLINE_U8 || kind == NRS_SKIP_U32 || kind == NRS_STATE_U32; }   // 3DECKER-NX: nrs_tick and skip_tick write them, no other path does
static int vsync_kind(int kind) { return kind == VSYNCS_I32 || kind == MIN_VSYNCS_I32 || kind == STEPS_I32 || kind == EXTRA_VSYNCS_U8 || kind == INTERVAL_I32 || kind == INTERVAL_MODE_U32 || nrs_kind(kind); }   // PEANUTS: EXTRA_VSYNCS_U8 (see enum above)
static int follows_game(int kind) { return kind == MIN_VSYNCS_I32 || kind == STEPS_I32 || kind == EXTRA_VSYNCS_U8 || nrs_kind(kind); }   // the game still sets its present interval itself (dm_fps_lock_engine leaves these out) — PEANUTS: EXTRA_VSYNCS_U8
// PEANUTS: TICKS_U32 too: the frame time it writes is any rate's, but the game presents in whole vsyncs (Pokemon Sword at a 45 or 40 cap: 33.4 ms frames, the same
// as at 30; AYN Thor, 2026-11-24), so 45 and 40 were applied and shown as caps the game did not run at
static int rate_ok(int kind, int target) { return nrs_kind(kind) ? target == 30 || target == 60 : !(vsync_kind(kind) || kind == TICKS_U32) || 60 % target == 0; }
// The rows themselves are the profile's (game.tsv fps_lock rows, one set per main build; the launcher passes them as DM_FPS_LOCK_ROWS, parsed by fpslocker_rows.h
// fpl_parse): each names its kind, its place (a field at main + offset, or behind a global pointer and up to three members), its copies, its scale (a ticks row's
// ticks a second) and its name in the log. What a row's addresses are and how they were found is in its game's README.md
#define NLOCKS FPL_MAX_ROWS
// Fixed steps per frame, the profile's fps_steps rows (dm/games/game.py; one per main build): a framework at [main + global] then [that + each member], whose frame function picks
// a step count into a field from a mode field before its update, runs the update that many fixed steps, and sets the window's present interval to the count. Mario Kart World 1.8.0
// (dm/games/0400C3F00006E000/README.md, Frame rate cap): procFrame main+0x69cbb0, mode +0x210 (0 = 1 step, or 2 after its own work overran; 1 = 1; 2 = 2, the game's 30 fps form for
// three or four players; any other value leaves the count as it is), count +0x214. A cap of 30 writes mode 2, the game's own 30 fps; 20 writes the count 3 and a mode outside
// 0..2 (STEPS_HOLD), which keeps it; 60 and 0 leave the game's own mode (it runs 2 steps on a frame that overran: full speed at 60 or below). Each step stays 1/60 s, so the race,
// ghosts, time trials and online races step as at 60. DM_FPS_STEPS_ROWS: the unit tests' own rows
typedef struct { const char *build; uint64_t ptr_off; uint32_t mode, count; uint8_t nderef; uint16_t deref[3]; } steps_row_t;
#if defined(DM_RUNTIME_PROFILE) && !defined(DM_FPS_STEPS_ROWS)   // PEANUTS: the generic host reads the profile's own table instead of a static const initialized from the macro
// NSTEPS also sizes other file-scope static arrays below (NROWS, steps[], g_st[], nlog/over/orig/have_orig[]), which need a compile-time bound: use the
// profile's fixed row capacity, not the runtime row count. Every slot past the real count has an empty build string (profile_rt.h/gen_runtime_profile.py
// zero-pad unused rows), and every k_steps[] reader below already checks build[0] first, so the extra always-empty slots are inert, not a behavior change.
#define NSTEPS DM_PROFILE_FPS_STEPS_CAP
static steps_row_t k_steps_buf[DM_PROFILE_FPS_STEPS_CAP]; static pthread_once_t k_steps_once = PTHREAD_ONCE_INIT;
static void k_steps_fill(void) {   // dm_pf_fps_steps_t has the same field names as steps_row_t; only nderef/deref's widths differ, so copy element-wise once
    for (int i = 0; i < NSTEPS; i++) { dm_pf_fps_steps_t *s = &g_profile.fps_steps[i];
        k_steps_buf[i] = (steps_row_t){ s->build, s->ptr_off, s->mode, s->count, (uint8_t)s->nderef, {(uint16_t)s->deref[0], (uint16_t)s->deref[1], (uint16_t)s->deref[2]} }; }
}
static const steps_row_t *k_steps_get(void) { pthread_once(&k_steps_once, k_steps_fill); return k_steps_buf; }   // Found in review: was an unguarded flag (a benign race in practice)
#define k_steps k_steps_get()
#else
#ifndef DM_FPS_STEPS_ROWS
#define DM_FPS_STEPS_ROWS DM_GAME_FPS_STEPS
#define DM_FPS_NSTEPS_ROWS DM_GAME_NFPS_STEPS
#endif
static const steps_row_t k_steps[] = DM_FPS_STEPS_ROWS;   // PEANUTS: the per-title build (the generic host reads the profile, above)
#define NSTEPS DM_FPS_NSTEPS_ROWS
#endif
#define STEPS_MAX 3    // 20 fps: the most steps a frame offered (each 1/60 s)
#define STEPS_HOLD 3   // a mode outside the game's 0..2: its pick then leaves the count the host wrote
static int rd(uint64_t a, void *out, size_t n) { return a >= 0x1000 && !plat_mem_read(a, out, n); }
// PEANUTS: preferred, reviewed Warehouse rows are build-gated and use the host presentation limiter's live target.
#include "fpslocker_rows.h"
#include "fpw_owed.h"   // 3DECKER-NX: the steps a frame owes (fpw_owed_next)
#include "load_lift.h"
#include "fps_pace.h"   // PEANUTS: fps_pace_next, a deadline held within one period (GitHub issue #887)
static void fpslocker_store(uint64_t a, uint32_t value) {
    uint32_t *p = (uint32_t *)(uintptr_t)a;
    dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, value, __ATOMIC_RELAXED);
}
static void fpslocker_store8(uint64_t a, uint8_t value) {   // PEANUTS: zero_u8 rows (fpw_apply_bytes)
    uint8_t *p = (uint8_t *)(uintptr_t)a;
    dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, value, __ATOMIC_RELAXED);
}
static void fpslocker_store16(uint64_t a, uint16_t value) {
    uint16_t *p = (uint16_t *)(uintptr_t)a;
    dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, value, __ATOMIC_RELAXED);
}
static void fpslocker_store64(uint64_t a, uint64_t value) {
    uint64_t *p = (uint64_t *)(uintptr_t)a;
    dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, value, __ATOMIC_RELEASE);
}
static int limit_raw(void);
int dm_load_free(void);
__attribute__((weak)) int dm_fpslocker_plan_active(void) { return 0; }
static struct fpw_rows g_fpw; static uint8_t *g_fpw_main,*g_fpw_aux; static uint64_t g_fpw_last;
static int g_fpw_pair; static struct fpw_step_filter g_fpw_filter;
// PEANUTS: the game time the plan's time_step_pair_f32 row gave the game since the last take (the game's present adds, peanuts_tick on the present thread takes)
static _Atomic uint64_t g_fpw_pair_ns; static _Atomic int g_fpw_pair_on;
int dm_fps_plan_step_take(uint64_t *ns) { *ns=atomic_exchange(&g_fpw_pair_ns,0); return atomic_load(&g_fpw_pair_on); }
static int fpslocker_effective(int fps) { return g_fpw_main ? fpw_effective_cap(&g_fpw,(uint64_t)(uintptr_t)g_fpw_main,(uint64_t)(uintptr_t)g_fpw_aux,fps,rd) : fps; }
// 3DECKER-NX: the coming frame's 1/60 s steps, for a game whose profile has an owed-steps row (fpslocker_rows.h vsync_owed_u32, rate_owed_f32; JUMP FORCE, DRAGON BALL: Sparking!
// ZERO): the cap's own, and more when the phone does not hold the cap. The cap's own alone in online play (both sides must step alike), with local wireless to another
// device on, while a movie plays and on a loading screen without a limit; a pause, a load and a new cap start again from no debt (fpw_owed.h)
int pn_online_session(void) __attribute__((weak));   // dm/peanuts/net/pn_friends.c: the game declared its online play open
struct coop_node; struct coop_node *dm_coop_node_made(void) __attribute__((weak));
static int owed_off(void) {
    return (&pn_online_session && pn_online_session()) || (&dm_coop_node_made && dm_coop_node_made()) || dm_movie_playing() || dm_load_free();
}
static int fpslocker_owed(int fps,double elapsed) {
    const struct fpw_row *r=fpw_owed_row(&g_fpw);
    static struct fpw_owed s; static double steps,ticks; static int nlog,nsum;
    if (!r || !fpw_rate_ok(&g_fpw,fps)) { s.fps=0; return 0; }
    int was=s.fps==fps?s.n:0,waits=r->kind==25,off=owed_off();
    if (was && !off && elapsed>0 && elapsed<=FPW_OWED_GAP) { steps+=was; ticks+=elapsed*60; }
    int n=fpw_owed_next(&s,fps,(int)r->most,waits,off,elapsed);
    if (n!=was && was && n>60/fps && nlog<8) { nlog++; LOG("main: the phone does not hold %d fps: %d steps of 1/60 s in a frame, so the game keeps its speed",fps,n); }
    if (ticks>=3600) {   // a minute of play: the speed the steps came to
        if (nsum<60) { nsum++; LOG("main: game speed %.1f %% over a minute (%.0f steps of 1/60 s; frame rate cap %d)",steps*100/ticks,steps,fps); }
        steps=ticks=0;
    }
    return n;
}
static int fpslocker_tick(void) {
    static int state,logged;
    if (!state) {
        state=-1;const char *e=getenv("DM_FPSLOCKER");
        if (!e || !*e) return dm_fpslocker_plan_active();
        for (int i=0;i<g_nmod;i++) if (!strcmp(g_mod[i].name,"main")) {
            int n=fpw_parse(e,g_mod[i].build_id,&g_fpw);
            if (n>0) {
                for (unsigned r=0;r<g_fpw.n;r++) if (g_fpw.row[r].kind==13) g_fpw_pair=1;
                g_fpw_main=g_mod[i].base;
                g_fpw_aux=g_mod[i].fpslocker_data_off?g_mod[i].base+g_mod[i].fpslocker_data_off:NULL;
                state=1;LOG("main: reviewed FPS memory rows: %d reviewed memory rows for build %s",n,g_mod[i].build_id);
            } else LOG("[RED] reviewed FPS memory rows: %s; no memory writes applied",n<0?"invalid reviewed rows":"main build does not match");
        }
    }
    if (state<0) return dm_fpslocker_plan_active();
    int fps=limit_raw();uint64_t now=now_ns();double elapsed=g_fpw_last?(double)(now-g_fpw_last)/1e9:0;g_fpw_last=now;
    double pair_elapsed=elapsed;
    if (g_fpw_pair) {
        if (fpw_step_filter_push(&g_fpw_filter,elapsed,&pair_elapsed))
            fpw_step_whole(&g_fpw_filter,fps,&pair_elapsed);
        else
            pair_elapsed=0;
        static uint64_t held; double s=fpw_pair_seconds(&g_fpw,fps,pair_elapsed);   // PEANUTS: after a pause the game steps by the pair it still has
        if (s>0) held=(uint64_t)(s*1e9+.5);
        int on=held && fpw_rate_ok(&g_fpw,fps);
        if (on) atomic_fetch_add(&g_fpw_pair_ns,held);
        atomic_store(&g_fpw_pair_on,on);
    }
    unsigned wrote_bytes=fpw_apply_bytes(&g_fpw,(uint64_t)(uintptr_t)g_fpw_main,(uint64_t)(uintptr_t)g_fpw_aux,fps,rd,fpslocker_store8);   // PEANUTS: zero_u8 rows
    if (fpw_apply_owed(&g_fpw,(uint64_t)(uintptr_t)g_fpw_main,(uint64_t)(uintptr_t)g_fpw_aux,fps,fpslocker_owed(fps,elapsed),rd,fpslocker_store)) wrote_bytes=1;   // 3DECKER-NX
    if (fpw_apply_loads(&g_fpw,(uint64_t)(uintptr_t)g_fpw_main,(uint64_t)(uintptr_t)g_fpw_aux,dm_load_free(),rd,fpslocker_store)) wrote_bytes=1;
    if ((fpw_apply_context_storage(&g_fpw,(uint64_t)(uintptr_t)g_fpw_main,(uint64_t)(uintptr_t)g_fpw_aux,fps,elapsed,pair_elapsed,rd,fpslocker_store,fpslocker_store16,fpslocker_store64) || wrote_bytes) && !logged) {
        logged=1;LOG("main: reviewed FPS memory writes applied at %d fps; presentation limiter controls the live cap",fps);
    }
    return 1;
}

// A game's native dynamic resolution, kept to a verified floor (the profile's drs_floor row, DM_DRS_FLOOR_ROWS; fpslocker_rows.h dfl_parse): its controller's scale
// range is two floats at main + place, the minimum then the maximum. DM_DYNAMIC_RESOLUTION=1 (the launcher's Dynamic resolution, offered for a pack whose rewrite
// carries the DYNAMIC_RESOLUTION capability) with every check holding (the words of the rewritten controller) keeps the minimum at the row's floor and the native
// current-scale and UV controller intact; otherwise both bounds stay at 1.0, full resolution. Written whenever they differ. Independent of the frame rate cap.
// NieR:Automata 1.0.3 has the rows (its README.md, "Frame interval and dynamic resolution")
static void dynamic_resolution_tick(void) {
    static int state = -1, dynamic;
    static uint8_t *base;
    static struct dfl_row row;
    if (state < 0) {
        state = 0;
        for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main")) {
            int n = dfl_parse(getenv("DM_DRS_FLOOR_ROWS"), g_mod[i].build_id, &row);
            if (n < 0) LOG("[RED] main: DM_DRS_FLOOR_ROWS: a malformed dynamic-resolution floor row (drs_floor); none applied");
            if (n > 0) base = g_mod[i].base;
        }
        if (!base) return;
        const char *e=getenv("DM_DYNAMIC_RESOLUTION");
        if (e && strcmp(e,"0") && strcmp(e,"1")) LOG("[RED] DM_DYNAMIC_RESOLUTION=%s: must be 0 or 1; keeping full resolution",e);
        dynamic=e && !strcmp(e,"1");
        if (dynamic) {
            for (unsigned k = 0; k < row.nchecks && dynamic; k++) {
                uint64_t have = 0;
                if (!rd((uint64_t)(base + row.check[k].off), &have, row.check[k].width) || have != row.check[k].want) dynamic = 0;
            }
            if (!dynamic) LOG("[RED] dynamic resolution needs a verified native scale/UV rewrite; keeping full resolution");
        }
        state=1;
        float fl; memcpy(&fl, &row.floor_bits, sizeof fl);
        if (dynamic) LOG("main: %s on; native controller, %d-100%% scale (DM_DYNAMIC_RESOLUTION)", row.what, (int)(fl * 100.0f + 0.5f));
        else LOG("main: %s off; full resolution (DM_DYNAMIC_RESOLUTION)", row.what);
    }
    if (!state) return;
    uint32_t cur[2];
    uint64_t a = (uint64_t)(base + row.place);
    if (!rd(a, cur, sizeof cur)) return;
    uint32_t minimum = dynamic ? row.floor_bits : 0x3f800000u;
    if (cur[0] != minimum) {
        uint32_t *p = (uint32_t *)(uintptr_t)a;
        dm_guest_write_prepare(p, 4);
        __atomic_store_n(p, minimum, __ATOMIC_RELAXED);
    }
    if (!dynamic && cur[1] != 0x3f800000u) {
        uint32_t *p = (uint32_t *)(uintptr_t)(a + 4);
        dm_guest_write_prepare(p, 4);
        __atomic_store_n(p, 0x3f800000u, __ATOMIC_RELAXED);
    }
}

// Frostbite's simulation rate, found by name (no fixed addresses, so it holds across a game's updates). Frostbite reflects its settings classes: a class record (its name, then at
// +0x40 its field list) and per field a record of 0x20 bytes (name, hash, offset at +0x10, type). SimulationTimeSettings' ForceSimRate (int32) and MaxSimFps (float) cap the
// simulation's ticks a second: 30 in EA SPORTS FC 27, whose frames then cannot go faster than 30 whatever paces them. A static constructor registers the class: it stores the record's
// address into its type info (adrp / add of the record, then str into the type info just made by adrp / add), and the code that reads the settings asks the settings registry for the
// instance with that type info in x1 and a cache word in x2 (adrp / add each, then bl), which keeps the instance's address. The instance holds its type info at +8, which checks the cache.
// Both fields are written each frame they differ (the game may load its settings again), like the frame limits above
static struct { int n; uint8_t *base; uint64_t ti, cache[8]; int ncache; uint32_t off_rate, off_max, vtable; int again; uint64_t registry, reg_ptr; } fb;   // 3DECKER-NX: vtable: k_fb_got; again: fb_again; registry, reg_ptr: fb_find_inline_registry, fb_find_reg
static int fb_name_at(uint8_t *base, uint64_t size, uint64_t p, const char *want) {   // p, a relocated pointer, points into the module at the string want
    uint64_t b = (uint64_t)(uintptr_t)base; size_t n = strlen(want);
    return p >= b && p - b + n + 1 <= size && !memcmp((const void *)(uintptr_t)p, want, n + 1);
}
static int64_t fb_pair(const uint32_t *t, uint64_t i, int reg) {   // the target of adrp / add into reg at words i, i + 1, or -1 (module offsets: the text sits at offset 0)
    uint32_t w = t[i], x = t[i + 1];
    if ((w & 0x9F000000u) != 0x90000000u || (int)(w & 31) != reg || (x & 0xFFC00000u) != 0x91000000u || (x & 31) != (uint32_t)reg || ((x >> 5) & 31) != (uint32_t)reg) return -1;
    int64_t imm = (int64_t)(((w >> 29) & 3) | (((w >> 5) & 0x7FFFF) << 2)); if (imm & (1 << 20)) imm -= 1 << 21;
    return (int64_t)((i * 4) & ~0xfffull) + imm * 4096 + ((x >> 10) & 0xfff);
}
// 3DECKER-NX: mains fb_find cannot read: they reach the type info and the cache word through the global offset table, call the lookup without x2, and keep field records of 0x18 bytes.
// So the places are given by build. EA SPORTS FC 24 1.53 (the constructor main+0xd64434 sets 30.0f at +0x34 and 30 at +0x38). The instance is checked by its vtable before each write.
// Places and check after ibuhs/FC24iOS, patch 0004 (MIT); not run here
static const struct { const char *build; uint32_t ti, cache, off_rate, off_max, vtable; } k_fb_got[] = {
    { "a8d4fee18023f15cc937d3a117657910", 0xa8b5d48, 0xa5ab200, 0x38, 0x34, 0x9d9db38 },
};
// 3DECKER-NX: the frame regulator, and the lookups of EA SPORTS FC 25 (inlined) and FC 26 on Switch 2 (through a relocated slot) after nxnative (seedds; 65b1523b76, e47ab90020, 9a4d682b23; MIT, the notice is in NOTICE)
static int64_t fb_adrp_page(uint32_t w, uint64_t pc) {
    int64_t imm = (int64_t)(((w >> 29) & 3) | (((w >> 5) & 0x7FFFF) << 2)); if (imm & (1 << 20)) imm -= 1 << 21;
    return (int64_t)(pc & ~0xfffull) + imm * 4096;
}
static int fb_data_slot(const module_t *m, int64_t off, uint64_t size) {
    return m->data_off && off > 0 && !(off & 7) && (uint64_t)off >= m->data_off && (uint64_t)off + 8 <= size;
}
// The offset of GameRenderSettings.Enable, which the code that sets the regulator tests first; 0: no such class
static uint32_t fb_enable_off(uint8_t *base, uint64_t ro_off, uint64_t end, uint64_t size) {
    static const char cls[] = "GameRenderSettings"; uint64_t b = (uint64_t)(uintptr_t)base;
    const uint8_t *s = memmem(base + ro_off, (size_t)(end - ro_off), "\0GameRenderSettings\0", sizeof cls + 1); if (!s) return 0;
    for (uint64_t o = (ro_off + 7) & ~7ull; o + 0x48 <= end; o += 8) {
        if (*(uint64_t *)(base + o) != (uint64_t)(uintptr_t)(s + 1)) continue;
        uint64_t fl = *(uint64_t *)(base + o + 0x40); if (fl < b || fl - b + 0x20 > size) continue;
        for (uint64_t f = fl - b; f + 0x20 <= size; f += 0x20) {
            uint64_t fn = *(uint64_t *)(base + f); if (fn < b || fn - b >= size) break;
            if (fb_name_at(base, size, fn, "Enable")) return *(uint32_t *)(base + f + 0x10);
        }
    }
    return 0;
}
static void fb_find_reg(const uint32_t *t, uint64_t nw, uint64_t mod_size, uint32_t en_off) {
    if (!en_off || en_off >= 0x1000) return;
    uint64_t found_ptr = 0, found_site = 0; int nfound = 0;
    for (uint64_t i = 0; i < nw; i++) {
        uint32_t w = t[i];
        if ((w & 0xFFFFFFE0u) != 0x6F01F7C0u) continue;   // fmov vD.2d, #30.0
        uint32_t vd = w & 31, st_want = 0x3C808000u | vd;   // stur qD, [xR, #8]
        int has_en = 0;
        for (uint64_t k = i >= 12 ? i - 12 : 0; k < i; k++)
            if ((t[k] & 0xFFC00000u) == 0x39400000u && ((t[k] >> 10) & 0xFFFu) == en_off) { has_en = 1; break; }   // ldrb wW, [xS, #en_off]
        if (!has_en) continue;
        for (uint64_t j = i + 1; j < nw && j <= i + 8; j++) {
            if ((t[j] & 0xFFFFFC1Fu) != st_want) continue;
            uint32_t xr = (t[j] >> 5) & 31; if (xr == 31) continue;
            int64_t ptr = -1;
            for (uint64_t k = j; k-- > (j >= 10 ? j - 10 : 0) && ptr < 0; ) {
                if ((t[k] & 0xFFC0001Fu) != (0xF9400000u | xr)) continue;   // ldr xR, [xB, #lo]
                uint32_t xb = (t[k] >> 5) & 31, lo = ((t[k] >> 10) & 0xFFFu) * 8;
                for (uint64_t p = k; p-- > (k >= 10 ? k - 10 : 0); ) {
                    if ((t[p] & 0x9F00001Fu) != (0x90000000u | xb)) continue;   // adrp xB, page
                    ptr = fb_adrp_page(t[p], p * 4) + (int64_t)lo;
                    break;
                }
                break;
            }
            if (ptr <= 0 || (uint64_t)ptr + 8 > mod_size) continue;
            if (!nfound) { found_ptr = (uint64_t)ptr; found_site = i * 4; nfound = 1; }
            else if ((uint64_t)ptr != found_ptr) nfound++;
            break;
        }
    }
    if (nfound == 1) {
        fb.reg_ptr = found_ptr;
        LOG("main: Frostbite frame regulator at [main+%#llx]+0x8 (set at main+%#llx)", (unsigned long long)fb.reg_ptr, (unsigned long long)found_site);
    } else if (nfound > 1) {
        LOG("[RED] main: Frostbite frame regulator: %d globals found; leaving the frame regulator", nfound);
    }
}

// With the registration in a constructor, the lookup loads x1 through a relocated pointer and still passes the cache in x2. Check the initialized type info
// against the reflection record and require the readers to agree on the same type and cache. fb_tick also checks the cached instance before writing.
static void fb_find_indirect_cache(const module_t *m, uint64_t size, uint64_t rec) {
    const uint32_t *t = (const uint32_t *)m->base;
    uint64_t base = (uintptr_t)m->base, ti = 0, cache = 0;
    for (uint64_t i = 5; i + 1 < m->text_end / 4; i++) {
        if ((t[i] & 0xffc003ffu) != 0xf9400021u || (t[i + 1] & 0xfc000000u) != 0x94000000u) continue;   // ldr x1, [x1, #lo]; bl
        uint64_t k = i;
        if ((t[k - 1] & 0xfffffc1fu) == 0xf9400000u) k--;   // optional ldr x0, [xR]
        int64_t c = fb_pair(t, k - 2, 2);
        if (!fb_data_slot(m, c, size) || (t[k - 4] & 0x9f00001fu) != 0x90000001u ||
            (t[k - 3] & 0xffc00000u) != 0xf9400000u || (t[k - 3] & 31) == 1) continue;   // adrp x1; ldr xR; adrp/add x2
        int64_t slot = fb_adrp_page(t[k - 4], (k - 4) * 4) + ((t[i] >> 10) & 0xfff) * 8;
        if (!fb_data_slot(m, slot, size)) continue;
        uint64_t key = *(const uint64_t *)(m->base + slot) - base;
        if (key >= size || !fb_data_slot(m, key, size) || *(const uint64_t *)(m->base + key) != base + rec) continue;
        if (ti && (ti != key || cache != (uint64_t)c)) return;
        ti = key;
        cache = (uint64_t)c;
    }
    if (ti) { fb.ti = ti; fb.cache[0] = cache; fb.ncache = 1; }
}

// Older Frostbite builds initialize the reflection record in place and inline the registry lookup. Match the type-info value used as the hash key, then walk
// back through the lock call to the registry load. The initialized type info's first word must point to the reflected SimulationTimeSettings record.
static void fb_find_inline_registry(const module_t *m, uint64_t size, uint64_t rec) {
    const uint32_t *t = (const uint32_t *)m->base;
    uint64_t nw = m->text_end / 4, registry = 0, type_info = 0;
    for (uint64_t i = 7; i + 6 < nw; i++) {
        uint32_t div = t[i + 3], count_load = t[i + 2], table_load = t[i + 4];
        if ((div & 0xffe0fc00u) != 0x9ac00800u || (count_load & 0xfffffc00u) != 0xb9410000u) continue;
        uint32_t type = (div >> 5) & 31, count = count_load & 31, index = div & 31;
        uint32_t obj = (count_load >> 5) & 31, table = table_load & 31;
        if (((div >> 16) & 31) != count || (table_load & 0xffffffe0u) != (0xf9407c00u | obj << 5) ||
            t[i + 5] != (0x9b008000u | count << 16 | type << 10 | index << 5 | index) ||
            t[i + 6] != (0xf8607800u | index << 16 | table << 5 | index)) continue;
        int64_t ti = fb_pair(t, i, type);
        if (!fb_data_slot(m, ti, size) || *(const uint64_t *)(m->base + ti) != (uint64_t)(uintptr_t)(m->base + rec)) continue;

        uint32_t load = t[i - 4], lock = t[i - 3] & 31;
        if ((load & 0xfffffc1fu) != (0xf9400000u | obj) || t[i - 3] != (0x91020000u | obj << 5 | lock) ||
            t[i - 2] != (0xaa0003e0u | lock << 16) || (t[i - 1] & 0xfc000000u) != 0x94000000u) continue;
        uint32_t slot_reg = (load >> 5) & 31;
        int64_t slot = fb_pair(t, i - 6, slot_reg);
        if (slot < 0 && (t[i - 5] & 0xffc00000u) == 0xb9400000u && (t[i - 5] & 31) != slot_reg)
            slot = fb_pair(t, i - 7, slot_reg);
        if (!fb_data_slot(m, slot, size)) continue;
        if (registry && (registry != (uint64_t)slot || type_info != (uint64_t)ti)) return;
        registry = (uint64_t)slot;
        type_info = (uint64_t)ti;
    }
    if (!registry) return;
    fb.registry = registry;
    fb.ti = type_info;
}

// The older regulator setter loads its object from a materialized global, computes a scalar step, stores the two rate doubles, then stores that step to the same object.
static void fb_find_inline_reg(const module_t *m, uint64_t size) {
    const uint32_t *t = (const uint32_t *)m->base;
    uint64_t nw = m->text_end / 4, found = 0, site = 0;
    for (uint64_t i = 5; i + 3 < nw; i++) {
        uint32_t mov = t[i], store = t[i + 1], div = t[i - 1], reg = (store >> 5) & 31;
        if ((mov & 0xffffffe0u) != 0x6f01f7c0u || store != (0x3c808000u | reg << 5 | (mov & 31)) ||
            (div & 0xffe0fc00u) != 0x1e201800u || (t[i + 3] & 0xffe0ffffu) != (0xbc206800u | reg << 5 | (div & 31)) ||
            t[i - 3] != (0xf9400000u | reg << 5 | reg)) continue;
        int64_t slot = fb_pair(t, i - 5, reg);
        if (!fb_data_slot(m, slot, size)) continue;
        if (found && found != (uint64_t)slot) return;
        found = (uint64_t)slot;
        site = i * 4;
    }
    if (found) {
        fb.reg_ptr = found;
        LOG("main: Frostbite frame regulator at [main+%#llx]+0x8 (set at main+%#llx)", (unsigned long long)found, (unsigned long long)site);
    }
}
static void fb_find(void) {
    module_t *m = NULL; for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main")) m = &g_mod[i];
    if (!m || !m->text_end || !m->ro_off || m->ro_off >= m->size) return;
    static const char cls[] = "SimulationTimeSettings";
    for (unsigned k = 0; k < sizeof k_fb_got / sizeof *k_fb_got; k++) {
        if (strcmp(m->build_id, k_fb_got[k].build) || k_fb_got[k].cache + 8ull > m->size) continue;
        fb.base = m->base; fb.ti = k_fb_got[k].ti; fb.cache[0] = k_fb_got[k].cache; fb.ncache = 1;
        fb.off_rate = k_fb_got[k].off_rate; fb.off_max = k_fb_got[k].off_max; fb.vtable = k_fb_got[k].vtable; fb.n = 1;
        LOG("main: Frostbite %s of this build: ForceSimRate +%#x, MaxSimFps +%#x, instance cache main+%#llx", cls, fb.off_rate, fb.off_max, (unsigned long long)fb.cache[0]);
        return;
    }
    uint8_t *base = m->base, *ro = base + m->ro_off; uint64_t size = m->back_off ? m->back_off : m->size, b = (uint64_t)(uintptr_t)base;
    // The name is in the file's read-only data. With the patch area before the image (patch_off < 0) the .bss follows the file's part and can be gigabytes, every page of it read for the
    // first time here: Project DIVA MEGA39's has 2.97 GiB, and its first frame came 5.7 s late on a Mac (nxnative cd73c64c80)
    uint64_t end = m->file_image_len > m->ro_off && m->file_image_len < size ? m->file_image_len : size;
    const uint8_t *s = memmem(ro, (size_t)(end - m->ro_off), "\0SimulationTimeSettings\0", sizeof cls + 1); if (!s) return;   // not Frostbite
    uint64_t name = (uint64_t)(uintptr_t)(s + 1), rec = 0;
    for (uint64_t o = (m->ro_off + 7) & ~7ull; o + 0x48 <= size && !rec; o += 8) {
        if (*(uint64_t *)(base + o) != name) continue;
        uint64_t fl = *(uint64_t *)(base + o + 0x40); if (fl < b || fl - b + 0x20 > size) continue;
        for (uint64_t f = fl - b; f + 0x20 <= size; f += 0x20) {   // the field list ends where a name stops being one
            uint64_t fn = *(uint64_t *)(base + f); if (fn < b || fn - b >= size) break;
            uint32_t off = *(uint32_t *)(base + f + 0x10);
            if (fb_name_at(base, size, fn, "ForceSimRate")) fb.off_rate = off;
            else if (fb_name_at(base, size, fn, "MaxSimFps")) fb.off_max = off;
        }
        if (fb.off_rate && fb.off_max) rec = o;
    }
    if (!rec) { LOG("[RED] main: Frostbite's %s found, but not its ForceSimRate and MaxSimFps fields; leaving the simulation rate", cls); return; }
    const uint32_t *t = (const uint32_t *)base; uint64_t nw = m->text_end / 4;
    for (uint64_t i = 0; i + 3 < nw && !fb.ti; i++) {   // the registration: adrp / add xR = record, str xR, [xT] with xT = the type info from an adrp / add just before
        int r = (int)(t[i] & 31); if (fb_pair(t, i, r) != (int64_t)rec) continue;
        uint32_t st = t[i + 2]; if ((st & 0xFFFFFC00u) != 0xF9000000u || (int)(st & 31) != r) continue;   // str xR, [xT] (no offset)
        int xt = (int)((st >> 5) & 31);
        for (uint64_t k = i >= 6 ? i - 6 : 0; k < i; k++) { int64_t ti = fb_pair(t, k, xt); if (ti > 0) fb.ti = (uint64_t)ti; }
    }
    for (uint64_t i = 8; fb.ti && i + 12 < nw && fb.ncache < 8; i++) {   // the readers: adrp / add x1 = type info, adrp / add x2 = cache word, near each other before a bl
        if (fb_pair(t, i, 1) != (int64_t)fb.ti) continue;
        for (uint64_t k = i - 8; k < i + 10; k++) {
            int64_t c = fb_pair(t, k, 2); if (c <= 0 || (uint64_t)c + 8 > m->size) continue;
            int known = 0; for (int j = 0; j < fb.ncache; j++) known |= fb.cache[j] == (uint64_t)c;
            if (!known) fb.cache[fb.ncache++] = (uint64_t)c;
            break;
        }
    }
    if (!fb.ncache) fb_find_indirect_cache(m, size, rec);
    if (!fb.ncache) {
        fb_find_inline_registry(m, size, rec);
        if (fb.registry) fb_find_inline_reg(m, size);
        if (!fb.registry) {
            if (fb.again++) LOG("[RED] main: Frostbite's %s: no settings lookup found; leaving the simulation rate", cls);
            else LOG("main: Frostbite's %s: no settings lookup found yet; looked for again at the first present", cls);
            return;
        }
        if (!fb.reg_ptr) { LOG("[RED] main: Frostbite's inlined settings lookup has no unique frame regulator; leaving the simulation rate"); return; }
    }
    fb.base = base; fb.n = 1;
    LOG("main: Frostbite %s at main+%#llx (ForceSimRate +%#x, MaxSimFps +%#x), type info main+%#llx, %d instance caches", cls, (unsigned long long)rec, fb.off_rate, fb.off_max,
        (unsigned long long)fb.ti, fb.ncache);
    if (fb.registry) LOG("main: Frostbite inlined settings registry at [main+%#llx]", (unsigned long long)fb.registry);
    else fb_find_reg(t, nw, m->size, fb_enable_off(base, m->ro_off, end, size));
}
static uint64_t fb_lookup_inline(uint64_t ti) {
    uint64_t object = 0, buckets = 0, node = 0, end = 0;
    uint32_t count = 0;
    if (!rd((uint64_t)(uintptr_t)(fb.base + fb.registry), &object, 8) || !object ||
        !rd(object + 0xf8, &buckets, 8) || !buckets || !rd(object + 0x100, &count, 4) || !count || count > (1u << 20) ||
        !rd(buckets + count * 8ull, &end, 8) || !rd(buckets + (ti % count) * 8, &node, 8)) return 0;
    for (unsigned visited = 0; node && node != end && visited < 64; visited++) {
        uint64_t entry[3];   // type-info key, instance, next node
        if (!rd(node, entry, sizeof entry)) break;
        if (entry[0] == ti) return entry[1];
        node = entry[2];
    }
    return 0;
}
static void fb_tick(int target, const char *src) {
    static int nlog; uint64_t ti = (uint64_t)(uintptr_t)(fb.base + (fb.vtable ? fb.vtable : fb.ti)), at = fb.vtable ? 0 : 8;   // 3DECKER-NX: the word that proves the instance
    for (int j = 0; j < (fb.registry ? 1 : fb.ncache); j++) {
        uint64_t inst = 0, tinfo = 0; int32_t rate; float max;
        if (fb.registry) inst = fb_lookup_inline(ti);
        else if (!rd((uint64_t)(uintptr_t)(fb.base + fb.cache[j]), &inst, sizeof inst)) continue;
        if (!inst || !rd(inst + at, &tinfo, sizeof tinfo) || tinfo != ti) continue;   // not made yet, or another word
        if (!rd(inst + fb.off_rate, &rate, sizeof rate) || !rd(inst + fb.off_max, &max, sizeof max)) continue;
        if (rate != target) { int32_t *p = (int32_t *)(uintptr_t)(inst + fb.off_rate); dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, target, __ATOMIC_RELAXED); }
        if (max != (float)target) { float w = (float)target, *p = (float *)(uintptr_t)(inst + fb.off_max); dm_guest_write_prepare(p, sizeof *p); __atomic_store_n((uint32_t *)p, *(uint32_t *)&w, __ATOMIC_RELAXED); }
        if ((rate != target || max != (float)target) && nlog < 8) { nlog++; LOG("main: Frostbite simulation rate ForceSimRate %d, MaxSimFps %g → %d (%s)", rate, max, target, src); }
        return;
    }
}

// The row of a target frame rate the game steps by, at the place the rewriter found (dm/tools/fps_target.py; main's fixups FPS_TARGET_PTR, FPS_TARGET_FIELD): an int32 frame rate in the
// object a global points to, which the game's readers divide 60.0 by to step it, and which the game sets to 30 or 60 itself. Fire Emblem Fortune's Weave's gxc graphics object holds it
// (+0x1dc; its present asks for interval 60 / target), so at 60 the game asks for interval 1 and steps by 1.0 a frame. 0 rows: not found in this main
static int target_row(const module_t *m, lock_t *out) {
    if (!m->fps_target_ptr) return 0;
    *out = (lock_t){ "", "target frame rate", m->fps_target_ptr, m->fps_target_field, FPS_I32, 1, 0 };
    return 1;
}

// The Unreal rows of this main: the profile's frame-limit variable and the present intervals, at the objects the rewriter found (0 rows: not an Unreal main). *missing: an Unreal main
// (the rewriter found some of its variables) without the profile's frame-limit variable
static int ue_rows(const module_t *m, lock_t *out, int *missing) {
    static char what[3][48]; int n = 0, have = 0;
    for (int k = 0; k < m->n_ue_cvar && n < 3; k++) {
        const char *name = m->ue_cvar[k].name; int fps = !strcmp(name, DM_GAME_UE_FPS_CVAR);
        if (!fps && strcmp(name, "rhi.SyncInterval") && strcmp(name, "nvn.SyncInterval")) continue;
        have |= fps; snprintf(what[n], sizeof what[n], "Unreal %s", name);
        out[n] = (lock_t){ "", what[n], m->ue_cvar[k].off + 0x10, 0, fps ? FPS_F32 : VSYNCS_I32, 2, 0 }; n++;
    }
    *missing = m->n_ue_cvar > 0 && !have;
    return n;
}

// The running main's engine limiters, found once: by the first present (dm_fps_lock_tick) or by the graphics layer's present cap, which may ask first (dm_fps_lock_engine, from the acquire)
#define NROWS (NLOCKS + 5 + NSTEPS)   // 5: Unreal's three, the target rate and Frostbite's regulator
static lock_t ue[3], target_lock, fb_reg_lock, steps[NSTEPS > 0 ? NSTEPS : 1]; static const lock_t *rows[NROWS]; static int nrow, ue_missing; static uint8_t *base;
static pthread_once_t g_found = PTHREAD_ONCE_INIT;
static struct fpl_rows g_fpl; static lock_t prof_lock[FPL_MAX_ROWS];   // the profile's rows (lock_find): their names stay in g_fpl
_Static_assert(FPL_FPS_F32 == FPS_F32 && FPL_VSYNCS_I32 == VSYNCS_I32 && FPL_MS_F32 == MS_F32 && FPL_FPS_I32 == FPS_I32 && FPL_TICKS_U32 == TICKS_U32 && FPL_SECS_F32 == SECS_F32 &&
               FPL_MODE_U32 == MODE_U32 && FPL_FPS_F64 == FPS_F64 && FPL_MIN_VSYNCS_I32 == MIN_VSYNCS_I32 && FPL_STEPS_I32 == STEPS_I32 && FPL_EXTRA_VSYNCS_U8 == EXTRA_VSYNCS_U8 &&
               FPL_INTERVAL_I32 == INTERVAL_I32 && FPL_INTERVAL_MODE_U32 == INTERVAL_MODE_U32 && FPL_NRS_MODE_U8 == NRS_MODE_U8 && FPL_NRS_ONLINE_U8 == NRS_ONLINE_U8,
               "fpslocker_rows.h fpl_parse numbers the kinds as lock_t does");
static void lock_find(void);
// The loader maps main before the other modules and relocates them all after: a scan then (the launcher's panel polls dm_fps_lock_rates over JNI as soon as main's build is known) read
// main's name pointers unrelocated, missed Frostbite's fields and was never retried. Units without the loader (the unit tests) have their modules in place
__attribute__((weak)) int dm_mods_ready = 1;
static void lock_found(void) { if (__atomic_load_n(&dm_mods_ready, __ATOMIC_ACQUIRE)) pthread_once(&g_found, lock_find); }
// 3DECKER-NX: the forced mode's row and the online byte's, both or none
#define NRS_MODE_30 3    // the game's own 30 fps mode (its enum: 0 default, 1 60 fps, 2 30 fps paused, 3 30 fps, 4 unlocked)
#define NRS_PAUSED_30 2  // the same step and interval, asked for by menus
#define NRS_ASKED 0x7ff  // the bits of a mode's request word (the four after the byte, from +4) the game's readers test
static struct { const lock_t *mode, *online; uint8_t in, held, asked; uint32_t part; int nlog, nscene; } g_nrs;   // in: the byte is the host's; held: online play holds it off; asked: the game has asked for a mode; part: nrs_words
static _Atomic int g_nrs_scene;   // a cap of 60 and the game in its own 30 fps mode: read by the present, on another thread
int dm_fps_lock_scene(void) { return atomic_load_explicit(&g_nrs_scene, memory_order_relaxed); }
// The step count's code at main + the row's scale: adrp x8 / ldrb w8 of the byte itself, then the two factors 1.0 and 2.0 and the test for the two 30 fps modes. Two builds of the game,
// two shapes: 1.0.0, and 1.29.0, whose 60 fps mode is a 30 fps one too while a word of its own (g_nrs.part, at the byte + 0x1c) is 1. 0: neither, 1: no such word, else the word's place
static uint32_t nrs_words(const lock_t *L) {
    uint32_t w[37]; if (!rd((uint64_t)(uintptr_t)(base + L->scale), w, sizeof w)) return 0;
    #define PAGE(i) ((int64_t)((L->scale + 4u * (i)) & ~0xfffu) + ((int64_t)(((uint64_t)((w[i] >> 5) & 0x7ffff) << 2 | ((w[i] >> 29) & 3)) << 43) >> 31))   // the page of the adrp at word i: 21 bits of pages, signed
    if ((w[0] & 0x9F00001Fu) != 0x90000008u || PAGE(0) != (int64_t)(L->field & ~0xfffu) || w[1] != (0x39400108u | (L->field & 0xfff) << 10)) return 0;
    if (w[12] == 0x1E2E1001u && w[13] == 0x1E201002u && w[14] == 0x121F1908u && w[15] == 0x7100091Fu && w[16] == 0x1E210C42u) return 1;
    uint32_t part = L->field + 0x1c;
    return (w[28] & 0x9F00001Fu) == 0x90000009u && PAGE(28) == (int64_t)(part & ~0xfffu) && w[29] == 0x1E2E1000u && w[30] == 0x1E201001u && w[31] == (0xB9400129u | (part & 0xfff) / 4 << 10) &&
           w[32] == 0x121F1908u && w[34] == 0x7100053Fu && w[35] == 0x7A421904u && w[36] == 0x1E200C21u && !(part & 3) ? part : 0;
    #undef PAGE
}
static void nrs_find(void) {   // the rows of the profile are in: both kinds and the words, or neither row stays
    int n = 0; const lock_t *mode = NULL, *online = NULL;
    for (int r = 0; r < nrow; r++) { if (rows[r]->kind == NRS_MODE_U8) mode = rows[r]; if (rows[r]->kind == NRS_ONLINE_U8) online = rows[r]; }
    if (!mode && !online) return;
    if (mode && online && (g_nrs.part = nrs_words(mode))) { g_nrs.mode = mode; g_nrs.online = online; return; }
    LOG("[RED] main: %s: %s; the game keeps its own frame rate mode", mode ? mode->what : online->what, !mode || !online ? "its other row is missing (nrs_mode_u8 and nrs_online_u8 go together)" : "the code at its place is not the one expected");
    for (int r = 0; r < nrow; r++) if (!nrs_kind(rows[r]->kind)) rows[n++] = rows[r];
    nrow = n;
}
// 3DECKER-NX: Mortal Kombat 11's word of reasons (NRS_SKIP_U32). The game's own function that sets it is the row's scale: its words, and that the two pointers it loads are the row's
// word and, for the present interval that goes with it, a word of main (g_skip.itv)
#define SKIP_REASON 0x200u   // a reason no code of the game's main gives, and one its own 30 fps picture quality leaves out, as it does a loading screen's (main+0x8617f0)
static struct { const lock_t *skip, *state; uint64_t itv; uint8_t in, used, up, held; int nlog; } g_skip;   // in: the host's reason is in; used: it has been, so that bit is the host's from then on; up: the game has set an interval itself
static uint64_t got_at(uint32_t at) {   // adrp xN / ldr xN, [xN, #imm] at main + at: the pointer it loads, 0 when it is not that pair
    uint32_t w[2]; uint64_t v; if (!rd((uint64_t)(uintptr_t)(base + at), w, sizeof w)) return 0;
    uint32_t n = w[0] & 31; if ((w[0] & 0x9F000000u) != 0x90000000u || (w[1] & 0xFFC003FFu) != (0xF9400000u | n << 5 | n)) return 0;
    int64_t imm = (int64_t)(((uint64_t)((w[0] >> 5) & 0x7ffff) << 2 | ((w[0] >> 29) & 3)) << 43) >> 31;   // 21 bits of pages, signed
    return rd((uint64_t)(uintptr_t)base + (uint64_t)((int64_t)(at & ~0xfffu) + imm) + ((w[1] >> 10) & 0xfff) * 8, &v, sizeof v) ? v : 0;
}
static int words_at(uint32_t at, const uint32_t *want, int n) {
    for (int i = 0; i < n; i++) { uint32_t w; if (!rd((uint64_t)(uintptr_t)(base + at + 4 * (uint32_t)i), &w, sizeof w) || w != want[i]) return 0; }
    return 1;
}
static int skip_words(const lock_t *L, const lock_t *S) {
    static const uint32_t set[] = {0xB9400274, 0x7100001F, 0x0A210288, 0x2A010289, 0x1A890115, 0x7100029F, 0x7A400AA4, 0xB9000275},   // old = *word; new = on ? old | bits : old & ~bits; *word = new
                          one[] = {0x320003E9, 0xB9000109},   // the interval is 1 when no reason is left
                          net[] = {0xB9406908, 0x51000909, 0x32000108, 0x71001D1F, 0x1A9F17E8, 0x7100113F, 0x1A9F27E9, 0x2A080120};   // online: a state from 2 to 7, at +0x68 of its object
    uint64_t m = (uint64_t)(uintptr_t)base, itv = got_at(L->scale + 0xA8);
    if (!words_at(L->scale + 0x1C, set, 8) || !words_at(L->scale + 0xB0, one, 2) || !words_at(S->scale + 8, net, 8)) return 0;
    if (got_at(L->scale + 0x14) != m + L->field || got_at(S->scale) + 0x68 != m + S->field || itv <= m || (itv & 3)) return 0;
    g_skip.itv = itv; return 1;
}
static void skip_find(void) {   // both rows and the words, or neither row stays
    int n = 0; const lock_t *skip = NULL, *state = NULL;
    for (int r = 0; r < nrow; r++) { if (rows[r]->kind == NRS_SKIP_U32) skip = rows[r]; if (rows[r]->kind == NRS_STATE_U32) state = rows[r]; }
    if (!skip && !state) return;
    if (skip && state && skip_words(skip, state)) { g_skip.skip = skip; g_skip.state = state; return; }
    LOG("[RED] main: %s: %s; the game keeps its own frame rate mode", skip ? skip->what : state->what, !skip || !state ? "its other row is missing (nrs_skip_u32 and nrs_state_u32 go together)" : "the code at its place is not the one expected");
    for (int r = 0; r < nrow; r++) if (rows[r]->kind != NRS_SKIP_U32 && rows[r]->kind != NRS_STATE_U32) rows[n++] = rows[r];
    nrow = n;
}
static void fb_reg_row(void) {   // 3DECKER-NX: the regulator found by its code, unless the profile's rows name it for this build
    if (!fb.reg_ptr) return;
    for (int r = 0; r < nrow; r++) if (rows[r]->kind == FPS_F64 && rows[r]->ptr_off == fb.reg_ptr) return;
    fb_reg_lock = (lock_t){ "", "Frostbite frame regulator", fb.reg_ptr, 0x8, FPS_F64, 2, 0 };
    base = fb.base; rows[nrow++] = &fb_reg_lock;
}
static void lock_find(void) {
    for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main")) {
        int nl = fpl_parse(getenv("DM_FPS_LOCK_ROWS"), g_mod[i].build_id, &g_fpl);   // the profile's rows of this build, in the profile's order
        if (nl < 0) LOG("[RED] main: DM_FPS_LOCK_ROWS: a malformed engine frame-limit row (fps_lock); none applied");
        for (int k = 0; k < nl; k++) {
            const struct fpl_row *P = &g_fpl.row[k];
            prof_lock[k] = (lock_t){ g_mod[i].build_id, P->what, P->ptr_off, P->field, P->kind, P->copies, P->scale, P->nderef, {P->deref[0], P->deref[1], P->deref[2]} };
            rows[nrow++] = &prof_lock[k]; base = g_mod[i].base;
        }
        if (nl > 0) LOG("main: %d engine frame-limit row%s of the profile for build %s (fps_lock)", nl, nl == 1 ? "" : "s", g_mod[i].build_id);
        nrs_find(); skip_find();
        if (target_row(&g_mod[i], &target_lock)) { rows[nrow++] = &target_lock; base = g_mod[i].base; }
        int nue = ue_rows(&g_mod[i], ue, &ue_missing);
        for (int k = 0; k < nue; k++) { rows[nrow++] = &ue[k]; base = g_mod[i].base; }
        for (int k = 0; k < NSTEPS; k++) if (k_steps[k].build[0] && !strcmp(g_mod[i].build_id, k_steps[k].build)) {   // a step count: field = the count, scale = the mode field
            const steps_row_t *S = &k_steps[k]; lock_t *L = &steps[k];
            *L = (lock_t){ S->build, "framework step count", S->ptr_off, S->count, STEPS_I32, 1, S->mode, S->nderef, {S->deref[0], S->deref[1], S->deref[2]} };
            rows[nrow++] = L; base = g_mod[i].base;
        }
    }
    fb_find(); fb_reg_row();
}
// 3DECKER-NX: these two forms are recognized by what the class's constructor wrote, and the launcher's panel can ask for the limiters before it has run: a search that found the class but not
// its lookup is done once more at the first present
static void fb_again(void) { if (fb.again == 1 && !fb.n) { fb_find(); fb_reg_row(); } }
// Whether the host writes fps_target into an engine limiter of this main (a row for its build, Unreal's variables or Frostbite's simulation rate, found by name).
// Without one, and without a frame step state page, nothing makes the game follow the cap, so the graphics layer keeps the game's own present interval (hle_nvn.c fps_present_cap):
// presenting at a cap the game does not step by runs a fixed-step game fast or slow (Tears of the Kingdom 1.4.2 at 2x with DM_FPS_TARGET=60)
// A floor or a step count does not fix the rate on its own terms: the game still sets its present interval (at or above the floor; the step count, which at a cap below 60 is the cap's)
static int floor_only(void) { for (int r = 0; r < nrow; r++) if (!follows_game(rows[r]->kind)) return 0; return nrow > 0 && !fb.n; }
int dm_fps_target(void);
// 3DECKER-NX: at a cap of 30 held by the game's own 30 fps mode the game sets its present interval itself (2, and its own again in online play): presentation follows it
int dm_fps_lock_engine(void) { lock_found(); return (nrow || fb.n) && !floor_only() && !(g_nrs.mode && dm_fps_target() == 30); }
// Whether main is an Unreal main (the rewriter found its variables). Unreal advances its world by the time between frames, so its game time is real time at any cap and
// whatever the frame rate it presents (peanuts.c, the game's pace for the audio output)
int dm_fps_lock_unreal(void) { lock_found(); return ue[0].what != NULL || ue_missing; }
int dm_fps_full30(void) { lock_found(); return g_nrs.mode || g_skip.skip; }   // 3DECKER-NX: whether this main has a 30 fps form the host holds at a cap of 30 (two 1/60 s steps a drawn frame), found and checked in its code: 30 then runs at full speed
int dm_fps_lock_floor(void) { lock_found(); for (int r = 0; r < nrow; r++) if (follows_game(rows[r]->kind)) return 1; return 0; }   // the game picks its interval at or above a floor the host writes, or by the step count it writes
static int steps_row(void) { lock_found(); for (int r = 0; r < nrow; r++) if (rows[r]->kind == STEPS_I32) return 1; return 0; }
// The cap: DM_FPS_TARGET or the profile's fps_target at start, then whatever the front end sets while the game runs (dm_fps_target_set: the Android launcher's in-game panel,
// DM_CTL "fps <n>"). 0 = the game's own; else 15, 20, 30, 40, 45 or 60, each applied by the limiters that can hold it (rate_ok)
static int target_ok(int t) { return t == 0 || t == 15 || t == 20 || t == 30 || t == 40 || t == 45 || t == 60; }
static _Atomic int g_target = -1, g_target_gen; static const char *g_target_src;
__attribute__((weak)) uint8_t *dm_fps_state;   // loader.c: the frame step state page (NULL without a frame step); the unit tests have no loader
__attribute__((weak)) uint32_t *dm_fps_limit_state;   // independent of the engine clock and vsync pacing
void dm_fps_step_fold(void);   // below: the frame limit folded into the frame step's cap
int dm_fps_target(void) {
    int t = atomic_load(&g_target);
    if (t >= 0) return t;
    const char *e = getenv("DM_FPS_TARGET"); t = e ? atoi(e) : DM_GAME_FPS_TARGET;
    if (!target_ok(t)) { LOG("[RED] DM_FPS_TARGET=%s: must be 0, 15, 20, 30, 40, 45 or 60; leaving the game's frame limit", e); t = 0; }
    int was = -1;
    if (atomic_compare_exchange_strong(&g_target, &was, t)) g_target_src = e ? "DM_FPS_TARGET" : "game profile fps_target";
    return atomic_load(&g_target);
}
int dm_fps_target_gen(void) { return atomic_load(&g_target_gen); }
void dm_fps_target_set(int t, const char *src) {
    if (!target_ok(t)) { LOG("[RED] frame rate cap %d (%s): must be 0, 15, 20, 30, 40, 45 or 60; unchanged", t, src); return; }
    dm_fps_target(); g_target_src = src; atomic_store(&g_target, t); atomic_fetch_add(&g_target_gen, 1);
    LOG("frame rate cap %d%s (%s)", t, t ? " fps" : " (the game's own)", src);
    // A frame step (loader.c dm_fps_state_apply) reads its cap from the state page at every frame: 0, 30 and 60 go there too (with the frame limit folded in, dm_fps_step_fold)
    if (dm_fps_state) {
        if (t == 0 || t == 30 || t == 60) dm_fps_step_fold();
        else LOG("[RED] frame rate cap %d: this game's frame step holds 30 or 60 only; its cap stays until the next start", t);
    }
}
// The object a row's field is in, or 0 while the game has not made it yet
static uint64_t row_obj(const lock_t *L) {
    uint64_t obj = (uint64_t)(uintptr_t)base;
    if (!L->ptr_off) return obj;
    if (!rd((uint64_t)(uintptr_t)(base + L->ptr_off), &obj, sizeof obj) || !obj) return 0;
    for (int i = 0; i < L->nderef; i++) if (!rd(obj + L->deref[i], &obj, sizeof obj) || !obj) return 0;
    return obj;
}
// A floor row's controller maximum (the int32 after the floor, set by the game), or 0 while the game has not made the controller or set it
static int floor_max(const lock_t *L) {
    uint64_t obj = row_obj(L); int32_t mx;
    if (!obj || !rd(obj + L->field + 4, &mx, sizeof mx) || mx < 1 || mx > 60) return 0;
    return mx;
}
// Whether a row can hold cap t: its kind's rates (rate_ok), and for a floor no more vsyncs than the controller's own maximum (while that is unknown, the write waits for it)
static int row_holds(const lock_t *L, int t) {
    if (!rate_ok(L->kind, t)) return 0;
    int mx = L->kind == MIN_VSYNCS_I32 ? floor_max(L) : L->kind == STEPS_I32 ? STEPS_MAX : 0;
    return !mx || 60 / t <= mx;
}
static int holds(int t) {
    int ok = fb.n;
    for (int r = 0; r < nrow && !ok; r++) ok = row_holds(rows[r], t);
    return ok;
}
// Which caps this main's limiters hold, as a bit per rate (bit 0: 15, 1: 20, 2: 30, 3: 40, 4: 45, 5: 60); 0 = none, the game keeps its own frame rate
static const int k_rates[] = {15, 20, 30, 40, 45, 60};
int dm_fps_lock_rates(void) {
    lock_found();
    int m = 0;
    for (int i = 0; i < 6; i++) if (holds(k_rates[i])) m |= 1 << i;   // a floor's maximum is read each time: the panel asks again while the game runs
    return m;
}
// sead's dynamic interval controller (a floor row's object: Donkey Kong Bananza main+0x204a18) at a 60 cap, on a device whose GPU clocks up only under steady load (the
// Odin 2 Portal's Adreno 740 at 401 of 680 MHz). The controller steps to a longer interval after +0x0c consecutive late frames (the game's 2) and back only when its
// cooldown +0x4c, refilled from +0x10, has counted down on frames that fit the shorter interval. At a low clock no frame fits 60, so once at 30 it stays there and
// the GPU, now idle half the time, never clocks up: the trap. Two writes break it:
// - patience: +0x0c late frames before stepping down, as many as 3 seconds (what the GPU governor needs to raise the clock) take at the presents' real rate, kept between the game's own count and 180. Counted in time, not frames: the game steps its logic by the interval, so
//   late frames at interval 1 run it slow, and 180 frames of a 20 fps scene were 9 s of slow motion;
// - retry: after 10 seconds above the floor, the cooldown to 0 and the next shorter interval (+0x44) to one step shorter than now,
//   so the controller tries the next faster rate (20 → 30, 30 → 60) on its next frame and the GPU gets the load that clocks it up. One step at a time: the same trap
//   holds a light scene at 20 (a 2,000-draw area of Donkey Kong Bananza at 475-550 MHz), and a jump from 20 straight to 60 failed in heavy ones (8,000 draws)
// Decoupling the game's speed from its present interval (DM_FPS_DECOUPLE, default 1; Android only): the controller hands the framework a frame rate of 60 / interval
// (framework+0xe0, through main+0x204c60 in Donkey Kong Bananza v458752), and the game steps its world by that rate: a frame presented late at interval 1 (54 fps on
// screen) still advanced the world 1/60 s, so the game ran slow. The framework's own VRR controller (main+0x204640, taken only on a display that reports VRR) hands
// it the measured rate in the same field; this does the same in the interval controller. The rewriter puts observation gate OBS_SEAD_RATE on the controller's
// sdiv of 60 by the interval in the main of a game whose profile opts in (fps_decouple sead; dm/tools/nso_code.py sead_find: found by its code, no build ID; a profile's OBS row names it for a build), with the
// dividend N, the divisor M (the interval) and the controller's register C in the gate number's upper bits. The callback writes N = rate * M, so the sdiv yields the
// rate, and the controller stores it and hands it to the framework as it would its own. Measured on the Portal (2026-11-05, the earlier form that loaded the rate
// from the controller): at interval 1 in a 20 fps area a half-second walk went as far as at the game's own interval 3, where without this it went a third of that.
// The rate is a whole number of frames a second (the field is an int32), the game's time step 1 / rate. It is the time between this frame's start and the last
// one's (the presents between two calls, so a frame the controller skips does not count twice), with the rounding error carried to the next frame: at 20.4 fps the
// rates alternate 20 and 21 so that the steps add up to the time that passed. Clamped to 10..60: below 10 fps the game slows down, as on the Switch, and the debt is
// dropped after a long frame (a load), so the game does not run ahead to catch up. sead_rate_log every 10 s: the game time handed out against the time that passed
#define SEAD_RATE_MIN 10
#define SEAD_RATE_MAX 60
static _Atomic uint32_t g_presents;   // presents so far (dm_fps_lock_tick)
// The rate for a frame of dt seconds with the carried rounding error *debt (seconds of real time not yet stepped), and the debt after it
static int32_t sead_rate_pick(double dt, double *debt) {
    double want = dt + *debt;
    int32_t r = want > 0 ? (int32_t)(1.0 / want + 0.5) : SEAD_RATE_MAX;
    if (r < SEAD_RATE_MIN) r = SEAD_RATE_MIN;
    if (r > SEAD_RATE_MAX) r = SEAD_RATE_MAX;
    *debt = want - 1.0 / r;
    if (*debt > 1.0 / SEAD_RATE_MAX) *debt = 0;   // a frame longer than the floor's: the game slows down, and does not catch up afterwards
    if (*debt < -1.0 / SEAD_RATE_MAX) *debt = -1.0 / SEAD_RATE_MAX;
    return r;
}
static struct { uint64_t ctl; double debt, game_s, wall_s; uint32_t presents, frames; struct timespec last, last_log; int32_t rate; } g_sr;
// On or off: the Android launcher's "Full game speed at low frame rates" (Game settings, and the in-game panel live: nxhost_fps_decouple_set), else DM_FPS_DECOUPLE
// at the first frame (default on; the launcher passes DM_FPS_DECOUPLE=0 for a start with the setting off). Off, the gate leaves the controller's 60 / interval as it is
// (the game's own step; the pin still holds interval 1 where presentation follows the host's tick, sead_pin_wanted); on again, it starts from a fresh measurement. Read at every frame, so a change applies at the next one
static _Atomic int g_decouple = -1;
static const char *g_decouple_src;
__attribute__((visibility("default"))) void nxhost_fps_decouple_set(int on) {
    atomic_store(&g_decouple, on != 0); g_decouple_src = "the launcher's in-game panel";
    LOG("main: frame rate decoupling %s (%s)", on ? "on" : "off", g_decouple_src);
}
static int sead_rate_on(void) {
    int v = atomic_load(&g_decouple);
    if (v >= 0) return v;
    const char *e = getenv("DM_FPS_DECOUPLE"); int was = -1;
    v = !e || atoi(e) != 0;
    if (atomic_compare_exchange_strong(&g_decouple, &was, v)) { g_decouple_src = e ? "DM_FPS_DECOUPLE" : "default"; if (!v) LOG("main: frame rate decoupling off (DM_FPS_DECOUPLE=0)"); }
    return atomic_load(&g_decouple);
}
// The gate's work at time now (the unit tests call it with their own clock): regs x0..x29 as the gate saved them, param N | M << 5 | C << 10
static void sead_rate_at(uint64_t *r, int param, struct timespec now) {
    int n = param & 31, m = (param >> 5) & 31, c = (param >> 10) & 31; static int nlog;
    if (n > 28 || m > 28 || c > 28) return;
    int32_t interval = (int32_t)r[m];
    g_sr.ctl = r[c];
    uint32_t pr = atomic_load(&g_presents), frames = pr - g_sr.presents; g_sr.presents = pr;
    struct timespec last = g_sr.last; g_sr.last = now;
    if (!last.tv_sec && !last.tv_nsec) { g_sr.last_log = now; return; }   // the first frame: its own 60 / interval
    if (interval < 1 || interval > 8) return;   // not an interval: the game's own division
    double dt = (double)(now.tv_sec - last.tv_sec) + (now.tv_nsec - last.tv_nsec) / 1e9;
    if (frames > 1) dt /= frames;
    int32_t rate = sead_rate_pick(dt, &g_sr.debt);
    r[n] = (uint32_t)(rate * interval);   // sdiv wD, wN, wM: rate * interval / interval
    g_sr.rate = rate; g_sr.frames++; g_sr.game_s += 1.0 / rate; g_sr.wall_s += dt * (frames > 1 ? frames : 1);
    if (!nlog++) LOG("main: frame rate decoupled from the present interval: sead's controller (%#llx) hands the game the measured rate (now %d fps, interval %d) instead of 60 / interval (DM_FPS_DECOUPLE)",
                     (unsigned long long)g_sr.ctl, rate, interval);
    double since = (double)(now.tv_sec - g_sr.last_log.tv_sec) + (now.tv_nsec - g_sr.last_log.tv_nsec) / 1e9;
    if (since >= 10) {   // the check of full speed: game time = wall time, whatever the frame rate
        LOG("main: sead rate: %.2f s of game time in %.2f s (%.1f%%), %u frames, %.1f fps, rate now %d", g_sr.game_s, g_sr.wall_s, g_sr.wall_s > 0 ? 100 * g_sr.game_s / g_sr.wall_s : 0,
            g_sr.frames, g_sr.wall_s > 0 ? g_sr.frames / g_sr.wall_s : 0, rate);
        g_sr.game_s = g_sr.wall_s = 0; g_sr.frames = 0; g_sr.last_log = now;
    }
}
// OBS_SEAD_RATE: on the game's main thread, once a frame, before the controller's sdiv. Also holds the controller's longest interval at 1 where the interval does not
// pace the game (sead_pin)
static void sead_pin(uint64_t ctl, int on);
static int limit_raw(void);
// Whether the controller's longest interval is held at 1. Wherever presentation follows the host's tick (DM_PRESENT_INTERVAL=display, the Android default of the profiles
// that set it) with no frame rate cap, a frame lasts 1/60 s on screen whatever interval the game picked, so the game must not step 1/30 s (60 / 2) for it: that was the 2x
// speed phases of #207 (Donkey Kong Bananza; the controller flips 1 <-> 2 after a few late frames). This holds whether or not Full game speed (decoupling) is on: decoupling
// only changes the step's dividend (the measured rate), the pin keeps it from being the interval's. 0.2.4 pinned unconditionally; 0.2.9 (ad509ad8) made the pin follow
// the setting, so off released it: the regression. Left free: a cap (dm_fps_target), where the cap's interval is the right step, and, with decoupling off, a frame limit below
// 60 (the limiter then holds the presents to 30 or 40 and the game's own 60 / interval at its longer interval is the right step; interval 1 would run it slow). With decoupling
// on, the measured rate is the step whatever the limit, so the limit does not matter
static int g_sead_display = -1;   // the unit tests reset it
static int sead_pin_wanted(int decoupled) {
    if (g_sead_display < 0) { const char *m = getenv("DM_PRESENT_INTERVAL"); g_sead_display = m ? !strcmp(m, "display") : DM_GAME_PRESENT_DISPLAY; }
    if (!g_sead_display || dm_fps_target() != 0) return 0;
    int l = limit_raw();
    return decoupled || l == 0 || l >= 60;
}
static void sead_rate_gate(uint64_t *r, int param, struct timespec now) {   // the gate's work, the platform aside (the unit tests call it)
    int c = (param >> 10) & 31;
    if (!sead_rate_on()) {   // off: the game's own 60 / interval (no measured rate), at interval 1 where the host presents on its own tick (sead_pin_wanted)
        g_sr.last = (struct timespec){0}; g_sr.debt = 0;
        if (c <= 28 && r[c]) sead_pin(r[c], sead_pin_wanted(0));
        return;
    }
    sead_rate_at(r, param, now);
    if (g_sr.ctl) sead_pin(g_sr.ctl, sead_pin_wanted(1));
}
static void sead_rate(uint64_t *r, int param) {
    if (!PLAT_ANDROID) return;   // Android only: elsewhere the game keeps its own division
    struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
    sead_rate_gate(r, param, now);
}
__attribute__((constructor)) static void sead_rate_attach(void) { gate_obs_set(OBS_SEAD_RATE, sead_rate); }

// Without a cap (the uncapped mode and the frame limiter's caps: presents on the host's own tick, the limiter pacing) the controller kept the game's tuning: two late
// frames moved it to a longer interval, six frames later it tried the shortest again. Each switch back to interval 1 let the game start its next frame without waiting:
// two frames of GPU work queued, the one after waited up to ~100 ms, and the decoupling took one 60 fps measurement: a hitch about once a second (Donkey Kong Bananza at
// 1080p, the controller flipping 3 and 1 several times a second, 2026-11-05). Here the interval does not pace the game (the GPU or the limiter does: 19-20 fps at
// interval 1 and 3 alike), so its longest interval (+0x04) is held at 1 and the controller never switches; the game's own longest comes back with a cap that needs it.
// Only where presentation follows the host's tick (DM_PRESENT_INTERVAL=display, the launcher's frame limit): where the interval paces the presents, interval 1 would trade a
// steady 30 for an uneven rate. The controller is the one the gate saw (sead_rate).
#ifndef DM_TEST_PIN
#define DM_TEST_PIN 0
#endif
static int32_t g_pin_orig;
static void sead_pin(uint64_t ctl, int on) {
    static int nlog;
    const int en = PLAT_ANDROID || DM_TEST_PIN;   // Android only, like the rest of this pacing (DM_TEST_PIN: the unit tests run the pin on the Mac)
    int32_t v[2]; if (!rd(ctl, v, sizeof v) || v[0] < 1 || v[1] < 1 || v[1] > 8) return;   // +0 shortest, +4 longest interval
    int32_t *p = (int32_t *)(uintptr_t)(ctl + 4);
    if (on && en) {
        if (v[1] != 1) { g_pin_orig = v[1]; dm_guest_write_prepare(p, 4); __atomic_store_n(p, 1, __ATOMIC_RELAXED);
                         if (nlog++ < 4) LOG("main: frame-rate controller held at interval 1 (its longest was %d): the GPU or the frame limiter paces the game ", g_pin_orig); }
    } else if (g_pin_orig && v[1] == 1) { dm_guest_write_prepare(p, 4); __atomic_store_n(p, g_pin_orig, __ATOMIC_RELAXED); LOG("main: frame-rate controller's longest interval back to %d", g_pin_orig); g_pin_orig = 0; }
}

static void sead_ctl_tune(uint64_t ctl, int target, const char *src) {
    static const int retry_s = 10; static const float patience_s = 3; static int nlog, nretry; static float frame_s; static int32_t game_patience; static struct timespec slow_since, last_tick; static int slow;
    if (!PLAT_ANDROID) return;   // the GPU clock trap this works around was measured on Android phones; the Mac and iOS keep the game's own tuning
    struct timespec now; clock_gettime(CLOCK_MONOTONIC, &now);
    if (last_tick.tv_sec) {   // the presents' real interval (this runs once a present), smoothed over about 30 presents
        float dt = (float)((now.tv_sec - last_tick.tv_sec) + (now.tv_nsec - last_tick.tv_nsec) / 1e9);
        if (dt > 0 && dt < 0.5f) frame_s = frame_s ? frame_s + (dt - frame_s) / 30 : dt;
    }
    last_tick = now;
    int32_t v[0x14]; if (!rd(ctl, v, sizeof v)) return;   // +0x00 .. +0x4c
    int32_t floor_ = v[0], late = v[3], interval = v[0x10], lower = v[0x11];
    if (floor_ < 1 || interval < 1 || interval > 4) return;   // not set up yet
    if (target != 60) {   // the game's own patience back, for caps that hold a longer interval anyway
        if (game_patience && late != game_patience) { int32_t *p = (int32_t *)(uintptr_t)(ctl + 0xc); dm_guest_write_prepare(p, 4); __atomic_store_n(p, game_patience, __ATOMIC_RELAXED); }
        slow = 0; return;
    }
    if (frame_s > 0 && late >= 1 && late <= 1000) {
        if (!game_patience) game_patience = late;
        int32_t want = (int32_t)(patience_s / frame_s + 0.5f);
        if (want > 180) want = 180;
        if (want < game_patience) want = game_patience;
        if (want != late && (want - late > 4 || late - want > 4 || want == game_patience)) {   // a few frames either way is not worth a write
            int32_t *p = (int32_t *)(uintptr_t)(ctl + 0xc); dm_guest_write_prepare(p, 4); __atomic_store_n(p, want, __ATOMIC_RELAXED);
            if (nlog++ < 6) LOG("main: frame-rate controller patience %d → %d late frames (%.1f s at %.1f fps; %s)", late, want, patience_s, 1 / frame_s, src);
        }
    }
    if (interval <= floor_) { slow = 0; return; }
    if (!slow) { slow = 1; slow_since = now; return; }
    if ((now.tv_sec - slow_since.tv_sec) + (now.tv_nsec - slow_since.tv_nsec) / 1e9 < retry_s) return;
    int32_t *lo = (int32_t *)(uintptr_t)(ctl + 0x44), *cd = (int32_t *)(uintptr_t)(ctl + 0x4c);
    int32_t step = interval - 1 > floor_ ? interval - 1 : floor_;
    dm_guest_write_prepare(lo, 4); __atomic_store_n(lo, step, __ATOMIC_RELAXED);
    dm_guest_write_prepare(cd, 4); __atomic_store_n(cd, 0, __ATOMIC_RELAXED);
    if (nretry++ < 20) LOG("main: frame-rate controller at interval %d for %d s: trying interval %d (was next %d)", interval, retry_s, step, lower);
    slow_since = now;
}

// The host's frame limiter: it holds the game to at most a limit's frames a second, waiting on the game's thread before the present until 1 / limit after the previous
// frame's deadline; a frame that comes late starts a new schedule. For games whose speed follows the measured frame rate (sead_rate) it is the frame rate cap: with the
// present interval no longer pacing the game (DM_PRESENT_INTERVAL=display) the game runs as fast as it can. For any other game it is a cap below the game's own rate: the
// game keeps its present interval, so it is right only for a game whose logic steps by the time between frames (a game that counts frames would run slow); a steady
// frame time and less heat in place of a rate that wanders below the game's own.
// The limit: the launcher's in-game panel while the game runs (nxhost_fps_limit_set), else DM_FPS_LIMIT (the launcher's choice at start, or the player's own line),
// else the profile's fps_limit (Android only); 0 = none. Only Android waits (fps_limit_wait)
static _Atomic int g_fps_limit = -1; static _Atomic uint32_t g_fps_limit_gen; static const char *g_fps_limit_src;   // PEANUTS(upstream-candidate)
void dm_fps_step_fold(void);
__attribute__((visibility("default"))) void nxhost_fps_limit_set(int fps) { atomic_store(&g_fps_limit, fps > 0 ? fps : 0); atomic_fetch_add(&g_fps_limit_gen, 1); g_fps_limit_src = "the launcher's in-game panel"; LOG("main: frame limit %d fps%s", fps, fps > 0 ? "" : " (none)"); dm_fps_step_fold(); }   // PEANUTS(upstream-candidate)
static int fps_limit_start(void) {
    const char *e = getenv("DM_FPS_LIMIT"); int l = e ? atoi(e) : PLAT_ANDROID ? DM_GAME_FPS_LIMIT : 0;
    if (l < 0) l = 0;
    int was = -1;
    if (atomic_compare_exchange_strong(&g_fps_limit, &was, l)) { g_fps_limit_src = e ? "DM_FPS_LIMIT" : "game profile fps_limit"; if (l) LOG("main: frame limit %d fps (%s)", l, g_fps_limit_src); }
    return atomic_load(&g_fps_limit);
}
// PEANUTS: the thermal cap (hle_nvn.c thermal_capped: serious or worse, back after 30 s fair; on Android only for a game that opts in, vka_perf.c dm_thermal_now) holds a
// limit above 30 at 30, as the player's own choice of 30 would: the frame step's games had it, a limit through FPSLocker rows (Hogwarts Legacy) did not. A game without a
// limit keeps its own rate. The state is sampled whatever the limit, so the 30 calm seconds also count while the limit is 30 or less: a limit raised after the device has
// cooled is not held for another 30 s. The hold logs when it starts and when the device has cooled (a limit lowered to 30 or less while hot logs as itself)
int dm_thermal_capped(void);
#ifndef DM_TEST_THERMAL
__attribute__((weak)) int dm_thermal_capped(void) { return 0; }   // hle_nvn.c; host unit tests have no graphics layer (t_fpslock has its own)
#endif
// Loading screens without a frame limit (DM_FAST_LOADS=1, off by default): a loader that advances a step a frame loads as fast as the frames come. While one is on (load_lift.h)
// the limiter does not wait, nothing paces the presents (dm_load_free: hle_nvn.c present_period) and the display shows some of the frames (vka_present.c). A game that waits
// by a limiter of its own needs a load_f32 row (fpslocker_rows.h) to let it go. What the game steps by a fixed amount a frame runs faster meanwhile. A frame step gives each
// frame whole vsyncs of game time, so a game with one goes at LOAD_FPS, as every game does with DM_FAST_LOADS=60: the FPSLocker rows and the frame step then follow that rate as
// they follow the player's choice of it. A movie keeps the limit: it is read from a file and draws little too. The draws are those the replay has recorded, a frame or two
// behind the game
enum { LOAD_FPS = 60 };
void mtl_stats(uint64_t *passes, uint64_t *draws) __attribute__((weak));   // vka_exec.c; host unit tests have no graphics layer
void dm_fs_time(uint64_t *open_ns, uint64_t *read_ns, uint64_t *read_bytes) __attribute__((weak));   // hle_fs.c
static int host_steps(void);
static _Atomic int g_load_lift, g_load_free;
int dm_load_free(void) { return atomic_load_explicit(&g_load_free, memory_order_relaxed); }
static void load_tick(void) {   // each present, before the limiter's wait
    static int mode = -1, nlog; static struct load_lift st;   // mode: 0 off, 1 no limit, 60 LOAD_FPS
    if (mode < 0) { const char *e = getenv("DM_FAST_LOADS"); int v = e ? atoi(e) : 0; mode = v <= 0 || !&mtl_stats || !&dm_fs_time ? 0 : v == LOAD_FPS ? LOAD_FPS : 1; }
    if (!mode) return;
    uint64_t draws = 0, read = 0, before = st.draws; mtl_stats(NULL, &draws); dm_fs_time(NULL, NULL, &read);
    int lift = load_lift_step(&st, draws, read, now_ns()) && !dm_movie_playing(), was = atomic_exchange(&g_load_lift, lift);
    int lim = limit_raw(), cap = dm_fps_target();   // under LOAD_FPS while lifted: the thermal cap or a cutscene cap
    int free = lift && mode == 1 && !host_steps() && (!lim || lim >= LOAD_FPS) && (!cap || cap >= LOAD_FPS);
    atomic_store_explicit(&g_load_free, free, memory_order_relaxed);
    if (was == lift) return;
    dm_fps_step_fold();
    if (nlog < 64) {
        nlog++;
        if (!lift) LOG("main: loading screen over (%llu draws): the frame limit is back", (unsigned long long)(draws - before));
        else if (free) LOG("main: loading screen (%llu draws, files read): no frame limit", (unsigned long long)(draws - before));
        else LOG("main: loading screen (%llu draws, files read): a frame limit below %d fps is raised to it", (unsigned long long)(draws - before), LOAD_FPS);
    }
}
static int limit_raw(void) {
    int l = atomic_load(&g_fps_limit); if (l < 0) l = fps_limit_start();
    if (l > 0 && l < LOAD_FPS && atomic_load(&g_load_lift)) l = LOAD_FPS;
    static _Atomic int held; int hot = dm_thermal_capped(), h = hot && l > 30;
    if (atomic_exchange(&held, h) != h) {
        if (h) LOG("main: frame limit %d fps held at 30 while the device is hot (thermal cap; DM_THERMAL_CAP=0 turns it off)", l);
        else if (!hot) LOG("main: frame limit %d fps again (thermal cap over)", l);
    }
    if (h) l = 30;
    return fpslocker_effective(l > 0 ? l : 0);
}
// A game with a frame step (the rewriter's stubs, a state page: loader.c) steps its game time by the vsyncs the host hands it each frame (hle_nvn.c fstep_tick). The limiter
// alone held such a game's frames to the limit while the game went on stepping by its own interval: Ocarina of Time (0400486024DEC000) kept interval 1 (1/60 s a frame) at
// the profile's 30 fps limit and ran at half speed, and at 25 fps uncapped at 0.4. So for such a game the limit is the frame step's cap, in whole vsyncs: 60, 30 or 20 fps
// (the step's 1, 2 or 3 vsyncs; FSTEP_MAX is 3); a limit between them is held at the whole-vsync rate below it (45 and 40: 30 fps, with game time = real time), and the
// frame step paces the presents, so the limiter does not wait as well (its wait would count in the step's cost and look like late frames). Below 20 the limiter waits as
// before (a step of 4 vsyncs is not one the games' own logic uses). 0 = no limit, or no frame step. A framework's step count (a profile's fps_steps row, steps_tick) holds the limit the
// same way: its steps a frame and its present interval are the limit's vsyncs
static int limit_step(int l) { return l >= 60 ? 60 : l >= 30 ? 30 : l >= 20 ? 20 : 0; }
// PEANUTS: Elapsed-time hooks do not quantize the rate to whole steps.
static int host_steps(void) { return (dm_fps_state && !dm_fps_elapsed_step()) || steps_row(); }   // the host gives this game's frames whole vsyncs of time
int dm_fps_limit_step(void) { return host_steps() ? limit_step(limit_raw()) : 0; }
// The frame step's cap in the state page (+0, float; 0 = the stubs run the game's own logic): the frame rate cap (fps_target, the in-game panel's cap) and the frame limit's
// step, whichever is lower. The stubs know 30 and 60 (several compare with 30.0): a 20 fps limit writes 30 there, and hle_nvn.c fps_step_cap takes the 20 from dm_fps_limit_step
void dm_fps_step_fold(void) {
    // Publish the selected cap before applying engine or thermal limits.
    if (dm_fps_limit_state) {
        int limit = atomic_load(&g_fps_limit);
        if (limit < 0) limit = fps_limit_start();
        __atomic_store_n(dm_fps_limit_state, (uint32_t)limit, __ATOMIC_RELAXED);
    }
    if (!dm_fps_state) return;
    // PEANUTS: Pass the selected cap to the elapsed-time hook.
    if (dm_fps_elapsed_step()) {
        int limit = limit_raw();
        float rate = (float)(limit ? limit : dm_fps_target());
        uint32_t bits; memcpy(&bits, &rate, sizeof bits);
        __atomic_store_n((uint32_t *)dm_fps_state, bits, __ATOMIC_RELAXED);
        return;
    }
    uint32_t b = __atomic_load_n((uint32_t *)dm_fps_state, __ATOMIC_RELAXED); float was; memcpy(&was, &b, sizeof was);
    int t = dm_fps_target(), l = dm_fps_limit_step(), c = t == 30 || t == 60 ? t : 0;
    if (l && (!c || l < c)) c = l;
    float f = c ? (c < 30 ? 30.0f : (float)c) : 0.0f;
    __atomic_store_n((uint32_t *)dm_fps_state, *(uint32_t *)&f, __ATOMIC_RELAXED);
    if (f != was || l) {
        static int n; if (n++ < 16) {
            int raw = limit_raw();
            if (l) LOG("main: frame limit %d fps held by the frame step at %d fps (%d vsync%s a frame%s; frame rate cap %d)", raw, l, 60 / l, l == 60 ? "" : "s", raw != l ? ", the whole-vsync rate below the limit" : "", t);
            else LOG("main: frame step cap %g (%s)", f, f ? "fps" : "the game's own");
        }
    }
}
int nxhost_fps_limit_get(void) { int s = dm_fps_limit_step(); return s ? s : limit_raw(); }   // the rate the limit holds (0: none; a frame-step game's whole-vsync rate); probe.c aims the dynamic resolution at it, frame generation fits its frames to it
// PEANUTS: active effective frame cap for GPU clock floor pacing (0: uncapped / game's own); vka_dev.c vka_floor_period_ns.
int dm_fps_cap_get(void) {
    int lim = nxhost_fps_limit_get();
    if (dm_fps_elapsed_step()) return lim > 0 ? lim : dm_fps_target();
    int cap = lim > 0 ? lim : 0, tgt = dm_fps_target();
    if (tgt > 0 && ((dm_fps_state && (tgt == 30 || tgt == 60)) || dm_fps_lock_engine() || dm_fps_lock_floor())) {
        if (!cap || tgt < cap) cap = tgt;
    }
    return cap;
}
// 3DECKER-NX: whether the cap dm_fps_cap_get names is the player's (the launcher's setting, the in-game panel, a line of their own) and not the game profile's
// (vka_dev.c vka_cap_holds: a profile's own cap keeps the reports it was checked with). The lower of the two holds; the limit when they are alike
int dm_fps_cap_chosen(void) {
    int cap = dm_fps_cap_get(), lim = nxhost_fps_limit_get();
    const char *src = cap <= 0 ? NULL : lim > 0 && lim <= cap ? g_fps_limit_src : g_target_src;
    return src && strncmp(src, "game profile", 12);
}
// Whether the game's speed follows its measured frame rate (the rewriter gated sead's controller in this main, DM_FPS_DECOUPLE not 0): frame generation's pacer then takes any base rate
// above its floor (a slower base does not slow the game), where a game held by the limiter alone steps as it would at that rate
int nxhost_fps_decoupled(void) {
    lock_found();
    return PLAT_ANDROID && gate_obs_present(OBS_SEAD_RATE) && sead_rate_on();   // live: the in-game panel may turn it off
}
static void fps_limit_wait(void) {
    if (!PLAT_ANDROID) return;   // only the Android launcher sets a frame limit
    int lim = limit_raw();
    // PEANUTS: Preserve fixed-rate cinematics.
    int fixed = dm_fps_elapsed_step() && (__atomic_load_n((const uint32_t *)(dm_fps_state + 0x24), __ATOMIC_RELAXED) || dm_movie_playing());
    if (fixed) lim = 30;
    // PEANUTS: a game's offline web page shows over it (hle_web_session.c): the game keeps presenting its paused picture under the page with nothing to pace it
    // (Super Mario 3D All-Stars' pause menu: 1,200 to 1,900 presents a second on the Fold6, 2026-12-21), so it presents at 30 at most until the page ends
    int hle_web_page_shows(void) __attribute__((weak));
    int web = &hle_web_page_shows && hle_web_page_shows();
    if (web && (!lim || lim > WEB_PAGE_FPS)) lim = WEB_PAGE_FPS;
    if (dm_load_free() && !fixed && !web) lim = 0;
    static uint64_t next; static uint32_t last_gen;   // PEANUTS(upstream-candidate): reset pacer phase immediately on live panel cap changes
    uint32_t gen = atomic_load(&g_fps_limit_gen);
    if (gen != last_gen) { last_gen = gen; next = 0; }
    if (!lim || (!web && dm_fps_limit_step())) { next = 0; return; }   // none, or the frame step holds it (dm_fps_limit_step)
    uint64_t now = plat_abs_time(), period = 1000000000ull / (uint64_t)lim;   // the platform's monotonic clock and sleep (plat.h): clock_nanosleep is Linux only
    // PEANUTS: DM_VK_PACE_PANEL: a limit that is the panel's rate or a whole division of it ticks in the panel's measured refreshes (60 on a 59.83 Hz panel: 16.71 ms)
    { uint64_t vka_panel_tick(uint64_t) __attribute__((weak)); if (!fixed && &vka_panel_tick) period = vka_panel_tick(period); }
    uint64_t wake = fps_pace_next(&next, now, period);   // PEANUTS: fps_pace.h
    if (wake) plat_wait_until(wake);   // PEANUTS: fps_pace.h (#887)
}

// A step count row (STEPS_I32, a profile's fps_steps): the cap, and the frame limit's whole-vsync rate if lower (dm_fps_limit_step), as the framework's steps a frame. n steps of
// 1/60 s each frame at 60 / n fps is game time = real time; the framework's present interval follows the count, so presentation needs nothing more (dm_fps_lock_engine leaves the
// row out: the game's own interval stays). 1 step (60, or no cap): the game's own mode, which runs 2 steps on a frame its work overran (full speed below 60, as on the Switch).
// 2: the mode that picks 2, the game's own 30 fps form. 3: STEPS_HOLD and the count 3 (the game's mode adjustments for 30 fps, made where the mode is 2, then take their 60 fps
// values; README of the game). The mode the game had is given back when the cap goes up again; one it sets meanwhile (a scene's setup) is the one given back, and the host's
// goes in again over it while the cap holds. One frame may run the game's own pick at a change: the gate is the game's own procFrame, which reads the mode before the count
// Hold 60 fps (DM_FPS_HOLD60=1 at start, the Android launcher's Game settings; its in-game panel live: nxhost_fps_hold60_set): with no cap below 60, where the game's own
// mode is 0 (2 steps on a frame its work overran: a drop to 30 fps at the first long frame, Mario Kart World's free roam), the host writes mode 1, one step every frame. A long
// frame then plays slower (one 1/60 s step for a longer frame) instead of halving the frame rate. The game's own other modes stay (2: its 30 fps form for three or four players)
static _Atomic int g_hold60 = -1;
__attribute__((visibility("default"))) void nxhost_fps_hold60_set(int on) { atomic_store(&g_hold60, on != 0); LOG("main: hold 60 fps %s (the launcher's in-game panel)", on ? "on" : "off"); }
static int hold60_on(void) {
    int v = atomic_load(&g_hold60);
    if (v >= 0) return v;
    const char *e = getenv("DM_FPS_HOLD60"); int was = -1; v = e && atoi(e) > 0;
    if (atomic_compare_exchange_strong(&g_hold60, &was, v) && v) LOG("main: hold 60 fps on (DM_FPS_HOLD60=1): one framework step a frame where the game's own mode would drop to 30 fps");
    return atomic_load(&g_hold60);
}
// The host's frame step (hle_nvn.c fstep_hold, a game with FRAME_STEP stubs: Ocarina of Time) takes Hold 60 fps as fps_hold off: frames are not held longer than the cap's
// vsyncs, each shown as soon as it is ready, and a late frame's time is paid back one extra step a frame (game time = real time down to 30 fps) instead of the hold going to 2
int dm_fps_hold60(void) { return PLAT_ANDROID && hold60_on(); }
static struct { int32_t game, mine; uint8_t ours; int nlog; } g_st[NROWS];   // ours: the mode in is the host's (mine); game: the game's own, given back
static int steps_cap(int target) { int c = limit_step(target), l = limit_step(limit_raw()); return l && (!c || l < c) ? l : c; }
static void steps_tick(const lock_t *L, int r, int target, const char *src) {
    uint64_t obj = row_obj(L); int32_t cur, cnt;
    if (!obj || !rd(obj + L->scale, &cur, sizeof cur) || !rd(obj + L->field, &cnt, sizeof cnt)) return;   // not made yet
    int c = steps_cap(target), n = c ? 60 / c : 1, want = n == 2 ? 2 : STEPS_HOLD;
    int32_t *mode = (int32_t *)(uintptr_t)(obj + L->scale), *count = (int32_t *)(uintptr_t)(obj + L->field);
    if (g_st[r].ours && cur != g_st[r].mine) g_st[r].ours = 0;   // the game set its own since (a scene's setup): that is the one to give back
    if (!g_st[r].ours) g_st[r].game = cur;
    if (n <= 1) want = hold60_on() && g_st[r].game == 0 ? 1 : -1;   // 60 or no cap: the game's own mode, or one step a frame where its own is 0 (Hold 60 fps)
    if (want >= 0) {
        if (want == STEPS_HOLD && cnt != n) { dm_guest_write_prepare(count, sizeof *count); __atomic_store_n(count, n, __ATOMIC_RELAXED); }   // the count before the mode that keeps it
        if (cur != want) {
            dm_guest_write_prepare(mode, sizeof *mode); __atomic_store_n(mode, want, __ATOMIC_RELAXED); g_st[r].ours = 1; g_st[r].mine = want;
            if (g_st[r].nlog < 16) { g_st[r].nlog++; LOG("main: %s %d a frame at %d fps: its mode %d → %d (%s%s%s)", L->what, n, c ? c : 60, cur, want, src, want == 1 ? ", hold 60 fps" : "", c != limit_step(target) ? "; held by the frame limit" : ""); }
        }
    } else if (g_st[r].ours) {
        dm_guest_write_prepare(mode, sizeof *mode); __atomic_store_n(mode, g_st[r].game, __ATOMIC_RELAXED); g_st[r].ours = 0;
        if (g_st[r].nlog < 16) { g_st[r].nlog++; LOG("main: %s back to the game's own mode %d (%s)", L->what, g_st[r].game, src); }
    }
}

// At 40 or 45 fps Unreal's rate variable paces the game. Its companion interval still needs a write:
// integer 60 / t gives one vsync, clearing a previous 30 fps cap's two. Only the rate variable offers these caps (row_holds).
static int rate_writable(const lock_t *L, int t) {
    if (rate_ok(L->kind, t)) return 1;
    if ((t != 40 && t != 45) || L->kind != VSYNCS_I32 || ue_missing) return 0;
    for (size_t i = 0; i < sizeof ue / sizeof ue[0]; i++) if (L == &ue[i]) return 1;
    return 0;
}

// 3DECKER-NX: why a NetherRealm game is in its own 30 fps mode or out of it, for reports: one line when that changes, with the second since the first present. Mortal Kombat 11: its
// own word of reasons, the host's bit left out (fights that stay at 30 fps, report #8176). Mortal Kombat 1: nrs_why (a cap of 30 in slow motion, report #8227). At most one each SKIP_SAY_S seconds, each SKIP_SAY_LATE_S after SKIP_SAY_N lines, and then the word as it is at that moment, so the last one always gets its line.
// The word is known each present anyway; the clock only while it differs from the last line
#define SKIP_SAY_S 2
#define SKIP_SAY_LATE_S 30
#define SKIP_SAY_N 200
static uint64_t skip_now(void) { return now_ns(); }
static void skip_say(uint32_t word) {
    static uint32_t said; static uint64_t t0, last; static int n;
    word &= ~SKIP_REASON;
    if (!t0) t0 = skip_now();
    if (word == said) return;
    uint64_t now = skip_now();
    if (n && now - last < (n < SKIP_SAY_N ? SKIP_SAY_S : SKIP_SAY_LATE_S) * 1000000000ull) return;
    said = word; last = now; n++;
    LOG("main: 30 fps reason of the game %#x at %llu s", word, (unsigned long long)((now - t0) / 1000000000ull));
}
// Mortal Kombat 1's number in that line: 0 no cap of 30, 1 the 30 fps mode is in, 2 the game has asked for no mode yet, 3 its online byte cannot be read, 4 the game forces a mode of
// its own, 0x100 + its online byte when that holds the mode off (1.29.0: 0x102 keeps snapshots, as its tutorial also does; 0x103 rollback in use). PRIVACY.md names what it says
static uint32_t nrs_why(int target, int asked, int known, uint8_t online, int in) {
    if (target != 30) return 0;
    if (!known) return 3;
    return online ? 0x100u + online : !asked ? 2 : in ? 1 : 4;
}
// 3DECKER-NX: the forced 30 fps mode (NRS_MODE_U8), every frame: in at a cap of 30 once the game has asked for a mode itself (its controller runs then) and outside online play; out
// again, to 0, only when it is the host's. The game takes a changed mode at its next frame's start: time step, present interval and step count together
// The mode the game runs in, as its begin-frame handler picks it (main+0x51f758c): the forced byte, else the first request in this order: unlocked, 30 fps, 30 fps paused, 60 fps
static int nrs_mode(uint8_t forced, const uint32_t *ask) { return forced ? forced : ask[3] & NRS_ASKED ? 4 : ask[2] & NRS_ASKED ? NRS_MODE_30 : ask[1] & NRS_ASKED ? NRS_PAUSED_30 : (ask[0] & NRS_ASKED) != 0; }
static void nrs_scene_set(int on, const char *src) {
    if (atomic_exchange_explicit(&g_nrs_scene, on, memory_order_relaxed) == on || g_nrs.nscene >= 8) return;
    g_nrs.nscene++; LOG("main: %s: %s (%s)", g_nrs.mode->what, on ? "a scene of the game's own 30 fps: present interval 2" : "the scene is over: the cap's own present interval", src);
}
static void nrs_tick(int target, const char *src) {
    if (!g_nrs.mode) return;
    uint64_t a = (uint64_t)(uintptr_t)(base + g_nrs.mode->field), obj = row_obj(g_nrs.online); uint8_t cur, online = 1; uint32_t ask[4];
    if (!rd(a, &cur, sizeof cur) || !rd(a + 4, ask, sizeof ask)) { nrs_scene_set(0, src); return; }
    int known = obj && rd(obj + g_nrs.online->field, &online, sizeof online);
    if ((ask[0] | ask[1] | ask[2] | ask[3]) & NRS_ASKED) g_nrs.asked = 1;
    int want = target == 30 && g_nrs.asked && known && !online, held = target == 30 && known && online;
    if (g_nrs.in && cur != NRS_MODE_30) g_nrs.in = 0;   // the game wrote its own over it
    if (want && !cur) {
        fpslocker_store8(a, NRS_MODE_30); g_nrs.in = 1;
        if (g_nrs.nlog < 16) { g_nrs.nlog++; LOG("main: %s: the game's own 30 fps mode in (two 1/60 s fight steps a frame; %s)", g_nrs.mode->what, src); }
    } else if (!want && g_nrs.in) {
        fpslocker_store8(a, 0); g_nrs.in = 0;
        if (g_nrs.nlog < 16) { g_nrs.nlog++; LOG("main: %s: back to the mode the game picks (%s)", g_nrs.mode->what, held ? "online play" : src); }
    } else if (held && !g_nrs.held && g_nrs.nlog < 16) { g_nrs.nlog++; LOG("main: %s: not used in online play", g_nrs.mode->what); }
    g_nrs.held = (uint8_t)held;
    skip_say(nrs_why(target, g_nrs.asked, known, online, g_nrs.in));
    int m = target == 60 && rd(a, &cur, sizeof cur) ? nrs_mode(cur, ask) : 0; uint32_t part;   // the byte as it is now: the host's own 3 is gone at 60
    if (m == 1 && g_nrs.part > 1 && rd((uint64_t)(uintptr_t)(base + g_nrs.part), &part, sizeof part) && part == 1) m = NRS_MODE_30;   // as its begin-frame handler does (1.29.0 main+0x2293128)
    nrs_scene_set(m == NRS_MODE_30 || m == NRS_PAUSED_30, src);
}

// 3DECKER-NX: the host's reason in Mortal Kombat 11's word (NRS_SKIP_U32), every present: in at a cap of 30 outside online play, once the game has set an interval itself (at the start
// it has none), out at any other. The game's thread changes the other reasons meanwhile, so only this bit is changed, on the word as it is at that moment; what the game's own
// read and write loses or brings back is put right at the next present. The interval goes with the word as in the game's own function: 2 with any reason, 1 with none
static uint32_t skip_put(uint64_t a, int on) {   // the word after it
    uint32_t *p = (uint32_t *)(uintptr_t)a, cur = __atomic_load_n(p, __ATOMIC_RELAXED), now; dm_guest_write_prepare(p, sizeof *p);
    do now = on ? cur | SKIP_REASON : cur & ~SKIP_REASON; while (!__atomic_compare_exchange_n(p, &cur, now, 0, __ATOMIC_RELAXED, __ATOMIC_RELAXED));
    return now;
}
static void skip_tick(int target, const char *src) {
    if (!g_skip.skip) return;
    uint64_t a = (uint64_t)(uintptr_t)(base + g_skip.skip->field); uint32_t word, itv, state = 2;
    if (!rd(a, &word, sizeof word) || !rd(g_skip.itv, &itv, sizeof itv) || (itv != 1 && itv != 2)) return;
    int known = rd((uint64_t)(uintptr_t)(base + g_skip.state->field), &state, sizeof state);
    skip_say(word);
    if (word || itv == 1) g_skip.up = 1;
    int want = target == 30 && g_skip.up && known && state <= 1, held = target == 30 && known && state > 1;
    if (want && !(word & SKIP_REASON)) {
        word = skip_put(a, 1);
        if (!g_skip.in && g_skip.nlog < 16) { g_skip.nlog++; LOG("main: %s: the game's own 30 fps form in (two 1/60 s steps a drawn frame; %s)", g_skip.skip->what, src); }
        g_skip.in = g_skip.used = 1;
    } else if (!want && g_skip.in) {
        g_skip.in = 0;
        if (g_skip.nlog < 16) { g_skip.nlog++; LOG("main: %s: back to what the game picks (%s)", g_skip.skip->what, held ? "online play" : src); }
    } else if (held && !g_skip.held && g_skip.nlog < 16) { g_skip.nlog++; LOG("main: %s: not used in online play", g_skip.skip->what); }
    g_skip.held = (uint8_t)held;
    if (!g_skip.used) return;   // never at a cap of 30: nothing is written
    if (!want && word & SKIP_REASON) word = skip_put(a, 0);
    if (itv != (word ? 2u : 1u)) fpslocker_store(g_skip.itv, word ? 2 : 1);
}

void dm_fps_lock_tick(void) {
    load_tick();
    fps_limit_wait();
    atomic_fetch_add_explicit(&g_presents, 1, memory_order_relaxed);   // sead_rate's frame count
    if (fpslocker_tick()) return;   // PEANUTS: one engine-FPS method at a time
    dynamic_resolution_tick();   // separate from the FPS cap
    static int state = -2, nlog[NROWS], target, gen = -1, start_cap; static const char *src; static uint8_t over[NROWS];
    static uint32_t orig[NROWS][2]; static uint8_t have_orig[NROWS][2];   // what a row held before the host first wrote it: put back when the cap goes to 0 while the game runs
    if (state == -1) return;
    if (state == -2) {
        lock_found(); fb_again();
        if (!nrow && !fb.n && !ue_missing) { state = -1; return; }
        int t = dm_fps_target();
        if (t && ue_missing) LOG("[RED] main: Unreal %s not found by the rewriter (ue_cvar.py NAMES; game profile ue_fps_cvar): the game's own frame limit stays", DM_GAME_UE_FPS_CVAR);
        if (!nrow && !fb.n) { state = -1; return; }
        state = 0;
    }
    int g = dm_fps_target_gen();
    if (g != gen) {   // the start, or a cap set while the game runs
        int first = gen < 0, t = dm_fps_target(); gen = g; src = g_target_src;
        if (!t) {
            if (first) { for (int r = 0; r < nrow; r++) LOG("main: %s left as the game sets it (%s)", rows[r]->what, src);
                         if (fb.n) LOG("main: Frostbite simulation rate left as the game sets it (%s)", src); }
            else for (int r = 0; r < nrow; r++) {   // back to the game's own: the values the game had before the host wrote them (the interval kinds and Frostbite keep the last cap until the game sets them again)
                if (nrs_kind(rows[r]->kind)) continue;   // nrs_tick puts its own back
                uint64_t obj = row_obj(rows[r]); if (!obj) continue;
                // PEANUTS: EXTRA_VSYNCS_U8 restore path
                if (rows[r]->kind == EXTRA_VSYNCS_U8) {   // the two bytes the game had (least 0, most 1 in play)
                    if (have_orig[r][0]) { uint16_t *p = (uint16_t *)(uintptr_t)(obj + rows[r]->field); dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, (uint16_t)orig[r][0], __ATOMIC_RELAXED);
                                           LOG("main: %s back to the game's least %u most %u (%s)", rows[r]->what, orig[r][0] & 0xff, (orig[r][0] >> 8) & 0xff, src); }
                    continue;
                }
                for (int c = 0; c < rows[r]->copies && c < 2; c++) if (have_orig[r][c] && rows[r]->kind != FPS_F64) {
                    uint32_t *p = (uint32_t *)(uintptr_t)(obj + rows[r]->field + 4 * (uint64_t)c); dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, orig[r][c], __ATOMIC_RELAXED);
                    int k = rows[r]->kind; float fv; memcpy(&fv, &orig[r][c], sizeof fv);
                    if (k == FPS_F32 || k == MS_F32 || k == SECS_F32) LOG("main: %s back to the game's %g (%s)", rows[r]->what, fv, src);
                    else LOG("main: %s back to the game's %u (%s)", rows[r]->what, orig[r][c], src);
                }
            }
        }
        else for (int r = 0; r < nrow; r++) if (!rate_writable(rows[r], t) && rows[r]->kind != STEPS_I32 && rows[r]->kind != NRS_ONLINE_U8 && rows[r]->kind != NRS_STATE_U32) LOG("main: %s cannot hold %d fps (whole vsyncs only): left as the game sets it (%s)", rows[r]->what, t, src);
        target = t; start_cap = first && t;
        if (!first) for (int r = 0; r < NROWS; r++) nlog[r] = over[r] = 0;
    }
    for (int r = 0; r < nrow; r++) if (rows[r]->kind == STEPS_I32) steps_tick(rows[r], r, target, src);   // every frame: the frame limit counts too, without a cap
    nrs_tick(target, src); skip_tick(target, src);
    if (!target) {   // no cap: the decoupling and the pin run in sead_rate, the controller's own gate
        // Without that gate in the pack (a pack the rewriter made before the profile opted in, or by a build that did not find the site) nothing else holds the pin, and the
        // controller flipped 1 <-> 2 under the host's tick: the 2x speed phases of #207 again. The floor row names the same controller, so the pin is held from here
        // with decoupling off (it cannot be on without the gate)
        if (!gate_obs_present(OBS_SEAD_RATE)) for (int r = 0; r < nrow; r++) if (rows[r]->kind == MIN_VSYNCS_I32) { uint64_t obj = row_obj(rows[r]); if (obj) sead_pin(obj + rows[r]->field, sead_pin_wanted(0)); }
        return;
    }
    // The cap at start (DM_FPS_TARGET: the Android panel's saved cap, env.txt; or the profile) may be one this game cannot hold: 15 on Donkey Kong Bananza, whose controller goes to
    // 3 vsyncs at most. Once every floor's maximum is known, such a cap becomes 0, the game's own, so the front end and presentation show what the game really does
    if (start_cap) {
        int known = 1; for (int r = 0; r < nrow; r++) if (rows[r]->kind == MIN_VSYNCS_I32 && !floor_max(rows[r])) known = 0;
        if (known) {
            start_cap = 0;
            if (!holds(target)) {
                LOG("main: frame rate cap %d fps (%s) is not one this game can hold: the game's own frame rate instead", target, src);
                dm_fps_target_set(0, "a start cap this game cannot hold"); return;
            }
        }
    }
    if (fb.n) fb_tick(target, src);
    for (int r = 0; r < nrow; r++) {
        const lock_t *L = rows[r]; if (!rate_writable(L, target) || L->kind == STEPS_I32 || nrs_kind(L->kind)) continue;   // step counts: steps_tick; the forced mode: nrs_tick
        if (g_nrs.mode && target == 30 && !g_nrs.in) continue;   // 3DECKER-NX: a 30 the forced mode does not hold (online play, before the controller runs): no half rate at full 1/60 s steps
        uint64_t obj = row_obj(L); if (!obj) continue;   // not created yet
        if (L->kind == MIN_VSYNCS_I32) { sead_pin(obj + L->field, 0); sead_ctl_tune(obj + L->field, target, src); }
        if (L->kind == FPS_F64) {
            for (int c = 0; c < L->copies; c++) {
                uint64_t a = obj + L->field + 8 * (uint64_t)c; double cur, want = target;
                if (!rd(a, &cur, sizeof cur)) break;
                if (cur == want || !(cur >= 10 && cur <= 120)) continue;   // already set, or not set yet
                double *p = (double *)(uintptr_t)a;
                dm_guest_write_prepare(p, sizeof *p); __atomic_store_n((uint64_t *)p, *(uint64_t *)&want, __ATOMIC_RELAXED);
                if (nlog[r] < 8) { nlog[r]++; LOG("main: %s%s %g → %d fps (%s)", L->what, L->copies > 1 ? (c ? " (reported rate)" : " (target)") : "", cur, target, src); }
            }
            continue;
        }
        // PEANUTS: EXTRA_VSYNCS_U8 write path
        if (L->kind == EXTRA_VSYNCS_U8) {   // the least and the most extra vsyncs, two bytes, re-asserted every frame (the game rewrites them)
            uint64_t a = obj + L->field; uint16_t cur, want = target == 60 ? 0x0000 : target == 30 ? 0x0101 : 0xffff;
            if (want == 0xffff || !rd(a, &cur, sizeof cur) || cur == want) continue;
            if (!have_orig[r][0]) { orig[r][0] = cur; have_orig[r][0] = 1; }
            uint16_t *p = (uint16_t *)(uintptr_t)a; dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, want, __ATOMIC_RELAXED);
            if (nlog[r] < 8) { nlog[r]++; LOG("main: %s least %u most %u → least %u most %u (%d fps; %s)", L->what, cur & 0xff, cur >> 8, want & 0xff, want >> 8, target, src); }
            continue;
        }
        for (int c = 0; c < L->copies; c++) {
            uint64_t a = obj + L->field + 4 * (uint64_t)c; uint32_t cur, want; char was[16];
            if (!rd(a, &cur, sizeof cur)) break;
            if (L->kind == FPS_F32 || L->kind == MS_F32) {
                int ms = L->kind == MS_F32; float f, w = ms ? ms_want(target) : (float)target; memcpy(&f, &cur, sizeof f); memcpy(&want, &w, sizeof want);
                if (cur == want || !(ms ? f >= 8 && f <= 100 : f >= 10 && f <= 120)) continue;   // already set, or not set yet (RE Engine: 6000 at boot; Unreal: 0 = no limit until the config sets it)
                snprintf(was, sizeof was, ms ? "%.3f ms" : "%g", f);
            } else if (L->kind == SECS_F32) {
                float f, w = 1.0f / (float)target; memcpy(&f, &cur, sizeof f); memcpy(&want, &w, sizeof want);
                if (cur == want || !(f >= 1.0f / 120 && f <= 0.1f)) continue;   // not set yet (0 before the game's first frame)
                snprintf(was, sizeof was, "%.5f s", f);
            } else if (L->kind == TICKS_U32) {
                want = L->scale / (uint32_t)target;
                if (cur == want || cur < L->scale / 120 || cur > L->scale / 10) continue;
                snprintf(was, sizeof was, "%u", cur);
            } else if (L->kind == INTERVAL_I32 || L->kind == INTERVAL_MODE_U32) {   // the game's own 1 or 2 (mode 0 or 1) only; never put back (no orig)
                int mode = L->kind == INTERVAL_MODE_U32;
                want = 60 / (uint32_t)target - (uint32_t)mode;
                if (cur == want || cur < 1u - (uint32_t)mode || cur > 2u - (uint32_t)mode) continue;
                uint32_t *p = (uint32_t *)(uintptr_t)a;
                dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, want, __ATOMIC_RELAXED);
                if (!mode && nlog[r] < 8) { nlog[r]++; LOG("main: %s %u → %u (%d fps; %s)", L->what, cur, want, target, src); }
                continue;
            } else if (L->kind == MODE_U32) {
                want = 1;
                if (cur) continue;   // already 1, or not this switch: 0 is the engine's default
                snprintf(was, sizeof was, "%u", cur);
            } else {
                int fps = L->kind == FPS_I32;
                want = fps ? (uint32_t)target : 60 / (uint32_t)target;
                if (L->kind == VSYNCS_I32 && dm_fps_lock_scene()) want = 2;   // 3DECKER-NX: nrs_tick, at a cap of 60 only
                if (cur == want || cur < (fps ? 10u : 1u) || cur > (fps ? 120u : 4u)) continue;
                if (L->kind == MIN_VSYNCS_I32) {   // never above the controller's own maximum (row_holds)
                    int mx = floor_max(L); if (!mx) continue;   // not set yet
                    if (want > (uint32_t)mx) { if (!over[r]) { over[r] = 1; LOG("main: %s left at %u: %d fps needs %u vsyncs, above the controller's maximum %d (%s)", L->what, cur, target, want, mx, src); } continue; }
                }
                snprintf(was, sizeof was, "%u", cur);
            }
            if (c < 2 && !have_orig[r][c]) { orig[r][c] = cur; have_orig[r][c] = 1; }
            uint32_t *p = (uint32_t *)(uintptr_t)a;
            dm_guest_write_prepare(p, sizeof *p); __atomic_store_n(p, want, __ATOMIC_RELAXED);
            if (nlog[r] < 8) { nlog[r]++; char now[24];
                if (L->kind == MS_F32) snprintf(now, sizeof now, "%.3f ms (%d fps)", ms_want(target), target);
                else if (L->kind == SECS_F32) snprintf(now, sizeof now, "%.5f s (%d fps)", 1.0 / target, target);
                else if (L->kind == TICKS_U32) snprintf(now, sizeof now, "%u (%d fps)", want, target);
                else if (L->kind == MODE_U32) snprintf(now, sizeof now, "1 (%d fps)", target);
                else snprintf(now, sizeof now, "%u%s", L->kind == FPS_F32 ? (unsigned)target : want, L->kind == FPS_F32 || L->kind == FPS_I32 ? " fps" : " vsyncs");
                LOG("main: %s%s %s → %s (%s)", L->what, L->copies > 1 ? (c ? " (render thread)" : " (game thread)") : "", was, now, src); }
        }
    }
}

// The Mac's DM_CTL "cvarf <main offset> <value>" (hle_hid.c), for trying an Unreal console variable while the game runs: the TAutoConsoleVariable at main+offset holds at +0x10
// the pointer to its value, the game thread's copy then the render thread's; both are set to the float
void dm_ctl_cvar_f32(uint64_t off, float v) {
    for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main")) {
        uint64_t obj; if (!rd((uint64_t)(uintptr_t)(g_mod[i].base + off + 0x10), &obj, sizeof obj) || !obj) { LOG("DM_CTL: cvarf main+%#llx: no value pointer yet", (unsigned long long)off); return; }
        for (int c = 0; c < 2; c++) { float *p = (float *)(uintptr_t)(obj + 4 * (uint64_t)c); dm_guest_write_prepare(p, sizeof *p); *p = v; }
        LOG("DM_CTL: cvarf main+%#llx = %g (both copies at %#llx)", (unsigned long long)off, v, (unsigned long long)obj);
    }
}
// "peek <guest address> <count>": count floats (and their bits) from guest memory, read safely, to the log
void dm_ctl_peek(uint64_t a, int n) {
    for (int i = 0; i < n && i < 64; i += 4) {
        uint32_t w[4] = {0}; int k = n - i < 4 ? n - i : 4;
        if (!rd(a + 4 * (uint64_t)i, w, 4 * (size_t)k)) { LOG("DM_CTL: peek %#llx: not readable", (unsigned long long)(a + 4 * (uint64_t)i)); return; }
        float f[4]; memcpy(f, w, sizeof f);
        LOG("DM_CTL: peek %#llx: %g %g %g %g (%08x %08x %08x %08x)", (unsigned long long)(a + 4 * (uint64_t)i), f[0], f[1], f[2], f[3], w[0], w[1], w[2], w[3]);
    }
}
// "memdump <guest address> <bytes> <path>": guest memory to a file, read safely (stops at the first unreadable page)
void dm_ctl_memdump(uint64_t a, uint64_t n, const char *path) {
    FILE *f = fopen(path, "wb"); if (!f) { LOG("[RED] DM_CTL: memdump: cannot open %s", path); return; }
    static uint8_t buf[1 << 16]; uint64_t done = 0;
    while (done < n) { size_t k = n - done < sizeof buf ? (size_t)(n - done) : sizeof buf; if (!rd(a + done, buf, k)) break; fwrite(buf, 1, k, f); done += k; }
    fclose(f); LOG("DM_CTL: memdump %#llx: %llu of %llu bytes → %s", (unsigned long long)a, (unsigned long long)done, (unsigned long long)n, path);
}
// "cvari <main offset> <value>": the same for an int console variable
void dm_ctl_cvar_i32(uint64_t off, int32_t v) {
    for (int i = 0; i < g_nmod; i++) if (!strcmp(g_mod[i].name, "main")) {
        uint64_t obj; if (!rd((uint64_t)(uintptr_t)(g_mod[i].base + off + 0x10), &obj, sizeof obj) || !obj) { LOG("DM_CTL: cvari main+%#llx: no value pointer yet", (unsigned long long)off); return; }
        for (int c = 0; c < 2; c++) { int32_t *p = (int32_t *)(uintptr_t)(obj + 4 * (uint64_t)c); dm_guest_write_prepare(p, sizeof *p); *p = v; }
        LOG("DM_CTL: cvari main+%#llx = %d (both copies at %#llx)", (unsigned long long)off, v, (unsigned long long)obj);
    }
}
