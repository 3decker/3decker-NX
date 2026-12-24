# Sonic Mania (`01009AA000FAA000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01009AA000FAA000) (7d6e8c55; MIT), never run on Android and not yet tested in 3decker-NX (sin probar). The runs below are its author's, on a Mac.
>
> - It ships no shader tables. Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding the shaders takes longer than in most games.
> - `pso_manifest.tsv` is nxnative's list of the pipelines its players recorded, one row for each program: the preparing step before the first start compiles those.

Switch update 1.04 (`v131072`) uses Retro Engine v5, Nintendo SDK 4.5.0 and NVN 53.313. The [profile](game.tsv) loads `main`, `subsdk0` and `sdk`. The NPDM declares no system resource and the Mac boot requests a 1.75 GiB heap within the standard 3.25 GiB heap region.

The eight `Shaders/*.bnsh` files yield nine distinct shader stages, all compiled for the Mac by the standard NVN chain. The game uses the shared SDK 4 rewrite and host paths. With the supplied Encore add-on, the host reports DLC index 1 and the title screen shows Sonic Mania Plus.

## Mac validation

Run the command printed by the development build with `DM_METAL_HUD=1`. From a fresh save, press **A** at the title, accept the autosave notice, then select **Mania Mode** and a save slot.

The Mac development host reached Green Hill Zone Act 1 through the opening cutscene and wrote `SaveData.bin`. The game rendered to a 1920×1080 swapchain in a 1280×720 window. AudioOut reported zero underruns in the first 16,000 device callbacks. The boot and opening gameplay logs had no `[RED]` lines.

## Frame rate

On an Apple M6 Mac mini running macOS 27.2.1, Green Hill Zone Act 1 averaged **60.0 submitted fps** over 4.5 seconds while standing still, with a median frame time of 16.67 ms and a p95 of 16.70 ms. The display link scheduled 60.0 fps. macOS returned no compositor presentation timestamps in this run.

## Open

Later stages, Encore Mode gameplay, the base build without the update and iOS await verification.
