# Assassin's Creed: The Rebel Collection - Assassin's Creed IV: Black Flag (`010044700DEB0000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/pull/133) (e43c9597, by GJR787878; GPL-3.0-only; first posted as peanuts-native #3311). **Players' reports are mixed (22 that it works, 20 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native.
>
> - Only the base version 1.0.0 (`v0`) is accepted.
> - This is the collection's card. Its menu starts Assassin's Creed Rogue as [program 1](../010044700DEB0001/README.md), a preparation of its own.
> - **Rogue's data is add-on `010044700DEB1001`** (its videos are add-on `010044700DEB1009`). Give both to Prepare with the base game: without them Black Flag's own archives are all there is.
> - It ships no shader tables. Prepare decodes every `.forge` archive (up to 18 GB) and takes the shaders it finds as the profile's list, then builds all of them (over a hundred thousand), so preparing it takes much longer than most games.
> - The `.forge` reader is this app's (`dm/gfx/tools/forge.py`, after [nxnative](https://github.com/seedds/nxnative)'s, MIT, and peanuts-native #2036). `pso_manifest.tsv` is nxnative's list of the pipelines recorded on a Mac (47b82b10, MIT).
> - Of the engine changes its author had, two are here as options this profile turns on, on Adreno phones (`DM_VK_TBUF_ALIGN`, #2062; `DM_VK_CUBE_ALIAS`, a part of #2266). The shadow for storage texel buffers (#2035) is not: with Qualcomm's own driver characters may be missing, so use Turnip.

Program 0 of the multi-program package *Assassin's Creed: The Rebel Collection*. It is submitted together with **Assassin's Creed Rogue** (`010044700DEB0001`, program 1) in PR #3311: the two games are one *Assassin's Creed: The Rebel Collection* collection, are two programs under the same collection launcher/application package, and share the same add-on layout (add-ons 1 and 9).  Display version 1.0.0, SDK 8.2.0, **Scimitar engine**, rendering with **NVN**. Modules `main` and `sdk`; `main` build `85f5d5ab6187f60289071e09d41163e2`, `sdk` build `3ae34e689d7a35f13cbf42bfd672af8b`. The game keeps its shaders in Scimitar `.forge` v27 archives (`DataNX*.forge`), which hold LZO1X-compressed blocks containing BNSH shader containers.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 22 reports of 4 or 5 stars from 19 device models** (Adreno 618, Adreno 740, Adreno 735, Adreno 750, Adreno 810, Adreno 825 and others), app 1.8.2 to 2.1.4. The longest run is of 120 minutes. The last 8: #5869, #6567, #6769, #7301, #7354, #7461, #7466, #7691.
- It runs, with 1 to 3 stars: 7 reports.
- **Problems: 20 reports**: 9 that it closed or got stuck, 4 of wrong graphics, 3 that it is slow, 4 that it could not be prepared. 8 device models sent only problems.

## Status

Played on a phone: OPPO OPD2409 (Snapdragon 8 Elite, SM8750P, Adreno 830v1, 15.1 GiB, Android 17, SDK 37), Turnip_Gen8_V39-patched (Mesa 27.0.0-devel `git-2648b2059f`), Peanuts Native 1.3.28 local build. Run: 1201 s, clean exit status 0, no `[RED]` or crash; 60.0 fps steady at the 60 cap, caps 30/45/40 each held their chosen rate, GPU busy about 3-12 ms; DLC add-ons 1 and 9 passed to the game. The profile needs these engine/tree changes, all present in this tree: the Scimitar `.forge` reader (upstream PR #2036, locally extended to v27 + LZO1X/block version 2), texel buffer alignment (PR #2062), storage texel buffer shadow (PR #2035), and the cube-compatible texture-sharing hunk of PR #2266 (different-shaped texture sharing in `vka_tex.c`). The memory rows remain survey values; the run peaked at footprint 1515 MiB.


Frame-time windows on that run (300-frame `[nvn] timing up to frame` lines): 60 cap p50 16.67 ms, p95 16.72 ms median, worst 61.03 ms; 45 cap p50 22.22 ms, p95 22.31 ms median, worst 33.47 ms; 40 cap p50 25.00 ms, p95 25.10 ms median, worst 28.50 ms; 30 cap p50 33.33 ms, p95 33.44 ms median, worst 110.07 ms (worst includes load/transition frames). Game speed was normal at every tested cap (no slowdown or speed-up).

## Tested on

OPPO OPD2409 (Snapdragon 8 Elite, SM8750P, Adreno 830v1, 15.1 GiB RAM, Android 17 / SDK 37), Turnip_Gen8_V39-patched (Mesa 27.0.0-devel `git-2648b2059f`, Vulkan 1.4.367, driver ID 18); Qualcomm's driver not run. App 1.3.28 local build (display version 1.3.28, version code 1000041, commit `64d54873d436`).
## Builds

| Build | Display version | `main` | `sdk` |
|---|---|---|---|
| v0 (base) | 1.0.0 | `85f5d5ab6187f60289071e09d41163e2` | `3ae34e689d7a35f13cbf42bfd672af8b` |

## Files and shaders

- Base RomFS is about 10.95 GB, with 24 top-level `DataNX*.forge` archives plus `dlc_*` and `aoc/1` directories. The NUP also has add-on `010044700DEB1001` (Rogue's data, tagged `aoc/1`) and add-on `010044700DEB1009` (videos, `aoc/9`). The full split was run with both add-on roots so the map matches the collection's shared NUP layout.
- **147,601 shaders** were split: 93,390 vertex and 54,211 pixel, no compute. Sources: `game` 138,853, `ulc` 8,422, `main` 326. `shader_pairs.tsv` and `pso_pairs.tsv` have no variation pairs; `shader_facts.tsv` has no compute rows. `shader_files.tsv` lists the 39 RomFS `.forge` files that hold shaders. `shader_map.tsv` (147,601 rows, 17.3 MB) is omitted from this PR under the 10 MB/200,000-row limit; the full split produces it.
- `forge.py` reads header version 27 (`table` pointer at `+0x24`, 20-byte index rows, name stride `0xc0`, sizes already include the entry header), decodes LZO1X blocks through `liblzo2` when available, and supports compression-block version 2's 32-bit chunk sizes. `ssr_forge.py` scans v27 blobs for embedded BNSH shader containers.

## Frame rate and memory

- Display pacing with the host limiter: `present_interval display`, `fps_limit 60`, `fps_limit_max 60`, `fps_limit_min 20`, `fps_modes 20,30,40,45,60`, `fps_limit_present 1`. On the OPPO run, 60/30/45/40 each held the chosen cap (60.0 fps steady); 20 is not yet tested.
- Memory keys are the survey's guesses: `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `sys_resource 0x0`, `address_space 39`. The heap check has not run; the game booted with these rows.

## Open

- **Shadows missing:** reported with Turnip on the Adreno 825 (#2141, #2609, #5237, #8164) and, in Rogue, on the Adreno 730 (#4617), so not one GPU alone. No report says that shadows are seen. The logs show the depth formats every other phone has, no failed pipeline with Turnip and the same shader library; the cause is not known. Next: a phone run with a dump of the shadow pass.
- The 20 fps cap and the heap-check measurement have not been recorded yet. The boot-only smoke route is in `smoke.tsv`; the presses into gameplay were not recorded with `DM_KEYS`, so it checks boot and presentation, not the menus. Game speed was normal at every tested cap (30, 40, 45, 60 fps).
- The add-on mount layout and input on Android have not been fully tested.
