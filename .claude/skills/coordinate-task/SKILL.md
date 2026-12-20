---
name: coordinate-task
description: How the main session coordinates a non-trivial 3decker-NX task with the project's specialist subagents — classify the task, plan with acceptance criteria, delegate only independent read-only work in parallel, give one owner per file, then QA and independent review before reporting. Use when a task spans several subsystems or needs review.
---

# Coordinating a task

The main session is the coordinator, not another implementer of everything.

1. Read root `AGENTS.md` (and `s2/AGENTS.md` when relevant). Run the `project-audit` skill for anything non-trivial.
2. Classify the task: launcher, native runtime, emulator integration, game profile, shader pipeline, Python tooling, QA/release, or cross-cutting.
3. Check `git status --short` read-only. Git state changes (commit, push, stash, checkout…) only when the owner asked.
4. Plan: small steps, acceptance criteria, risks (protected shader chain, REWRITER keys, profile/engine mixing, flavors, defaults needing a gate).
5. Delegate to the matching agent in `.claude/agents/`:
   - `android-launcher-specialist`, `native-runtime-specialist`, `emulator-port-specialist`, `game-profile-compatibility-specialist`, `python-tooling-specialist` — may edit within their scope.
   - `vulkan-shader-pipeline-specialist` — analysis only.
   - `qa-validation-specialist` — runs checks; may fix broken tests and test infrastructure (never the code under test) and reports each change.
   - `independent-code-reviewer` — reviews the diff, no edits.
6. Parallelism: 1–3 agents at once. Parallel read-only investigation is fine when scopes do not overlap. Parallel edits only for isolated modules with one owner per file; otherwise sequence them. Never two agents on the same file.
7. After implementation: QA runs the relevant checks against the baseline; the reviewer reads the diff itself, not the implementer's summary.
8. Resolve findings, rerun the affected checks, then report exactly what passed, failed, was skipped, and what remains unverified (device, drivers, games). Consolidate agents' results; do not paste them together unchecked.
