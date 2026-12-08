# skills-eng

Engineering tooling skills: Graphify code maps, Rust (vendored rust-skills) and build hygiene, GitHub Actions cost hygiene, using Cursor, Overleaf Free Cloud MCP, UM30 microscope driver, STM32 and Pico firmware practice, a cross-MCU deterministic firmware method, a TI ADS127L11 register reference, a generic custom-PCBA workflow, and three skills for the groundplane-studio/fusion-electronics-mcp server (review, build, JLCPCB outputs).

Agent Skills for Cursor and Claude Code. Each folder holds one skill (`<name>/SKILL.md`).

## Install

Symlink a skill folder into `~/.cursor/skills/` and/or `~/.claude/skills/`, or use a project-level `.cursor/skills/` or `.claude/skills/` folder. Do not clone this repo over an existing skills folder.

## Skills (15)

- `ads127l11-registers`
- `github-actions-cost-hygiene`
- `embedded-deterministic-firmware`
- `fusion-electronics-build`
- `fusion-electronics-jlcpcb`
- `fusion-electronics-review`
- `graphify`
- `overleaf-free-cloud-olcli-mcp`
- `pcba-workflow`
- `pico-firmware`
- `rust-build-hygiene`
- `rust-skills`
- `stm32-firmware`
- `um30-microscope`
- `using-cursor`

## Licence

Apache-2.0 (see `LICENSE`). Vendored folders keep their own upstream licence files, which govern those folders. `fusion-electronics-jlcpcb/scripts/analyze_gerbers.py` is copied from eagle-pcb-studio (MIT, Copyright (c) 2026 Rodolfo Raimundo); its licence is in `fusion-electronics-jlcpcb/scripts/LICENSE-eagle-pcb-studio`.
