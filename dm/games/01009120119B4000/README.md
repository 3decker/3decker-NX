# Deathsmiles I・II (`01009120119B4000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/7c03533d/dm/games/01009120119B4000) (7c03533d, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.0.5 (`v327680`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

The [profile](game.tsv) registers update 1.0.5 (`v327680`), program 0 (the collection launcher) of the 3-program application alongside [Deathsmiles I](https://github.com/seedds/nxnative/blob/7c03533d/dm/games/01009120119B4001/README.md) (`01009120119B4001`) and [Deathsmiles II](https://github.com/seedds/nxnative/blob/7c03533d/dm/games/01009120119B4002/README.md) (`01009120119B4002`). DLC `01009120119B5001` (Additional Characters: Gothic wa Mahou Otome 5 Characters Set) is extracted and mounted as add-on content index 1. All three programs run on NVN with GLSLC (`subsdk0`/`subsdk2`), `NintendoSDK_movie`, and Nintendo SDK 11.4.3.

## Build and boot

Each program declares 0 MB of system resource (`IsVirtualAddressMemoryEnabled` is false) and uses a 3072 MB heap region (`mem_reserve 0xf0000000`, `mem_alias 0x10000000`) to leave room for its ~214–220 MB `.bss`.

The static shaders live in Nintendo SDK NVN Tutorial `.out` binaries (`new_shader/`, `ac_shader/`, `shader/`), picked up by the `.out` reader in `dm/gfx/tools/shader_split.py`. Each program also calls `glslcCompile` for 2 runtime shaders during startup (`0756e0e4bd1e8b45.glslc` and `834bd30f382add24.glslc`), captured automatically by `build_ipa_from_nsp.py`. All three programs translate 168/168 Mac shader libraries with zero failures, zero undecoded bindings, and `lost without failing: nothing`. All three switch to `depth_mode gl` (`near=-w`) during startup.

## Mac verification

Tested on an Apple M1 Mac with `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, `DM_PRESENT_SNAP=0`, and audio enabled (`MacBook Air Speakers`, 44.1 kHz stereo). Program 0 renders the language selector, save dialog, and Cave logo cleanly with zero `[RED]` lines and zero audio underruns across 2,000 callbacks (0.0 ms zero-padded). Programs 1 and 2 also boot cleanly to their title screens with zero `[RED]` lines (see their notes).

Full stage playthroughs, `ExecuteProgram` transitions inside gameplay, movie playback in Deathsmiles II, DLC character selection, standalone base `v0`, and iOS builds are unverified.
