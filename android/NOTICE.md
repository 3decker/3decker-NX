# 3decker-NX: license notices for the Android build

3decker-NX (the Android launcher in `android/app` and the host it builds, `libnxhost.so`) comes from Peanuts Native, a fork of Banana Native, which is based on [nxnative](https://github.com/seedds/nxnative) by seedds,
which is MIT-licensed ([LICENSE](../LICENSE)).

**Which APK a section is about.** <!-- 3DECKER-NX --> A section covers the three APKs (standard, Legacy and Mali) unless it names one: the parts about the Mali engine are only in the Mali APK, the Turnip 27.0.0-R2 driver only in Legacy, the Switch 2 engine and its three drivers only in the standard APK, and the PC prepare tool in none.

**The Android build that includes LSFG is GPL-3.0-or-later.** By default the host links Lossless Scaling frame generation, a C port of
[Eden](https://git.eden-emu.dev/eden-emu/eden)'s implementation (itself based on [lsfg-vk](https://github.com/PancakeTAS/lsfg-vk)), in
[`dm/gfx/vk_android/lsfg`](../dm/gfx/vk_android/lsfg/LICENSE.md), licensed GPL-3.0-or-later. An APK or `libnxhost.so` built with it is therefore distributed as a
whole under the GNU General Public License, version 3 or later ([COPYING](../dm/gfx/vk_android/lsfg/COPYING)); whoever passes such an APK on must offer its
complete source (this repository at the commit in the build tag). The MIT files keep their MIT license on their own; the rest of nxnative (the Mac and iPhone
builds) stays MIT. `./gradlew apk -PnxLsfg=false` builds an APK without LSFG; it is still GPL-3.0-or-later as a whole when it carries the on-device packer, whose translator is GPL too (below).

**ZeroFG, the built-in frame generation.** <!-- 3DECKER-NX --> The standard APK (with LSFG, above) also links [ZeroFG](https://github.com/ZeroFGLabs/ZeroFG) 1.3
(commit c9c8f14) by hy300leosquizz and the ZeroFG contributors, vendored unchanged in [`dm/peanuts/third_party/zerofg`](../dm/peanuts/third_party/zerofg)
(engine, shader sources and the shipped SPIR-V; its `docs/`, `legacy/` and `host/` folders are left out). ZeroFG is `Apache-2.0 OR GPL-2.0-or-later`; 3decker-NX
uses it under GPL-2.0-or-later ([LICENSE-GPL-2.0](../dm/peanuts/third_party/zerofg/LICENSE-GPL-2.0); the Apache text is kept beside it as ZeroFG asks). The adapter
`dm/gfx/vk_android/vka_zerofg.cpp` comes from the Mali engine (MaliPeanutGPT, MIT, below), adjusted to ZeroFG 1.3's interface. The Mali APK does not build it (Legacy has it since 1.5.8, experimental). The engine choice, the bounded waits around
its submissions and the engine's name in the overlay follow Peanuts Native's frame generation backend work (upstream #3581, #3584, #3591; ZeroFG integration by
vfvx001), GPL-3.0-or-later.

**The shader translator is GPL-3.0-or-later as a whole.** It translates Switch 2 task and mesh programs with
[`InstEmitAmpereMesh.cs`](../dm/third_party/ryujinx/src/Ryujinx.Graphics.Shader/Instructions/InstEmitAmpereMesh.cs), ported from
[switch2mac](https://github.com/azmasm/switch2mac)'s `nx2_lower` (from [Eglantine](https://github.com/djihads80/eglantine)), GPL-3.0-or-later
([COPYING.GPL-3.0](../dm/third_party/ryujinx/COPYING.GPL-3.0)). The on-phone translator `libdmsh_xlate.so` and the Mac `dmsh_xlate_bin` are built with it, so
they are combined works under the GPL (see [dm/third_party/ryujinx/README.md](../dm/third_party/ryujinx/README.md)); the shader libraries they produce are the
games' own shaders translated, not part of this code. The other translator files keep their MIT license. Every APK that carries the on-device packer (`libdmsh_xlate.so`) is
therefore a GPL-3.0-or-later work whatever `nxLsfg` says, and the Mac and iPhone builds stay MIT only as apps: the committed translator `dm/gfx/tools/dmsh_xlate_bin` they run to
build shader libraries is the same GPL combined work.

**Mesh draws through compute are GPL-3.0-or-later.** On a device without `VK_EXT_mesh_shader` the host draws NVN2 task and mesh programs through compute with
[`dm/gfx/vk_android/vka_memu.c`](../dm/gfx/vk_android/vka_memu.c), `vka_memu_spv.c`, `vka_memu_draw.inc`, `vka_memu_abi.h` and the passes in `memu/`, after
[Hokkaido](https://github.com/pavelgajdo/Hokkaido)'s compute mesh emulation (GPL-3.0-or-later; its #569 and #642), so every `libnxhost.so` is a GPL-3.0-or-later work as a whole.

**The split's Oodle decoder is GPL-3.0-or-later.** <!-- PEANUTS --> `lib/arm64-v8a/libunoodle.so` is [ooz](https://github.com/powzix/ooz) by Powzix (its
`kraken.cpp`, GPL-3.0-or-later by the notice in that file; upstream has no licence file) with Peanuts Native's worker around it, built from
[`dm/third_party/ooz`](../dm/third_party/ooz/README.md) ([COPYING](../dm/third_party/ooz/COPYING)). The packer loads it only in a worker process of the shader split,
which talks to it over a pipe (`dm/gfx/tools/ooz_split.py`); its source is that folder at the APK's commit.

**3decker-NX Mali's Switch 1 engine.** <!-- 3DECKER-NX --> The Mali APK (`-PnxFlavor=mali`, `3decker-nx-mali-<version>.apk`) builds its Switch 1 replay from
[`dm/gfx/vk_android_mali`](../dm/gfx/vk_android_mali), vendored from [Cherry Native](https://github.com/skoghostz/cherry-native) by skoghostz (GPL-3.0; its
`s1/dm/gfx/vk_android_mali`, with the host-side `NX_VK_MALI` paths in `dm/host`, `dm/gfx/nvn` and `dm/peanuts`), which takes the engine from **MaliPeanutGPT** by its
developers (MIT, the MIT permission notice in [LICENSE](../LICENSE)). Inside it: the BCn decode shaders in `bcn_spv/` are Granite's by Hans-Kristian Arntzen (MIT);
the ASTC software decoder `astc_ref_dec.c` and the pass-duplicate rule in `vka_draw.c` come from BOTWRecompAndroid (MIT); `gsr2/` is Qualcomm's Snapdragon Game Super
Resolution 2 (BSD-3-Clause, [gsr2/LICENSE](../dm/gfx/vk_android_mali/gsr2/LICENSE)); the software BCn decoder `vka_bc_dec.cpp` calls `bc_decoder` (Skyline and
SwiftShader, MPL-2.0, [dm/peanuts/third_party/bc_decoder/LICENSE](../dm/peanuts/third_party/bc_decoder/LICENSE)). The folder's `lsfg/` copy is not built (the Mali APK
has no frame generation). The standard and Legacy APKs compile none of this folder. Thanks to them.

**Valhall Native's Mali findings.** <!-- 3DECKER-NX --> Three workarounds in 3decker-NX's engines are reimplemented from the findings of
[Valhall Native](https://github.com/NeeKinG-bot/valhall-native) by NeeKinG (GPL-3.0, itself derived from Peanuts Native): keeping render-target image views on Arm's
Mali driver (Arm erratum 3786926, `DM_VK_MALI_KEEP_RTVIEW`) and making 10-bit packed and mixed-layout targets without AFBC there (`DM_VK_MALI_NO_AFBC`), both in
`dm/gfx/vk_android_mali/vka_tex.c` (with `vka_draw.c`, `vka_exec.c`, `vka_dev.c`, `vka.h`), and the thermal guard of background shader compiles (`DM_VK_THERMAL_BG`)
in `vka_pso.c` and `vka_perf.c` of both `dm/gfx/vk_android_mali` and `dm/gfx/vk_android`. These files were modified by 3decker-NX on 2026-12-22 (marked `3DECKER-NX`).
Thanks to them.

Local wireless play between devices <!-- PEANUTS --> runs on pokopia-native's co-op module (`dm/peanuts/coop`, its `windows/src/coop` at
commit 035bd9c, MIT: "Copyright (c) 2026 the pokopia-native contributors" with the MIT permission notice in
[`LICENSE`](../dm/peanuts/coop/LICENSE)), as [Recompia](https://github.com/Dittobyte/Recompia) carries it at 75dae2f2. Recompia's relay UDP
extension in it (marked "relay UDP extension") comes from a GPL-3.0 repository, which the GPL-3.0-or-later APK already covers. What was left out and the
local changes are in the module's [README](../dm/peanuts/coop/README.md). Thanks to them.

File-backed memory pools (the launcher's per-game **RAM saver (uses storage)**, `DM_MEM_FILEBACK`) come from [Anka Native](https://github.com/EddizEge/AnkaNative)
v0.2.2 by EddizEge (MIT, "Copyright (c) 2026 EddizEge" with the MIT permission notice in [LICENSE](../LICENSE)): `dm/gfx/vk_android/vka_fileback.h` and its test
`dm/host/tests/t_android_fileback.c` as they were there, the "File-backed pools" part of `dm/gfx/vk_android/vka_mem.c` with its hook in `dm/gfx/nvn/hle_nvn.c`, and the
"Shader-code pools" part of `dm/gfx/nvn/hle_nvn.c` (`DM_VK_PLACE_SHADER_POOLS`, `DM_VK_SHPOOL_LOG`, `nvn_shader_code_readable`) with its hooks in the same file, fitted to
this host (here the default for every game on Android). Thanks to them.

Some fixes follow other projects' findings without copying their code: [kartnative](https://github.com/pahorema/kartnative) by pahorema (MIT) for
GPU-written sparse textures (`dm/gfx/vk_android/vka_tex.c`) and the per-primitive header of mesh programs (`dm/gfx/tools/shader_split.py`), and
[switch2mac](https://github.com/azmasm/switch2mac) by azmasm (MIT outside `nx2_lower`) for the SPIR-V mesh entry points marked in the translator.. The translator's handling of
atomics in `AstOptimizer.cs`, of else-ifs for SPIR-V and of TMML's negative LOD, and the Android gather bias, follow
[nx2android](https://github.com/shirai91/nx2android) by Tung Pham (MIT, as nxnative: "Copyright (c) 2026 seedds" and the MIT permission notice in
[LICENSE](../LICENSE)), with the TMML finding from yuzu #10234 (no yuzu code); the changes are listed in
[dm/third_party/ryujinx/README.md](../dm/third_party/ryujinx/README.md). Thanks to them. The NSZ / XCZ reader in `dm/peanuts/import/nx_ncz.c` follows the file layout documented by [nsz](https://github.com/nicoboss/nsz) by nicoboss (MIT); no code of it is used. <!-- PEANUTS -->

The six default Miis (`mii_defs` in `dm/host/hle_mii.c`, `MiiStore.DEFAULTS` in the launcher's Mii editor) are the console's default Mii parameters as [Ryujinx](https://github.com/Ryubing/Ryujinx) (MIT, Copyright (c) Ryujinx Team and Contributors) and [Eden](https://git.eden-emu.dev/eden-emu/eden) (`src/core/hle/service/mii/types/raw_data.cpp`, GPL-3.0-or-later) hold them, converted to CharInfo values; the MIT permission notice is in [dm/third_party/ryujinx/LICENSE.txt](../dm/third_party/ryujinx/LICENSE.txt). Thanks to them. <!-- PEANUTS -->

The amiibo list (`android/app/src/peanuts/res/raw/amiibo_db.tsv`: every amiibo's name, series and type, and what each does in which Switch game) is taken from the database of [AmiiboAPI](https://github.com/N3evin/AmiiboAPI) by Nevin Vu (MIT: "Copyright (c) 2017 Nevin Vu") by `peanuts/scripts/amiibo-db.py`, at the commit its first line names; the app loads an amiibo's picture from AmiiboAPI's images when a page shows it, once the player has turned the pictures on (Settings › Users › amiibo pictures, off by default). The MIT permission notice is in [LICENSE](../LICENSE). No amiibo data, keys or dumps are part of the app. Thanks to them. <!-- PEANUTS -->

The launcher keeps check data beside each cheat file the player adds, in the Mistel Native Cheat Format (`.mncf`), with the Java library of
[Mistel](https://github.com/davdxpx/mistel)'s `format/` folder by davdxpx and the Mistel contributors (MIT: "Copyright (c) 2026 davdxpx and the Mistel contributors"),
shipped unchanged in [dm/third_party/mistel/](../dm/third_party/mistel/README.md) with its permission notice there (`LICENSE`) and the commit it came from (`MISTEL.sha256`).
Only that folder of Mistel is MIT; nothing of its GPL parts is in this repository. <!-- PEANUTS -->

The launcher draws the Miis (`android/app/src/main/java/dev/peanuts/mii/`) with the colour tables and the face's layout of [vee](https://github.com/j0lol/vee) by Jo Null (MIT or Apache-2.0, used here under MIT: "Copyright (c) Jo Null"), which took them from the decompilation of the Wii U's face library (FFL), and `MiiPixels.java` ports the BC4, BC5 and BC7 decoders of [bcdec](https://github.com/iOrange/bcdec) by Sergii Kudlai (MIT: "Copyright (c) 2022 Sergii Kudlai"); the MIT permission notice is in [LICENSE](../LICENSE). The Mii parts themselves are read from the player's own firmware at run time and are no part of this code. Thanks to them. <!-- PEANUTS -->

Animal Crossing: New Horizons' 60 fps choice (Game settings, Frame rate cap) uses ["ACNH 60 FPS + SpeedFix"](https://github.com/tmouh/acnh-60fps) v1.4.5 by tmouh, under the Creative Commons Attribution-NonCommercial 4.0 International licence ([CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)): its main code patch for 3.0.3, converted to the rewriter's cut rows, and its four changed game files, converted to rows of changed bytes that the app applies to the player's own files (no game file is shipped). The mod's content is unchanged; `dm/games/01006F8002326000/speedfix60/NOTICE.md` says what was converted and how. The NonCommercial term applies to that data. Thanks to tmouh. <!-- PEANUTS -->

ASTRAL CHAIN's frame step on 1.0.1 (Game settings, Frame rate cap) uses the timer and camera helpers of [AstralChain-Dynamic-FPS](https://github.com/yogesh1239/AstralChain-Dynamic-FPS) v1.1.1 by yogesh1239 (MIT): their instruction words, which the rewriter moves into its patch area. `dm/games/01007300020FA000/frame_step_helpers.tsv` holds them with the MIT licence and its copyright notice. Thanks to them. <!-- PEANUTS -->

The Legend of Zelda: Ocarina of Time's cheat file (`dm/games/0400486024DEC000/cheats/E0F3CCFAF50065AE.txt`) takes its list of game-data keys (which records hold the
rupees, the ammunition and the tokens) from [NX2navi-Trainer](https://github.com/Miragui/NX2navi-Trainer) by Miragui (MIT); no code of it is used: the pointer chain,
the record layout and the key function were found again in the game's code (the game note's "Cheats"). Thanks to them.

The launcher's gate on adb control commands (`AdbControl.java`, Settings › ADB control in `MainActivity.java` and `Prefs.java`) is ported from
[Anka Native](https://github.com/EddizEge/AnkaNative) 0.2.2 by EddizEge (MIT: "Copyright (c) 2026 seedds", "Copyright (c) 2026 EddizEge" and the MIT permission notice
in [LICENSE](../LICENSE)). Thanks to them.

The texture pool's read reports (`DM_VK_POOL_FB`: `vka_spv_pool_fb` in `dm/gfx/vk_android/vka_spvpatch.c`, "Texture pool reads" in `vka_tex.c`) follow the design of
[Anka Native](https://github.com/EddizEge/AnkaNative) 0.2.2's texture-use feedback by EddizEge (MIT: "Copyright (c) 2026 seedds", "Copyright (c) 2026 EddizEge" and the MIT
permission notice in [LICENSE](../LICENSE)): a bit per texture ID set before each read of the pool, the bitmap copied out and cleared at each submission's end. Written
anew for this host, which rewrites the modules at pipeline time instead of in the shader library. Thanks to them.

The on-device packer's Python home (`assets/pack/python.zip`) carries, besides the [CPython](https://www.python.org/) Android build (PSF License),
[Capstone](https://www.capstone-engine.org/) 5.0.7 (BSD-3-Clause) and [python-lz4](https://github.com/python-lz4/python-lz4) 4.4.5 (BSD-3-Clause, with LZ4's BSD-2-Clause
sources). Since 0.2.2 the APK also carries `lib/arm64-v8a/libzbicdec.so`, which decodes the ZBIC segments of system 22.0.0+ modules for the packer's
`dm/tools/nso.py`: [Zstandard](https://github.com/facebook/zstd) 1.5.7's decoder by Meta (BSD; zstd is BSD or GPL-2.0, the BSD terms are taken), unmodified, with
an independent reader of ZBIC's entropy tables and the ZBIC frame magic (MIT, Banana Native), written from a description of the format with no code from any other
ZBIC implementation ([dm/third_party/zstd-zbic](../dm/third_party/zstd-zbic/README.md), zstd's licence in its `LICENSE`). Thanks to
[Atmosphère](https://github.com/Atmosphere-NX/Atmosphere) and Yannik Marchand's [zbic](https://github.com/kinnay/zbic) for discovering and documenting the format.
On a PC or Mac the packer may instead use the zbic package from PyPI (GPL-2.0), which the user installs (`android/environment.yml` lists it); it is not in the APK.
It also carries `lib/arm64-v8a/liblzham.so`, the decompressor of [LZHAM](https://github.com/richgel999/lzham_codec) by Rich Geldreich (public domain, [dm/third_party/lzham](../dm/third_party/lzham/README.md)),
which the shader split of LEGO Harry Potter Collection uses.

The Upscaler choice **SGSR 1** (`DM_VK_NDSR=4`, and `DM_VK_PRESENT_SGSR=1` for the picture scaled to the screen <!-- PEANUTS -->) runs Qualcomm's [Snapdragon Game Super Resolution 1](https://github.com/SnapdragonStudios/snapdragon-gsr),
ported to a compute shader in [`dm/gfx/vk_android/sgsr/ndsr_sgsr.comp`](../dm/gfx/vk_android/sgsr/ndsr_sgsr.comp) and to the present's fragment shader in
[`dm/gfx/vk_android/sgsr/sgsr_present.frag`](../dm/gfx/vk_android/sgsr/sgsr_present.frag) <!-- PEANUTS -->, and built into the host as SPIR-V
(`dm/gfx/vk_android/vka_ndsr_sgsr.h`, `dm/gfx/vk_android/vka_present_sgsr.h` <!-- PEANUTS -->), under the BSD 3-Clause License:

> Copyright (c) 2023, Qualcomm Innovation Center, Inc. All rights reserved.
>
> Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:
>
> 1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
> 2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation
>    and/or other materials provided with the distribution.
> 3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software
>    without specific prior written permission.
>
> THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
> IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
> LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE
> GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT
> LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

The shader file itself carries Qualcomm's 2025 header of the file it was ported from (`sgsr1_shader_mobile_edge_direction.frag`, SPDX-License-Identifier: BSD-3-Clause). Thanks to them.

The Vulkan replay's stand-in for NVN2's DLSS (`dm/gfx/vk_android/vka_dlss.c`) runs Qualcomm's [Snapdragon Game Super Resolution 2](https://github.com/SnapdragonStudios/snapdragon-gsr)
(GSR2) 3-pass shaders, adapted to compute passes in [`dm/gfx/vk_android/gsr2`](../dm/gfx/vk_android/gsr2/LICENSE) and compiled into the host (`gsr2/vka_gsr2_spv.h`):
Copyright (c) 2023-2024, Qualcomm Innovation Center, Inc. All rights reserved, under the BSD-3-Clause license, whose full text, conditions and disclaimer are in
[`dm/gfx/vk_android/gsr2/LICENSE`](../dm/gfx/vk_android/gsr2/LICENSE) and apply to the shaders in source and binary form. Its FSR 1 mode uses AMD's FidelityFX FSR 1
headers (MIT, [dm/third_party/fidelityfx-fsr1](../dm/third_party/fidelityfx-fsr1/LICENSE.txt)), as the present's FSR 1 does. Its FSR 3.1 mode (`vka_fsr3.c`) runs AMD FidelityFX
Super Resolution 3.1's upscaler passes from the FidelityFX SDK 1.1.4, compiled to SPIR-V (`dm/gfx/vk_android/fsr3/*.h`): Copyright (c) Advanced Micro Devices, Inc., under the MIT
license in [dm/third_party/fidelityfx-fsr3](../dm/third_party/fidelityfx-fsr3/LICENSE.txt).

**Picture touch-ups.** The sharpening of the present's touch-up pass (`dm/gfx/vk_android/finish/finish.frag`, `vka_present_finish.h`) is the 5-tap filter of
[AMD FidelityFX CAS](https://github.com/GPUOpen-Effects/FidelityFX-CAS), rewritten: Copyright (c) 2017-2019 Advanced Micro Devices, Inc. All rights reserved. Permission is hereby
granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished
to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE
SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE. Its colour blindness help uses the published matrices of G. M. Machado, M. M. Oliveira and
L. A. F. Fernandes, "A Physiologically-based Model for Simulation of Color Vision Deficiency", IEEE TVCG 15(6), 2009.

`Lossless.dll` belongs to Lossless Scaling (proprietary, sold separately). It is never in this repository or in an APK: the user supplies their own copy, which the
launcher finds on the phone or lets the user pick, and copies into the app's private files.

Custom GPU driver binaries are never in this repository. Two kinds of APK carry some, all of them builds of Mesa's Turnip: one with the Switch 2 module (the standard APK) has that module's three zips
(`assets/s2/thor/`: [s2/android/NOTICE.md](../s2/android/NOTICE.md)), and 3decker-NX Legacy has Turnip 27.0.0-R2 (`assets/gpu_drivers/`, described below). Every other driver is a download: the
launcher's **Download…** (`DriverFetch.java`) fetches a driver zip only when the user taps it, from the public GitHub release pages of [MrPurple666/purple-turnip](https://github.com/MrPurple666/purple-turnip),
[K11MCH1/AdrenoToolsDrivers](https://github.com/K11MCH1/AdrenoToolsDrivers), [whitebelyash/freedreno_turnip-CI](https://github.com/whitebelyash/freedreno_turnip-CI),
[Weab-chan/freedreno_turnip-CI](https://github.com/Weab-chan/freedreno_turnip-CI), [crueter/GameHub-8Elite-Drivers](https://github.com/crueter/GameHub-8Elite-Drivers),
[StevenMXZ/Adreno-Tools-Drivers](https://github.com/StevenMXZ/Adreno-Tools-Drivers), [Alliance-Sky/turnip-peanuts-native](https://github.com/Alliance-Sky/turnip-peanuts-native),
[seph1709/turnip-a6xx-ubwc](https://github.com/seph1709/turnip-a6xx-ubwc), [Balemuni/Balemunis-Aurora](https://github.com/Balemuni/Balemunis-Aurora),
[JimVulkan/mali-panvk](https://github.com/JimVulkan/mali-panvk), [JimVulkan/radv-xclipse](https://github.com/JimVulkan/radv-xclipse),
[faux123/panvk-faux123-driver-rp4pro](https://github.com/faux123/panvk-faux123-driver-rp4pro) and, in the Mali APK, also
[zenithblue-oss/panvk-kbase-android](https://github.com/zenithblue-oss/panvk-kbase-android), [GunaCharanTeja/panvk-kbase-android](https://github.com/GunaCharanTeja/panvk-kbase-android),
[FristOneRR/FristOneRR-Panvk-Driver](https://github.com/FristOneRR/FristOneRR-Panvk-Driver) and [faux123/panvk-faux123-driver-rg556](https://github.com/faux123/panvk-faux123-driver-rg556);
thanks to their authors. On Adreno phones the list starts with this project's own driver, a modified build of Mesa's Turnip in this repository's `turnip-YYYY.MM.DD` pre-releases
(`OwnDriver.java`): GPL-3.0 as a whole, with its complete source in the same release. Each download keeps its own licence: Mesa's drivers (Turnip, PanVK, RADV) are mostly MIT-licensed, and a build can carry patches under
another licence (its repository says which); Qualcomm's Adreno driver binaries are proprietary.

**The optional Mario Kart World camera and 2D layer aspect (`dm/host/android/mkw_wide.c`, with the five gates in `dm/games/0400C3F00006E000/patches.py`) is GPL-3.0-or-later.**
The sites (the camera aspect stores, DrawInfo's projection getter calls and the rows read of 1.8.0) and the idea of widening a view's aspect where it is stored and keeping the 2D layer in the middle 16:9 come from adriadam10's [mkw-recomp](https://github.com/adriadam10/mkw-recomp) (MIT; `recomp/patches-mkw-180.txt`, `runtime/core/boot/patches.c`). The Android file re-expresses them as host callbacks on rewriter gates (the original instruction of a site is a branch in two cases, so the gates sit on the instruction before it), keeps the game's frame 16:9 and adds the vertical field-of-view correction for pictures narrower than 16:9. It lives under `dm/host/android/` so the Mac and iPhone builds do not include it.

**The optional Ocarina of Time camera and 2D layer aspect (`dm/host/android/oot_wide.c`, with the eight gates in `dm/games/0400486024DEC000/patches.py`) is GPL-3.0-or-later.**
The camera, HUD, movie and save picture sites (the UI, movie and matrix sites are Ivan0xFF's, the save picture and the narrow-screen HUD Hookshot's own) and the idea of replacing the 16:9 ratio where the projection is read come from Jbuck7's GameBanana mod 737495 (Ocarina of Time 1.1.1 ultrawide), carried to the
NX2navi patch list `patches-v111.txt` by Ivan0xFF (MIT) and to [`nx2/oot_wide.py`](https://github.com/NotRexed/Hookshot) of Hookshot by NotRexed (GPL-3.0). The Android file re-expresses
them as host callbacks on rewriter gates and adds the vertical field-of-view correction for pictures narrower than 16:9. It lives under `dm/host/android/` so the Mac and iPhone builds do not include it.

**The optional Donkey Kong Bananza camera and 2D layer aspect (`dm/host/android/dkb_wide.c`, with its gates in `dm/games/040074A01BF12000/patches.py`) is GPL-3.0-or-later.**
The idea of changing the scene camera's aspect and of scaling the UI projection where it is copied into the draw info (two of their four sites, `main+0x45f9dc` and `main+0x803c94`, are the layout projection setups gated here) come from the `dkbwide` patch set of Lucas-blip-png's
[dkb-pc-recomp](https://github.com/Lucas-blip-png/dkb-pc-recomp) (`recomp/patches-dkb458752.txt`, GPL-3.0). The Android file re-expresses them as host callbacks on rewriter gates, reads the camera's
values where the game uses them, squeezes the UI into the middle of the unchanged 16:9 frame instead of widening it, and adds the vertical field-of-view correction for pictures narrower than 16:9.
It lives under `dm/host/android/` so the Mac and iPhone builds do not include it. The shared parts of both games' callbacks are in `dm/host/android/wide_shape.h`.

**The optional Pokopia world-camera correction is GPL-3.0-or-later.**
[`dm/host/android/pkp_aspect.c`](../dm/host/android/pkp_aspect.c) adapts the camera/FOV handling in
[`runtime/games/pkp/render/pkp_aspect.cpp`](https://github.com/Dittobyte/Recompia/blob/75dae2f2ccdada74e6b8ba12ea7de30560a84221/runtime/games/pkp/render/pkp_aspect.cpp)
from Recompia revision `75dae2f2ccdada74e6b8ba12ea7de30560a84221`, whose file carries `SPDX-License-Identifier: GPL-3.0-or-later`.
The Android adaptation keeps the game's original aspect field and corrects its completed projection. The GPL implementation lives under
`dm/host/android/` so the Mac and iPhone host builds do not include it; the MIT files retain their own license.

3decker-NX Legacy carries a Turnip build (Turnip 27.0.0-R2, `assets/gpu_drivers/`, from [StevenMXZ/Adreno-Tools-Drivers](https://github.com/StevenMXZ/Adreno-Tools-Drivers), release v39, `Turnip_v27.0.0-R2.zip`, SHA-256 `8d30be022582d0c03b1918c019540491d00439e14e9e5e1359fe0bb19004f781`), Mesa's Vulkan driver for Adreno GPUs, commit [2648b2059f](https://gitlab.freedesktop.org/mesa/mesa/-/commit/2648b2059f): Mesa is under the MIT license (Copyright the Mesa authors; the text is in the APK's `assets/licenses/mesa-turnip-MIT.txt`). It is StevenMXZ's build, not plain Mesa: that repository, which holds its build script and patches, is under the GPL-3.0, and the release does not name the exact patches in the zip. It is installed as a selectable GPU driver; the app runs on the system's driver unless the player picks it. The idea is Cherry Native Legacy's.

The PC prepare tool ([`tools/pc-prep`](../tools/pc-prep/README.md)) carries Ryujinx build files and three GLSL helper files in `tools/pc-prep/ryujinx-extra/` (MIT License, Copyright (c) Ryujinx Team and Contributors; `ryujinx-extra/LICENSE.txt`), which the APK's tools need to build the shader translator on Windows. It runs the APK's own Asterwake (GPL-3.0) and Peanuts tools unchanged.

**The Switch 2 engine** <!-- 3DECKER-NX --> (`s2/`, the `android/s2lib` module) is [Asterwake](https://github.com/Link-248/asterwake) by Link-248 and the Asterwake contributors, GPL-3.0 ([s2/LICENSE](../s2/LICENSE)); its own notices are in [s2/android/NOTICE.md](../s2/android/NOTICE.md).

**Game Boy, Game Boy Color and Game Boy Advance** <!-- 3DECKER-NX --> (`android/gbalib`, built from source by `android/gbalib/build_gba.ps1` at the commits its README pins) run on
[mGBA](https://github.com/mgba-emu/mgba) 0.10.5's libretro core by endrift and the mGBA contributors, MPL-2.0 (`assets/licenses/mgba-MPL-2.0.txt`; the source of the core is mGBA's
repository at that tag, built unchanged), with blip_buf (LGPL-2.1, `assets/licenses/mgba-blip_buf-LGPL-2.1.txt`) and inih (BSD-3-Clause, `assets/licenses/mgba-inih-BSD-3.txt`) inside it;
[LibretroDroid](https://github.com/Swordfish90/LibretroDroid) 0.14.0 by Filippo Scognamiglio, GPL-3.0, with Google's [Oboe](https://github.com/google/oboe) (Apache-2.0,
`assets/licenses/oboe-Apache-2.0.txt`) and the RetroArch team's [libretro-common](https://github.com/libretro/libretro-common) (MIT, `assets/licenses/libretro-common-MIT.txt`) inside it;
with `android/gbalib/patches/libretrodroid-vfs-close.patch` (LibretroDroid's own later 7e3f6a728, by Filippo Scognamiglio) and `libretrodroid-looks.patch` (three picture filters written for 3decker-NX, GPL-3.0-or-later);
and [RadialGamePad](https://github.com/Swordfish90/RadialGamePad) 2.0.0 by Filippo Scognamiglio, GPL-3.0, the on-screen gamepad.

**Nintendo DS** <!-- 3DECKER-NX --> (`android/ndslib`, built from source by `android/ndslib/build_nds.ps1` at the commits its README pins) runs on
[melonDS DS](https://github.com/JesseTG/melonds-ds) 1.4.0 by Jesse Talavera-Greenberg and contributors, GPL-3.0-or-later, a libretro core around [melonDS](https://melonds.kuribo64.net)
by the melonDS team (GPL-3.0-or-later; JesseTG's fork at the commit pinned, with `android/ndslib/patches/melonds-fixes.patch`: melonDS's own later 497aa6cdd2, by Kuratius), on the same LibretroDroid and RadialGamePad. Inside it: Teakra (MIT), FatFs
(BSD-1-Clause style), tiny-AES-c (Unlicense), code from Dolphin (GPL-2.0-or-later), the FreeBIOS replacement BIOS by Gilead Kutnick (BSD-2-Clause), {fmt} (MIT),
GLM (MIT), pntr (Zlib), yamc (MIT), span-lite (BSL-1.0), libslirp (BSD-3-Clause), date (MIT), zlib (Zlib) and libretro-common (MIT). Their texts are in one file,
`assets/licenses/melondsds-LICENSE.txt`, which melonDS DS's own build writes from those projects' license files.

**Nintendo 64** <!-- 3DECKER-NX --> (`android/n64lib`, built from source by `android/n64lib/build_n64.ps1` at the commits its README pins) runs on the libretro core
[Mupen64Plus-Next](https://github.com/libretro/mupen64plus-libretro-nx) by the [Mupen64Plus](https://mupen64plus.org) team, M4xw and the libretro team, GPL-2.0-or-later
(`assets/licenses/mupen64plus-GPL-2.0.txt`), on the same RadialGamePad and on LibretroDroid with `android/n64lib/patches/libretrodroid-vulkan.patch` (a Vulkan screen). It is built without
two of that project's renderers, GLideN64 and Angrylion: the picture is [paraLLEl-RDP](https://github.com/Themaister/parallel-rdp) by Hans-Kristian Arntzen (Themaister), MIT. Inside it too:
paraLLEl-RSP (MIT, with functions of Tyler J. Stachecki's CEN64, BSD-3-Clause) and its GNU Lightning (LGPL-3.0-or-later), CXD4 (CC0), volk (MIT), zlib, minizip and MD5 (Zlib), xxHash
(BSD-2-Clause) and libretro-common (MIT); their notices are in `assets/licenses/n64-libraries.txt`. It carries nothing of the console. The complete source is the pinned commits with the
patches and the scripts here.

**NES and Super Nintendo** <!-- 3DECKER-NX --> (`android/neslib`, built from source by `android/neslib/build_nes.ps1` at the commits its README pins) run on two libretro cores, on the
same LibretroDroid and RadialGamePad. NES: [Nestopia](https://github.com/libretro/nestopia) by Martin Freij, R. Danbrook, Rupert Carmichael and the libretro team, GPL-2.0-or-later
(`assets/licenses/nestopia-GPL-2.0.txt`), with Shay Green's nes_ntsc (LGPL-2.1-or-later, `assets/licenses/nestopia-nes_ntsc-LGPL-2.1.txt`) and libretro-common (MIT) inside it. Super
Nintendo: [Supafaust](https://github.com/libretro/supafaust), Mednafen's snes_faust by the Mednafen team, GPL-2.0-or-later (`assets/licenses/supafaust-GPL-2.0.txt`), with
`android/neslib/patches/supafaust-load-error.patch` (a file it cannot load answers an error in place of ending the app). Neither carries a console's BIOS or firmware.

**Sega's consoles and PlayStation** <!-- 3DECKER-NX --> (`android/segalib` and `android/ps1lib`, built from source by their `build_sega.ps1` and `build_ps1.ps1` at the commits their READMEs pin) run on
two libretro cores, on the same LibretroDroid and RadialGamePad. Genesis, Master System, Game Gear, Sega CD and 32X: [BlastEm](https://github.com/libretro/blastem) by Michael Pavone and the
libretro team, GPL-3.0-or-later (`assets/licenses/blastem-GPL-3.0.txt`), with `android/segalib/patches/blastem-3decker.patch` and without its on-screen font. PlayStation:
[SwanStation](https://github.com/libretro/swanstation) by the libretro team, a fork of Connor McLaughlin's DuckStation as it was under the GPL, GPL-3.0
(`assets/licenses/swanstation-GPL-3.0.txt`), with `android/ps1lib/patches/swanstation-3decker.patch` and
`android/ps1lib/patches/swanstation-fixes.patch` (a part of SwanStation's own later acbc7159b9, by the libretro team, GPL-3.0); it carries [OpenBIOS](https://github.com/grumpycoders/pcsx-redux) by the PCSX-Redux authors (MIT,
`assets/licenses/openbios-MIT.txt`), a start-up program written anew. The libraries inside both (libchdr, dr_flac, zlib, LZMA SDK, Zstandard, xxHash, miniz, VIXL, glad, stb, libretro-common, the
Vulkan headers) and their notices are in `assets/licenses/sega-ps1-libraries.txt`. Neither carries a console's own BIOS. The complete source of both is their pinned commit with the patch
here; each README says how to build it.

**PSP** <!-- 3DECKER-NX --> (`android/psplib`, built from source by `android/psplib/build_psp.ps1` at the commit its README pins) runs on the libretro core of
[PPSSPP](https://github.com/hrydgard/ppsspp) by Henrik Rydgård and the PPSSPP contributors, GPL-2.0-or-later (`assets/licenses/ppsspp-GPL-2.0.txt`), with
`android/psplib/patches/ppsspp-3decker.patch` and `android/psplib/patches/ppsspp-fixes.patch` (PPSSPP's own later 961248d03c by rawb0t, and 8db0e69099, 2bd2e2b0d4, 08396c46ac and b9fe18bf84 by
Henrik Rydgård, GPL-2.0-or-later), on the same LibretroDroid and RadialGamePad. It carries [FFmpeg](https://ffmpeg.org) 3.0.2, LGPL-2.1-or-later parts only
(`assets/licenses/ffmpeg-LGPL-2.1.txt`), and libkirk, xBRZ and aemu_postoffice (GPL-3.0); the other libraries' notices are in `assets/licenses/psp-libraries.txt`. Nothing of the
console is in it: the fonts games ask the console for are drawn by `android/psplib/fonts/make_fonts.py` from Noto Sans and Noto Serif (SIL OFL 1.1, `assets/licenses/noto-OFL-1.1.txt`), and
PPSSPP's own font files are not carried. The complete source is the pinned commit with the patch and the scripts here.

**Dreamcast** <!-- 3DECKER-NX --> (`android/dclib`, built from source by `android/dclib/build_dc.ps1` at the commit its README pins) runs on the libretro core of
[Flycast](https://github.com/flyinghead/flycast) by flyinghead and the Flycast contributors, GPL-2.0-or-later (`assets/licenses/flycast-GPL-2.0.txt`), with
`android/dclib/patches/flycast-3decker.patch` and `android/dclib/patches/flycast-fixes.patch` (Flycast's own later 2a57c9ffd9 by Acts1631 and a5dc811814, 5eb52090ad and d207cd9198 by Joe Mattiello, GPL-2.0-or-later), on the same LibretroDroid and RadialGamePad. It carries xBRZ and definitions of libcdio (GPL-3.0); the other libraries' notices are in
`assets/licenses/dc-libraries.txt`. Nothing of the console is in it: Flycast's own replacement stands in for the BIOS, and its letters come from three free fonts. The complete source is the
pinned commit with the patch and the script here.

**PlayStation 2** <!-- 3DECKER-NX --> (`android/ps2lib`, built from source by `android/ps2lib/build_ps2.ps1` at the commits its README pins) runs on the libretro core of
[ARMSX2](https://github.com/ARMSX2/ARMSX2) by the ARMSX2 and PCSX2 teams, GPL-3.0-or-later, with `android/ps2lib/patches/armsx2-3decker.patch`. The notices of the libraries inside it are in
`assets/licenses/ps2-libraries.txt`, in an APK that has it. Nothing of the console is in it: it needs the BIOS of the player's own. The complete source is the pinned commits with the patch and the script here.
The licence is in `assets/licenses/GPL-3.0.txt`.

**Sega Saturn** <!-- 3DECKER-NX --> (`android/saturnlib`, built from source by `android/saturnlib/build_saturn.ps1` at the commit its README pins) runs on the libretro core
of [YabaSanshiro](https://github.com/libretro/yabause) by devMiyax, from Yabause by the Yabause team (the `yabasanshiro` branch), GPL-2.0-or-later (`assets/licenses/beetle-GPL-2.0.txt`), with `android/saturnlib/patches/saturn-3decker.patch`. The notices of the libraries inside
it are in `assets/licenses/saturn-libraries.txt`, in an APK that has it. Nothing of the console is in it: it needs the BIOS of the player's own. The complete source is the pinned commit with the patch and the script here.

**Xbox 360** <!-- 3DECKER-NX --> (`android/x360lib`, an experiment, built from source by `android/x360lib/build_x360.ps1` at the commit its README pins) runs on
[Xenia Edge](https://github.com/WizzardSK/xenia-libretro)'s libretro core: the Xenia, Xenia Canary and Xenia Edge projects' emulator, BSD-3-Clause, with the core's own files GPL-2.0-or-later (`assets/licenses/beetle-GPL-2.0.txt`) and
`android/x360lib/patches/x360-3decker.patch`. The notices of the libraries inside it are in `assets/licenses/x360-libraries.txt`, in an APK that has it. Nothing of the console is in it, and it asks
for none: its letters come from two free fonts. The complete source is the pinned commit with the patch and the script here.

**The small consoles** <!-- 3DECKER-NX --> (`android/smalllib`, built from source by `android/smalllib/build_small.ps1` at the commits its README pins) run on libretro cores of their own, on the
same LibretroDroid and RadialGamePad. The notices of the code inside them are in `assets/licenses/small-consoles-libraries.txt`. None carries, or asks for, a console's BIOS.
WonderSwan and WonderSwan Color: [Beetle WonderSwan](https://github.com/libretro/beetle-wswan-libretro), Mednafen's module by the Mednafen and libretro teams, from Cygne by Dox, GPL-2.0-or-later
(`assets/licenses/beetle-GPL-2.0.txt`), built unchanged; its NEC V30MZ emulator is by Bryan McPhail, based on code by Oliver Bergmann, Fabrice Frances and David Hedley.
Neo Geo Pocket and Neo Geo Pocket Color: [Beetle NeoPop](https://github.com/libretro/beetle-ngp-libretro), Mednafen's module by the Mednafen and libretro teams, from NeoPop by neopop_uk,
GPL-2.0-or-later (`assets/licenses/beetle-GPL-2.0.txt`), with `patches/ngp.patch` of this repository; its own stand-in for the console's BIOS is part of it.
Atari Lynx: [Handy](https://github.com/libretro/libretro-handy) by Keith Wilkins and the libretro team, zlib licence (`assets/licenses/small-consoles-libraries.txt`; its Stereo_Buffer is under the
GPL-2.0-or-later), an altered version: with `patches/handy.patch` of this repository, and `src/lynxdec.cpp`, written here, in place of one source file whose licence is not stated.
PC Engine and TurboGrafx-16: [Beetle PCE Fast](https://github.com/libretro/beetle-pce-fast-libretro), Mednafen's module by the Mednafen and libretro teams, from PC2e by Ki, GPL-2.0-or-later
(`assets/licenses/beetle-GPL-2.0.txt`), with `patches/pcefast.patch` of this repository and without its CD music (`src/no_ogg.c`); only cartridge games.

**Fonts of the emulators.** <!-- 3DECKER-NX --> The Wii U side's `CafeCn.ttf`, `CafeKr.ttf`, `CafeStd.ttf` and `CafeTw.ttf` (`assets/resources/sharedFonts/`) are not Nintendo's: they are Noto Sans SC, KR, JP and TC Medium 1.004, Copyright 2014, 2015 Adobe Systems Incorporated, under the SIL Open Font License 1.1 (`assets/licenses/noto-OFL-1.1.txt`). Dolphin's `assets/Sys/Resources/OSD_Font.ttf` is Bitstream Vera Sans Mono, Copyright 2003 Bitstream, Inc., under the Bitstream Vera licence, and its `font_western.bin` and `font_japanese.bin` are drawn from Droid Sans, Copyright 2006-2014 Google Corporation, Apache-2.0.

**Other libraries.** <!-- 3DECKER-NX --> The Java and Kotlin libraries, the native libraries and those inside Dolphin, Cemu and Azahar are listed, with their licences and source, in `assets/licenses/other-libraries.txt`, which each build makes from what it packs (`android/licenses/other_licenses.py`; a library without an entry stops the build).

**Licence texts in the APK.** <!-- 3DECKER-NX --> Every APK carries these notices and the licence texts of its parts in `assets/licenses/` (the build's `nxLegalAssets` task copies the repository's `LICENSE`, `NOTICE`, this file, `s2/android/NOTICE.md` and each bundled part's own licence file; the texts of Dolphin, Cemu, Mesa's Turnip, the Game Boy parts, melonDS DS, Mupen64Plus-Next, Nestopia, Supafaust, BlastEm, SwanStation, PPSSPP, Flycast and the small consoles' cores, built outside this repository, are kept in `android/app/src/main/assets/licenses/`). Settings › About › Licenses shows them without a connection.

Two host behaviours in both engines (`dm/host` and `s2/dm/host`) follow [Lichii](https://github.com/zortos293/Lichii) (GPL-3.0-or-later; yuzu / Eden lineage): `nn::fs::DeleteDirectory` answers ResultDirectoryNotEmpty for a folder that still holds entries (`hle_fs.c`, after Lichii 37d0ad6018), and the software keyboard checks that the initial text lies inside the game's work buffer (`hle_swkbd.c`, after Lichii d9eced1a0c). The behaviour is reimplemented in this project's C; no Lichii code is copied. Thanks to them. <!-- 3DECKER-NX -->

Three Switch 2 game fixes follow Lichii too, reimplemented the same way: nn::codec video decoders pass the sync handles of buffers released after Stop (`hle_codec_video.c`, profile `video_stop_fences`, after Lichii 84a8aea2b2; also behind `DM_CODEC_STOP_FENCES` in `dm/host`), the software keyboard hands back UTF-8 for a game whose keyboard config exchanges it (`hle_swkbd.c`, profile `swkbd_utf8`, after Lichii 4ad2ab0f90), and the Vulkan replay orders shared memory loads after warp-synchronous stores (`vka_spvpatch.c` `vka_spv_warp_shared`, profile `warp_shared_order`, after Lichii 42f94b8d7e). <!-- 3DECKER-NX -->
