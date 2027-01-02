# 3DECKER-NX: makes android/psplib's AAR (README.md, "Making the AAR") from source: psp-ppsspp.aar (the PPSSPP libretro core, its
# tables, the fonts of fonts/make_fonts.py and the app's bridge to the PSP's on-screen buttons). Nothing prebuilt is downloaded: each project is fetched from its
# official repository at the commit README.md pins (checked after the fetch) and the core is built with its own CMake files and the NDK.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358 and CMake 3.31.6, Git on the path, and Python 3.14
# with Pillow and fontTools (the fonts). The game screen is the Game Boy's: an APK also needs android/gbalib's AARs (build_gba.ps1).
#   -Src    a folder for the checkouts and the build, outside the repository (fetched there when missing; an existing checkout is checked against the pins)
#   -Jobs   how many files are compiled at a time
#   -CoreOnly   stops before Gradle: the core and psp-system.zip are made and checked, the AAR is not
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-psp-src'),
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
    @{ Dir = 'ppsspp'; Url = 'https://github.com/hrydgard/ppsspp.git'; Tag = 'v2.0.2'; Commit = 'facf1f401c5fe1cf56c66463352c80ec1f2f7419' },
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
        # a tag is fetched as one: PPSSPP names its version by it
        $what = if ($p.Tag) { "refs/tags/$($p.Tag):refs/tags/$($p.Tag)" } else { $p.Commit }
        git -C $d fetch -q --depth 1 $p.Url $what
        if ($LASTEXITCODE -ne 0) { throw "fetch of $($p.Commit) from $($p.Url) failed" }
        git -C $d -c advice.detachedHead=false checkout -q $p.Commit
        if ($LASTEXITCODE -ne 0) { throw "checkout of $($p.Commit) in $d failed" }
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit)" }
}

# The parts of it that are repositories of their own, at the commits PPSSPP v2.0.2 records (git checks them): only those this library is compiled from
$parts = 'ext/SPIRV-Cross', 'ext/aemu_postoffice', 'ext/armips', 'ext/cpu_features', 'ext/freetype', 'ext/glslang', 'ext/libadrenotools', 'ext/libchdr', 'ext/lua',
    'ext/miniupnp', 'ext/nanosvg', 'ext/rapidjson', 'ext/rcheevos', 'ext/zstd', 'ext/OpenXR-SDK', 'libretro/libretro-common'
git -C (Join-Path $Src 'ppsspp') -c core.autocrlf=false -c core.eol=lf submodule update -q --init --recursive --depth 1 -- $parts
if ($LASTEXITCODE -ne 0) { throw "PPSSPP's own parts were not fetched" }

# patches/ppsspp-3decker.patch (README.md says what it does). A checkout with an older copy of the patch is put back first; .tdx-patch records which
$core = Join-Path $Src 'ppsspp'
$patch = Join-Path $here 'patches\ppsspp-3decker.patch'
$stamp = Join-Path $core '.tdx-patch'
# and PPSSPP's own later fixes (README.md, "Later fixes"), on top of it
$fixes = Join-Path $here 'patches\ppsspp-fixes.patch'
# and the count of the pictures the game itself finished (retro_game_frames), for the app's frame rate, last
$frames = Join-Path $here 'patches\ppsspp-frames.patch'
$want = (Get-FileHash $patch -Algorithm SHA256).Hash + '+' + (Get-FileHash $fixes -Algorithm SHA256).Hash + '+' + (Get-FileHash $frames -Algorithm SHA256).Hash
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $core checkout -q -- .
    git -C $core apply --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'the PPSSPP patch does not apply' }
    git -C $core apply --whitespace=nowarn $fixes
    if ($LASTEXITCODE -ne 0) { throw 'PPSSPP''s later fixes do not apply' }
    git -C $core apply --whitespace=nowarn $frames
    if ($LASTEXITCODE -ne 0) { throw 'the PPSSPP frames patch does not apply' }
    Set-Content -Path $stamp -Value $want -Encoding ascii
}

# 1. The core: its own CMake build, arm64-v8a, 16 KB pages, the C++ library inside it, only the libretro entry points exported (exports.map)
$out = Join-Path $Src 'psp-build'
$fwd = { param($x) $x -replace '\\', '/' }
& $cmake -S (& $fwd $core) -B (& $fwd $out) -G Ninja "-DCMAKE_MAKE_PROGRAM=$(& $fwd (Join-Path $sdk 'cmake\3.31.6\bin\ninja.exe'))" `
    "-DCMAKE_TOOLCHAIN_FILE=$(& $fwd (Join-Path $ndk 'build\cmake\android.toolchain.cmake'))" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 `
    -DANDROID_STL=c++_static -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release -DLIBRETRO=ON `
    "-DCMAKE_SHARED_LINKER_FLAGS=-Wl,--version-script=$(& $fwd (Join-Path $here 'exports.map')) -Wl,--gc-sections"
if ($LASTEXITCODE -ne 0) { throw 'the core configure failed' }
& $cmake --build (& $fwd $out) --parallel $Jobs --target ppsspp_libretro
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
$so = Get-ChildItem $out -Recurse -Filter 'libppsspp_libretro_android.so' | Select-Object -First 1
if (-not $so) { throw 'the build made no libppsspp_libretro_android.so' }
$jni = Join-Path $here 'project\psp\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
& (Join-Path $ndk 'toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-strip.exe') --strip-unneeded -o (Join-Path $jni $so.Name) $so.FullName
if ($LASTEXITCODE -ne 0) { throw 'the core was not stripped' }

# 2. What the core reads beside the game (<system folder>/PPSSPP): its tables and words, and fonts of our own. Its fonts, its drawing of letters, its web debugger and
#    its app's pictures stay out (README.md, "Fonts")
$sys = Join-Path $Src 'psp-system'
if (Test-Path $sys) { Remove-Item -Recurse -Force $sys }
New-Item -ItemType Directory -Force (Join-Path $sys 'lang') | Out-Null
foreach ($f in 'compat.ini', 'compatvr.ini', 'langregion.ini', 'knownfuncs.ini') { Copy-Item (Join-Path $core "assets\$f") $sys }
foreach ($l in 'en_US', 'ja_JP', 'fr_FR', 'de_DE', 'es_ES', 'it_IT', 'pt_PT', 'ru_RU', 'nl_NL', 'ko_KR', 'zh_TW', 'zh_CN') { Copy-Item (Join-Path $core "assets\lang\$l.ini") (Join-Path $sys 'lang') }
python -I (Join-Path $here 'fonts\make_fonts.py') (Join-Path $Src 'noto') $sys
if ($LASTEXITCODE -ne 0) { throw 'the fonts were not made' }
python -I (Join-Path $here 'fonts\pack_system.py') $sys (Join-Path $here 'project\psp\assets\psp-system.zip')
if ($LASTEXITCODE -ne 0) { throw 'psp-system.zip was not made' }

if ($CoreOnly) { Get-ChildItem (Join-Path $jni $so.Name), (Join-Path $here 'project\psp\assets\psp-system.zip') | Select-Object Name, Length; return }

# 3. The library, against RadialGamePad (:pad, android/gbalib's module, compile only: the Game Boy's AAR brings it to the APK)
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\psplib\project clean :psp:assembleRelease `"-PpspSrc=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\psp\build\outputs\aar\psp-release.aar') (Join-Path $here 'psp-ppsspp.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
