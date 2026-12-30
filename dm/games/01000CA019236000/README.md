# Hazelnut Hex (`01000CA019236000`)

> **3decker-NX:** profile from [BalkrishanSingh's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/db38bab0/dm/games/01000CA019236000) (db38bab0, by BalkrishanSingh; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the menus and play, 60 fps.
>
> - Only the update 1.1.0 (`v65536`) is accepted.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.

The Mac host runs Switch update **1.1.0** (`v65536`) through menus and gameplay at 60 fps with sound. The game uses **GameMaker** (`game.win`) and Nintendo SDK **16.2.4** with OpenGL ES 3.2 through EGL.

## What it needs

| Profile input | Why |
|---|---|
| `modules main subsdk1 sdk` | The runner creates an OpenGL ES 3.2 context through EGL. The host supplies EGL and OpenGL on Metal, so NVIDIA's OpenGL driver in `subsdk0` stays unloaded. `subsdk1` supplies `NintendoSDK_movie`. |
| `romfs_marker game.win` | RomFS holds the GameMaker bundle (`game.win`, `.ini`, `.png`). |
| `sys_resource 0x0` | The NPDM declares no system resource; the runner requests a 3.14 GiB heap in the host's 3.25 GiB heap region. |
| [`gl_capture.tsv`](https://github.com/seedds/nxnative/blob/db38bab0/dm/games/01000CA019236000/gl_capture.tsv) | Lists the 59 GLSL stages captured at boot (27 vertex, 32 fragment), which `gl_shaders.py` translates into one Mac Metal library (`gl_shaders.metallib`). |

## Mac check

On an Apple M1 Mac, the standalone `.app` rendered menus and gameplay at 1920×1080 with 59/59 offline shaders loaded (9 pipelines active), zero `[RED]` warnings, and stable footprint (~1,118 MB, 630 MB Metal allocated). Over 37,800+ frames with `DM_PRESENT_LINK=0`, `DM_FRAMEGEN=0`, and `DM_PRESENT_SNAP=0`, enqueue-to-screen latency held at **p50 31.5 ms / p95 32.2 ms**.

## Found on this game

- Audio output release events in `dm/host/hle_audio.c` should signal via `hle_signal_system_event_binding` (generation binding) rather than a raw `SystemEvent` pointer, because GameMaker destroys its stack-local release event after opening audio while polling `GetReleasedAudioOutBuffer`.

## Open

- Base build (`v0`) and iOS packaging are untested.
