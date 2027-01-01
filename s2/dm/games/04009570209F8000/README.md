# Hogwarts Legacy (Nintendo Switch 2) (`04009570209F8000`)

> **3decker-NX:** imported from BananaNative `dff7c0c5af22` (MIT; copyright seedds, Swap2-Native contributors, EddizEge), not yet tested here. The profile, its notes below and the results they report are BananaNative's (its upstream nxnative and the contributors named there); nothing in them was run on 3decker-NX's Switch 2 side yet.

Base package v0, in-game build 1484050. Unreal Engine 4.27.2 uses SDK 20.5.7, NVN2, Wwise and Bink 2. nnSdk is the build-matched subsdk0, and there is no module named `sdk`: up to 2.0.5 the host looked for the SDK by that name alone and stopped at the first allocation ("StandardAllocator::Allocate not found in the SDK", issues 4470 and 4456); now `dm_sdk_module` (`dm.h`) finds it by its allocator. How far the game goes after that is not known: it has not been run here. The rewriter's SDK-wide rules (`sdk_patches.py`, the 62 MB node area) are still keyed by the module name `sdk`, so they do not reach this subsdk0. The packer reads shader archives across the IoStore containers.

## Validation

Android bring-up profile for explicit test builds using `-PnxGames=04009570209F8000`.

Upstream reached the first playable cave on the Mac. Android Prepare, the opening DLSS motion vectors and the cave remain unverified on the system driver and Turnip. The matching v0 dump with in-game build 1484050 was unavailable for this review.

## Wrong colours on the Adreno 850 (3decker-NX, cause not known)

Reports #5554, #5568, #5597, #7912 and #8049 are all from the same phone model (Adreno 850, SM8975) with Turnip builds "A8xx" of 2026-12-28 to 12-31. There are two or three different faults:

- **The character all green in the character creation** (#5554, build 20261228-r3): gone with build 20261230 (#5597), so that one is the driver's.
- **Blue spots on the ground** (#5568, #5597, #7912): in all the builds tried.
- **Pixels that turn green and red while playing** (#8049, build 20261231-r2).

No log has an error that explains a colour. Two lines are there and prove nothing: `texture buffers are not images yet` (an image view of a buffer texture is not made), and `FSR 3.1: unsupported evaluation` (the game's motion vectors are 1920x1080 and its depth 960x540, so the picture is scaled without FSR). No other GPU has reported these colours, and nobody has shown that another GPU is free of them.

**What is missing:** a screenshot of each; the same place with `DM_VK_UBWC=0`, and with `DM_VK_TU_SYSMEM=1`, each alone (compression, and tile memory); and the same place on another GPU. Qualcomm's own driver closes at once there (#4456).
