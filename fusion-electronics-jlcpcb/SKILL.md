---
name: fusion-electronics-jlcpcb
description: Use when preparing JLCPCB outputs from an open Autodesk Fusion Electronics design through the fusion-electronics MCP: BOM, CPL, rotation and offset correction, and checking the Gerber zip. Export only on the user's ask.
metadata:
  version: 1.0.0
---
# JLCPCB outputs from Fusion Electronics

History: 1.0.0 (2026-12-08) first version, from groundplane-studio/fusion-electronics-mcp 0.3.0 (84e53b12).

Install: `~/.cursor/skills/fusion-electronics-jlcpcb/` or `~/.claude/skills/fusion-electronics-jlcpcb/`. Build the board first with fusion-electronics-build; review with fusion-electronics-review.

## Shared rules (all fusion-electronics skills)
- Server: `fusion-electronics` (groundplane-studio/fusion-electronics-mcp 0.3.0, 106 tools) talks to Autodesk Fusion Electronics on 127.0.0.1 only, through a Fusion add-in on a random local port with a per-session token. Never expose it, forward its port, or print the token or the bridge file contents.
- One tool call is one undo step in Fusion. Every write tool re-reads the design and undoes itself if the result does not match. `undo(editor="board"|"schematic")` undoes one more step.
- Never save, export or edit a design unless the user asks. A build request covers the edits of the stages the user named, nothing more. `save_design`, `new_design(name=...)` (saves at once), `edit_design_rules` / `set_net_class` / `list_design_rules(copy_to=...)` / `render_board(out_path=...)` (write files) and `close_design(discard_changes=true)` need an explicit ask.
- DRC around every write: run `check_drc` first as a baseline; the server then runs DRC before and after each write and reports only new errors (`FUSION_MCP_DRC_AFTER_WRITES=1`, the default; keep it on). Run `check_drc` again at the end of each stage. Stop and report on any new error; do not stack more writes on it.
- Pass `design=` on writes that take it, so a write refuses if the active design changed under you.
- Footprint fetch stays off: never pass `fetch=true` to `check_jlc_orientation` unless the user asks. It is the only call that leaves the machine (easyeda.com, cached forever, at least 15 s between requests). The service stubs `request_design_review` and `get_assembly_quote` make no network calls; do not present them as working services.
- Coordinates are millimetres.
- Autodesk's built-in Fusion connector (127.0.0.1:27182) is for reads and 3D only: it has no electronics write tool. All board and schematic edits go through the `fusion-electronics` server; never edit through the built-in connector, and never use another third-party Fusion bridge or its add-in as a second write path.
- Compatibility: tested upstream on Fusion 2705.1.15 (Fusion's text-command interface is undocumented and can change); the install this was written for runs a newer build (2706.1.17). Check for version drift if a tool errors or a result looks wrong: run `get_context` (server version and a stale-code warning), run `fusion-electronics-mcp doctor` in a shell, and report the Fusion build and the exact error. Do not retry blindly or work around it.
- Fusion dialogs are answered safely by a watchdog (Cancel/No, never Yes). If a call returns `Fusion said: ...`, relay that text.

## What each tool does
| Tool | Effect |
|---|---|
| `export_bom` | Returns JLCPCB-format BOM CSV text plus an excluded-parts CSV, with line counts. Returns text in the reply; it writes no file. |
| `export_cpl(jlc_orientation=true)` | Returns pick-and-place CSV text with rotation and offset derived from the local footprint cache (library `JLC-ROTATION`, `JLC-X-OFFSET`, `JLC-Y-OFFSET` attributes win). Never uses the network. Ambiguous parts come back under `orientation_needs_review`. |
| `check_jlc_orientation(refs, fetch=false)` | Compares each part's footprint with the one JLCPCB places it with. Returns `corrections`, `needs_review`, `missing`. With the cache empty, parts are `missing`: that is not a pass. |
| `check_gerbers(path)` | Checks a CAM zip or folder against the open design: layer set, outline size, every drilled hole, paste and mask on SMD pads. Read-only. |
| `jlc_limits`, `check_annular_ring`, `check_solder_mask` | JLCPCB limits and board checks to clear before ordering. |

## Steps (read-only until the user asks for files)
1. Confirm the open design: `get_context`, `get_board_summary`. Stop if it is not the intended board.
2. Gate: `check_drc` has no errors, `routing_status` shows zero unrouted, `review_schematic` has no missing JLC codes or empty values, then `check_annular_ring` and `check_solder_mask`. Report anything left; the user decides.
3. `export_bom`: look at `lines` and `excluded`. Parts without a JLCPCB code are listed for the user to fill in; do not invent codes.
4. `check_jlc_orientation` with `fetch=false`. If parts are `missing` because the cache is empty, say so and ask the user whether to allow `fetch=true` for those refs (one part at a time, 15 s apart; a 403 means wait). Never turn it on yourself.
5. `export_cpl`. List every ref under `orientation_needs_review` and `orientation_applied`.
6. Writing the CSVs to disk is a file export: do it only when the user asks, to a folder they name.
7. Gerbers: Fusion's CAM cannot be driven from outside. The person exports the zip from Fusion's CAM Processor; then run `check_gerbers(path)` on it and report each missing layer, outline mismatch, missing or extra hole, and paste or mask gap.
7a. Extra offline Gerber pass (optional, read-only): `check_gerbers` does not measure the solder-mask dam in the Gerbers, report drill tool counts, count routed slots or compare the layers' origin. For those, unzip the CAM zip to a temporary folder and run `python3 scripts/analyze_gerbers.py <folder> --text --mask-threshold <mm> --layers <copper count> [--slots <n>]` from this skill folder (stdlib only; Fusion file names are recognised). Take the threshold from `jlc_limits` (its default of 0.22 is stricter than JLCPCB's published minimum). Read: thin mask dams on fine-pitch parts, smallest drill, slot count against the design (`--slots`), shared origin and true board size. Treat its layer-completeness and hole findings as a second opinion; `check_gerbers` is the primary check.
8. Fixing a part's orientation in the library (`JLC-ROTATION`, `JLC-X-OFFSET`, `JLC-Y-OFFSET` attributes via `add_library_variant`) is an edit: propose it, do not apply it unasked.

## Thin solder-mask dams
A dam cannot be wider than the copper gap between pads. Options to offer the user (never apply unasked): shrink the mask openings so mask overlaps the pad edge (mask-defined, usual fix for fine pitch); open one window over the whole pad row (no dams; relies on paste and reflow); or, when the copper gap itself is under the fab minimum, respin the footprint with narrower pads. Check design-side with `check_solder_mask` and Gerber-side with the script above.

## Before the user orders
The tools check; they do not guarantee. Tell the user to open JLCPCB's component placement preview on the order page and check every part: pin 1 and polarity marks (diodes, LEDs, electrolytics, ICs, connectors) against the board markings, and every part on its pads. Corrections found there go back into the library attributes so the next order is right. Do not use `get_assembly_quote` or `request_design_review`: they are stubs.

## Credits
`scripts/analyze_gerbers.py` is copied unmodified (a header comment was added) from https://github.com/RoodsBurger/eagle-pcb-studio at commit 8114363. MIT License, Copyright (c) 2026 Rodolfo Raimundo; license text in `scripts/LICENSE-eagle-pcb-studio` and at https://github.com/RoodsBurger/eagle-pcb-studio/blob/main/LICENSE. The thin-dam options paragraph follows its manufacturing-prep notes in our own words. Its Fusion client is not used; the `fusion-electronics` server is the only write path.
