# Nintendo 64 inside 3decker-NX (test version) and the license decision

Status, 2026-12-23: **in the three 1.7.0 APKs as a first test version (path 2 below, without GLideN64); on the Fold 6 with Turnip Paper Mario runs.** An APK has Nintendo 64 only when `build_n64.ps1` was run and its two
AARs are here besides android/gbalib's (`nxN64`, `BuildConfig.NX_N64`); every other build is the same as before. Path 2 is what ships.

## The problem

The plan was mupen64plus-next (libretro/mupen64plus-libretro-nx, commit `8623e490a8`) with its usual GLES renderer, GLideN64. 3decker-NX is GPL-3.0 and
LibretroDroid (the frontend in the same process) is GPL-3.0. GLideN64's `LICENSE` says "GLideN64 is licensed under the GNU General Public License version 2"
with no "or later", and GPL-2.0-only code cannot be combined with GPL-3.0 code. Angrylion (MAME's non-commercial license) is out in every option.

## What the sources say (read from the checkout at `8623e490a8`)

| Part | License text | Per-file headers |
|---|---|---|
| GLideN64 (`GLideN64/`) | `LICENSE`: "GNU General Public License version 2" (no "or later") | 274 of its 328 own source files have no license or copyright line at all, so only `LICENSE` covers them. The ones with "either version 2 … or (at your option) any later version" are GLideNHQ (Hiroshi Morii's GlideHQ, `GLideNHQ/Tx*`, `TextureFilters*`), the mupen64plus API headers (`inc/m64p_*.h`), `osal/`, `winlnxdefs.h` and `GraphicBuffer/PrivateApi`. `CRC32_ARMV8.cpp` is GPL-2 or Apache-2 (its author, issue #1524). |
| GLideN64's credits | `licenses/gles2n64/LICENSE` is the **LGPL-3.0** text (gles2n64, the Android port of glN64 its code started from); `licenses/GlideHQ/gpl-2.0.txt` | — |
| mupen64plus-core | `LICENSES`: "GNU General Public License version 2" | 212 of 229 files: "version 2 … or (at your option) any later version"; the rest are BSD (cic 6105), zlib (minizip, md5), BSD (xxhash) or headerless dynarec headers of the GPL-2+ new_dynarec |
| libretro glue (`libretro/`, `custom/mupen64plus-core/`) | repository `LICENSE` is the GPL-2 text | `libretro.c`, `libretro_core_options.h`, `config.c`, `vidext_libretro.c`, the input and audio glue: GPL-2-or-later (M4xw and others) |
| mupen64plus-rsp-hle | GPL-2 | all 26 files GPL-2-or-later |
| mupen64plus-rsp-cxd4 | `COPYING`: CC0 1.0 | — |
| paraLLEl-RDP (`mupen64plus-video-paraLLEl/parallel-rdp`, upstream `65f4f4da2e`) | MIT (Themaister) | the libretro glue `parallel.cpp`, `rdp.cpp` has no header (part of the GPL-2 repository) |
| paraLLEl-RSP | MIT **or** LGPL-3.0 (`LICENSE`); its GNU Lightning is GPL-3 or LGPL-3 | — |

### 1. Is GLideN64 effectively "GPL-2 or later"?

Not by its text. The "or later" files are other people's (GlideHQ, the mupen64plus API, OSAL); the renderer itself (gSP, gDP, the ucodes, the combiner,
frame buffers, the GL back end, mostly Sergey Lipskiy's) carries no header, so `LICENSE`'s "version 2" is the only grant. Two facts point the other way, but
neither is a license grant:

- GLideN64 ships gles2n64-derived code whose license file is LGPL-3.0. LGPL-3 code can be conveyed under GPL-3, not under GPL-2-only, so GLideN64 as a
  whole is only consistent if its own part may also go under a later GPL. (GLideN64 issue #2993, closed by its own author without an answer in
  Nov 2026, asked about exactly this; it notes that old gles2n64 project metadata said GPL-2.)
- The main author wrote in issue #1524 (2017): "I personally don't mind if any part of my code will be used with non-gpl license." That is about his own
  code only, informal, and other contributors hold copyright too.

Our question is GLideN64 issue #2997 (asked 2026-12-22, no answer yet). The repository still gets commits, but its last release was 2021.

### How other GPL-3 projects do it

- **Mupen64Plus-AE / M64Plus FZ** (GitHub: GPL-3.0) bundles GLideN64 as its main renderer; its developer is a long-time GLideN64 contributor. No
  objection in ~10 years.
- **RetroArch** (GPL-3.0) does not bundle cores: it downloads them from the buildbot and treats them as separate programs.
- **Lemuroid** (GPL-3.0, LibretroDroid's own app) runs mupen64plus-next (with GLideN64) from the libretro buildbot, in the same process as GPL-3 LibretroDroid.
- None of them has a written grant; they rely on the copyright holders' tolerance. That is a risk the owner can accept or not, not a clean license.

### 2. paraLLEl-RDP + paraLLEl-RSP (Vulkan) — the clean option, built here

mupen64plus-next can be built **without any GLideN64 renderer code**: `jni/Android.mk` takes upstream's own source list and drops every `GLideN64/` and
`custom/GLideN64/` source (and libpng, only GLideNHQ uses it), keeping only `GLideN64/src/osal/osal_files_unix.c` (mupen64plus' OSAL, GPL-2-or-later).
`src/n64_no_gliden64.c` (ours, GPL-3-or-later, written from the interfaces) gives the linker the symbols the core and glue still name: the gfx plugin
table (`gln64*`), two GL-reset hooks, and `DMEM`/`IMEM` that cxd4 shares. Selecting GLideN64 in that build makes the renderer refuse to start. The
remaining headers it compiles against from those folders are `osal_export.h` (two macros) and M4xw's `custom/GLideN64/GLideN64_libretro.h` (GL macros).
Everything linked is then GPL-2-or-later, MIT, MIT/LGPL-3, LGPL-3/GPL-3 (Lightning), CC0, zlib or BSD — all compatible with GPL-3.

The cost is the frontend: paraLLEl-RDP is Vulkan only, and LibretroDroid 0.14.0 is GLES only (it even answers SET_HW_RENDER for a Vulkan core as if it
were GL, which ends in "Failed to obtain Vulkan interface"). `patches/libretrodroid-vulkan.patch` adds a Vulkan context to LibretroDroid (about 850 lines, new
files `vulkan/vulkanbridge.{h,cpp}`, GPL-3-or-later; changes in `environment.cpp`, `libretrodroid.cpp`, `CMakeLists.txt`):

- `SET_HW_RENDER` with `RETRO_HW_CONTEXT_VULKAN`, `SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE`, `GET_HW_RENDER_INTERFACE` (interface v5).
- At surface creation: a Vulkan 1.1 instance; the device is made by the core's `create_device` (paraLLEl's), with `VK_ANDROID_external_memory_android_hardware_buffer`
  (and `VK_EXT_queue_family_foreign` when there) added.
- Each `RETRO_HW_FRAME_BUFFER_VALID` frame: the image the core passed to `set_image` is blitted into an `AHardwareBuffer`-backed `VkImage`, the frame's
  submit is waited for, and the same AHardwareBuffer, as an `EGLImage` texture, is blitted into the GL framebuffer LibretroDroid would give a GL core. The
  rest of LibretroDroid's screen (shaders, layout, rotation) is unchanged. One frame in flight (sync index mask 1).
- A GL core is untouched: every new path is taken only when the core asked for Vulkan.

**The driver (phone test, 2026-12-22, Galaxy Z Fold6, Adreno 750, Qualcomm driver 0762.48.1):** the core started but the picture stayed black: Qualcomm's
compiler rejects paraLLEl-RDP's compute shaders (2,201 × "AdrenoVK-0: Shader compilation failed for shaderType: 5", then Granite "Failed to create compute
pipeline … dispatch will be dropped"). So the bridge no longer links libvulkan: it opens the driver at run time, and N64Activity names a custom driver
in `TDX_VK_DRIVER_DIR` / `TDX_VK_DRIVER_LIB` / `TDX_VK_HOOKDIR`, loaded through the app's `libnxadreno.so` (libadrenotools) exactly as the Switch engines
do (`dm/gfx/vk_android/vka_driver.c`); the core's device is made on it (paraLLEl takes the bridge's `vkGetInstanceProcAddr`). Which driver: the player's
pick for the key `n64` (GpuDriver.choice, no screen for it yet), else the default GPU driver pick when it is a custom one, else on an Adreno the first
installed Turnip (`vulkan.ad*` library, or Turnip/Mesa in its name). With none, a sheet says Turnip is needed (Adreno) or that only Adreno+Turnip was tried
(others), with Try anyway; Try anyway on an Adreno also sets `PARALLEL_RDP_SUBGROUP=0` and `PARALLEL_RDP_SMALL_TYPES=0` (paraLLEl's own switches
for the paths without subgroups and 8/16-bit arithmetic), in case Qualcomm's compiler takes those. For tests, `n64/rdp_env.txt` in the app's files folder
holds `KEY=VALUE` lines (PARALLEL_RDP_*, GRANITE_*, TU_*, FD_*, MESA_*, TDX_VK_*) applied at each start. The shared frame is now allocated linear
(`AHARDWAREBUFFER_USAGE_CPU_READ_RARELY`), since a custom Vulkan driver and the system's GL need not agree on a compressed layout. "Unable to open
libpenguin.so" in that log comes from Qualcomm's own driver and is not ours.

**Second phone test (same phone, Turnip "Balemuni Apex v2"):** the device was made on Turnip (API 1.4.359), no AdrenoVK errors, Paper Mario's intro drew
with the right colors and the right way up, the pause menu, save state, `.srm` and closing worked. The picture was stretched to about 2.6:1: paraLLEl hands
over frames smaller than the 640x480 framebuffer LibretroDroid makes from the core's geometry (such as 640x240), the blit copied them 1:1, so they filled
part of the texture and the 4:3 view showed that part stretched. The bridge now scales each frame to the whole framebuffer (`present` takes its size;
LINEAR when it scales). It also logs, under the tag `nxn64`, "Vulkan frame WxH drawn into WxH" when the frame size changes and "fps N (frames in s, WxH)"
every 5 s (frames presented; the first line after a pause counts the pause).

Practical limits: paraLLEl-RDP is LLE (accurate, with the framebuffer effects GLideN64 struggles with) but heavy: on phones it is known to run full speed at 1x on
recent Adreno (Snapdragon 8 Gen 2/3 class); weaker or Mali GPUs may be slow, and it needs Vulkan 1.1 with 8/16-bit storage. Upscaling (2x+) costs a lot more.
The synchronous wait per frame costs some throughput; a second sync index can come later.

### 3. The other renderers

| Renderer | Where | License | GLES quality |
|---|---|---|---|
| glN64 / gles2n64 | libretro/parallel-n64 (`mupen64plus-video-gln64`) | `COPYING` = gles2n64 note + **LGPL-3.0** text; only `glN64Config.c` has a header (GPL-2+). Same unclear history as GLideN64's gles2n64 part (#2993) | old HLE: many games broken or with missing effects |
| Rice | parallel-n64 (`mupen64plus-video-rice`), mupen64plus/mupen64plus-video-rice | GPL-2-or-later in 70 of 73 files (3 libretro-added files headerless) | old HLE; playable for many popular games, frame-buffer effects poor |
| Glide64 (mk2) | parallel-n64 (`mupen64plus-video-glide64`), mupen64plus-video-glide64mk2 | GPL-2-or-later in 38 of 61 files; 23 headerless libretro/parallel-n64 files (`glide64_gSP.c`, `glitch64_vk*.c`, …) | old HLE, between Rice and GLideN64 |
| GLideN64 | all of them | see above | the best HLE |
| Angrylion | all | MAME non-commercial | excluded |

parallel-n64 (github.com/libretro/parallel-n64, very active in Dec 2026) has no top-level license file, and its shared `Graphics/` code (used by glN64, Rice and
Glide64 there) has no headers at all, so it is not cleaner than GLideN64. A Rice-only build of standalone mupen64plus-video-rice would be GPL-2-or-later and
GLES-capable, but it is not a libretro core and its quality is far below GLideN64 and paraLLEl.

### 4. A companion APK

A separate APK started by an intent is a separate program (aggregation), so it may hold GPL-2-only code. But the separation has to go all the way: GLideN64
cannot be linked with GPL-3 LibretroDroid or RadialGamePad, nor with Apache-2.0 Oboe (incompatible with GPL-2), inside that APK either. The companion would
need its own frontend (our own code under GPL-2-or-later: GL surface, AAudio, input, saves) and its own on-screen controls, a second install and update for
the player, its own signing, crash reports and permissions for the games folder (content URIs granted per launch). Feasible, about the size of the
Game Boy screen plus a small frontend, but a worse experience and more to maintain.

## Recommendation

**Ship the clean path: mupen64plus-next without GLideN64, on paraLLEl-RDP/RSP with LibretroDroid's Vulkan bridge**, as an opt-in "test" console first, and
keep GLideN64 out unless #2997 gets a written "or later" (or the owner accepts the risk others take). It is the only option that is license-clean today
and buildable from source, and it is the most accurate renderer; the risk is technical (the untested bridge, speed on weaker phones), not legal. If the
bridge works and GLideN64 permission arrives later, GLideN64 can be added back as the faster renderer for weaker phones in the same core.

## What is here

| File | What |
|---|---|
| `jni/Android.mk`, `jni/Application.mk` | the core's ndk-build files: upstream's list minus GLideN64, Angrylion and libpng; arm64-v8a, API 29, `-z max-page-size=16384` |
| `src/n64_no_gliden64.c` | the symbols the core still names (see 2) |
| `patches/libretrodroid-vulkan.patch` | LibretroDroid 0.14.0's Vulkan bridge |
| `project/` | Gradle: gbalib's `:retro` (on the patched checkout) and `:pad` modules, and `:n64` (the game screen's manifest entry, process `:n64`; `N64Bridge.kt`, the on-screen N64 pad; the core) |
| `build_n64.ps1` | clones the pinned sources, applies the patch, builds the core and both AARs: `libretrodroid-vulkan.aar`, `n64-mupen64plus.aar` |
| `../app/src/n64/java/.../N64Activity.java`, `../app/src/main/java/.../N64.java` | the game screen and the console (folders, intent); All consoles lists it only in an `NX_N64` build |

### Pinned upstream commits

| Project | Repository | Tag | Commit | License |
|---|---|---|---|---|
| mupen64plus-next | github.com/libretro/mupen64plus-libretro-nx | — | `8623e490a8773fcb6c10f424cebbdb0ac44e88ea` | GPL-2-or-later parts, MIT, MIT/LGPL-3, CC0, zlib, BSD (GLideN64 and Angrylion not built) |
| LibretroDroid | github.com/Swordfish90/LibretroDroid | `0.14.0` | `8835c3098514390a271e36983957f7bb5f40abf1` | GPL-3.0, plus `patches/libretrodroid-vulkan.patch` and gbalib's `patches/libretrodroid-picture.patch`, `patches/libretrodroid-frames.patch`, `patches/libretrodroid-sound.patch`, `patches/libretrodroid-vfs-close.patch` and `patches/libretrodroid-looks.patch` |
| RadialGamePad | github.com/Swordfish90/RadialGamePad | `2.0.0` | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

### Building

With JDK 17, the Android SDK (`ANDROID_HOME`) with NDK 28.2.13676358 and CMake 3.31.6, and Git for Windows (its `tr` and `awk` make the dynarec's offsets
header, as upstream's Android.mk does with `strings | tr | awk`):

    powershell -File android\n64lib\build_n64.ps1 -Src <a folder outside the repository>

Then android/gbalib's three AARs must be there too (its `build_gba.ps1`); the app build takes `libretrodroid-vulkan.aar` in place of gbalib's `libretrodroid.aar`.

### Checked so far (PC only)

- The core links with `--no-undefined`: `libmupen64plus_next_libretro_android.so`, AArch64, every LOAD segment aligned 0x4000, NEEDED only liblog, libEGL,
  libGLESv2, libdl, libc, libm; its objects hold nothing from `GLideN64/` but `osal_files_unix.o`, nothing from Angrylion or libpng (the `.d` dependency files
  list no other GLideN64 header than `osal_export.h`, `osal_files.h` and M4xw's `GLideN64_libretro.h`).
- The patched LibretroDroid builds with its own CMake (NDK 28.2, arm64, 16 KB pages; NEEDED adds libnativewindow; the Vulkan library is opened at run time).

### Before it can ship (needs the phone and the owner)

1. Done on the Fold 6 with Turnip (above), except: 4:3 after the scaling fix, frame rate at 1x (the fps line), pause/resume to the home screen and back.
2. A Mali phone (the Mali APK) and the Legacy APK: Vulkan 1.1 and `VK_ANDROID_external_memory_android_hardware_buffer` present? Without them the core
   stops with an error; a check before start with a plain message is still to do.
3. Release wiring: done. The credits and licence texts came in 2.0.5 (`NOTICE.md`, About › Licenses, `assets/licenses/mupen64plus-GPL-2.0.txt` and
   `n64-libraries.txt`, both from the pinned checkout; CEN64's from its own repository). A new part in the core needs its notice there.
4. The decision above, and what to do if #2997 is answered.
