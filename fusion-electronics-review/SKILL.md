---
name: fusion-electronics-review
description: Use when reviewing an Autodesk Fusion Electronics board or schematic through the fusion-electronics MCP: summaries, ERC and DRC, schematic review, signal integrity, current, annular ring, mask. Read-only.
metadata:
  version: 1.0.0
---
# Review a Fusion Electronics design (read-only)

History: 1.0.0 (2026-12-08) first version, from groundplane-studio/fusion-electronics-mcp 0.3.0 (84e53b12).

Install: `~/.cursor/skills/fusion-electronics-review/` or `~/.claude/skills/fusion-electronics-review/`. Building or editing: use fusion-electronics-build. Fabrication files: use fusion-electronics-jlcpcb.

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

## Scope
Review uses read tools only. Do not call any edit tool, even to fix what you find; report findings and let the user ask for the fix. There is no `get_schematic_summary` tool: do not call it.

## Steps
| # | Goal | Tools (real names) |
|---|---|---|
| 1 | Confirm which design is open | `get_context`, `list_designs` (optional `folder`) |
| 2 | Board facts | `get_board_summary` (size, copper layers, counts, net classes, rule highlights), `get_layer_stack` |
| 3 | Parts and nets | `list_parts(filter)`, `get_part(ref)` (pins with pad, direction, net), `list_nets(filter)`, `get_net(name)` (pins, routed and unrouted length per layer) |
| 4 | Schematic | `review_schematic` (unconnected power pins, single-pin nets, output conflicts, undriven nets, missing JLC codes, empty values, plus ERC), `run_erc` |
| 5 | Board rules | `check_drc` (summary, compare with last run), `run_drc` only when the full violation list is needed, `routing_status` (unrouted counts) |
| 6 | Placement | `check_placement` (courtyards, pad gaps, silkscreen on pads, tidiness), `score_placement`, `suggest_placement_moves` (suggestion only; applying it is an edit) |
| 7 | Signal integrity | `list_diff_pairs`, `check_impedance(target_diff_ohm, tolerance_pct)`, `check_length_match(nets, tolerance_mm)`, `list_length_groups`, `check_length_groups`, `check_pour_clearance` (pour too close to 50 ohm and USB traces), `estimate_impedance` (calculator) |
| 8 | Current | `list_part_ratings`, `current_ratings`, `size_for_current`, `check_current` (needs currents saved with `set_net_current`, which is an edit: ask first, or pass `current_a` and `nets` to `size_for_current` instead) |
| 9 | Manufacturing checks | `check_annular_ring`, `check_solder_mask`, `jlc_limits` (JLCPCB limits with source page and date; confirm on the page before relying on one), `check_3d_models` |
| 10 | Picture | `render_board(highlight_nets, region_mm, ...)` returns an image; leave `out_path` unset unless the user asks for a file |

## Reporting
- Group findings: blocking (DRC errors, unconnected power pins, output conflicts, airwires), should-fix, note.
- Give each finding with ref or net, location, tool that found it, and the number from the tool. No invented values.
- Impedance and current figures are closed-form estimates (about 10 percent); say so and point critical pairs to the fab's calculator.
- State the Fusion build and which tools failed. Say plainly what was not checked.
