# Golf Story (`0100779004172000`)

> **3decker-NX:** provisional profile from [seedds/nxnative issue #1958](https://github.com/seedds/nxnative/issues/1958) (that project and its survey tool are MIT), never run on Android and not yet tested in 3decker-NX (sin probar). The run below is that report's, on an iPhone.
>
> - It ships no shader tables. Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding the shaders takes longer than in most games.
> - `pso_manifest.tsv` is nxnative's list of the pipelines its players recorded, one row for each program: the preparing step before the first start compiles those.
> - Four of its modules (`subsdk0` to `subsdk3`) are the same builds as [Overcooked! Special Edition](../01009B900401E000/README.md)'s, also untested here. The report gives no build ID for `subsdk4` and `sdk`, so the profile names none.

Update 1.0.1 (`v65536`) over the base game. Unity (IL2CPP) with FMOD on Nintendo SDK 1.6.0 and NVN. The profile loads `main`, `subsdk0` to `subsdk4` and `sdk`.

## On an iPhone

The report's author built it from their own dump with the provisional profile of nxnative's survey, which nobody checked by hand, and played it on an iPhone 15 Pro Max:

- All 491 shaders were translated.
- A steady 60 fps, with 3 to 4 ms of GPU time a frame and a footprint of about 1.4 GB.
- Both saves were written, the audio had no dropouts, and switching to docked from the game's menu gave 1080p.
- Frames of 25 to 75 ms the first time an effect was drawn, and three single frames of about 250 ms, likely the game loading.
- The game looks up `nvnDeviceWaitForError` and never calls it.

## Open

Everything on Android: Prepare, the start, play. The base version without the update was not reported.
