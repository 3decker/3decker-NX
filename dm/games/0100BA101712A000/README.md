# Ooblets (`0100BA101712A000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #700](https://github.com/davdxpx/peanuts-kits/pull/700) (c10ed270, by mrsnicoleahall; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor (Adreno 740), Turnip 27.0.0-R2: about 12 minutes of play at the game's 60 fps and with the 30 fps cap.
>
> - Only the update 1.4.45 (`v1376256`) is accepted.
> - It has only been played with a Turnip driver.

Update `v1376256` (display 1.4.45) over the base game, SDK 13.3.5. **Unity 2020.3.25f1** IL2CPP game with Addressables, on **NVN** with FMOD.
Modules `main`, `subsdk0` and `sdk`. No add-on content.

## Status

Plays on Turnip at the game's own 60 fps: about 12 minutes of play with kit 1.0.1 (8 at the 60 fps cap, 4 at the 30 fps cap) and about 12 minutes with a first
build of this kit that had no caps and no depth mode, all on one device. No crash and no `[RED]` line.

## Builds

| Version | main | sdk | subsdk0 |
|---|---|---|---|
| `v1376256` (1.4.45) | `11e2a6b6068c7f7ee9f863c9299f6e04` | `3644a6760469451cabc99f00c540acc2` | `d0f13015e5badf2243d60a2bc9b978dd` |

The base game alone is not registered. The profile has no patches of its own.

## Shaders

8,547 shaders (vertex 4,243, pixel 4,247, compute 56, geometry 1) from Unity's `Shader` and `ComputeShader` objects. `shader_files.tsv` lists the files that
hold shaders: the targeted split reads 50 of 563 files and gives the same tables as the full one, byte for byte.

## Memory and frame rate

- **Memory:** the alias region was mapped up to +6.76 GB, over the survey's 4.375 GB. The layout is the one of AI: THE SOMNIUM FILES - nirvanA Initiative
  (the same SDK build): a 16 GB alias region, address space only. The process's footprint peaked at 2,509 MiB.
- **Depth mode:** the game sets near = 0, so the profile has `depth_mode zero`.
- **Frame rate:** the game asks for present interval 1 (60 fps). The kit starts at a 60 fps cap, marked experimental; 30 and Game owned are choices.
- **Game speed:** the same timed walk from the same corner (1 and 2 seconds) ends at the same spot at 60 and at 30.

## Tested on

AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 16 GB, Android 13), 2027-01-01, in Peanuts Native 0.2.3 from the kit's `.pnk`, Turnip 27.0.0-R2 (driver ID 18),
docked mode. An existing save of this version was loaded.

| Kit | Frame rate | Play | Typical | Lowest 5 s | GPU time a frame |
|---|---|---|---|---|---|
| 1.0.1 | 60 cap | 8 min | 59.6 fps | 44.9 fps | 8.9 ms |
| 1.0.1 | 30 cap | 4 min | 29.8 fps | 29.6 fps | 7.4 ms |
| 1.0.0 (not released) | Game owned | 12 min | 59.6 fps | 56.7 fps | 10.3 ms |

Typical is the median of the log's 5 second windows. The windows in which the cap was changed are in the 60 row. The SoC peaked at 95 to 97 C while charging.

**Played:** the farmhouse, the first town by day and night, its shops, the farm, talking, picking things up, the menus, and the game's own saving. Handheld mode
ran for under a minute at 60 fps.

**Long frames:** in the 12 minutes with kit 1.0.1, 58 were logged, 10 of them over 40 ms and 9 over 100 ms (the longest 264 ms).

## Open

- Qualcomm's system driver and other devices: not run.
- Handheld mode: only looked at, not played.
- A dance battle, the other regions and sessions longer than 14 minutes: not played.
- Sound: an audio stream ran, nobody listened to it in these runs.
