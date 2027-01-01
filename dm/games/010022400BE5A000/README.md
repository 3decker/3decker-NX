# Yu-Gi-Oh! Legacy of the Duelist : Link Evolution (`010022400BE5A000`)

> **3decker-NX:** profile from [shirai91/nx2android](https://github.com/shirai91/nx2android/tree/main/nxnative/dm/games/010022400BE5A000) (12e8da66, by rospec14; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's: AYN Odin 2 (Adreno 740), Turnip: the title, a story duel, cutscenes, the card shop and saving, 30 fps.
>
> - Only the update 1.0.1 (`v65536`) is accepted.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.
> - `DM_GL_STRAY_SEMI=1` left out: this app does it by itself, for every OpenGL shader a phone refuses.
> - `DM_GL_SWAP_INTERVAL=2` left out: the option DM_GL_HALF_RATE keeps 30 fps here.
> - Added here (`option DM_GL_HALF_RATE`): the game moves one step a frame and sets no rate, so at 60 fps it runs twice as fast (README.md).
> - Added here (`recommend any`): on for every phone, as its author's app has it (README.md).
> - Later stories and local multiplayer were not tried by its author.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 725, Adreno 750), app 2.1.4 to 2.1.5. The longest run is of 31 minutes. #7833, #8134.
- No report of a problem.

## Game version

- Update 1.0.1 (v65536, main build `cdc49702ee3df923fb3773bf77f33102`). The base game alone was not tested.

## Frame rate

- 30 fps, with no late frames on the AYN Odin 2. The GPU is about 8 to 9% busy and the CPU 7 to 12%, so the port needs no dynamic resolution.
- The game's speed is tied to its frame rate, and the game never sets a swap interval, so without a cap it presents at 60 fps and every animation runs twice as fast (the duel tutorial's pointing hand bobs every 0.75 s at 60 fps against 1.49 s at 30). Its author's app holds it at 30 with `DM_GL_SWAP_INTERVAL=2`; here the option `DM_GL_HALF_RATE` (`vka_glwin.inc`) keeps each frame for two display ticks at least.

## Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 (Android 13) | Adreno 740 | Mesa Turnip KIMCHI v26.0.0_R8 (packed by default) | 1.0.1 (v65536) | `v0.4.0` | plays: the title, a story duel, cutscenes, the card shop, card details and saving |

## In its author's app

- The game draws with OpenGL ES on the device's own GLES driver. The port presents its frames through Vulkan, on Turnip, which the profile packs by default (`vulkan_driver turnip`; tested with KIMCHI v26.0.0_R8). `--vulkan-driver system` keeps the device's own Qualcomm Vulkan driver, which was not tested.
- The profile sets `DM_GL_STRAY_SEMI=1` for you. Without it the movies stay black, because Adreno's GLSL compiler rejects the stray `;` after `void main() {...}` in the game's movie shaders.

## Quirks and known issues

- Experimental: later story arcs, online play and local multiplayer were not tested.
