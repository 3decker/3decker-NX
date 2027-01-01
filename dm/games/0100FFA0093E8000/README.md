# FIFA 19 (`0100FFA0093E8000`)

> **3decker-NX:** our own profile, **not tested on a phone yet** (sin probar). It was prepared from beginning to end on a PC, and the game has never run with it. Everything below comes from the game's own files and code, unless it says otherwise.
>
> - **Only the update 1.0.6 (`v393216`) is accepted.** The base game alone (`v0`) and other updates have other code and were not looked at.
> - Two things FIFA 18 needed are not needed here: `image_raw32`, and a shader caught while the game runs. See "What was supposed, and what the files say".

Update 1.0.6 (v393216), SDK 5.3.0, NVN. EA's FIFA engine for the Switch (the RNA renderer `fifarna`, EAThread, MemoryFramework). Modules `main`, `subsdk0` (NVN's GLSLC) and `sdk`. `main` keeps its symbol names, so an address in a crash report can be read by name.

## Status

Prepared on a PC, not run anywhere:

- The split gives **380 shaders (184 vertex, 184 pixel, 12 compute) from 212 effects, none missing**. Run again with these tables it reads 1 of the 70 RomFS files and gives the same tables byte for byte.
- All 380 translate, and the 451 SPIR-V modules pass `spirv-val`.
- The three modules are rewritten for Android without an unknown instruction or a cut.

## Builds

| Version | Display | `main` | `subsdk0` (GLSLC) | `sdk` |
|---|---|---|---|---|
| `v393216` | `1.0.6` | `8fadc54e0ac4f5385dbff9f18f92f50f` | `53f1f01c7e6e2e638f5d75aaf67dea45` | `59fe3459f516d13bf5cfac63d95b3cc9` |

## Files and shaders

- RomFS: 70 files, nearly all EA BIG4 archives (`data0` … `data7`, `datax`, `patch`, one or more per language, with `.bh` tables beside them).
- The shaders are NXSHADER effects (`.fxo`) in `data/fifarna/shader.big` and `shaderboot.big` inside `datax.big`, encrypted and compressed as in FIFA 18 ([reference](../../../peanuts-docs/reference/shaders.md#nxshader-effects-in-ea-big4-archives-behind-easf-and-chunkzip)). No other archive has a member named for shaders. The key is found in `main` when the split runs and is stored nowhere.
- **Its nearest relatives are FIFA 21, 22 and 23, not FIFA 18.** 372 of the 380 shaders are in FIFA 23's and FIFA 22's maps, and 371 in FIFA 21's old one; none is in FIFA 18's.

## What was supposed, and what the files say

- **`image_raw32` (FIFA 18): not needed.** FIFA 18's texture compressors read the kits and faces as raw 32-bit images, which came out red. Here `compress_bc1.cs`, `compress_bc3.cs` and `compress_bc4.cs` (`79c65037b18b63c8`, `7f716c67ebe8b7a2`, `4516b43d24132cfe`) read them as plain colour textures (`OpImageFetch`, float) and write the blocks to a buffer. They are byte for byte FIFA 23's.
- **A shader made when the game starts (FIFA 21): it is in the files.** That shader is `3d0b2d91c6de51fc`, without which FIFA 21's players and ball are black. Here it is `sh_irradiance_prefilter.cs`, and the split finds it. Its code starts 0x180 bytes later than its header says, which the reader has allowed for since FIFA 18. FIFA 22's author found the same of that key.
- **A shader compiled by the game: none.** `main` imports GLSLC, but nothing calls `nn::gfx::detail::GlslcDll::GetInstance`, the only way to it.

## Memory

- The NPDM declares 8 MB of system resource (virtual address memory) and a 39-bit address space.
- `nninitStartup` (`main+0xa1e0`) stops if the total memory is under `0xc7400000`, then sets a heap of exactly `0xbd400000` (3,028 MB). FIFA 21 and 22 ask for `0xba400000`: their number was not copied. `mem_alias 0x60000000` leaves a heap region of 3 GB, which holds it.
- **A phone with little RAM may close the game:** it asks for those 3,028 MB at its start, whatever is free.
- `mem_used` comes from the size of the Android rewrite (115.9 MB). It is not a measured peak. Heap and `mem_used` leave 137 MiB of the pool.
- **The main thread's stack is not counted in it.** FIFA 22's profile counts 64 MB for it. Here the NPDM gives that thread 4 MB. The SDK's `QueryMemoryInfo` takes the stack it recorded and the heap off the used memory once, without a check, to tell the program's size: with the host's 64 MB stack 56 MB are left, so the number does not go below zero. `main` asks for it in three places (`main+0xa1f8`, `0xa8a4`, `0xe34090`) and only prints what it gets, except the total.
- **`address_space 39` is left out, though the NPDM declares 39 bits.** It would reserve the Switch's 64 GB alias region. `main` imports no function that reserves an address region, and FIFA 23 plays on phones with this layout without the key.

## Command memory

- **Cause:** `RNA::DevicePlatC::initFrameData` gives each frame 2 MB of command memory, and 512 KB for its texture copies (the sizes are set at `main+0x134f5d4`). When either is used up, the callback at `main+0x1259350` prints "FATAL: out of command memory" and **writes to address 6 on purpose**. It never hands out more.
- A host's records are larger than the console's commands, so a game can reach that limit here and not on a console. FIFA 22, with a 512 KB budget and the same callback, closed this way on its author's phone.
- **What this profile does:** `DM_NVN_CMD_OVERFLOW_ALL` is on, so the list goes on in the host's memory and the callback is not called, also when the memory ends just before a list's first command. Sniper Elite 4's switch, `DM_NVN_CMD_OVERFLOW_HOST`, still asks the game there. That this game would reach the limit without it was not seen.

## To check on a phone

1. **Space:** the game file is 16.3 GB and the imported copy should be about as large (an estimate). With the file on the phone, have 20 GB more free; about 18 GB stay in use if the file is deleted afterwards.
2. **Prepare:** it should end with 380 shaders and none missing.
3. **Start:** the language, the agreement and the title screen, with their letters.
4. **Menus:** Kick Off, the team choice and the kit preview. Missing letters here are FIFA 23's fault (`DM_VK_IMG_REG_CPU`), which this profile does not turn on.
5. **One whole match:** players, ball and crowd not black, kits and faces with the right colours, shadows, the replay of a goal, sound and commentary, then out to the menu.
6. **Save:** change a setting, or play one career day, close the game and open it again.
7. **Log:** `is not in the shader library` (a missing shader: its key), `SetHeapSize OOM` or `> app pool` (memory), `using a host-lent segment` (the command memory limit was reached and passed), a crash at `main+0x12593cc` (the limit was reached and not passed), `GPU hang`, and any `[RED]` line.

## Open

- Nothing has been seen running. Online modes are not expected to work.
- FIFA 23's open faults may be here too: the resolution scale that does nothing, and closes on some Mali phones as a match starts or ends.

## Mali phones

The compressors write blocks to a buffer and a copy brings them into the texture, as in FIFA 23. Mali phones have no such formats and decode the copy, so `DM_VK_MALI_BC_COPY_GPU` is on in this game as well (decoded on the GPU, without a wait for each copy). By likeness with FIFA 23, not tested.
