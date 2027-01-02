# Outbound (`0100ED9024EB8000`)

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #2001](https://github.com/igawa6/peanuts-native/pull/2001) (f451f015, by stiben7; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Odin 2 Portal, Turnip T30: 60 fps.
>
> - Only the base game v0 is accepted, with no update.

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Merged update v589824 and DLC `0100ED9024EB9001`, SDK 20.5.29. Unity 6000.0.60f1 IL2CPP with the Universal Render Pipeline, on NVN. The display version is not known (a dump has no control data; `?` in the `build` row).

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 740, Adreno 750), app 2.0.1 to 2.1.4. The longest run is of 11 minutes. #3566, #8008.
- **Problems: 1 report**: 1 of wrong graphics. All from device models where it also works.

## Status

- **Current:** plays on an Odin 2 Portal (Snapdragon 8 Gen 2, Android 13) on the Mesa Turnip driver (T30). I test it: it runs at 60 fps and works perfectly, also with the settings mods on.
- On the first run some textures and effects appear late while pipelines are linked for the first time (59 links, none failed).
- **Not tested:** the system GPU driver; a long session; a Mac or iOS run.

## Builds

| Module | Build ID |
|---|---|
| `main` | `2ecb6f3f7696f3c4378807a5ba5447ce` |
| `subsdk0` | `1e59dde5383b9cfb60f3e67e92add78b` |
| `sdk` | `a5813da32d12ef17099152ca79c9b24d` |

## Shaders

- **Current:** `shader_split.py` finds 16,580 shaders in the game's files with no new reader and no `[RED]` line.

## Memory

The survey's guess: `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `app_pool 0xCD500000`.

## Graphics settings

The Switch URP asset renders at scale 0.6 (FSR upscaling), with main light shadows off; the quality level uses mip limit 1 and LOD bias 0.65. Ten settings mods (full textures; draw distance, resolution and shadows in three steps each) patch these values in place, default off. I test them and they pass. The mods are not part of the repository; the loader and the mods are in #2007.

## Open

- **Open:** frame times for each mod step are not measured.
