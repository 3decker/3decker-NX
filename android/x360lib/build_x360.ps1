# 3DECKER-NX: makes android/x360lib's AAR (README.md, "Making the AAR") from source: x360-xenia.aar (the Xenia Edge libretro core and the app's bridge to its
# on-screen buttons). Each project is fetched from its official repository at the commit pinned here or recorded by it (git checks them) and built with the NDK.
# One prebuilt tool runs on this computer and nothing of it goes in the app: Slang's compiler, from its project's own release, checked by its SHA-256.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 29 (-Ndk; the other consoles' 28 lacks std::atomic_ref) and CMake 3.31.6, Git and Python 3, and a C++20 compiler for this computer (-HostCxx: clang++
# of LLVM-MinGW, or any other CMake takes). The game screen is the Game Boy's with android/n64lib's LibretroDroid (Vulkan), and android/ps1lib's buttons.
#   -Src    a folder for the checkouts and the build, outside the repository and with a short path
#   -Jobs   how many files are compiled at a time
#   -FetchOnly  stops once the sources are there; -HostOnly after the shader tool; -CoreOnly before Gradle; -AarOnly packs the core built before
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-x360-src'),
    [int]$Jobs = 3,
    [string]$Ndk = '29.0.14206865',
    [string]$HostCxx = 'clang++',
    [switch]$FetchOnly,
    [switch]$HostOnly,
    [switch]$CoreOnly,
    [switch]$AarOnly
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'ANDROID_HOME is not set' }
$ndkDir = Join-Path $sdk "ndk\$Ndk"
$cmake = Join-Path $sdk 'cmake\3.31.6\bin\cmake.exe'
$ninja = Join-Path $sdk 'cmake\3.31.6\bin\ninja.exe'
if (-not (Test-Path $cmake)) { throw "missing $cmake (SDK Manager: CMake 3.31.6)" }
if (-not (Test-Path $ndkDir)) { throw "missing $ndkDir (SDK Manager: NDK $Ndk)" }

# The pinned commits (README.md's table says the same). The core's dependencies are git submodules: its commit records theirs
$url = 'https://github.com/WizzardSK/xenia-libretro.git'
$commit = '5c464e0430cbfb915adc8f8c8a2a6e8361fb9d31'
$slang = @{ Version = '2026.8'; Sha256 = '7a3ffcbd267dbddb4818f68ade13da37e2d394dd305c7276fef964933388f184' }
# Not fetched: for other systems or other targets
$left = 'mesa', 'MoltenVK', 'SPIRV-Cross', 'DirectX-Headers', 'DirectXShaderCompiler', 'libusb'

New-Item -ItemType Directory -Force $Src | Out-Null
$Src = (Resolve-Path $Src).Path
# The on-screen gamepad's library, the commit every console's bridge is made with (android/gbalib/README.md), only to compile against
$pad = Join-Path $Src 'RadialGamePad'
$padCommit = 'aed3bc77661ce400f580013571840332ca5f4a22'
if (-not (Test-Path $pad)) {
    git init -q $pad
    git -C $pad config core.autocrlf false
    git -C $pad fetch -q --depth 1 https://github.com/Swordfish90/RadialGamePad.git $padCommit
    if ($LASTEXITCODE -ne 0) { throw 'RadialGamePad was not fetched' }
    git -C $pad -c advice.detachedHead=false checkout -q FETCH_HEAD
}
if ((git -C $pad rev-parse HEAD).Trim() -ne $padCommit) { throw "$pad is not at the pinned $padCommit" }
if (-not $AarOnly) {
$core = Join-Path $Src 'xenia-libretro'
if (-not (Test-Path (Join-Path $core '.git'))) {
    git init -q $core
    git -C $core config core.autocrlf false
    git -C $core config core.eol lf
    git -C $core config core.longpaths true
    git -C $core fetch -q --depth 1 $url $commit
    if ($LASTEXITCODE -ne 0) { throw "fetch of $commit from $url failed" }
    git -C $core -c advice.detachedHead=false checkout -q FETCH_HEAD
}
$head = (git -C $core rev-parse HEAD).Trim()
if ($head -ne $commit) { throw "$core is at $head, not the pinned $commit" }
$subs = @(git -C $core config -f .gitmodules --get-regexp '\.path$' | ForEach-Object { ($_ -split ' ', 2)[1] } | Where-Object { $left -notcontains ($_ -split '/')[-1] })
git -C $core -c core.autocrlf=false submodule update -q --init --depth 1 -- $subs
if ($LASTEXITCODE -ne 0) { throw 'the submodules were not fetched' }

$slangDir = Join-Path $Src "slang-$($slang.Version)"
if (-not (Test-Path (Join-Path $slangDir 'bin\slangc.exe'))) {
    $zip = Join-Path $Src 'slang.zip'
    if (-not (Test-Path $zip)) {
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -UseBasicParsing "https://github.com/shader-slang/slang/releases/download/v$($slang.Version)/slang-$($slang.Version)-windows-x86_64.zip" -OutFile $zip
    }
    if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $slang.Sha256) { throw "$zip is not the pinned Slang $($slang.Version)" }
    Expand-Archive $zip $slangDir -Force
}

