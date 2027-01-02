# ACA NEOGEO THE KING OF FIGHTERS 2000 (`0100B97002B44000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100B97002B44000) (314d692b, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - It makes shaders when it starts: Prepare opens it once by itself to finish.
> - Nobody has told us yet how its sound is; it has the same modules and the same kind of reverb as METAL SLUG 2, which is silent on two phones. If this one has no sound at all, turn on its option Sound fix (`DM_AUDREN_FX_DRY`, off by default): it passes on the sound the game sends through its reverb, without the echo. Not confirmed on a phone.

Base game 1.0.0 (`v0`), Nintendo SDK 1.3.1. HAMSTER’s ACA NEOGEO emulator uses NVN on Switch.

The [profile](game.tsv) records the module build IDs and checks for `c1.bin.gz` in RomFS. This release also loads `subsdk1`, `subsdk2` and `subsdk3`. The packer captures one vertex shader and one pixel shader compiled through `subsdk0` and builds their Metal libraries. [Runtime shader capture](../../../peanuts-docs/reference/shaders.md#built-in-shaders-compiled-with-the-games-own-glslc)

## Mac gameplay

After player and striker selection, K’ faced Chang on the shopping street. The round clock counted down from 50 to 39. Tested in the Mac host’s windowless mode with a fresh save folder and the user selector dismissed.

Use the shared instructions to start a one-player game. [Arcade controls](../0100EBE002B3E000/README.md#arcade-controls)

## SDK 1 limitations

The host outputs the dry audio signal when the game requests I3DL2 reverb. It also reports an unknown NVN entry point, `nvnDeviceWaitForError`, during startup. The game reached the scene above with both diagnostics. [SDK 1 audio renderer](https://github.com/seedds/nxnative/blob/main/docs/reference/audio.md#sdk-1-the-renderer-is-the-audrenu-service)

## iOS and remaining validation

The unsigned `AcaNeogeoTheKingOfFighters2000.ipa` contains the matching game modules, RomFS and iOS Metal shader library. Later opponents, two-player play, save reload and gameplay on an iPhone remain unverified.
