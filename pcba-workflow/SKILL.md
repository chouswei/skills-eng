---
name: pcba-workflow
description: >-
  Use when adding a custom PCBA to a project: confirm scope, keep the schematic
  as the board-folder source of truth, lay out README and BOM, add a SysML part
  if the board belongs in the system model, and keep documentation and
  traceability in step. Organisation-neutral; follow the project's own
  part-number rule when one exists.
metadata:
  pattern: pipeline
  version: 1.0.0
---

# Custom PCBA workflow

Use this skill when a new board, breakout, mezzanine, or other custom printed
circuit assembly needs to be designed, documented, and (when the project uses
a system model) represented in SysML.

This skill is organisation-neutral. It does not define a part-number scheme.
If the project already has a numbering or inventory rule, follow that rule;
do not invent a parallel one.

## Workflow

1. Confirm scope: purpose, interfaces, and whether the board is new or a revision of an existing one.
2. Design the schematic and keep the source of truth in the board folder.
3. Create the board folder under `parts/<part>/hardware/` (or the repository's equivalent hardware tree) with a README, the schematic, and an optional detail note.
4. Add the bill of materials and, if the project has a part-number rule, apply it here.
5. Add a SysML part definition if the board is part of the system architecture.
6. Update project documents and traceability so the board is named consistently in the model, the folder, and any generated outputs.
7. If the project uses an issue tracker or inventory system, record the board there only under that project's existing process.

## Practical rules

- Use SKiDL, KiCad, or atopile as appropriate for the schematic source.
- Keep the board folder self-contained: a reader should find the schematic, BOM, and a short description without leaving the folder.
- For SysML, model the board as a part definition and connect it in the deploy or composite views when needed.
- Nested on-board blocks (dividers, buffers, connectors) share the board's identity unless they are separately sold or stocked assemblies.
- Catalog (bought-in) parts keep their vendor manufacturer part numbers. Do not invent project identifiers for them.
- Never put credentials, tokens, or private host names in the schematic, BOM, README, or SysML.
- Keep the board described both in the project outputs and in the hardware-folder README.

## Folder sketch

```
parts/<part>/
  hardware/
    README.md          # purpose, interfaces, revision, part number if the project has one
    <schematic source>
    bom.md             # or the project's usual BOM format
    docs/              # optional detail notes, not a second source of truth
  model/               # optional SysML for this part, if the repo splits models by part
```

Adapt the path if the repository already uses a different but consistent hardware layout. Do not relocate generated or vendor files without a reason.

## Hand-off checklist

- Scope (new versus revision) and the interfaces the board must provide.
- Schematic location and the tool used to produce it.
- BOM present, with catalog parts using vendor numbers.
- SysML part definition added or explicitly "not modelled".
- Documents and any issue or inventory record updated, or listed as follow-up.
- The project's part-number rule applied, or stated as absent.
