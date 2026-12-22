// 3DECKER-NX: the row types of the game profile's tables (dm/games/game.py header: DM_GAME_<TABLE> initializers), one place for the code that reads them and for the
// shared host's loader (game_rt.c), which fills the same rows from a named profile's data at launch
#pragma once
#include <stdint.h>
#include "render_cfg.h"   // rcfg_row_t (render_cfg)
#include "rt_pool.h"      // rtpool_row_t (rt_pool)

typedef struct { const char *build, *ver; } dm_version_row;                                       // build: <main build ID> <display version>
typedef struct { const char *build; uint64_t wfn, hfn; unsigned w, h; } dm_window_fn_row;         // window_fn (loader.c window_apply)
typedef struct { const char *build, *variant; uint64_t off[7]; } dm_shape_row;                    // shape_table (loader.c shape_apply)
typedef struct { const char *build; uint64_t ptr_off; uint32_t mode, count; uint8_t nderef; uint16_t deref[3]; } steps_row_t;   // fps_steps (hle_fpslock.c)
typedef struct { const char *module, *build; uint64_t off; uint8_t mask; } half_row_t;            // fps_half_draw (hle_fpslock.c)
typedef struct { const char *build; uint64_t params, pick, budget, preset; } dm_drs_row;          // drs_ctl (probe.c drs_install)
typedef struct { const char *build; uint64_t table; unsigned n, nl; struct { uint64_t off; unsigned len; } l[12]; } dm_res_levels_row;   // res_levels (loader.c levels_apply)
typedef uint64_t dm_prepass_cut_row[4];                                                          // mesh_prepass_cut (vka_draw.c mesh_cut)

// A table of the profile where the code reads it: a named host's static array from its DM_GAME_<TABLE> initializer, the shared host's rows of the running game (game_rt.h dm_rt)
#ifdef DM_GENERIC_HOST
#include "game_rt.h"
#define DM_ROWS(type, name, field, init) const type *const name = dm_rt.field
#else
#define DM_ROWS(type, name, field, init) static const type name[] = init
#endif
