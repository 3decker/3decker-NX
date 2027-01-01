# Sky Force Reloaded (`01006FE005B6E000`)

> **3decker-NX:** profile from [shirai91/nx2android's open pull request #385](https://github.com/shirai91/nx2android/pull/385) (4b7c87d2, by panxiuwen; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's: what this page says below.
>
> - Only the update 1.1.1 (`v1`) is accepted.

The profile came with no notes of its own.

## Open

- **Closes before the first picture (#3653, #4929, #5005, #5081, #5685, #6214: 2.0.2 to 2.1.0): cause found, the fix is not yet run on a phone.** The game makes an `nn::account::AsyncContext` and later frees it with `delete`, which goes through the object's vtable (`main+0x1deb748`, from `main+0x59acc4`). The host stood in for the constructor and wrote nothing, so the vtable was whatever that memory held. The SDK's own constructor runs now (`dm/host/hle_account.c`). Found on this game by nx2android (912eac5d) and nxnative (c0401e92).
- The reports' update number is 196608, not this profile's 1, though it calls itself 1.1.1 too.
