# 3DECKER-NX: makes android/ndslib/nds-melonds.aar (README.md, "Making the AAR") from source: the melonDS DS libretro core and the app's bridge to its
# on-screen buttons. Nothing prebuilt is downloaded: melonDS DS and every library its CMake would fetch are cloned from their official repositories at the
# commits README.md pins (checked after the clone), then built with melonDS DS's own CMake (its FetchContent fully disconnected: it only finds the pinned
# checkouts) through the NDK, and the bridge with the app's Gradle.
# Needs: JAVA_HOME (JDK 17), the Android SDK (ANDROID_HOME) with NDK 28.2.13676358 and CMake 3.31.6, Git on the path, and android/gbalib's AARs made first
# (build_gba.ps1): the Nintendo DS screen is the Game Boy's, on the same LibretroDroid and RadialGamePad.
#   -Src   a folder for the checkouts, outside the repository (cloned there when missing; an existing checkout is checked against the pins)
param(
    [string]$Src = (Join-Path $env:TEMP 'tdx-nds-src')
)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if (-not $sdk) { throw 'ANDROID_HOME is not set' }
$ndk = Join-Path $sdk 'ndk\28.2.13676358'
$cmakeBin = Join-Path $sdk 'cmake\3.31.6\bin'
foreach ($p in $ndk, $cmakeBin) { if (-not (Test-Path $p)) { throw "missing $p (SDK Manager: NDK 28.2.13676358, CMake 3.31.6)" } }

# The pinned upstream commits (README.md's table says the same). melonDS DS v1.4.0 names its dependencies by branch, tag or short hash
# (cmake/FetchDependencies.cmake); these are the full commits those names were at. Each dependency goes where FetchContent would have put it
# (deps/<name>-src), so the configure step finds it with FETCHCONTENT_FULLY_DISCONNECTED and fetches nothing.
$pins = @(
    @{ Dir = 'melonds-ds'; Url = 'https://github.com/JesseTG/melonds-ds.git'; Ref = 'v1.4.0'; Commit = 'f394adbacb5722ee97c1b37c8064da9a25818310' },
    @{ Dir = 'RadialGamePad'; Url = 'https://github.com/Swordfish90/RadialGamePad.git'; Ref = '2.0.0'; Commit = 'aed3bc77661ce400f580013571840332ca5f4a22' },
    @{ Dir = 'deps\melonds-src'; Url = 'https://github.com/JesseTG/melonDS.git'; Ref = 'jtg/fix-uninitialized-opengl'; Commit = '16f127dbb587a73371827ce79689c5d237c4b59b' },
    @{ Dir = 'deps\libretro-common-src'; Url = 'https://github.com/libretro/libretro-common.git'; Commit = 'fa8a1b572a444fcb552007019f8caf68281108aa' },
    @{ Dir = 'deps\embed-binaries-src'; Url = 'https://github.com/andoalon/embed-binaries.git'; Commit = '078b62beba97e8192c99bfb16d5e17220cfc7598' },
    @{ Dir = 'deps\glm-src'; Url = 'https://github.com/g-truc/glm.git'; Commit = '6f14f4792a0cde5d0cf2c910506724d61cb95834' },
    @{ Dir = 'deps\libslirp-src'; Url = 'https://github.com/JesseTG/libslirp-mirror.git'; Commit = 'e61dbd459c8c06607b3a84694489427e8ec60f17' },
    @{ Dir = 'deps\pntr-src'; Url = 'https://github.com/robloach/pntr.git'; Commit = 'a47fe167703b0ac3bfad00785b20b0dce6712509' },
    @{ Dir = 'deps\fmt-src'; Url = 'https://github.com/fmtlib/fmt.git'; Ref = '12.2.0'; Commit = '1be298e1bd68957e4cd352e1f676f00e07dcfb57' },
    @{ Dir = 'deps\yamc-src'; Url = 'https://github.com/yohhoy/yamc.git'; Commit = '4e015a7e8eb0d61c34e6928676c8c78881a72d73' },
    @{ Dir = 'deps\span-lite-src'; Url = 'https://github.com/martinmoene/span-lite.git'; Commit = 'f63fe2974943b5f555b928b10d910e457fbb93d4' },
    @{ Dir = 'deps\date-src'; Url = 'https://github.com/HowardHinnant/date.git'; Ref = 'v3.0.5'; Commit = '179a6b921ccd6179b5b04dce812a89f71a51b4df' },
    @{ Dir = 'deps\zlib-src'; Url = 'https://github.com/madler/zlib.git'; Ref = 'v1.3.2'; Commit = 'da607da739fa6047df13e66a2af6b8bec7c2a498' }
)

