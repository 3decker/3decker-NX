# GPU drivers the APK carries

Each flavor's folder (`legacy/`, ...) holds the driver zips that go into its APK's `assets/gpu_drivers/` (build.gradle, BundledDrivers.java). The zips are not in git: fetch them before a release build.

- `legacy/Turnip_v27.0.0-R2.zip`: Mesa Turnip 27.0.0-R2 (git-2648b2059f, Vulkan 1.4.367, minApi 28), MIT. Its library needs Android 11 all the same (it imports C11 threads, API 30; `DriverAbi`): on Android 10 it does not load. Release v39 of https://github.com/StevenMXZ/Adreno-Tools-Drivers, asset `Turnip_v27.0.0-R2.zip`, SHA-256 `8d30be022582d0c03b1918c019540491d00439e14e9e5e1359fe0bb19004f781`.

  `gh release download v39 -R StevenMXZ/Adreno-Tools-Drivers -p Turnip_v27.0.0-R2.zip -D android/app/bundled_drivers/legacy`.
