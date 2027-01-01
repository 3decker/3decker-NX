# MGS4, MGS1 sequence (`0100D0B01C4F4003`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100D0B01C4F4003) (e6854355, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the dock scene, started by itself, about 60 fps; not its start from the campaign nor the return to it.
>
> - Only the update 1.4.4 (`v393216`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 0100D0B01C4F4000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - A part of METAL GEAR SOLID 4: the flashback its story starts. Prepare it too if you play the story.

Program 3 of [Metal Gear Solid 4](https://github.com/seedds/nxnative/blob/main/dm/games/0100D0B01C4F4000/README.md), update
1.4.4 (v393216), SDK 18.3.2. This program includes the regional MGS1 disc
images. The standard GLSLC capture boot gets two runtime shaders from
`subsdk0`. Together with the embedded shaders the Mac build prepared 486.

A standalone M4 Pro boot showed the dock, Snake and the radar at frame 600
(59.6 fps). Frame 8 reported unbound fragment uniform slot 0 for
`e0bd3c058f241f7f`. The [host supplies zeros](../../../peanuts-docs/reference/rendering.md#an-unbound-uniform-slot-reads-the-zero-bank).
No visible fault was identified in the dock scene. The transition from the
campaign and the return to it remain untested.
