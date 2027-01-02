# 3DECKER-NX: makes android/n64lib's two AARs (README.md, "Building") from source: mupen64plus-next without GLideN64 and without Angrylion, and LibretroDroid with
# the Vulkan bridge (patches/libretrodroid-vulkan.patch). Nothing prebuilt is downloaded: each project is cloned from its official repository at the commit
# README.md pins (checked after the clone) and built with the NDK (ndk-build for the core, LibretroDroid's CMake) and the app's Gradle.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358 and CMake 3.31.6, Git for Windows on the path (its tr and awk too).
#   -Src   a folder for the checkouts, outside the repository (cloned there when missing; an existing checkout is checked against the pins)
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-n64-src')
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'ANDROID_HOME is not set' }
$ndk = Join-Path $sdk 'ndk\28.2.13676358'
if (-not (Test-Path $ndk)) { throw "missing $ndk (SDK Manager: NDK 28.2.13676358)" }

# The pinned upstream commits (README.md's table says the same)
$pins = @(
    @{ Dir = 'mupen64plus-libretro-nx'; Url = 'https://github.com/libretro/mupen64plus-libretro-nx.git'; Tag = $null; Commit = '8623e490a8773fcb6c10f424cebbdb0ac44e88ea' },
    @{ Dir = 'LibretroDroid'; Url = 'https://github.com/Swordfish90/LibretroDroid.git'; Tag = '0.14.0'; Commit = '8835c3098514390a271e36983957f7bb5f40abf1' },
    @{ Dir = 'RadialGamePad'; Url = 'https://github.com/Swordfish90/RadialGamePad.git'; Tag = '2.0.0'; Commit = 'aed3bc77661ce400f580013571840332ca5f4a22' }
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
        if ($p.Tag) {
            git -c core.autocrlf=false -c advice.detachedHead=false clone --depth 1 --branch $p.Tag $p.Url $d
        } else {
            git -c core.autocrlf=false init -q $d
            git -C $d remote add origin $p.Url
            git -C $d -c core.autocrlf=false fetch -q --depth 1 origin $p.Commit
            git -C $d -c core.autocrlf=false -c advice.detachedHead=false checkout -q FETCH_HEAD
        }
        if ($LASTEXITCODE -ne 0) { throw "clone of $($p.Url) failed" }
        git -C $d config core.autocrlf false
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit)" }
}
$lrd = Join-Path $Src 'LibretroDroid'
git -C $lrd -c core.autocrlf=false submodule update --init --depth 1
if ($LASTEXITCODE -ne 0) { throw 'LibretroDroid submodules failed' }
foreach ($k in $subPins.Keys) {
    $h = (git -C (Join-Path $lrd $k) rev-parse HEAD).Trim()
    if ($h -ne $subPins[$k]) { throw "LibretroDroid's $k is at $h, not the pinned $($subPins[$k])" }
}

# 1. LibretroDroid's Vulkan bridge: the patch, applied to the pinned files (a checkout with an older copy of it is put back first; .tdx-patch records which)
$patch = Join-Path $here 'patches\libretrodroid-vulkan.patch'
$stamp = Join-Path $lrd '.tdx-patch'
# and the screen modes of the Picture settings, Stretch and Fill (gbalib's patches/libretrodroid-picture.patch), on top of it
$picture = (Join-Path $here '..\gbalib\patches\libretrodroid-picture.patch')
# and one descriptor of a disc opened by documents closed once, not twice (gbalib's patches/libretrodroid-vfs-close.patch)
$vfs = (Join-Path $here '..\gbalib\patches\libretrodroid-vfs-close.patch')
# and three more looks of the Picture settings' filters (gbalib's patches/libretrodroid-looks.patch), on top of them
$looks = (Join-Path $here '..\gbalib\patches\libretrodroid-looks.patch')
# and the count of the pictures the game itself finished, for the app's frame rate (gbalib's patches/libretrodroid-frames.patch)
$frames = (Join-Path $here '..\gbalib\patches\libretrodroid-frames.patch')
# and how loud the sound was, in the log, only for tests that ask for it (gbalib's patches/libretrodroid-sound.patch), last
$sound = (Join-Path $here '..\gbalib\patches\libretrodroid-sound.patch')
$want = ((Get-FileHash $patch -Algorithm SHA256).Hash + '+' + (Get-FileHash $picture -Algorithm SHA256).Hash + '+' + (Get-FileHash $vfs -Algorithm SHA256).Hash + '+' + (Get-FileHash $looks -Algorithm SHA256).Hash + '+' + (Get-FileHash $frames -Algorithm SHA256).Hash + '+' + (Get-FileHash $sound -Algorithm SHA256).Hash)
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $lrd checkout -q -- .
    $vk = Join-Path $lrd 'libretrodroid\src\main\cpp\vulkan'
    if (Test-Path $vk) { Remove-Item -Recurse -Force $vk }
    git -C $lrd apply --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'the LibretroDroid Vulkan patch does not apply' }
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

# 2. The core: ndk-build with jni/Android.mk (the upstream source list without GLideN64 and Angrylion), arm64-v8a, 16 KB pages
$m64 = Join-Path $Src 'mupen64plus-libretro-nx'
$out = Join-Path $Src 'n64-build'
$gitUsr = Join-Path (Split-Path (Split-Path (Split-Path (git --exec-path)))) 'usr\bin'
if (-not (Test-Path (Join-Path $gitUsr 'awk.exe'))) { $gitUsr = 'C:\Program Files\Git\usr\bin' }
$strings = Join-Path $ndk 'toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-strings.exe'
$fwd = { param($x) $x -replace '\\', '/' }
& (Join-Path $ndk 'ndk-build.cmd') "NDK_PROJECT_PATH=$(& $fwd $out)" "APP_BUILD_SCRIPT=$(& $fwd (Join-Path $here 'jni\Android.mk'))" `
    "NDK_APPLICATION_MK=$(& $fwd (Join-Path $here 'jni\Application.mk'))" "N64_SRC=$(& $fwd $m64)" "N64_STRINGS=$(& $fwd $strings)" `
    "N64_TR=$(& $fwd (Join-Path $gitUsr 'tr.exe'))" "N64_AWK=$(& $fwd (Join-Path $gitUsr 'awk.exe'))" "-j$([Environment]::ProcessorCount)"
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
$jni = Join-Path $here 'project\n64\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
Copy-Item (Join-Path $out 'libs\arm64-v8a\libmupen64plus_next_libretro_android.so') $jni -Force

# 3. LibretroDroid (gbalib's :retro module on the patched checkout), RadialGamePad (:pad) and the app's Nintendo 64 library (:n64), with the app's Gradle
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\n64lib\project clean assembleRelease `"-Pn64Src=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here '..\gbalib\project\retro\build\outputs\aar\retro-release.aar') (Join-Path $here 'libretrodroid-vulkan.aar') -Force
Copy-Item (Join-Path $here 'project\n64\build\outputs\aar\n64-release.aar') (Join-Path $here 'n64-mupen64plus.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
