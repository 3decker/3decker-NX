# Kingdom Hearts Re:Chain of Memories (`010090C022978002`)

Program 2 of *Kingdom Hearts HD 1.5+2.5 ReMIX* (`010090C022978000`), base v0 (1.0.0). The member's `main.npdm` identifies `010090C022978002`. Programs 1, 3 and 4 (Kingdom Hearts Final Mix, Kingdom Hearts II Final Mix, Birth by Sleep Final Mix) have profiles of their own; the SDK modules match theirs (`sdk` and `subsdk1` have the same build IDs).

The game draws with Vulkan, not NVN: `main` imports `vkCreateShaderModule` and `vkCreateViSurfaceNN`, and its shaders are SPIR-V modules embedded in `main`. The profile uses the guest Vulkan presentation path (`guest_spirv`), like the other members, and has no shader tables. As a member of a collection whose program 0 has no profile, it gets a card of its own from the collection's `.nup` by having a profile.

## Status

Not yet run on a device (2026-12-15).

## Builds

| Module | Build ID |
|---|---|
| `main` | `8764655788a16eea7b9fd296ea57ebed` |
| `subsdk1` | `99e21f98a397434b534c1459fc38a2b8` |
| `sdk` | `bc204aae7319bab274894f1cc3f5da92` |

The IDs were read from the member's own v0 ExeFS. The SPIR-V bank in `main`'s decompressed memory image (`guest_spirv`): 48 modules from `0x424508`, size `0x317d8`, SHA-256 `b52c690589823afbec647ef9d6fdce886b4af4243c3b0f16ae4ba8f7ea0efd8b`, the same bytes as program 4's bank. The same scan gives program 1 exactly its row.

The member's RomFS holds `Recom.hed`, `Recom.pkg`, the overlay images and `Switch/` (2,321,830,996 bytes in the root files).

`mem_used` is the image charge of `main`, `subsdk1` and `sdk` (image and bss of each, rounded up to 1 MiB: 14 + 7 + 13): 34 MiB; the same rule gives program 1 its 70 MiB. The other memory rows are copied from the other members and were not measured on a device.

## Recommended driver: Qualcomm 886.6 or newer (3decker-NX, 2026-12-20)

Smoke test on a Samsung Galaxy Z Fold6 (Adreno 750), 3decker-NX 1.5.6 test build, each start left 75 s untouched (`tools/smoke/smoke.py`):

- **Turnip A6xx/A7xx P1 build (Vulkan 1.4.367):** closes right after the game creates its Vulkan device: `CRASH sig=11 addr=0 pc=0` with the return address in `libvulkan.so`, a call into a driver function that is not there.
- **Custom Qualcomm package 886.6** (Vulkan 1.3.295, build `d19dedb9cd`, `driver.version=0x80376006`): runs, 60.0 fps.

So game.tsv's `recommend` row asks for Qualcomm's driver at 886.6 or newer (`driver=8@0x80376006`) when the phone's own Qualcomm driver is older; the Game settings card says to install one when it is missing.
