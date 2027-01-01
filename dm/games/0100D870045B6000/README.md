# Nintendo Entertainment System – Nintendo Classics (`0100D870045B6000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100D870045B6000) (e6854355, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: the library and the opening of Ikari Warriors, about 60 fps; no other game, suspend point or rewind.
>
> - Only the update 9.1.0 (`v2621440`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

The supplied NSPs use the older **Nintendo Entertainment System – Nintendo Switch Online** name. Update 9.1.0 (`v2621440`) uses SDK 20.5.21. Nintendo's NES emulator and Lua library interface render through NVN.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 650), app 2.1.5. The longest run is of 4 minutes. #8137.
- No report of a problem.

## What it needs

The [game profile](game.tsv) loads `main`, `subsdk0` and `sdk` in Horizon order. The last two modules are byte-identical in this update. The NPDM declares zero system resource, so the profile uses the 4 GiB layout with a 3.25 GiB heap region. The shader split finds 23 stages in GLSLC outputs under `bootapp/`, `sysdata/` and in `main`. All 23 build for macOS and iOS.

## Mac playtest

From a fresh save, select **One Player**, then press A on **Ikari Warriors** and Plus at its title screen. On the Mac keyboard, the arrows are the D-pad, J is A, K is B and Return is Plus. Z and C together open the Suspend Menu. A scripted launch uses `DM_KEYS=6:A,11:A,25:Plus` and `DM_FOCUS_KEEP=1` to keep the game rendering while the test window is in the background.

On Apple M6 with macOS 27.2.1, the packaged app reached the first playable scene of **Ikari Warriors** from a fresh save. The menu and game ran at about 60 fps (16.67 ms median frame time) at 1920 × 1080 guest output. The captured PCM contains interface sound from the first audio renderer and NES sound from the stereo audio output that opens when the title launches. The local route works with the host's standard offline behavior.

## Found on this game

- The SDK's controller bus probe needs a [response for an absent accessory](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#external-controller-bus-lookup).
- Starting a title submits [mission events through `mnpp:app`](../../../peanuts-docs/reference/services.md#mission-events-through-mnppapp), which the shared offline host already handles.

## Open

- The unsigned arm64 IPA passes archive verification. iPhone and iPad testing remains open.
- The Mac smoke test covers the library and the opening of Ikari Warriors. The other catalogue entries, extended play, suspend points, rewind and multiplayer remain open.
