# New Super Mario Bros. U Deluxe (`0100EA80032EA000`)

Update 1.0.2 (`v131072`). A **32-bit** (AArch32) game, SDK 4.4.0, modules `main` and `sdk`.
Prepare translates them with the a32 translator ([`packer/a32`](../../tools/a32/README.md)) and the app's
host runs them through `engine/host/a32`.

## Status

Playable on one phone at 60 fps, the game's own rate: the opening, the first levels of Acorn Plains, saving and loading.
The longest stop at a level's start or end is about 0.3 s.

The save with the balloon on its file is the game's own quick save: the game deletes it when it is loaded, so an app closed
without saving again loses it, as on a console.

## Tested on

2026-12-17, Retroid Pocket Duo (Adreno 722, 8 GB, Android 16).

- Turnip Duo v5.1 (Mesa 27.0.0-devel): title, the opening, menus, world map, levels 1-1 and 1-2, the items screen, the
  pause menu, a quick save and its load, a Challenge, and a Mii as the character (a default one and one made in the app, with the heads of firmware 17.0.0).
- Qualcomm's driver (Vulkan 1.3.284): title, menus, world map and level 1-1, 60 fps, the same picture, no interface fix needed.
- The phone's own Prepare from a `.nup`: 4 min 47 s for the code, 23 s for the split, 31 s for the shaders. Its shader
  tables are the profile's and its code is a PC's (`scripts/pack_android.py`), both byte for byte. That pack ran the sessions above, 1.7 to 1.9 GB of memory.

## Builds

| Update | Version | `main` | State |
|---|---|---|---|
| 1.0.2 | `v131072` | `aee6dccc06d9c05b42061e2019123a61` | plays; the package the shader tables come from |

The update carries no RomFS of its own, the files are the base game's. The base alone and other updates were not tried.

## Open

- New Super Luigi U, Boost Rush and Coin Battle, the later worlds, a run of an hour or more.
- Two to four players.
- Languages other than English.
- Other phones.
- One `[RED] vk: color clear of target 0, which is not bound` at each start, with nothing wrong in the picture.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main sdk` | [`game.tsv`](game.tsv) | the game has no other module |
| `baseline 4` | `game.tsv` | the current defaults |
| `option DM_VK_TU_LATE_PREAMBLE` | `game.tsv`, on by default on Turnip | corners of cards, buttons and dialogs, and the coins, were torn ([entry](../../../peanuts-docs/reference/rendering.md#interface-boxes-torn-at-their-corners-changing-each-frame-android-turnip)) |
| `tex_alias_formats separate` | `game.tsv` | 60 instead of 53 fps, see [Rendering](#rendering) |
| `romfs_marker Env/env_pack.szs` | `game.tsv` | a file only this game has at that place |
| memory rows | `game.tsv` | the 64-bit layout's defaults; the 32-bit host lays out its own regions below 4 GB and does not read them |

The shader library is built from the tables here: 4,799 shaders (1 compute, 1,341 vertex, 3,457 pixel), 4,759 from the
RomFS and 40 from `main`. Two of them are sead's primitive drawer.

## Memory

- Phones whose Android 13 leaves 1,536-1,580 MB below 4 GB (AYN Thor, MANGMI Pocket Max: reports 260, 286, 313, 321, 322) crash at the start: the game sizes its
  heap from all it is given and keeps fixed-size sead heaps, `SoundHeap` 360 MB (`main+0x23698`), `CourseSelectCacheMgr` 180 MB, `CourseCacheMgr` 70 MB; the heaps made
  with size 0 get the rest. It needs more than 1,632 MB and runs with 1,696 MB (Galaxy Z Fold6, `DM_A32_HEAP_MB`).
- The option "Fit in 32-bit memory" (`DM_A32_HEAP_FIT`, recommended) makes `SoundHeap` (224 MB at the least) and then `CourseCacheMgr` (made for each course, 24 MB at the least) smaller by what the region lacks of 1,760 MB, and logs each failed allocation of the game's heaps, only while the
  region is below 1,696 MB. `SoundHeapSub` is made inside it with its free size less 10 MB (`main+0x8072a0`) and the sound system loads `Sound.bfsar`'s data into it
  (the file is 338 MiB). Fold6 2026-12-22, region 1,568 MB, `SoundHeap` 224 MB: title and demo levels at 60 fps for 3 min, no crash; 211 MB of `SoundHeapSub`'s 214 MB
  touched. Not checked: sound in every level, the world map with the course caches in use, a 1,546 MB region (the floor leaves it 14 MB short of 1,696 MB).
  Report 618 (AYN Thor, 887 MB) is a phone whose ART region space is 1,536 MB in the middle of the range: with the option its unused end is given back first, which makes 1,702 MB
  there ([memory](../../../peanuts-docs/reference/memory.md)); read from the report's memory map, not run. Where that space lies low (1,306 MB) the game still does not fit.
  `DM_A32_HEAP_LOG=1` logs each heap and how much of it was touched; `DM_A32_HEAP_CAP=<name>:<MB>` overrides by hand.

## Rendering

The game makes 10-bit targets (RGB10A2) over the memory of RGBA8 targets it has finished with, at 1920x1080 and
960x540. One image for both formats cannot be compressed, and the host then made every RGBA8 target of those sizes
without compression. The game never reads one through the other, so `tex_alias_formats separate` gives each its own image. At a fixed spot in
level 1-1 on Turnip: 15.7 to 7.5 ms of GPU time a frame, 53 to 60 fps; the world map 6.3 to 5.3 ms.

## Found on this game

- [Full-screen passes and clears twice as slow after a format pair is learned](../../../peanuts-docs/reference/rendering.md#full-screen-passes-and-clears-twice-as-slow-after-a-format-pair-is-learned-android)
- [Every level load of a 32-bit game stands still for seconds](../../../peanuts-docs/reference/rendering.md#every-level-load-of-a-32-bit-game-stands-still-for-seconds-android)
- [Interface boxes torn at their corners](../../../peanuts-docs/reference/rendering.md#interface-boxes-torn-at-their-corners-changing-each-frame-android-turnip)
- [32-bit SDK 4: DeviceSink is command 0xf of 0x128 bytes](../../../peanuts-docs/reference/audio.md#32-bit-sdk-4-devicesink-is-command-0xf-of-0x128-bytes)
- [sead's primitive drawer file of a Switch 1 game](../../../peanuts-docs/reference/shaders.md#seads-primitive-drawer-file-of-a-switch-1-game)
- [System data stand-in for the MiiModel archive](../../../peanuts-docs/reference/services.md#system-data-stand-in-for-the-miimodel-archive): three parts need a blank texture
