# 3DECKER-NX: makes the Switch 2 module (android/s2lib/src/main) from the vendored Asterwake source in s2/ (README.md, "Making the module").
# Needs: JAVA_HOME, the Android SDK and NDK 28.2.13676358 (local.properties' sdk.dir in s2/android/app), Rust's cargo with the aarch64-linux-android target,
# Git and Python 3 on the path.
#   -Stage      Asterwake's packer stage: lib/ (its release APK's libraries) and python/ (its assets/pack/python.zip)
#   -PythonAndroid   the official python-3.14.x-aarch64-linux-android prefix (include/python3.14, lib/libpython3.14.so)
param(
    [Parameter(Mandatory = $true)][string]$Stage,
    [Parameter(Mandatory = $true)][string]$PythonAndroid,
    [string]$Games = '',   # -PnxGames for Asterwake's build; empty: its gradle.properties list
    [string]$Thor = '',   # a folder with Asterwake's Turnip zips (turnip.zip, turnip-oq.zip, turnip-r3.zip; its build.gradle checks their SHA-256): bundled for the Switch 2 driver picker
    [switch]$NoThor   # a module without them on purpose: Switch 2 games then start on the phone's own driver (Qualcomm's crashes Mario Kart World on the Adreno 750)
)
$ErrorActionPreference = 'Stop'
if (-not $Thor -and -not $NoThor) { throw '-Thor <folder with turnip.zip> is required (or -NoThor): a module without the bundled Turnip leaves Switch 2 games on the phone''s own driver' }
if ($Thor -and -not (Test-Path "$Thor\turnip.zip")) { throw "no turnip.zip in $Thor" }
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$aw = "$repo\s2\android\app"
$work = "$repo\android\s2lib\build"
New-Item -ItemType Directory -Force $work | Out-Null

# 1. Asterwake's app, player behaviour (no test switches)
Push-Location $aw
try {
    $gargs = @('apk', '-PnxPlay=true', "-PnxPackStage=$Stage", '--console=plain')
    if ($Games) { $gargs += "-PnxGames=$Games" }
    if ($Thor) {   # 3DECKER-NX: the Turnip builds Asterwake's release bundles; without them its games have only the phone's own driver
        $gargs += "-PnxThorDriver=$Thor\turnip.zip"
        if (Test-Path "$Thor\turnip-oq.zip") { $gargs += "-PnxThorDriverOq=$Thor\turnip-oq.zip" }
        if (Test-Path "$Thor\turnip-r3.zip") { $gargs += "-PnxThorDriverR3=$Thor\turnip-r3.zip" }
    }
    & .\gradlew.bat @gargs
    if ($LASTEXITCODE -ne 0) { throw "Asterwake's build failed ($LASTEXITCODE)" }
} finally { Pop-Location }

# 2. its packer's JNI library under its own name
$sdk = ((Get-Content "$aw\local.properties" | Where-Object { $_ -match '^sdk\.dir=' }) -replace '^sdk\.dir=', '') -replace '\\\\', '\' -replace '\\:', ':'
$clang = "$sdk\ndk\28.2.13676358\toolchains\llvm\prebuilt\windows-x86_64\bin\clang.exe"
& $clang --target=aarch64-linux-android31 -shared -fPIC -O2 -Wall "-I$PythonAndroid\include\python3.14" -o "$work\libnxpack_s2.so" `
    "$repo\s2\android\ondevice\dm_pack.c" "$PythonAndroid\lib\libpython3.14.so" '-Wl,-z,max-page-size=16384' '-Wl,-soname,libnxpack_s2.so'
if ($LASTEXITCODE -ne 0) { throw "libnxpack_s2.so did not build ($LASTEXITCODE)" }

# 3. the module
& python "$PSScriptRoot\import_s2.py" "$repo\s2" "$aw\out\nxnative-android-play.apk" `
    "$aw\build\generated\source\buildConfig\release\dev\nxnative\android\BuildConfig.java" "$work\libnxpack_s2.so" "$repo\android\s2lib\src\main"
if ($LASTEXITCODE -ne 0) { throw "import_s2.py failed ($LASTEXITCODE)" }
Write-Host "Switch 2 module ready: build 3decker-NX as always"
