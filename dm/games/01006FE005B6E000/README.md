# Sky Force Reloaded (`01006FE005B6E000`)

> **3decker-NX:** profile from [shirai91/nx2android's open pull request #385](https://github.com/shirai91/nx2android/pull/385) (4b7c87d2, by panxiuwen; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's: what this page says below.
>
> - Only the update 1.1.1 (`v1`) is accepted.

The profile came with no notes of its own.

## Open

- **Closes before the first picture (#3653: 2.0.2, Adreno 740, one report): cause not known.** A null read at `main+0x1deb748` (from `main+0x59acc4`) on thread `0x1003`, 1.4 s after the start; registers hold the end of a Unity name, `…ine.Coroutine::R…`, so it looks like the garbage collector's finalizer thread releasing a coroutine whose native object was already gone. The main thread was asking that thread to pause in the same moment. The report's update number is 196608, not this profile's 1, though it calls itself 1.1.1 too.
