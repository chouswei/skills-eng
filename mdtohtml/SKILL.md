---
name: mdtohtml
description: Convert Markdown to HTML with Mermaid diagrams, syntax highlighting, and dark theme using mdtohtml. Use when generating HTML from .md files, exporting system design reports, or rendering markdown with diagrams for web viewing.
metadata:
  version: "1.0.2"
  pattern: tool-wrapper
  domain: publishing
  pairs_with:
    - system-design-report-generator
    - mermaid
    - project-output-article
---

# Markdown to HTML with mdtohtml

Convert Markdown files to styled HTML with inline Mermaid diagrams, syntax highlighting and a dark theme, using mdtohtml.

## When to use

- **Single file export:** convert one `.md` file to HTML.
- **Merged report export:** combine several `.md` sections into one HTML document.
- **Batch conversion:** export a directory of `.md` files.

## Steps

1. **Set up once.** Install mdtohtml and the merge script if they are missing ([references/commands.md](references/commands.md), Setup).
2. **Pick the export.** One file, a merged report, or a batch.
3. **Merge first for a report.** Merge the sections in order with `merge_markdown.py` ([references/merge_markdown.py](references/merge_markdown.py)), which reads and writes UTF-8. Do not merge with PowerShell; its mixed encoding corrupts Unicode.
4. **Validate Mermaid before export.** Run `mmdc -i <file>.md` on the file or merged file and fix parse errors first.
5. **Convert.** Run the single-file, merged or batch command ([references/commands.md](references/commands.md), Convert).
6. **Check the HTML** against the validation checklist below. If something fails, use [references/commands.md](references/commands.md), Troubleshooting.

## Validation checklist

After conversion, verify the HTML:

- [ ] **Mermaid diagrams render** (check Figure 1, Figure 2, flowcharts)
- [ ] **Special characters display correctly** (→, –, ·, §, not as `â†'`, `â€"`, etc.)
- [ ] **Code blocks have syntax highlighting** (not just plain monospace)
- [ ] **Links work** (relative `[text](file.md)` becomes `[text](file.html)`)
- [ ] **Dark theme applied** (dark background, light text)
- [ ] **Table of contents** present (for large files)
- [ ] **Page loads quickly** (CSS/JS inlined, no external requests needed)

## Rules

- Keep UTF-8 through the whole pipeline.
- One merged file per report.
- Don't store HTML in git; it is derived from the `.md` files.
- Archive HTML snapshots when publishing stable versions.

## Done

The HTML is written next to its input (or at the requested path), every validation checklist item passes, and no HTML was committed to git.

## Reference

- Commands, setup, features, output format, troubleshooting and script parameters: [references/commands.md](references/commands.md).

## History
- 1.0.2: method-only pass: setup, command examples, features, output format, troubleshooting and script reference moved to references/commands.md; rewritten as steps, checks, rules and Done (owner card t602s2864).
- 1.0.1 (2026-12-09): project-specific example names made generic. (lane wall)
- 1.0.1 (2026-12-10): moved from the generic pack, 2026-12-10.
