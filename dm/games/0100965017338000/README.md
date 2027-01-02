# Super Mario Party Jamboree (`0100965017338000`)

> **3decker-NX, 2026-12-27:** also takes 2.4.0 (`v524288`), its build from [peanuts-kits](https://github.com/davdxpx/peanuts-kits) (b5d185a4, GPL-3.0-only), not run in this app. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 2.3.0 stays as it is.

> **3decker-NX, two controllers (issue 26, sin probar):** on 1.7.4 a match with two Bluetooth controllers went back and forth on its transition and never began; alone it began. That run was in **Handheld** mode (`DM_OPMODE=0`), and its log has no `controller applet` line: the game never opened the controller screen. The host then had player 1 on the Handheld npad and player 2 on No2, with nobody on No1, an arrangement no console shows. `DM_PAD_TABLETOP`, recommended for this game, puts player 1 on No1 while a second player is connected in handheld mode, as a console in tabletop mode. That this is the cause is not proven; docked, the players are on No1 and No2 anyway, so Console mode › Docked is the first thing to try.

> **3decker-NX:** its author and others report runs on Android in another app (below); our own team has not run it here yet.

Update 2.3.0 (`v458752`), SDK 17.5.9. NintendoWare Bezel Engine 2.9 on NVN, by NDcube. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`; the boards, minigames and modes are 139 NROs (`nro/NX_Release/*.nro`, registered by one NRR) that the game loads with `ro::LoadModule`. No `patches.py`: the standard rewriter covers `main`, `sdk` and every NRO.

## Status

- **Plays on Android** at 59.4 fps median (default 60 fps cap, `p50 16.85 ms`, `p95 18.69 ms`, 27 dropped frames across 51,588 frames in a 14.6-minute head-build run, 0 audio underruns, 2,049-2,976 MiB footprint, 519-914 MiB GPU memory, thermal status 0) through the opening movie, title screen, Party Plaza, Mario Party board, and minigames. On a cold pipeline cache (`DM_VK_PSO_ASYNC=2`), some objects appear briefly black while pipelines compile in the background (1,823 graphics + 35 compute pipelines, 0 failed; 1,044 prewarm keys recorded) before popping in normally.
- **Plays on Mac** (headless, docked): from a fresh save the opening movie with sound, the title, the player count and character setup, the Party Plaza with Toad's tour, the island map, and Mario Party on Mega Wiggler's Tree Party with CPU opponents: the turn-order roll, the dice block, moving on the board, the item shop, the 4-player minigame Snag the Flags (rules, practice and the match), its results, the save and turn 2. 60 fps on the board (frame time p99 about 18 ms), no crash, no `[RED]` line beyond those below. A shorter test than usual, at the user's request: one board, one minigame. Not tested on the iPhone: no IPA was built.

## Tested on

- **AYN Thor** (Snapdragon 8 Gen 2, Adreno 740, 14.9 GiB RAM, Android 13 SDK 33), `Turnip_Gen8_V39` (`Mesa 27.0.0-devel git-2648b2059f`, driver ID 18, `0x6863063`), default settings: 14.6 min continuous play (51,825 frames, 59.4 fps median, 2,976 MiB peak footprint, 914 MiB peak GPU memory, thermal 0) covering Mario Party board turns and minigames from a fresh pipeline cache, plus an initial 7.6 min run from fresh save through the opening movie, title screen, Party Plaza, board, and minigame.
- **Mac** (headless, docked): see Status above.

## Builds

| version | display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v458752` | `2.3.0` | `d70ce1726c979e45ed4200e9c2b23b2a` | `ff2b1a8f14147dc58034940e78a104ef` | `fcd139127b9c99988c2613230db18e26` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `sys_resource 0`, 4 GB layout (`mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`), `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | the game's heap path: a 3.14 GB heap, 32 MB of it malloc's and the rest Bezel's. Its virtual-memory path needs about 5.2 GB of alias region; see [Memory](#memory) |
| `depth_mode zero` | `game.tsv` | the game sets near = 0, so the prebuilt pipeline bases take the `main0_z` vertex entries; without it the NSP script's prebuild did not match and the first start built all 20,541 bases again |
| `modules main subsdk0 sdk` | `game.tsv` | `subsdk0` is NintendoSDK_movie |
| `romfs_marker boot.nbinit` | `game.tsv` | Bezel's boot file at the RomFS root |
| `shader_groups /Archive/=archive` | `game.tsv` | every archive shader is under `Archive/` |

## Memory

- **Resolved: null from `nn::bezel::CoreSystem::Allocate` as the Party Plaza or a menu loads.** The provisional profile (16 MB system resource, so virtual address memory; 5 GB block, 4.375 GB alias region) crashed at `main+0x8d9a48` writing past a null 46 MB block, or first read a file into a null 4 MB buffer (`[RED] fs ReadFile into 0x0+0x400000 failed at +0 (EFAULT)`). `nninitStartup` (`main+0x98281c`) is Big Brain Academy's: with virtual address memory, malloc's StandardAllocator gets 2 GB of address space (`main+0x982838`) and Bezel's asks for 56 GB (`main+0x982968`), which the host's allocator gate lowered to the 2.06 GB left. Measured with a 64 GB alias region (`DM_ALIAS_SIZE=0x1000000000 DM_ALIAS_WINDOWS=512`): malloc's region held 5 MB, Bezel's 2.3 GB at the plaza (850 MB at the bottom of its region, 1.46 GB at the top). The profile reports no system resource, so the game takes its heap path ([Bezel Engine's two memory setups](../../../peanuts-docs/reference/memory.md#bezel-engines-two-memory-setups)). With it the route above ran with nothing in the alias region.
- The heap check's 1 GB pool (made for the virtual-memory path) and the Switch's 3285 MB pool made no difference on that path: the game's regions do not depend on the pool there.
- Resident memory on the Mac was about 4.9 GB, with 2.4 GB of Metal allocations, on the board after the minigame (heap path, frame 51,300).

## Rendering

- 25,693 shaders (8,140 vertex, 17,501 pixel, 35 compute, 12 geometry, 1 hull, 4 domain), 25,447 of them in the archives (most in the 13,839 `.fshb` entries, type tag `_G3DSHA`) and 246 in `main`; 20,541 shader pairs. All build for the Mac. Window origin upper left (set after a lower-left default), depth mode near = 0, swapchain 1920x1080 RGBA8 sRGB, present interval 1.
- **Resolved: flat grey triangles on the board.** On the board and at the minigame podium, flat grey or background-coloured shapes with straight edges covered part of the scene (behind the dice block, beside the path, behind the item shop), changing shape from frame to frame while the camera stood still, and the board's spaces were missing. The spaces are GPU-driven instances: a vertex shader drawn as 62 points with rasterization off (`2b5485a2a731a231`) writes an 80-byte transform per visible instance and counts them, `276504dc5c987ecf` turns the count into nine indirect draw records, and the instanced draws (`5a805bbb08421b86` in the depth pre-pass, `4b05556737e9535f` and `eaa3a44ba28f0744` in the colour pass) read record = instance + `c0[0x644]`, the driver's base-instance word. The host could only put 0 there for an indirect draw, so every draw read the first records ([The base instance of indirect draws comes from Metal](../../../peanuts-docs/reference/shaders.md#the-base-instance-of-indirect-draws-comes-from-metal)). Found by bisecting the colour pass with `DM_NVN_SKIP_FS` (which never removed the shapes), then following the vertex-stage storage buffer the instanced draws read back to its writer in the pass dump.
- `[RED] NVN unimplemented function called: nvnQueueGetTotalCommandMemoryUsed` / `…ControlMemoryUsed` / `…ComputeMemoryUsed`, about once every few seconds: memory-usage statistics the engine reads; nothing depends on them in the route.
- One `SetRenderEnableConditional` (drawn unconditionally), one `stage 0 cb7 has no uniform buffer bound` and one `sampler ID 4095 not registered`, at boot.
- Run headless while someone works at the Mac: in a covered window the display link stalled for a second at a time and screenshots were not taken.

## Movies

- The opening movie (`movie/flow/op/movie/bq_op.mp4`, H.264 1080p) and the mode previews in the island map are native-texture movies (output 3, mode 2). The opening movie is unskippable on the first start; later −/+ skips it.
- **Resolved: the opening movie froze on its 16th picture.** This SDK returns the output index inside `GetOutputBuffer` in native-texture mode, and the game never releases one ([`GetOutputBuffer` returns the output index in native-texture mode](../../../peanuts-docs/reference/movies.md#getoutputbuffer-returns-the-output-index-in-native-texture-mode)).

## Files

- RomFS: 1,539 files, 5.30 GB. 949 Bezel Engine archives (`Archive/*.bea`, 4.34 GB; 127,203 zstd entries in the 2.9 form, [Bezel Engine 2.9 archives keep their entries inline](../../../peanuts-docs/reference/shaders.md#bezel-engine-29-archives-keep-their-entries-inline)), 443 `.bfstm` streams, 139 NROs with their NRR, five MP4 movies.
- Archives are opened per language first (`<name>.nx.enUS.bea`, `.jaJP.bea`), then the common one; the not-found probes are normal.

## Mac routes

- Work folder `<NSP folder>/0100965017338000-work`: `run/boot.sh <log> [secs] VAR=…` runs `build/smpjhost` (a renamed copy of `dm/host/dmhost`) on the NSP script's build; `run/ctlrun.sh` starts it with `DM_CTL`, `run/see.sh` / `step.sh` / `mash.sh` press and take shots, `run/stop.sh` stops it by PID.
- Fresh save: the opening movie runs about 3.5 minutes; then `L+R` at the title, `A` through the player count and character, then about 20 `A` presses through Toad's talk, `LUp` held 3 s to walk up to the balloon, `A`, about 30 `A` through the tour and the island map; `A` on Mario Party, `A` on CPUs, `B` to close the rules, `A` × 3 through the board and settings, then `A` presses roll and go on. `run/save_title` is a save made after the first title.

## Found on this game

General changes first needed here; each applies to every game:

- **Bezel Engine 2.9 archives** (`bea_members` reads inline entries): [Bezel Engine 2.9 archives keep their entries inline](../../../peanuts-docs/reference/shaders.md#bezel-engine-29-archives-keep-their-entries-inline).
- **Native-texture `GetOutputBuffer` returns the output index**, and a release of an index the client does not hold changes nothing (`hle_movie.c`): [`GetOutputBuffer` returns the output index in native-texture mode](../../../peanuts-docs/reference/movies.md#getoutputbuffer-returns-the-output-index-in-native-texture-mode).
- **The base instance of indirect draws from Metal** (`dmsh_build.py` `vs_base_instance`): [The base instance of indirect draws comes from Metal](../../../peanuts-docs/reference/shaders.md#the-base-instance-of-indirect-draws-comes-from-metal).
- **Bezel's memory setups** (profile data only): [Bezel Engine's two memory setups](../../../peanuts-docs/reference/memory.md#bezel-engines-two-memory-setups).

## About 2 fps and a broken picture where the game mode is picked (3decker-NX, cause not proven)

Reports #3010, #1704 and #5267 tell of the same place: the globe where a mode or an island is picked breaks up and almost stops when the camera turns. #8297 has the same figures; its player did not say where it was.

| Report | GPU, driver | Game, app | What its log shows |
|---|---|---|---|
| #1704 | Adreno 740, Turnip T31v2 | 2.3.0, 1.8.3 | 75 % of the lost time is the GPU, worst pause 2.9 s; textures missing on the plaza's Toad and airship too |
| #3010 | Adreno 740, TurnipZ v0.5.0 | 2.3.0, 1.9.2 | 81 % the GPU, worst 3.6 s, 94 s lost in 26 minutes; back at 60 fps afterwards |
| #5267 | Adreno 830, Turnip 27.0.0-R4-patched | 2.4.0, 2.0.5 | the player's words only: the log ends before the slow part |
| #8297 | Adreno 830, the same driver | 2.3.0, 2.1.7 | 92 % the GPU; the only log with the slow part in it |

- **Seen in #8297's log:** within nine frames (4643 to 4652) the GPU goes from 9.7 to 450 ms a frame, and it stays there. The draws are about as many (1,242 a frame before, 1,091 after), but the frame is a different one, with about half more render passes (108 to 164), barriers (150 to 228) and clears (76.5 to 122). That alone does not explain about 45 times the GPU time. The GPU clock does not change, no new pipeline appears, almost no texture is loaded (0.3 MB at frame 4643, 14 new images at 4660 and 4671), and no `[RED]` line comes as it starts. So look first at the passes that are new in the slow frame.
- **So it is not** the number of draws, shader compiling, loading, heat, one driver or one game version.
- **Likely, not proven:** draws whose size the GPU itself decides. The engine culls instances in a vertex shader (`2b5485a2a731a231`, which counts them), makes indirect draw records from the count (`276504dc5c987ecf`) and draws those; turning the camera changes that count. A wrong count or record would give both the cost and the broken picture. No log shows that the globe draws this way, and the replay's own order looks right when read: a pass that wrote memory ends with a barrier for everything after it, and the count's inline reset is written before a draw that uses it.
- **Runs that do not show it:** #669 (Adreno 830, Turnip V41) 23 minutes at 60 fps, #6959 (Adreno 840, 27.0.0-R4-patched) 7 minutes at 60. Whether they turned the camera there is not known.
- **To find it, on a phone with the game at the globe:** first one start with the Turnip render mode **Straight to memory (sysmem)**. Then, live, `DM_VK_GPUPROF=60` before and while it is slow (the passes that are new or grew, their targets and their shaders), `DM_VK_GPUPROF_SPLIT=1` for the draw, and one at a time `DM_VK_BAR_KEEP=0` and `DM_VK_BAR_SCOPED=0`. `DM_VK_OCCLUSION=0` is read once: set it before the start. If sysmem is right, the vertex stage's work being run again for each tile is the suspect.

## Open

- Qualcomm system Vulkan driver run on Android (Turnip tested; Qualcomm system driver not yet tested).
- Only one board and one minigame were played; the other boards, modes (Koopathlon, Bowser Kaboom Squad, Rhythm Kitchen, ...) and most minigame NROs were not loaded. Motion minigames were turned off at the prompt.
- Only the 2.3.0 build (`v458752`) is registered.
- iPhone: not built, not installed, not tested.
