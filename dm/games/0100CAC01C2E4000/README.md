# Mighty Morphin Power Rangers: Rita's Rewind

<!-- PEANUTS: Android profile and bring-up notes for Rita's Rewind. -->

## Status

Update 1.0.7 reached playable Story Mode on the current Android NVN renderer. Stock Qualcomm ran the opening, menus and combat training as the Red Ranger. Turnip R2 ran the opening, character selection and the first fight in Robo Rita's Palace, then reached the following dialogue. Both runs started with empty Vulkan pipeline caches.

The profile keeps Game owned pacing. The tested scenes ran at about 60 FPS. Alternate caps and absolute game speed have had no timing checks, so the profile offers only Game owned.

| Vulkan driver | Scene sampled after loading | Sample | Median | Slowest | Peak sampled PSS |
|---|---|---:|---:|---:|---:|
| Stock Qualcomm 512.676.53 | Combat training | 24.53 s | 16.68 ms | 16.69 ms | 1,927.2 MiB |
| Turnip 27.0.0-R2 | First fight and following dialogue | 24.52 s | 16.68 ms | 16.69 ms | 2,326.4 MiB |

Frame times are SurfaceFlinger present intervals for the game's surface. The windows exclude startup and level loading. Peak memory is the highest game-process `TOTAL PSS` from three `dumpsys meminfo` samples taken roughly 12 seconds apart in each window.

## Tested on

AYN Thor, Snapdragon 8 Gen 2, 12 GB RAM, Android 13. Stock Qualcomm Vulkan driver version `0x802a4035`. Turnip 27.0.0-R2 Mesa build `2648b2059f`. The tested host was based on `d55491d5ddfb`. Both runs produced pipeline keys and completed their samples without missing-shader or crash lines.

## Builds

| Version | Main NSO build ID | SDK |
|---|---|---|
| 1.0.4 (`v262144`) | `038a6f685078364bc2421b775a1919fa` | Nintendo SDK 17.5.4 (the same subsdk1, subsdk2 and sdk as 1.0.7); starts and runs on a Galaxy Z Fold 6, see "Start crash" |
| 1.0.7 (`v458752`) | `853cdb15aeb823f102f8a456570597aa` | Nintendo SDK 17.5.4 |

The profile loads `main`, `subsdk1` (NintendoSDK_movie), `subsdk2` (GLSLC), and `sdk`. The game imports EGL, and the tested scenes presented through NVN on the existing Android host.

## Shaders

The full file split scanned 589 RomFS files and found zero NVN shaders. A fresh boot with runtime capture produced 40 GLSLC outputs before player input. The split found 80 shader keys (40 vertex and 40 pixel), and all 86 Vulkan modules passed SPIR-V validation. The boot capture supplies the shader tables. Fast Prepare has no static shader files to target.

## Memory

The NPDM declares zero system resource memory. The default 64 MiB used-memory report led the SDK to request a `0xc9400000` heap. The host counted 82 MiB of loaded modules, so the heap request exceeded the application pool and the game aborted during startup at `main+0x7723f8`. Setting `mem_used 0x5200000` reports the measured module footprint and let the game complete startup with the original pool. The address-space split is the survey's estimate.

### Start crash

Update 1.0.4 could stop at the start on a Galaxy Z Fold 6 (Adreno 750, Turnip), before the first logo: an uncaught C++ exception from `operator new` on the main thread (`main+0x210f28` < `main+0x233700` < `main+0x230e74` < `main+0x98618` < `main+0x1cd8` < `main+0x22c35c`), with 33 MiB of the 3.13 GB heap free and 16 MiB asked. It came mostly on a cold start (the game's file out of the phone's page cache), now and then on a warm one.

The cause is in the game. Its main loop (`main+0x22c290`) runs as many 1/60 s ticks as real time asks for, at most 2 per frame drawn. The loader (`main+0x98560`) waits 10 ticks, then loads one step per tick: 10 sprite sheet files, then fonts. A decoded sheet stays in the heap until the render thread has made its texture, and the render thread gets the work of a frame only when the frame ends. `brawler.sprite` (step 4, 209 MiB of the heap) and `megazord.sprite` (step 5, more than 430 MiB) do not fit together. When both fall in the ticks of one frame the game always runs out; when a frame ends between them it does not. In 15 unpatched starts with a probe on the loader, the 8 crashes had both in one frame and the 7 good starts did not. Which one happens depends on whether each step before them took longer than a tick, so on the phone's speed at that moment. With each present slowed by 40 ms (`DM_TEST_PRESENT_LAG=1,40`) every step pairs up and the unpatched game crashes on a warm start too.

`patches.tsv` makes the loader wait 3 ticks after each sheet file, with the wait counter it already has. The next file then starts after the frame that made the last one's textures, and at least 300 MiB stay free. It adds at most 0.5 s to the loading. The rule also matches any other build where the function is the same. It does not match 1.0.7 or 1.0.6: see below.

**1.0.7 and 1.0.6 (reports #1689, #1692, #2144 and #2656, apps 1.8.3 and 1.8.6; Mali-G57, Adreno 644 and Adreno 830):** the same end, `operator new` of 16 MiB refused with 24.5 to 38 MiB of the heap free, on the main thread from the loader (`main+0x9e6a8` < `main+0x1cf8`; 1.0.4: `main+0x98618` < `main+0x1cd8`). Three of the packs were made by app 1.8.3 and one by 1.8.6, which had the rule, so its fingerprint (the function and its direct callees) is another one there. Those two `main` files were not at hand.

So the profile's application pool is 768 MiB larger than the console's (`app_pool 0xFD500000`, `mem_reserve 0x130000000`): the heap the SDK takes, pool less `mem_used`, is 3.88 GB instead of 3.13. How much is needed: with the wait of the 1.0.4 cut at least 300 MiB stay free while `megazord.sprite` loads from about 1,005 MiB, so that file takes at most some 705 MiB; more than 430 MiB of it were loaded when the game stopped, so at most some 275 MiB were missing. The rest is room for the files of the next ticks. Only address space grows: a page counts once the game writes it, so a phone uses more memory only in the starts that closed before. It needs no code of the game and no new preparation, and holds for every version. **Not run yet** (neither 1.0.7 nor 1.0.4 with it).

Two things that do not matter here: the host's 64 KB alignment of large blocks (`alloc_big_align`; the game crashes with it on and off) and how the 256 MiB memory pool is placed (whole or by parts). How the console avoids the case is not known; its slower loading would give the same pairing of steps on every start.

On the release list from 0.1.10 (`peanuts/release-titles.txt`, so in the default APK), with no readiness row. <!-- PEANUTS: on the 0.1.10 release list -->

## Open

- Absolute gameplay speed and alternate caps.
- Later missions, Zord and Megazord combat, local co-op, online play, earlier game builds and other devices.
