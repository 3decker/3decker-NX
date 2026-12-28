# Luigi's Mansion 2 HD (`010048701995E000`)

> **3decker-NX:** profile from upstream PR igawa6/peanuts-native#3288, not yet tested in 3decker-NX (sin probar). The runs below are the PR author's, on Peanuts Native.
<!-- games table row: sdk=16.2.4 | engine=Next Level Games' engine, 32-bit -->

The base game, 1.0.0 (`v0`), SDK 16.2.4. A **32-bit** (AArch32) game on Next Level Games' engine, the second one
here after Pikmin 3 Deluxe. Prepare translates its modules with the a32 translator
([`dm/tools/a32`](../../../dm/tools/a32/README.md)) and the app's host runs them through `dm/host/a32`. Modules `main`, `subsdk0` (GLSLC, the
game's own shader compiler), `subsdk1` (its movie player) and `sdk`.

## Status

Playable on one phone: title, file select, saving, the whole opening, the bunker, the Front Yard, the garage and the first
rooms of Gloomy Manor, with sound. 30 fps, the game's own rate (before the frame rate rows below, which aim at 60). The Guide's tip clips play.

## Tested on

2026-12-16, Retroid Pocket Duo (Adreno 722, 8 GB, Android 16), Turnip Duo v5.1 (Mesa 27.0.0-devel). The phone's own
Prepare made the pack from a `.nup` in about 12 min: 11 for the code, under 1 for the split and the shaders. On that
pack the title, the bunker, the Front Yard and the Guide's clips ran at 30 fps. A session of more than 10 min into the
mansion was played on a build before it, with the pack made on a PC: no crash, 1.65 GB of memory (PSS) after 10 min.

The capture start was run by hand with the same save, switches and buttons the app uses, and Prepare's second pass
took what it caught. The app's own Build from dumps, which chains the two, was not run.

## Frame rate (60 fps, from Polar; untested here)

