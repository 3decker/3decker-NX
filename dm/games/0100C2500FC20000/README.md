# Splatoon 3 (`0100C2500FC20000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/pull/100) (a2fc3b93, by Filip722; an open pull request, GPL-3.0-only; first posted as peanuts-native #2377). **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native with an AYN Thor (12 GB).
>
> - Only the update 12.0.1 (`v2883584`) is accepted, with or without the add-ons (Inkopolis, Side Order).
> - **Offline only, and little was played:** the opening tutorial. Splatsville and Side Order were not reached. nxnative keeps a fix for a lobby that is blown out and for black blocks in reflections (its `d75a2157a`, Metal only). Here `DM_VK_UPLOAD_FINITE` (**Black blotches fix**, on by default for this game only) zeroes NaN and infinite texels of float textures uploaded from storage, from Peanuts Native's pull request #3609 (measured in Side Order on an AYN Thor, 12.0.0: 3,541 texels, the blotches gone). Not tried in this app. The log line to look for: `non-finite texels set to 0`. No preparation is needed again.
> - **It needs a phone with a lot of memory, and may need a computer:** Android closed the author's Prepare from raw files on a 12 GB phone; they made the NUP on a PC.
> - Use Turnip: with Qualcomm's own driver the characters came out corrupted.
> - The author's shader tables are not here. They were made with all three add-ons, so a dump without them would have been refused; without tables, Prepare takes the ones of the player's own files. The recommended settings (background pipelines off, only the shaders seen in play) are the author's.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 3 reports of 4 or 5 stars from 2 device models** (Adreno 740, Adreno 750), app 1.9.0 to 2.0.0. The longest run is of 49 minutes. #2841, #2966, #3404.
- **Problems: 10 reports**: 5 that it closed or got stuck, 2 of wrong graphics, 3 that it is slow. 3 device models sent only problems.

## Status

The 12.0.1 profile targets offline play. With the DLC shader discovery and compressed render-target fixes, Android Prepare accepted the local NUP and the opening tutorial reached player control. Cold background pipeline compilation can omit the tutorial's lighting or ground ink. Disabling background pipelines on Turnip restored the opening on a cold pipeline cache.

The SDK sizes its heap from the reported memory usage. The default 64 MiB leaves a request that does not fit once the 114 MiB of loaded modules are counted. The profile reports 118 MiB, including the profile tool's 4 MiB allowance, so the heap request fits. The Turnip run used 3.09 GiB of the 3.25 GiB heap region. The NPDM declares a 39-bit address space, so the host uses the Switch's 64 GiB virtual alias region.

## Tested on

AYN Thor, Snapdragon 8 Gen 2 / Adreno 740, 12 GB RAM, Android 13. Turnip 27.0.0-R2 (Mesa 27.0.0-devel, `git-2648b2059f`), Game owned. With [the shader preparation change](https://github.com/igawa6/peanuts-native/pull/3361) and the profile defaults, a fresh save on an empty cache reached player control without manual inputs. I swam through yellow ink, opened the crate and fired at the green balloons. On the next launch Turnip reused all 351 pipeline keys. An earlier diagnostic run with startup preparation disabled reached the final wall-climb prompt.

The full and targeted scans agreed on 31,224 shader keys, including 3,937 first found in Side Order. [DLC shader discovery](https://github.com/igawa6/peanuts-native/pull/3063) has landed on `dev`. Strict Android Prepare matched the generated tables and used a PC-made NUP with Battle-Boosting Bonuses, Inkopolis and Side Order.

## Builds

| Version | Update | `main` | `sdk` |
| --- | --- | --- | --- |
| 12.0.1 | `v2883584` | `90550d9101b015325e1a1c2d4195adb4` | `6a0a2600867712cd6f6c4dec53ae0d9c` |

## Rendering

[Compressed render-target shadows](../../../peanuts-docs/reference/rendering.md#block-compressed-textures-as-render-targets-on-the-vulkan-replay) restored character materials and menu labels. On Turnip a cold launch could still skip the draws that light the tutorial and show the ink. The profile recommends Background pipelines off so the first frame that needs a missing pipeline waits for it. This can cause pauses on first use.

The game uses near = -w. Without a seed or a depth hint, the host prepared shader parts for near = 0 and reported the mismatch when the game started. With `depth_mode gl` the first launch selected near = -w.

## Shader preparation

On an empty cache Android killed the game while preparing 27,707 pairs. Even one worker compiling pair 4 (zero-based) pushed process RSS from 1.35 to 3.92 GiB in 1.2 seconds. The profile recommends Prepare shaders from gameplay (`DM_VK_PSO_DRAW_ONLY=1`). This keeps the complete shader library and reuses pipelines from actual play. The game no longer has to compile the entire pair list at startup. First use can still pause.

## Command memory at the cap

- Report #3630 (AYN Thor, 1.8.5, Side Order, 28 minutes) stopped with `host-lent segments reached 1024 MB`. The line before it: 4,096 segments of 256 KB, all in use and all with a guest
  range, 3,805 of them lent over 600 frames ago, the oldest at frame 155. Same as #2587: short lists the game keeps, each holding a whole segment. Since 1.9.0 a list's first segment is 16 KB
  once 64 MB are lent (`nvn_hostseg_lend`), so the same 4,096 lists hold about 124 MB. No log of 1.9.0 or later has shown it yet.
- `cmd_reclaim write` (Super Mario Maker 2) is not for this: it gives a segment back at a write over its list and no longer at the grant of those bytes, and the game can only write what it
  granted before, so it gives back the same segments later or fewer of them, never more. The logs show no list called after its segment was lent again, which is what that key is for.
- Not known: whether the game drops those lists without giving their memory out again (a finalized pool, for one). The log does not say; if the cap is reached again on 1.9.0 or later, that is the next thing to look at.

## Open

- Android killed NUP creation from raw backups under memory pressure. The successful Prepare run used a PC-made NUP.
- A full active soak, progression to Splatsville and both Expansion Pass destinations in game remain unverified. There is no second-screen companion.
- Qualcomm's stock driver reached character creation, but rendered corrupted character geometry and Android killed that run before player control, even with RAM saver on.
- The base and older updates are unregistered, and online features are out of scope.
