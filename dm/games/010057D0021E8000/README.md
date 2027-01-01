# Shovel Knight: Treasure Trove (`010057D0021E8000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010057D0021E8000) (bf4c0261; MIT), never run on Android by its author. **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on a Mac.
>
> - Its shader tables are the ones nxnative first registered (bf4c0261) and later stopped shipping. Every one of its 72 shaders is compiled by the game itself when it starts, so no game file holds them:
>   Prepare makes an empty library first, starts the game once to collect the shaders, and builds them after that, as for The Binding of Isaac: Afterbirth+.
> - `pso_manifest.tsv` is nxnative's list of the pipelines its players recorded, one row for each program.

The [profile](game.tsv) registers Switch update 4.2 (`v458752`) over the base NSP. It uses Nintendo SDK 6.5.0, NVN 53.310 and the SDK audio renderer. The shared host loads `main`, `subsdk0` for GLSLC and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 4 reports of 4 or 5 stars from 2 device models** (Adreno 740, Adreno 722), app 1.7.4 to 2.1.3. The longest run is of 17 minutes. #705, #1038, #1955, #7738.
- It runs, with 1 to 3 stars: 1 report.
- No report of a problem.

## Memory and shaders

- The NPDM declares zero system resource memory. Startup requested a 3.14 GiB heap and fit in the profile's 3.25 GiB heap region.
- The NSP script captures 36 GLSLC programs at startup. The generated shader map and program pairs describe 36 vertex and 36 pixel stages. Metal 32023.922 compiled all 72 stages on chain `cb83384d4e4b`, and the development prebuild made all 36 pipeline bases.

## On the Mac

The HUD-enabled development run on Apple M6, macOS 27.2.1 (26B131), Xcode 27.2 (27B52), rendered the title, campaign selection, the Shovel of Hope intro and standing gameplay in Plains of Passage. It wrote a fresh save and exited cleanly with zero runtime `[RED]` lines. The 300-frame sample ending at frame 16,800 had 16.67 ms median and 16.68 ms p95 frame time. The audio renderer produced non-silent output, with device underruns confined to the first 2,000 callbacks.

A 24-second restart reopened the saved profile and reached the intro using the registered shader map and matching generated tables. The run logged zero runtime `[RED]` lines, audio underruns or display-link stalls.

On a Mac keyboard, J is Switch A. Confirm the display setup on first launch. At the title menu select **Start Game**, then **Shovel of Hope**. Create a profile and select that slot again to start the campaign. The intro advances to Plains of Passage.

## Open

- The longer windowed run logged five 135–137 ms frames when the macOS display link stopped delivering callbacks and the host retried it. The trigger for the callback silence on this Mac is unconfirmed. [Display-link rescue](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-display-link-tried-again-after-a-rescue-stays-silent)
- Final Mac app and iOS IPA builds were skipped. The base package alone, later levels, other campaigns and modes, and iPhone and iPad play remain untested.
