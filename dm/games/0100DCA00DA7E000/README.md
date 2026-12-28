# Contra Anniversary Collection (`0100DCA00DA7E000`)

> **3decker-NX:** profile from [seedds/nxnative's open pull request #3968](https://github.com/seedds/nxnative/pull/3968) (2185b1ed, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the menus and a game.
>
> - Only the update 1.1.1 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Update 1.1.1 (`v131072`), Nintendo SDK 6.5.0 and NVN. This is the multi-game collection, not the standalone Arcade Archives release.

## Profile

Loads `main` and `sdk` with `alldata.bin` as the RomFS marker. The NPDM declares no system resource. The profile keeps the tested memory layout, and the packer generates the shader tables from the input. No title-specific executable patches. The existing pipeline prewarm manifest is unchanged.

## Mac test

The packaged app built on `43ff3b7906a5` from equivalent provisional settings with shader chain `b341aeaeeb85`; all 14 shaders compiled. On Apple M6 (16 GB, macOS 27.0.1) a play session of about 1 minute 45 seconds reached 6,300 sampled frames at 60.0 fps median. DualSense connected as player 1. One audio underrun (5 ms zero-padded) was logged in the first callback report, with none in the later reports. No red errors or crash, and the app exited with code 0. Individual game coverage, two-player co-op and iOS are unverified.
