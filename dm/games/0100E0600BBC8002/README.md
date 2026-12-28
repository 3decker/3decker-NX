<!-- game facts: made by docs/gen_tables.py from android.tsv; edit android.tsv, not this block -->

> **3decker-NX:** profile from [ElHereward's fork of shirai91/nx2android](https://github.com/shirai91/nx2android/tree/9b024f7d/nxnative/dm/games/0100E0600BBC8002) (9b024f7d, by ElHereward; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's: what this page says below.
>
> - Only the update 1.01.19 (`v1`) is accepted.
> - `pacing fixed30` left out: its frame pacing.
> - `DM_FPS_CHOICE=1` left out: a frame rate choice in its menu.
> - `DM_MOVIE_ASYNC=1` left out: its movie decoder on a thread.
> - `DM_LAUNCH_PARAMS=u32:lang:en=0/ja=1/fr=2/de=3,0` left out: what the collection's first screen would tell the game, its language for one.
> - `fps_ceiling 30` left out: the first choice of its own frame rate menu.
> - Only GRANDIA II of the collection is here, on its own card, in the language the game picks.

# GRANDIA II (HD Collection)

![GRANDIA II (HD Collection)](https://github.com/shirai91/nx2android/blob/9b024f7d/docs/images/grandia-2.jpg)

| | |
|---|---|
| Status | **boots** |
| Title ID | `0100E0600BBC8002` |
| Tested with nx2android | `v0.5.1` |
| Tested build and device | 1.01.19 AYN Odin 3 (Snapdragon 8 Elite, Adreno 830, Android 15), AYN Thor (Snapdragon 8 Gen 2, Adreno 740, Android 13) |
| App package | `org.nx2a.grandia2` |

The profile sets these for you (`android.tsv`); a player changes the pause menu ones in the game, and the env rows in the data pack's `env.txt`:

| Row | What it does |
|---|---|
| `pacing fixed30` | frame pacing preset: DM_FPS_TARGET=30, DM_ADAPTIVE_FPS=0 |
| `DM_FPS_CHOICE=1` | 1 = the pause menu's Game tab has a Frame rate row, 30 or 60 fps, which sets DM_FPS_TARGET while the game runs (settings.txt fps_target=) |
| `DM_MOVIE_ASYNC=1` | 1 = movie packets are decoded on threads of their own and the send returns at once, as the SDK's does |
| `DM_LAUNCH_PARAMS=u32:lang:en=0/ja=1/fr=2/de=3,0` | the launch parameters a multi-program application's launcher would start this program with, separated by `\|`, the first by default (LUNAR: -R or -O, remastered … |

Read the profile's porting log in the comment header of [`android.tsv`](https://github.com/shirai91/nx2android/blob/9b024f7d/nxnative/dm/games/0100E0600BBC8002/android.tsv). Back to the [games list](https://github.com/shirai91/nx2android/blob/9b024f7d/README.md#games).
<!-- end of the game facts -->

## Game version

- Update 1.01.19 (v65536) of GRANDIA HD Collection. The base game alone was not tested.

## Frame rate

- 30 fps by default, 60 fps with **Frame rate** in the pause menu's Game tab. The title and the opening scene run equally fast at both; walking and battles were not compared.

## Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 3 (Android 15) | Adreno 830 | Mesa Turnip v27.0.0-R4-patch (`--vulkan-driver`) | 1.01.19 | `v0.5.1` | Only started: the logo, the title, the load menu and the opening scene are right |
| AYN Thor (Android 13) | Adreno 740 | Mesa Turnip v27.0.0-R4-patch (`--vulkan-driver`) | 1.01.19 | `v0.5.1` | Only started: the logos and the title are right |

## Options

- Port program 2 of the collection, with a name of its own: `python -m porter port <game folder> --program 2 --app-name "GRANDIA II" --icon <picture>` (without the two every game of the collection has the same name and icon). The first GRANDIA is program 1: an app of its own.
- German, English, French or Japanese texts: `--language`; the collection's own start menu, where the Switch asks for it, is not part of the app. The voices are English. For the Japanese ones change the last number of `DM_LAUNCH_PARAMS` in the data pack's `env.txt` from 0 to 1 (not tried).

## Quirks and known issues

- Only the first 40 seconds of a new game were seen yet: the picture above is the title.
