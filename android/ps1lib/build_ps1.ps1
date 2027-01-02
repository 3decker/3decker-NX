# 3DECKER-NX: makes android/ps1lib's AAR (README.md, "Making the AAR") from source: ps1-swanstation.aar (the SwanStation libretro core and the app's bridge to the
# PlayStation's on-screen buttons). Nothing prebuilt is downloaded: each project is fetched from its official repository at the commit README.md pins (checked after
# the fetch) and the core is built with its own CMake files and the NDK.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358 and CMake 3.31.6, and Git on the path. The game screen is the Game Boy's: an APK
# also needs android/gbalib's AARs (build_gba.ps1).
#   -Src    a folder for the checkouts and the build, outside the repository (fetched there when missing; an existing checkout is checked against the pins)
#   -Jobs   how many files are compiled at a time
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-ps1-src'),
    [int]$Jobs = 4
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
    @{ Dir = 'swanstation'; Url = 'https://github.com/libretro/swanstation.git'; Commit = 'c79458aa0b1ec2b19705e4d1f2a9971db9b2590e' },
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
        git -C $d fetch -q --depth 1 $p.Url $p.Commit
        if ($LASTEXITCODE -ne 0) { throw "fetch of $($p.Commit) from $($p.Url) failed" }
        git -C $d -c advice.detachedHead=false checkout -q FETCH_HEAD
        if ($LASTEXITCODE -ne 0) { throw "checkout of $($p.Commit) in $d failed" }
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit)" }
}

# patches/swanstation-3decker.patch (README.md says what it does). A checkout with an older copy of the patch is put back first; .tdx-patch records which
$sw = Join-Path $Src 'swanstation'
$patch = Join-Path $here 'patches\swanstation-3decker.patch'
$stamp = Join-Path $sw '.tdx-patch'
# and SwanStation's own later fixes (README.md, "Later fixes"), on top of it
$fixes = Join-Path $here 'patches\swanstation-fixes.patch'
# and the count of the pictures the game itself finished (retro_game_frames), for the app's frame rate, last
$frames = Join-Path $here 'patches\swanstation-frames.patch'
$want = (Get-FileHash $patch -Algorithm SHA256).Hash + '+' + (Get-FileHash $fixes -Algorithm SHA256).Hash + '+' + (Get-FileHash $frames -Algorithm SHA256).Hash
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $sw checkout -q -- .
    git -C $sw apply --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'the SwanStation patch does not apply' }
    git -C $sw apply --whitespace=nowarn $fixes
    if ($LASTEXITCODE -ne 0) { throw 'SwanStation''s later fixes do not apply' }
    git -C $sw apply --whitespace=nowarn $frames
    if ($LASTEXITCODE -ne 0) { throw 'the SwanStation frames patch does not apply' }
    Set-Content -Path $stamp -Value $want -Encoding ascii
}

# 1. The core: its own CMake build, arm64-v8a, 16 KB pages, the C++ library inside it, only the libretro entry points exported (exports.map)
$out = Join-Path $Src 'ps1-build'
$fwd = { param($x) $x -replace '\\', '/' }
& $cmake -S (& $fwd $sw) -B (& $fwd $out) -G Ninja "-DCMAKE_MAKE_PROGRAM=$(& $fwd (Join-Path $sdk 'cmake\3.31.6\bin\ninja.exe'))" `
    "-DCMAKE_TOOLCHAIN_FILE=$(& $fwd (Join-Path $ndk 'build\cmake\android.toolchain.cmake'))" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 `
    -DANDROID_STL=c++_static -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release `
    "-DCMAKE_SHARED_LINKER_FLAGS=-Wl,--version-script=$(& $fwd (Join-Path $here 'exports.map')) -Wl,--gc-sections"
if ($LASTEXITCODE -ne 0) { throw 'the core configure failed' }
& $cmake --build (& $fwd $out) --parallel $Jobs
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
$so = Get-ChildItem $out -Recurse -Filter 'libswanstation_libretro_android.so' | Select-Object -First 1
if (-not $so) { throw 'the build made no libswanstation_libretro_android.so' }
$jni = Join-Path $here 'project\ps1\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
& (Join-Path $ndk 'toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-strip.exe') --strip-unneeded -o (Join-Path $jni $so.Name) $so.FullName
if ($LASTEXITCODE -ne 0) { throw 'the core was not stripped' }

# 2. The library, against RadialGamePad (:pad, android/gbalib's module, compile only: the Game Boy's AAR brings it to the APK)
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\ps1lib\project clean :ps1:assembleRelease `"-Pps1Src=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\ps1\build\outputs\aar\ps1-release.aar') (Join-Path $here 'ps1-swanstation.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