New-Item -ItemType Directory -Force (Join-Path $Src 'deps') | Out-Null
foreach ($p in $pins) {
    $d = Join-Path $Src $p.Dir
    if (-not (Test-Path $d)) {
        # a commit is fetched by itself (GitHub serves any commit by its full hash), so a short-hash pin needs no full history
        git init -q $d
        if ($LASTEXITCODE -ne 0) { throw "git init $d failed" }
        git -C $d fetch -q --depth 1 $p.Url $p.Commit
        if ($LASTEXITCODE -ne 0) { throw "fetch of $($p.Commit) from $($p.Url) failed" }
        git -C $d -c advice.detachedHead=false checkout -q FETCH_HEAD
        if ($LASTEXITCODE -ne 0) { throw "checkout of $($p.Commit) in $d failed" }
    }
    $head = (git -C $d rev-parse HEAD).Trim()
    if ($head -ne $p.Commit) { throw "$d is at $head, not the pinned $($p.Commit) ($($p.Ref))" }
}

# melonDS's own later fixes (patches/melonds-fixes.patch; README.md, "Later fixes"). A checkout with an older copy of the patch is put back first; .tdx-patch records
# which. The checkouts follow Git's line ends and the patch has LF: --ignore-whitespace
$core = Join-Path $Src 'deps\melonds-src'
$fixes = Join-Path $here 'patches\melonds-fixes.patch'
$stamp = Join-Path $core '.tdx-patch'
$want = (Get-FileHash $fixes -Algorithm SHA256).Hash
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $want) {
    git -C $core checkout -q -- .
    git -C $core apply --whitespace=nowarn --ignore-whitespace $fixes
    if ($LASTEXITCODE -ne 0) { throw 'melonDS''s later fixes do not apply' }
    Set-Content -Path $stamp -Value $want -Encoding ascii
}

# 1. The melonDS DS libretro core, its own CMake, arm64-v8a, 16 KB pages. Software 3D renderer (LibretroDroid gives a core OpenGL ES, melonDS's renderer
#    needs desktop OpenGL), its ARM64 JIT, no tests. Networking stays built in (v1.4.0 does not build without it); the game screen turns it off
$mds = Join-Path $Src 'melonds-ds'
$mb = Join-Path $Src 'melonds-ds-build'
New-Item -ItemType Directory -Force $mb | Out-Null
# the paths the compiler writes into the library (__FILE__) start at /build/src, not at the folder of whoever builds it
$map = "-ffile-prefix-map=$((Resolve-Path $Src).Path -replace '\\', '/')=/build/src"
& "$cmakeBin\cmake.exe" -S $mds -B $mb -G Ninja "-DCMAKE_MAKE_PROGRAM=$cmakeBin\ninja.exe" `
    "-DCMAKE_TOOLCHAIN_FILE=$ndk\build\cmake\android.toolchain.cmake" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_static `
    -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release -DENABLE_OPENGL=OFF -DENABLE_JIT=ON `
    -DENABLE_THREADED_RENDERER=ON -DBUILD_TESTING=OFF -DTRACY_ENABLE=OFF "-DCMAKE_C_FLAGS=$map" "-DCMAKE_CXX_FLAGS=$map" `
    "-DFETCHCONTENT_BASE_DIR=$(Join-Path $Src 'deps')" -DFETCHCONTENT_FULLY_DISCONNECTED=ON
if ($LASTEXITCODE -ne 0) { throw 'melonDS DS configure failed' }
& "$cmakeBin\ninja.exe" -C $mb melondsds_libretro
if ($LASTEXITCODE -ne 0) { throw 'melonDS DS build failed' }
$so = Get-ChildItem $mb -Recurse -Filter 'melondsds_libretro_android.so' | Select-Object -First 1
if (-not $so) { throw "no melondsds_libretro_android.so under $mb" }
$jni = Join-Path $here 'project\nds\jniLibs\arm64-v8a'
New-Item -ItemType Directory -Force $jni | Out-Null
Copy-Item $so.FullName (Join-Path $jni 'libmelondsds_libretro_android.so') -Force
# the license text melonDS DS's CMake writes, with every bundled project's (cmake/GenerateAttributions.cmake), as the APK carries it
$lic = Get-ChildItem $mb -Recurse -Filter 'melondsds-LICENSE.txt' | Select-Object -First 1
if ($lic) { Copy-Item $lic.FullName (Join-Path $here 'melondsds-LICENSE.txt') -Force }

# 2. The bridge (:nds, with the core) against RadialGamePad (:pad, android/gbalib's module, compile only: the Game Boy's AAR brings it to the APK)
Push-Location (Join-Path $here '..\app')
try {
    cmd /c ".\gradlew.bat -p ..\ndslib\project clean :nds:assembleRelease `"-PndsSrc=$Src`" --console=plain"
    if ($LASTEXITCODE -ne 0) { throw "the AAR build failed ($LASTEXITCODE)" }
} finally { Pop-Location }
Copy-Item (Join-Path $here 'project\nds\build\outputs\aar\nds-release.aar') (Join-Path $here 'nds-melonds.aar') -Force
Get-ChildItem (Join-Path $here '*.aar') | Select-Object Name, Length
