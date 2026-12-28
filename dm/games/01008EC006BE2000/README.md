# Art of Balance

> **3decker-NX:** profile from [Zer0one's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/6acd0c59/dm/games/01008EC006BE2000) (6acd0c59, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.1 (`v65536`) is accepted.
> - The reader of its `SHDRNX` shader objects (`shader_split.py` `shn_nx1`) is here since 2.0.1; before, Prepare found almost no shaders. Checked on made-up files only.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Switch, `01008EC006BE2000`, version 1.1 (v65536), SDK 5.4.0, NVN. The Mac app uses the base game with the update. The profile follows the surveyed module order and system resource size. No game-specific code changes were needed. The prewarm list is empty, so the first run creates pipelines on demand.

## Found on this game

- Resolved. [SHN resources and embedded shader objects](https://github.com/seedds/nxnative/blob/6acd0c59/docs/reference/shaders.md#shn-resources-and-embedded-shader-objects) covers the Switch `SHDRNX` programs. The split yielded 320 vertex and 320 pixel shaders in 320 pairs, including those in objects, sets and menus. All 640 compiled.
- Resolved for this build. [Building MetalFX with an older SDK](https://github.com/seedds/nxnative/blob/6acd0c59/docs/reference/rendering.md#building-metalfx-with-an-older-sdk) covers the shared host build. The local build used the macOS 26.5 SDK, Metal 32023.883, `MAKEFLAGS=MACOS_MIN=26.5` and the packer's `--platform mac-app --allow-other-metal --gpu none`. This game does not exercise DLSS.

## Mac check

On an Apple M4 running macOS 26.5.1, the packaged executable with `--no-launcher` reached the title screen and the first Arcade puzzle. Scripted inputs pressed L and R together, confirmed with A, moved the stick up and left to select Arcade and confirmed again. In the first puzzle, move to a piece, press A, move above the platform, rotate with R and release with A. The piece settled on the platform. The process exited cleanly. The default keyboard mapping uses Q and E for L and R, WASD for the stick and J for A.

## Open

The host reported a 1745×981 to 872×490 texture copy (formats 260 to 55) it could not perform and [unbound vertex uniform slot 2](../../../peanuts-docs/reference/rendering.md#an-unbound-uniform-slot-reads-the-zero-bank). Visual impact is unverified. Level completion, other modes, physical controllers, listening tests, save persistence and iOS remain untested.