# patches/x360-3decker.patch (README.md says what it does). A checkout with an older copy of it is put back first; .tdx-patch records which
$patch = Join-Path $here 'patches\x360-3decker.patch'
$stamp = Join-Path $core '.tdx-patch'
$want = (Get-FileHash $patch -Algorithm SHA256).Hash
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $core checkout -q -- .
    git -C $core apply --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'the patch does not apply' }
    Set-Content -Path $stamp -Value $want -Encoding ascii
}
if ($FetchOnly) { return }

# 1. The shader tool, for this computer (host/CMakeLists.txt)
$fwd = { param($x) $x -replace '\\', '/' }
$host1 = Join-Path $Src 'b\host'
$tool = Join-Path $host1 'xenia-shader-cc.exe'
if (-not (Test-Path $tool)) {
    $cxx = (Get-Command $HostCxx -ErrorAction Stop).Source
    $cc = $cxx -replace 'clang\+\+(\.exe)?$', 'clang$1' -replace 'g\+\+(\.exe)?$', 'gcc$1'
    & $cmake -S (& $fwd (Join-Path $here 'host')) -B (& $fwd $host1) -G Ninja "-DCMAKE_MAKE_PROGRAM=$(& $fwd $ninja)" "-DCMAKE_C_COMPILER=$(& $fwd $cc)" "-DCMAKE_CXX_COMPILER=$(& $fwd $cxx)" `
        -DCMAKE_BUILD_TYPE=Release "-DXENIA=$(& $fwd $core)"
    if ($LASTEXITCODE -ne 0) { throw 'the shader tool was not configured' }
    & $cmake --build (& $fwd $host1) --parallel $Jobs --target xenia-shader-cc
    if ($LASTEXITCODE -ne 0) { throw 'the shader tool was not built' }
}
if ($HostOnly) { return }

# 2. The core: its own CMake build, arm64-v8a, 16 KB pages, the C++ library inside it, only the libretro entry points visible
$out = Join-Path $Src "b\core-$Ndk"
New-Item -ItemType Directory -Force $out | Out-Null
$env:PATH = "$(Split-Path $ninja);$env:PATH"   # its CMake files run CMake again for two libraries, which looks for ninja there
$env:SLANGC_PATH = & $fwd (Join-Path $slangDir 'bin\slangc.exe')
# version.h, which Xenia's own script writes into the build folder (that script wants Visual Studio on Windows)
$version = (Get-Content (Join-Path $core 'upstream.version') -TotalCount 1).Trim()
$lines = '#pragma once', '#define XE_BUILD_BRANCH "3decker-NX"', "#define XE_BUILD_COMMIT `"$commit`"", "#define XE_BUILD_COMMIT_SHORT `"$($commit.Substring(0, 7))`"", '#define XE_BUILD_DATE __DATE__', "#define XE_BUILD_VERSION `"$version`""
$vh = Join-Path $out 'version.h'
$text = ($lines -join "`n") + "`n"
if (-not (Test-Path $vh) -or [IO.File]::ReadAllText($vh) -ne $text) { [IO.File]::WriteAllText($vh, $text) }
& $cmake -S (& $fwd $core) -B (& $fwd $out) -G Ninja "-DCMAKE_MAKE_PROGRAM=$(& $fwd $ninja)" "-DCMAKE_TOOLCHAIN_FILE=$(& $fwd (Join-Path $ndkDir 'build\cmake\android.toolchain.cmake'))" `
    -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_static -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release -DXENIA_ENABLE_LTO=OFF `
    "-DXENIA_HOST_SHADER_CC=$(& $fwd $tool)"
if ($LASTEXITCODE -ne 0) { throw 'the core configure failed' }
& $cmake --build (& $fwd $out) --parallel $Jobs --target xenia-libretro -- -k 30   # every error of a new toolchain at once
if ($LASTEXITCODE -ne 0) { throw 'the core build failed' }
$so = Get-ChildItem $out -Recurse -Filter '*xenia_edge_libretro_android.so' | Select-Object -First 1
if (-not $so) { throw 'the build made no xenia_edge_libretro_android.so' }
$jni = Join-Path $here 'project\x360\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
& (Join-Path $ndkDir 'toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-strip.exe') --strip-unneeded -o (Join-Path $jni 'libxenia_edge_libretro_android.so') $so.FullName
if ($LASTEXITCODE -ne 0) { throw 'the core was not stripped' }
if ($CoreOnly) { Get-ChildItem $jni | Select-Object Name, Length; return }

}

# 3. The AAR
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\x360lib\project clean :x360:assembleRelease `"-Px360Src=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\x360\build\outputs\aar\x360-release.aar') (Join-Path $here 'x360-xenia.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
