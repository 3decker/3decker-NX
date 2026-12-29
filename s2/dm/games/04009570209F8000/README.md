# Hogwarts Legacy (Nintendo Switch 2) (`04009570209F8000`)

> **3decker-NX:** imported from BananaNative `dff7c0c5af22` (MIT; copyright seedds, Swap2-Native contributors, EddizEge), not yet tested here. The profile, its notes below and the results they report are BananaNative's (its upstream nxnative and the contributors named there); nothing in them was run on 3decker-NX's Switch 2 side yet.

Base package v0, in-game build 1484050. Unreal Engine 4.27.2 uses SDK 20.5.7, NVN2, Wwise and Bink 2. nnSdk is the build-matched subsdk0, and there is no module named `sdk`: up to 2.0.5 the host looked for the SDK by that name alone and stopped at the first allocation ("StandardAllocator::Allocate not found in the SDK", issues 4470 and 4456); now `dm_sdk_module` (`dm.h`) finds it by its allocator. How far the game goes after that is not known: it has not been run here. The rewriter's SDK-wide rules (`sdk_patches.py`, the 62 MB node area) are still keyed by the module name `sdk`, so they do not reach this subsdk0. The packer reads shader archives across the IoStore containers.

## Validation

Android bring-up profile for explicit test builds using `-PnxGames=04009570209F8000`.

Upstream reached the first playable cave on the Mac. Android Prepare, the opening DLSS motion vectors and the cave remain unverified on the system driver and Turnip. The matching v0 dump with in-game build 1484050 was unavailable for this review.
