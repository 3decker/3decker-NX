# Eiyuden Chronicle: Hundred Heroes

> **3decker-NX:** profile from [boomerkuigi's fork of davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/d08b3a48/kits/0100ED9018F3E000) (d08b3a48, by boomerkuigi; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: OnePlus 13s (Adreno 830), Turnip Gen8 V41: 27 minutes at 30 fps and 10 minutes with the 60 fps cap, no crash.
>
> - Only the update 1.0.7 (`v458752`) is accepted.
> - Short hitches are expected. The app starts it at 60 fps, which makes the phone hot: 30 can be chosen in the game's settings.

Update `v458752` (display 1.0.7) over the base game, SDK 16.2.6. **Unity 2021.3.32f1** IL2CPP game, published by 505 Games, on **NVN**
with CRIWARE (Unity's own FMOD is in `main` as well). Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 732, Adreno 740), app 2.1.4. The longest run is of 6 minutes. #7998, #8079.
- No report of a problem.

## Status

Runs on one phone with Turnip: 27 minutes at the game's own 30 fps (kit 1.0.0), 6 minutes with `pool_giveback async` (1.0.1), and 10 min 40 s at an
experimental 60 fps cap (1.1.0). The player started the quest, went outside the town and fought battles, and confirmed music, movies and cutscenes with sound,
loading a save after a restart, and the add-ons.

## Builds

| Version | main | sdk | subsdk0 |
|---|---|---|---|
| `v458752` (1.0.7) | `f55824f5201dd7042f35ef8c2c499f87` | `a5cb2175cad2ca2afdd4c13577dbd079` | `220d36873cbb6d5dc39a9a37127ea80d` |

The base game alone is not registered.

**Add-ons:** The Chapter of Seign (`0100ED9018F3F006`), The Chapter of Marisa (`0100ED9018F3F007`) and the five small bonus packs
(`…F001` to `…F005`). The bonus packs hold no shader.

## Shaders

21,773 shaders (vertex 10,028, pixel 10,032, compute 1,713) with both add-ons, from Unity's `Shader` and `ComputeShader` objects, 11 of them
the player's own in `main`. Four are a material of The Chapter of Seign ("Kaeru Lit"): a dump without that add-on has 21,769, and
`shader_optional.tsv` lists the four. Every other row is the same with and without the add-ons.

`shader_files.tsv` lists the files that hold shaders. With the add-ons, the targeted split reads 437 of 11,681 files and gives the tables byte
for byte. Without them it is not taken (the four rows name a file the dump lacks) and every file is scanned.

On a PC all 21,773 translate, and the 27,123 SPIR-V modules are valid for `spirv-val --target-env vulkan1.3`. The library is 225.6 MB.

## Memory and frame rate

- **Memory:** `mem_reserve`, `mem_alias` and `mem_stack` are Sea of Stars' layout (`01008C0016544000`, Unity 2021.3, SDK 16.2.0: 16 GB alias,
  2 GB stack, address space only). In 27 minutes the alias region was mapped up to +6.28 GB, over the 4.38 GB of the survey's smaller guess, and
  it was still growing slowly (+5.01 GB early on, +5.77 GB about 15 minutes in). The 10-minute run at 60 fps reached
  +7.02 GB.
- **Frame rate:** Game owned keeps the game's own pacing: present interval 2 (30 fps) in play, interval 1 (60 fps) for short stretches. Kit 1.1.0 also
  offers 30 and 60 fps caps, paced by the display and marked experimental. At 60: median frame 16.61 ms, p95 17.2 ms, with short hitches from the pool placements
  below. After about 10 minutes the phone slowed from heat. The player walked at both caps and found both fine, by eye;
  there is no log of the 30 cap.
- **Long frames:** after the first two minutes, 465 in about 24 minutes, 322 of them over 40 ms. 245 had a memory pool placement of 5 ms or more, nearly
  always one 32 MB pool (median 46 ms); no profile key covers that. 37 more had a pool give-back of 5 ms or more without one, which
  `pool_giveback async` (kit 1.0.1) is for: in minutes 2 to 5 of each run, 10 long frames had one with 1.0.0 and none with 1.0.1.
  All long frames went from 102 to 85 in that window, those over 40 ms from 48 to 66: not the same route (median draws 440 and 748 a frame), and the
  screen was being recorded in the second run. The two longest, 526 and 375 ms, were the render thread waiting for the game's main thread.

## Tested on

- OnePlus 13s (CPH2723, Snapdragon 8 Elite, Adreno 830, 16 GB, Android 17), 2026-12-31, kit 1.0.0 from its `.pnk` in Peanuts Native 0.2.3,
  Turnip Gen8 patched V41 (driver ID 18): 26 min 56 s played. 31.2 fps on average, 1% low 26 fps, 41 stutters, **4.1 W** on average. Memory
  footprint peak 2,719 MiB, GPU memory 1,075 MiB; the chip reached 106 C and Android's thermal status 2 of 4, that while the
  shaders were being prepared before the first frame. No `[RED]` line, no crash. The game
  was put in the background and resumed twice. The game wrote its save, and all seven add-ons were given to it.
- The same phone, app and driver, 2026-12-31, kit 1.0.1, shader cache cleared before the start, screen recording on for most of it: 6 min played, 31.6 fps on
  average, 1% low 24 fps, 24 stutters, 4.9 W on average. Footprint peak 2,834 MiB, GPU memory 1,276 MiB, alias region up to +5.76 GB. 128 give-backs,
  all on the worker thread. No `[RED]` line, no crash.
- The same phone, app and driver, 2026-12-31, kit 1.1.0 at the 60 fps cap: 1 min 43 s played, 57.5 fps on average with loading, 1% low 21 fps, 35 stutters, 6.7 W on
  average, the chip at 103 C at most. No `[RED]` line, no crash.
- The same phone, app and driver, 2026-12-31, kit 1.1.0 at the 60 fps cap: 10 min 40 s played, 57.9 fps on average, 1% low 25 fps, 146 stutters, 6.65 W on average,
  the chip at 104 C at most. The last 55 seconds ran at 43 to 56 fps as the phone got hot (Android thermal status 1, then 2). With about 1,920 draws a frame the GPU
  took 10 ms earlier in the run and 18 ms then. The GPU clock was not readable. No `[RED]` line, no crash.

## Open

- Frame times at the 30 fps cap. At 60 fps: game speed against a clock, cutscenes, minigames, timed button presses, and whether the phone settles or slows further after 10 minutes.
- Kit 1.0.1 in a session longer than 6 minutes.
- A session longer than 27 minutes, and later areas.
- Qualcomm's driver and other devices: not run.
