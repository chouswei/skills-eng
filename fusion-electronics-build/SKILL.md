---
name: fusion-electronics-build
description: Use when building or editing a board in Autodesk Fusion Electronics through the fusion-electronics MCP: schematic capture or KiCad import, placement, then staged routing with DRC after each stage. Edits only on the user's ask.
metadata:
  version: 1.0.0
---
# Build a board in Fusion Electronics, stage by stage

History: 1.0.0 (2026-12-08) first version, from groundplane-studio/fusion-electronics-mcp 0.3.0 (84e53b12).

Install: `~/.cursor/skills/fusion-electronics-build/` or `~/.claude/skills/fusion-electronics-build/`. Review only: fusion-electronics-review. After the final DRC: fusion-electronics-jlcpcb.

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

## Ground rules for building
- Routing is still in development upstream: full automatic routing of a whole board is not ready. Route one stage at a time and show the user the result of each stage before the next.
- Every stage ends with the same review: `get_board_summary` or `routing_status`, `check_drc`, and `render_board` (no `out_path`). Report new errors; wait for the user to accept before the next stage.
- Preview first. Many tools default to `dry_run=true`; others default to `false`. Always pass `dry_run=true` explicitly first when the tool has it, show the plan, then repeat with `dry_run=false`.
- Do not call `autoroute` (Fusion's own router) unless the user asks for it; it opens dialogs and can hang.
- Do not `rip_up` nets that have pours: their pours stay unfilled afterwards. Re-add the pour if you must.

## Stage 0: start
1. `get_context`, `list_designs`; open the target with `open_design(name, folder)` (refused when another open design has unsaved changes; never pass `allow_unsaved=true` unless the user says so). A new design needs the user's ask: `new_design` without `name` creates it unsaved.
2. Baseline: `get_board_summary`, `check_drc`, `jlc_limits`. Set the outline with `set_board_outline(width_mm, height_mm, x0_mm, y0_mm, replace)` when asked.
3. Design rules and net classes cannot be written through the API. `list_design_rules` shows shipped JLCPCB rule and stackup files; `edit_design_rules` and `set_net_class` write a `.edru` file (a file-out, ask first) that the person loads in Fusion's DRC dialog (Rules > Load). Then `list_net_classes`, `assign_net_class(class_name, nets)`.

## Stage 1: schematic
Pick one path.

**A. Manual capture** (no dry run exists: one small call at a time, read back each one)
1. `search_library(query)`; check the device name and library before placing.
2. `add_part(device, library_name, ref, x_mm, y_mm, angle, sheet)`. `set_part_value(ref, value)`, `set_part_variant(ref, device_variant)`.
3. `connect_pins(net, pins=["U1.3","C1.1"], allow_merge=false, labels=true)`; pins are `PART.PIN` or `PART.PAD`. It refuses to join two existing nets unless `allow_merge=true`: never set it without a reason you can state.
4. Read back: `get_part(ref)` (pin, pad, net), `get_net(name)`. Wrong step: `undo(editor="schematic")`.
5. `new_sheet(title, frame)`, `label_nets`, `rename_net(old_name, new_name, ...)`, `straighten_labels(..., dry_run=true)` and `match_labels` as needed.
6. Finish with `review_schematic` and `run_erc`; fix findings before placement.

**B. Import a KiCad board's netlist as blocks** (`import_netlist_from_kicad`)
1. Build `part_map` (KiCad refdes or footprint name to `DEVICE@LIBRARY`); check each device with `search_library` and `get_library_deviceset`. Add `pad_map` where pad names differ. Skip mounting holes (add them later with `add_hole`).
2. Needs `ground_symbol`, `power_symbol` (a symbol whose net name follows its value) and `frame` as arguments, or the `FUSION_MCP_GROUND_SYMBOL`, `FUSION_MCP_POWER_SYMBOL`, `FUSION_MCP_SHEET_FRAME` settings. Ask the user for them; do not guess.
3. Dry run: `dry_run=true` (changes nothing, returns the plan). Then `preview_only=true` (lays out and writes an HTML preview, draws nothing). Show both to the user.
4. Draw: same call with both off. Every pin is checked afterwards; then `review_schematic`, `run_erc`, `get_part` spot checks.

## Stage 2: placement
Order a person places: board edge connectors and mechanical parts first, then main ICs, then the passives that serve them.
0. First placement from the schematic alone (no KiCad positions): `place_clusters` moves passives only, so main parts are laid out by you, one `move_parts` batch at a time (`dry_run=true` first). Method, as used by offline placers (idea from eagle-pcb-studio, MIT; see Credits): put connectors on the board edge nearest what they connect to; place each IC next to the connector or IC it shares the most nets with, keeping the shortest-wire groups together; leave a gap so pads and courtyards never touch; start from a generous outline and shrink it while `check_placement` stays clean. Judge each candidate with `score_placement` (lower is better) and `suggest_placement_moves`, not by eye.
1. Import positions from KiCad if the user has them: `import_placement_from_kicad(pcb_path, dry_run=true)` then `dry_run=false`; read `footprint_differs`.
2. Critical parts by hand: `move_part`, `rotate_part`, `move_parts(moves)` (batch, one undo step), each with `dry_run=true` first.
3. Passives: `place_clusters(fixed=[connectors and mechanical parts], keep=[hand-placed parts], dry_run=true)`, review the before/after picture, then `dry_run=false`. It moves passives only, not their traces: rip up the moved parts' non-pour nets with `rip_up(nets)` first, then re-route with `route_close`.
4. `place_inline(parts, ..., dry_run=true)` lines series parts up; `tidy_placement(...)` snaps to grid (pass `critical=[...]` to protect parts).
5. Review: `check_placement`, `score_placement`, `suggest_placement_moves` (apply with `move_part` only on the user's say), `render_board(courtyards=true)`, `check_drc`.

## Stage 3: routing, in this order
Before routing: `add_keepout` where needed (pours respect keepouts), net classes assigned, widths decided (`size_for_current` after the user gives currents).

| Step | Tool | Notes |
|---|---|---|
| 1 Pours | `add_pour(net, layer, points_mm, inset_mm, isolate_mm, width_mm, thermal_width_mm, rank)` | Rank 1 wins where pours overlap. `list_pours`, `set_pour_thermals` after. |
| 2 Ground vias | `ground_vias(net="GND", max_dist_mm, trace_width_mm, skip, dry_run=true)` then `false` | A via beside every SMD ground pad; never via-in-pad. |
| 3 Short hops | `route_close(max_len_mm, width_mm, widths={regex: mm}, allow_vias, dry_run=true)` then `false` | Default `dry_run` is `false`: pass `true` first. Leftovers are listed. |
| 4 Buses | `lay_bus(nets, path_mm, pitch_mm, width_mm, layer, dry_run=true)` then `false` | Then join each pin to its lane with `route_net(net, ..., dry_run=true)`. |
| 5 Special nets | `route_pair(...)` for differential pairs, `route_trace(from_pad, to_pad, ...)`, `route_net(net, ...)`, `fanout_pad` | Impedance pairs: `check_impedance` after. Sensitive and power nets before the bulk. |
| 6 The rest | `route_remaining(width_mm, widths, nets, allow_vias, include_pour_nets=false, dry_run=true)` then `false` | Rip-up and reroute only of traces laid in that run. |
| 7 Finish | `stitch_vias(net="GND", pitch_mm, keep_away_mm, dry_run=true)` then `false`; `remove_stubs`, `clean_vias` | Stitching keeps off other nets' copper. |

Review after every step: `routing_status`, `check_drc`, `render_board`. Show the user, then continue. Fix with `add_trace`, `add_via`, `delete_copper`, `rip_up` only when the user asks for that fix.

## Stage 4: final checks and hand-off
`check_drc`, `run_erc`, `review_schematic`, `routing_status` (zero unrouted), `check_annular_ring`, `check_solder_mask`, `check_pour_clearance`, `check_impedance`, `check_current`, `check_placement`. `push_3d` then `check_3d_models` when 3D is wanted (needs the add-in transport; ask first).
Then hand off to fusion-electronics-jlcpcb for BOM, CPL and the Gerber check. Do not call `save_design` until the user asks.

## Credits
The first-placement method in Stage 2 step 0 is an idea taken, in our own words, from https://github.com/RoodsBurger/eagle-pcb-studio (MIT, Copyright (c) 2026 Rodolfo Raimundo, https://github.com/RoodsBurger/eagle-pcb-studio/blob/main/LICENSE). No code from it is used here, and its Fusion client is not used.
