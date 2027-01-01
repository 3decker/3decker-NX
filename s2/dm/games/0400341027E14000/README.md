# Stellar Blade Complete Edition (`0400341027E14000`)

> **3decker-NX:** imported from Cherry Native `cherry-v1.2.0-352` (skoghostz; GPL-3.0), which took it from nxnative (seedds; MIT) on 2026-12-13; not yet tested here. The profile, its notes below and the results they report are nxnative's (Mac runs) as Cherry Native carries them; nothing in them was run on 3decker-NX's Switch 2 side or on Android yet. Since 2026-12-24 its memory sizes (`mem_reserve`, `mem_alias`) are Banana Native's (MIT; its copy of 2026-12-10): see [Address space](#address-space). Not run here yet with them.

> **3decker-NX:** the profile ships no shader tables (nxnative makes them from each dump): Prepare scans the whole dump for its shaders and takes the split's tables as the profile's (`ShaderLibs.adoptSplitTables`), so the first Prepare is slower than for a game with tables. Not imported: `pso_manifest.tsv.gz` (the Mac's prewarm list; nothing on Android reads it), `shader_seen.tsv` (a Mac selected build; with a split's tables it would limit the phone's library to those keys). Links to `docs/` and to Switch 1 profiles below point into nxnative's tree, which this folder does not carry.

Switch 2 base `v0`, with 1.0.0 on the title screen. Unreal Engine 4.26.2, SDK 21.4.0 (Ounce), NVN2 and Bink 2. The development host loads `main`, `subsdk2` (NintendoSDK_movie) and `sdk`.

**Mac opening verified.** The M6 Mac mini with 16 GB on macOS 27.2.1 reached the title, started a Normal Mode new game, rendered the opening and responded to the ZR prompt in the pod. Continue restored the beach combat tutorial after a clean restart. Both gameplay samples were taken standing still.

## Frame rate

The development host used the game's default settings with 1920×1080 game output. Each sample lasted 20 seconds.

| Scene | Average FPS | 5-second averages |
|---|---:|---:|
| Title screen | 59.8 | 59.2–60.0 |
| Beach immediately after the pod, on the first run | 34.9 | 33.2–36.4 |
| Beach combat tutorial, after Continue with the expanded shader library | 53.4 | 50.8–55.2 |

The original figures count game submissions. The drawable callbacks supplied no usable display timestamps. The two beach samples have different camera positions and pipeline cache state.

After the signed-reduction fix, chain `67f09d413ea3` ran on the same M6 Mac mini at 1920×1080. The drawable callbacks measured 60.7 FPS on the title screen and 39.3 FPS in two 20-second windows. The beach sample began 52 seconds after Continue, while an enemy was attacking the player and no inputs were sent. The previous 53.4 FPS sample used a 60 Hz display link and a different pipeline archive. This run used a 120 Hz link.

After the [retired buffer-texture ownership and TextureBuffer pool-patching fix](../../../docs/reference/frame-rate.md#retired-buffer-textures-and-mtltexturetypetexturebuffer-pool-table-churn), an apples-to-apples standing-still comparison on the same M6 Mac mini (chain `09447fabad2b`, partial shader library and pipeline archive, 120 Hz link, `DM_METAL_HUD=1`, 20-second beach combat tutorial window after Continue) improved drawable average frame rate from 46.55 FPS (`21.48 ms` mean / `17.96 ms` p50; `46.80 FPS` submissions, `44.8–49.6` 5-second averages) to 57.58 FPS (`17.37 ms` mean / `16.67 ms` p50; `54.00 FPS` submissions, `46.0–60.4` 5-second averages), cutting rendered-frame replay CPU from `31.60 ms` to `11.05 ms` p50, whole `pool_walk` builds from `3.78` (`5.45 ms`) to `0.05` (`0.12 ms`) per present, and `g_ghost` from `9,419` entries (`961,272` puts) to `421` (`525` puts).

## Shaders

- The global and game archives in `SB/Content/Paks/pakchunk0-Sage.pak` contain 195,789 LZ4-compressed records. The split yields 98,352 keys, including eight ray-tracing modules in seven global records. The paired hit group contributes two independently keyed modules. See [LZ4-compressed Sage archives](../../../docs/reference/shaders.md#lz4-compressed-unreal-shader-archives-with-switch-2-records) and [Unreal LSLG ray-tracing hit groups](../../../docs/reference/shaders.md#unreal-lslg-ray-tracing-hit-groups).
- The game selects near-zero depth. The profile sets `depth_mode zero` so the offline pipeline bases use the same vertex entry point.
- The selected Mac build now has all 4,581 requested keys ready. It includes the 20 keys recorded during the first run's cinematic and beach. The build ran from a copy of the checkpoint save and requested no new shader keys through the beach sample.
- **Resolved.** Global compute keys `4f1e8ffd9d9d3bbd` and `2051349ea7ba3756` use [signed buffer image min and max](../../../docs/reference/shaders.md#signed-buffer-image-min-and-max-sureds32). Both compiled into Metal libraries with signed buffer image bindings. The checkpoint run did not establish execution of those kernels.
- The host's normal 1920×1080 DLSS substitute uses temporal MetalFX. It falls back to bilinear scaling for the separate 1920×2048 output for which MetalFX refuses a scaler.
- **Open.** Native RT execution remains unsupported: all eight stock UE4 global RT modules advertise 64 bytes at module scope and zero per-entry stack bytes, `4852fee9e18ea003` is a kind-5 any-hit callback (`RET.ABS.NODEC R6` at `+0xe0`, whereas the current scheduler's bodies return through `R4:R5`), and both ray-generation shaders load the scene address indirectly via `c[3][0x420]` with nonzero flags/SBT parameters in `R37`. Full shader builds now skip `rt_library_b` with `[RED]` instead of stopping on these modules ([Unsupported ray-tracing modules in full shader builds](../../../docs/reference/shaders.md#unsupported-ray-tracing-modules-in-full-shader-builds)). The opening test covers the selected raster and compute library.

### Compute shaders refused for their image handles (3decker-NX)

The phone's translator refused most of this game's compute shaders: it could not tell which image they use, because Unreal Engine 4 adds an offset kept in the shader's own constants (`c[1]`) to a uniform buffer's address before it loads the handle. The profile's `shader_uniform_handles spilled` follows that form, and also an address the shader parked in local or shared memory first.

- **Counted by asterwake, not by us** (742896d0 and 0392e47e, GPL-3.0; its own translator): of 13,011 compute shaders 11,876 were refused; 11,765 have this form, and 111 more keep the address in local or shared memory first.
- **Measured here:** on made-up shaders with the same instructions, our translator names the right image with the key and does not without it (`dm/tools/tests/test_uniform_handles.py`). No shader of the game went through it: there is no copy of the game here.
- **The 111:** followed since the translator took asterwake's change (0392e47e), on made-up shaders here too. Not checked on the game's own.
- **A pack made before:** plays as it is; the game's page offers the new shaders (`remake_offer older`). The profile has no shader tables, so without that row a pack already made would never get them.
- **Expected, not seen:** Prepare should go to the end and the picture should be closer to right than the washed out white asterwake describes. Nobody has run it with this change, and it says nothing about whether the game can be played. Every copy prepared before has to be prepared again, once.

## Driving it on the Mac

Build the development host and the recorded opening shaders with `scripts/build_ipa_from_nsp.py <game folder> --platform mac --seen-shaders`, then use its printed run command. Accept the first-run settings with A and close the reward cards with B where indicated. At the title, choose New Game and a difficulty. Hold ZR when prompted in the pod.

## Address space

The SDK's existing constructor matcher reduces the node area to 62 MiB. On the Mac, the host opens a 128 GiB alias region for Switch 2 games; Unreal reserves 62 GiB at alias `+0.06 GiB` from `main+0x87cb254` (in nxnative, the first 15 seconds of the Mac boot before its `ue_malloc.py` fix mapped 1.85 GiB and opened up to `+38.65 GiB` with Unreal's own `FMallocBinned3`).

The shared `ue_region.py` matcher now locates the reservation (`main+0x87cb250` size store, `main+0x87cb254` `AllocateAddressRegion` in `nninitStartup`'s `0x87cade0`, reached via `-SageVirtualAddressSpaceSize=` and chained `b` linker veneer `0x4adcc0` → `0x7faac5c` → `0x87cade0`), and nxnative's `ue_malloc.py` locates `FMallocBinned3` (constructor `main+0x87ed600`, called at `main+0x8862060`, vtable `main+0xd779bb8`, slot 19) after widening its `add` → `str` scan window to 128 bytes. **This tree's `ue_malloc.py` has the `ue_region.py` part of that work but not the wider window (it scans 48 bytes), so here the constructor is not cut and the game's own allocator runs.**

### Start-up crash on Android with the 4.375 GiB region (3decker-NX, reports #285 and #577)

One phone (Adreno 735, 12 GB). First an `nn::diag` abort on the 62 GiB reservation (#285, before `ue_region.py` knew this build's option). With the reservation cut to fit, the game stopped before its first picture (#577; two logs give the same addresses): SIGSEGV at `main+0xbb5da10`, a read of `0x30d8`, a null base plus `0x30d8`.

- **Read from the log.** The return addresses, without their pointer authentication bits, are `main+0xbb5d990` (lr), `main+0x87cb924`, `main+0x87edec8` and `main+0x8862064`. The last is the instruction after the constructor's call and the one before it is in the constructor, `0x8c8` past its start: `FMallocBinned3`'s own constructor was running. The stack holds the engine region's cut size (`0x104000000`, 4.06 GiB) beside the constructor's request (`0x940000000`, 37 GiB) at `0x4015290000`, whose end (`0x4955290000`) is far past the guest block's end (`0x4140000000`).
- **Inference.** The 37 GiB cannot come out of a 4.06 GiB region, and the engine's code goes on with the null it got. The function at `main+0xbb5da10` was not disassembled. An allocator pointer never published by a cut constructor (nxnative's fix for Unreal Engine 5.7.3) is not this crash: the constructor was not cut.
- **Change (2026-12-24, not tested).** `mem_alias 0x1000000000`, `mem_reserve 0x1028000000`: the engine region keeps its 62 GiB and the 37 GiB fit in it. Banana Native runs the game with these sizes, and its `ue_malloc.py` scans the same 48 bytes, so its runs should be on the game's own allocator too. On an AYN Thor it got through the intro and into the beach combat, with severe picture errors, GPU losses in several runs and a low-memory kill at the default settings (the stronger RAM saver got past that). Its Vulkan fixes for the game are not part of this change. A pack made before does not have to be prepared again: the memory sizes are not in its rewrite key.
- **If `ue_malloc.py` gets the wider window**, this game changes to the host's allocator, a combination nobody has reported running on Android: check it on a phone first. It also costs every player a new Prepare of the code of every Switch 2 game: `ue_malloc.py` is one of the `REWRITER` files (`scripts/pack_android.py`) whose bytes go into each module's key, so the key of any module changes and the old one no longer counts (checked with `rewrite_keys`, 2026-12-24). A copy in `rewriter_equiv` would avoid that, but it stands for identical output, which this game's is not. Best done together with another change of a `REWRITER` file.

**Open.** An Android run with the 64 GiB region. An iPhone has no room for it (this fork builds for Android only).

## Found on this game

- [Unreal's engine address region and its options](../../../docs/reference/memory.md#unreals-engine-address-region-and-its-options) (`dm/tools/ue_region.py` now follows chained `b` linker range-extension thunks in >128 MiB `.text` binaries)
- [Unreal's FMallocBinned3 replaced by the host allocator](../../../docs/reference/memory.md#unreals-fmallocbinned3-replaced-by-the-host-allocator) (nxnative's `dm/tools/ue_malloc.py` scans up to 128 bytes from `add` to `str`, stopping at `ret` / `retaa` / `retab`; this tree's does not)
- [Retired buffer textures and `MTLTextureTypeTextureBuffer` pool-table churn](../../../docs/reference/frame-rate.md#retired-buffer-textures-and-mtltexturetypetexturebuffer-pool-table-churn)

## Preparing stops at one stream (3decker-NX)

Reports #1660 (1.8.3) and #2948 (1.9.1), the same phone: Prepare stops in the split with `decoder request 6336 (2589 → 263071 bytes) timed out`, the same request both times, after 6,335 good answers. The game's own Oodle never comes back from that stream, so Retry cannot help; why is not known (no copy of the game here). Since then the ooz decoder in the app reads a stream the game's decoder does not answer or ends on, and the split goes on with a new game decoder (`shader_split.py` `second_decoder`, at most 24 streams); split.log says each. What it decodes is checked as the game's is. Not run with this game.

## The GPU hang in the opening (3decker-NX, cause not known)

Reports #7936, #7940 and #8019 (one phone model, Adreno 825, Turnip v27 R4, app 2.1.4): the device is lost when the opening cutscene lands on the planet, at frames 5308, 5050 and 5064. asterwake's public issue 154 has the same thing on an Adreno 840 with another Turnip (frames 4987, 4996 and 5372), so it is neither one phone nor one driver.

- **What the logs say:** the submission that does not end is the frame's main graphics one each time: 242 to 249 draws, handed over in two parts. In asterwake's log, which goes on after a hang, submissions 11240, 11244, 11248 and 11256 hang, which is that same one in the frames that follow (11252 is not reported). So it looks like the scene's work does it again and again, not a rare race. No log names the pass or the dispatch.
- **Different settings changed nothing:** the three reports have different ones.
- **What may matter, not proven:** until 2.1.5 most of its compute shaders were refused and their dispatches skipped (Compute shaders refused, above), so later work can read buffers nothing filled. No log from a copy prepared with them exists yet.
- **What is needed:** a report from 2.1.5 or later, prepared again with the new shaders, with **Note where the graphics stop** on (`DM_VK_CRUMBS=2`; on by default in this game until the cause is fixed, and the player can turn it off: it costs two barriers a dispatch and pass). Those barriers can also hide the stop: if the reports end with it on, that alone does not show the cause is fixed. The engine then names the last pass or dispatch the GPU began, and keeps the dispatches that got no memory for a buffer (`DM_VK_HANG_DISP`, on with few lines in this game).
