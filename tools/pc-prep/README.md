# Prepare a game on your PC

Preparing a game (rewriting its code and building its shader library, together "the pack") takes the phone from minutes to hours.
A Windows PC does the same work many times faster. `prep.ps1` makes the pack on the PC with **the tools of the 3decker-NX APK you
have installed**, so the app on your phone takes the pack as one it made itself. Then you copy it to the phone.

It works for Switch 1 games (3decker-NX's engine) and Switch 2 games (the Asterwake side). The script picks the right tools for
the game the same way the app does.

A step-by-step guide in Spanish, for the app and this tool: [docs/tutorial](../../docs/tutorial/README.md#7-preparar-juegos-en-la-pc-herramienta-pc-prep).

## What you need

- A Windows 10/11 PC (64-bit), with about 2 GB free for the tools and a few GB for each pack and its work files.
- **Python 3.14** (python.org, Windows installer, 64-bit). The packer also needs three packages: `py -3.14 -m pip install "capstone>=5,<6" lz4 zbic==1.0.1.post1`.
- **.NET 10 SDK** (`winget install Microsoft.DotNet.SDK.10`). The script builds the shader translator from the APK's own
  sources, which takes the SDK, not just the runtime.
- **SPIRV-Tools** (`spirv-val.exe`): install the Vulkan SDK (vulkan.lunarg.com; found in `C:\VulkanSDK` even in a terminal opened
  before it was installed), or put the `bin` folder of a SPIRV-Tools Windows build in `3decker-pc\spirv-tools\` on any drive, or pass `-SpirvVal <path>`.
- The **3decker-NX APK** your phone runs (the same version), or the phone itself with USB debugging and
  [adb](https://developer.android.com/tools/releases/platform-tools) (then use `-FromPhone`).
- The game as a **.nup** file or a **dump folder** (`base/`, `updates/<version>/`). Retail NSP and XCI files are encrypted and
  cannot be read on the PC: make a .nup of the game first, or use a dump folder.

## Steps

1. Open PowerShell in this folder.
2. Make the pack:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\prep.ps1 -Game "E:\Games\Kirby.nup" -Apk "E:\Downloads\3decker-nx-1.3.0.apk"
   ```

   or, with the phone connected, `-FromPhone` instead of `-Apk` (the script only reads the installed APK from it).
   The script prints the game, which side of the app runs it, the time it took and the pack folder
   (default `<game's drive>\3decker-pc\packs\<title ID>`, for example `E:\3decker-pc\packs\<title ID>` for a game on E:). Use `-Root <folder>` to put everything somewhere else.
3. Copy the pack to the phone. Close the game on the phone first, then either:
   - run the same command with `-Push` (or `-PushOnly` for a pack you made before). The script checks that the phone has the same
     app version and copies the pack where the app looks for it:
     - Switch 1 games: `Android/data/dev.threedecker.nx/files/packs/<title ID>`
     - Switch 2 games: `Android/data/dev.threedecker.nx/files/s2/packs/<title ID>`

     The copy is opened to the app (what `adb` writes belongs to the phone's shell user, and many phones shut the app out of it) and checked before it takes the old
     pack's place. If the phone does not allow that, the script says so and the old pack stays: use the other way. Open the app once before the first copy.

     Add `-DryRun` to see the adb commands without copying anything.
   - or copy the pack folder to the phone yourself and use the app's **Import pack**.
4. Open 3decker-NX. The game's card uses the new pack; no Prepare is needed.

The first run of each app version also unpacks that APK's tools and builds its translator (about a minute). Later runs reuse them.

## Good to know

- **Same app version on both sides.** A pack made with the tools of one app version is that version's. After you update the app,
  prepare again (the app may also update the code by itself; the shaders only when their version changed).
- **Take this folder from the same version too.** From 1.7.3 on the APK has its shader lists packed; an older copy of this tool cannot read
  them and stops with an error (`UnicodeDecodeError`). This one reads older APKs as well.
- **Unreal games with Oodle compression** (for example Yoshi and the Mysterious Book) cannot have their shaders split on Windows:
  there is no Oodle decoder for Windows. The script says so. Run it with `-CodeOnly` to make the pack without its shaders (the
  code rewrite, the slow part for such games, works on the PC), copy it to the phone, and let the phone's Prepare build the shaders.
- **Games that make shaders while they run** (for example Rita's Rewind or Fire Emblem: Three Houses) are the same case: only the phone can save
  those shaders. The script says so before it starts; `-CodeOnly` makes the code here.
- **A PC with little memory:** the processes that rewrite a large game's code can take several GB each. There are at most about 6; `-RewriteJ 2` uses fewer
  and takes a little longer (Switch 1 games).
- Nothing is written beside your game: the tools' work files go to `3decker-pc\games\<title ID>-work` on the game's drive, next to a link
  to the game (removing `3decker-pc\games` never removes the game itself). That drive needs a few GB free per game.
- Each run writes a log to `3decker-pc\logs\` on the same drive.

## Never share packs

A pack holds the game's code and its shaders, made from your own copy of the game. Keep your packs for yourself:
never upload, send or share them.

## Files here

| File | What it is |
|---|---|
| `prep.ps1` | the script you run |
| `pc_tools.py` | reads the APK, unpacks and sets up its tools, finds the game's title, checks the finished pack |
| `pack_fast.py` | runs the APK's own `scripts/pack_android.py` unchanged, with the shader translation in parallel |
| `vk_shards.py` | the parallel shader translation (several processes into one result folder; the library is the same as a single process makes) |
| `tool_lock_pc.py.txt` | the one change made to the unpacked tools: the translator built on the PC counts as the APK's when it was built from the same sources (`AW_PC_TREE`) |
| `ryujinx-extra/` | build files the APK's tools leave out, needed to build the translator (from Ryujinx, MIT: see Credits) |
| `devcheck/` | for developers: runs the launcher's own pack checks on a PC pack on the JVM (needs this repository and a JDK) |

## Credits

- **Ryujinx** (MIT License, Copyright (c) Ryujinx Team and Contributors): the shader translator the APK's tools build on the PC is
  based on Ryujinx's shader code, and `ryujinx-extra/` holds Ryujinx build files and shader helper files. The license is in
  `ryujinx-extra/LICENSE.txt` (and `ryujinx-extra/src/Spv.Generator/LICENSE` for Spv.Generator).
- **Asterwake** (GPL-3.0) for the Switch 2 tools, and **Peanuts / nxnative** for the Switch 1 tools: the script runs their own
  `pack_android.py` from the APK unchanged.
- SPIRV-Tools (Khronos, Apache-2.0) validates the shaders; it is not included here.
