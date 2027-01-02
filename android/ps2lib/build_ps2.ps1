# 3DECKER-NX: makes android/ps2lib's AAR (README.md, "Making the AAR") from source: ps2-armsx2.aar, the ARMSX2 libretro core alone (its
# on-screen buttons are the PlayStation's, android/ps1lib). Nothing prebuilt is downloaded: each project is fetched from its official repository at the commit README.md pins (checked after the fetch) and built
# with its own CMake files and the NDK. No file of the console is fetched or looked for.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358 and CMake 3.31.6, Git and Python 3 on the path. The game screen is the Game Boy's: an
# APK also needs android/gbalib's and android/ps1lib's AARs.
#   -Src    a folder for the checkouts and the build, outside the repository and with a short path (fetched there when missing; an existing checkout is checked against the pins)
#   -Jobs   how many files are compiled at a time
#   -FetchOnly  stops once the sources are there; -DepsOnly stops after the libraries the core needs; -CoreOnly stops before Gradle: the core is made, the AAR is not
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-ps2-src'),
    [int]$Jobs = 3,
    [switch]$FetchOnly,
    [switch]$DepsOnly,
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

# The pinned upstream commits (README.md's table says the same). The libraries are those, and the versions, of ARMSX2's own Android recipe
# (.github/workflows/scripts/android/build-dependencies.sh of the same commit)
$pins = @(
    @{ Dir = 'armsx2'; Url = 'https://github.com/ARMSX2/ARMSX2.git'; Commit = '68122704675408cfb032120f91aada0998003a91' },
    @{ Dir = 'libpng'; Url = 'https://github.com/pnggroup/libpng.git'; Commit = '49363adcfaf098748d7a4c8c624ad8c45a8c3a86' },
    @{ Dir = 'libjpeg-turbo'; Url = 'https://github.com/libjpeg-turbo/libjpeg-turbo.git'; Commit = '9217719d3a58633923b096af4c1d50d304768a64' },
    @{ Dir = 'zstd'; Url = 'https://github.com/facebook/zstd.git'; Commit = 'f8745da6ff1ad1e7bab384bd1f9d742439278e99' },
    @{ Dir = 'lz4'; Url = 'https://github.com/lz4/lz4.git'; Commit = 'ebb370ca83af193212df4dcbadcc5d87bc0de2f0' },
    @{ Dir = 'libwebp'; Url = 'https://github.com/webmproject/libwebp.git'; Commit = '4fa21912338357f89e4fd51cf2368325b59e9bd9' },
    @{ Dir = 'sdl3'; Url = 'https://github.com/libsdl-org/SDL.git'; Commit = 'badbf8da4ee72b3ef599c721ffc9899e8d7c8d90' },
    @{ Dir = 'freetype'; Url = 'https://github.com/freetype/freetype.git'; Commit = '526ec5c47b9ebccc4754c85ac0c0cdf7c85a5e9b' },
    @{ Dir = 'plutovg'; Url = 'https://github.com/sammycage/plutovg.git'; Commit = '5695a711dd1cff1f01fa6542f3fe6a15de082c63' },
    @{ Dir = 'plutosvg'; Url = 'https://github.com/sammycage/plutosvg.git'; Commit = '31f7d2675416cd777c8e86220b035364873b2a8b' },
    @{ Dir = 'curl'; Url = 'https://github.com/curl/curl.git'; Commit = '75a2079d5c28debb2eaa848ca9430f1fe0d7844c' },
    @{ Dir = 'shaderc'; Url = 'https://github.com/google/shaderc.git'; Commit = '73743588fe9c39f2f1c780a087d94afac691a189' },
    # shaderc's own parts (its DEPS file; glslang at the commit ARMSX2's recipe names), only those that are compiled in
    @{ Dir = 'shaderc\third_party\glslang'; Url = 'https://github.com/KhronosGroup/glslang.git'; Commit = '7a47e2531cb334982b2a2dd8513dca0a3de4373d' },
    @{ Dir = 'shaderc\third_party\spirv-headers'; Url = 'https://github.com/KhronosGroup/SPIRV-Headers.git'; Commit = '01e0577914a75a2569c846778c2f93aa8e6feddd' },
    @{ Dir = 'shaderc\third_party\spirv-tools'; Url = 'https://github.com/KhronosGroup/SPIRV-Tools.git'; Commit = '19042c8921f35f7bec56b9e5c96c5f5691588ca8' }
)
New-Item -ItemType Directory -Force $Src | Out-Null
$Src = (Resolve-Path $Src).Path
foreach ($p in $pins) {
    $d = Join-Path $Src $p.Dir
    if (-not (Test-Path (Join-Path $d '.git'))) {
        # a commit is fetched by itself; LF checkouts: the patches are made against LF files
        git init -q $d
        if ($LASTEXITCODE -ne 0) { throw "git init $d failed" }
        git -C $d config core.autocrlf false
        git -C $d config core.eol lf
        git -C $d config core.longpaths true
        git -C $d fetch -q --depth 1 $p.Url $p.Commit
        if ($LASTEXITCODE -ne 0) { throw "fetch of $($p.Commit) from $($p.Url) failed" }
        git -C $d -c advice.detachedHead=false checkout -q FETCH_HEAD
        if ($LASTEXITCODE -ne 0) { throw "checkout of $($p.Commit) in $d failed" }
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit)" }
}

