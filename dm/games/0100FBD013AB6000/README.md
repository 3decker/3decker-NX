# SnowRunner (`0100FBD013AB6000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100FBD013AB6000) (b69bc8a6, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the opening scene in Michigan.
>
> - Only the update 1.0.42 (`v2490368`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

Nintendo Switch update 1.0.42 (`v2490368`) uses Saber Interactive's engine, Nintendo SDK 10.4.1, NVN, and Havok. The host loads `main` and `sdk`. The game sets NVN depth to near = 0. Its NPDM declares 8 MiB of system resource. The Mac boot measured a 3.14 GiB heap request, which fits the profile's 3.25 GiB heap region.

## Mac validation

On an Apple M6 with macOS 27.2.1 and Xcode 27.2, the registered profile reached the title and rendered the opening Michigan scene without shader-load or pipeline errors. On first launch, decline the agreement to continue offline, then choose New Game, New Campaign, and a save slot. Press X on the Michigan welcome panel to enter the opening scene.

The NSP script's `--platform mac` mode builds the development host and shader library. All 4,956 stages are generated from the user's RomFS. The 43 supplied DLC packages contain licence records. DLC and online features await testing.

## Frame rate

The profile targets 60 fps through shared NVN display pacing. The 1.0.42 game requests two display ticks per frame during startup (`main+0x1a771b8`). Its engine clock (`main+0x194ba80`) computes the time since the previous update from `nn::os::GetSystemTick` and clamps the step to `Game.MaximumDeltaTime`. The 1.0.0 executable uses the same elapsed-time clock (`main+0x122d2d0`). The profile applies to derived builds without executable addresses. The launcher's **Frame rate** setting also offers 30 fps (`DM_FPS_TARGET=30`). [Shared NVN display pacing](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-present-interval-that-is-the-games-only-limit-in-display-mode)

With the truck stationary in the Watchtower tutorial on the M6 Mac, the 1.0.42 development host counted 300 frames at the stock interval and 600 at the new default over matching 10-second windows. Median game frame time went from 33.36 ms to 16.68 ms and the 95th percentile from 34.55 ms to 17.37 ms. The engine clock advanced 19.75 s in 19.95 s at 30 fps and 20.08 s in 20.10 s at 60 fps. The game rendered at 1920 × 1080 with a 1280 × 720 Mac drawable. Metal returned no positive on-screen timestamps in these windows.

## Found on this game

- [Saber's shader caches in padded ZIP archives](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#sabers-shader-caches-in-padded-zip-archives)
- [More than 64 bindings in one shader](../../../peanuts-docs/reference/shaders.md#more-than-64-bindings-in-one-shader)
- [Single-stage programs paired with a cover](../../../peanuts-docs/reference/shaders.md#single-stage-programs-paired-with-a-cover)
- [A present interval that is the game's only limit](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-present-interval-that-is-the-games-only-limit-in-display-mode)

## 3decker-NX: the crash at the start (open)

Eight reports (#2800, #3285, #3287, #3303, #3333, #3347, #3388, #3541) end in one crash at the start, right after the first GPU submission: `pc=main+0x1a85b68`, `lr=main+0x1a85b30`, a read of address 0. The same place on three phones and with Turnip T31v2, R4-patched and R7 and Qualcomm's own driver, so it is not the driver, and the heap request is granted. The logs show no service answered with an error before it, the language, the update and the save (new) are the same in all, and the DLC (none, 30 or 43) change nothing. The missing files are the `logs/` ones of the game's own log handlers.

What the registers show (all eight reports, always the same):

- The null is in the game's own command buffer object, `x19`: a class of `main` (`main+0x294b628`), the sizes 0x10000 and 0x4000, the words 8 and 1, three empty words from +0x20 (the pointer read is the first of them), the device object ("NX64GPU") and, at +0x40, the NVN command buffer.
- That NVN command buffer has 64 KB of command memory, does not record, and its write position is 8 bytes after its last list's first record. The host's shortest list is its 8-byte END, so **its last list is empty**. The last NVN call is `nvnCommandBufferIsRecording`, answered 0, which is right.

Where our host and nxnative (b69bc8a6), on which the game ran on a Mac, answer differently for such a buffer:

| | here | nxnative |
|---|---|---|
| `GetCommandMemoryUsed` after an empty list | 8 | 0 |
| the game's callback asked for control memory | never | at `EndRecording`, when there is none |
| `GetControlMemoryUsed` | 0 | 8 a list |

**Not shown:** which of these, if any, leaves the pointer empty. We have no game files to read the code. The word 8 in the object may be that 8 or an alignment.

- The game option **Loading crash (test)** (`DM_NVN_CTL_MEM`; on by default since 2.1.9, below) answers as nxnative in all three. Not run on a phone.
- The crash report now has `[dm] nvn last calls:` and `[dm] nvn last buffer` ([what they say](../../../peanuts-docs/reference/threads.md#a-crash-on-a-null-pointer-does-not-say-which-pointer)). Look there for `GetCommandMemoryUsed … = 0x8` after `EndRecording (empty)`, and for whether the game ever calls `AddControlMemory`: `control memory 0` in the second line means that it waits to be asked.
- To check: whether the game gets past this point with the option on.

**What six later reports show** (#4106, #4224, #4442, #5674, #5676, #5692; 1.8.5 to 2.0.8, the same `main+0x1a85b68`). They have the `nvn last calls` lines asked for above, and all say the same:

- The game's callback is never asked for control memory. The last buffer has `control memory 0`, and its empty list takes 8 bytes.
- The callback did add 64 KB of command memory (0x10000, the first size in the object), and that block is not in the three empty words. The second size, 0x4000, has no block at all. So the empty pointer is **probably** the control memory block, which we never ask for. nxnative asks for it, and there the game runs.
- **Loading crash (test)** was off in all of them, so nobody has tried it yet. It asks for that memory. #5692 was asked to.

**Does it run for anyone?** No report shows it. Two graphics reports with 4 stars (#3347, #3542) carry logs of this same crash, at the same place, before any picture. #3621, with 5 stars, is about a preparation. Only #3337 says "Works", with no log and no text: the phone model, app version and settings are those of #3333, which crashed three minutes before with another driver, and a later report from the same model with #3337's driver crashes too (#3541). So neither the chip, the driver, the game version nor a setting tells a run that works from one that does not.

**On by default since 2.1.9, and not proven.** `recommend any option.DM_NVN_CTL_MEM=on`. Every log of a start stops at this same place with the option off, before any picture, and nobody who was asked has answered, so there is no known run that it could break. The player can turn it off, and whoever turned it off or on before keeps that choice, also who turned it on and then off again: the app stores both. Only a reset of the game's settings or "Use recommended" goes back to the recommendation. No new Prepare. It goes back to off if a report says that it makes things worse. The Japanese release (`01003310159F8000`) has it on too, though no report of it has come.

## Open

- Later gameplay, save resumption and the base release await validation.
- Final Mac and iOS builds and iPhone testing were skipped.
