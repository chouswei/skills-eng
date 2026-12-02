---
name: rust-build-hygiene
description: >-
  Use when building, testing, or cross-compiling Rust projects — especially
  across parallel git worktrees, multi-task symphonies, or shared machines — to
  keep Cargo target caches small, avoid duplicate builds, and clean up throwaway
  artifacts.
---
# Rust and Cargo build-cache hygiene

Generic rules for keeping Rust build disk usage small on shared machines, especially during parallel multi-worktree runs and cross-compilation.

## Why Cargo caches grow fast
Cargo dev builds store full debug symbols and incremental compilation data for every crate in the dependency graph (~1.5–5 GB for GUI, async, or native-linked stacks), and each cross-compilation target doubles the cache even when the final binary is only a few MB. Giving `N` parallel worktrees separate `CARGO_TARGET_DIR` folders multiplies that ~300-crate cache `N` times (for example, 10 tasks can consume 30+ GB).

## 1. Parallel worktrees: share one `CARGO_TARGET_DIR` by default
- Point every worktree in a repository or symphony at one shared `CARGO_TARGET_DIR` (for example `<shared-scratch>/<job>/cargo-target`) so dependencies compile once (~3–4 GB total instead of `N` copies).
- **Lock contention:** Cargo holds a coarse lock on a shared `CARGO_TARGET_DIR`, so overlapping `cargo` invocations wait on each other. That is usually fine when tasks spend most of their time editing and reasoning. To cut lock waits further, run one dependency warmup build before launching parallel tasks.
- **Output safety:** Copy out or rename any artifact you need before another task rebuilds the same binary name in the shared target directory.
- **Do not rely on shared `build.build-dir` across worktrees yet:** Cargo's release notes still warn that sharing `build-dir` across git worktrees can cause collisions or extra rebuilds until fine-grained locking lands.

## 2. When separate per-task target dirs are genuinely needed
- Split `CARGO_TARGET_DIR` per task only when parallel `cargo` compile contention is a measured bottleneck.
- If a compiler cache such as `sccache` (`RUSTC_WRAPPER=sccache`) is installed, enable it with a bounded budget (for example `SCCACHE_CACHE_SIZE="10G"`) so compiled crates are reused across directories.
- **Delete immediately on pass:** Once a task passes (and any required binary or test output is copied out), remove its temporary `CARGO_TARGET_DIR` right away. Never leave `N` per-task `target-*` folders sitting on disk until the end of the run.

## 3. Trim throwaway dev and cross-compile bloat
- For one-shot test or check runs in worktrees where no debugger is attached, turn off incremental cache and full debug symbols:
  - `CARGO_INCREMENTAL=0`
  - `CARGO_PROFILE_DEV_DEBUG=0` (or `line-tables-only` when file:line backtraces are needed; `cargo test` inherits `[profile.dev]` unless `[profile.test]` overrides `debug`).
- Run cross-compilation (for example `x86_64-pc-windows-gnu`) once at integration or packaging instead of inside every parallel feature task.
- Avoid debug cross-compile builds when only a `--release` artifact is needed, and delete unused `target/<triple>/debug` subdirs promptly.

## 4. Verify the active toolchain on `PATH`
- Before building, run `which cargo && cargo --version` (and `rustup target list --installed` if using `rustup`).
- On machines with both a system Cargo (`/usr/bin/cargo`) and `rustup` (`~/.cargo/bin`), prepend `~/.cargo/bin` (or source `~/.cargo/env`) consistently so every task uses the same toolchain and installed cross targets instead of missing targets or triggering duplicate rebuilds.

## 5. Pre-flight and close cleanup
- Check free disk space (`df -h`) before launching heavy parallel Rust movements.
- At task or symphony close (after copying out final binaries and logs), remove throwaway worktrees and temporary `CARGO_TARGET_DIR` directories.

## Checklist
- [ ] Checked `df -h` and active `cargo --version` / `PATH` before starting
- [ ] Shared one `CARGO_TARGET_DIR` across parallel worktrees (or enabled bounded `sccache` + immediate per-task deletion)
- [ ] Set `CARGO_INCREMENTAL=0` and reduced dev debug info (`CARGO_PROFILE_DEV_DEBUG=0` or `line-tables-only`) for throwaway test runs
- [ ] Kept cross-compilation to integration/packaging instead of every parallel task, with no leftover debug cross caches
- [ ] Removed throwaway worktrees and temporary `CARGO_TARGET_DIR` folders after copying out outputs
