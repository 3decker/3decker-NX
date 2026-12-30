# Ghost Song (`010096801809A000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/tree/dev/kits/010096801809A000) (07f4acc4, by marcinsz89; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Thor Max (Snapdragon 8 Gen 2), Turnip: about 11 minutes, 60 fps.
>
> - Only the update 1.2.12b (`v262144`) is accepted.

Builds Ghost Song 1.2.12b with shader tables and a zero-depth profile. Played past the opening on Turnip on an AYN Thor Max.

## Build and profile

| Display version | Package | Module build IDs |
|---|---|---|
| 1.2.12b (NACP) | `v262144` | `main=9375b396ade92e2ae2701fe7549db5ba`, `subsdk0=c781dd63daf0ddcdb9975da50a198f93`, `sdk=2aef2cffb104ee7c9e212fd2f4c731e9` |

- Unity 2020.3.36f1 (IL2CPP, NVN and FMOD), SDK `14_3_0`.
- Profile uses `depth_mode=zero`, `mem_reserve=0x140000000`, `mem_alias=0x118000000`, `sys_resource=0x1000000` and `address_space=39`. The device log confirmed the shader parts were prepared for near plane mode zero. Pacing remains game-owned (its own present interval at 60 Hz; no host frame-rate caps are exposed because none were verified on-device).
- Shader split found 9,856 shaders (57 compute, 1 geometry, 4,901 pixel and 4,897 vertex). A targeted split scanned 161 of 1,010 files and reproduced the full split tables byte for byte. All 10,177 SPIR-V modules passed `spirv-val --target-env vulkan1.3`.

## Device run

AYN Thor Max, Snapdragon 8 Gen 2, Adreno 740, Android 13. Turnip `Turnip_A6xx_A7xx_P1-Fix`, Mesa 27.0.0-devel (`git-2648b2059f`, driver ID 18). The game was built on the device in Devnuts `0.1-bringup` (`3086b5186177`) after importing the local unsigned `010096801809A000-1.0.0.pnk` with `depth_mode=zero`. The run started with an empty pipeline cache.

- The session lasted 653.91 s (10.90 min) and reached frame 38,586, with 38,388 presented and 36 dropped across the 128 completed 300-frame reporting windows through frame 38,400. There were no background pauses. The 130 pace windows covered 650.5 s, including 106 windows with draws ≥ 50 covering 530.1 s (8.84 min estimated active gameplay via the draw-count heuristic) and 24 lower-draw startup, menu or transition windows covering 120.4 s.
- FPS min / median / max was 48.0 / 59.8 / 60.0 over the five-second pace windows and 48.7 / 59.8 / 60.0 over the draws ≥ 50 windows. The 44 log digest readings gave 7.0 / 59.8 / 60.0 fps, with the minimum at cold-start frame 2.
- Over 128 windows of 300 frames, the median window p50 was 16.74 ms (16.51–16.87 ms) and the median window p95 was 19.39 ms (18.28–28.25 ms). The slowest frame took 945.9 ms at the exit/menu transition (frame 38,566, 653.45 s). Cold-start frame 2 took 941.6 ms at 3.31 s. The worst mid-run transition took 839.3 ms at frame 6,897 (120.00 s).
- GPU busy across the 130 pace windows had median window p50 / p90 of 4.50 / 4.70 ms and maxima of 6.30 / 6.50 ms.
- RAM min / median / peak was 1,447 / 2,127 / 2,310 MiB. GPU memory was 514 / 1,117 / 1,367 MiB. Thermal status was 0 throughout.
- The log had zero `[RED]` lines. It recorded 76 graphics and 57 compute pipelines, zero failures, and 75 cold-cache draws skipped while waiting (27 async queued and made, maximum wait 40 ms). The resulting `vk_pipelines.keys` contained 40 prewarm keys (10,584 bytes).
- Two startup audio underruns totaled 35.0 ms in the first 2,000 callbacks. The next 70,000 callbacks had zero underruns. Three atomic `SaveData` commits completed.
- Evidence archive `GhostSong-010096801809A000-Turnip-evidence.zip` contains the path-redacted run log, the pipeline keys and the readiness report.

## Not checked

- Qualcomm system driver and other drivers, other FPS caps, stopwatch game-speed comparison, save reload, later areas and the release app.
- A `profile/smoke.tsv` route and the final PR build artifact still need device validation. Estimated active gameplay (~8.84 min via draws ≥ 50 out of 10.90 min elapsed) is slightly below a strict 10-minute active-gameplay Tier B threshold.
