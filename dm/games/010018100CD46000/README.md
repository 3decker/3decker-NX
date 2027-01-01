# Resident Evil 5 (`010018100CD46000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/pull/113) (19be9c304, by aldotms89; GPL-3.0-only). **Players' reports are mixed (9 that it works, 5 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 9 reports of 4 or 5 stars from 5 device models** (Adreno 810, Mali-G610 MC6, Adreno 840, Adreno 710), app 1.8.3 to 2.1.4. The longest run is of 44 minutes. The last 8: #1304, #5640, #5847, #6815, #6846, #6964, #7580, #7780.
- **Problems: 5 reports**: 3 that it closed or got stuck, 1 of wrong graphics, 1 that it could not be prepared. 4 device models sent only problems.

## Status

On host 0.1.9, update 1.0.3 reached sustained frame presentation on Turnip
T30 and the Qualcomm system driver. The game controls frame pacing and the
profile offers no cap overrides. In session order below, median frame times
were 16.91, 16.92 and 16.86 ms, slowest frames were 1,577.12, 1,034.86 and
1,006.98 ms, and median audio-derived speed was 0.989×, 0.990× and 0.990×.
Median frame rate was 59.2 fps in all three sessions.

### Shaders

On the earlier toolchain, the full desktop split found 19,730 shader keys in 37.019 s. The targeted split
scanned four of 17,487 RomFS files in 3.317 s and reproduced the shader map,
facts, shader pairs and PSO pairs byte for byte.

### Memory layout

The rewritten `main`, `subsdk0` and `sdk` occupy `0x3b90000` bytes after
16 KiB alignment. The host rounds their combined size to 60 MiB, within the
default 64 MiB used-memory allowance. The other memory settings are survey
estimates. The NPDM declares zero system-resource memory.

## Tested on

The Peanuts test app used host 0.1.9 (`b31770ad29a5`) on an AYN Thor with
Adreno 740 and Android 13 (QCS8550, 12 GB configuration).

| Driver and session | Last timing frame | Median fps (lowest window) | Median p50 / p95 (ms) | Slowest frame (ms) | Median game speed | Peak sampled footprint (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Turnip T30 (@Mr_Purple_666), 26.3.0-T30-1.4.359 (PurpleVK 26.3.0-devel, git-62ac221a33), `092026` | 107,400 | 59.2 (41.7) | 16.91 / 20.08 | 1,577.12 | 0.989× | 2,162 |
| Same Turnip driver, key collection, `135910` | 31,800 | 59.2 (47.9) | 16.92 / 19.785 | 1,034.86 | 0.990× | 2,621 |
| Qualcomm system driver, build 69e13475cb (I1df7ad3aa9), key collection, `140856` | 21,000 | 59.2 (48.7) | 16.86 / 21.50 | 1,006.98 | 0.990× | 1,966 |

Frame percentiles are medians across 300-frame windows. The slowest frames
were in the first window of each run. FPS comes from the Vulkan pace windows
and game speed from the audio pacing samples. The longer Turnip log covers
about 30 minutes from startup. All three runs used an existing save and ended
by user action. The first Turnip run logged zero enabled cheats. The two key
collection runs logged six and five enabled cheats, respectively.

## Builds

Update 1.0.3 (v196608) is the package build. Capcom's MT Framework renders
through NVN on SDK 6.5.0. The profile lists build IDs for `main`, `subsdk0`
and `sdk`. All three logs report main build
`4E46401BF2FE53A44B69CC07FD951FE600000000000000000000000000000000`.

### Found on this game

- Shader extraction uses the MT Framework ARC v7 reader.

## Open

- The logs establish sustained frame presentation. Player control and time
  spent playing past the first scene still need confirmation.
- Current dev needs a fresh Prepare and device runs on Turnip and the system
  driver. The Android smoke route starts with a fresh save, takes no input and sets a provisional boot threshold from the earlier
  Turnip log. Replay with cheats off still needs a device check. Cold launch
  with a prewarm seed is untested. The speed estimates use audio pacing. An in-game timing
  measurement and SurfaceFlinger FPS are pending.
- NV12 cutscene colours still need a visual check.
- Companion availability and behavior are unverified.
- Other game builds are untested.

- **Closes in the opening movie (#1613, #1670: Adreno 830, 3decker-NX 1.8.3): cause not proven.** Both logs: right after the movie's decoder starts, the game stops and flushes it (one or two packets in), then a call with handle 0 where a thread was wanted, and the SDK ends the game (result `0xe401`, InvalidHandle, `sdk+0x371744`, called from `sdk+0x1761e0`). The line "AVC has no SPS / PPS" comes from the flush, which gave back the packet that held them: it is not the cause. #1278 and #1304 (Adreno 840) play. Since the version after 2.0.1 the `invalid handle` line names the call, the game code it came from and the thread: a new report settles which wait it is.

## Device log notes from the original pull request

The original profile and its evidence are in [peanuts-native #2335](https://github.com/igawa6/peanuts-native/pull/2335). On December 8, a test build based on dev `14a49846` with additional local changes ran on an AYN Thor (QCS8550, Adreno 740, 11 GiB visible RAM, Android 13), update 1.0.3, with cheats off. Turnip T30 (PurpleVK git-62ac221a33) played for about 11 minutes after the opening cutscene; Qualcomm system driver 69e13475cb played for about 5 minutes. The cutscene displayed with `movie_nv12_colorspace 2`; it was black without that setting. The logs recorded no crash or kill, peak process RSS of 1,988 MiB and 1,718 MiB respectively, and SurfaceFlinger at 59.2 fps over 5 seconds on both drivers. Turnip 27.0.0-R2 was not run.

These are notes from the prior app build, not a test of this kit or of this source head alone. The original logs still need to be attached to the kit pull request. The smoke route and kit file need a device replay; the four memory layout rows remain survey estimates.
