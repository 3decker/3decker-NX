# The Journey Down Trilogy (`01008EF00C900000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01008EF00C900000) (b69bc8a6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

The [profile](game.tsv) registers the Switch base release 1.0.0 (`v0`), Nintendo SDK 5.3.0. One executable runs the launcher and the three chapters. The host supplies EGL and OpenGL in place of `subsdk0`. The game loads `main`, `subsdk1` (NintendoSDK_movie) and `sdk`. The NPDM declares zero system resource. The 3.14 GiB startup heap fits the 3.25 GiB heap region.

## Found on this game

- [Unused rectangle sampler precision in GLSL ES](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#unused-rectangle-sampler-precision-in-glsl-es) blocked the launcher. The [capture list](https://github.com/seedds/nxnative/blob/main/dm/games/01008EF00C900000/gl_capture.tsv) records its vertex and fragment stages. The launcher creates an OpenGL 4.5 context and compiles GLSL ES 3.20.
- [An OpenGL launcher hands off to NVN](https://github.com/seedds/nxnative/blob/main/docs/reference/packing.md#an-opengl-launcher-hands-off-to-nvn) when a chapter starts. The split finds one vertex shader and four pixel shaders in `main`. The chapters use NVN 53.209 with the default GL depth range. No game-specific code patches are needed.

## Mac verification

Use the command printed by the [NSP script](https://github.com/seedds/nxnative/blob/main/scripts/build_ipa_from_nsp.py) with `--platform mac`. Choose a chapter with Left or Right and press A. In Chapter One, press A on **New Game**, B to skip the opening movie and B to dismiss **How to Play** after the dialogue. Move the cursor with the left stick and press A on **Power box**.

The development host showed the selector, all three chapter menus, the Chapter One opening movie, dialogue and tutorial. Moving the cursor highlighted the power box and interacting with it started the animation. All three runs exited cleanly with no `[RED]` lines or reported audio underruns.

## Frame rate

On an Apple M6 running macOS 27.2.1, windowed with audio and the Metal HUD enabled, the game rendered at 1920 × 1080 into a 2560 × 1440 drawable. No frame-rate patch was applied.

- The selector averaged 59.7 FPS over 600 EGL swaps in 10.054 s.
- Chapter One at the power box with the cursor stationary averaged 60.0 FPS in the game loop and 59.8 FPS on screen. NVN frames 8401–9000 took 10.0001 s by host frame times and 10.0335 s by presentation timestamps. Both 300-frame reports showed a 25.0 ms 99th-percentile presentation interval and zero discarded frames.

## Remaining validation

Chapter One beyond the power box, gameplay in Chapters Two and Three, save reload and iOS are untested. The standalone Mac app and iOS IPA were not built.
