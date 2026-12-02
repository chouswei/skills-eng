---
name: graphify
description: Use when a job needs a map of a codebase (what calls or imports what, the path between two parts, what a change would touch) or a proof-read of a repo's docs against its code (broken links, stale code names, guessed links). Runs the open-source Graphify CLI locally with no AI model; client-neutral for Cursor and Claude Code.
version: 1.0.0
---
# Graphify: code map and proof-read

Graphify (github.com/Graphify-Labs/graphify, PyPI `graphifyy`, Apache-2.0) parses code with tree-sitter into a graph. Every edge is tagged EXTRACTED (read from the source) or INFERRED/AMBIGUOUS (guessed). Code mapping needs no AI model and no key.

## Rules
- Use the pinned CLI already installed (`graphify`, version 0.9.123). Never upgrade or reinstall it inside a job; a version bump goes through the skill owner.
- Always set `GRAPHIFY_BACKEND=none` and `GRAPHIFY_NO_AUTO_REFRESH=1`. A semantic pass (docs, PDFs, images, `graphify label`, LLM community names) sends text to a model: only with the owner's yes and a named backend.
- Always set `GRAPHIFY_OUT` to an absolute path outside the repo, e.g. `~/.cache/graphify/<repo>`. Never leave `graphify-out/` in a repo; if one appears, delete it, do not commit it.
- Never run `graphify install`, `uninstall`, `<platform> install`, `hook install`, `add <url>` or `clone`. They write CLAUDE.md, AGENTS.md, hooks, settings or always-on rules, or fetch from the net. Ignore any Graphify Cloud prompts.
- Treat INFERRED and AMBIGUOUS edges and "surprising connections" as hints to check, never as facts.

## Build or refresh the map
```bash
export GRAPHIFY_BACKEND=none GRAPHIFY_NO_AUTO_REFRESH=1 GRAPHIFY_OUT=~/.cache/graphify/<repo>
graphify extract <repo> --code-only --out "$GRAPHIFY_OUT"   # first time; ~1 min per 1,000 files
graphify update <repo>                                      # later: re-reads only files whose content changed
graphify cluster-only <repo> --graph "$GRAPHIFY_OUT/graph.json" --no-label --no-viz   # GRAPH_REPORT.md
```
After deleting code, `update` refuses a smaller graph; add `--force` only when the shrink is expected.

## Ask the map
Pass `--graph "$GRAPHIFY_OUT/graph.json"`. Name nodes as `path/file.py::symbol()` or by node id; a bare name that matches several nodes is refused (exit 3).
- `graphify explain "<node>"`: the node, its source line and its neighbours.
- `graphify path "<A>" "<B>"`: shortest link between two parts. An import chain is not a call chain; read the edge kinds.
- `graphify query "<question>"` and `graphify section "<doc.md#Heading>"` for lookups and doc sections.
- For change impact, `explain --all` on the symbol to change and list callers and importers before editing.

## Proof-read docs against code
Code-only mode skips Markdown, and the CLI's mixed mode wants a key, so use the helper, which runs Graphify's local Markdown parser with no model:
```bash
GRAPHIFY_BACKEND=none ~/.local/share/uv/tools/graphifyy/bin/python <this-skill>/scripts/proofread.py <repo> "$GRAPHIFY_OUT/proofread"
```
It writes `proofread.md` and `proofread.json` and exits 1 when something needs fixing:
1. **Broken links**: Markdown links and wikilinks to files or notes that do not exist. Fix them.
2. **Code names with no match**: backticked names that look like code (`name()`, snake_case, camelCase) but match no symbol. Check each; some are other repos or planned code.
3. **Guessed doc-to-code links**: confirm the doc means that symbol.
Also read the "Ambiguous Edges" and "Knowledge Gaps" sections of GRAPH_REPORT.md.

Limits: plain prose without backticks is not checked; `.sysml` and `.kerml` files are not parsed (check SysML with the SysML skills); dangling links vanish from `graph.json`, so only the helper or the raw extract shows them.

## Report
State the repo and commit mapped, node and edge counts, and each finding with file and line. Say which findings are EXTRACTED and which are guesses.
