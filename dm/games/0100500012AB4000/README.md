# Life is Strange: True Colors (`0100500012AB4000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #623](https://github.com/davdxpx/peanuts-kits/pull/623) (6be9a705, by pwnguino; GPL-3.0-only). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: OnePlus CPH2771 (Adreno 829), Turnip: 70 and 15 minutes, 30 fps.
>
> - Only the update 1.0.4 (`v262144`) is accepted.

Update 1.0.4 (v262144) over the base game (v0), SDK 10.4.0, NVN. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. Made on the owner's own PC (Linux) from their own dump: the dump was unpacked and surveyed there, and the full shader split ran there.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 1 device model** (), app 2.1.4. The longest run is of 13 minutes. #7861, #7868.
- No report of a problem.

## Status

**Plays from a new game to Alex's shift as a server in the bar (2026-12-30).** Two sessions, 70 minutes and 15 minutes, cutscenes included, without a crash. About 20 to 30 minutes of the first and most of the second were play outside cutscenes. Not yet played: the rest of the game.

- Device: OnePlus CPH2771 (SM8845, Adreno 829, 12 GB, Android 17), Turnip Gen8 V41 (Mesa 27.0.0-devel git-da3f9ea9b1), app 0.2.3. Qualcomm's own driver was not run.
- Settings: Resolution scale 1x, frame rate cap 30 (the game's own in the second session), no frame generation, Background pipelines on (the defaults), nothing in Extra environment. Higher resolution scales and frame generation were not tried.
- First session, test kit 0.1.0 (70 minutes, 125,100 frames): median 29.9 game frames a second, 11 of 838 five-second windows under 28; frame time p50 33.42 ms, p95 41.7 ms (medians of the 300-frame windows); GPU busy p50 5.1 ms; footprint 1.6 GiB, peak 1,817 MiB; no `[RED]` line; no failed pipeline.
- Second session, kit 1.0.0 (15 minutes, 27,300 frames): median 29.9 game frames a second, 4 of 183 five-second windows under 28; footprint peak 2,147 MiB while the save loaded, 1,570 MiB at the end; no `[RED]` line; no failed pipeline; no draw skipped, with the pipeline cache of the first session. Loading the save took two frames of 0.9 s.
- In the first session, after the first loading, 14 frames took longer than 250 ms, the longest 771 ms, most of them while the game read files.
- In the first session 4,989 draws were skipped while their pipelines were made in the background. No missing or late objects were noticed by eye.
- Picture and sound looked right by eye and ear: no white edges on hair and no flicker between low and high detail models.
- Saves: 140 commits in the first session and 24 in the second, and Continue loaded the save in a new session.
- The game was given three of its add-ons (0100500012AB500F, 0100500012AB5010, 0100500012AB5011); their content was not checked.

Test kit 0.1.0 has the same settings and shaders as 1.0.0.

## Files

One Unreal pak, `Siren/Content/Paks/Siren-Switch.pak` (version 9, 19.9 GB, 88,930 files, index not encrypted). It holds no loose movie files.

## Shaders

18,654 shaders (723 compute, 43 geometry, 15,173 pixel, 2,715 vertex) from two shader code archives: 1,596 entries in `ShaderArchive-Global-GLSL_SWITCH` and 17,460 in `ShaderArchive-Siren-GLSL_SWITCH`, both LZ4.

## Memory

The survey's Unreal layout with the NPDM's 39-bit address space and 80 MB of system resource. The heap region is 640 MiB in place of the survey's 128 MiB. It turned out not to be needed: the game asks for a heap of about 10 MiB. It is kept because every run so far used it.
