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
