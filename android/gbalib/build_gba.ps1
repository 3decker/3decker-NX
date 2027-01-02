# 3DECKER-NX: makes android/gbalib's three AARs (README.md, "Making the AARs") from source: the mGBA libretro core, LibretroDroid, RadialGamePad and the
# app's bridge. Nothing prebuilt is downloaded: each project is cloned from its official repository at the commit README.md pins (checked after the clone),
# and built with its own build files (mGBA's CMake, LibretroDroid's CMake for its native part) through the NDK and the app's Gradle.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358 and CMake 3.31.6, Git on the path.
#   -Src   a folder for the checkouts, outside the repository (cloned there when missing; an existing checkout is checked against the pins)
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-gba-src')
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'ANDROID_HOME is not set' }
$ndk = Join-Path $sdk 'ndk\28.2.13676358'
$cmakeBin = Join-Path $sdk 'cmake\3.31.6\bin'
foreach ($p in $ndk, $cmakeBin) { if (-not (Test-Path $p)) { throw "missing $p (SDK Manager: NDK 28.2.13676358, CMake 3.31.6)" } }

# The pinned upstream commits (README.md's table says the same)
$pins = @(
    @{ Dir = 'LibretroDroid'; Url = 'https://github.com/Swordfish90/LibretroDroid.git'; Tag = '0.14.0'; Commit = '8835c3098514390a271e36983957f7bb5f40abf1' },
    @{ Dir = 'RadialGamePad'; Url = 'https://github.com/Swordfish90/RadialGamePad.git'; Tag = '2.0.0'; Commit = 'aed3bc77661ce400f580013571840332ca5f4a22' },
    @{ Dir = 'mgba'; Url = 'https://github.com/mgba-emu/mgba.git'; Tag = '0.10.5'; Commit = '26b7884bc25a5933960f3cdcd98bac1ae14d42e2' }
)
$subPins = @{
    'libretrodroid/src/main/cpp/oboe' = 'b15f5e39c01a7ada306d959e5129620b145fb8b4'
    'libretrodroid/src/main/cpp/libretro/libretro-common' = 'b0c348ea5543c4d7fb0bc479258aa6988b20c0c9'
}

New-Item -ItemType Directory -Force $Src | Out-Null
foreach ($p in $pins) {
    $d = Join-Path $Src $p.Dir
    if (-not (Test-Path $d)) {
        # LF checkouts: the LibretroDroid patch is made against LF files
        git -c core.autocrlf=false -c advice.detachedHead=false clone --depth 1 --branch $p.Tag $p.Url $d
        if ($LASTEXITCODE -ne 0) { throw "clone of $($p.Url) failed" }
        git -C $d config core.autocrlf false
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit) ($($p.Tag))" }
}
$lrd = Join-Path $Src 'LibretroDroid'
git -C $lrd submodule update --init --depth 1
if ($LASTEXITCODE -ne 0) { throw 'LibretroDroid submodules failed' }
foreach ($k in $subPins.Keys) {
    $h = (git -C (Join-Path $lrd $k) rev-parse HEAD).Trim()
    if ($h -ne $subPins[$k]) { throw "LibretroDroid's $k is at $h, not the pinned $($subPins[$k])" }
}

