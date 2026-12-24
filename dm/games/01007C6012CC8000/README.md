# Minecraft Legends (`01007C6012CC8000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/pull/103) (980a1807, by Filip722; an open pull request, GPL-3.0-only; first posted as peanuts-native #1401), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native with an AYN Thor.
>
> - Only the update 1.18.19068.0 (`v720896`) is accepted: give Prepare the base game and that update. The author's older build, 1.18.11153.0, is left out: the shader list is not its own.
> - Only the campaign without internet was played (31 minutes). Online modes do not work here.
> - Use Turnip: with Qualcomm's own driver the author saw an incomplete title screen in the older build.
> - Memory is tight: the author's run reached 4.26 GiB of the 4.375 GiB alias region. If a long session closes, that is the first thing to look at.
> - The reader of its RenderDragon materials was already here (`dm/gfx/tools/ssr_renderdragon.py`). nxnative's list of pipelines recorded on a Mac is not here: 72 of its 120 programs are not in this shader map, so it was probably recorded on another version of the game.

## Status

The base and 1.18.19068.0 update prepare together on Android. A 31m21s
offline custom-campaign run covered Overworld travel, resource gathering,
spawners and golems, ramp building, Piglin combat and a day/night cycle.
Game-owned presentation ran at about 60 fps (16.673 ms median, 16.681 ms
p99, 433.441 ms slowest, including autosaves). Sampled game PSS settled
near 3.3 GiB after combat and world streaming, peaking at 3,392 MiB.
The last reported virtual alias high-water threshold was +4.26 GiB
of 4.375 GiB, with up to 2.50 GiB mapped during the longer run.

## Tested on

AYN Thor, Snapdragon 8 Gen 2 / Adreno 740, 12 GB, Android 13. Turnip
27.0.0-R2 (Mesa 27.0.0-devel, git-2648b2059f, Vulkan 1.4.367) with an
empty Vulkan pipeline cache. Five audio underruns occurred at startup
and none later. The renderer reported no pipeline failures or device loss.

## Builds

Switch update 1.18.19068.0 (v720896), main build
`1269c1762052808d3f51637fcc614435`. The 1,951 shader
keys cover 970 RenderDragon vertex/fragment pairs and 11 shaders from
main. The 7.595 s full scan and the 3.129 s targeted scan (106 of 453
RomFS files) produced identical tables. All 2,253 Android SPIR-V modules
validated.

## Open

Qualcomm Vulkan 1.3.128 (69e13475cb) rendered an incomplete title screen
on 1.18.11153.0 and did not reach gameplay. The system driver on
1.18.19068.0, online modes and later campaign progression are untested.