# patches/armsx2-3decker.patch (README.md says what it does). A checkout with an older copy of it is put back first; .tdx-patch records which
$core = Join-Path $Src 'armsx2'
$patch = Join-Path $here 'patches\armsx2-3decker.patch'
# and the count of the pictures the game itself finished (retro_game_frames), for the app's frame rate, on top of it
$frames = Join-Path $here 'patches\armsx2-frames.patch'
if (Test-Path $patch) {
    $stamp = Join-Path $core '.tdx-patch'
    $want = (Get-FileHash $patch -Algorithm SHA256).Hash + '+' + (Get-FileHash $frames -Algorithm SHA256).Hash
    if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
        git -C $core checkout -q -- .
        git -C $core apply --whitespace=nowarn $patch
        if ($LASTEXITCODE -ne 0) { throw 'the ARMSX2 patch does not apply' }
        git -C $core apply --whitespace=nowarn $frames
        if ($LASTEXITCODE -ne 0) { throw 'the ARMSX2 frames patch does not apply' }
        Set-Content -Path $stamp -Value $want -Encoding ascii
    }
}
if ($FetchOnly) { return }

# 1. The libraries the core needs, static, into <Src>\prefix. A library already installed from its pin is not built again (<Src>\prefix\.done-<name>)
$fwd = { param($x) $x -replace '\\', '/' }
$prefix = Join-Path $Src 'prefix'
New-Item -ItemType Directory -Force (Join-Path $prefix 'lib'), (Join-Path $prefix 'include') | Out-Null
$common = @('-G', 'Ninja', "-DCMAKE_MAKE_PROGRAM=$(& $fwd (Join-Path $sdk 'cmake\3.31.6\bin\ninja.exe'))",
    "-DCMAKE_TOOLCHAIN_FILE=$(& $fwd (Join-Path $ndk 'build\cmake\android.toolchain.cmake'))", '-DANDROID_ABI=arm64-v8a', '-DANDROID_PLATFORM=android-29',
    '-DANDROID_STL=c++_static', '-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON', '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_POSITION_INDEPENDENT_CODE=ON',
    "-DCMAKE_PREFIX_PATH=$(& $fwd $prefix)", "-DCMAKE_FIND_ROOT_PATH=$(& $fwd $prefix)", '-DCMAKE_POLICY_VERSION_MINIMUM=3.5')
function Invoke-Lib([string]$name, [string]$dir, [string[]]$opts, [string]$target) {
    $done = Join-Path $prefix ".done-$name"
    $commit = ($pins | Where-Object { $_.Dir -eq $name }).Commit
    if ((Test-Path $done) -and (Get-Content $done -Raw).Trim() -eq $commit) { return }
    $b = Join-Path $Src "b\$name"
    & $cmake -S (& $fwd (Join-Path $Src $dir)) -B (& $fwd $b) @common -DBUILD_SHARED_LIBS=OFF "-DCMAKE_INSTALL_PREFIX=$(& $fwd $prefix)" @opts
    if ($LASTEXITCODE -ne 0) { throw "$name was not configured" }
    if ($target) { & $cmake --build (& $fwd $b) --parallel $Jobs --target $target } else { & $cmake --build (& $fwd $b) --parallel $Jobs }
    if ($LASTEXITCODE -ne 0) { throw "$name was not built" }
    if ($target) {   # shaderc: the one archive with glslang and SPIRV-Tools inside
        Copy-Item (Join-Path $b 'libshaderc\libshaderc_combined.a') (Join-Path $prefix 'lib') -Force
        Copy-Item (Join-Path $Src 'shaderc\libshaderc\include\shaderc') (Join-Path $prefix 'include') -Recurse -Force
    } else {
        & $cmake --install (& $fwd $b) | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "$name was not installed" }
    }
    Set-Content -Path $done -Value $commit -Encoding ascii
}
Invoke-Lib 'libpng' 'libpng' @('-DPNG_SHARED=OFF', '-DPNG_STATIC=ON', '-DPNG_TESTS=OFF', '-DPNG_TOOLS=OFF', '-DPNG_FRAMEWORK=OFF')
Invoke-Lib 'libjpeg-turbo' 'libjpeg-turbo' @('-DENABLE_SHARED=OFF', '-DENABLE_STATIC=ON', '-DWITH_TURBOJPEG=OFF')
Invoke-Lib 'zstd' 'zstd\build\cmake' @('-DZSTD_BUILD_SHARED=OFF', '-DZSTD_BUILD_STATIC=ON', '-DZSTD_BUILD_PROGRAMS=OFF', '-DZSTD_BUILD_TESTS=OFF')
Invoke-Lib 'lz4' 'lz4\build\cmake' @('-DLZ4_BUILD_CLI=OFF', '-DLZ4_BUILD_LEGACY_LZ4C=OFF')
Invoke-Lib 'libwebp' 'libwebp' @('-DWEBP_BUILD_ANIM_UTILS=OFF', '-DWEBP_BUILD_CWEBP=OFF', '-DWEBP_BUILD_DWEBP=OFF', '-DWEBP_BUILD_GIF2WEBP=OFF', '-DWEBP_BUILD_IMG2WEBP=OFF',
    '-DWEBP_BUILD_VWEBP=OFF', '-DWEBP_BUILD_WEBPINFO=OFF', '-DWEBP_BUILD_WEBPMUX=OFF', '-DWEBP_BUILD_EXTRAS=OFF')
