# Minecraft: Story Mode - The Complete Adventure

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1402](https://github.com/igawa6/peanuts-native/pull/1402) (e41f8153, by Filip722; GPL-3.0-or-later), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.

## Status

The earlier Turnip run covered 615.9 seconds in Episode One, including the
treehouse, inventory, two chests and training. SurfaceFlinger measured 16.669 ms
median and 66.683 ms maximum between presents. Peak PSS was 1.08 GiB.

## Tested on

AYN Thor, Snapdragon 8 Gen 2 (Adreno 740), 12 GB, Android 13, Turnip 27.0.0-R2.
A separate short stock Qualcomm check (69e13475cb) resumed the Episode One checkpoint.

## Builds

Base 1.0.0, main `c030115577de4703e8bdcf85eccf440f`. The Telltale reader
in #1647 found 2,695 shaders. On Linux, full and targeted splits took 9.27 s
and 0.99 s. The four tables and generated shader packages matched byte for byte.

SDK 0.12.17 needs the legacy thread-stack relocation. The game checks for
NVN major 52, and no other, with minor 32 or later. It stops in its graphics
initialization otherwise (`Break` at `sdk+0xa7b00`, from `main+0x35ac5c`).

- App 2.1.3 and earlier answered 55.15 (the zero major was taken for an
  unknown SDK): reports #6184 and #7316 stop there.
- App 2.1.4 to 2.1.6 answered 53.313, as for SDK 1 to 10: #7952 stops at the
  same place.
- Since 2.1.7 the profile's `nvn_own_minor` gives it 52.32. That should let it
  start: two players ran it with that answer on Peanuts Native (its author on
  an AYN Thor, and another on an Adreno 750 for 4 minutes 36 seconds:
  [#2883](https://github.com/igawa6/peanuts-native/pull/2883),
  [#1402](https://github.com/igawa6/peanuts-native/pull/1402)). Not run on a
  phone in this app. The log should say `device API 52.32 (SDK 0)`. Nothing
  has to be prepared again.

## Open

The stock spot check showed softer character textures. The Turnip replay
still logged `nvnDeviceWaitForError` lookups and an unbound color clear.
The earlier long run logged some audio underruns. Their audibility, later
episodes, online play and a long run on the merged runtime remain unchecked.

## Android smoke route

The `episode-one-treehouse` seed is a copy of the Episode One autosave. The route advances from the title into the treehouse conversation. With the shared SDK correction and legacy stack support, Thor on Turnip 27.0.0-R2 reached dialogue and NVN frame 6,600 in 116 seconds. The log shows that the legacy allocator relocation ran before the worker threads started.
