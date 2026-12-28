# NAMCO MUSEUM (`010002F001220000`)

> **3decker-NX:** profile from [seedds/nxnative's open pull request #3964](https://github.com/seedds/nxnative/pull/3964) (a8ad9363, by ishtiaq156; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.2 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Update 1.0.2 (`v131072`) over the base game. Nintendo SDK 3.5.3; Unity IL2CPP and NVN (device API 53.313 in the Mac run). This is the NAMCO MUSEUM application, not the separately packaged PAC-MAN Championship Edition 2 Plus.

## Profile

Loads `main`, `subsdk0` (NintendoSDK_movie), and `sdk`. The RomFS marker is `Data/resources.assets.resS`. No title-specific executable patches are required. The profile retains the memory layout from the Mac-tested survey; the NPDM declares no system resource. Shader tables are generated from the game files during packing rather than checked in.

## Mac test

The packaged 1.0.2 app built on `43ff3b7906a5` with the equivalent provisional settings and shader chain `b341aeaeeb85`. All 590 shaders compiled. An Apple M6 (16 GB) play session lasted about 7 minutes 45 seconds (27,900 frames sampled) with a median of 60.0 fps, no reported audio underruns, and exit 0 from the Home prompt. The run logged one AVC decoder submission error (`-12909`); it did not stop play. Coverage of individual arcade titles, multiplayer, and iOS has not been established.
