# MARVEL Cosmic Invasion (`010059D020C26000`)

> **3decker-NX, 2026-12-27:** also takes 1.10 (`v589824`), its build from [nxnative](https://github.com/seedds/nxnative) (b69bc8a6, MIT), not run in this app. It needs no shader library. A game prepared from 1.0.1 stays as it is. `guest_vulkan` names both main builds.

Base game v0 with update 1.0.1 (v65536), from Tribute Games and Dotemu. FNA (XNA 4 in C#) compiled with .NET NativeAOT (the project path in `main` names `NativeAOT-NX`), the same runtime as [Absolum](../0100A83022A22000/README.md). Unlike Absolum, FNA3D renders with Vulkan: `main` imports 72 `vk*` functions (with `vkCreateViSurfaceNN`) and 97 GL ones for SDL, and no NVN. `subsdk0` is NVIDIA's Vulkan driver (`vulkan.nss`) and `subsdk1` its OpenGL driver (`opengl.nss`); neither is loaded, and the game's Vulkan goes to the phone's driver through the guest Vulkan path, as for Hades (`guest_vulkan`).

The effects are `Content/Shaders/*.fxb` (13 files, D3D9 bytecode); MojoShader makes SPIR-V of them at run time, so the pack has no shader library.

## Status

Provisional (2026-12-15): the profile is written from the game's files and Absolum's measured memory layout, and has not been run. The memory rows, `game_env` and `stdalloc_cap` are Absolum's and are not measured for this game.

## Builds

| Module | Build ID | Size in memory |
|---|---|---|
| `main` | `477b20d002d199efd645f9bc7e809d5a` | 48.1 MiB (12.8 MiB bss) |
| `sdk` | `190030518b5d64e5d87b84bc54661af9` | 12.3 MiB |
| `subsdk0` (not loaded) | `aa0e655b74bdc31fd69dcd198bee1d9f` | |
| `subsdk1` (not loaded) | `62217b00955deb77934c5ec2b67ab672` | |

The IDs were read from the merged 1.0.1 ExeFS. The NPDM declares 16 MB of system resource.

The RomFS: `Content/` (21 folders and `manifest.json`), `icu/icudt69l.dat`, `nro/` (Epic Online Services for Switch and Switch 2), `.nrr/Bootstrap.nrr`, `title.dat`.

## Open

- A first run: boot, the renderer FNA3D picks (Vulkan expected; GL would need the EGL and GL forwarding), memory and the GC's region range.
- Movies: `Content/Videos` (2 files).

## Recommended driver: Qualcomm 886.6 or newer (3decker-NX, 2026-12-20)

Smoke test on a Samsung Galaxy Z Fold6 (Adreno 750), 3decker-NX 1.5.6 test build, each start left 75 s untouched (`tools/smoke/smoke.py`):

- **Turnip A6xx/A7xx P1 build (Vulkan 1.4.367):** closes right after the game creates its Vulkan device: `CRASH sig=11 addr=0 pc=0` with the return address in `libvulkan.so`, a call into a driver function that is not there.
- **Custom Qualcomm package 886.6** (Vulkan 1.3.295, build `d19dedb9cd`, `driver.version=0x80376006`): runs, 59.9 fps (lowest 59.7).

So game.tsv's `recommend` row asks for Qualcomm's driver at 886.6 or newer (`driver=8@0x80376006`) when the phone's own Qualcomm driver is older; the Game settings card says to install one when it is missing.
