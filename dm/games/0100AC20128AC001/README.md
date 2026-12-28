# CHRONO CROSS (`0100AC20128AC001`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100AC20128AC001) (f1d0d4a7, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.3 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 0100AC20128AC000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - It is part of a collection: start it from the collection's first screen, or from its own card.

Program 1 of [CHRONO CROSS: THE RADICAL DREAMERS EDITION](../0100AC20128AC000/README.md), tested with update 1.0.3. The [profile](game.tsv) uses the collection's existing program handoff. Movie assets are loose Bink 2 files, and the shader split reads GLSLC outputs.

## Found on this game

- [Register moves between shader copy arguments](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#register-moves-between-shader-copy-arguments) prevented the splitter from recovering one embedded pixel shader.

## Mac input

Press A at the title and through first-run options. Choose Confirm on the name screen, then advance the opening dialogue with A. The Mac smoke test reached the first room and moved Serge with Down. It then held L+R+ZL+ZR+Plus to return to the collection menu.

## Open

- The return shortcut logged `[RED] BeginRecording re-entered` once just before `oe::ExecuteProgram(0)`. The program switch completed and the menu accepted input. The command-buffer diagnostic's cause is unconfirmed.
