# Princess Maker 2 Regeneration (Asia)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/0100D4F01ABF2000) (07f4acc4, by isairz; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: Retroid Pocket 6 (Snapdragon 8 Gen 2), Turnip 26.0.0 R8: over ten minutes in Korean.
>
> - Only the update 1.0.1 (`v65536`) is accepted.
> - Use Turnip: with Qualcomm's own driver the name screen loses its text.

Use the Asian release (0100D4F01ABF2000) with update 1.0.1 (65536). The base version and other regions are untested.

## Retroid Pocket 6

Use Turnip 26.0.0 R8 on Adreno 740. With the system driver (Qualcomm 676.53), the opening and title menu worked, but after surname entry only the entered name and highlighted character appeared. The prompt and the rest of the grid were invisible. Turnip rendered the grid and prompts.

## Test scope

Tested on Android with the profile bundled in a separate test app at core 3194b7c and a desktop-built pack. The shader scan found 3,248 shaders in Unity data and main.

On Turnip, selected Korean in Settings, skipped the story opening, entered names with the Android keyboard and checked stats. Played the January schedule with a natural science class and two periods of free time. Saved to slot 1, stopped the app and loaded from the title screen. Luna Test, January 31, 1210 and 30 G matched the saved state.

## Standalone kit 1.0.0

A separate 0.2.3-dev app (3086b51) showed No Support before import. Imported the unsigned file from the game page, selected the local 1.0.1 dump and built on the Retroid Pocket 6 in 50 seconds. No desktop pack was present. The first launch used an empty pipeline cache, Turnip R8, docked 1x and the default 60 fps setting.

Played in Korean for over ten minutes after the opening. Entered the eastern forest, spoke to a guard, camped, encountered a mantis, returned home, saved in slot 1, met the fortune teller and fought in the October tournament. The text speed setting was raised to 500% during the run. ADB touch input included scripted schedule and dialogue sequences. The system driver issue above was observed in the earlier bundled test. Resumed after screen-off, reloaded slot 2 (November 30, 1217) and reached the homemaker ending, results and credits.

## Fast Prepare

On the development Mac, a full scan of 111 RomFS files took 7.73 s. A targeted scan of four files took 1.55 s. The shader map, shader facts, shader pairs and PSO pairs were byte-identical.
