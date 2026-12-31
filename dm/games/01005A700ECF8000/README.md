# Sunless Sea: Zubmariner Edition

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #627](https://github.com/davdxpx/peanuts-kits/pull/627) (cd7bbbea, by boomerkuigi; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: OnePlus 13s (Snapdragon 8 Elite), Turnip T30: three runs of 7 to 11 minutes, 60 fps after loading.
>
> - Only the update 1.0.0.6 (`v131072`) is accepted.

Update `v131072` (display 1.0.0.6) over the base game (`v0`), SDK 9.4.1. Failbetter Games' **Unity 2018.4.16f1** IL2CPP game, published
on Switch by Digerati, on **NVN** with FMOD. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`. The closest profile is
Monster Sanctuary (`0100A0F00DA68000`, Unity 2018.4.23f1): its `sdk` and `subsdk0` are the same builds.

## Status

Plays at 60 fps after loading on one phone with Turnip. The player confirmed picture, sound, and saving and reloading,
and over the first two runs below left the starting port, sailed, won a fight against a crab and used all the menus without a fault.

## Builds

| Version | main | sdk | subsdk0 |
|---|---|---|---|
| `v131072` (1.0.0.6) | `4489b63f8f7faa49a20f0eba38215715` | `290c9a04234847a176aa1c375c16af99` | `fbb0b46fb4fdbf4be47b76f2285f53ed` |

The base game alone (`v0`) is not registered.

## Shaders

1,536 shaders (vertex 771, pixel 750, compute 15): 1,531 from Unity's `Shader` and `ComputeShader` objects in 5 of the 38 RomFS files
(`shader_files.tsv`), and 5 of the player's own in `main`. The targeted split reads only those 5 files and gives the tables byte for byte. On a PC all 1,536 translate, and the
1,564 SPIR-V modules are valid for `spirv-val --target-env vulkan1.3`. The Vulkan library is 3.6 MB.

## Memory and frame rate

- **Memory:** the NPDM declares 32 MB of system resource and a 39-bit address space (read, not guessed). `mem_reserve`, `mem_alias`,
  `mem_stack` and `app_pool` are the survey's guesses, the values Raging Loop, FINAL FANTASY CRYSTAL CHRONICLES Remastered Edition and
  Monster Sanctuary use. In 11 minutes the alias region was mapped up to +3.21 GB, under the 4.38 GB of `mem_alias`. No `mem_used` is needed.
- **Frame rate:** the game asks for present interval 1 (60 fps) itself, so no frame rate key is set. The start and loading run at about 20 fps.
- **Long frames:** after the first two minutes, 210 in about 9 minutes, none over 92 ms: 63 with a pool give-back of 12 ms or more, 63 with
  a 32 MB pool placement, 76 with the game's threads waiting on each other. With `pool_giveback async` (kit 1.0.1) the first
  group is gone. From 120 to 430 s of each run: 16.8 long frames a minute with 1.0.0, 7.0 with 1.0.1 (longest 92 and 65 ms). One run each,
  not the same route.

## Tested on

- OnePlus 13s (CPH2723, Snapdragon 8 Elite, Adreno 830, 16 GB, Android 17), 2026-12-31, kit 1.0.0 from its `.pnk` in Peanuts Native 0.2.3,
  Turnip T30 (driver ID 18): 11 min 32 s from the start. Frame time median 16.61 ms, 56.1 fps on average
  with loading, 1% low 20 fps. Memory footprint peak 1,378 MiB, GPU memory 965 MiB; the chip reached 103 C. No `[RED]` line.
- The same phone, app and driver, 2026-12-31, kit 1.0.1: 7 min 20 s from the start, 54.1 fps on average with loading, footprint peak 1,331 MiB,
  the chip at 97 C at most. No `[RED]` line, no crash.
- The same phone, app and driver, 2026-12-31, kit 1.0.1, on battery: 11 min 20 s from the start, 56.2 fps on average with loading, **3.0 W** on
  average (0.57 Wh used), footprint peak 1,391 MiB, the chip at 99 C at most. After 120 s: 9.9 long frames a minute, none with a give-back
  (22.2 a minute in the whole 1.0.0 run). No `[RED]` line, no crash.

The three runs together: 30 min 12 s, 55.6 fps on average with loading; 18 min 40 s of it on kit 1.0.1. Power is from the last run
only: the phone was charging in the first two.
Battery temperature (Android's battery history, a few readings a run): 35.5 to 38.8 C in the first run and 41.1 C in the second, both
charging; 38.4 C in the third, on battery.

## Open

- `pool_giveback async` in a session longer than 12 minutes.
- Later areas of the game, and zubmarine travel: not reached.
- Qualcomm's driver and other devices: not run.
