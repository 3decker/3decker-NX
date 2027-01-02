# Eiyuden Chronicle: Rising

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #685](https://github.com/davdxpx/peanuts-kits/pull/685) (b250a1c0, by boomerkuigi; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: OnePlus 13s (Adreno 830), Turnip: about 17 minutes at the game's 30 fps and 12 minutes with the 60 fps cap.
>
> - Only the update 1.02 (`v131072`) is accepted.
> - It has only been played with a Turnip driver.

Update `v131072` (display 1.02) over the base game, SDK 13.3.2. **Unity 2020.3.25f1** IL2CPP game, published by 505 Games, on **NVN** with FMOD.
Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Runs on one phone with Turnip: about 17 minutes at the game's own 30 fps and about 12 minutes at a 60 fps cap with kit 1.0.0, and 10 minutes with kit 1.0.1,
which set the depth mode and, by mistake, a 60 fps start that the app does not apply (Frame rate, below). The player found the game's speed normal at 60, and loading a save, sound and cutscenes good.

## Builds

| Version | main | sdk | subsdk0 |
|---|---|---|---|
| `v131072` (1.02) | `39dc785d9073c22bd0379d979532ee1a` | `357efc198e728cb5d55265aff304f03c` | `a8cb97803f7f442a3b6cce1c7cd4ee4a` |

The base game alone is not registered.

## Shaders

64,168 shaders (vertex 32,045, pixel 32,049, compute 73, geometry 1) from Unity's `Shader` and `ComputeShader` objects, 11 of them the player's own in `main`.
`shader_files.tsv` lists the files that hold shaders: the targeted split reads 9 of 689 files and gives the tables byte for byte.

## Memory and frame rate

- **Memory:** the alias region was mapped up to +8.25 GB, over the survey's 4.375 GB. The layout is the one of THE HOUSE OF THE DEAD: Remake and
  AI: THE SOMNIUM FILES - nirvanA Initiative (both Unity 2020.3): a 16 GB alias region, address space only. `mem_used` covers the rewritten modules (84 MB).
- **Frame rate:** the game asks for present interval 2 (30 fps). The kit starts at a 60 fps cap paced by the display, marked experimental; 30 and Game owned
  are choices. Kit 1.0.1 had `fps_limit 60`, with which app 0.2.3 does not pace by the display (`optInPresentRate` in `Profile.java`), so its caps did
  nothing and the game's own 30 stayed. 1.0.2 goes back to the rows of 1.0.0, which the two 60 fps runs used. At 60: median frame 16.6 ms. Game speed was judged by eye, not timed. The 30 cap has not run.
  The public FPSLocker patch for this build changes only the frame times that the game's dynamic resolution aims for; this kit has no such patch.
- **Long frames:** after the first two minutes, 64 in the 30 fps run (56 over 40 ms) and 271 in the 60 fps run (107 over 40 ms, 38 over 100 ms).
  In the longest ones the game's own main thread was busy.
- `pool_giveback async` is taken from Eiyuden Chronicle: Hundred Heroes, not compared with sync here.

## Tested on

OnePlus 13s (CPH2723, Snapdragon 8 Elite, Adreno 830, 16 GB, Android 17), 2027-01-01, kit 1.0.0 from its `.pnk` in Peanuts Native 0.2.3, Turnip Gen8 patched
V41 (driver ID 18). Play times are counted from the frames shown. No crash, and the game wrote its saves.

| Frame rate | Time | Average | 1% low | Stutters | Power | SoC peak | Footprint peak | GPU memory peak |
|---|---|---|---|---|---|---|---|---|
| 60 cap, mostly very light scenes | 6 min | 59.6 fps | 47 fps | 12 | 2.0 W | 105 C | 3,075 MiB | 1,278 MiB |
| Game owned | 17 min | 30.0 fps | 26 fps | 38 | 4.1 W | 103 C | 2,790 MiB | 1,565 MiB |
| 60 cap | 12 min | 59.0 fps | 40 fps | 93 | 4.9 W | 83 C | 2,817 MiB | 1,604 MiB |

The same phone, 2027-01-01, kit 1.0.1: 10 minutes by the player's report, no log. Loading a save, sound and cutscenes good.

## Open

- Kit 1.0.2 itself has not been run; its frame rate rows are those of 1.0.0.
- The 30 fps cap, game speed against a clock, and sessions longer than 17 minutes.
- Qualcomm's driver and other devices: not run.
