# FINAL FANTASY RESONANCE (`0100606026F12000`)

> **3decker-NX, 2026-12-28:** 1.0.2 (`v131072`), first taken from [nx2android](https://github.com/shirai91/nx2android/pull/887) (fc855060, MIT), has now run in this app: see [Tested on](#tested-on). On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 1.0.1 keeps its version and is offered a quick update, because the patch table is part of what a prepared game is checked against; no row of it touches 1.0.1.

Update 1.0.1 (v65536) over the base game, SDK 20.5.17. Square Enix, Unreal Engine 5.6.1 (`SDK MW+EpicGames+UnrealEngine-5_6_1` in `main`; the desktop renderer, `SF_GLSL_SWITCH` shaders), NVN, CRIWARE sound. Modules `main`, `subsdk0` (the movie module, which `main` imports from) and `sdk`; `sdk` and `subsdk0` are the builds STEINS;GATE RE:BOOT runs ([01008BC024FDE000](../01008BC024FDE000/README.md)). Plays on the iPhone; 60 fps (30 on the Switch) by the host's write of `rhi.SyncInterval`.

## Status

1.0.2 runs on an AYN Thor (Android, Turnip): the brightness screen, the title, a new game (Normal), the opening, the first field (Battlefield) with its autosave and Continue from that save, at about 56 fps docked with the default 60 cap. One run was played on for 12 minutes past Continue: the walk north, the first two battles won, the scene between them and the start of the third. The app closed once in the field on 3decker-NX 1.8.5; the change against it is in [The empty pixel shader](#the-empty-pixel-shader).

1.0.1 was brought up on the Mac: the first-boot brightness screen, the title, a new game (Normal difficulty), the opening cutscene, the first field (Battlefield) with its autosave, Continue from that save, and the first two battles, at 60 fps with no red line apart from one moment of the new game's load (see [Open](#open)). Playable on an iPhone.

## Tested on

2026-12-28, AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 16 GB, Android 13), 1.0.2 (`game build ID: 54DAC9BA1D9EF3A6`) with none of its three add-ons, docked, on a test build of 2.0.0 with this folder's rows, from an empty save:

| Driver | Result |
|---|---|
| Turnip, Mr_Purple's T31v2 build (PurpleVK 27.0.0-devel `git-4679de8e41`) | 76 starts, about two hours in all, no crash: 60 repeated starts of about 64 s that each reached the field, 12 starts of the tables below, one new game from the brightness screen, one short run, one of 13 minutes left on a battle's tutorial page and one of 13 minutes played. In the played run: 57.8, 56.9, 55.5 and 55.3 fps over a minute each at 90, 270, 450 and 630 s (median 16.9 ms, worst 118 ms), 3.3 GB of memory rising to 3.6 GB (1.9 GB of it graphics), the phone's sensor at 76° and its CPU limit down to between 20 and 40 % in the second half |

Frame times in the first field, standing and walking, 55 to 60 s a cap, taken from the screen's own frame times (refresh 120 Hz):

| Cap | Average | Median | p95 | Slowest 1 % | Worst |
|---|---|---|---|---|---|
| 60 (default) | 55.8 and 55.7 fps | 16.9 ms | 25.4 ms | 47.5 and 50.2 ms | 85 and 93 ms |
| 30 | 29.9 fps | 33.5 ms | 33.5 ms | 33.5 ms | 34 ms |
| 120 | 64.3 fps | 16.9 ms | 25.4 ms | 26.5 ms | 34 ms |
| 90 | 62.4 fps | 16.9 ms | 25.4 ms | 27.1 ms | 34 ms |
| 45 | 44.8 fps | 25.4 ms | 33.8 ms | 39.9 ms | 42 ms |
| 40 | 39.4 fps | 25.4 ms | 33.8 ms | 33.8 ms | 34 ms |
| 20 | 19.7 fps | 50.7 ms | 59.2 ms | 59.2 ms | 59 ms |

The game keeps its speed at every cap: from the same save, the same 3 s walk ends on the same spot in all seven. The opening ran at 45 to 48 fps.

## Builds

| Version | `main` | `subsdk0` | `sdk` |
|---|---|---|---|
| 1.0.2 (`v131072`) | `54dac9ba1d9ef3a66f2c2931bcc5463d` | `ab62fe8edd07a6a293f885d54359e559` | `0023a1b06130cd795f7bc4613772af0a` |
| 1.0.1 (`v65536`) | `84e182f72ee1da4f477804bd05b54c15` | `ab62fe8edd07a6a293f885d54359e559` | `0023a1b06130cd795f7bc4613772af0a` |

## What it needs

| Setting | Where | Why |
|---|---|---|
| `fps_target 60` | [`game.tsv`](game.tsv), `hle_fpslock.c` | the host writes 1 into `rhi.SyncInterval`; see [Frame rate](#frame-rate) |
| FMallocBinned3 constructor call cut, `main+0x137f0` `bl 0xae770` → `nop`, with gate `OBS_UE_MALLOC` on it | the rewriter's engine-wide rule (`dm/tools/ue_malloc.py`), no build ID | the constructor reserves 38 GB of address space for its pools; the host runs Unreal's heap (`hle_uemalloc.c`, the UE 5.6 layout); see [Memory](#memory). This build's own cut until 2026-10-30 |
| Engine region given what the alias region has room for, 4.06 GB: gate `OBS_UE_REGION` on the store of its size, `main+0x137cc` | the rewriter's engine-wide rule (`dm/tools/ue_region.py`), no build ID; the host's room (`hle_svc.c`) | Unreal's `nninitStartup` reserves 62 GB by default. Until 2026-10-31 `game_args -SwitchVirtualAddressSpaceSize=4064`. The engine's page allocator never gives address space back: a 2 GB region aborted in the first battle |
| Node area cut 1 GB → 62 MB (`sdk+0x145cbc` / `+0x145d28`) | `dm/tools/sdk_patches.py` SDK-wide rules, `sdk` build `0023a1b0…` | as on the other Unreal games' SDKs; this build aligns regions of 2 MB and more to 2 MB only, so it needs no alignment cut |
| Engage's 5 GB block: `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | 256 MB in front + 4.375 GB alias region + 256 MB stack region + 128 MB heap region, as DRAGON QUEST XI S's |
| `sys_resource 0x1400000` | `game.tsv` | the NPDM declares 20 MB of system resource |
| Integer output row `c254eaa40e0c4f1e` (`fout` 0 `uint`) | [`shader_facts_manual.tsv`](shader_facts_manual.tsv) | `CopyStencilToLightingChannelsPS` (`DownsampleDepthPixelShader.usf`, global shader 1627) writes the stencil's lighting channel bits to an `R8Uint` target: without it the lighting channels stayed empty and the sprites showed as dark silhouettes (seen in the first scene after the opening cutscene) |
| `pad_layout full` | `game.tsv` | a 3D field whose camera the right stick tilts and turns. It plays docked (1920x1080) |

## Frame rate

- **Current:** 60 fps (30 on the Switch). The engine's Switch device profile sets `rhi.syncinterval=2` (`BaseSwitchDeviceProfiles.ini`), so the game asks for present interval 2; the game sets no `t.MaxFPS`. The host writes `rhi.SyncInterval` 1 into its console variable (`hle_fpslock.c`) whenever the game sets it back (at level loads), so the game asks for present interval 1 itself.
- Unreal steps the game by the time that really passed: `DM_NVN_REGLUM` traces of the same keys from the same save at 30 and 60 fps (59.8 fps, frame time p99 18 ms on the Mac) match from the load through a 3 s walk (thumbnail difference ≤ 0.006).
- `DM_FPS_TARGET=30` (`Documents/env.txt` on the iPhone) keeps the game's 30 and saves power.

## Memory

- **Current: the allocator is the host's.** `nninitStartup` (`main+0x13370`) reserves one 62 GB region for the engine (`main+0x137d0`; the rewriter's gate on the size's store gives it what the alias region has room for, [Unreal's engine address region and its options](../../../peanuts-docs/reference/memory.md#unreals-engine-address-region-and-its-options)), then constructs its FMallocBinned3 in place in the bss, as Octopath Traveler 0's ([01005270232F2000](../01005270232F2000/README.md)): the call at `main+0x137f0` → `main+0xae770` on `main+0x77c6210`, whose constructor would reserve 38 GB for its pools (`main+0xae860`). The call is cut by the rewriter's engine-wide rule (`dm/tools/ue_malloc.py`), and at the gate on it the host puts its allocator's vtable in the object (`hle_uemalloc.c`; until 2026-10-30 before any guest code ran). `FPlatformMemory::BaseAllocator` (`main+0x13c64`) returns the object and the thread-local storage allocator (`main+0x13830` / `main+0x13870`) calls its Malloc / Free slots; its pool base (`main+0x7c148a0`) and page size (`main+0x7c14800`) are read only by the allocator's own code (`main+0xae024` to `main+0xb4568`).
- **UE 5.6's FMalloc has 32 slots** (layout `UE5_6`: Malloc 6 … Free 10, QuantizeSize 13, GetAllocationSize 14). UE 5.5 and later add `MallocZeroed` / `TryMallocZeroed` after `Free`, two TLS cache calls (`MarkTLSCachesAsUsed` / `Unused`) and two cached-memory queries. The base vtable shows it: its three pure slots are 0, and its slots 11 and 12 are one function that calls slot 6, then `memset`.
- **Resolved: a 2 GB region (DRAGON QUEST VII Reimagined's) aborted in the first battle** (`nn::diag` abort from `main+0x11bc`, no message). The engine hands its region out with a page allocator of its own (`main+0x13ef0`): a bump pointer plus free lists per size class, so the address space it has used only grows, and past the region's end it calls `OnOutOfMemory` (`main+0x13c74`), with about 1 GB mapped. Probed where each new block comes back (`DM_PROBE=main:13fcc`: x0 the block, x21 its size, x8 the region's end) from the save in the first field through the first battle: a 1 GB block at boot from a static constructor, the high-water mark at +1.50 GB 15 s in, +1.77 GB at 56 s, +2.02 GB at 166 s, level at +2.03 GB over seven minutes (2.03 GB of address space, about 1 GB of it mapped).
- **Current: a 4.06 GB region** (4064 MB from `game_args` until 2026-10-31; seen on 1.0.2 on Android: `Unreal's engine region: 62.00 GB asked, 4.06 GB of address space`). This SDK build aligns regions of 2 MB and more to 2 MB only (`VammManager::AllocateAddressRegion`, `sdk+0x145e00`), so the region starts right after the node area, in Engage's 5 GB block, as DRAGON QUEST XI S's ([01006C300E9F0000](../01006C300E9F0000/README.md)).
- On the Mac in the field and the first battles: about 2.3–2.6 GB resident and 1.2–1.6 GB of Metal allocations, flat over seven minutes (development.md); `game.tsv` gives, for the field and the first battle, about 1 GB of the alias region mapped, an Unreal heap of 1 GB, 2.2–2.4 GB resident and 1.2–1.5 GB of Metal allocations.

## Shaders

- 73,496 unique shaders (9,253 vertex, 61,305 pixel, 2,934 compute, 4 geometry) in the container's two IoStore shader libraries (3,542 + 70,702 shaders), grouped as `global` and `game`. They hold the same `LSLG` records as the other Unreal games. Each shader entry packs its frequency (bits 0–3), group (4–33) and offset in the group's decoded bytes (from bit 34), and a shader runs to the next one's offset; `uepak.py` writes the libraries out as version 2 archives, so the split reads them as any other. Every vertex shader is made to link with any pixel shader (`shader_split.py` `separable_pairs`).
- **Current: 2,077 particle vertex shaders** (Unreal's particle vertex factories) pick one of several c2 table slots at run time: texture table words 0x168-0x1c0 and sampler table words 0x568-0x590, and no other word of c2. The Vulkan replay proves that per shader and loads them for every game (no profile key since 2026-12-07; all 2,077 proven on the PC, 57,114 array reads): [Texture slots picked at run time](../../../peanuts-docs/reference/shaders.md#texture-slots-picked-at-run-time). Before, the profile key `tex_dyn_slots` loaded them; without it the first one aborted the host in a double free (now fixed).
- **Resolved: texture reads removed by the translator** (GitHub issue #168). 58,122 reads, 57,861 of them texture-buffer reads in Unreal's Niagara particle vertex factories, reached their handle through a phi that also carried non-handle values, and bindless elimination replaced them with 0: particle scale 0, so fire, smoke and muzzle-flash meshes collapsed to a point. 58,096 of them in 3,197 shaders are now resolved; 26 in 14 shaders, whose handle comes from no c2 word, are still removed. The SPIR-V of the 69,449 other shaders is unchanged. See [Bindless reads whose handle phi also carries other values](../../../peanuts-docs/reference/shaders.md#bindless-reads-whose-handle-phi-also-carries-other-values).
- **Current: particle data in buffer textures at offsets 4, 8 and 12 past a 16-byte boundary** (pool offset `0x2fd208`, for one), which an Apple GPU reads from the boundary below. They are read through an aligned copy ([Buffer textures at offsets below 16 bytes](../../../peanuts-docs/reference/rendering.md#buffer-textures-at-offsets-below-16-bytes)).
- **Unbuilt:** 11 shaders, none met so far: 3 geometry shaders and 8 compute shaders with 3D image atomics. Image atomics are native texture atomics since chain `0ce4b5e8aefb`, which build 3D ones on Octopath Traveler 0 and Ghost Trick ([Image atomics](../../../peanuts-docs/reference/shaders.md#image-atomics)); this game's library has not been rebuilt on it yet.

## Files

- Everything is in one IoStore container, `FFRS/Content/Paks/FFRS-Switch.utoc` / `.ucas` (6 GB, 63,910 chunks, Oodle in 64 KB blocks, not encrypted; `.ucas` is the profile's `romfs_marker`), beside `FFRS-Switch.pak` (2.9 GB, 2,363 files: configs, fonts, sound banks; version 11, index not encrypted, Oodle), a `global.utoc` holding only the script objects, and the RomFS's `Manifest_UFSFiles_Switch.txt`, which lists every file the engine sees, the shader archives among them.
- The pak has no shader code archive: the cooker converted both libraries into the container (EIoChunkType 8 `ShaderCodeLibrary`, one chunk each, the tables; type 9 `ShaderCode`, one chunk per shader group). A TOC (version 8) is a 144-byte header, the chunk IDs (12 bytes: hash, index, type), offsets and lengths (5 + 5 bytes big-endian), perfect hash seeds, the compression blocks (5-byte offset, 3-byte stored and raw sizes, method) and the method names; a library chunk's ID is CityHash64 of `<library>-<format>` lowercased in UTF-16 (`global-sf_glsl_switch-sp_glsl_switch`).
- The tables and each group are Oodle-compressed, two layers, so `uepak.py` (`Toc`, `io_archive`) reads them through the game's own decoder in the Mac host's tool mode (`OodleHost`, `DM_OODLE_SERVE`; served before the SDK starts, no boot) and writes each library as a version 2 archive with every shader decoded: 707 MB in about 40 s.
- **Checked 2026-10-28:** the [IoStore patch-container resolver](../../../peanuts-docs/reference/shaders.md#iostore-patch-containers-keep-their-shader-groups-in-the-base-container) preserves this game's single-container extraction on update v65536. Both decoded archives match the original reader byte for byte: 3,542 + 70,702 shader entries, 73,496 distinct control-and-code keys, 707,636,257 archive bytes; both readers together took 39.4 s through the existing Mac host's Oodle service. This checks extraction only; gameplay was not rerun for this change. The full `regress.py check` was not completed (cold shader rebuild).
- The pak stores block size 0 for a file of one block (`Pak.entry`).

## Rewriter

`main` has 94 MB of text, 95% of it without unwind entries: 82 MB in one stretch (`main+0x6c4f88`–`+0x59220c0`) and the 6.65 MB before the first FDE (none before `main+0x6a75d4`).

- **Resolved: a `jump table <addr>` assertion on an ordinary byte table near the start of the text** (`main+0x219234`, `adr x18; ldrb w0,[x17,x16]; add x18,x18,x0,lsl #2; br x18`). `func_of` made every site before the first FDE a function of one instruction, so no form saw the `adr` in front of the `br`. The text before the first FDE is now one function, from the end of the data block before it (or the text's start), as a gap between two FDEs already was.
- **Resolved: the rewrite never finished, the Mac swapped, the rewriter's footprint reached 100 GB.** A stretch without FDEs is one function to `func_of`, and its detailed disassembly costs about 880 bytes an instruction once built (2.6 KB while capstone builds it): 21.6 million instructions. A function longer than 256 KB is now analysed in pieces (`pieces` in `patch_nso.py`), cut only right after a `ret` / `br` / `b` where no conditional branch and no `b` within 64 KB crosses. Counting `b` up to 1 MB left only 21,385 cut points in the 82 MB (tail calls between neighbours) and pieces of up to 6.5 MB; with 64 KB there are 185,228, and no piece is over 256 KB (the two stretches: 28 and 344 pieces). The rewrite then takes 13 minutes at about 2.7 GB resident on a loaded Mac. It came out the same as with `b` counted up to 1 MB (3 and 136 pieces), so the analysis does not depend on where the cuts fall.

## The empty pixel shader

**Guarded on 1.0.2, not reproduced.** Once in about 60 starts (about 108 minutes of play, AYN Thor, Turnip T31v2, 3decker-NX 1.8.5) the game closed in the field, 56 s after its start: `SIGSEGV` at `0x9c` on `RHIThread`, `main+0x142a0e0`, called from `main+0x14864b4`. A draw's pixel shader parameters had been recorded with no pixel shader. It was the first draw of a command list a worker thread had recorded, and the next draw on the same pipeline had its pixel shader. The names of the engine's parts here are a reading of the code, not checked against Unreal's source.

- **Cause:** the engine keeps the shaders of a pipeline in an entry that several threads draw from, and fills it on first use. `main+0x15d43c4` stores the pixel shader (`+0x10`), the geometry shader (`+0x20`) and last the vertex shader (`+0x8`), all with plain stores, and takes a vertex shader that is there as "the entry is filled". Arm lets another core see the last store first, so a thread that uses the entry while another fills it can read a vertex shader and no pixel shader. The two are in different 64-byte cache lines in one of four entries of one kind (`0x90` bytes each) and one of eight of the other (`0x98`), which is where it showed most.
- **Checked on the phone's cores** with a small program that does the same stores and loads in the same order (no game code; two cores of the Thor's Snapdragon 8 Gen 2, seven settings of 10 million fills each): the pixel shader was missing at the first look up to 712,027 times in 10 million, and 10 times in 10 million in the plainest setting. With the change below: 0 in 70 million.
- **Change:** one branch in [`patches.tsv`](patches.tsv): every call looks the shaders up again, with the ordered loads (`ldar`) of a first use, and reads its own stores back.
- **On the game:** 76 starts and about two hours with the change, no crash. At one crash in about 60 starts, 76 clean ones would still come up about once in four times with no change at all; about 180 are needed to say it with 95 % confidence.
- **What this does not show:** the crash was seen once and never again, so no run of the game proves the cause. Another reading, the table of entries growing while a draw still points into it, fits the log less well and is not ruled out; the change does not cover it.
- The code is the engine's, so 1.0.1 and other Unreal Engine 5 games may have the same gap. 1.0.1 has no such row: its `main` was not at hand to find the address in.
- The rewriter's ordering of exclusive loads and stores ([threads.md](../../../peanuts-docs/reference/threads.md)) does not reach it: these are plain loads and stores.
- **Not the same fault:** on Qualcomm's own driver (build 69e13475cb, docked) the app closed once, 24 s after its start, with the game already drawing about 57 fps. Android's record names the interface's own `RenderThread`, a null read at `0x60` in `libhwui.so` (`GrDrawingManager::flush`), and no code of the game. One run; open.

<!-- PEANUTS begin: picture shapes -->
## Picture shapes (Android)

**Untested.** Game settings › Display offers **Fill the screen** on 1.0.1 through 2 `aspect_plan` rows that nobody has seen on a device (the game is not in `peanuts/aspect-tested.tsv`, and the Fill choice says so). They are every place this build's main has the packed 1920x1080 sizes in code and the 16/9 float words, from a scan of the code on 2026-11-21 with each expected word read on the pack; no community patch stands behind them. With Fill the 3D view may follow the screen, the HUD and menus may not, or the game may draw wrongly or not start. Fit and Stretch are unchanged. Open: every screen, at any shape.

<!-- PEANUTS end -->

## GPU driver on the Thor

Measured on an AYN Thor (Adreno 740) with 3decker-NX 1.8.5, update 1.0.2 (131072, not the tested 1.0.1) and a mod that sets `r.DynamicRes.MinScreenPercentage` and `MaxScreenPercentage` in `DefaultDeviceProfiles.ini`. One save near the start: field, walk to the first battle, battle menu and attack.

| Driver | Mode | 3D world | Field / walk / menu / attack, fps |
| --- | --- | --- | --- |
| T31v2 (Mr Purple) | docked, Thor high-performance | 1152x648 | 59.1 / 58.6 / 59.1 / 59.1 |
| Turnip v27.0.0-R4-patched (StevenMXZ) | docked, Thor high-performance | 1440x812 | 59.1 / 59.2 / 59.1 / 59.1 |
| T31v2 | handheld, Thor standard | 768x436 | 59.1 / 59.1 / 59.1 / 59.1 |
| R4-patched | handheld, Thor standard | 960x540 | 59.1 / 59.1 / 59.1 / 59.1 |

- R4-patched at 1440x812 read 58.8 to 58.9 fps in each of 19 one-minute readings over 20 minutes docked in the field, with no crash and no thermal throttling reported. It leaves little room: the field's GPU time was 16.1 ms of the 16.7 ms a frame has.
- The game reads the mod's `[Switch DeviceProfile]` section in both modes. The same lines in `[SwitchConsole DeviceProfile]` or `[SwitchHandheld DeviceProfile]` change nothing, so a percentage set for docked also applies handheld.
- Not measured: other areas, later battles, the stock game without the mod, a TV.

## Mac routes

- The first boot shows the brightness screen. From a fresh save, `DM_KEYS="f600:A,f1500:A,f1700:A,f1850:Up,f1950:A,f2400:A*36/150,f7950:B,f8100:B,f8250:B,f8400:B"` takes New Game, Normal, "Yes", the opening and the tutorials into the first field (about frame 9,600 at 30 fps; B closes a tutorial on its last page, the stick turns its pages).
- From a save made there, `DM_KEYS="52:A,58:A,62:A"` continues into the field; `70:LUp~4` walks north to the first battle. The work folder's `run/save_battlefield` holds such a save.

## Found on this game

General host changes first needed here; each applies to every game:

- **UE 5.6's 32-slot FMalloc** (`hle_uemalloc.c` layout `UE5_6`): [Unreal's FMallocBinned3 replaced by the host allocator](../../../peanuts-docs/reference/memory.md#unreals-fmallocbinned3-replaced-by-the-host-allocator).
- **IoStore shader libraries read through the game's own Oodle with no boot** (`uepak.py` `Toc`, `io_archive`, `OodleHost`, `DM_OODLE_SERVE`): [01, Compressed RomFS content](../../../peanuts-docs/agents/01-extract.md#compressed-romfs-content), [Unreal Engine 5.6 IoStore shader libraries](../../../peanuts-docs/reference/shaders.md#unreal-engine-56-iostore-shader-libraries).
- **Rewriter:** text before the first FDE as one function (`func_of`) and long functions analysed in pieces (`pieces`): [Code before the first unwind entry is one function](../../../peanuts-docs/reference/rewriter.md#code-before-the-first-unwind-entry-is-one-function), [Long functions analysed in pieces](../../../peanuts-docs/reference/rewriter.md#long-functions-analysed-in-pieces).
- **Bindless reads through a phi that also carries non-handle values** (the vendored translator's `TryTableHandle`): [Bindless reads whose handle phi also carries other values](../../../peanuts-docs/reference/shaders.md#bindless-reads-whose-handle-phi-also-carries-other-values).
- **Buffer texture views below the 16-byte alignment read through an aligned copy** (`tbuf_shadow`): [Buffer textures at offsets below 16 bytes](../../../peanuts-docs/reference/rendering.md#buffer-textures-at-offsets-below-16-bytes).
- **The Unreal HttpManagerThread polls its eventfd every 100 ms from boot** (`hle_net.c`), so a stop of all threads never found it in game code and the companion's load plan was never installed: [Socket Poll waits are native waits](../../../peanuts-docs/reference/threads.md#socket-poll-waits-are-native-waits) ([issue #610](https://github.com/igawa6/peanuts-native/issues/610)). <!-- PEANUTS -->

## Open

- 1.0.2 past the first battles, handheld mode, the three add-ons, Turnip builds other than T31v2, and Qualcomm's own driver, where the app closed once (see [The empty pixel shader](#the-empty-pixel-shader), last point).
- Caps above 60 stay experimental: the field reaches about 64 fps at most on this phone, and only the walk's length was compared for speed.
- **Known:** once in two runs, the frames that begin the new game's load bind 2D textures where a base pass shader declares 3D ones (red `texture type mismatch` lines, under a black screen). The host now binds the zero 3D texture there ([A 2D texture in a 3D slot binds the zero 3D texture](../../../peanuts-docs/reference/rendering.md#a-2d-texture-in-a-3d-slot-binds-the-zero-3d-texture)); not run on this game since.
- 11 shaders do not build (3 geometry, 8 compute with 3D image atomics); none met so far.
- **Resolved: the image-atomic guards of `c3a0880` (2026-10-25) broke the opening.** 842 more compute shaders did not translate (`MSL 2.3 image atomics require IGN with a discarded result`; `41b20b5f09269ad8` is dispatched in the opening), and a new game aborted the host at the opening cutscene (`FATAL [RED] image atomics: unsupported or overflowing IMG extent`, compute shader `f3c5ced35cb619d0`, image slot 2, texture ID 2142). Since `2e655b7` translates image atomics whose result is used, chain `39e4d9585b1d` builds all but the 8 listed above, and a new game from an empty save plays the opening cutscene: both shaders run their atomics directly on their buffer textures (target 10, 8 KB). Checked on the Mac on 2026-10-26.

## Android FPSLocker method

The owner prefers the [matching FPSLocker Warehouse config](https://github.com/masagrator/FPSLocker-Warehouse/blob/v4/SaltySD/plugins/FPSLocker/patches/0100606026F12000/84E182F72EE1DA4F.yaml). Reviewed `fpslocker` rows in game.tsv now apply that config's memory writes for this exact main build on Android: r.VSync off, t.MaxFPS follows the selected cap, and the dynamic-resolution frame budget follows it where the config specifies one. The generic host's [restricted evaluator](../../../peanuts-docs/reference/frame-rate.md#reviewed-fpslocker-warehouse-memory-writes-on-android) takes precedence over its legacy UE limiter writes. No executable patch or shader rebuild is needed.

**1.0.2 (2026-12-28)** has rows of its own, from the Warehouse's file for its build ([54DAC9BA1D9EF3A6.yaml](https://github.com/masagrator/FPSLocker-Warehouse/blob/v4/SaltySD/plugins/FPSLocker/patches/0100606026F12000/54DAC9BA1D9EF3A6.yaml)). Each address was checked against this `main`: it is the value the console variable of that name points to (`r.DynamicRes.FrameTimeBudget`, `r.VSync`, `t.MaxFPS`). Until then the log said `main build does not match; no memory writes applied` on 1.0.2. The caps held all the same, by the host's own limiter, but the game kept choosing its resolution for a longer frame. With the rows, at the 60 cap in the first field, docked:

| 60 cap | Average | GPU time a frame, median | Slowest 1 % | Frames over 45 ms in 55 s of walking |
|---|---|---|---|---|
| without the rows, three runs | 50.1, 49.2 and 48.9 fps | 18.1 to 18.4 ms | 34 to 36 ms | 0 |
| with the rows, two runs | 55.8 and 55.7 fps | 15.0 to 16.1 ms | 47.5 and 50.2 ms | 20 (one run counted), up to 93 ms |

The game now lowers its resolution to fit 60, and pays for it with a longer frame at some of the changes (the log shows new images made on those frames). Standing still, or in a battle's menus, the worst frame was 34 ms. At the 40 cap the rows change nothing (39.4 fps with and without), and at 120 the resolution stays low, with no frame over 45 ms.

Default target is 60; experimental 90/120 choices use a high-refresh screen. A target is not a performance guarantee, and complete gameplay-speed/physics coverage above 60 is unverified. Bounded Android/Turnip validation: a 120 target produced about 78.5–84.4 fps in menus and 67.8–75.6 in the battlefield route; the 60 default produced about 59.3–59.9 in that field. Each field script ran 90 s (about 101.6 s wall), without a recorded crash. Full game-speed/physics correctness above 60 remains unverified. Other platforms retain the existing method described above.
