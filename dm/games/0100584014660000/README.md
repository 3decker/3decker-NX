# Mecha Ritz: Steel Rondo (`0100584014660000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/d1ceab06/dm/games/0100584014660000) (d1ceab06, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.

The [profile](game.tsv) registers base release 1.0.0 (`v0`). Mecha Ritz: Steel Rondo uses SDL2 audio/input, OpenGL 3.2 through EGL, and Nintendo SDK 13.3.0. The host supplies EGL and runs the OpenGL calls on Metal (`subsdk0`, `NintendoSDK_OpenGL`, and `subsdk1`, `NintendoSDK_Vulkan`, are not loaded).

## Build and boot

The NPDM declares 0 MB of system resource (`IsVirtualAddressMemoryEnabled` is false). `main` requests a 3.14 GB heap, which fits inside the 3.25 GB heap region (`mem_reserve 0x100000000`, `mem_alias 0x10000000`).

Both GLSL 1.50 shaders (one vertex shader supporting horizontal and TATE rotation modes, one fragment shader) compile during startup before the first frame with no user input required. The [capture list](https://github.com/seedds/nxnative/blob/d1ceab06/dm/games/0100584014660000/gl_capture.tsv) records both shaders, and `gl_shaders.py` translates 2/2 into the Mac Metal library with zero failures.

On frame 1, the game calls `glBindTexture` with `1196305456` (`0x474E2C30`, ASCII `0,NG` from SDL's `gamecontrollerdb.txt` bytes in RomFS/stack memory), logging one `[RED] glBindTexture of name 1196305456` line. The host safely ignores the out-of-range texture name without affecting rendering.

## Mac verification

Tested on an Apple M1 Mac with `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and audio enabled (`MacBook Air Speakers`, 44.1 kHz stereo). The language select screen, **OPTION** menu, and **SELECT MECHA** screen all render cleanly with side borders, 6 Metal pipelines built from the 2 shaders, zero missing shaders, and zero audio underruns across 4,000 callbacks (0.0 ms zero-padded).

Standalone gameplay and late-stage runs, iOS builds, and later updates (none present in the dump) are unverified.
