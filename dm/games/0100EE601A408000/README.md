# Arcade Archives TETRIS THE ABSOLUTE THE GRAND MASTER 2 PLUS (`0100EE601A408000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100EE601A408000) (bc740a8d, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.1 (`v65536`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - It makes shaders when it starts: Prepare opens it once by itself to finish.

Update 1.0.1 (`v65536`) runs ARIKA's arcade game in HAMSTER's Arcade Archives emulator on Nintendo SDK 14.3.0 and NVN. At boot the game compiles its shaders through `subsdk2`. The packer captured three compiler outputs and built two vertex and two pixel shaders for Metal. [Game profile](game.tsv) · [Runtime shader capture](../../../peanuts-docs/reference/shaders.md#built-in-shaders-compiled-with-the-games-own-glslc)

## Mac gameplay

Run `python3 scripts/build_ipa_from_nsp.py "<NSP folder>" -k "<prod.keys>" --platform mac`, then launch the game with the command it prints. Select **Original Mode** and press **A** to advance through the controls. At the arcade title screen, **L** inserts a credit and **R** starts one player. Choose **Normal**. Left and right move the piece, **Y** rotates it left, and **A** rotates it right.

On an Apple M4 Pro, two pieces locked and the board reached level 2. With the Metal HUD enabled, the Mac displayed **60.0 FPS** during active play. Frames 8,401 through 9,300 accounted for 900 displayed frames in 15.00 seconds, with a median on-screen interval of 16.67 ms and zero discarded frames.

The base game alone, later levels, other modes and iOS gameplay remain untested.
