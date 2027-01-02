# Core Keeper (`010070201D1BA000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010070201D1BA000) (db0c6fec, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: a new world, saved and opened again.
>
> - Only the update 1.3.0.5 (`v2490368`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `fps_target` is left out: nxnative's rule for it is not in this app, so the game keeps its own frame rate.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

The [profile](game.tsv) registers Switch update 1.3.0.5 (`v2490368`) over the base package. This build uses Unity 6000.0.59f2 IL2CPP, FMOD, Nintendo SDK 20.5.21 and NVN 55.15. The host loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The shared loader also loaded the registered `Plugins/Party.nro` from RomFS during startup.

## Memory and rewriting

The NPDM declares 16 MiB of system resources. Unity allocates through SDK address regions. In the first 15 seconds of `nnMain`, address reservations reached 2.77 GiB into the profile's 4.375 GiB alias region. The SDK's address-region node area uses the existing function-matched cut. [The SDK's address-region node area](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)

The shared rewriter emitted 66,336 branch hops for the 279.5 MiB `main` text segment. Core Keeper needs no title-specific instruction patches. [Distributing branch hops between patch areas](https://github.com/seedds/nxnative/blob/main/docs/reference/rewriter.md#distributing-branch-hops-between-patch-areas)

## Shaders

The split found 2,829 stages in Unity serialized assets and bundles under `Data/` and in `main`. All 1,299 vertex, 1,303 pixel, 196 compute and 31 geometry shaders compiled for the Mac development host with shader chain `da51882ee408`. All shader keys requested during the startup check were in the split. The game selects near-zero NVN depth, so the profile uses the same mode for offline pipeline bases.

## Frame rate

The Switch game requests two vblanks per frame. Its `PrefsManager::get_targetFrameRate` returns a constant 30 at `main+0xf780220` in 1.3.0.5, including when the save contains a frame-rate preference. The profile sets `fps_target 60`. The rewriter locates `Application.targetFrameRate` and `QualitySettings.vSyncCount` through Unity's registered internal calls. The host changes the active quality level's count from two to one and applies the matching present cap. The target is the only title-specific setting, and the engine fields are found again on compatible updates. On Mac, `DM_FPS_TARGET=0` restores the game's original timing. [Shared Unity frame-rate support](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#unitys-vsynccount-and-targetframerate-found-through-the-internal-call-table)

Standing in the same saved cave on the M6 Mac with a 120 Hz display, the 30 fps mode averaged 26.6 displayed fps and the new default averaged 60.3. The median display interval went from 33.33 to 16.67 ms, and host CPU use went from 43% to 65% of one core. In separate probed runs, the Unity world clock advanced 9.19 s in 9.19 s at the original rate and 9.25 s in 9.25 s at the new rate. The NetCode server uses the world's elapsed-time delta to schedule its fixed simulation ticks.

## Mac verification

The development host reached the title and created a Standard single-player world and character on Apple M6 with macOS 27.2.1 (26B131) and Xcode 27.2 (27B52). The game accepted both names through the software keyboard hook and committed the world and character data. To reproduce the route in the Mac window, use J (Switch A) to select **Play Single Player**, choose a world slot and create or select a character. The arrow keys are the D-pad.

On the normal Mac address layout, the default Metal 4 pipeline rendered the opening cave after the intro, and the game saved the generated world. A separate run reloaded a saved world with the profile's compact alias region. Both runs reached gameplay without crashes, missing shaders or pipeline errors.

## Found on this game

- **Resolved.** The HUD remained visible over a black cave during unattended testing. When Horizon sends focus notification 15, `SwitchPlatform::OnSwitchNotificationMessageReceived` reads the new focus state at `main+0xf3f70c8`. The game treats loss of focus as an active overlay, and `MenuManager::PlatformOverlayStateChanged` disables the world camera at `main+0xf3217d0`, leaving the UI camera active. In two scripted focus round trips, the camera count dropped from two to one and the cave rendered again each time focus returned. Focus the game window for normal play. For unattended Mac tests, keep focus with `DM_FOCUS_KEEP=1`, as the regression harness does. [A regress run stops when another app takes the key window](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-regress-run-stops-when-another-app-takes-the-key-window)

## Open

- **The game stops itself in its first second, on two Android phones; cause not known.** Reports #5299 (2.0.5, Adreno 830) and #6991 (2.1.1, Mali-G610 with PanVK), both with a new save: right after `oe::SetFocusHandlingMode 1`, `game called nn::diag abort: Result 0`, with the same backtrace (`main+0xf3f753c`, `main+0xf2d5714`, `main+0x3812fb0`). The first address lies just after `SwitchPlatform::OnSwitchNotificationMessageReceived`, so the game's own platform code gives up, and not a GPU driver. No other Android run of this game is known here. Players' captures in nxnative show this version running on the Mac. Ruled out: the preselected user (answered yes) and the language.
  - To find the call it does not like: `DM_HLE_LAST=32` in Extra environment (off by default, not run on a phone) names the SDK functions called last before the stop. The newest is the abort itself.
- Later gameplay, multiplayer, the base package alone and iOS gameplay are unverified. Final Mac app and iOS IPA packaging were skipped.
