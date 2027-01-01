# Metal Gear Solid 2: Sons of Liberty — Master Collection Version

> **3decker-NX:** profile from [NamelessSaint8/nxhost](https://github.com/NamelessSaint8/nxhost/tree/main/games/0100A4301AA0C001) (d86b0f5b, by NamelessSaint8; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's: Lenovo Legion Y700 (TB323FU, Adreno 840): a save loaded into play at 60 fps, with a frame rate change that is not taken here.
>
> - Only the update 2.1.0 (`v720896`) is accepted.
> - `DM_LAUNCH_PARAMETER=-region eu -lan en -selfregion EU -launcherpath 0` left out: what the collection's first screen tells the game when it starts it, which that screen does here.
> - `DM_LAUNCH_PREOPEN_USER=1` left out: the player's account, which the collection's first screen hands over here.
> - `DM_FRAME_RATE_MENU=game` left out: a frame rate choice in its menu.
> - `patches.py` left out: its 60 fps code is not taken, as its author did not compare the game's speed with the console's; the game keeps the console's frame rate.
> - It is part of a collection: start it from the collection's first screen, which tells it its language.

## Android 2.1.0

[Build recipe for the collection](https://github.com/NamelessSaint8/nxhost/blob/main/games/0100C1301A9C2000/README.md#build-all-three-games)

The profile launches gameplay program `0100A4301AA0C001` directly. The host supplies the recorded English launch argument and the local account handle once. The guest requested about 2.33 GiB of heap on the Y700, so the layout provides a 2.375 GiB heap region. The timing and triple-buffer edits are bound to the exact main build and original instruction bytes. The Android pause menu leaves timing under guest control.

On the Lenovo Legion Y700 TB323FU, the Tanker Aft Deck save reloaded into controllable gameplay after a full restart and averaged 59.98 displayed FPS. The initial 25-second gameplay sample had a 16.67 ms 99th-percentile interval and zero gaps over 50 ms. Game speed and audio timing still need comparison with stock.

The 141.12 Codec call shows both portraits after rebuilding the Android shader bundle. The portrait vertex shader writes RGB, and the pixel shader multiplies texture alpha by the fourth varying component. Vulkan now supplies the NVN default of 1 for that component. [Shared shader fix](https://github.com/NamelessSaint8/nxhost/blob/main/docs/engine/reference/shaders.md#unwritten-components-of-a-written-output-start-as-0-0-0-1)

The built-in Missions code unlocked Snake (MGS1) on the Y700 and retained the unlock after restarting. The current pack contains no external gameplay cheat file.
