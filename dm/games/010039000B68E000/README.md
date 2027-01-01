<!-- PEANUTS: Android game support. -->

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1010](https://github.com/igawa6/peanuts-native/pull/1010) (54700ba4, by codetz7; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the update 1.0.3 (`v196608`) is accepted.

# MY HERO ONE'S JUSTICE

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 735, Mali-G615 MC6), app 2.0.4 to 2.1.1. The longest run is of 12 minutes. #4666, #6912.
- It runs, with 1 to 3 stars: 7 reports.
- **Problems: 9 reports**: 6 that it closed or got stuck, 3 that it is slow. 8 device models sent only problems.

## Status

Playable on Android with TurnipZ 0.3.0.
Native 60 fps and experimental engine-controlled 30 fps
have been tested.

The 30 fps mode depends on shared-base Unreal console
variable detection for t.MaxFPS (PR #1009).

- 7,846 shaders translated successfully.
- 14,814 SPIR-V modules validated.

## Tested on

- POCO Pad X1.
- Snapdragon 7+ Gen 3, 8 GB RAM.
- Android 16.
- TurnipZ 0.3.0.

### Runtime validation

| Metric | 30 fps mode | 60 fps mode |
| --- | ---: | ---: |
| Runtime duration | 3m 53s | 3m 26s |
| Median sampled FPS | 30.0 | 53.15 |
| Measured game speed | 96% | 91% |
| Samples below 90% game speed | Not reported | 12/39 |
| Interval median frame time | 33.05-33.82 ms | 16.52-18.63 ms |
| Slowest recorded frame | 2003.31 ms | 2069.45 ms |
| Recorded frames | 6,421 | 10,503 |
| Pipeline keys | 242 | 254 |

Runtime logs and pipeline keys were collected for both modes.
The 30 fps mode was more stable on the tested device.
The 30 fps mode is the recommended default.
The optional 60 fps mode does not consistently maintain full game speed on the tested device.
Sustained 60 fps is not claimed.

### Targeted shader split

Tested on POCO Pad X1 using native Termux, with two workers.

| Split | Time |
| --- | ---: |
| Full | 44.313 s |
| Targeted | 46.774 s |

Only 2 of 23 RomFS files contain the profile's shaders.
All four shader tables match byte for byte.
The targeted split completed without fallback.
No speed improvement was observed in this measurement.

## Builds

- Title ID: `010039000B68E000`.
- Switch update: 1.0.3 (v196608).
- Engine: Unreal Engine 4.
- Main build ID: `e6c20e29986a8b4d0c60b6c711986652`.
- Android experimental validation build: `b778b921ec31`.

## Open

- Runtime validation with the final implementation of PR #1009
  remains pending.
- Qualcomm system Vulkan driver was previously playable but
  crashed in the latest test.
- Occasional frame-rate drops remain.
- Full story completion, DLC, iOS and dual-screen companions
  have not been tested.
