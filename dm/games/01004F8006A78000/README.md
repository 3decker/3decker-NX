# Super Meat Boy

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #697](https://github.com/davdxpx/peanuts-kits/pull/697) (a558aff5, by Moyka009; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: POCO F8 Ultra (Adreno 840), Turnip T30: at least 12 minutes of play at 60 fps.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It has only been played with a Turnip driver.

Game version 1.0.0 (base). The profile was generated from a locally owned game dump using Peanuts Lab 0.9.9.1 and contains only metadata: the game profile, GLSLC shader hashes and vertex/pixel pairs. No game files, keys, firmware or compiled game shaders are included.

## Android test

POCO F8 Ultra, Adreno 840, Android 17, Peanuts Native 0.2.3, custom Turnip T30 (PurpleVK 26.3.0-devel, Vulkan 1.4.359). At least 12 minutes of actual gameplay were confirmed within a 23 min 15 s recorded run. Observed mean FPS 59.94 at the 60 FPS cap; peak recorded game footprint 958 MiB; 17 graphics pipelines, none failed. No graphics or audio problems were observed by the tester. The session ended at the user's request and the log records 15 save commits. Existing shader caches were reused. The system GPU driver has not been tested for this kit.

The unsigned kit originally tested was 0.9.9, SHA-256 `a93603826313c18e67e04395b2c02e81e77a8b8aade44527d04ec10486f46207`. The updated upstream kitctl reproduced this SHA-256 from the original draft. This contribution adds author, licence, version notes and test metadata without changing the profile or shader tables. The final manifest-only repackage has not yet been played separately.
