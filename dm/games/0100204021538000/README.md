# King of Tokyo (`0100204021538000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100204021538000) (b69bc8a6, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the opening.
>
> - Only the update 1.1.5 (`v65536`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

The [profile](game.tsv) registers Switch update 1.1.5 (`v65536`). The game uses Unity 6000.0.60f1 IL2CPP, FMOD, Nintendo SDK 20.5.19 and NVN. It loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Xclipse 940), app 2.1.2. The longest run is of 4 minutes. #7470.
- No report of a problem.

## Memory and graphics

The NPDM requests 16 MiB of system resource. Unity maps its own memory in the alias region. The optional Unity bucket matcher left the reservation intact because the name reference at `main+0x53e5f4` does not load `x1` directly. A Mac probe with the profile's 4.375 GiB alias region and 256 MiB stack region reached the frame loop without any game-specific patches.

The game selects upper-left origin and near depth zero at startup. The profile uses the same depth mode for pipeline prebuild.

## Mac controls and verification

Press Plus at the title, choose **Solo** with A, confirm Cyber Kitty with A and add a bot with X. Hold A to start. Advance the introductions with A, then confirm the first turn to roll six dice.

The Mac development build used `--seen-shaders`. The [109 recorded shader keys](https://github.com/seedds/nxnative/blob/main/dm/games/0100204021538000/shader_seen.tsv) cover this route out of 45,799 shaders found by the scanner. The [prewarm list](https://github.com/seedds/nxnative/blob/main/dm/games/0100204021538000/pso_manifest.tsv.gz) contains 48 render and 22 compute pipelines. The second windowed run showed the menu labels, monster portraits, city, tutorial prompts and dice with no missing shader requests. The partial library lacks the full build's input stamp and buffer tables, so the host used conservative uniform buffers. The address region table reached +2.98 GiB during play.

On an Apple M4 Pro running macOS 27.2.1 with audio and the Metal HUD enabled, the first tutorial turn through the dice roll averaged **59.55 displayed fps** over 20 seconds (1,190 presentation intervals, 95th percentile 16.67 ms). The game kept its own timing. The run exited cleanly.

Later turns, other monsters, multiplayer, save reload, the base version and iOS remain untested. The partial shader list may miss effects outside this route.
