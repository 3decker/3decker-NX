# Credits

- Mesa and Freedreno contributors for Turnip.
- Danylo Piliaiev for the Adreno 830 and 831 indexed draw workaround ([Mesa MR !47305](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47305)).
- sergeymetallic for the draw ID fix in multi-draw indirect ([Mesa MR !47671](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47671)).
- Danylo Piliaiev for the Adreno 740 early preamble fix ([!47044](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47044)) and, in the older chips driver, for the A725 fixes ([!47178](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47178), [!45752](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/45752)) and the A6xx hang and rendering fixes ([!47005](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47005), [!47684](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47684)).
- Minghao YU for the A8xx FP32 MAD delay of `--shader-rebuild` ([!47871](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47871)).
- sunshineinabox for the Adreno 650 long fragment shader fix ([!47656](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47656)) and Artem Peshkov for the Adreno 710, 720 and 722 fixes ([!47662](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47662)), both in the older chips driver.
- MaxsTechReview and [WinNative-Emu/Drivers](https://github.com/WinNative-Emu/Drivers) for mesh shader and WaveSize(32) emulation, A8xx hang fixes and the Android GPU recipe.
- whitebelyash for the A8xx Gen8 hardware work and concurrent binning workaround.
- DVD (DiskDVD) for the Gen8 IR3 profile helpers and the earlier A825 cache configuration.
- Artem Peshkov for the updated A825 GPU profile ([Mesa MR !46716](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/46716)).
- Droid-Deck/Drivers for A8xx KGSL aliases, misakayuuki for the CAT4 workaround,for Android gralloc and UBWC, and for memory accounting. [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers)
- Vauzi-17 for the [Turnip-Z mutable UBWC port](https://github.com/Vauzi-17/710/commit/a95571fa8a80968c79f2dbe8b13f224b6a1bf7c3) and A8xx resolve and LRZ register work.
- VoltrexKeyva for identifying the [A830 predicate bug](https://github.com/StevenMXZ/Adreno-Tools-Drivers/pull/1).
- The412Banner for documenting the A740 UBWC hint, demonstrating A8xx feature gating in Banners-Turnip, and finding the KGSL zero-timeout stall fixed in the Mesa base. and for SSBO emulation fixes for MIO: Memories in Orbit and UNCHARTED: Legacy of Thieves Collection. [A740 fix](https://github.com/The412Banner/Banners-Turnip/commit/3a83927f3dbe3c46cd55100963a33a199c0f1b50) · [One](https://github.com/The412Banner/Banners-Turnip/tree/3e058f6/patches/one) · [Mesa fix](https://gitlab.freedesktop.org/mesa/mesa/-/commit/e984ef29)
  . [MIO](https://github.com/The412Banner/Banners-Turnip/commit/22ed1e9e90ecd55d9d5cf6645043aa2497b87ed1) · [UNCHARTED](https://github.com/The412Banner/Banners-Turnip/commit/6b6cf2875b598ded02ba8a8656bff0861343c98a)
