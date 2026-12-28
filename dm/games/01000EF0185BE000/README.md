# Sophstar

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/e1ac7407/dm/games/01000EF0185BE000) (e1ac7407, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.1 (`v65536`) is accepted.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.

- Title ID: `01000EF0185BE000`
- Build: `v65536` (`1.0.1`, base `v0` + update `v65536`, `main=191be34ecf18216f5a3936eedb6609d0`, `subsdk1=c781dd63daf0ddcdb9975da50a198f93`, `sdk=2aef2cffb104ee7c9e212fd2f4c731e9`)
- SDK: `14.3.0` (`subsdk1` `NintendoSDK_movie`; `subsdk0` `NintendoSDK_OpenGL` omitted)
- Engine: GameMaker (`.win`), OpenGL ES 3.2 (`dm/gfx/gl/hle_gl.m`)

## Status

Verified on Mac (Apple M1, 8 GB RAM):
- Boots cleanly at `1920x1080` through `RED ART GAMES` logo, `BANANA BYTES` logo, animated intro, and live gameplay (`PROBE-D`, stage 1 bullets, enemies, HUD, and tate bezel artwork) with **0 `[RED]` lines**.
- `106/106` runtime GLSL ES 3.20 shaders (`36` vertex, `70` fragment) captured before gameplay and translated cleanly into `gl_shaders.metallib` (5 s); `DM_GL_CAPTURE` through frame 2100 emitted no additional shaders beyond those 106.
- Intro movie decoded cleanly (`135` video frames avg `3.51 ms`, `215` audio packets avg `0.25 ms`).
- Save commit verified cleanly (`save.work` → `save`).

Remaining validation:
- Full playtest across modes/stages/bosses, speaker audio check, and post-playtest log check for enqueue-to-screen latency and dropped frames.

## Profile notes

- No rewriter cuts or host overrides are needed.
- `modules` loads `main subsdk1 sdk` (`subsdk0` is Nintendo's OpenGL driver, replaced by `dm/gfx/gl/hle_gl.m`).
- `gl_capture.tsv` lists the 106 GLSL shaders captured at startup.
