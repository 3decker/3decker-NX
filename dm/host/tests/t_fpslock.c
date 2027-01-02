// Exercise production build gates and frame-limit writes against sparse synthetic module memory; Unreal's rows come from the console variables the rewriter names in main's fixups.
// A framework step count row of the tests' own (hle_fpslock.c fps_steps rows; the profile's are DM_GAME_FPS_STEPS): the framework at [[main+0x100000]+8], mode +0x210, count +0x214
#define DM_FPS_STEPS_ROWS {{"5eb5eb5eb5eb5eb5eb5eb5eb5eb5eb5e", 0x100000, 0x210, 0x214, 1, {0x8}}}
#define DM_FPS_NSTEPS_ROWS 1
#define DM_TEST_PIN 1   // sead_pin runs on the Mac here, so the start-up path of the pin is tested, not only sead_pin_wanted
#define DM_TEST_THERMAL 1   // PEANUTS: the tests' own dm_thermal_capped (thermal_check)
#include "../hle_fpslock.c"
#include <assert.h>
#include <math.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
// PEANUTS: hle_nvn.c thermal_capped, controlled (thermal_check); each call counted
static int g_hot, g_hot_calls;
int dm_thermal_capped(void) { g_hot_calls++; return g_hot; }

static module_t test_modules[1];
module_t *g_mod = test_modules;
int g_nmod;
// PEANUTS: Provide the movie-state input for the host pacing test.
static int g_movie, g_online;   // 3DECKER-NX: owed_check
int dm_movie_playing(void) { return g_movie; }
int pn_online_session(void) { return g_online; }
static int writes;
static uint64_t g_held_ns;   // 3DECKER-NX: the time owed_check holds (0: the real clock)
uint64_t now_ns(void) { return g_held_ns ? g_held_ns : plat_clock_ns(CLOCK_MONOTONIC); }
void dm_guest_write_prepare(void *p, size_t n) { (void)p; assert(n == 1 || n == 4 || n == 8); writes++; }   // 1: a forced mode byte (nrs_check)
static void (*g_sead_gate)(uint64_t *, int);
void gate_obs_set(int id, void (*fn)(uint64_t *, int)) { if (id == OBS_SEAD_RATE) g_sead_gate = fn; }
static int g_gate_present;
int gate_obs_present(int id) { (void)id; return g_gate_present; }

// adrp / add of a module offset into register r, at word i of the text (module offsets: the text at 0)
static void cvar(const char *name, uint64_t off) { strcpy(g_mod[0].ue_cvar[g_mod[0].n_ue_cvar].name, name); g_mod[0].ue_cvar[g_mod[0].n_ue_cvar++].off = off; }

static void adrp_add(uint32_t *t, uint32_t i, int r, uint64_t target) {
    int64_t imm = (int64_t)((target & ~0xfffull) - ((i * 4ull) & ~0xfffull)) >> 12;
    t[i] = 0x90000000u | (uint32_t)(imm & 3) << 29 | (uint32_t)((imm >> 2) & 0x7ffff) << 5 | (uint32_t)r;
    t[i + 1] = 0x91000000u | (uint32_t)(target & 0xfff) << 10 | (uint32_t)r << 5 | (uint32_t)r;
}
// A Frostbite main in miniature: the class name and field names in read-only data, the class record and its field list, the static constructor's registration of the
// type info and a reader's settings lookup in the text, the instance cache word and the instance
static uint8_t *frostbite(uint8_t *base, uint8_t *inst) {
    g_mod[0].text_end = 0x1000; g_mod[0].ro_off = 0x2000; g_mod[0].size = 0x13000000;
    uint64_t b = (uint64_t)(uintptr_t)base, rec = 0x3008, fields = 0x3100, ti = 0x40000, cache = 0x41000;
    static const char names[] = "\0SimulationTimeSettingsX\0SimulationTimeSettings\0ForceSimRate\0MaxSimFps";
    memcpy(base + 0x2000, names, sizeof names);
    *(uint64_t *)(base + 0x3000) = b + 0x2001;   // a record of another class whose name starts the same
    *(uint64_t *)(base + rec) = b + 0x2019; *(uint64_t *)(base + rec + 0x40) = b + fields;
    *(uint64_t *)(base + fields) = b + 0x203d; *(uint32_t *)(base + fields + 0x10) = 0x34;
    *(uint64_t *)(base + fields + 0x20) = b + 0x2030; *(uint32_t *)(base + fields + 0x30) = 0x38;
    uint32_t *t = (uint32_t *)base;
    adrp_add(t, 100, 19, ti); adrp_add(t, 102, 8, rec); t[104] = 0xF9000000u | 19 << 5 | 8;   // str x8, [x19]
    adrp_add(t, 200, 2, 0x42000);   // another word in x2 well before the lookup
    adrp_add(t, 220, 1, ti); adrp_add(t, 222, 2, cache); t[224] = 0x94000000u;   // bl
    *(uint64_t *)(inst + 8) = b + ti; *(uint64_t *)(base + cache) = (uint64_t)(uintptr_t)inst;
    return inst;
}

// The engine frame-limit rows the cases below use (game.tsv fps_lock, passed as DM_FPS_LOCK_ROWS): Pokémon Brilliant Diamond's, Monster Hunter Rise's, Luigi's Mansion 3's and EA SPORTS FC 27's
// profile rows, and a floor row of the tests' own in Donkey Kong Bananza's layout (its main, a Switch 2 game's, has no profile here)
#define LOCK_ROWS "94ceae325c205c4b9d6f7235552f28fd,fps_i32,@0x4afc868,1,0,Unity targetFrameRate;" \
                  "c9a3dd7702075ecd90101f4555389582,fps_f32,0x1295b3f0/0x434,1,0,RE Engine frame limit;" \
                  "79e5950ffa85acf63e28c9aec051eac2,ms_f32,@0x13c94dc,1,0,NLG frame limiter target;" \
                  "a48c0de3bc353efa0e4d359bde05ef24,fps_f64,0xda20e38/0x8,2,0,FIFA frame regulator;" \
                  "464512b32a94dd3b6517a5b5d711d0d0,fps_f64,0xda5d0f8/0x8,2,0,FIFA frame regulator;" \
                  "e25c90c1c136638885659fd55bf8a03b,min_vsyncs_i32,0x26cc208/0x0/0x218/0x0,1,0,sead frame-rate controller minimum interval"