The game asks for present interval 2 (30 fps) but advances by elapsed time, so the profile presents one frame per display tick (`present_interval display`,
`fps_target 60`): 60 fps at the same game speed. From [Polar](https://github.com/hidayat077/Polar) (`47336e778`, `eb9bdcec2`, `60b600fc8`; MIT): the A-1
arrival sequence took 24.00 s at 30 fps and 23.83 s at 60 on this build, and on a realme RMX3371 (Snapdragon 870, Turnip v27.0.0-R3, 2026-12-21) the game
presented 59.5–60.7 fps at normal speed over 15,000+ frames (GPU p50 8–11 ms). Polar runs the 32-bit code through its own translator, not this app's
`dm/host/a32`; not run here yet. `DM_PRESENT_INTERVAL=game` in the game's Extra environment brings back the game's own 30 fps (without an engine limiter row
the host does not apply a 30 fps cap, `hle_nvn.c` `fps_present_cap`).

## Builds

| Version | `main` | State |
|---|---|---|
| 1.0.0 (`v0`) | `a71ec0b9ff4f54cb41a5de4cf7472d89` | plays; the package the shader tables come from |

Updates are not listed and were not tried.

## Open

- Later missions and mansions, the bosses, a run of an hour or more.
- The ScareScraper, local and online.
- Languages other than English.
- Other phones, and Qualcomm's driver.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 subsdk1 sdk` | [`game.tsv`](game.tsv) | `main` imports from all of them |
| `baseline 4` | `game.tsv` | the current defaults |
| `present_interval display`, `fps_target 60` | `game.tsv` | 60 fps: the game steps by elapsed time (see Frame rate) |
| `shader_groups`, `capture_keys` | `game.tsv` | the clip player's two shaders are compiled by the game at the first tip clip, see below |
| `romfs_marker filemap.txt` | `game.tsv` | a file at the top of the RomFS |
| memory rows | `game.tsv` | the 64-bit layout's defaults; the 32-bit host lays out its own regions below 4 GB and does not read them |

The shader library is built from the tables here: 987 shaders (3 geometry, 492 vertex, 492 pixel). 985 come from
`materials/material_new.data`, whose programs hold all their stages together ('HSOG' blocks). The other two are the clip
player's.

The story scenes are drawn live. The only movies are 24 small clips (`art/movies`), shown in Pause, Guide. Their two shaders are
compiled at run time, so after Prepare the build starts the game once to catch them. On an empty save the opening
cannot be skipped, so this start takes about five minutes; the game finds its own way to the Guide
(`capture_keys`). Without the two shaders the clips stay grey and everything else is drawn.

## Memory

- GPU memory pools of fixed sizes, made at the start by `main+0x6c5558` in this order: TransientMemoryPool 342 MB (three frames of 114 MB, set at `main+0x6d3678`),
  TextureMemoryPool 450 MB (a free list over it, `main+0x6c3a94`), ModelMemoryPool 128 MB. On phones whose Android 13 leaves 1,546-1,578 MB below 4 GB (AYN Thor, Retroid
  Pocket 6: reports 244, 266, 422, 446, 462, 467) the last one gets no memory and the game crashes.
- The option "Fit in 32-bit memory" (`DM_A32_HEAP_FIT`, recommended; `a32_host_app.c`, `lm2_pool_hook`, `lm2_list_hook`) makes the texture pool 386 MB when the heap region is
  that short, and changes nothing on other phones. Measured on a Galaxy Z Fold6, 2026-12-23: 14 minutes of a mission used at most 384 MB of textures (from the title on, never more)
  and 112.6 of a frame's 114 MB of transient memory, so the transient pool is not cut. With the region held to 1,546 MB (`DM_A32_HEAP_MB`) the game crashed as in the reports; with
  386 MB of textures the title ran at 60 fps on 1,546 and on 1,566 MB. Not measured: later mansions, and a real AYN Thor or Retroid Pocket 6.
- The Guide's clip player asks for one block of 96 MB more (`main+0x69cf90`: `malloc(0x6000000)`, made into a `StandardAllocator` for its two shader compiles, its command
  memory and the clip's textures). On a short region it got null, the player's setup returned an error nobody reads, and the next frame locked a mutex at null+0x20
  (`sdk+0x14b4fc`). That is what reports 267 and 327 show (AYN Thor, 1.6.1 and 1.6.3): not play but **Prepare's capture start** (`DM_KEYS`, `DM_AUDIO=0`, an empty save), five
  minutes in, at the press that opens the first clip, with 0.9 MB of heap free. The start then ends with neither shader caught, so by its own rule (`RuntimeShaderMap.stillMissing`) Prepare stops for them, and
  in play the Pause menu's Guide closes the game. 386 MB of textures give back 64 MB, still not 96.
- So with the same option, on the same short regions, a refused 96 MB is asked for again smaller (`a32_host_app.c` `lm2_clip_hook`, `a32_fit.h`): the largest of 88, 80 … 16 MB that leaves
  8 MB in one piece. When malloc gives the 96 MB nothing changes. The log says `clip player: N MB instead of 96 MB`; a `[RED] StandardAllocator … refused` line after it would
  mean that N was not enough for the shader compiler or the textures. **Read from the code and the two logs, not run on a phone**: how much of the 96 MB the player uses is
  not measured.
- A few AYN Thors have ART's region space at 1,536 MB, not 1,024 (reports 267, 327: 1,306-1,309 MB free below 4 GB). The capture start runs there because it has no sound; a normal start
  with sound failed on 1,566 MB before the option, and the least tried with it is 1,546. Below 1,546 MB the option therefore also puts the transient pool (342 MB) in another
  free range (`lm2_second_range`; the unused end of ART's region space is given back when none has room), so the heap needs that much less: 1,306 + 342 = 1,648 MB for the game. The log
  says `GPU memory pool of 342 MB (transient) at …, outside the game's heap`. The pool's code gets the block where its malloc returned; its release would hand the game's allocator
  an address that is not its own, and is only expected when the game ends. **Not run on a phone**; `DM_A32_HEAP_MB=1306` on another phone starts it the same way.
- To measure more: `DM_A32_HEAP_LOG=1` logs both peaks; `DM_A32_POOL_CAP=<MB of a transient frame>,<MB of textures>` tries sizes.

## Mali: the driver's compiler crashes (reports 2108, 2944)

On a Mali-G615 (Arm r44p1, app 1.8.4) and a Mali-G925 (Arm r49p1, app 1.9.1) the game closes with a null read inside the driver's shader compiler while it makes the whole pipeline of `0221f3e7868dd089` / `a4f28fb0099a1621` (material_new.dict). What the driver trips on is not known. Version 1.9.2 takes the unused cull distance out of the vertex shaders on Mali; the G615 crashed on the same pair in 1.9.5, so that is not what it trips on. With **Driver crash guard** (`DM_VK_PSO_CRASH_MEMO`) on, version 1.9.5 on that G615 (reports 3220, 3240) left this pair and `ae4d08785b119192` / `851cf06644f4cff1` out, then closed on `05cc97151371589c` / `1ba1f4c84008e5a8` and on `6abe555a43b05dd4` / `be98fd576faf99ac`, each while it was made **without** optimization. That try never helped, so with Arm's own driver a pipeline is now left out after one crash, in every game and without the option; an object may be missing, and the game still closes once for each such pipeline. Not run on a phone.

## Found on this game

- [A capture start that ended before the game compiled its shaders](../../../peanuts-docs/reference/packing.md#a-capture-start-that-ended-before-the-game-compiled-its-shaders-android)
