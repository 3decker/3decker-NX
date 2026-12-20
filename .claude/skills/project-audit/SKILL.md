---
name: project-audit
description: Read-only audit of the part of 3decker-NX a task touches — read the project rules and status, map the subsystem, find its tests and CI checks, list risks and missing evidence, and return a plan without editing anything. Use at the start of any non-trivial task or when asked to audit or explain a subsystem.
---

# Project audit (read-only)

Inputs: the task or subsystem to audit.

1. Read the rules: root `AGENTS.md` (root `CLAUDE.md` points to it); `s2/AGENTS.md` if `s2/` is involved. Read `PEANUTS.md`'s code map and its latest status entries.
2. Check the working tree without changing it: `git status --short`, `git branch --show-current`, `git log --oneline -5`. Note any owner changes in files the task would touch.
3. Map the subsystem from the files themselves (Grep/Glob), using these entry points:
   - Launcher: `android/app/src/main/java/dev/peanuts/`, `android/app/src/main/java/dev/nxnative/android/`, `android/app/build.gradle` (flavors via `-PnxFlavor`).
   - Native: `dm/host/`, `dm/gfx/`, `dm/peanuts/`, `android/app/src/main/cpp/`, `dm/third_party/`.
   - Engines: `android/gclib` (Dolphin), `android/wiiulib` (Cemu), `android/3dslib` (Azahar), `s2/` + `android/s2lib` (Switch 2).
   - Profiles: `dm/games/<title ID>/`, `dm/games/README.md`, `peanuts/kits/games/`.
   - Shader chain (protected): `dm/gfx/tools/dmsh_*.py`, `dm/gfx/tools/vk_android_*.py`.
   - Tools: `scripts/`, `dm/tools/`, `peanuts/scripts/`, `tools/`.
4. Find the checks: `.github/workflows/*.yml`, `dm/tools/tests/`, `peanuts/tests/`, `dm/host/tests/`, `dm/gfx/tests/`, and the guidance in `peanuts-docs/agents/06-dev-loop.md` §7.
5. Never open game dumps, keys, packs, `.nup` files or shader libraries.

Output (no edits):
- Subsystem map with file paths.
- Applicable checks (exact commands) and which need a toolchain, device or game data.
- Risks (protected files, REWRITER keys, profile/engine mixing, flavors, defaults that need a gate).
- A short plan with acceptance criteria and which specialist agent should own each part.
