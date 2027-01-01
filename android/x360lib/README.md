# Xbox 360 inside 3decker-NX (an experiment)

Xbox 360 games on Xenia Edge's libretro core, built from source, on the Game Boy's screen (`GbaActivity`) in its process `:retro`, over LibretroDroid's Vulkan
([android/n64lib](../n64lib/README.md)). The AAR is `x360-xenia.aar`: `libxenia_edge_libretro_android.so`, the notices of what is inside it and the bridge to the on-screen buttons
(`X360Bridge`: the PlayStation's layout with the Xbox's own names, heard by [android/ps1lib](../ps1lib/README.md)'s bridge).

An APK has the console when its row in [new_consoles.tsv](../app/new_consoles.tsv) says `yes` (`-PnxX360=true` or `false` goes over it for one build) and the AAR is here, beside android/gbalib's, android/ps1lib's and android/n64lib's
(`BuildConfig.NX_X360`). Each console of that list is turned on or off alone, and taking one out leaves its folder and its saves in the app's storage. Without that the AAR is not packed even when it is here. In an APK that has it, only the phones below are shown it.

Status: the library builds and links; it shows only libretro's entry points and asks Android 10 for nothing it lacks. **No game was run with it, on a phone or a PC.**

arm64 only, Android 10 and up, Vulkan 1.1 or later.

## The phones

`X360Phone` decides, and `X360.present()` asks it. All three are needed:

| What | How it is read | Why |
|---|---|---|
| Adreno 740 or a later one of the 7xx and 8xx (Snapdragon 8 Gen 2, 8 Gen 3, 8 Elite, 8 Elite Gen 5, and the handhelds' QCS8550 and G3x Gen 2) | the driver's `gpu_model`; where an app cannot read it, the chip's name | [Xendroid+](https://github.com/phforner0/Xendroid-Plus), the Android app on the same emulator, recommends a Snapdragon 8 Gen 2 or better with Turnip, and says a Mali was not tried |
| 8 GB of memory (Android counts about 7) | `/proc/meminfo` | the console's 512 MB and its picture memory are kept beside the game's pictures and the code made from it |
| Android 10 | the system | the library is built for it |

They are others' words and our caution, **not measurements of ours**. A phone test may widen or narrow them.

## Pins

| Project | Commit or file | License |
|---|---|---|
| [WizzardSK/xenia-libretro](https://github.com/WizzardSK/xenia-libretro), Xenia Edge 20261208.0 | `5c464e0430cbfb915adc8f8c8a2a6e8361fb9d31` | the emulator BSD-3-Clause; the core's own files GPL-2.0-or-later |
| [Slang](https://github.com/shader-slang/slang) 2026.8, its project's Windows release: makes shaders on this computer, nothing of it goes in the app | SHA-256 `7a3ffcbd267dbddb4818f68ade13da37e2d394dd305c7276fef964933388f184` | Apache-2.0 with LLVM exception |
| [Swordfish90/RadialGamePad](https://github.com/Swordfish90/RadialGamePad), only to compile the bridge against | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

The libraries inside are the core's git submodules, whose commits its own commit fixes, and the sources in its `third_party/`. Each is listed with its notice in
`project/x360/src/main/assets/licenses/x360-libraries.txt`, which the AAR carries. All of it can go in a GPL-3.0 app.

Not fetched: the [patch list](https://github.com/xenia-canary/game-patches) and the games' data its build can embed, which give no licence.

## Making the AAR

```
powershell -File android/x360lib/build_x360.ps1 -Src <a folder outside the repository, with a short path> -Jobs 3
```

It fetches the commit and the submodules it needs, applies `patches/x360-3decker.patch`, builds Xenia's own shader tool for this computer (`host/CMakeLists.txt`), the arm64-v8a core with its own
CMake files and NDK 29.0.14206865 (16 KB pages, the C++ library inside, only libretro's entry points visible), and packs the AAR, which is kept out of git. `-FetchOnly`, `-HostOnly` and `-CoreOnly` stop earlier; `-AarOnly`
packs the core built before.

The patch, marked `3DECKER-NX` in the source:

- **The console's memory.** The core never did what Xenia's own Android app does first, so it would ask `/dev/ashmem` for the console's memory, which Android refuses to an app made for version 10
  or later. It now uses `ASharedMemory`.
- **Files.** LibretroDroid answers yes to version 3 of the file interface and hands over version 2, whose table is shorter: the core read past its end.
- **The internet.** Xenia carries the console's online sessions between players through public servers and asks the router to open ports. Both are off: a game stays on the local network.
- **A game that does not start.** The reason goes to `saves/boot-error.txt`, which the app looks for.
- The library's name starts with `lib`, and only libretro's entry points are visible.

## What to know

- **Nothing of the console is needed**: no BIOS, firmware or keys. Xenia has its own replacement of the system, and its letters come from two free fonts.
- **Games**, of the player's own: `.iso`, `.zar`, and `.xex` with its folder. Packages without an extension (GOD, arcade games) are not listed.
- **No save states**: the core has none, so the menu of its games does not list them. Saves, title updates and add-ons are in `x360/system/Xenia-Edge/content`.
- **Vulkan:** an installed Turnip is used when there is one, else the phone's driver. Of the GPU the core insists only on `independentBlend` and a queue for graphics and compute.

## Before it can be shown

- A run on a phone: the console's memory (4.5 GB of addresses, most never filled) and the translated code, which needs memory both writable and runnable; picture, sound, buttons, saving,
  leaving and coming back, and what it takes of memory and heat.
- `yes` in `android/app/new_consoles.tsv`, and in `ConsoleIntro.onPhone` what the phone showed, in every language.

The player is told that it is an experiment before the first game (`GbaActivity.tellX360`), and on a phone that cannot run it Consoles to show says so (`X360.notHere`).

## In the app

`X360` (its row in `Small`'s table, which every list of the app asks), `X360Phone`, `GbaActivity`. `X360Pads`. Tests: `dm/tools/tests/test_android_x360.py`.
