# Ni no Kuni: Wrath of the White Witch Remastered (`0100E5600D446000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #205](https://github.com/davdxpx/peanuts-kits/pull/205) (6919f4da, by murizada1; GPL-3.0-only). **Players' reports are mixed (5 that it works, 6 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: Retroid Pocket G2 (Adreno 735), Turnip 27.0.0-R2: from a new game to Motorville and the open world map, with saving and loading, 30 fps.
>
> - Only the update 1.0.2 (`v131072`) is accepted.
> - Its agreement and its save list are pages of the game itself: Android System WebView has to be turned on.
> - **Memory (2.1.6, not run on a phone):** on a vivo V2361A Android left 194 MB in one piece below 4 GB and the game did not start (report 6221). The app gives back the unused end of Android's region space there, which leaves 1,792 MB ([memory.md](../../../peanuts-docs/reference/memory.md)).

Update 1.0.2 (`v131072`) over the base game (`v0`). Nintendo SDK 9.3.1, 32-bit, Level-5's own engine on NVN. Modules `main`, `sdk` and `subsdk0` (NintendoSDK's movie library).

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 5 reports of 4 or 5 stars from 4 device models** (Adreno 740, Adreno 650, Adreno 722), app 2.0.4 to 2.1.4. The longest run is of 48 minutes. #4550, #5791, #5888, #7024, #7935.
- **Problems: 6 reports**: 6 that it closed or got stuck. 2 device models sent only problems.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `a32_thumb on` | [`game.tsv`](game.tsv) | `main` has about 9 KB of Thumb code besides its ARM code, entered from 117 places (3,032 instructions and nine table branches by nxnative's count). `dm/tools/a32t` translates it; after nxnative 47c77bc99 (seedds, MIT) |
| `offline_pages on` | [`game.tsv`](game.tsv) | the agreement at the first start and the save list are pages of the game's own HTML document, and the game reads the player's answer out of the address each ends on (`main+0x7fd904`, `main+0xbed50c`). Without them it stays at its logo. After peanuts-native #3848 (murizada1). The pages are in the game's file when this app imports it (its `html/` folder) |
| the reader of VFS3 version 1 | `dm/gfx/tools/ssr_vfs3_v1.py` | nearly all shaders are in `data.vfs`, zstd v0.4 frames; without it the split finds 4 of 2,163. From peanuts-native #3847 (murizada1) |

## Status

Its author plays it on a Retroid Pocket G2 (SG6275P, Adreno 735, 8 GB RAM, Android 15) with Turnip 27.0.0-R2, handheld, in test builds of Peanuts Native whose 32-bit engine is not this app's:

- From a new game to Motorville, 20.9 minutes: the game's own 30 fps held (mean 30.0, slowest five seconds 30.0), the logos, menus and films at 60 or changing between the two. 6 of 44,555 counted frames dropped, memory peak 1,217 MiB, the game was saved, no crash.
- A save loaded from the game's own list, in the Rolling Hills, 11.4 minutes: the same rate, 4 of 21,759 frames dropped, 1,207 MiB.
- At 60 fps with a translation mod on, 81 minutes: battles, the world map, the Dark Forest and Whispering Waterfalls, no crash. This profile keeps the game's 30.
- Preparing the three modules took 7 min 18 s there.

On a Mac, seedds/nxnative (which has its own profile of the game) played the opening films and reached Motorville; its 388 recorded pipelines are `pso_manifest.tsv` here, every shader they name in `shader_map.tsv`.

## Shaders

2,163 (1,060 vertex, 1,103 pixel) by both authors' splits. [`shader_files.tsv`](shader_files.tsv) names the files. [An older Level-5 archive gives no shaders](../../../peanuts-docs/reference/shaders.md#an-older-level-5-archive-gives-no-shaders-vfs3-version-1)

## Open

- Everything on a phone with this app: the Thumb code in our 32-bit engine, the pages, sound, saving.
- The base game alone is not registered.
- 60 fps: nxnative steps the engine at 60 with a change of its interval at `main+0xb52b18`; not brought.
