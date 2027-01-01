# Katana ZERO (`010029600D56A000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010029600D56A000) (b69bc8a6, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.5 (`v262144`) is accepted.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.

The [profile](game.tsv) registers Switch update **1.0.5** (`v262144`). The GameMaker runner reads `game.win`, uses Nintendo SDK **5.4.0** and creates an OpenGL ES 3.2 context through EGL. The host supplies EGL and OpenGL ES on Metal. The rewriter processes `main`, `subsdk1` (NintendoSDK_movie) and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 3 reports of 4 or 5 stars from 3 device models** (Adreno 722, Adreno 740, Adreno 825), app 2.0.5 to 2.1.3. The longest run is of 69 minutes. #4904, #6464, #7743.
- **Problems: 1 report**: 1 that it could not be prepared. All from device models where it also works.

## Build and boot

- The NPDM declares no system resource. The runner's 3.14 GiB startup heap fits the 3.25 GiB heap region.
- The [capture list](https://github.com/seedds/nxnative/blob/main/dm/games/010029600D56A000/gl_capture.tsv) records all 54 stages compiled at startup (26 vertex and 28 fragment: 6 custom stages from `game.win`'s `SHDR` chunk and 48 built-in runner stages from the runtime capture). All 54 translated cleanly into the Mac Metal library.
- No game-specific code patches or host changes are needed.

## Mac verification

Run the command printed by the [NSP build script](https://github.com/seedds/nxnative/blob/main/scripts/build_ipa_from_nsp.py) with `--platform mac`. On the title screen, move up to **NEW GAME** and press A (`J` on the default Mac keyboard map). Press Y (`U`) at the opening rooftop bullet-deflect prompt to enter playable control on the Factory rooftop walkway, then move with the left stick (`WASD`).

The development host booted from a fresh save through the title screen and opening rooftop bullet-deflect sequence into playable control, responded to rightward stick input and exited cleanly on `SIGTERM`. The run reported zero missing shaders, zero dropped draws, zero audio underruns (54,000 callbacks, 0.0 ms zero-padded) and a steady memory footprint (582 MB, 153 MB Metal allocated at frame 16,200).

One startup diagnostic had no observed effect: the host skipped a signal to a [destroyed system event](../../../peanuts-docs/reference/threads.md#service-event-producers-follow-the-binding-lifetime).

Later levels, save reload, the standalone base version (`v0`), final Mac app and iOS IPA packaging, and iOS device behavior remain untested.

## Frame rate

Measured on an Apple M6 (`Mac18,5`, macOS 27.3 build `26C62`, Xcode 27.3 build `27C47`), windowed with a 1920 × 1080 game surface, a 2560 × 1440 drawable, audio (`DM_AUDIO=1`) and FPS HUD (`DM_SHOW_FPS=1`) enabled. Samples count EGL swaps over wall-clock time while the window was visible on the display link, with zero merged frames.

| Scene | Frames | Time | FPS |
|---|---:|---:|---:|
| Title screen | 300 | 5.003 s | 59.97 |
| Opening Factory rooftop, standing still | 600 | 10.023 s | 59.86 |
