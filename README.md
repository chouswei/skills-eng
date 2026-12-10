# skills-eng

Engineering tooling skills: Graphify code maps, Rust (vendored rust-skills) and build hygiene, GitHub Actions cost hygiene, using Cursor, Overleaf Free Cloud MCP, UM30 microscope driver, STM32 and Pico firmware practice, a cross-MCU deterministic firmware method, a TI ADS127L11 register reference, a generic custom-PCBA workflow, and three skills for the groundplane-studio/fusion-electronics-mcp server (review, build, JLCPCB outputs). Also generic dev and doc tools (code, PR, security and architecture review; ADR, RFC and tech-report writing; Markdown, LaTeX and HTML conversion; Chrome DevTools, LaTeX, MarkItDown and DigiKey MCP use), PCBA review and netlist reading, PolarFire SoC setup, a Fusion electronics fetch, and control and optimisation planners.

Agent Skills for Cursor and Claude Code. Each folder holds one skill (`<name>/SKILL.md`).

## Install

Symlink a skill folder into `~/.cursor/skills/` and/or `~/.claude/skills/`, or use a project-level `.cursor/skills/` or `.claude/skills/` folder. Do not clone this repo over an existing skills folder.

## Skills (46)

- `adr-generator`
- `ads127l11-registers`
- `antlr4-grammar`
- `api-client-pattern`
- `architecture-reviewer`
- `code-reviewer`
- `commit-message-generator`
- `control-theory-planner`
- `embedded-deterministic-firmware`
- `engineering-practices-learner`
- `file-operations`
- `fusion-electronics-build`
- `fusion-electronics-fetch`
- `fusion-electronics-jlcpcb`
- `fusion-electronics-review`
- `github-actions-cost-hygiene`
- `github-wiki-writer`
- `graphify`
- `markdown-preview-enhanced`
- `mcp-chrome-devtools`
- `mcp-digikey`
- `mcp-latex`
- `mcp-markitdown`
- `md-to-tex`
- `mdtohtml`
- `optimization-planner`
- `overleaf-free-cloud-olcli-mcp`
- `pandas-expert`
- `pcba-design-reviewer`
- `pcba-netlist-reader`
- `pcba-workflow`
- `pico-firmware`
- `polarfire-soc-setup`
- `pr-reviewer`
- `project-planner`
- `rfc-generator`
- `rust-build-hygiene`
- `rust-skills`
- `security-reviewer`
- `stm32-firmware`
- `system-design-report-generator`
- `tech-report-generator`
- `tech-report-reviewer`
- `um30-microscope`
- `using-cursor`
- `vibe-repo-init`

## Licence

Apache-2.0 (see `LICENSE`). Vendored folders keep their own upstream licence files, which govern those folders. `fusion-electronics-jlcpcb/scripts/analyze_gerbers.py` is copied from eagle-pcb-studio (MIT, Copyright (c) 2026 Rodolfo Raimundo); its licence is in `fusion-electronics-jlcpcb/scripts/LICENSE-eagle-pcb-studio`.
