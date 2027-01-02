# Devil May Cry 5 (`0400CA902660C000`)

> **3decker-NX:** imported from Cherry Native `cherry-v1.2.0-352` (skoghostz; GPL-3.0), which took it from nxnative (seedds; MIT) on 2026-12-13; not yet tested here. The profile, its notes below and the results they report are nxnative's (Mac runs) as Cherry Native carries them; nothing in them was run on 3decker-NX's Switch 2 side or on Android yet.

> **3decker-NX:** the profile ships no shader tables (nxnative makes them from each dump): Prepare scans the whole dump for its shaders and takes the split's tables as the profile's (`ShaderLibs.adoptSplitTables`), so the first Prepare is slower than for a game with tables. Not imported: `pso_manifest.tsv.gz` (the Mac's prewarm list; nothing on Android reads it). Links to `docs/` and to Switch 1 profiles below point into nxnative's tree, which this folder does not carry.

Switch 2, v1.1.0 from the NUP's `v0` record. Capcom's RE Engine uses Havok and Wwise on Nintendo SDK 21.4.3 (`Ounce`) and NVN2 API 231.39. The Mac development host reached the first controllable scene of Nero's prologue. The [profile](game.tsv) uses the shared host and rewriter.

## What it needs

| Setting | Why |
|---|---|
| `modules main subsdk2 sdk` | `subsdk2` is NintendoSDK_movie. The host supplies the imports `main` needs from `subsdk0` (C / libc) and `subsdk1` (NintendoSDK_DLSS). |
| `mem_reserve 0xA28000000`, `mem_alias 0xA00000000`, `mem_stack 0x10000000` | Startup reserves 32 GiB at `main+0x5b29ef4` and another 6.47 GiB at `main+0x6c9e010`, reaching 38.61 GiB into the alias region. The 40 GiB layout reached the prologue on the Mac. The heap request was 0.12 GiB. |
| `app_pool 0x240000000`, `sys_resource 0x1400000` | The Switch 2 application pool is 9 GiB. The NPDM declares 20 MiB of system resource and enables virtual address memory. |
| `romfs_marker re_chunk_000.pak`, `zip_store .pak:.metallib`, `shader_groups re_chunk=sdf` | The two RE Engine PAKs contain [SDF shader definitions](../../../docs/reference/shaders.md#sdf-definitions-in-re-engine-paks). |
| `depth_mode zero` | The boot log shows the game selecting near = 0 at NVN device initialization. |

## Mac validation

First-start setup includes the age prompt and a data collection agreement. Scroll to the bottom to reveal the consent choices. On the title screen, press A, select Nero/Dante/V, and start the campaign. The standing sample was taken at the start of the prologue without moving Nero.

The split found 103,322 shaders. The development library compiled all 719 shaders selected for the tested route on chain `6cd714702b19`. An earlier library was missing shaders for the first-start UI, the campaign-selection background, and parts of Nero's model. The expanded library rendered the agreement text, the campaign-selection background, and Nero's model. The final standing run reported no missing shader loads.

On an Apple M6 Mac at a 1280×720 drawable (macOS 27.2.1, Xcode 27.2), the title and the standing prologue each reached **60.0 fps** in a 10-second display-link sample. Median game frame time in the prologue was 16.66 ms. Two Metal residency commits took 103 and 152 ms during loading, before the measurement.

## Open

- The full shader library, later gameplay, and iOS remain unverified. The Mac run exercised the 40 GiB alias layout. A device still needs to confirm it can reserve that address space.
- The game enables [float blend clamp](../../../docs/reference/nvn-objects.md#float-blend-clamp-nvncommandbuffersetfloatblendclamp), which Metal cannot reproduce on overflow. The checked scenes showed no visible effect from it.

- **3decker-NX: memory maps at the start (being tested).** Reports #3564 and #3568 (2.0.0, Adreno 830, Turnip Gen8 V39) crash inside the driver's compiler in the first start, while several compute shaders compile at once for 43 to 56 seconds each: `memory maps: 57223 of 65530` and `55009 of 65530`, all but 39 outside the guest block. #3568's next start went up to 61,707, made its 56 pipelines in 194 s and played. The option **Prepare the graphics calmly** (`DM_VK_PREPARE_SLOTS=2`, as in Resident Evil Requiem) lets two compile at once; one can take about 28,000 maps, so two should fit. It is off by default: nobody has run it, and the first start would take minutes longer. It does nothing on Qualcomm's driver, where four at once is the floor (`vkpg_hold_cap` only raises). Reports #3056 (device lost, Qualcomm's driver) and #3114 (abort while playing, every pipeline already made) are other faults.
- **3decker-NX: lists without memory (being tested).** Reports #2390, #2399, #2414 and #2439 all show `storage buffer at 0x... is not in placed guest RAM: it is not bound`. The memory handling made for [PRAGMATA](../0400C76024710000/README.md), the same engine, is on for this game too now (`vka_re_pools`). No new Prepare. Whether it ends the crashes inside the graphics driver of two of those reports is not known; not run with this game: no copy here.
- **3decker-NX: two pixel shaders the graphics drivers fail on (open).** Reports #2390 and #2399 (Adreno 825, two Turnip builds) and #3568 (Adreno 830, Turnip Gen8 V39) end inside the driver while it makes one pixel shader, `1a2932e4513227d0`. With another, `e2d0fdcf8f6b936f`, Turnip 29.12 stopped in #4469 (2.0.4), and in #3056 Qualcomm's driver refused its pipeline first (-13), then about eleven more, and lost the GPU. Two drivers with nothing in common fail on that second one, so our translation of it is suspected, not proven: no copy of the game is here to read it. Since 2.1.0 a shader the driver crashed on twice is left out with its draws, so the third start should get further. No report of this game comes from 2.1.0 or later. To find out: whether, on the newest version, the third start goes past the point where the first two closed.