static void check(int which, int ue_interval) {
    setenv("DM_FPS_LOCK_ROWS", LOCK_ROWS, 1);
    size_t len = 0x27000000;   // up to the floor row's global (main+0x26cc208)
    uint8_t *base = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    assert(base != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = base;
    strcpy(g_mod[0].build_id, "94ceae325c205c4b9d6f7235552f28fd");
    setenv("DM_FPS_TARGET", which == 1 || which == 10 ? "30" : which == 2 || which == 11 ? "0" : "60", 1);
    int32_t *unity = (int32_t *)(base + 0x4afc868);
    *unity = which == 1 ? 60 : which == 4 ? -1 : which == 5 ? 0 : 30;
    uint8_t object[0x500] = {0};
    float *f = NULL; int32_t *sync = NULL;
    if (which == 3) g_mod[0].build_id[0] = '0';
    if (which == 6) {
        strcpy(g_mod[0].build_id, "c9a3dd7702075ecd90101f4555389582");
        *(uintptr_t *)(base + 0x1295b3f0) = (uintptr_t)object;
        f = (float *)(object + 0x434); *f = 30;
    } else if (which == 7) {
        strcpy(g_mod[0].build_id, "79e5950ffa85acf63e28c9aec051eac2");
        f = (float *)(base + 0x13c94dc); *f = 1000.0f / 30;
    } else if (which == 8) {   // Octopath Traveler 0: the frame limit and the present interval, and a variable the host does not write
        strcpy(g_mod[0].build_id, "0123456789abcdef0123456789abcdef");
        cvar("r.Streaming.PoolSize", 0x7c71608); cvar(DM_GAME_UE_FPS_CVAR, 0x7c738d0); cvar("rhi.SyncInterval", 0x7b32690);
        *(uintptr_t *)(base + 0x7c738d0 + 0x10) = (uintptr_t)object;
        *(uintptr_t *)(base + 0x7b32690 + 0x10) = (uintptr_t)(object + 16);
        f = (float *)object; f[0] = f[1] = 30;
        sync = (int32_t *)(object + 16); sync[0] = sync[1] = ue_interval;
    } else if (which == 14 || which == 22) {   // PEANUTS: 22, EA SPORTS FC 27 1.8d.f570: the regulator behind another global
        strcpy(g_mod[0].build_id, which == 22 ? "464512b32a94dd3b6517a5b5d711d0d0" : "a48c0de3bc353efa0e4d359bde05ef24");
        *(uintptr_t *)(base + (which == 22 ? 0xda5d0f8 : 0xda20e38)) = (uintptr_t)object;
        double *d = (double *)(object + 8); d[0] = d[1] = 30;
    } else if (which == 15 || which == 16) {
        strcpy(g_mod[0].build_id, "0123456789abcdef0123456789abcdef");
        frostbite(base, object);
        *(float *)(object + 0x34) = 30; *(int32_t *)(object + 0x38) = 30;
        if (which == 16) *(uint64_t *)(object + 8) = 0;   // the cache word holds something else
    } else if (which >= 17 && which <= 21) {   // Donkey Kong Bananza's dynamic interval controller: [main+0x26cc208] app, [app] framework, [framework+0x218] controller, its floor at +0, its maximum at +4
        strcpy(g_mod[0].build_id, "e25c90c1c136638885659fd55bf8a03b");
        uint8_t *app = object + 0x100, *fw = object + 0x200, *ctl = object + 0x400;
        *(uintptr_t *)(base + 0x26cc208) = (uintptr_t)app; *(uintptr_t *)app = (uintptr_t)fw; *(uintptr_t *)(fw + 0x218) = which == 19 ? 0 : (uintptr_t)ctl;   // 19: the controller made later
        sync = (int32_t *)ctl; sync[0] = 1; sync[1] = 3;
    } else if (which >= 9 && which < 22) {   // the present interval alone (UE 4.18's nvn.SyncInterval); 12: a main the rewriter found no variable in
        strcpy(g_mod[0].build_id, "0123456789abcdef0123456789abcdef");
        if (which != 12) cvar("nvn.SyncInterval", 0x8adca10);
        *(uintptr_t *)(base + 0x8adca10 + 0x10) = which == 13 ? 0 : (uintptr_t)object;
        sync = (int32_t *)object; sync[0] = sync[1] = which == 10 ? 1 : 2;
    }
    if (which == 17) setenv("DM_FPS_TARGET", "30", 1);
    if (which == 15) { dm_mods_ready = 0; assert(dm_fps_lock_rates() == 0 && !dm_fps_lock_engine()); dm_mods_ready = 1; }   // asked before the loader relocated the modules (the launcher's panel): not latched
    if (which == 18) setenv("DM_FPS_TARGET", "0", 1);
    if (which == 20 || which == 21) { setenv("DM_FPS_TARGET", "0", 1); setenv("DM_FPS_DECOUPLE", "0", 1); setenv("DM_PRESENT_INTERVAL", "display", 1); setenv("DM_FPS_LIMIT", which == 20 ? "60" : "30", 1); g_gate_present = 0; }   // #207's start: Full game speed off, the host's tick, a pack without the gate   // PEANUTS: 20 and 21 only (22 is FC 27)
    if (which == 19) setenv("DM_FPS_TARGET", "15", 1);   // a saved cap the controller cannot hold (4 vsyncs, its maximum 3)
    if (which == 23) setenv("DM_FPS_LOCK_ROWS", "94ceae325c205c4b9d6f7235552f28fd,fps_i32,@0x4afc868,1,0,x;94ceae325c205c4b9d6f7235552f28fd,fps_i32,@0x4afc86a,1,0,x", 1);   // one malformed row: none
    if (which == 24) { setenv("DM_FPSLOCKER", "94ceae325c205c4b9d6f7235552f28fd,target_i32,@0x4afc868,1,0", 1); setenv("DM_FPS_LIMIT", "45", 1); }   // reviewed FPSLocker rows for the build go first (one method at a time): they follow the frame limit
    int engine = which != 3 && which != 12 && which != 23 && (which < 17 || which >= 22);   // PEANUTS: 22 (FC 27 1.8d.f570)   // 17-19: a floor does not fix the rate, so presentation keeps the game's interval   // a limiter the host writes: any but another build's main (3) and a main the rewriter found no Unreal variable in (12)
    if (which & 1) assert(dm_fps_lock_engine() == engine);   // the graphics layer's present cap may ask before the first present (the acquire)
    dm_fps_lock_tick();
    assert(dm_fps_lock_engine() == engine);
    assert(dm_fps_lock_unreal() == (which >= 8 && which <= 13 && which != 12));   // Unreal's variables found by name (8: the frame limit; 9 to 13: the present interval alone)
    if (which == 0) {
        assert(*unity == 60 && writes == 1);
        dm_fps_lock_tick(); assert(writes == 1);
        *unity = 30; dm_fps_lock_tick(); assert(*unity == 60 && writes == 2);
    } else if (which == 1) assert(*unity == 30 && writes == 1);
    else if (which >= 2 && which <= 5) {
        assert(writes == 0);
        assert(*unity == (which == 4 ? -1 : which == 5 ? 0 : 30));
    } else if (which == 6) {
        assert(*f == 60 && writes == 1);
        assert(dm_fps_lock_rates() == 63);   // a rate the engine paces itself: any cap
        dm_fps_target_set(45, "test"); dm_fps_lock_tick(); assert(*f == 45 && writes == 2);   // set while the game runs
        dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(*f == 30 && writes == 3);   // back to the game's own
    }
    else if (which == 7) assert(fabsf(*f - (1000.0f / 60 - 0.5f)) < 0.001f && writes == 1);
    else if (which == 8) {
        assert(f[0] == 60 && f[1] == 60 && sync[0] == 1 && sync[1] == 1 && writes == (ue_interval == 2 ? 4 : 2));
        for (int cap = 45; cap >= 40; cap -= 5) {
            dm_fps_target_set(30, "test"); dm_fps_lock_tick();
            assert(f[0] == 30 && f[1] == 30 && sync[0] == 2 && sync[1] == 2);
            dm_fps_target_set(cap, "test"); dm_fps_lock_tick();
            assert(f[0] == cap && f[1] == cap && sync[0] == 1 && sync[1] == 1);
            int before = writes; dm_fps_lock_tick(); assert(writes == before);
        }
        dm_fps_target_set(0, "test"); dm_fps_lock_tick();
        assert(f[0] == 30 && f[1] == 30 && sync[0] == ue_interval && sync[1] == ue_interval);
    }
    else if (which == 9) {
        assert(!(dm_fps_lock_rates() & (8 | 16)));   // no Unreal rate variable, only an interval
        assert(sync[0] == 1 && sync[1] == 1 && writes == 2);
        dm_fps_lock_tick(); assert(writes == 2);
        sync[0] = sync[1] = 2; dm_fps_lock_tick();
        assert(sync[0] == 1 && sync[1] == 1 && writes == 4);
        dm_fps_target_set(30, "test"); dm_fps_lock_tick();
        dm_fps_target_set(45, "test"); dm_fps_lock_tick();
        assert(sync[0] == 2 && sync[1] == 2 && writes == 6);   // no rate variable to pace 45
    } else if (which == 10) assert(sync[0] == 2 && sync[1] == 2 && writes == 2);
    else if (which == 14 || which == 22) { double *d = (double *)(object + 8); assert(d[0] == 60 && d[1] == 60 && writes == 2); }   // PEANUTS: 22
    else if (which == 23) assert(*unity == 30 && writes == 0 && dm_fps_lock_rates() == 0);   // no engine row
    else if (which == 24) assert(*unity == 45 && writes == 1 && dm_fps_lock_rates() == 63);   // the frame limit's 45, not the cap's 60: the fps_lock row stays the engine's (presentation, the caps offered) but writes nothing
    else if (which == 15) {
        assert(*(float *)(object + 0x34) == 60 && *(int32_t *)(object + 0x38) == 60 && writes == 2);
        dm_fps_lock_tick(); assert(writes == 2);
        *(int32_t *)(object + 0x38) = 30; dm_fps_lock_tick(); assert(*(int32_t *)(object + 0x38) == 60 && writes == 3);
    } else if (which == 16) assert(*(float *)(object + 0x34) == 30 && *(int32_t *)(object + 0x38) == 30 && writes == 0);
    else if (which == 13) {
        assert(sync[0] == 2 && sync[1] == 2 && writes == 0);
        *(uintptr_t *)(base + 0x8adca10 + 0x10) = (uintptr_t)object;
        dm_fps_lock_tick();
        assert(sync[0] == 1 && sync[1] == 1 && writes == 2);
    }
    else if (which == 17) {
        assert(sync[0] == 2 && sync[1] == 3 && writes == 1);   // the floor alone: the game may still go to 3
        assert(dm_fps_lock_rates() == (2 | 4 | 32));   // 20, 30, 60: whole vsyncs only, and no more than the controller's maximum of 3 (15 would need 4)
        dm_fps_target_set(40, "test"); dm_fps_lock_tick(); assert(sync[0] == 2 && writes == 1);   // 40 is no whole vsync: left alone
        dm_fps_target_set(20, "test"); dm_fps_lock_tick(); assert(sync[0] == 3 && writes == 2);
        dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(sync[0] == 1 && writes == 3);   // back to the game's own floor
        dm_fps_lock_tick(); assert(writes == 3);
        dm_fps_target_set(33, "test"); assert(dm_fps_target() == 0);   // not a cap: unchanged
    } else if (which == 18) {
        assert(sync[0] == 1 && writes == 0);   // the game's own at start: nothing written, nothing to restore
        dm_fps_target_set(30, "test"); dm_fps_lock_tick(); assert(sync[0] == 2 && writes == 1);
        dm_fps_target_set(60, "test"); dm_fps_lock_tick(); assert(sync[0] == 1 && writes == 2);
    } else if (which == 20) {   // the pin from the floor row when the pack has no OBS_SEAD_RATE gate: interval 1 held at start, decoupling off, the limit at 60
        assert(writes == 1 && sync[0] == 1 && sync[1] == 1);
        sync[1] = 3; dm_fps_lock_tick(); assert(sync[1] == 1);   // the game raises its longest again: held at every frame
        dm_fps_target_set(30, "test"); sync[1] = 3; dm_fps_lock_tick(); assert(sync[1] == 3);   // a cap: free
        dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(sync[1] == 1);
        g_gate_present = 1; sync[1] = 3; dm_fps_lock_tick(); assert(sync[1] == 3);   // the gate present: it holds the pin, not the tick
    } else if (which == 21) {   // a 30 fps limit with decoupling off: the game's own 60 / interval, free
        assert(writes == 0 && sync[1] == 3);
    } else if (which == 19) {
        uint8_t *fw = object + 0x200;
        assert(writes == 0 && dm_fps_target() == 15);   // no controller yet: its maximum is unknown, the cap waits
        assert(dm_fps_lock_rates() == (1 | 2 | 4 | 32));   // offered by kind until the maximum can be read
        *(uintptr_t *)(fw + 0x218) = (uintptr_t)(object + 0x400);
        dm_fps_lock_tick(); assert(sync[0] == 1 && sync[1] == 3 && writes == 0 && dm_fps_target() == 0);   // the start cap becomes the game's own; nothing written
        assert(dm_fps_lock_rates() == (2 | 4 | 32));   // 15 is not offered
        dm_fps_lock_tick(); assert(sync[0] == 1 && writes == 0);
        dm_fps_target_set(15, "test"); dm_fps_lock_tick(); dm_fps_lock_tick(); assert(sync[0] == 1 && writes == 0);   // set while running (DM_CTL): still never above the maximum
        dm_fps_target_set(30, "test"); dm_fps_lock_tick(); assert(sync[0] == 2 && writes == 1);   // another cap still applies
        dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(sync[0] == 1 && writes == 2);
    }
    else assert(sync[0] == 2 && sync[1] == 2 && writes == 0);
    munmap(base, len);
}

// sead's frame-rate controller gate (sead_rate): the rate the sdiv yields is the measured one, the steps add up to the time that passed, 10..60
static struct timespec at(double s) { struct timespec t = { (time_t)s, (long)((s - (time_t)s) * 1e9) }; return t; }
static double run(double fps, int frames, int *lo, int *hi) {   // frames at a steady fps through the gate (dividend w8, divisor w21, controller x20): game seconds stepped
    uint64_t r[30] = {0}; double game = 0, t = 1000; *lo = 1000; *hi = 0;
    memset(&g_sr, 0, sizeof g_sr);
    for (int i = 0; i <= frames; i++, t += 1.0 / fps) {
        r[8] = 60; r[21] = i % 3 + 1; r[20] = 0x1234000;   // the controller's own 60 and an interval of 1 to 3
        atomic_fetch_add(&g_presents, 1);
        sead_rate_at(r, 8 | 21 << 5 | 20 << 10, at(t));
        int32_t q = (int32_t)r[8] / (int32_t)r[21];   // the sdiv
        if (!i) { assert(q == 60 / (int)r[21]); continue; }   // the first frame keeps the game's own
        assert(q * (int32_t)r[21] == (int32_t)r[8] && g_sr.ctl == 0x1234000);
        game += 1.0 / q; if (q < *lo) *lo = q; if (q > *hi) *hi = q;
    }
    return game;
}
static void sead_rate_check(void) {
    int lo, hi;
    for (double fps = 10; fps <= 60; fps += 0.7) {   // 10 to 60 at awkward rates: the game's time follows real time within one frame's step
        double game = run(fps, 600, &lo, &hi), wall = 600 / fps;
        assert(fabs(game - wall) < 1.0 / 60 + 1e-9 && lo >= 10 && hi <= 60 && hi - lo <= 1);
    }
    double g = run(20, 400, &lo, &hi); assert(lo == 20 && hi == 20 && fabs(g - 20) < 1e-6);   // a 20 fps limit: 20 every frame
    g = run(30, 300, &lo, &hi); assert(lo == 30 && hi == 30);
    g = run(5, 50, &lo, &hi); assert(lo == 10 && hi == 10 && fabs(g - 5) < 1e-6);   // below the floor: 10, the game at half speed (as on the Switch), no catching up
    g = run(120, 240, &lo, &hi); assert(lo == 60 && hi == 60);   // above the cap: 60
    uint64_t r[30] = {0}; r[8] = 60; r[21] = 0; memset(&g_sr, 0, sizeof g_sr);   // no interval (0): the game's own division, untouched
    sead_rate_at(r, 8 | 21 << 5 | 20 << 10, at(1)); atomic_fetch_add(&g_presents, 1); sead_rate_at(r, 8 | 21 << 5 | 20 << 10, at(1.05)); assert(r[8] == 60);
    r[21] = 1; atomic_fetch_add(&g_presents, 2); sead_rate_at(r, 8 | 21 << 5 | 20 << 10, at(1.15)); assert(r[8] == 20);   // two presents in 0.1 s since the last call: 20 fps, not 10
    assert(g_sead_gate == sead_rate);   // the callback the gate number reaches
    // On and off: DM_FPS_DECOUPLE=0 at start, then the in-game panel live (nxhost_fps_decouple_set); off leaves the dividend at 60
    const int P = 8 | 21 << 5 | 20 << 10;
    setenv("DM_FPS_DECOUPLE", "0", 1); assert(!sead_rate_on()); memset(&g_sr, 0, sizeof g_sr);
    r[20] = 0x1234000; r[8] = 60; r[21] = 2; atomic_fetch_add(&g_presents, 1); sead_rate_gate(r, P, at(2)); atomic_fetch_add(&g_presents, 1); sead_rate_gate(r, P, at(2.05)); assert(r[8] == 60);
    nxhost_fps_decouple_set(1); assert(sead_rate_on());
    atomic_fetch_add(&g_presents, 1); sead_rate_gate(r, P, at(2.10)); assert(r[8] == 60);   // the first frame on: a fresh measurement, the game's own
    atomic_fetch_add(&g_presents, 1); sead_rate_gate(r, P, at(2.15)); assert(r[8] == 40);   // 20 fps at interval 2: 40 / 2
    nxhost_fps_decouple_set(0); r[8] = 60; atomic_fetch_add(&g_presents, 1); sead_rate_gate(r, P, at(2.20)); assert(r[8] == 60 && !g_sr.last.tv_sec);
    unsetenv("DM_FPS_DECOUPLE");
    // The pin (#207): on the host's tick with no cap, the longest interval is held at 1 with decoupling off as well as on (off released it in 0.2.9: 2x speed phases at interval 2);
    // a cap leaves it free; a frame limit below 60 leaves it free only with decoupling off (on, the measured rate is the step)
    int t0 = atomic_load(&g_target), l0 = atomic_load(&g_fps_limit);
    setenv("DM_PRESENT_INTERVAL", "display", 1); g_sead_display = -1; atomic_store(&g_target, 0); atomic_store(&g_fps_limit, 0);
    assert(sead_pin_wanted(0) && sead_pin_wanted(1));   // display, no cap, no limit: held, decoupling off or on
    atomic_store(&g_fps_limit, 60); assert(sead_pin_wanted(0) && sead_pin_wanted(1));
    atomic_store(&g_fps_limit, 30); assert(!sead_pin_wanted(0) && sead_pin_wanted(1));   // a 30 fps host, decoupling off: the game's own 60 / interval at its longer interval
    atomic_store(&g_fps_limit, 0); atomic_store(&g_target, 30); assert(!sead_pin_wanted(0) && !sead_pin_wanted(1));   // a cap: the cap's interval is the step
    atomic_store(&g_target, 0);
    setenv("DM_PRESENT_INTERVAL", "game", 1); g_sead_display = -1; assert(!sead_pin_wanted(0) && !sead_pin_wanted(1));   // the game's interval paces the presents: free
    g_sead_display = -1; atomic_store(&g_target, t0); atomic_store(&g_fps_limit, l0);
}

// The frame limit on a main with a frame step (Ocarina of Time's profile: fps_target 60, fps_limit 30): the limit becomes the step's cap in whole vsyncs (dm_fps_step_fold)
static float step_page(const uint8_t *page) { float f; memcpy(&f, page, sizeof f); return f; }
static void step_check(void) {
    static uint8_t page[0x40]; dm_fps_state = page;
    setenv("DM_FPS_TARGET", "60", 1); setenv("DM_FPS_LIMIT", "30", 1);
    dm_fps_step_fold();
    assert(step_page(page) == 30 && dm_fps_limit_step() == 30 && nxhost_fps_limit_get() == 30);   // 2 vsyncs a frame; the limiter does not wait as well
    nxhost_fps_limit_set(45); assert(step_page(page) == 30 && dm_fps_limit_step() == 30 && nxhost_fps_limit_get() == 30);   // between whole-vsync rates: the one below
    nxhost_fps_limit_set(40); assert(step_page(page) == 30 && dm_fps_limit_step() == 30);
    nxhost_fps_limit_set(20); assert(step_page(page) == 30 && dm_fps_limit_step() == 20 && nxhost_fps_limit_get() == 20);   // the stubs see 30; the host holds 3 vsyncs
    nxhost_fps_limit_set(15); assert(step_page(page) == 60 && dm_fps_limit_step() == 0 && nxhost_fps_limit_get() == 15);   // below 20: the limiter waits, the step keeps the cap
    nxhost_fps_limit_set(0); assert(step_page(page) == 60 && dm_fps_limit_step() == 0 && nxhost_fps_limit_get() == 0);   // no limit: the cap
    dm_fps_target_set(30, "test"); assert(step_page(page) == 30);
    dm_fps_target_set(0, "test"); assert(step_page(page) == 0);   // the game's own logic
    nxhost_fps_limit_set(30); assert(step_page(page) == 30 && dm_fps_limit_step() == 30);   // the limit alone drives the step
    nxhost_fps_limit_set(60); assert(step_page(page) == 60 && dm_fps_limit_step() == 60);
    // PEANUTS: An elapsed-time step must preserve a fractional-vsync rate.
    uint32_t elapsed = 1;
    memcpy(page + 0x3c, &elapsed, sizeof elapsed);
    nxhost_fps_limit_set(120); assert(step_page(page) == 120 && dm_fps_limit_step() == 0 && nxhost_fps_limit_get() == 120);
    nxhost_fps_limit_set(45); assert(step_page(page) == 45 && dm_fps_limit_step() == 0 && nxhost_fps_limit_get() == 45);
    dm_fps_state = NULL; nxhost_fps_limit_set(30); assert(dm_fps_limit_step() == 0 && nxhost_fps_limit_get() == 30);   // no frame step: the limiter alone
}

// PEANUTS: limit_raw under the thermal cap: a limit above 30 holds 30 while it holds (the limiter's rate, nxhost_fps_limit_get, as for FPSLocker rows); 30 or less and
// no limit stay; the cap is asked whatever the limit (so its 30 calm seconds count at a limit of 30, and a limit raised after it is not held); a frame step holds 30 too
static void thermal_check(void) {
    dm_fps_state = NULL; g_hot = 0;
    nxhost_fps_limit_set(60); assert(nxhost_fps_limit_get() == 60);
    g_hot = 1; assert(nxhost_fps_limit_get() == 30);   // held for heat
    nxhost_fps_limit_set(45); assert(nxhost_fps_limit_get() == 30);
    nxhost_fps_limit_set(120); assert(nxhost_fps_limit_get() == 30);
    nxhost_fps_limit_set(20); assert(nxhost_fps_limit_get() == 20);   // below 30: as chosen
    int calls = g_hot_calls;
    nxhost_fps_limit_set(30); assert(nxhost_fps_limit_get() == 30 && g_hot_calls > calls);   // at 30 the cap is still asked, so its recovery goes on
    nxhost_fps_limit_set(0); calls = g_hot_calls; assert(nxhost_fps_limit_get() == 0 && g_hot_calls > calls);   // no limit: the game's own rate
    g_hot = 0; nxhost_fps_limit_set(60); assert(nxhost_fps_limit_get() == 60);   // cooled while at 30 or none: raised at once
    g_hot = 1; assert(nxhost_fps_limit_get() == 30);
    g_hot = 0; assert(nxhost_fps_limit_get() == 60);   // the hold ends with the cap
    static uint8_t page[0x40]; dm_fps_state = page; setenv("DM_FPS_TARGET", "60", 1);
    nxhost_fps_limit_set(60); assert(dm_fps_limit_step() == 60);
    g_hot = 1; assert(dm_fps_limit_step() == 30 && nxhost_fps_limit_get() == 30);   // a frame step: 2 vsyncs
    g_hot = 0; assert(dm_fps_limit_step() == 60);
    dm_fps_state = NULL;
}

static void limit_state_check(void) {
    uint32_t selected = 0;
    dm_fps_limit_state = &selected;
    setenv("DM_FPS_LIMIT", "30", 1);
    dm_fps_step_fold();
    assert(selected == 30 && !dm_fps_limit_step() && nxhost_fps_limit_get() == 30);
    nxhost_fps_limit_set(60);
    assert(selected == 60 && !dm_fps_limit_step() && nxhost_fps_limit_get() == 60);
    g_hot = 1;
    assert(selected == 60 && nxhost_fps_limit_get() == 30);   // not a user-selected 30
    g_hot = 0;
    nxhost_fps_limit_set(30);
    assert(selected == 30 && !dm_fps_limit_step() && nxhost_fps_limit_get() == 30);
    nxhost_fps_limit_set(0);
    assert(selected == 0 && !dm_fps_limit_step() && nxhost_fps_limit_get() == 0);
    dm_fps_limit_state = NULL;
}

// Loading screens without a frame limit (DM_FAST_LOADS; peanuts-docs/reference/frame-rate.md, Loading screens last three times as long): 27 draws a frame and
// files read are Xenoblade Chronicles 3's loading screen, 1,300 draws its field
static uint64_t g_draws, g_read;   // g_read: bytes
void mtl_stats(uint64_t *passes, uint64_t *draws) { (void)passes; *draws = g_draws; }
void dm_fs_time(uint64_t *open_ns, uint64_t *read_ns, uint64_t *read_bytes) { (void)open_ns; (void)read_ns; *read_bytes = g_read; }
static void presents(int n, int d) { while (n--) { g_draws += (uint64_t)d; g_read += 2 << 20; load_tick(); } }
static void fast_loads_check(const char *mode) {
    static uint8_t page[0x1000];
    int all = !strcmp(mode, "1"), on = strcmp(mode, "0") != 0;
    setenv("DM_FAST_LOADS", mode, 1); setenv("DM_FPS_LIMIT", "30", 1);
    presents(60, 1300); assert(!dm_load_free() && nxhost_fps_limit_get() == 30);
    presents(20, 27); assert(dm_load_free() == all && nxhost_fps_limit_get() == (on ? 60 : 30));
    g_hot = 1; presents(1, 27); assert(!dm_load_free() && nxhost_fps_limit_get() == 30);   // the phone is too hot
    g_hot = 0; presents(1, 27); assert(dm_load_free() == all);
    dm_fps_target_set(30, "test"); presents(1, 27); assert(!dm_load_free());   // the player's present cap
    dm_fps_target_set(0, "test"); presents(1, 27); assert(dm_load_free() == all);
    // A frame step gives a frame whole vsyncs of game time: 500 frames a second would run the game eight times too fast. With no frame limit too
    dm_fps_state = page; presents(1, 27); assert(!dm_load_free() && dm_fps_limit_step() == (on ? 60 : 30));
    nxhost_fps_limit_set(0); presents(1, 27); assert(!dm_load_free());
    dm_fps_state = NULL; nxhost_fps_limit_set(120); presents(1, 27); assert(dm_load_free() == all && nxhost_fps_limit_get() == 120);
    nxhost_fps_limit_set(30); presents(1, 1300); assert(!dm_load_free() && nxhost_fps_limit_get() == 30);   // the field's first frame
}

// A framework's fixed steps per frame (steps_tick): the cap is the steps a frame through its mode, the game's own mode comes back, the frame limit folds in, presentation follows the game
static void steps_check(int which) {
    size_t len = 0x200000; uint8_t *base = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(base != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = base; strcpy(g_mod[0].build_id, which == 2 ? "5eb5eb5eb5eb5eb5eb5eb5eb5eb5eb5f" : "5eb5eb5eb5eb5eb5eb5eb5eb5eb5eb5e");
    static uint8_t holder[0x10], fw[0x300]; int32_t *mode = (int32_t *)(fw + 0x210), *count = (int32_t *)(fw + 0x214);
    setenv("DM_FPS_LIMIT", "0", 1); setenv("DM_FPS_TARGET", which == 1 ? "15" : "30", 1); writes = 0;
    if (which == 2) { dm_fps_lock_tick(); assert(dm_fps_lock_rates() == 0 && !dm_fps_lock_floor() && dm_fps_limit_step() == 0); return; }   // another build: no row
    dm_fps_lock_tick(); assert(writes == 0);   // the framework not made yet
    *(uintptr_t *)(base + 0x100000) = (uintptr_t)holder; *(uintptr_t *)(holder + 8) = (uintptr_t)fw; *mode = 0; *count = 1;
    assert(dm_fps_lock_rates() == (2 | 4 | 32) && !dm_fps_lock_engine() && dm_fps_lock_floor());   // 20, 30, 60 (no more than 3 steps); the game's own interval stays
    if (which == 1) { dm_fps_lock_tick(); dm_fps_lock_tick(); assert(dm_fps_target() == 0 && *mode == 0 && writes == 0); return; }   // 15 at start: not held, the game's own
    dm_fps_lock_tick(); assert(*mode == 2 && *count == 1 && writes == 1);   // 30: the game's own two-step mode (its pick writes the 2)
    dm_fps_lock_tick(); assert(writes == 1);
    *mode = 1; dm_fps_lock_tick(); assert(*mode == 2 && writes == 2);   // the game set its own (a scene's setup): the cap goes in again
    dm_fps_target_set(20, "test"); dm_fps_lock_tick(); assert(*mode == STEPS_HOLD && *count == 3 && writes == 4);   // 20: 3 steps, held
    dm_fps_lock_tick(); assert(writes == 4);
    dm_fps_target_set(60, "test"); dm_fps_lock_tick(); assert(*mode == 1 && writes == 5);   // 60: the game's own mode, the one it set last
    dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(*mode == 1 && writes == 5);
    // The game's own 30 fps mode (three or four players): nothing to write at 30, and it comes back after 20
    *mode = 2; *count = 2; dm_fps_target_set(30, "test"); dm_fps_lock_tick(); assert(*mode == 2 && writes == 5);
    dm_fps_target_set(20, "test"); dm_fps_lock_tick(); assert(*mode == STEPS_HOLD && *count == 3 && writes == 7);
    dm_fps_target_set(30, "test"); dm_fps_lock_tick(); assert(*mode == 2 && writes == 8);   // 20 → 30: the host's mode stays the host's
    dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(*mode == 2 && writes == 9);
    // The frame limit (DM_FPS_LIMIT, the panel's limit) is held the same way, in whole vsyncs, and the limiter does not wait as well
    *mode = 0; *count = 1;
    nxhost_fps_limit_set(30); assert(dm_fps_limit_step() == 30 && nxhost_fps_limit_get() == 30); dm_fps_lock_tick(); assert(*mode == 2 && writes == 10);
    nxhost_fps_limit_set(45); assert(dm_fps_limit_step() == 30); dm_fps_lock_tick(); assert(*mode == 2 && writes == 10);
    dm_fps_target_set(20, "test"); dm_fps_lock_tick(); assert(*mode == STEPS_HOLD && *count == 3);   // the lower of the cap and the limit
    nxhost_fps_limit_set(0); dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(*mode == 0 && dm_fps_limit_step() == 0);
    // Hold 60 fps: one step a frame where the game's own mode is 0 (it would drop to 2 steps after a long frame); the game's own 30 fps form (2) stays; off gives 0 back
    int w = writes;
    nxhost_fps_hold60_set(1); dm_fps_lock_tick(); assert(*mode == 1 && writes == w + 1);
    dm_fps_lock_tick(); assert(writes == w + 1);
    dm_fps_target_set(30, "test"); dm_fps_lock_tick(); assert(*mode == 2);   // a cap of 30 still wins
    dm_fps_target_set(60, "test"); dm_fps_lock_tick(); assert(*mode == 1);   // back to 60: held again (the game's own was 0)
    *mode = 2; dm_fps_lock_tick(); assert(*mode == 2);   // the game picks its own 30 fps form (three or four players): left as it is
    *mode = 0; dm_fps_lock_tick(); assert(*mode == 1);   // and back to its 0: held again
    nxhost_fps_hold60_set(0); dm_fps_lock_tick(); assert(*mode == 0);   // off: the game's own 0
    munmap(base, len);
}

// 3DECKER-NX: NetherRealm's forced frame rate mode (nrs_tick): the byte at main+0x9aec2cc with the four request words after it, the step count's code that reads it, the online byte
// behind [main+0x9af7078] and Unreal's present interval. 0: the cap of 30 and back; 1: another word in the code; 2: no online row; 3: another build
#define NRS_BUILD "0b1d0b1d0b1d0b1d0b1d0b1d0b1d0b1d"
#define NRS_MODE_ROW NRS_BUILD ",nrs_mode_u8,@0x9aec2cc,1,18989116,NetherRealm frame rate mode"
#define NRS_ONLINE_ROW NRS_BUILD ",nrs_online_u8,0x9af7078/0xa20,1,0,NetherRealm online play"
static void nrs_check(int which) {
    size_t len = 0xb000000; uint8_t *b = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(b != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = b; strcpy(g_mod[0].build_id, which == 3 ? "0b1d0b1d0b1d0b1d0b1d0b1d0b1d0b1e" : NRS_BUILD);
    setenv("DM_FPS_LOCK_ROWS", which == 2 ? NRS_MODE_ROW : NRS_MODE_ROW ";" NRS_ONLINE_ROW, 1); setenv("DM_FPS_LIMIT", "0", 1); setenv("DM_FPS_TARGET", "30", 1);
    uint32_t *code = (uint32_t *)(b + 0x121c03c);   // adrp x8 / ldrb w8, [x8, #0x2cc] and, 12 words on, fmov s1, s2 / and / cmp / fcsel
    code[0] = 0x90044688; code[1] = 0x394b3108; code[12] = 0x1e2e1001; code[13] = 0x1e201002; code[14] = which == 1 ? 0x121f1909 : 0x121f1908; code[15] = 0x7100091f; code[16] = 0x1e210c42;
    static uint8_t object[0xa30]; int32_t itv[2] = {1, 1}; cvar("rhi.SyncInterval", 0xa000000); *(uintptr_t *)(b + 0xa000010) = (uintptr_t)itv;
    uint8_t *mode = b + 0x9aec2cc, *online = object + 0xa20; uint32_t *ask = (uint32_t *)(b + 0x9aec2d0); writes = 0;
    if (which) {   // no forced mode: Unreal's interval at the cap, as before the rows
        ask[0] = 1; *(uintptr_t *)(b + 0x9af7078) = (uintptr_t)object;
        dm_fps_lock_tick(); assert(*mode == 0 && itv[0] == 2 && itv[1] == 2 && writes == 2 && dm_fps_lock_engine() && !dm_fps_lock_floor());
        ask[2] = 1; dm_fps_target_set(60, "test"); dm_fps_lock_tick(); assert(itv[0] == 1 && itv[1] == 1 && !dm_fps_lock_scene());   // the words of no known controller: the cap's interval, as ever
        munmap(b, len); return;
    }
    assert(!dm_fps_lock_engine() && dm_fps_lock_floor() && dm_fps_lock_unreal());   // presentation follows the game's own interval at 30
    dm_fps_lock_tick(); assert(*mode == 0 && writes == 0);   // boot: no object, no mode asked for
    *(uintptr_t *)(b + 0x9af7078) = (uintptr_t)object; dm_fps_lock_tick(); assert(*mode == 0 && writes == 0);
    ask[0] = 0x800; dm_fps_lock_tick(); assert(*mode == 0 && writes == 0);   // a bit the game's readers do not test
    ask[0] = 1; dm_fps_lock_tick(); assert(*mode == 3 && itv[0] == 2 && itv[1] == 2 && writes == 3 && ask[0] == 1);   // the fight's own 60 fps request stays under it
    ask[0] = 0; dm_fps_lock_tick(); assert(*mode == 3 && writes == 3);   // between two requests: still in
    ask[2] = 1; dm_fps_lock_tick(); assert(*mode == 3 && writes == 3);   // a scene of the game's own 30 fps: the same mode
    *online = 1; dm_fps_lock_tick(); assert(*mode == 0 && writes == 4);   // online play: the game's own pick
    itv[0] = itv[1] = 1; dm_fps_lock_tick(); assert(*mode == 0 && itv[0] == 1 && writes == 4);   // and its own interval
    *online = 0; dm_fps_lock_tick(); assert(*mode == 3 && itv[0] == 2 && writes == 7);
    #define AT(m, i, s) (*mode == (m) && itv[0] == (i) && itv[1] == (i) && dm_fps_lock_scene() == (s))
    ask[2] = 0; dm_fps_lock_tick(); assert(AT(3, 2, 0) && writes == 7);   // at 30: fight, scene, fight: the forced mode and interval 2 throughout, nothing written
    ask[2] = 1; dm_fps_lock_tick(); assert(AT(3, 2, 0) && writes == 7);
    ask[2] = 0; dm_fps_lock_tick(); assert(AT(3, 2, 0) && writes == 7);
    dm_fps_target_set(60, "test"); assert(dm_fps_lock_engine()); ask[0] = 1; dm_fps_lock_tick(); assert(AT(0, 1, 0) && writes == 10);   // a fight at 60: as without the rows
    dm_fps_lock_tick(); assert(AT(0, 1, 0) && writes == 10);
    ask[2] = 4; dm_fps_lock_tick(); assert(AT(0, 2, 1) && writes == 12);   // a scene over the fight's own request: 1/30 s a frame, so interval 2
    itv[0] = itv[1] = 2; dm_fps_lock_tick(); assert(AT(0, 2, 1) && writes == 12);   // the game's own 2 stays
    ask[2] = 0; itv[0] = itv[1] = 2; dm_fps_lock_tick(); assert(AT(0, 1, 0) && writes == 14);   // and the fight again
    ask[1] = 1; dm_fps_lock_tick(); assert(AT(0, 2, 1)); ask[1] = 0; dm_fps_lock_tick(); assert(AT(0, 1, 0));   // its paused 30 fps mode
    ask[2] = 0x800; dm_fps_lock_tick(); assert(AT(0, 1, 0));   // a bit the game's readers do not test
    ask[2] = 1; ask[3] = 1; dm_fps_lock_tick(); assert(AT(0, 1, 0)); ask[3] = 0;   // its unlocked mode goes before the scene's
    *mode = 1; dm_fps_lock_tick(); assert(AT(1, 1, 0)); *mode = 0;   // a mode the game forces itself goes before every request
    *online = 1; dm_fps_lock_tick(); assert(AT(0, 2, 1)); *online = 0;   // online play too: it is the game's own pick
    dm_fps_target_set(30, "test"); dm_fps_lock_tick(); assert(AT(3, 2, 0));   // the cap changed in a scene, and back
    dm_fps_target_set(60, "test"); dm_fps_lock_tick(); assert(AT(0, 2, 1));
    ask[2] = 0; dm_fps_lock_tick(); assert(AT(0, 1, 0));
    #undef AT
    dm_fps_target_set(20, "test"); dm_fps_lock_tick(); assert(*mode == 0 && itv[0] == 3);   // not a rate the mode has
    dm_fps_target_set(30, "test"); dm_fps_lock_tick(); assert(*mode == 3 && itv[0] == 2);
    *mode = 1; dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(*mode == 1);   // a mode the game forced itself is never taken away
    dm_fps_target_set(30, "test"); dm_fps_lock_tick(); assert(*mode == 1);
    *mode = 0; dm_fps_lock_tick(); assert(*mode == 3);
    dm_fps_target_set(0, "test"); dm_fps_lock_tick(); assert(*mode == 0);
    munmap(b, len);
}

// 3DECKER-NX: the same in Mortal Kombat 1 1.29.0, whose step count has another shape (nrs_words) and whose 60 fps mode is a 30 fps one while the word at the byte + 0x1c is 1. Its real
// addresses; only the words the host compares. 0: the cap of 30, online play, and the 30 fps scenes at 60; 1 to 12: one word of the code changed, so nothing of it is used
#define NEW_ROWS NRS_BUILD ",nrs_mode_u8,@0xb14701c,1,26890612,NetherRealm frame rate mode;" NRS_BUILD ",nrs_online_u8,0xb156040/0x498,1,0,NetherRealm online play"
static void nrs_new_check(int which) {
    static const struct { uint8_t at; uint32_t w, flip; } code[] = {{0, 0xd004bd08, 1u << 5}, {1, 0x39407108, 1u << 10}, {28, 0xd004bd09, 1u << 5}, {29, 0x1e2e1000, 1}, {30, 0x1e201001, 1u << 13},
        {31, 0xb9403929, 1u << 10}, {32, 0x121f1908, 1u << 10}, {34, 0x7100053f, 1u << 10}, {35, 0x7a421904, 1u << 12}, {36, 0x1e200c21, 1u << 16}, {28, 0xd004bd09, 1}, {36, 0x1e200c21, 1u << 12}};
    size_t len = 0xcf88000; uint8_t *b = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(b != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = b; strcpy(g_mod[0].build_id, NRS_BUILD); setenv("DM_FPS_LOCK_ROWS", NEW_ROWS, 1); setenv("DM_FPS_LIMIT", "0", 1); setenv("DM_FPS_TARGET", "30", 1);
    for (size_t i = 0; i < sizeof code / sizeof *code; i++) ((uint32_t *)(b + 0x19a5174))[code[i].at] = code[i].w;
    if (which) ((uint32_t *)(b + 0x19a5174))[code[which - 1].at] ^= code[which - 1].flip;
    static uint8_t object[0x4a8]; int32_t itv[2] = {1, 1}; cvar("rhi.SyncInterval", 0xa000000); *(uintptr_t *)(b + 0xa000010) = (uintptr_t)itv;
    uint8_t *mode = b + 0xb14701c, *online = object + 0x498; uint32_t *ask = (uint32_t *)(mode + 4), *part = (uint32_t *)(mode + 0x1c); ask[0] = 1; *(uintptr_t *)(b + 0xb156040) = (uintptr_t)object; writes = 0;
    dm_fps_lock_tick();
    if (which) { assert(*mode == 0 && itv[0] == 2 && !dm_fps_full30()); dm_fps_target_set(60, "test"); ask[2] = 1; dm_fps_lock_tick(); assert(itv[0] == 1 && !dm_fps_lock_scene()); munmap(b, len); return; }
    assert(*mode == 3 && itv[0] == 2 && dm_fps_full30());
    for (int s = 1; s < 4; s++) { *online = (uint8_t)s; dm_fps_lock_tick(); assert(*mode == 0); *online = 0; dm_fps_lock_tick(); assert(*mode == 3); }   // any state of its rollback but none
    dm_fps_target_set(60, "test"); dm_fps_lock_tick(); assert(*mode == 0 && itv[0] == 1 && !dm_fps_lock_scene());
    ask[2] = 1; dm_fps_lock_tick(); assert(*mode == 0 && itv[0] == 2 && dm_fps_lock_scene()); ask[2] = 0; dm_fps_lock_tick(); assert(itv[0] == 1 && !dm_fps_lock_scene());   // a Fatal Blow
    *part = 1; dm_fps_lock_tick(); assert(itv[0] == 2 && dm_fps_lock_scene()); ask[3] = 1; dm_fps_lock_tick(); assert(itv[0] == 1 && !dm_fps_lock_scene()); ask[3] = 0;   // only over the 60 fps mode
    *part = 4; dm_fps_lock_tick(); assert(itv[0] == 1 && !dm_fps_lock_scene());
    munmap(b, len);
}

// 3DECKER-NX: the host's reason in Mortal Kombat 11's word of reasons (skip_tick): the word at main+0xac66ad8 and its present interval at main+0xa6e78e8, both behind the pointers the
// game's own function loads, and the online state at main+0xbe5a9a8. 0: the cap of 30 and back; 1: another word in the function; 2: the function loads another word; 3: no online
// row; 4: another build; 5: the game's thread changes its own reasons at the same time; 6: a cap of 60 only
#define SKIP_ROW NRS_BUILD ",nrs_skip_u32,@0xac66ad8,1,8787272,NetherRealm frame skipping"
#define STATE_ROW NRS_BUILD ",nrs_state_u32,@0xbe5a9a8,1,39683740,NetherRealm online state"
static void skip_game(uint32_t *word, uint32_t *itv, int on, uint32_t bits) {   // the game's own function (main+0x861548), its read and its write apart
    uint32_t old = __atomic_load_n(word, __ATOMIC_RELAXED), now = on ? old | bits : old & ~bits; __atomic_store_n(word, now, __ATOMIC_RELAXED);
    if (!old && now) __atomic_store_n(itv, 2, __ATOMIC_RELAXED); else if (old && !now) __atomic_store_n(itv, 1, __ATOMIC_RELAXED);
}
static uint32_t *g_skip_w; static _Atomic int g_skip_stop;
static void *skip_scenes(void *o) { for (int i = 0; i < 200000; i++) skip_game(g_skip_w, o, i & 1, 8); atomic_store(&g_skip_stop, 1); return NULL; }
// The line for reports (skip_say): only on a change, never two within 2 s (30 s after 200 lines), the last state always, the host's own bit left out, and nothing written
static int say_lines(char *last, size_t n, FILE *f) {
    int k = 0; char l[256]; fflush(stderr); rewind(f); last[0] = 0;
    while (fgets(l, sizeof l, f)) if (strstr(l, "30 fps reason of the game")) { k++; snprintf(last, n, "%s", l); }
    fseek(f, 0, SEEK_END); return k;
}
static void skip_say_check(void) {
    FILE *f = tmpfile(); assert(f); int err = dup(2); assert(dup2(fileno(f), 2) == 2);
    const uint64_t s = 1000000000ull; char l[256]; g_held_ns = 100 * s;
    for (int i = 0; i < 1000; i++) skip_say(0);
    int none = say_lines(l, sizeof l, f);
    g_held_ns += 5 * s; for (int i = 0; i < 1000; i++) skip_say(0x2040 | SKIP_REASON);
    int one = say_lines(l, sizeof l, f), right = !strcmp(l, "[dm] main: 30 fps reason of the game 0x2040 at 5 s\n");
    skip_say(SKIP_REASON); skip_say(8); int held = say_lines(l, sizeof l, f);   // 2 s not over
    g_held_ns += 2 * s; skip_say(8); skip_say(8); int two = say_lines(l, sizeof l, f), right2 = !strcmp(l, "[dm] main: 30 fps reason of the game 0x8 at 7 s\n");
    for (int i = 0; i < 60 * 3600; i++) { g_held_ns += s / 60; skip_say(i & 1 ? 8 : 0x40); }   // an hour of a word that changes every frame
    int many = say_lines(l, sizeof l, f);
    g_held_ns += 31 * s; skip_say(0); say_lines(l, sizeof l, f); int end = strstr(l, "game 0 at ") != NULL;
    dup2(err, 2); close(err); fclose(f); g_held_ns = 0;
    assert(none == 0 && one == 1 && right && held == 1 && two == 2 && right2); assert(many > 200 && many < 320); assert(end);
}
// Mortal Kombat 1's reason (nrs_why), and its line through the real tick: the mode in, each state of the online byte, a mode the game forces, no cap of 30; written nowhere, one line a change
static void nrs_why_check(void) {
    assert(nrs_why(60, 1, 1, 0, 0) == 0 && nrs_why(0, 0, 0, 1, 0) == 0 && nrs_why(30, 1, 1, 0, 1) == 1 && nrs_why(30, 0, 1, 0, 0) == 2 && nrs_why(30, 1, 0, 1, 0) == 3 && nrs_why(30, 1, 1, 0, 0) == 4);
    for (uint32_t s = 1; s < 256; s++) { uint32_t w = nrs_why(30, 1, 1, (uint8_t)s, 0); assert(w == 0x100 + s && !(w & SKIP_REASON)); }   // the bit skip_say leaves out is never in it
    static _Alignas(16) uint8_t m[0x100], object[0x10]; static lock_t mode, online; g_mod[0].base = m;
    mode = (lock_t){.what = "mode", .field = 0x20}; online = (lock_t){.what = "online", .ptr_off = 0x40, .field = 8}; g_nrs.mode = &mode; g_nrs.online = &online; g_nrs.part = 1; base = m;
    *(uintptr_t *)(m + 0x40) = (uintptr_t)object; FILE *f = tmpfile(); assert(f); int err = dup(2); assert(dup2(fileno(f), 2) == 2);
    const uint64_t s = 1000000000ull; char l[256], want[64]; g_held_ns = 100 * s; int bad = 0, k = 0;
    static const struct { uint8_t byte, online, ask; int target; uint32_t why; } step[] = {{0, 0, 0, 30, 2}, {0, 0, 1, 30, 1}, {3, 2, 1, 30, 0x102}, {0, 3, 1, 30, 0x103}, {0, 0, 1, 30, 1}, {1, 0, 1, 30, 4}, {0, 0, 1, 60, 0}};
    for (size_t i = 0; i < sizeof step / sizeof *step; i++) {
        m[0x20] = step[i].byte; object[8] = step[i].online; m[0x24] = step[i].ask; for (int j = 0; j < 100; j++) nrs_tick(step[i].target, "test");
        k = say_lines(l, sizeof l, f); snprintf(want, sizeof want, "of the game %#x at %d s", step[i].why, (int)i * 3); bad |= k != (int)i + 1 || !strstr(l, want); g_held_ns += 3 * s;
    }
    dup2(err, 2); close(err); fclose(f); g_held_ns = 0; assert(!bad);
}
static void skip_check(int which) {
    size_t len = 0xbe60000; uint8_t *b = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(b != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = b; strcpy(g_mod[0].build_id, which == 4 ? "0b1d0b1d0b1d0b1d0b1d0b1d0b1d0b1e" : NRS_BUILD);
    setenv("DM_FPS_LOCK_ROWS", which == 3 ? SKIP_ROW : SKIP_ROW ";" STATE_ROW, 1); setenv("DM_FPS_LIMIT", "0", 1); setenv("DM_FPS_TARGET", "30", 1);
    static const uint32_t a[] = {0xf00518d3, 0xf946a273, 0xb9400274, 0x7100001f, 0x0a210288, 0x2a010289, 0x1a890115, 0x7100029f, 0x7a400aa4, 0xb9000275},   // the game's words, branches left out
                          i[] = {0xf00518c8, 0xf9469d08, 0x320003e9, 0xb9000109}, s[] = {0xb0042ee8, 0xf9413508, 0xb9406908, 0x51000909, 0x32000108, 0x71001d1f, 0x1a9f17e8, 0x7100113f, 0x1a9f27e9, 0x2a080120};
    memcpy(b + 0x86155c, a, sizeof a); memcpy(b + 0x8615f0, i, sizeof i); memcpy(b + 0x25d869c, s, sizeof s); if (which == 1) b[0x861570]++;
    *(uintptr_t *)(b + 0xab7cd40) = (uintptr_t)b + (which == 2 ? 0xac66adc : 0xac66ad8); *(uintptr_t *)(b + 0xab7cd38) = (uintptr_t)b + 0xa6e78e8; *(uintptr_t *)(b + 0xabb5268) = (uintptr_t)b + 0xbe5a940;
    uint32_t *word = (uint32_t *)(b + 0xac66ad8), *itv = (uint32_t *)(b + 0xa6e78e8), *net = (uint32_t *)(b + 0xbe5a9a8); *itv = 2; writes = 0;
    #define AT(w, n) (dm_fps_lock_tick(), *word == (w) && *itv == (n))
    if (which >= 1 && which <= 4) { skip_game(word, itv, 1, 8); skip_game(word, itv, 0, 8); assert(AT(0, 1) && writes == 0 && dm_fps_lock_rates() == 0 && !dm_fps_full30() && !dm_fps_lock_floor()); munmap(b, len); return; }
    assert(dm_fps_lock_rates() == (4 | 32) && !dm_fps_lock_engine() && dm_fps_lock_floor());   // 30 and 60; presentation follows the game's own interval at both
    assert(dm_fps_full30()); assert(AT(0, 2) && writes == 0);   // the start: the game has set no interval yet
    if (which == 6) {   // a cap of 60 from the start: nothing is ever written, whatever the game does
        dm_fps_target_set(60, "test"); for (uint32_t r = 1; r < 0x4000; r <<= 1) { skip_game(word, itv, 1, r); assert(AT(r, 2)); skip_game(word, itv, 0, r); assert(AT(0, 1)); }
        assert(writes == 0); munmap(b, len); return;
    }
    if (which == 5) {
        skip_game(word, itv, 1, 8); skip_game(word, itv, 0, 8); g_skip_w = word; pthread_t t; assert(!pthread_create(&t, NULL, skip_scenes, itv));
        for (int n = 0; !atomic_load(&g_skip_stop); n++) { if (n % 64 == 0) dm_fps_target_set(n & 64 ? 60 : 30, "test"); dm_fps_lock_tick(); }
        pthread_join(t, NULL); dm_fps_target_set(30, "test"); assert(AT(0x208, 2)); skip_game(word, itv, 0, 8); assert(AT(0x200, 2));
        dm_fps_target_set(60, "test"); assert(AT(0, 1)); skip_game(word, itv, 1, 8); assert(AT(8, 2)); munmap(b, len); return;   // every change of the game's stayed
    }
    skip_game(word, itv, 1, 0x1000); assert(AT(0x1200, 2) && writes == 1);   // a loading screen
    skip_game(word, itv, 0, 0x1000); assert(*word == 0x200 && *itv == 2 && AT(0x200, 2) && writes == 1);   // the fight: still in, nothing written
    skip_game(word, itv, 1, 8); assert(AT(0x208, 2) && writes == 1); skip_game(word, itv, 0, 8); assert(AT(0x200, 2) && writes == 1);   // a Fatality and the fight again
    *itv = 1; assert(AT(0x200, 2) && writes == 2);
    skip_game(word, itv, 0, ~0u); assert(*word == 0 && *itv == 1 && AT(0x200, 2) && writes == 4);   // the game clears every reason
    for (uint32_t n = 2; n < 8; n++) { *net = n; assert(AT(0, 1)); *net = n & 1; assert(AT(0x200, 2)); }   // online play, its menus and its entry: the game's own; back outside it
    *net = 7; assert(AT(0, 1)); skip_game(word, itv, 1, 8); assert(AT(8, 2)); skip_game(word, itv, 0, 8); assert(AT(0, 1)); *net = 1; assert(AT(0x200, 2));
    dm_fps_target_set(60, "test"); assert(AT(0, 1) && !dm_fps_lock_engine() && !dm_fps_lock_scene());   // 60: the fight draws every step; the game keeps its own 30 fps scenes at 1/30 s itself
    *word = 0x200; assert(AT(0, 1)); *word = 0x208; *itv = 1; assert(AT(8, 2));   // the release crossed with a change of the game's: put right
    skip_game(word, itv, 0, 8); int w = writes; assert(AT(0, 1) && writes == w); dm_fps_target_set(30, "test"); assert(AT(0x200, 2));
    dm_fps_target_set(20, "test"); assert(AT(0, 1)); dm_fps_target_set(30, "test"); assert(AT(0x200, 2)); dm_fps_target_set(0, "test"); assert(AT(0, 1));   // not a rate it has; the game's own
    #undef AT
    munmap(b, len);
}

// 3DECKER-NX: an owed-steps row through the present's own path: JUMP FORCE's kind (a count, 3 at most) and Sparking! ZERO's (a rate, 2 at most) with its present interval's row. The time is the
// test's own: in the Android build the tick first sleeps to the 60 fps cap (fps_limit_wait), and on the real clock that sleep came on top of each present's own time
static void owed_present(double seconds) { g_fpw_last = g_held_ns; g_held_ns += (uint64_t)(seconds * 1e9); dm_fps_lock_tick(); }
static void owed_check(int rate) {
    #define OWED_B "1667568420912c733119f8ed92a52794"
    static uint8_t b[0x1000] __attribute__((aligned(16))); g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = b; strcpy(g_mod[0].build_id, OWED_B);
    setenv("DM_FPSLOCKER", rate ? OWED_B ",rate_owed_f32,@0x100,1,2;" OWED_B ",vsync_u32,@0x104,1,0" : OWED_B ",vsync_owed_u32,@0x100,1,3;" OWED_B ",vsync_u32,@0x104,1,0", 1); setenv("DM_FPS_LIMIT", "60", 1);
    float *f = (float *)(b + 0x100); int32_t *n = (int32_t *)(b + 0x100), *itv = (int32_t *)(b + 0x104);
    #define STEPS (rate ? (int)(60 / *f + .5f) : *n)
    g_held_ns = 1000000000000ull;
    dm_fps_lock_tick(); assert(STEPS == 1 && *itv == 1);
    for (int i = 0; i < 60; i++) { owed_present(1 / 60.); assert(STEPS == 1 && *itv == 1); }
    int most = 0; double steps = 0; for (int i = 0; i < 120; i++) { steps += STEPS; owed_present(1 / 30.); if (STEPS > most) most = STEPS; assert(*itv == 1); }
    assert(most == 2 && steps > 220 && steps <= 241);   // 30 fps at a 60 cap: two steps a frame, the interval the cap's
    owed_present(2.0); assert(STEPS == 1);   // a stall
    for (int i = 0; i < 30; i++) owed_present(1 / 30.);
    assert(STEPS == 2);
    g_online = 1; for (int i = 0; i < 30; i++) { owed_present(1 / 30.); assert(STEPS == 1); }   // online play: the cap's own steps
    g_online = 0; for (int i = 0; i < 30; i++) owed_present(1 / 30.);
    assert(STEPS == 2);
    g_movie = 1; owed_present(1 / 30.); assert(STEPS == 1); g_movie = 0;
    atomic_store(&g_fps_limit, 30); owed_present(1 / 60.); assert(STEPS == 2 && *itv == 2);   // a live cap
    atomic_store(&g_fps_limit, 60); owed_present(1 / 60.); assert(STEPS == 1 && *itv == 1);
}

// The search for Frostbite's class name stays inside the file's part of the image: the .bss after it is not read (here it cannot be)
static void check_frostbite_bss(void) {
    size_t len = 0x100000; uint8_t *base = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(base != MAP_FAILED);
    assert(!mprotect(base + 0x8000, len - 0x8000, PROT_NONE));
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = base; g_mod[0].size = len;
    g_mod[0].text_end = 0x1000; g_mod[0].ro_off = 0x4000; g_mod[0].file_image_len = 0x8000;
    fb_find(); assert(!fb.n);
    munmap(base, len);
}
// 3DECKER-NX: EA SPORTS FC 24 1.53, whose places are given by build (k_fb_got): written only once the cache word holds an object with the class's vtable
static void check_frostbite_got(int other) {
    size_t len = 0x27000000; uint8_t *base = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(base != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = base; g_mod[0].size = len; g_mod[0].text_end = 0x1000; g_mod[0].ro_off = 0x2000;
    strcpy(g_mod[0].build_id, other ? "b8d4fee18023f15cc937d3a117657910" : "a8d4fee18023f15cc937d3a117657910");
    uint64_t object[16] = {0}; uint8_t *o = (uint8_t *)object; float *max = (float *)(o + 0x34); int32_t *rate = (int32_t *)(o + 0x38); *max = 30; *rate = 30;
    fb_find(); assert(fb.n == !other); if (other) return;
    fb_tick(60, "test"); assert(!writes);   // not made yet
    *(uint64_t *)(base + 0xa5ab200) = (uint64_t)(uintptr_t)object; object[1] = (uint64_t)(uintptr_t)(base + 0xa8b5d48);
    fb_tick(60, "test"); assert(!writes && *rate == 30);   // no vtable of the class: another object
    object[0] = (uint64_t)(uintptr_t)(base + 0x9d9db38);
    fb_tick(60, "test"); assert(writes == 2 && *rate == 60 && *max == 60);
    fb_tick(60, "test"); assert(writes == 2);
    *rate = 30; fb_tick(60, "test"); assert(writes == 3 && *rate == 60);
    fb_tick(30, "test"); assert(*rate == 30 && *max == 30);
}
// 3DECKER-NX: the forms nxnative found (e47ab90020, 9a4d682b23 and, the regulator, 65b1523b76; MIT): its cases
static uint8_t *frostbite_main(int which) {
    size_t len = 0x13000000; uint8_t *base = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0); assert(base != MAP_FAILED);
    g_nmod = 1; strcpy(g_mod[0].name, "main"); g_mod[0].base = base; strcpy(g_mod[0].build_id, "0123456789abcdef0123456789abcdef");
    setenv("DM_FPS_TARGET", which == 1 ? "0" : "60", 1);
    return base;
}
static void frostbite_inline_lookup(uint32_t *t, uint32_t i, uint64_t registry) {
    adrp_add(t, i - 7, 8, registry);
    t[i - 5] = 0xb9400016u;   // another load between materializing and reading the registry slot
    t[i - 4] = 0xf9400117u;   // ldr x23, [x8]
    t[i - 3] = 0x910202f4u;   // add x20, x23, #0x80
    t[i - 2] = 0xaa1403e0u;   // mov x0, x20
    t[i - 1] = 0x94000000u;   // bl (registry lock)
    adrp_add(t, i, 10, 0x40000);
    t[i + 2] = 0xb94102e9u;   // ldr w9, [x23, #0x100]
    t[i + 3] = 0x9ac90948u;   // udiv x8, x10, x9
    t[i + 4] = 0xf9407eebu;   // ldr x11, [x23, #0xf8]
    t[i + 5] = 0x9b09a908u;   // msub x8, x8, x9, x10
    t[i + 6] = 0xf8687968u;   // ldr x8, [x11, x8, lsl #3]
}

static void check_frostbite_inline(uint8_t *base, int which) {
    uint64_t b = (uint64_t)(uintptr_t)base, ti = b + 0x40000;
    uint32_t *t = (uint32_t *)base;
    uint8_t inst[64] = {0};
    frostbite(base, inst);
    memset(t + 100, 0, 5 * sizeof *t);   // no compact registration sequence
    g_mod[0].data_off = 0x40000;
    *(uint64_t *)(base + 0x40000) = b + 0x3008;
    frostbite_inline_lookup(t, 300, 0x42000);
    if (which == 3) frostbite_inline_lookup(t, 320, 0x42008);

    uint64_t object[33] = {0}, buckets[4] = {0}, other[3] = {0}, entry[3] = {ti, (uintptr_t)inst, 0};
    *(uint64_t *)(base + 0x42000) = (uintptr_t)object;
    object[0xf8 / 8] = (uintptr_t)buckets;
    object[0x100 / 8] = 3;
    other[2] = (uintptr_t)entry;
    buckets[ti % 3] = (uintptr_t)other;   // a hash collision, followed by the typed entry
    if (which == 4) *(uint64_t *)(inst + 8) = 0;
    *(float *)(inst + 0x34) = 30;
    *(int32_t *)(inst + 0x38) = 30;

    adrp_add(t, 400, 8, 0x43000);
    t[402] = 0xf9400108u;   // ldr x8, [x8]
    t[403] = 0x5e21d800u;   // scvtf s0, s0
    t[404] = 0x1e201820u;   // fdiv s0, s1, s0
    t[405] = 0x6f01f7c1u;   // fmov v1.2d, #30.0
    t[406] = 0x3c808101u;   // stur q1, [x8, #8]
    t[407] = 0xb869691fu;   // ldr wzr, [x8, x9]
    t[408] = which == 2 ? 0xd503201fu : 0xbc296900u;   // str s0, [x8, x9], or missing step store
    double rates[] = {0, 30, 30};
    *(uint64_t *)(base + 0x43000) = (uintptr_t)rates;

    
    uint64_t made = *(uint64_t *)(base + 0x40000);
    if (which == 5) { *(uint64_t *)(base + 0x40000) = 0; assert(!dm_fps_lock_engine() && !dm_fps_lock_rates()); *(uint64_t *)(base + 0x40000) = made; }   // asked before the constructor has run: looked for again at the first present
    else assert(dm_fps_lock_engine() == (which != 2 && which != 3));
    dm_fps_lock_tick(); dm_fps_lock_tick();
    assert(dm_fps_lock_engine() == (which != 2 && which != 3));
    int simulation = which == 0 || which == 5, regulator = which == 0 || which == 4 || which == 5;
    assert(*(float *)(inst + 0x34) == (simulation ? 60 : 30) && *(int32_t *)(inst + 0x38) == (simulation ? 60 : 30));
    assert(rates[1] == (regulator ? 60 : 30) && rates[2] == rates[1]);
    assert(writes == 2 * (simulation + regulator));
}

static void check_frostbite_indirect(uint8_t *base, int which) {
    uint32_t *t = (uint32_t *)base;
    uint8_t inst[64] = {0};
    frostbite(base, inst);
    memset(t + 100, 0, 5 * sizeof *t);   // the constructor has already registered the type
    g_mod[0].data_off = 0x40000;
    *(uintptr_t *)(base + 0x40000) = (uintptr_t)(base + (which == 2 ? 0x3058 : 0x3008));
    *(uintptr_t *)(base + 0x42018) = (uintptr_t)(base + 0x40000);
    for (int i = 300; i <= 320; i += 20) {
        adrp_add(t, i, 1, 0x42018);
        t[i + 1] = 0xf9400108u;   // ldr x8, [x8]
        adrp_add(t, i + 2, 2, which == 3 && i == 320 ? 0x41008 : 0x41000);
        int j = i + 4;
        if (i == 300) t[j++] = 0xf9400100u;   // ldr x0, [x8]
        t[j++] = 0xf9400c21u;   // ldr x1, [x1, #0x18]
        t[j] = 0x94000000u;
    }
    if (which == 4) *(uintptr_t *)(inst + 8) = 0;
    *(float *)(inst + 0x34) = 30;
    *(int32_t *)(inst + 0x38) = 30;
    if (which == 1) setenv("DM_FPS_TARGET", "0", 1);
    uint64_t made = *(uint64_t *)(base + 0x40000);
    if (which == 5) { *(uint64_t *)(base + 0x40000) = 0; assert(!dm_fps_lock_engine() && !dm_fps_lock_rates()); *(uint64_t *)(base + 0x40000) = made; }   // asked before the constructor has run: looked for again at the first present
    else assert(dm_fps_lock_engine() == (which != 2 && which != 3));
    dm_fps_lock_tick(); dm_fps_lock_tick();
    assert(dm_fps_lock_engine() == (which != 2 && which != 3));
    int want = which == 0 || which == 5 ? 60 : 30;
    assert(*(float *)(inst + 0x34) == want && *(int32_t *)(inst + 0x38) == want);
    assert(writes == (which == 0 || which == 5 ? 2 : 0));
}

// The frame regulator of EA SPORTS FC 27 and FC 26, found by the code that sets it: {30.0, 30.0} at +8 behind a global, after a test of GameRenderSettings.Enable. 0: found; 1: two
// globals; 2: no such test before the store; 3: the profile's row names it already
static void check_frostbite_regulator(int which) {
    uint8_t *base = frostbite_main(0), inst[64] = {0}; uint32_t *t = (uint32_t *)base; uint64_t b = (uint64_t)(uintptr_t)base;
    if (which == 3) setenv("DM_FPS_LOCK_ROWS", "0123456789abcdef0123456789abcdef,fps_f64,0x43000/0x8,2,0,the profile's", 1);
    frostbite(base, inst); *(float *)(inst + 0x34) = 30; *(int32_t *)(inst + 0x38) = 30;
    memcpy(base + 0x2080, "\0GameRenderSettings\0Enable", 27);
    *(uint64_t *)(base + 0x3200) = b + 0x2081; *(uint64_t *)(base + 0x3240) = b + 0x3300;
    *(uint64_t *)(base + 0x3300) = b + 0x2094; *(uint32_t *)(base + 0x3310) = 0x5a;
    for (int k = 0; k < 2; k++) {
        uint32_t *c = t + 400 + 40 * k;
        c[0] = which == 2 ? 0xd503201fu : 0x39400000u | 0x5au << 10 | 9 << 5 | 8;   // ldrb w8, [x9, #0x5a]
        c[1] = 0x6f01f7c0u;   // fmov v0.2d, #30.0
        uint32_t pc = (uint32_t)((uint8_t *)(c + 2) - base); int64_t pg = ((which == 1 && k ? 0x44000 : 0x43000) - (int64_t)(pc & ~0xfffu)) >> 12;
        c[2] = 0x90000000u | (uint32_t)(pg & 3) << 29 | (uint32_t)((pg >> 2) & 0x7ffff) << 5 | 10;   // adrp x10
        c[3] = 0xf9400000u | 10 << 5 | 10;   // ldr x10, [x10]
        c[4] = 0x3c808000u | 10 << 5;   // stur q0, [x10, #8]
    }
    double rates[] = {0, 30, 30}; *(uint64_t *)(base + 0x43000) = (uintptr_t)rates; *(uint64_t *)(base + 0x44000) = (uintptr_t)rates;
    dm_fps_lock_tick(); dm_fps_lock_tick();
    assert(*(float *)(inst + 0x34) == 60 && *(int32_t *)(inst + 0x38) == 60);   // the simulation in every case
    int on = which == 0 || which == 3;
    assert(rates[1] == (on ? 60 : 30) && rates[2] == rates[1] && writes == 2 + 2 * on && nrow == on);
}
int main(void) {
    for (int i = 0; i < 2; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { check_frostbite_got(i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // 3DECKER-NX
    { pid_t bss = fork(); assert(bss >= 0); if (!bss) { check_frostbite_bss(); _exit(0); }
      int st; assert(waitpid(bss, &st, 0) == bss && WIFEXITED(st) && WEXITSTATUS(st) == 0); }
    // These synthetic games use their own interval unless the case requests display pacing. A display-paced build
    // would otherwise cache its initial target in sead_rate_check before the child processes set DM_FPS_TARGET.
    setenv("DM_PRESENT_INTERVAL", "game", 1);
    setenv("DM_FPS_LIMIT", "0", 1);   // nor a frame limit of the profile this is built with (GAME); a case that wants one sets it
    for (int i = 0; i < 3; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { steps_check(i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }
    for (int i = 0; i < 4; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { nrs_check(i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }
    for (int i = 0; i < 13; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { nrs_new_check(i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }
    { pid_t p = fork(); assert(p >= 0); if (!p) { skip_say_check(); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // 3DECKER-NX
    { pid_t p = fork(); assert(p >= 0); if (!p) { nrs_why_check(); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // 3DECKER-NX
    for (int i = 0; i < 7; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { skip_check(i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // 3DECKER-NX
    for (int i = 0; i < 2; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { owed_check(i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // 3DECKER-NX
    sead_rate_check();
    { pid_t p = fork(); assert(p >= 0); if (!p) { thermal_check(); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // PEANUTS: thermal_check
    { pid_t p = fork(); assert(p >= 0); if (!p) { step_check(); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }
    { pid_t p = fork(); assert(p >= 0); if (!p) { limit_state_check(); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }
    for (int i = 0; i < 3; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { fast_loads_check((const char *const[]){"0", "1", "60"}[i]); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }
    for (int i = 0; i < 6; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { check_frostbite_indirect(frostbite_main(i), i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // 3DECKER-NX
    for (int i = 0; i < 6; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { check_frostbite_inline(frostbite_main(i), i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // 3DECKER-NX
    for (int i = 0; i < 4; i++) { pid_t p = fork(); assert(p >= 0); if (!p) { check_frostbite_regulator(i); _exit(0); } int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0); }   // 3DECKER-NX
    // Each process starts the production one-time initialization with a fresh build and target.
    for (int i = 0; i < 25; i++) {   // PEANUTS: 25 (case 22, FC 27 1.8d.f570; 23, a malformed fps_lock row; 24, FPSLocker rows first)
        // Paired Unreal variables can start at interval 1 or 2. Both must survive a cap change and return to the game's own.
        for (int interval = 1; interval <= (i == 8 ? 2 : 1); interval++) {
            pid_t p = fork(); assert(p >= 0);
            if (!p) { check(i, interval); _exit(0); }
            int status; assert(waitpid(p, &status, 0) == p); assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
        }
    }
    puts("Frame limits: loading screens without one, integer/float FPS, milliseconds, vsync copies, floors behind pointers and under the controller's maximum, caps set while running, build gates and overrides, sead's controller at the measured rate (on and off live), framework step counts, the thermal cap's hold of the frame limit passed");   // PEANUTS: the thermal cap
}