Invoke-Lib 'sdl3' 'sdl3' @('-DSDL_SHARED=OFF', '-DSDL_STATIC=ON', '-DSDL_TESTS=OFF', '-DSDL_EXAMPLES=OFF')
Invoke-Lib 'freetype' 'freetype' @('-DFT_DISABLE_HARFBUZZ=ON', '-DFT_DISABLE_BROTLI=ON', '-DFT_DISABLE_PNG=ON', '-DFT_DISABLE_ZLIB=ON', '-DFT_DISABLE_BZIP2=ON')
Invoke-Lib 'plutovg' 'plutovg' @('-DPLUTOVG_BUILD_EXAMPLES=OFF')
Invoke-Lib 'plutosvg' 'plutosvg' @('-DPLUTOSVG_ENABLE_FREETYPE=ON', '-DPLUTOSVG_BUILD_EXAMPLES=OFF')
# linked because the core's network code names it; no TLS, HTTP only
Invoke-Lib 'curl' 'curl' @('-DCURL_ENABLE_SSL=OFF', '-DBUILD_CURL_EXE=OFF', '-DHTTP_ONLY=ON', '-DCURL_USE_LIBPSL=OFF', '-DBUILD_TESTING=OFF', '-DBUILD_EXAMPLES=OFF', '-DBUILD_LIBCURL_DOCS=OFF',
    '-DBUILD_MISC_DOCS=OFF', '-DENABLE_CURL_MANUAL=OFF')
Invoke-Lib 'shaderc' 'shaderc' @('-DSHADERC_SKIP_TESTS=ON', '-DSHADERC_SKIP_EXAMPLES=ON', '-DSHADERC_SKIP_COPYRIGHT_CHECK=ON', '-DSPIRV_SKIP_TESTS=ON') 'shaderc_combined'
if ($DepsOnly) { return }

# 2. The core: its own CMake build, arm64-v8a, 16 KB pages, the C++ library inside it, only the libretro entry points visible (its own link.T)
$out = Join-Path $Src 'b\core'
& $cmake -S (& $fwd $core) -B (& $fwd $out) @common -DENABLE_LIBRETRO=ON -DENABLE_QT_UI=OFF -DENABLE_SDL_FRONTEND=OFF -DENABLE_GSRUNNER=OFF -DENABLE_TESTS=OFF `
    -DENABLE_RECOMPILER_TEST_HOOKS=OFF -DENABLE_SETCAP=OFF -DUSE_BACKTRACE=OFF -DX11_API=OFF -DWAYLAND_API=OFF -DDISABLE_ADVANCE_SIMD=TRUE -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON
if ($LASTEXITCODE -ne 0) { throw 'the core configure failed' }
& $cmake --build (& $fwd $out) --parallel $Jobs --target pcsx2-libretro
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
$so = Get-ChildItem $out -Recurse -Filter '*armsx2_libretro*.so' | Select-Object -First 1
if (-not $so) { throw 'the build made no armsx2_libretro' }
$jni = Join-Path $here 'project\ps2\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
& (Join-Path $ndk 'toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-strip.exe') --strip-unneeded -o (Join-Path $jni 'libarmsx2_libretro_android.so') $so.FullName
if ($LASTEXITCODE -ne 0) { throw 'the core was not stripped' }
if ($CoreOnly) { Get-ChildItem $jni | Select-Object Name, Length; return }

# 3. The AAR
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\ps2lib\project clean :ps2:assembleRelease --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\ps2\build\outputs\aar\ps2-release.aar') (Join-Path $here 'ps2-armsx2.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
