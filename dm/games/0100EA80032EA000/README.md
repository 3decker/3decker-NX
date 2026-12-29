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

### Design, not built: two heaps outside the region

The region is one range, but `SoundHeap` (360 MB) and `CourseSelectCacheMgr` (180 MB) could lie in others, as Luigi's Mansion 2 HD's transient pool does (`lm2_second_range`).
On the phone of 3376 that is 1,230 + 540 = 1,770 MB as it were, over the 1,760 MB `DM_A32_HEAP_FIT` aims at, with 768 MB and about 716 MB free in two other ranges (the modules, stacks and
alias come out of the second). `SoundHeap` alone is not enough there: 1,590 MB, 1,636 MB with
`CourseCacheMgr` at 24 MB, and the 10 minutes at 1,546 MB with both cuts amount to 1,728 MB. On the 1,546-1,578 MB phones it would be, uncut, where 360 MB are left in one range.

1. After the region is made, and only while it is below 1,696 MB, reserve a block for each heap with `a32_mem_reserve`. One that does not fit, or that leaves the host less than 64 MB, is not made, and today's cut applies.
2. In `heap_create_hook`, a create of one of the two names is answered from its block. Two ways: sead's own create from an address and a size (what makes a root heap), or the normal
   create with the parent's `tryAlloc` (already hooked) answering that one request with the block.
3. `heap_cap` counts the blocks as part of the region, so nothing is cut twice.
4. The blocks are committed when used and kept until the game ends, so a heap destroyed and made again gets the same one.

To read in the game's code first (main 1.0.2); each can rule a way out:

- What `ExpHeap::create` (`main+0x8f5d68`) does with the block and the parent: where the heap object goes, which list of children it enters, under which lock.
- Destroying: whether the block goes back through the parent's free, which expects a header in front of it that a block from outside does not have.
- How the heap of a pointer is found when it is freed: if from the root heaps down by address range, a block outside the root is never found and `operator delete` fails or does nothing. A second root heap would be found, if the list has a free place.
- Everything else that compares an address with the arena or the root heap, and what walks the children (free size, adjusting, the current heap of a thread).
- How often each heap is made and destroyed, by which thread, and whether `CacheHeapA` and `CacheHeapB` (inside `CourseSelectCacheMgr`) and `SoundHeapSub` take their memory from it alone.
- Whether the memory goes to the audio renderer or an NVN pool and is checked with `QueryMemory`: `a32_os.c` `query` answers "free" for a range it does not know.

Then, on a phone with room: `SoundHeap` alone with `DM_A32_HEAP_MB=1546`, both with `DM_A32_HEAP_MB=1230` (and `DM_A32_SHORT_START=1`); several courses, the world map, going back to the title, no `could not give` line.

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
