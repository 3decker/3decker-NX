# Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy – Deluxe Edition (`0100FB700D224000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100FB700D224000) (b69bc8a6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.1 (`v65536`) is accepted.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.

> **3decker-NX, 2.1.4:** it closed at the start on a phone (report 7223): it names no OpenGL version, and the system gave it OpenGL ES 1.1, without shader calls. It gets OpenGL ES 3 now ([rendering.md](../../../peanuts-docs/reference/rendering.md#games-that-draw-with-opengl-on-android)). Not run on a phone since; `DM_GL_LOW_ES3=0` goes back to the old request, to compare.

> **3DECKER-NX, 2026-12-28:** the adjustable clocks of the SDK are answered in `dm/host/hle_time.c` now, for every game: in this SDK their own code asks a time service object that is null here (seen by nxnative on the Korean 1.0.0). Not run on a phone here yet.

The [profile](game.tsv) registers Switch update 1.0.1 (`v65536`) over `v0`. SDK 7.3.2, CRIWARE audio, EGL/OpenGL and NintendoSDK_movie. The host supplies the GL imports in place of `subsdk0` and loads the movie module (`subsdk1`). The [capture list](https://github.com/seedds/nxnative/blob/main/dm/games/0100FB700D224000/gl_capture.tsv) covers the seven vertex and fifteen fragment shaders built at startup.

## Running on Mac

Run `python3 scripts/build_ipa_from_nsp.py "<NSP folder>" -k "<prod.keys>" --platform mac` and use the command it prints. Confirm the autosave notice on first launch. Select **New game** with A, enter a player name and confirm. For a scripted opening, set `DM_KBD=Kat` and press A periodically through the menus and dialogue. During a movie, press B to show **Skip**, B again to select it and A to confirm **Yes**.

Verified in American English on the Mac development host through autosave (`head.lmj`), the title screen, name entry, movie playback and skipping, the prologue **Lady and a Tramp** and the interactive board of Puzzle 001, **Care for a Cake?**. The run logged no missing shaders, dropped draws or audio underruns. Puzzle completion, later cases, standalone v0 and iOS are unverified. Final Mac app and IPA packaging were skipped.

## Frame rate

Apple M4 Pro at 1920 × 1080 with audio enabled. Timing uses elapsed wall time between the host's GL frame records. The opening movie presented at 60.0 fps (frames 4200–5400 in 20.00 seconds). The decoder reported 24 pictures per second. Puzzle 001 averaged **59.7 fps** (frames 9600–10500 in 15.07 seconds, including a screenshot at the start). No frame-rate patch.

## Found on this game

- [OpenGL struct arrays and scalar boolean mix](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#opengl-struct-arrays-and-scalar-boolean-mix) (resolved). Seven fragment shaders failed to compile during capture before a null access at `main+0x2e0b48`. A clean capture now compiles all 22 stages and reaches the frame loop.