# LibretroDroid's SRAM and state calls do nothing once the core is gone (patches/libretrodroid-sram-guard.patch, the same guard android/n64lib's Vulkan patch
# carries): a save asked for after GLRetroView ended the session returned a freed core's memory (SIGSEGV in serializeSRAM). A checkout with an older copy of
# the patch is put back first; .tdx-patch records which
$patch = Join-Path $here 'patches\libretrodroid-sram-guard.patch'
$stamp = Join-Path $lrd '.tdx-patch'
# and the screen modes of the Picture settings, Stretch and Fill (gbalib's patches/libretrodroid-picture.patch), on top of it
$picture = (Join-Path $here 'patches\libretrodroid-picture.patch')
# and one descriptor of a disc opened by documents closed once, not twice (gbalib's patches/libretrodroid-vfs-close.patch)
$vfs = (Join-Path $here 'patches\libretrodroid-vfs-close.patch')
# and three more looks of the Picture settings' filters (gbalib's patches/libretrodroid-looks.patch), on top of them
$looks = (Join-Path $here 'patches\libretrodroid-looks.patch')
# and the count of the pictures the game itself finished, for the app's frame rate (gbalib's patches/libretrodroid-frames.patch)
$frames = (Join-Path $here 'patches\libretrodroid-frames.patch')
# and how loud the sound was, in the log, only for tests that ask for it (gbalib's patches/libretrodroid-sound.patch), last
$sound = (Join-Path $here 'patches\libretrodroid-sound.patch')
$want = ((Get-FileHash $patch -Algorithm SHA256).Hash + '+' + (Get-FileHash $picture -Algorithm SHA256).Hash + '+' + (Get-FileHash $vfs -Algorithm SHA256).Hash + '+' + (Get-FileHash $looks -Algorithm SHA256).Hash + '+' + (Get-FileHash $frames -Algorithm SHA256).Hash + '+' + (Get-FileHash $sound -Algorithm SHA256).Hash)
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $lrd checkout -q -- .
    git -C $lrd apply --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'the LibretroDroid guard patch does not apply' }
    git -C $lrd apply --whitespace=nowarn $picture
    if ($LASTEXITCODE -ne 0) { throw 'the LibretroDroid picture patch does not apply' }
    git -C $lrd apply --whitespace=nowarn $vfs
    if ($LASTEXITCODE -ne 0) { throw 'the LibretroDroid file close patch does not apply' }
    git -C $lrd apply --whitespace=nowarn $looks
    if ($LASTEXITCODE -ne 0) { throw 'the LibretroDroid looks patch does not apply' }
    git -C $lrd apply --whitespace=nowarn $frames
    if ($LASTEXITCODE -ne 0) { throw 'the LibretroDroid frames patch does not apply' }
    git -C $lrd apply --whitespace=nowarn $sound
    if ($LASTEXITCODE -ne 0) { throw 'the LibretroDroid sound patch does not apply' }
    Set-Content -Path $stamp -Value $want -Encoding ascii
}

# 1. The mGBA libretro core, mGBA's own CMake (BUILD_LIBRETRO), arm64-v8a, 16 KB pages, no external dependencies
$mb = Join-Path $Src 'mgba-build'
New-Item -ItemType Directory -Force $mb | Out-Null
& "$cmakeBin\cmake.exe" -S (Join-Path $Src 'mgba') -B $mb -G Ninja "-DCMAKE_MAKE_PROGRAM=$cmakeBin\ninja.exe" `
    "-DCMAKE_TOOLCHAIN_FILE=$ndk\build\cmake\android.toolchain.cmake" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=none `
    -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release -DBUILD_LIBRETRO=ON -DDISABLE_DEPS=ON -DBUILD_QT=OFF -DBUILD_SDL=OFF `
    -DBUILD_SHARED=OFF -DBUILD_STATIC=OFF -DSKIP_LIBRARY=ON -DBUILD_GL=OFF -DBUILD_GLES2=OFF -DBUILD_GLES3=OFF -DUSE_GDB_STUB=OFF -DUSE_DEBUGGERS=OFF `
    -DENABLE_SCRIPTING=OFF -DUSE_EDITLINE=OFF
if ($LASTEXITCODE -ne 0) { throw 'mGBA configure failed' }
& "$cmakeBin\ninja.exe" -C $mb mgba_libretro
if ($LASTEXITCODE -ne 0) { throw 'mGBA build failed' }
$jni = Join-Path $here 'project\gba\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
Copy-Item (Join-Path $mb 'mgba_libretro.so') (Join-Path $jni 'libmgba_libretro_android.so') -Force

# 2. LibretroDroid (:retro), RadialGamePad (:pad) and the bridge (:gba), with the app's Gradle
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\gbalib\project clean assembleRelease `"-PgbaSrc=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\retro\build\outputs\aar\retro-release.aar') (Join-Path $here 'libretrodroid.aar') -Force
Copy-Item (Join-Path $here 'project\pad\build\outputs\aar\pad-release.aar') (Join-Path $here 'radialgamepad.aar') -Force
Copy-Item (Join-Path $here 'project\gba\build\outputs\aar\gba-release.aar') (Join-Path $here 'gba-mgba.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
