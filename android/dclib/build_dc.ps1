# 3DECKER-NX: makes android/dclib's AAR (README.md, "Making the AAR") from source: dc-flycast.aar (the Flycast libretro core and the app's bridge to the
# Dreamcast's on-screen buttons). Nothing prebuilt is downloaded: each project is fetched from its official repository at the commit README.md pins (checked after the
# fetch) and the core is built with its own CMake files and the NDK.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358 and CMake 3.31.6, and Git on the path. The game screen is the Game Boy's: an
# APK also needs android/gbalib's AARs (build_gba.ps1).
#   -Src    a folder for the checkouts and the build, outside the repository (fetched there when missing; an existing checkout is checked against the pins)
#   -Jobs   how many files are compiled at a time
#   -CoreOnly   stops before Gradle: the core is made, the AAR is not
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-dc-src'),
    [int]$Jobs = 4,
    [switch]$CoreOnly
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'ANDROID_HOME is not set' }
$ndk = Join-Path $sdk 'ndk\28.2.13676358'
$cmake = Join-Path $sdk 'cmake\3.31.6\bin\cmake.exe'
if (-not (Test-Path $cmake)) { throw "missing $cmake (SDK Manager: CMake 3.31.6)" }
if (-not (Test-Path $ndk)) { throw "missing $ndk (SDK Manager: NDK 28.2.13676358)" }

# The pinned upstream commits (README.md's table says the same)
$pins = @(
    @{ Dir = 'flycast'; Url = 'https://github.com/flyinghead/flycast.git'; Tag = 'v2.7'; Commit = '5aa091fde632fb332c8d8c34e280d62dc951954c' },
    @{ Dir = 'RadialGamePad'; Url = 'https://github.com/Swordfish90/RadialGamePad.git'; Commit = 'aed3bc77661ce400f580013571840332ca5f4a22' }
)
New-Item -ItemType Directory -Force $Src | Out-Null
$Src = (Resolve-Path $Src).Path
foreach ($p in $pins) {
    $d = Join-Path $Src $p.Dir
    if (-not (Test-Path $d)) {
        # a commit is fetched by itself; LF checkouts: the patch is made against LF files
        git init -q $d
        if ($LASTEXITCODE -ne 0) { throw "git init $d failed" }
        git -C $d config core.autocrlf false
        git -C $d config core.eol lf   # its .gitattributes says "text", which is CR LF on Windows
        # a tag is fetched as one: Flycast names its version by it
        $what = if ($p.Tag) { "refs/tags/$($p.Tag):refs/tags/$($p.Tag)" } else { $p.Commit }
        git -C $d fetch -q --depth 1 $p.Url $what
        if ($LASTEXITCODE -ne 0) { throw "fetch of $($p.Commit) from $($p.Url) failed" }
        git -C $d -c advice.detachedHead=false checkout -q $p.Commit
        if ($LASTEXITCODE -ne 0) { throw "checkout of $($p.Commit) in $d failed" }
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit)" }
}

# The parts of it that are repositories of their own, at the commits Flycast v2.7 records (git checks them): only those its CMake files need for this library
$parts = 'core/deps/libchdr', 'core/deps/tinygettext', 'core/deps/asio', 'core/deps/rcheevos', 'core/deps/glslang', 'core/deps/Vulkan-Headers', 'core/deps/VulkanMemoryAllocator'
git -C (Join-Path $Src 'flycast') -c core.autocrlf=false -c core.eol=lf submodule update -q --init --recursive --depth 1 -- $parts
if ($LASTEXITCODE -ne 0) { throw "Flycast's own parts were not fetched" }

# patches/flycast-3decker.patch (README.md says what it does). A checkout with an older copy of the patch is put back first; .tdx-patch records which. Some of
# Flycast's files have CR LF line ends and the patch has none: --ignore-whitespace
$core = Join-Path $Src 'flycast'
$patch = Join-Path $here 'patches\flycast-3decker.patch'
$stamp = Join-Path $core '.tdx-patch'
# and Flycast's own later fixes (README.md, "Later fixes"), on top of it
$fixes = Join-Path $here 'patches\flycast-fixes.patch'
# and the count of the pictures the game itself finished (retro_game_frames), for the app's frame rate, last
$frames = Join-Path $here 'patches\flycast-frames.patch'
$want = (Get-FileHash $patch -Algorithm SHA256).Hash + '+' + (Get-FileHash $fixes -Algorithm SHA256).Hash + '+' + (Get-FileHash $frames -Algorithm SHA256).Hash
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $core checkout -q -- .
    $new = Join-Path $core 'core\hw\naomi\naomi_no_roms.cpp'   # the patch's own file
    if (Test-Path $new) { Remove-Item $new }
    git -C $core apply --whitespace=nowarn --ignore-whitespace $patch
    if ($LASTEXITCODE -ne 0) { throw 'the Flycast patch does not apply' }
    git -C $core apply --whitespace=nowarn --ignore-whitespace $fixes
    if ($LASTEXITCODE -ne 0) { throw 'Flycast''s later fixes do not apply' }
    git -C $core apply --whitespace=nowarn --ignore-whitespace $frames
    if ($LASTEXITCODE -ne 0) { throw 'the Flycast frames patch does not apply' }
    Set-Content -Path $stamp -Value $want -Encoding ascii
}

# 1. The core: its own CMake build, arm64-v8a, 16 KB pages, the C++ library inside it, only the libretro entry points exported (exports.map); no Vulkan (LibretroDroid gives OpenGL ES)
$out = Join-Path $Src 'dc-build'
$fwd = { param($x) $x -replace '\\', '/' }
& $cmake -S (& $fwd $core) -B (& $fwd $out) -G Ninja "-DCMAKE_MAKE_PROGRAM=$(& $fwd (Join-Path $sdk 'cmake\3.31.6\bin\ninja.exe'))" `
    "-DCMAKE_TOOLCHAIN_FILE=$(& $fwd (Join-Path $ndk 'build\cmake\android.toolchain.cmake'))" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 `
    -DANDROID_STL=c++_static -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release -DLIBRETRO=ON `
    -DUSE_VULKAN=OFF -DUSE_OPENMP=OFF -DUSE_HOST_LIBZIP=OFF `
    "-DCMAKE_SHARED_LINKER_FLAGS=-Wl,--version-script=$(& $fwd (Join-Path $here 'exports.map')) -Wl,--gc-sections"
if ($LASTEXITCODE -ne 0) { throw 'the core configure failed' }
& $cmake --build (& $fwd $out) --parallel $Jobs --target flycast_libretro
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
$so = Get-ChildItem $out -Recurse -Filter 'libflycast_libretro_android.so' | Select-Object -First 1
if (-not $so) { throw 'the build made no libflycast_libretro_android.so' }
$jni = Join-Path $here 'project\dc\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
& (Join-Path $ndk 'toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-strip.exe') --strip-unneeded -o (Join-Path $jni $so.Name) $so.FullName
if ($LASTEXITCODE -ne 0) { throw 'the core was not stripped' }

if ($CoreOnly) { Get-ChildItem (Join-Path $jni $so.Name) | Select-Object Name, Length; return }

# 2. The library, against RadialGamePad (:pad, android/gbalib's module, compile only: the Game Boy's AAR brings it to the APK)
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\dclib\project clean :dc:assembleRelease `"-PdcSrc=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\dc\build\outputs\aar\dc-release.aar') (Join-Path $here 'dc-flycast.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
