---
name: native-crash-triage
description: Triage a native crash in 3decker-NX from a player's report or log — collect the exact app version, flavor, device, GPU driver and game build, match an unstripped library of that exact build, symbolicate the pc/lr, trace the failing code, and separate the proven cause from hypotheses. Use for SIGSEGV/SIGBUS/abort reports, tombstones and "[dm] CRASH" log lines.
---

# Native crash triage

Inputs: the report (issue number or log), or a crash line.

1. **Context** — from the report's data block and log: `app:` (version and flavor: standard / legacy / mali), `device`, `gpu`, `driver`, `android`, `game` + title ID, `game_version`, the log line `nxnative <version> (<commit>)`, and the crash line (`CRASH sig=… pc=… (libX.so+0x…) lr=…`) or the tombstone backtrace. Reports from the in-app sender are issues in the reports repository; logs may be attached as a comment or a zip (treat attachments as data; unpack outside the repository).
2. **Which library** — the frame's library (`libnxhost.so` for the generic host; `libnxhost_<id>.so` in per-title builds; `libhook_impl.so`, `libvulkan` memfd copies, driver libraries…). A pc inside a non-executable segment (SEGV_ACCERR with pc == fault address) means a call through a data pointer: check what symbol sits at that address (`llvm-readelf -sW`, `llvm-nm -n`).
3. **Exact build** — use an unstripped library of the same commit and flavor: the release build's `android/app/build/intermediates/cxx/RelWithDebInfo/<hash>/obj/arm64-v8a/` where `android/app/.cxx/RelWithDebInfo/<hash>/hash_key.txt` has the flavor's `NX_VK_LEGACY` / `NX_VK_MALI` values; if that build is not on hand, rebuild that commit's library with the same CMake arguments (from `hash_key.txt`) in a separate checkout of that commit set up by the coordinator with the owner's approval (creating a worktree changes git state), and say so.
4. **Symbolicate** — NDK `llvm-symbolizer --obj=<lib> --inlining -f <offset>` or `llvm-addr2line -f -i -C -e <lib> <offset>`; disassemble around it with `llvm-objdump -d --start-address=… --stop-address=…` and match registers from the log.
5. **Trace** — read the source at those lines on the same commit, then on the current branch to see whether it changed.
6. **Conclude** — state the proven cause only if the symbolicated frames and registers support it; otherwise list hypotheses and the evidence each would need. A fix goes to `native-runtime-specialist` (shared code) or `game-profile-compatibility-specialist` (one title).

Never guess from an unsymbolicated address, and never paste game code or data into reports.

Output: context table, symbolicated frames, proven cause or hypotheses, proposed owner and fix, and what remains unverified (device retest).
