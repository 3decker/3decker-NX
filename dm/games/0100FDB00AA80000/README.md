<!-- game facts: made by docs/gen_tables.py from android.tsv; edit android.tsv, not this block -->

> **3decker-NX:** profile from [shirai91/nx2android](https://github.com/shirai91/nx2android/tree/main/nxnative/dm/games/0100FDB00AA80000) (f650e948, by shirai91; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's: iQOO 9 (Snapdragon 8 Gen 1): title, menus, dialogue, field and opening movie, 30 fps.
>
> - Only the update 1.1.0 (`v65536`) is accepted.
> - It draws with OpenGL ES: the phone's own OpenGL driver runs it whatever Vulkan driver is chosen, and it has no save states yet.
> - The Japanese release.

> **3DECKER-NX, 2026-12-28:** the adjustable clocks of the SDK are answered in `dm/host/hle_time.c` now, for every game: in this SDK their own code asks a time service object that is null here (seen by nxnative on the Korean 1.0.0). Not run on a phone here yet.

# Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy DX+

![Layton's Mystery Journey: Katrielle and the Millionaires' Conspiracy DX+](https://github.com/shirai91/nx2android/blob/main/docs/images/layton-mystery-journey-dx.jpg)

| | |
|---|---|
| Status | **playable** |
| Title ID | `0100FDB00AA80000` |
| Tested with nx2android | `v0.5.0` |
| Tested build and device | v65536 iQOO 9 V2171A (Snapdragon 8 Gen 1, Adreno 730, Android 15) |
| App package | `org.nx2a.t0100fdb00aa80000` |

Read the profile's porting log in the comment header of [`android.tsv`](https://github.com/shirai91/nx2android/blob/main/nxnative/dm/games/0100FDB00AA80000/android.tsv). Back to the [games list](https://github.com/shirai91/nx2android/blob/main/README.md#games).
<!-- end of the game facts -->

## Game version

- update 1.1.0 (v65536), the Japanese release. DLC `0100FDB00AA8100A` was installed with it.

## Frame rate

- 30 fps, the engine's own fixed step; the game has no 60 fps option. The final run ran at 30 fps, with 25 late presents over 8,400 frames.

## Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| iQOO 9 (V2171A), Android 15 | Adreno 730 | not applicable (OpenGL ES 3.2) | update 1.1.0 (v65536) | `v0.4.0` | plays: title, menus, name entry, voice selection, dialogue, field, daily-puzzle list and opening movie |

## Options

- None: the default options work.

## Quirks and known issues

- None known.
