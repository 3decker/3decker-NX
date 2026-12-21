---
name: coordinate-task
description: How the main session coordinates a non-trivial 3decker-NX task with the project's specialist subagents — classify the task, plan with acceptance criteria, delegate only independent read-only work in parallel, give one owner per file, then QA and independent review before reporting. Use when a task spans several subsystems or needs review. Also covers what project-audit did: Read-only audit of the part of 3decker-NX a task touches — read the project rules and status, map the subsystem, find its tests and CI checks, list risks and missing evidence, and return a plan without editing anything. Use at the start of any non-trivial task or when asked to audit or explain a subsystem.
---

# Coordinating a task

The main session is the coordinator, not another implementer of everything.

1. Read root `AGENTS.md` (and `s2/AGENTS.md` when relevant). For anything non-trivial, do the read-only audit below ("Also covers: project-audit") first.
2. Classify the task: launcher, native runtime, emulator integration, game profile, shader pipeline, Python tooling, QA/release, or cross-cutting.
3. Check `git status --short` read-only. Git state changes (commit, push, stash, checkout…) only when the owner asked.
4. Plan: small steps, acceptance criteria, risks (protected shader chain, REWRITER keys, profile/engine mixing, flavors, defaults needing a gate).
5. Delegate to the matching agent in `.claude/agents/`:
   - `android-launcher-specialist` (launcher, emulator ports, Python tooling), `native-runtime-specialist` (host, HLE, crashes; shader pipeline analysis only), `game-profile-compatibility-specialist` — may edit within their scope.
   - `independent-code-reviewer` — runs the checks (may fix broken tests and test infrastructure, never the code under test, and reports each change) and reviews the diff.
   - Skills for recurring jobs: `report-triage`, `phone-test`, `translation-update`, `game-profile-change`, `native-crash-triage`, `shader-chain-change`, `performance-investigation`, `release-readiness`.
6. Parallelism: 1–3 agents at once. Parallel read-only investigation is fine when scopes do not overlap. Parallel edits only for isolated modules with one owner per file; otherwise sequence them. Never two agents on the same file.
7. After implementation: the reviewer runs the relevant checks against the baseline; the reviewer reads the diff itself, not the implementer's summary.
8. Resolve findings, rerun the affected checks, then report exactly what passed, failed, was skipped, and what remains unverified (device, drivers, games). Consolidate agents' results; do not paste them together unchecked.

## Also covers: project-audit (merged 2026-12-20)

Read-only audit of the part of 3decker-NX a task touches — read the project rules and status, map the subsystem, find its tests and CI checks, list risks and missing evidence, and return a plan without editing anything. Use at the start of any non-trivial task or when asked to audit or explain a subsystem.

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
