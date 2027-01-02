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

## Tilting platforms

Some platforms follow the tilt of the console (its six-axis sensor). The device's own sensors move them. A controller does with its own motion, if Android gives it, or
with **Tilt with buttons** (Controls): L2 and R2, or the right stick, for a controller without motion. With L2 and R2 chosen the game does not get ZL and ZR.
Both are new for controllers and not run on a phone ([entry](../../../peanuts-docs/reference/services.md#android-a-controllers-motion-is-wrong-or-missing)).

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
- Reports 3376 and 3377 (OnePlus PKG110, Android 17): 906 MB, 1,230 MB since the host's own block no longer cuts the range
  ([memory](../../../peanuts-docs/reference/memory.md#a-32-bit-game-crashes-at-the-start-on-a-phone-with-little-free-space-below-4-gb)). The game is still expected to close there. Report 3841 (2.0.2, the same phone model) confirms it: with
  1,230 MB it now draws about 300 frames, up to the title, then `Mii::CentralMgr` (2,164 KB) and `TexQuadMgrInstance` (4,784 KB) are refused and the game closes. Memory's "More room
  for the game" was on there: it only stops aligning the host's big blocks (`DM_ALLOC_BIG_ALIGN=0`) and does not change the region.
  The crash itself was in `nvnMemoryPoolMap` (the report's bytes at `libnxhost.so+0x506110` are that function's): the game (`main+0x44f49c`) maps a pool it does not have. The host now answers null
  there and names it in the log; the game has no memory all the same.
- On 1,230 MB or less the game is not started and the notice says why (`a32_host_app.c` `too_short_stop`, `crash-a32-heap-short`): nobody got past the title there. `DM_A32_SHORT_START=1` starts
  it all the same; a preparation's own start goes on. From 1,232 to 1,544 MB nothing is known, so it starts.

### The cut costs sounds

Reports 8336, 7259, 4286, 2951 and 1740 (Adreno 740, Android 13, regions of 1,561-1,577 MB, the option on) have music or sounds missing: the world map, the end of a level, the opening.
Every region between 1,546 and 1,626 MB gets a `SoundHeap` of 224 MB, so they all had it; the reports' logs leave out the line that says it.

What main 1.0.2 does, read in its code:

- What is left of `SoundHeap` after `SoundHeapSub`'s 10 MB margin is one `nn::atk::SoundHeap` (`main+0x8dc154`, size 0: all the free memory less 16 bytes), the default one for `LoadData` (`main+0x8dcfb4`).
- Each scene and each course theme loads its groups of `Sound.bfsar` into it (`main+0x815c90`, `main+0x817744`: ids `0x6000000` on).
- A file of a group that does not fit gets null from the heap (`main+0x8b3640`), the load answers 0 and the files after it in the group are not loaded (`main+0x8b3444`).
- The scene's loader ignores that answer and goes on (`main+0x815eb0`). Nothing is logged and nothing closes: those sounds are simply not there.

So a heap too small for a scene gives silence and not a crash. That 224 MB is too small is likely and not measured: 211 of `SoundHeapSub`'s 214 MB were touched in the title and the demo, and nobody has measured
how much the game touches with all 360.

### SoundHeap outside the region (`DM_A32_POOL_OUT=1`, off, not run on a phone)

The phones of those reports have a second free range of 456-472 MB, where the 360 MB fit whole. With the switch and "Fit in 32-bit memory", on a region below 1,696 MB:

- The block is reserved after the region, the stacks and the alias (`a32_host_app.c` `second_range`, as Luigi's Mansion 2 HD's transient pool). One that does not fit, or that leaves the host less than 64 MB,
  is not made, and the cut above applies.
- `SoundHeap` is made in it by the game's own create from an address and a size (`main+0x8f6050`, what makes the root heap): no parent, so destroying it gives nothing back to one (`main+0x8f61e8`).
- It goes on the game's list of heaps without a parent other than the root (`main+0xcceec0`, room for 4). Finding the heap of a pointer reads that list after the root's (`main+0x8faa10`), so `operator delete` works in
  it. Nothing in the game fills the list.
- The game makes it once, at its start (`main+0x825ddc`), and its pointer (`main+0xc7f554`) is read once more, to start the sound system: no code that destroys it was found.
- Its 360 MB count as part of the region: `CourseCacheMgr` keeps its 70 MB.

On 1,230 MB that is not enough (1,590 MB). `CourseSelectCacheMgr` (180 MB) would have to go out too; not built.
To check on a phone: `DM_A32_HEAP_MB=1574` with `DM_A32_HEAP_LOG=1`, first without and then with `DM_A32_POOL_OUT=1`: the music of the world map and of a level's end, `SoundHeapSub`'s touched MB, no
`could not give` line, several courses and going back to the title.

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
