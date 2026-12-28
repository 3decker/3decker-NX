<!-- game facts: made by docs/gen_tables.py from android.tsv; edit android.tsv, not this block -->

> **3decker-NX:** profile from [shirai91/nx2android's open pull request #883](https://github.com/shirai91/nx2android/pull/883) (bcc92a05, by ElHereward; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's: what this page says below.
>
> - Only the update 1.11.0 (`v1245184`) is accepted.
> - `pacing fixed30` left out: its frame pacing.
> - `DM_FPS_CHOICE=1` left out: a frame rate choice in its menu.
> - `fps_locks.tsv` left out: the author's frame rate change: the game keeps its own rate.
> - `fps_ceiling 30` left out: the first choice of its own frame rate menu.

# PowerWash Simulator

![PowerWash Simulator](https://github.com/shirai91/nx2android/blob/bcc92a05/docs/images/powerwash-simulator.jpg)

| | |
|---|---|
| Status | **playable** |
| Title ID | `0100926016012000` |
| Tested with nx2android | `v0.5.1` |
| Tested build and device | 1.11.0 AYN Thor (Snapdragon 8 Gen 2, Adreno 740, Android 13) |
| App package | `org.nx2a.powerwashsimulator` |

The profile sets these for you (`android.tsv`); a player changes the pause menu ones in the game, and the env rows in the data pack's `env.txt`:

| Row | What it does |
|---|---|
| `pacing fixed30` | frame pacing preset: DM_FPS_TARGET=30, DM_ADAPTIVE_FPS=0 |
| `DM_FPS_CHOICE=1` | 1 = the pause menu's Game tab has a Frame rate row, 30 or 60 fps, which sets DM_FPS_TARGET while the game runs (settings.txt fps_target=) |

Read the profile's porting log in the comment header of [`android.tsv`](https://github.com/shirai91/nx2android/blob/bcc92a05/nxnative/dm/games/0100926016012000/android.tsv). Back to the [games list](https://github.com/shirai91/nx2android/blob/bcc92a05/README.md#games).
<!-- end of the game facts -->

## Game version

- Update 1.11.0 (v1245184) with the three add-ons whose files are only licences. The base game alone was not tested.

## Frame rate

- 30 fps, held (GPU about 4 ms a frame on the tested device). 60 fps can be chosen in the pause menu (Game, Frame rate); only the start and the menus were checked at 60.

## Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Thor (Android 13) | Adreno 740 | Mesa Turnip Gen8 V39-patched (`--vulkan-driver`) | 1.11.0 | `v0.5.1` | Playable: the menus, the first career job (the van), its save and the save's return after a restart. Later jobs, the add-ons' content and online play were not tried |

## Options

- None: the default options work. The game has German text.

## Quirks and known issues

- The first launch shows the licence agreement: scroll to its end, then the button to accept works.
