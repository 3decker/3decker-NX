# 3DECKER-NX: makes android/smalllib's AAR (README.md, "Making the AAR") from source: small-consoles.aar, with one libretro core per small console and the app's
# bridge to their on-screen buttons. Nothing prebuilt is downloaded: each project is fetched from its official repository at the commit README.md pins (checked
# after the fetch) and built with the NDK (ndk-build, jni/Android.mk) and the app's Gradle.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358, Git on the path. The game screen is the Game Boy's: an APK also needs
# android/gbalib's AARs (build_gba.ps1).
#   -Src       a folder for the checkouts and the build, outside the repository (fetched there when missing; an existing checkout is checked against the pins)
#   -Jobs      how many files are compiled at a time
#   -CoresOnly stops after the cores (the .so files), before Gradle
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-small-src'),
    [int]$Jobs = [Environment]::ProcessorCount,
    [switch]$CoresOnly
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'ANDROID_HOME is not set' }
$ndk = Join-Path $sdk 'ndk\28.2.13676358'
if (-not (Test-Path $ndk)) { throw "missing $ndk (SDK Manager: NDK 28.2.13676358)" }

# The pinned upstream commits (README.md's table says the same). Lib: the core's module in jni/Android.mk
$pins = @(
    @{ Dir = 'wswan'; Url = 'https://github.com/libretro/beetle-wswan-libretro.git'; Commit = '77d26500ac23f7d30ecfd4014a9ce2bdcbe67963'; Lib = 'mednafen_wswan' },
    @{ Dir = 'ngp'; Url = 'https://github.com/libretro/beetle-ngp-libretro.git'; Commit = 'a50d5ac288a81f2104ddf43195a4efdd15c72227'; Lib = 'mednafen_ngp' },
    @{ Dir = 'handy'; Url = 'https://github.com/libretro/libretro-handy.git'; Commit = 'bc55d462f0b2d6b073ea93dc552ebd73cec60fd1'; Lib = 'handy' },
    @{ Dir = 'pcefast'; Url = 'https://github.com/libretro/beetle-pce-fast-libretro.git'; Commit = '2e08e70fdb558ad865b738d48ffab5b03c4716e7'; Lib = 'mednafen_pce_fast' },
    @{ Dir = 'RadialGamePad'; Url = 'https://github.com/Swordfish90/RadialGamePad.git'; Commit = 'aed3bc77661ce400f580013571840332ca5f4a22' }
)
New-Item -ItemType Directory -Force $Src | Out-Null
$Src = (Resolve-Path $Src).Path
foreach ($p in $pins) {
    $d = Join-Path $Src $p.Dir
    if (-not (Test-Path $d)) {
        # a commit is fetched by itself; LF checkouts: the patches are made against LF files
        git init -q $d
        if ($LASTEXITCODE -ne 0) { throw "git init $d failed" }
        git -C $d config core.autocrlf false
        git -C $d fetch -q --depth 1 $p.Url $p.Commit
        if ($LASTEXITCODE -ne 0) { throw "fetch of $($p.Commit) from $($p.Url) failed" }
        git -C $d -c advice.detachedHead=false checkout -q FETCH_HEAD
        if ($LASTEXITCODE -ne 0) { throw "checkout of $($p.Commit) in $d failed" }
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit)" }

    # patches/<core>.patch (README.md says what each one changes). A checkout with an older copy of it is put back first; .tdx-patch records which
    $patch = Join-Path $here "patches\$($p.Dir).patch"
    if (Test-Path $patch) {
        $stamp = Join-Path $d '.tdx-patch'
        $want = (Get-FileHash $patch -Algorithm SHA256).Hash
        if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
            git -C $d checkout -q -- .
            git -C $d apply --whitespace=nowarn $patch
            if ($LASTEXITCODE -ne 0) { throw "$($p.Dir).patch does not apply" }
            Set-Content -Path $stamp -Value $want -Encoding ascii
        }
    }
}

# 1. The cores: ndk-build with jni/Android.mk, arm64-v8a, 16 KB pages
$out = Join-Path $Src 'small-build'
# src/lynxdec.cpp takes the Lynx's public modulus from Handy's own file, which is not built (README.md)
$mod = [regex]::Match((Get-Content (Join-Path $Src 'handy\lynx\lynxdec.cpp') -Raw), 'lynx_public_mod\[CHUNK_LENGTH\] = \{([^}]*)\}')
if (-not $mod.Success) { throw 'no lynx_public_mod in handy\lynx\lynxdec.cpp' }
New-Item -ItemType Directory -Force (Join-Path $out 'gen') | Out-Null
[IO.File]::WriteAllText((Join-Path $out 'gen\lynx_public_mod.inc'), $mod.Groups[1].Value)
$fwd = { param($x) $x -replace '\\', '/' }
& (Join-Path $ndk 'ndk-build.cmd') "NDK_PROJECT_PATH=$(& $fwd $out)" "APP_BUILD_SCRIPT=$(& $fwd (Join-Path $here 'jni\Android.mk'))" `
    "NDK_APPLICATION_MK=$(& $fwd (Join-Path $here 'jni\Application.mk'))" "SMALL_SRC=$(& $fwd $Src)" "-j$Jobs"
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
$jni = Join-Path $here 'project\small\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
Remove-Item (Join-Path $jni '*.so') -Force
foreach ($p in $pins | Where-Object { $_.Lib }) { Copy-Item (Join-Path $out "libs\arm64-v8a\lib$($p.Lib)_libretro_android.so") $jni -Force }
Get-ChildItem $jni | Select-Object Name, Length
if ($CoresOnly) { return }

# 2. The library, against RadialGamePad (:pad, android/gbalib's module, compile only: the Game Boy's AAR brings it to the APK)
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\smalllib\project clean :small:assembleRelease `"-PsmallSrc=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\small\build\outputs\aar\small-release.aar') (Join-Path $here 'small-consoles.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
